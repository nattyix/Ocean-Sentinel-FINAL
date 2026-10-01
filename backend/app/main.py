"""FastAPI application factory and ASGI entrypoint.

Run locally with: uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

The --host 0.0.0.0 flag is required so the ESP32 vessel prototype can reach
the backend over the local network (it sends telemetry to the machine's LAN
IP, not 127.0.0.1).
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import get_logger
from app.core.middleware import register_middleware
from app.services.automatic_runner import create_runner
from app.services.fusion.auto_inference import get_worker

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()

    logger.info(
        "%s starting up in '%s' mode",
        settings.project_name,
        settings.environment,
    )

    # External data ingestion: fetches new NOAA/NDBC wave and BOU geomagnetic
    # observations on an interval. Async task on the event loop.
    runner = create_runner(interval_seconds=300)
    app.state.automatic_runner = runner

    await runner.start()

    # Telemetry -> inference worker. Started outside the request path so an
    # ESP32 POST is never blocked by inference latency, and so a failure in the
    # AI pipeline cannot break telemetry ingestion. Runs on its own thread.
    worker = get_worker()
    worker.start()

    try:
        yield
    finally:
        worker.stop()
        await runner.stop()

    logger.info("%s shutting down", settings.project_name)


def create_app() -> FastAPI:
    """Build and configure the FastAPI application instance."""
    settings = get_settings()

    app = FastAPI(
        title=settings.project_name,
        version="0.1.0",
        debug=settings.debug,
        docs_url=f"{settings.api_v1_prefix}/docs",
        openapi_url=f"{settings.api_v1_prefix}/openapi.json",
        lifespan=lifespan,
    )

    register_middleware(app)
    register_exception_handlers(app)
    app.include_router(api_router, prefix=settings.api_v1_prefix)

    return app


app = create_app()
