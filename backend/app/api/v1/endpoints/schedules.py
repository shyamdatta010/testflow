"""Scheduled Test Execution REST endpoints (FR-026)."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Settings, get_current_user, get_db_session, get_settings
from app.models.user import User
from app.schemas.schedule import (
    ScheduleCreateRequest,
    ScheduleExecutionLogRead,
    ScheduleRead,
    ScheduleToggleRequest,
    ScheduleTriggerResponse,
    ScheduleUpdateRequest,
)
from app.services.schedule_calculator import COMMON_TIMEZONES
from app.services.schedule_service import ScheduleService

router = APIRouter(tags=["Scheduled Tests"])


def get_schedule_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ScheduleService:
    return ScheduleService(session=session, settings=settings)


@router.get("/schedules/timezones", response_model=list[str])
async def list_supported_timezones() -> list[str]:
    """Return curated IANA timezones supported across Windows and Linux deployments."""
    return list(COMMON_TIMEZONES)


@router.post(
    "/projects/{project_id}/schedules",
    response_model=ScheduleRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_schedule(
    project_id: uuid.UUID,
    payload: ScheduleCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ScheduleService, Depends(get_schedule_service)],
) -> ScheduleRead:
    return await service.create_schedule(user=current_user, project_id=project_id, payload=payload)


@router.get("/projects/{project_id}/schedules", response_model=list[ScheduleRead])
async def list_project_schedules(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ScheduleService, Depends(get_schedule_service)],
    enabled: Annotated[bool | None, Query()] = None,
) -> list[ScheduleRead]:
    return await service.list_schedules(user=current_user, project_id=project_id, enabled=enabled)


@router.get("/schedules/{schedule_id}", response_model=ScheduleRead)
async def get_schedule(
    schedule_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ScheduleService, Depends(get_schedule_service)],
) -> ScheduleRead:
    return await service.get_schedule(user=current_user, schedule_id=schedule_id)


@router.patch("/schedules/{schedule_id}", response_model=ScheduleRead)
async def update_schedule(
    schedule_id: uuid.UUID,
    payload: ScheduleUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ScheduleService, Depends(get_schedule_service)],
) -> ScheduleRead:
    return await service.update_schedule(
        user=current_user, schedule_id=schedule_id, payload=payload
    )


@router.post("/schedules/{schedule_id}/toggle", response_model=ScheduleRead)
async def toggle_schedule(
    schedule_id: uuid.UUID,
    payload: ScheduleToggleRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ScheduleService, Depends(get_schedule_service)],
) -> ScheduleRead:
    return await service.set_enabled(
        user=current_user, schedule_id=schedule_id, enabled=payload.enabled
    )


@router.post("/schedules/{schedule_id}/run-now", response_model=ScheduleTriggerResponse)
async def run_schedule_now(
    schedule_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ScheduleService, Depends(get_schedule_service)],
) -> ScheduleTriggerResponse:
    return await service.trigger_now(user=current_user, schedule_id=schedule_id)


@router.get("/schedules/{schedule_id}/history", response_model=list[ScheduleExecutionLogRead])
async def get_schedule_history(
    schedule_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ScheduleService, Depends(get_schedule_service)],
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[ScheduleExecutionLogRead]:
    return await service.get_history(user=current_user, schedule_id=schedule_id, limit=limit)


@router.delete("/schedules/{schedule_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_schedule(
    schedule_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ScheduleService, Depends(get_schedule_service)],
) -> Response:
    await service.delete_schedule(user=current_user, schedule_id=schedule_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
