"""REST endpoints for Requirements Management and Requirements Traceability Matrix (RTM)."""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import get_current_user, get_requirement_service
from app.models.user import User
from app.schemas.requirement import (
    RequirementCreateRequest,
    RequirementLinkRequest,
    RequirementRead,
    RequirementUpdateRequest,
    TestCaseRequirementsSyncRequest,
    TraceabilityMatrixRead,
)
from app.services.requirement_service import RequirementService
from app.services.rtm_exporter import export_rtm_csv, export_rtm_pdf

router = APIRouter(tags=["Requirements & Traceability"])


@router.get("/projects/{project_id}/requirements", response_model=dict[str, Any])
async def list_project_requirements(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[RequirementService, Depends(get_requirement_service)],
    category: Annotated[str | None, Query()] = None,
    moscow: Annotated[str | None, Query()] = None,
    req_status: Annotated[str | None, Query(alias="status")] = None,
    priority: Annotated[str | None, Query()] = None,
    owner_id: Annotated[uuid.UUID | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 50,
) -> dict[str, Any]:
    items, total = await service.list_requirements(
        user=current_user,
        project_id=project_id,
        category=category,
        moscow=moscow,
        status_filter=req_status,
        priority=priority,
        owner_id=owner_id,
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
    "/projects/{project_id}/requirements",
    response_model=RequirementRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_requirement(
    project_id: uuid.UUID,
    payload: RequirementCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[RequirementService, Depends(get_requirement_service)],
) -> RequirementRead:
    return await service.create_requirement(
        user=current_user,
        project_id=project_id,
        payload=payload,
    )


@router.get(
    "/projects/{project_id}/requirements/matrix",
    response_model=TraceabilityMatrixRead,
)
async def get_requirements_traceability_matrix(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[RequirementService, Depends(get_requirement_service)],
    category: Annotated[str | None, Query()] = None,
    moscow: Annotated[str | None, Query()] = None,
    req_status: Annotated[str | None, Query(alias="status")] = None,
    priority: Annotated[str | None, Query()] = None,
    coverage_status: Annotated[str | None, Query()] = None,
    verification_status: Annotated[str | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
) -> TraceabilityMatrixRead:
    return await service.build_traceability_matrix(
        user=current_user,
        project_id=project_id,
        category=category,
        moscow=moscow,
        status_filter=req_status,
        priority=priority,
        coverage_filter=coverage_status,
        verification_filter=verification_status,
        search=search,
    )


@router.get("/projects/{project_id}/requirements/matrix/export.csv")
async def export_rtm_matrix_csv(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[RequirementService, Depends(get_requirement_service)],
    category: Annotated[str | None, Query()] = None,
    moscow: Annotated[str | None, Query()] = None,
    req_status: Annotated[str | None, Query(alias="status")] = None,
    priority: Annotated[str | None, Query()] = None,
    coverage_status: Annotated[str | None, Query()] = None,
    verification_status: Annotated[str | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
) -> Response:
    matrix = await service.build_traceability_matrix(
        user=current_user,
        project_id=project_id,
        category=category,
        moscow=moscow,
        status_filter=req_status,
        priority=priority,
        coverage_filter=coverage_status,
        verification_filter=verification_status,
        search=search,
    )
    data = export_rtm_csv(matrix)
    return Response(
        content=data,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{matrix.project_key}-RTM.csv"'},
    )


@router.get("/projects/{project_id}/requirements/matrix/export.pdf")
async def export_rtm_matrix_pdf(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[RequirementService, Depends(get_requirement_service)],
    category: Annotated[str | None, Query()] = None,
    moscow: Annotated[str | None, Query()] = None,
    req_status: Annotated[str | None, Query(alias="status")] = None,
    priority: Annotated[str | None, Query()] = None,
    coverage_status: Annotated[str | None, Query()] = None,
    verification_status: Annotated[str | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
) -> Response:
    matrix = await service.build_traceability_matrix(
        user=current_user,
        project_id=project_id,
        category=category,
        moscow=moscow,
        status_filter=req_status,
        priority=priority,
        coverage_filter=coverage_status,
        verification_filter=verification_status,
        search=search,
    )
    data = export_rtm_pdf(matrix)
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{matrix.project_key}-RTM.pdf"'},
    )


@router.get("/requirements/{requirement_id}", response_model=RequirementRead)
async def get_requirement(
    requirement_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[RequirementService, Depends(get_requirement_service)],
) -> RequirementRead:
    return await service.get_requirement_authorized(
        user=current_user, requirement_id=requirement_id
    )


@router.patch("/requirements/{requirement_id}", response_model=RequirementRead)
async def update_requirement(
    requirement_id: uuid.UUID,
    payload: RequirementUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[RequirementService, Depends(get_requirement_service)],
) -> RequirementRead:
    return await service.update_requirement(
        user=current_user,
        requirement_id=requirement_id,
        payload=payload,
    )


@router.delete("/requirements/{requirement_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_requirement(
    requirement_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[RequirementService, Depends(get_requirement_service)],
) -> Response:
    await service.delete_requirement(user=current_user, requirement_id=requirement_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/requirements/{requirement_id}/test-cases", response_model=RequirementRead)
async def link_requirement_test_cases(
    requirement_id: uuid.UUID,
    payload: RequirementLinkRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[RequirementService, Depends(get_requirement_service)],
) -> RequirementRead:
    return await service.link_test_cases(
        user=current_user,
        requirement_id=requirement_id,
        test_case_ids=payload.test_case_ids,
    )


@router.delete(
    "/requirements/{requirement_id}/test-cases/{test_case_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def unlink_requirement_test_case(
    requirement_id: uuid.UUID,
    test_case_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[RequirementService, Depends(get_requirement_service)],
) -> Response:
    await service.unlink_test_case(
        user=current_user,
        requirement_id=requirement_id,
        test_case_id=test_case_id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/test-cases/{case_id}/requirements", response_model=list[RequirementRead])
async def list_test_case_requirements(
    case_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[RequirementService, Depends(get_requirement_service)],
) -> list[RequirementRead]:
    return await service.list_for_test_case(user=current_user, case_id=case_id)


@router.put("/test-cases/{case_id}/requirements", response_model=list[RequirementRead])
async def sync_test_case_requirements(
    case_id: uuid.UUID,
    payload: TestCaseRequirementsSyncRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[RequirementService, Depends(get_requirement_service)],
) -> list[RequirementRead]:
    return await service.sync_for_test_case(
        user=current_user,
        case_id=case_id,
        requirement_ids=payload.requirement_ids,
    )
