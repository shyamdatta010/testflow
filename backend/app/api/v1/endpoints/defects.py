"""Defect Tracking REST endpoints: CRUD, lifecycle transitions, auto-draft & attachments."""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request, Response, status
from fastapi.responses import FileResponse

from app.api.deps import get_current_user, get_defect_service
from app.models.enums import DefectStatus
from app.models.user import User
from app.schemas.defect import (
    DefectAttachmentRead,
    DefectCommentCreateRequest,
    DefectCommentRead,
    DefectCreateRequest,
    DefectDetailRead,
    DefectDraftFromResultRead,
    DefectFromResultConfirmRequest,
    DefectLifecycleRead,
    DefectTransitionRequest,
    DefectUpdateRequest,
)
from app.services.defect_service import DefectService
from app.services.defect_state_machine import DEFECT_STATUS_LABELS, DefectStateMachine

router = APIRouter(tags=["Defects"])


@router.get("/defects/lifecycle", response_model=DefectLifecycleRead)
async def get_defect_lifecycle() -> DefectLifecycleRead:
    """Return the canonical defect workflow states and allowed transition map."""
    ordered = [
        DefectStatus.NEW,
        DefectStatus.OPEN,
        DefectStatus.IN_PROGRESS,
        DefectStatus.RESOLVED,
        DefectStatus.RETEST,
        DefectStatus.REOPENED,
        DefectStatus.CLOSED,
    ]
    return DefectLifecycleRead(
        states=[{"id": s.value, "label": DEFECT_STATUS_LABELS[s]} for s in ordered],
        transitions=DefectStateMachine.serialize_map(),
    )


@router.get("/projects/{project_id}/defects", response_model=dict[str, Any])
async def list_project_defects(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[DefectService, Depends(get_defect_service)],
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    severity: Annotated[str | None, Query()] = None,
    priority: Annotated[str | None, Query()] = None,
    assigned_to: Annotated[str | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 20,
) -> dict[str, Any]:
    unassigned_only = assigned_to == "unassigned"
    assignee_uuid: uuid.UUID | None = None
    if assigned_to and not unassigned_only and assigned_to != "all":
        assignee_uuid = uuid.UUID(assigned_to)

    items, total = await service.list_defects(
        user=current_user,
        project_id=project_id,
        status_filter=status_filter if status_filter and status_filter != "all" else None,
        severity=severity if severity and severity != "all" else None,
        priority=priority if priority and priority != "all" else None,
        assigned_to=assignee_uuid,
        unassigned_only=unassigned_only,
        search=search,
        page=page,
        page_size=page_size,
    )
    return {
        "items": [item.model_dump(mode="json") for item in items],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post(
    "/projects/{project_id}/defects",
    response_model=DefectDetailRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_defect(
    project_id: uuid.UUID,
    payload: DefectCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[DefectService, Depends(get_defect_service)],
) -> DefectDetailRead:
    return await service.create_defect(user=current_user, project_id=project_id, payload=payload)


@router.get("/results/{result_id}/defect-draft", response_model=DefectDraftFromResultRead)
async def get_defect_draft_from_result(
    result_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[DefectService, Depends(get_defect_service)],
) -> DefectDraftFromResultRead:
    """Preview an auto-populated defect report from a failed run (no DB write)."""
    return await service.build_draft_from_result(user=current_user, result_id=result_id)


@router.post(
    "/results/{result_id}/create-defect",
    response_model=DefectDetailRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_defect_from_result(
    result_id: uuid.UUID,
    payload: DefectFromResultConfirmRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[DefectService, Depends(get_defect_service)],
) -> DefectDetailRead:
    """Persist a user-confirmed defect generated from a failed test execution."""
    return await service.create_from_result_confirmed(
        user=current_user,
        result_id=result_id,
        payload=payload,
    )


@router.get("/defects/{defect_id}", response_model=DefectDetailRead)
async def get_defect_detail(
    defect_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[DefectService, Depends(get_defect_service)],
) -> DefectDetailRead:
    return await service.get_defect_detail(user=current_user, defect_id=defect_id)


@router.patch("/defects/{defect_id}", response_model=DefectDetailRead)
async def update_defect(
    defect_id: uuid.UUID,
    payload: DefectUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[DefectService, Depends(get_defect_service)],
) -> DefectDetailRead:
    return await service.update_defect(user=current_user, defect_id=defect_id, payload=payload)


@router.post("/defects/{defect_id}/transition", response_model=DefectDetailRead)
async def transition_defect_status(
    defect_id: uuid.UUID,
    payload: DefectTransitionRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[DefectService, Depends(get_defect_service)],
) -> DefectDetailRead:
    return await service.transition_defect(user=current_user, defect_id=defect_id, payload=payload)


@router.delete("/defects/{defect_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_defect(
    defect_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[DefectService, Depends(get_defect_service)],
) -> Response:
    await service.delete_defect(user=current_user, defect_id=defect_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/defects/{defect_id}/comments",
    response_model=DefectCommentRead,
    status_code=status.HTTP_201_CREATED,
)
async def add_defect_comment(
    defect_id: uuid.UUID,
    payload: DefectCommentCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[DefectService, Depends(get_defect_service)],
) -> DefectCommentRead:
    return await service.add_comment(user=current_user, defect_id=defect_id, payload=payload)


@router.post(
    "/defects/{defect_id}/attachments",
    response_model=DefectAttachmentRead,
    status_code=status.HTTP_201_CREATED,
)
async def upload_defect_attachment(
    defect_id: uuid.UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[DefectService, Depends(get_defect_service)],
) -> DefectAttachmentRead:
    content = await request.body()
    mime_type = request.headers.get("content-type", "application/octet-stream")
    filename = request.headers.get("x-filename", "screenshot.png")
    return await service.upload_attachment(
        user=current_user,
        defect_id=defect_id,
        filename=filename,
        mime_type=mime_type,
        content=content,
    )


@router.get("/defect-attachments/{attachment_id}")
async def download_defect_attachment(
    attachment_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[DefectService, Depends(get_defect_service)],
) -> FileResponse:
    att, path = await service.resolve_attachment_file(
        user=current_user, attachment_id=attachment_id
    )
    return FileResponse(path=path, media_type=att.mime_type)


@router.delete("/defect-attachments/{attachment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_defect_attachment(
    attachment_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[DefectService, Depends(get_defect_service)],
) -> Response:
    await service.delete_attachment(user=current_user, attachment_id=attachment_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

