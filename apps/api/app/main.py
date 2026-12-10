import asyncio
import os
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.api.v1.schemas import HealthResponse
from app.core.config import settings
from app.database.models import Base
from app.database.session import engine

logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    worker_task = None
    if os.environ.get("RUN_WORKER_IN_PROCESS", "").lower() in ("1", "true", "yes"):
        from arq import run_worker as _arq_run_worker

        from app.workers.agent_worker import WorkerSettings

        logger.info("lifespan.starting_embedded_worker")
        worker_task = asyncio.create_task(_run_arq_worker(WorkerSettings))

    yield

    if worker_task and not worker_task.done():
        worker_task.cancel()
        try:
            await worker_task
        except asyncio.CancelledError:
            pass
    await engine.dispose()


async def _run_arq_worker(worker_settings):
    from arq.worker import create_worker

    worker = create_worker(worker_settings)
    try:
        await worker.async_run()
    except asyncio.CancelledError:
        await worker.close()
    except Exception:
        logger.exception("embedded_worker.failed")


app = FastAPI(
    title="CodePilot AI",
    description="AI-Powered Software Engineering Automation Platform",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.get("/health", response_model=HealthResponse)
async def health():
    return HealthResponse(
        status="healthy",
        version="0.1.0",
        environment=settings.app_env,
    )
