"""Protected project endpoints enforcing cross-user ownership/membership access."""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import get_current_user, get_project_service, require_roles
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.project import (
    ProjectActivityRead,
    ProjectCreateRequest,
    ProjectMemberCreateRequest,
    ProjectMemberRead,
    ProjectRead,
    ProjectStatsRead,
    ProjectUpdateRequest,
)
from app.services.project_service import ProjectService

router = APIRouter(prefix="/projects", tags=["Projects"])


@router.get("", response_model=dict[str, Any])
async def list_projects(
    current_user: Annotated[User, Depends(get_current_user)],
    project_service: Annotated[ProjectService, Depends(get_project_service)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    rows, total = await project_service.list_projects(
        user=current_user,
        page=page,
        page_size=page_size,
    )
    return {
        "items": [ProjectRead.model_validate(p).model_dump(mode="json") for p in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
async def create_project(
    payload: ProjectCreateRequest,
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.ADMIN, UserRole.TESTER, UserRole.DEVELOPER)),
    ],
    project_service: Annotated[ProjectService, Depends(get_project_service)],
) -> ProjectRead:
    project = await project_service.create_project(user=current_user, payload=payload)
    return ProjectRead.model_validate(project)


@router.get("/{project_id}", response_model=ProjectRead)
async def get_project(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    project_service: Annotated[ProjectService, Depends(get_project_service)],
) -> ProjectRead:
    project = await project_service.get_project_authorized(user=current_user, project_id=project_id)
    return ProjectRead.model_validate(project)


@router.patch("/{project_id}", response_model=ProjectRead)
async def update_project(
    project_id: uuid.UUID,
    payload: ProjectUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    project_service: Annotated[ProjectService, Depends(get_project_service)],
) -> ProjectRead:
    project = await project_service.update_project(
        user=current_user,
        project_id=project_id,
        payload=payload,
    )
    return ProjectRead.model_validate(project)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    project_service: Annotated[ProjectService, Depends(get_project_service)],
) -> Response:
    await project_service.delete_project(user=current_user, project_id=project_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{project_id}/archive", response_model=ProjectRead)
async def archive_project(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    project_service: Annotated[ProjectService, Depends(get_project_service)],
) -> ProjectRead:
    project = await project_service.archive_project(user=current_user, project_id=project_id)
    return ProjectRead.model_validate(project)


@router.get("/{project_id}/stats", response_model=ProjectStatsRead)
async def get_project_stats(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    project_service: Annotated[ProjectService, Depends(get_project_service)],
) -> ProjectStatsRead:
    return await project_service.get_stats(user=current_user, project_id=project_id)


@router.get("/{project_id}/activity", response_model=list[ProjectActivityRead])
async def get_project_activity(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    project_service: Annotated[ProjectService, Depends(get_project_service)],
    limit: int = Query(default=20, ge=1, le=100),
) -> list[ProjectActivityRead]:
    return await project_service.get_activity(
        user=current_user,
        project_id=project_id,
        limit=limit,
    )


@router.get("/{project_id}/members", response_model=list[ProjectMemberRead])
async def list_project_members(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    project_service: Annotated[ProjectService, Depends(get_project_service)],
) -> list[ProjectMemberRead]:
    members = await project_service.list_members(user=current_user, project_id=project_id)
    return [ProjectMemberRead.model_validate(m) for m in members]
    return await project_service.list_members(user=current_user, project_id=project_id)


@router.post(
    "/{project_id}/members",
    response_model=ProjectMemberRead,
    status_code=status.HTTP_201_CREATED,
)
async def add_project_member(
    project_id: uuid.UUID,
    payload: ProjectMemberCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    project_service: Annotated[ProjectService, Depends(get_project_service)],
) -> ProjectMemberRead:
    member = await project_service.add_member(
        user=current_user,
        project_id=project_id,
        payload=payload,
    )
    return ProjectMemberRead.model_validate(member)


@router.delete("/{project_id}/members/{target_user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_project_member(
    project_id: uuid.UUID,
    target_user_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    project_service: Annotated[ProjectService, Depends(get_project_service)],
) -> Response:
    await project_service.remove_member(
        user=current_user,
        project_id=project_id,
        target_user_id=target_user_id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
