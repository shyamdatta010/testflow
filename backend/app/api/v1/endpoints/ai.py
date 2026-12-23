"""AI-Assisted Test Case Generation REST endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.deps import Settings, get_ai_service, get_current_user, get_settings
from app.models.user import User
from app.schemas.ai import (
    SUPPORTED_SCENARIOS,
    SUPPORTED_TECHNIQUES,
    AIAcceptRequest,
    AIAcceptResponse,
    AIGenerateRequest,
    AIJobRead,
    AIStatusRead,
)
from app.services.ai_adapter import get_installed_genai_sdk_version
from app.services.ai_service import AIGenerationService

router = APIRouter(tags=["AI Test Generator"])


@router.get("/ai/status", response_model=AIStatusRead)
async def get_ai_status(settings: Annotated[Settings, Depends(get_settings)]) -> AIStatusRead:
    """Expose AI readiness, SDK & model metadata without ever exposing API keys."""
    if settings.ai_configured:
        notice = (
            "Gemini API key is configured on the backend. "
            "Drafts always save as manual DRAFT cases requiring human review."
        )
    else:
        notice = (
            "GEMINI_API_KEY is not set in your local backend .env file. "
            "Never paste keys into chat or commit .env. "
            "Core TestFlow features remain fully available without AI."
        )
    model_note = (
        "gemini-helium is the recommended fast default; gemini-4-hydrogen remains active "
        "and configurable via GEMINI_MODEL."
        if settings.gemini_model == "gemini-helium"
        else f"Using custom GEMINI_MODEL override '{settings.gemini_model}'."
    )
    return AIStatusRead(
        configured=settings.ai_configured,
        model=settings.gemini_model,
        rate_limit_requests=settings.ai_rate_limit_requests,
        rate_limit_window_seconds=settings.ai_rate_limit_window_seconds,
        notice=notice,
        sdk_version=get_installed_genai_sdk_version(),
        api_surface="interactions_v1",
        supported_techniques=list(SUPPORTED_TECHNIQUES),
        supported_scenarios=list(SUPPORTED_SCENARIOS),
        default_model_note=model_note,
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
