import json
import ssl
from datetime import datetime, timezone

import certifi
import redis.asyncio as aioredis
import structlog
from arq.connections import RedisSettings
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.code_engineer import generate_code_changes
from app.agents.issue_planner import create_implementation_plan
from app.agents.repository_analyst import analyze_repository
from app.agents.review_agent import review_changes
from app.agents.schemas import ImplementationPlan, RepositoryContext
from app.core.config import settings
from app.database.models import (
    AgentRun,
    GitHubInstallation,
    Issue,
    Repository,
    RunStatus,
)
from app.database.session import async_session_factory
from app.github.client import GitHubClient
from app.llm.anthropic_provider import AnthropicProvider

logger = structlog.get_logger()


def _redis_ssl_context() -> ssl.SSLContext | None:
    if settings.redis_url.startswith("rediss://"):
        ctx = ssl.create_default_context(cafile=certifi.where())
        return ctx
    return None


async def publish_event(run_id: str, event_data: dict) -> None:
    ssl_ctx = _redis_ssl_context()
    kwargs = {"ssl": ssl_ctx} if ssl_ctx else {}
    r = aioredis.from_url(settings.redis_url, **kwargs)
    try:
        await r.publish(f"run:{run_id}:events", json.dumps(event_data))
    finally:
        await r.aclose()


async def update_run(db: AsyncSession, run: AgentRun, **kwargs) -> None:
    for key, value in kwargs.items():
        setattr(run, key, value)
    await db.commit()
    await db.refresh(run)


async def run_agent_workflow(ctx: dict, run_id: str) -> None:
    logger.info("worker.start", run_id=run_id)

    async with async_session_factory() as db:
        result = await db.execute(select(AgentRun).where(AgentRun.id == run_id))
        run = result.scalar_one_or_none()
        if not run:
            logger.error("worker.run_not_found", run_id=run_id)
            return

        repo_result = await db.execute(
            select(Repository).where(Repository.id == run.repository_id)
        )
        repo = repo_result.scalar_one()

        inst_result = await db.execute(
            select(GitHubInstallation).where(
                GitHubInstallation.id == repo.installation_id
            )
        )
        installation = inst_result.scalar_one()

        issue_result = await db.execute(
            select(Issue).where(
                Issue.repository_id == repo.id,
                Issue.github_issue_number == run.issue_number,
            )
        )
        issue = issue_result.scalar_one_or_none()

        if issue:
            issue_title = issue.title
            issue_body = issue.body or ""
        else:
            gh = GitHubClient(installation.installation_id)
            try:
                issue_data = await gh.get_issue(repo.owner, repo.name, run.issue_number)
                issue_title = issue_data.get("title", f"Issue #{run.issue_number}")
                issue_body = issue_data.get("body", "") or ""
            except Exception as e:
                logger.error("worker.fetch_issue_failed", error=str(e))
                await update_run(
                    db,
                    run,
                    status=RunStatus.FAILED,
                    errors=[f"Failed to fetch issue: {e}"],
                    completed_at=datetime.now(timezone.utc),
                )
                await publish_event(run_id, {"status": "failed", "error": str(e)})
                return

        await update_run(
            db,
            run,
            status=RunStatus.ANALYZING_REPOSITORY,
            current_stage="loading_repository",
            issue_analysis={"title": issue_title, "body": issue_body},
        )
        await publish_event(
            run_id,
            {"status": "analyzing_repository", "stage": "loading_repository"},
        )

        try:
            gh = GitHubClient(installation.installation_id)
            repo_tree = await gh.get_repo_tree(repo.owner, repo.name, repo.default_branch)

            await update_run(db, run, current_stage="analyzing_repository")
            await publish_event(
                run_id, {"status": "analyzing_repository", "stage": "analyzing"}
            )

            llm = AnthropicProvider()

            repo_context = await analyze_repository(
                llm=llm,
                repo_structure=repo_tree,
                issue_title=issue_title,
                issue_body=issue_body,
            )

            await update_run(
                db,
                run,
                status=RunStatus.PLANNING,
                current_stage="planning",
                repository_context=repo_context.model_dump(),
            )
            await publish_event(run_id, {"status": "planning", "stage": "generating_plan"})

            plan = await create_implementation_plan(
                llm=llm,
                issue_title=issue_title,
                issue_body=issue_body,
                repo_context=repo_context,
            )

            await update_run(
                db,
                run,
                status=RunStatus.AWAITING_PLAN_APPROVAL,
                current_stage="awaiting_plan_approval",
                implementation_plan=plan.model_dump(),
            )
            await publish_event(
                run_id,
                {
                    "status": "awaiting_plan_approval",
                    "stage": "plan_ready",
                    "plan_summary": plan.problem_summary,
                },
            )

            logger.info("worker.plan_ready", run_id=run_id)

        except Exception as e:
            logger.exception("worker.failed", run_id=run_id)
            await update_run(
                db,
                run,
                status=RunStatus.FAILED,
                errors=[str(e)],
                completed_at=datetime.now(timezone.utc),
            )
            await publish_event(run_id, {"status": "failed", "error": str(e)})


