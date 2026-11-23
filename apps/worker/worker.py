import asyncio

import structlog
from arq import create_pool
from arq.connections import RedisSettings

from app.core.config import settings

logger = structlog.get_logger()


async def run_agent_workflow(ctx: dict, run_id: str) -> dict:
    logger.info("worker.run_agent_workflow", run_id=run_id)

    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import AsyncSession

    from app.database.models import AgentRun, RunStatus
    from app.database.session import async_session_factory
    from app.orchestration.workflow import build_workflow

    async with async_session_factory() as db:
        result = await db.execute(select(AgentRun).where(AgentRun.id == run_id))
        run = result.scalar_one_or_none()
        if run is None:
            logger.error("worker.run_not_found", run_id=run_id)
            return {"error": "Run not found"}

        run.status = RunStatus.ANALYZING_REPOSITORY
        await db.commit()

    try:
        workflow = build_workflow()
        graph = workflow.compile()

        initial_state = {
            "run_id": run_id,
            "repository_id": str(run.repository_id),
            "issue_number": run.issue_number,
        }

        # TODO: populate repo_owner, repo_name, etc. from DB

        final_state = await graph.ainvoke(initial_state)

        async with async_session_factory() as db:
            result = await db.execute(select(AgentRun).where(AgentRun.id == run_id))
            run = result.scalar_one()
            run.repository_context = final_state.get("repository_context")
            run.implementation_plan = final_state.get("implementation_plan")
            run.generated_patch = final_state.get("generated_patch")
            run.changed_files = final_state.get("changed_files")
            run.test_results = final_state.get("test_results")
            run.review_results = final_state.get("review_results")
            run.pull_request_url = final_state.get("pull_request_url")
            run.current_stage = final_state.get("current_stage")

            if final_state.get("current_stage") == "plan_generated":
                run.status = RunStatus.AWAITING_PLAN_APPROVAL
            elif final_state.get("current_stage") == "review_completed":
                run.status = RunStatus.AWAITING_PUBLISH_APPROVAL
            elif final_state.get("current_stage") == "completed":
                run.status = RunStatus.COMPLETED

            await db.commit()

        return {"status": "ok", "final_stage": final_state.get("current_stage")}

    except Exception as e:
        logger.exception("worker.workflow_failed", run_id=run_id)
        async with async_session_factory() as db:
            result = await db.execute(select(AgentRun).where(AgentRun.id == run_id))
            run = result.scalar_one()
            run.status = RunStatus.FAILED
            run.errors = (run.errors or []) + [str(e)]
            await db.commit()

        return {"error": str(e)}


class WorkerSettings:
    functions = [run_agent_workflow]
    redis_settings = RedisSettings.from_dsn(settings.redis_url)
    max_jobs = 5
    job_timeout = 600


if __name__ == "__main__":
    asyncio.run(create_pool(WorkerSettings.redis_settings))
