"""REST endpoints for Manual Test Execution sessions, step outcomes & evidence."""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request, Response, status
from fastapi.responses import FileResponse

from app.api.deps import get_current_user, get_manual_execution_service
from app.models.user import User
from app.schemas.manual_execution import (
    ManualDefectFromStepRequest,
    ManualEvidenceRead,
    ManualSessionCompleteRequest,
    ManualSessionCreateRequest,
    ManualSessionDetailRead,
    ManualSessionNotesRequest,
    ManualStepUpdateRequest,
)
from app.services.manual_execution_service import ManualExecutionService

router = APIRouter(tags=["Manual Execution"])


@router.post(
    "/projects/{project_id}/manual-sessions",
    response_model=ManualSessionDetailRead,
    status_code=status.HTTP_201_CREATED,
)
async def start_manual_session(
    project_id: uuid.UUID,
    payload: ManualSessionCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ManualExecutionService, Depends(get_manual_execution_service)],
) -> ManualSessionDetailRead:
    return await service.start_session(user=current_user, project_id=project_id, payload=payload)


@router.get("/projects/{project_id}/manual-sessions", response_model=dict[str, Any])
async def list_manual_sessions(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ManualExecutionService, Depends(get_manual_execution_service)],
    test_case_id: Annotated[uuid.UUID | None, Query()] = None,
    session_status: Annotated[str | None, Query(alias="status")] = None,
    final_result: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> dict[str, Any]:
    items, total = await service.list_sessions(
        user=current_user,
        project_id=project_id,
        test_case_id=test_case_id,
        status_filter=session_status,
        final_result=final_result,
        page=page,
        page_size=page_size,
    )
    return {
        "items": [i.model_dump(mode="json") for i in items],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/manual-sessions/{session_id}", response_model=ManualSessionDetailRead)
async def get_manual_session(
    session_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ManualExecutionService, Depends(get_manual_execution_service)],
) -> ManualSessionDetailRead:
    return await service.get_session(user=current_user, session_id=session_id)


@router.patch(
    "/manual-sessions/{session_id}/steps/{step_id}",
    response_model=ManualSessionDetailRead,
)
async def update_manual_step(
    session_id: uuid.UUID,
    step_id: uuid.UUID,
    payload: ManualStepUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ManualExecutionService, Depends(get_manual_execution_service)],
) -> ManualSessionDetailRead:
    return await service.update_step(
        user=current_user,
        session_id=session_id,
        step_id=step_id,
        payload=payload,
    )


@router.patch("/manual-sessions/{session_id}/notes", response_model=ManualSessionDetailRead)
async def update_manual_notes(
    session_id: uuid.UUID,
    payload: ManualSessionNotesRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ManualExecutionService, Depends(get_manual_execution_service)],
) -> ManualSessionDetailRead:
    return await service.update_notes(
        user=current_user, session_id=session_id, notes=payload.notes
    )


@router.post("/manual-sessions/{session_id}/pause", response_model=ManualSessionDetailRead)
async def pause_manual_session(
    session_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ManualExecutionService, Depends(get_manual_execution_service)],
) -> ManualSessionDetailRead:
    return await service.pause_session(user=current_user, session_id=session_id)


@router.post("/manual-sessions/{session_id}/resume", response_model=ManualSessionDetailRead)
async def resume_manual_session(
    session_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ManualExecutionService, Depends(get_manual_execution_service)],
) -> ManualSessionDetailRead:
    return await service.resume_session(user=current_user, session_id=session_id)


@router.post("/manual-sessions/{session_id}/cancel", response_model=ManualSessionDetailRead)
async def cancel_manual_session(
    session_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ManualExecutionService, Depends(get_manual_execution_service)],
) -> ManualSessionDetailRead:
    return await service.cancel_session(user=current_user, session_id=session_id)


@router.post("/manual-sessions/{session_id}/complete", response_model=ManualSessionDetailRead)
async def complete_manual_session(
    session_id: uuid.UUID,
    payload: ManualSessionCompleteRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ManualExecutionService, Depends(get_manual_execution_service)],
) -> ManualSessionDetailRead:
    return await service.complete_session(
        user=current_user, session_id=session_id, payload=payload
    )


@router.post(
    "/manual-sessions/{session_id}/retest",
    response_model=ManualSessionDetailRead,
    status_code=status.HTTP_201_CREATED,
)
async def retest_manual_session(
    session_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ManualExecutionService, Depends(get_manual_execution_service)],
) -> ManualSessionDetailRead:
    return await service.retest_session(user=current_user, session_id=session_id)


@router.post(
    "/manual-sessions/{session_id}/evidence",
    response_model=ManualEvidenceRead,
    status_code=status.HTTP_201_CREATED,
)
async def upload_manual_evidence(
    session_id: uuid.UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ManualExecutionService, Depends(get_manual_execution_service)],
    step_result_id: Annotated[uuid.UUID | None, Query()] = None,
) -> ManualEvidenceRead:
    content = await request.body()
    mime_type = request.headers.get("content-type", "application/octet-stream")
    filename = request.headers.get("x-filename", "evidence.png")
    return await service.upload_evidence(
        user=current_user,
        session_id=session_id,
        step_result_id=step_result_id,
        filename=filename,
        mime_type=mime_type,
        content=content,
    )


@router.get("/manual-evidence/{evidence_id}")
async def download_manual_evidence(
    evidence_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ManualExecutionService, Depends(get_manual_execution_service)],
) -> FileResponse:
    file_path, ev = await service.get_evidence_file(user=current_user, evidence_id=evidence_id)
    return FileResponse(path=file_path, media_type=ev.mime_type)


@router.delete("/manual-evidence/{evidence_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_manual_evidence(
    evidence_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ManualExecutionService, Depends(get_manual_execution_service)],
) -> Response:
    await service.delete_evidence(user=current_user, evidence_id=evidence_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/manual-sessions/{session_id}/steps/{step_id}/create-defect",
    status_code=status.HTTP_201_CREATED,
)
async def create_defect_from_manual_step(
    session_id: uuid.UUID,
    step_id: uuid.UUID,
    payload: ManualDefectFromStepRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ManualExecutionService, Depends(get_manual_execution_service)],
) -> dict[str, Any]:
    return await service.create_defect_from_step(
        user=current_user,
        session_id=session_id,
        step_id=step_id,
        payload=payload,
    )
