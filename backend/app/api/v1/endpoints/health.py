"""Health and readiness endpoints verifying API and PostgreSQL status."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import Settings, get_settings
from app.core.database import check_database_connectivity
from app.schemas.health import DependencyStatus, HealthLiveResponse, HealthReadyResponse

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("/live", response_model=HealthLiveResponse)
async def health_live(
    settings: Annotated[Settings, Depends(get_settings)],
) -> HealthLiveResponse:
    """Confirm that the FastAPI process is alive and responsive."""
    return HealthLiveResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        timestamp=datetime.now(UTC),
    )


@router.get("/ready", response_model=HealthReadyResponse)
async def health_ready(
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
) -> HealthReadyResponse:
    """Verify PostgreSQL connectivity and AI configuration status honestly."""
    db_ok, db_detail = await check_database_connectivity()
    if not db_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    ai_status = (
        DependencyStatus(
            status="up",
            detail=f"Gemini key configured ({settings.gemini_model}).",
        )
        if settings.ai_configured
        else DependencyStatus(
            status="not_configured",
            detail="GEMINI_API_KEY not set in backend environment.",
        )
    )

    return HealthReadyResponse(
        status="ready" if db_ok else "degraded",
        service=settings.app_name,
        version=settings.app_version,
        timestamp=datetime.now(UTC),
        database=DependencyStatus(status="up" if db_ok else "down", detail=db_detail),
        ai_provider=ai_status,
    )
