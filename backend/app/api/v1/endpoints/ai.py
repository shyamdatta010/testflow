"""AI-Assisted Test Case Generation REST endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.deps import Settings, get_ai_service, get_current_user, get_settings
from app.models.user import User
from app.schemas.ai import (
    AIAcceptRequest,
    AIAcceptResponse,
    AIGenerateRequest,
    AIJobRead,
    AIStatusRead,
)
from app.services.ai_service import AIGenerationService

router = APIRouter(tags=["AI Test Generator"])


@router.get("/ai/status", response_model=AIStatusRead)
async def get_ai_status(settings: Annotated[Settings, Depends(get_settings)]) -> AIStatusRead:
    """Expose AI readiness and rate limit config without ever exposing API keys."""
    if settings.ai_configured:
        notice = "Gemini API key is configured on the backend. Drafts require human review."
    else:
        notice = (
            "GEMINI_API_KEY is not set in backend environment variables. "
            "Core TestFlow features remain fully available without AI."
        )
    return AIStatusRead(
        configured=settings.ai_configured,
        model=settings.gemini_model,
        rate_limit_requests=settings.ai_rate_limit_requests,
        rate_limit_window_seconds=settings.ai_rate_limit_window_seconds,
        notice=notice,
    )


@router.post(
    "/projects/{project_id}/ai/generate-test-cases",
    response_model=AIJobRead,
    status_code=status.HTTP_201_CREATED,
)
async def generate_ai_test_cases(
    project_id: uuid.UUID,
    payload: AIGenerateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[AIGenerationService, Depends(get_ai_service)],
) -> AIJobRead:
    return await service.generate_drafts(user=current_user, project_id=project_id, payload=payload)


@router.get("/projects/{project_id}/ai/jobs", response_model=list[AIJobRead])
async def list_ai_jobs(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[AIGenerationService, Depends(get_ai_service)],
) -> list[AIJobRead]:
    return await service.list_jobs(user=current_user, project_id=project_id)


@router.post(
    "/ai/jobs/{job_id}/accept",
    response_model=AIAcceptResponse,
    status_code=status.HTTP_201_CREATED,
)
async def accept_ai_drafts(
    job_id: uuid.UUID,
    payload: AIAcceptRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[AIGenerationService, Depends(get_ai_service)],
) -> AIAcceptResponse:
    return await service.accept_drafts(user=current_user, job_id=job_id, payload=payload)

