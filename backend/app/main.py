"""FastAPI application factory for TestFlow."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.database import dispose_engine, get_session_factory
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.executors.runner import cancel_active_run_tasks, recover_interrupted_runs
from app.services.schedule_service import run_scheduler_loop


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Manage startup and graceful shutdown resources."""
    settings = get_settings()
    configure_logging(
        debug=settings.app_debug,
        log_format=settings.log_format,
        log_file=settings.log_file,
    )
    weak_key = (
        settings.secret_key == "dev-only-change-before-production" or len(settings.secret_key) < 32
    )
    if weak_key:
        if settings.app_env.lower() == "production":
            raise RuntimeError("SECRET_KEY must be a strong 32+ char secret in production.")
        logging.getLogger(__name__).warning(
            "Using development SECRET_KEY; set a 32+ char secret before production."
        )
    if settings.app_env.lower() == "production":
        sec_log = logging.getLogger(__name__)
        if not settings.cookie_secure:
            sec_log.warning(
                "COOKIE_SECURE is false in production; enable HTTPS/TLS and COOKIE_SECURE=true."
            )
        if settings.allow_local_targets:
            sec_log.warning(
                "ALLOW_LOCAL_TARGETS is true in production; set false on public deployments."
            )
    # Mark any runs left in 'queued'/'running' from a prior crash/restart as 'interrupted'.
    with suppress(Exception):
        recovered = await recover_interrupted_runs(get_session_factory())
        if recovered:
            logging.getLogger(__name__).warning(
                "Restart recovery marked %d interrupted test run(s).", recovered
            )
    stop_event = asyncio.Event()
    scheduler_task: asyncio.Task[None] | None = None
    if settings.scheduler_enabled:
        scheduler_task = asyncio.create_task(
            run_scheduler_loop(
                session_factory=get_session_factory(),
                settings=settings,
                stop_event=stop_event,
            )
        )
    yield
    stop_event.set()
    if scheduler_task is not None:
        scheduler_task.cancel()
        with suppress(asyncio.CancelledError):
            await scheduler_task
    await cancel_active_run_tasks(timeout_seconds=5.0)
    await dispose_engine()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = get_settings()
    expose_docs = settings.app_debug or settings.app_env.lower() != "production"
    app = FastAPI(
        title=f"{settings.app_name} API",
        version=settings.app_version,
        description="Automated Software Testing and Quality Assurance Platform API.",
        docs_url="/docs" if expose_docs else None,
        redoc_url="/redoc" if expose_docs else None,
        openapi_url="/openapi.json" if expose_docs else None,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Filename", "Accept"],
    )

    @app.middleware("http")
    async def add_security_headers(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        return response

    register_exception_handlers(app)
    app.include_router(api_router)
    return app


app = create_app()