async def resume_after_plan_approval(ctx: dict, run_id: str) -> None:
    logger.info("worker.resume_implementation", run_id=run_id)

    async with async_session_factory() as db:
        result = await db.execute(select(AgentRun).where(AgentRun.id == run_id))
        run = result.scalar_one_or_none()
        if not run:
            return

        repo_result = await db.execute(
            select(Repository).where(Repository.id == run.repository_id)
        )
        repo = repo_result.scalar_one()

        inst_result = await db.execute(
            select(GitHubInstallation).where(
                GitHubInstallation.id == repo.installation_id
            )
        )
        installation = inst_result.scalar_one()

        try:
            await update_run(
                db, run, status=RunStatus.IMPLEMENTING, current_stage="implementing"
            )
            await publish_event(run_id, {"status": "implementing", "stage": "generating_code"})

            llm = AnthropicProvider()
            plan = ImplementationPlan(**run.implementation_plan)

            gh = GitHubClient(installation.installation_id)
            file_contents: dict[str, str] = {}
            for f in plan.relevant_files[:10]:
                try:
                    content = await gh.get_file_content(repo.owner, repo.name, f.path)
                    file_contents[f.path] = content
                except Exception:
                    logger.warning("worker.file_read_failed", path=f.path)

            code_result = await generate_code_changes(
                llm=llm, plan=plan, file_contents=file_contents
            )

            await update_run(
                db,
                run,
                generated_patch=code_result.patch,
                changed_files=[f.file_path for f in code_result.changed_files],
                current_stage="testing",
                status=RunStatus.TESTING,
            )
            await publish_event(run_id, {"status": "testing", "stage": "running_tests"})

            test_results = {
                "passed": 0,
                "failed": 0,
                "errors": 0,
                "test_output": "Test sandbox not yet configured - skipping tests",
                "duration_ms": 0,
                "failures": [],
            }

            await update_run(
                db,
                run,
                test_results=test_results,
                status=RunStatus.REVIEWING,
                current_stage="reviewing",
            )
            await publish_event(run_id, {"status": "reviewing", "stage": "reviewing_code"})

            review = await review_changes(
                llm=llm,
                plan=plan,
                patch=code_result.patch,
                test_results=test_results,
            )

            await update_run(
                db,
                run,
                review_results=review.model_dump(),
                status=RunStatus.AWAITING_PUBLISH_APPROVAL,
                current_stage="awaiting_publish_approval",
            )
            await publish_event(
                run_id,
                {
                    "status": "awaiting_publish_approval",
                    "stage": "review_ready",
                    "recommendation": review.approval_recommendation,
                },
            )

            logger.info("worker.review_ready", run_id=run_id)

        except Exception as e:
            logger.exception("worker.implementation_failed", run_id=run_id)
            await update_run(
                db,
                run,
                status=RunStatus.FAILED,
                errors=[str(e)],
                completed_at=datetime.now(timezone.utc),
            )
            await publish_event(run_id, {"status": "failed", "error": str(e)})


async def resume_after_publish_approval(ctx: dict, run_id: str) -> None:
    logger.info("worker.resume_publishing", run_id=run_id)

    async with async_session_factory() as db:
        result = await db.execute(select(AgentRun).where(AgentRun.id == run_id))
        run = result.scalar_one_or_none()
        if not run:
            return

        repo_result = await db.execute(
            select(Repository).where(Repository.id == run.repository_id)
        )
        repo = repo_result.scalar_one()

        inst_result = await db.execute(
            select(GitHubInstallation).where(
                GitHubInstallation.id == repo.installation_id
            )
        )
        installation = inst_result.scalar_one()

        try:
            await update_run(
                db, run, status=RunStatus.PUBLISHING, current_stage="publishing"
            )
            await publish_event(run_id, {"status": "publishing", "stage": "creating_pr"})

            gh = GitHubClient(installation.installation_id)
            branch_name = f"codepilot/issue-{run.issue_number}"
            plan = run.implementation_plan or {}

            pr = await gh.create_pull_request(
                owner=repo.owner,
                repo=repo.name,
                title=f"[CodePilot] {plan.get('problem_summary', f'Fix issue #{run.issue_number}')}",
                body=(
                    f"## Summary\n{plan.get('problem_summary', '')}\n\n"
                    f"## Changes\n"
                    + "\n".join(f"- {f}" for f in (run.changed_files or []))
                    + "\n\n*Generated by CodePilot AI*"
                ),
                head=branch_name,
                base=repo.default_branch,
            )

            await update_run(
                db,
                run,
                status=RunStatus.COMPLETED,
                current_stage="completed",
                branch_name=branch_name,
                pull_request_url=pr["html_url"],
                pull_request_number=pr["number"],
                completed_at=datetime.now(timezone.utc),
            )
            await publish_event(
                run_id,
                {
                    "status": "completed",
                    "stage": "completed",
                    "pr_url": pr["html_url"],
                },
            )

            logger.info("worker.completed", run_id=run_id, pr_url=pr["html_url"])

        except Exception as e:
            logger.exception("worker.publish_failed", run_id=run_id)
            await update_run(
                db,
                run,
                status=RunStatus.FAILED,
                errors=[str(e)],
                completed_at=datetime.now(timezone.utc),
            )
            await publish_event(run_id, {"status": "failed", "error": str(e)})


def _arq_redis_settings() -> RedisSettings:
    rs = RedisSettings.from_dsn(settings.redis_url)
    if settings.redis_url.startswith("rediss://"):
        rs.ssl_ca_certs = certifi.where()
        rs.conn_timeout = 30
    return rs


class WorkerSettings:
    functions = [
        run_agent_workflow,
        resume_after_plan_approval,
        resume_after_publish_approval,
    ]
    redis_settings = _arq_redis_settings()
    max_jobs = 5
    job_timeout = 600
