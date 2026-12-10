import asyncio
import json
import ssl
import uuid
from datetime import datetime, timezone

import certifi
from arq import create_pool
from arq.connections import RedisSettings
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from app.api.v1.schemas import (
    ApprovalRequest,
    ApprovalResponse,
    CreateRunRequest,
    RunListResponse,
    RunResponse,
)
from app.auth.dependencies import get_current_user
from app.core.config import settings
from app.database.models import (
    AgentRun,
    ApprovalDecision,
    ApprovalType,
    GitHubInstallation,
    Repository,
    RunStatus,
    User,
)
from app.database.models import ApprovalRequest as ApprovalRequestModel
from app.database.session import get_db


def _arq_redis_settings() -> RedisSettings:
    rs = RedisSettings.from_dsn(settings.redis_url)
    if settings.redis_url.startswith("rediss://"):
        rs.ssl_ca_certs = certifi.where()
        rs.conn_timeout = 30
    return rs

router = APIRouter(prefix="/runs", tags=["runs"])


@router.post("", response_model=RunResponse, status_code=201)
async def create_run(
    request: CreateRunRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    repo_result = await db.execute(
        select(Repository)
        .join(GitHubInstallation)
        .where(
            Repository.id == request.repository_id,
            GitHubInstallation.user_id == current_user.id,
        )
    )
    repo = repo_result.scalar_one_or_none()
    if repo is None:
        raise HTTPException(status_code=404, detail="Repository not found")

    run = AgentRun(
        user_id=current_user.id,
        repository_id=request.repository_id,
        issue_number=request.issue_number,
        status=RunStatus.PENDING,
        started_at=datetime.now(timezone.utc),
    )
    db.add(run)
    await db.flush()

    pool = await create_pool(_arq_redis_settings())
    await pool.enqueue_job("run_agent_workflow", str(run.id))
    await pool.aclose()

    return RunResponse.model_validate(run)


@router.get("", response_model=RunListResponse)
async def list_runs(
    skip: int = 0,
    limit: int = 20,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    count_result = await db.execute(
        select(func.count()).select_from(AgentRun).where(AgentRun.user_id == current_user.id)
    )
    total = count_result.scalar() or 0

    result = await db.execute(
        select(AgentRun)
        .where(AgentRun.user_id == current_user.id)
        .order_by(AgentRun.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    runs = result.scalars().all()

    return RunListResponse(
        runs=[RunResponse.model_validate(r) for r in runs],
        total=total,
    )


@router.get("/{run_id}", response_model=RunResponse)
async def get_run(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(AgentRun).where(AgentRun.id == run_id, AgentRun.user_id == current_user.id)
    )
    run = result.scalar_one_or_none()
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return RunResponse.model_validate(run)


@router.get("/{run_id}/plan")
async def get_run_plan(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(AgentRun).where(AgentRun.id == run_id, AgentRun.user_id == current_user.id)
    )
    run = result.scalar_one_or_none()
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return {"plan": run.implementation_plan}


@router.get("/{run_id}/diff")
async def get_run_diff(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(AgentRun).where(AgentRun.id == run_id, AgentRun.user_id == current_user.id)
    )
    run = result.scalar_one_or_none()
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return {"patch": run.generated_patch, "changed_files": run.changed_files}


@router.get("/{run_id}/tests")
async def get_run_tests(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(AgentRun).where(AgentRun.id == run_id, AgentRun.user_id == current_user.id)
    )
    run = result.scalar_one_or_none()
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return {"test_results": run.test_results}


@router.get("/{run_id}/review")
async def get_run_review(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(AgentRun).where(AgentRun.id == run_id, AgentRun.user_id == current_user.id)
    )
    run = result.scalar_one_or_none()
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return {"review_results": run.review_results}


@router.post("/{run_id}/approvals", response_model=ApprovalResponse)
async def submit_approval(
    run_id: uuid.UUID,
    request: ApprovalRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(AgentRun).where(AgentRun.id == run_id, AgentRun.user_id == current_user.id)
    )
    run = result.scalar_one_or_none()
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")

    if run.status == RunStatus.AWAITING_PLAN_APPROVAL:
        approval_type = ApprovalType.PLAN_APPROVAL
    elif run.status == RunStatus.AWAITING_PUBLISH_APPROVAL:
        approval_type = ApprovalType.PUBLISH_APPROVAL
    else:
        raise HTTPException(status_code=400, detail="Run is not awaiting approval")

    decision = ApprovalDecision(request.decision)
    approval = ApprovalRequestModel(
        run_id=run_id,
        user_id=current_user.id,
        approval_type=approval_type,
        decision=decision,
        reason=request.reason,
        decided_at=datetime.now(timezone.utc),
    )
    db.add(approval)

    if decision == ApprovalDecision.APPROVED:
        if approval_type == ApprovalType.PLAN_APPROVAL:
            run.status = RunStatus.IMPLEMENTING
            pool = await create_pool(_arq_redis_settings())
            await pool.enqueue_job("resume_after_plan_approval", str(run.id))
            await pool.aclose()
        elif approval_type == ApprovalType.PUBLISH_APPROVAL:
            run.status = RunStatus.PUBLISHING
            pool = await create_pool(_arq_redis_settings())
            await pool.enqueue_job("resume_after_publish_approval", str(run.id))
            await pool.aclose()
    elif decision == ApprovalDecision.REJECTED:
        run.status = RunStatus.CANCELLED

    await db.flush()
    return ApprovalResponse.model_validate(approval)


@router.get("/{run_id}/approvals", response_model=list[ApprovalResponse])
async def list_approvals(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    run_result = await db.execute(
        select(AgentRun).where(AgentRun.id == run_id, AgentRun.user_id == current_user.id)
    )
    if run_result.scalar_one_or_none() is None:
        raise HTTPException(status_code=404, detail="Run not found")

    result = await db.execute(
        select(ApprovalRequestModel)
        .where(ApprovalRequestModel.run_id == run_id)
        .order_by(ApprovalRequestModel.created_at)
    )
    approvals = result.scalars().all()
    return [ApprovalResponse.model_validate(a) for a in approvals]


@router.get("/{run_id}/events")
async def stream_run_events(
    run_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    run_result = await db.execute(
        select(AgentRun).where(AgentRun.id == run_id, AgentRun.user_id == current_user.id)
    )
    if run_result.scalar_one_or_none() is None:
        raise HTTPException(status_code=404, detail="Run not found")

    async def event_generator():
        import redis.asyncio as aioredis

        ssl_ctx = (
            ssl.create_default_context(cafile=certifi.where())
            if settings.redis_url.startswith("rediss://")
            else None
        )
        kwargs = {"ssl": ssl_ctx} if ssl_ctx else {}
        redis = aioredis.from_url(settings.redis_url, **kwargs)
        pubsub = redis.pubsub()
        channel = f"run:{run_id}:events"
        await pubsub.subscribe(channel)

        try:
            while True:
                if await request.is_disconnected():
                    break

                message = await pubsub.get_message(
                    ignore_subscribe_messages=True, timeout=1.0
                )
                if message and message["type"] == "message":
                    data = message["data"]
                    if isinstance(data, bytes):
                        data = data.decode()
                    yield {"event": "update", "data": data}

                    parsed = json.loads(data)
                    if parsed.get("status") in ("completed", "failed", "cancelled"):
                        break

                await asyncio.sleep(0.1)
        finally:
            await pubsub.unsubscribe(channel)
            await pubsub.aclose()
            await redis.aclose()

    return EventSourceResponse(event_generator())
