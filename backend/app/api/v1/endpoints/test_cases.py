"""Test Case CRUD, duplication, filtering/sorting, and CSV import/export endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, Query, Response, status
from fastapi.responses import PlainTextResponse

from app.api.deps import get_current_user, get_test_case_service
from app.models.user import User
from app.schemas.testing import (
    CsvImportResult,
    TestCaseCreateRequest,
    TestCaseRead,
    TestCaseUpdateRequest,
)
from app.services.testing_service import TestCaseService

router = APIRouter(tags=["Test Cases"])


@router.get("/projects/{project_id}/test-cases", response_model=dict[str, Any])
async def list_project_test_cases(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    case_service: Annotated[TestCaseService, Depends(get_test_case_service)],
    suite_id: Annotated[uuid.UUID | None, Query()] = None,
    case_type: Annotated[str | None, Query(alias="type")] = None,
    category: Annotated[str | None, Query()] = None,
    execution_type: Annotated[str | None, Query()] = None,
    priority: Annotated[str | None, Query()] = None,
    case_status: Annotated[str | None, Query(alias="status")] = None,
    source: Annotated[str | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
    sort_by: Annotated[str, Query()] = "created_at",
    sort_dir: Annotated[str, Query()] = "desc",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> dict[str, Any]:
    items, total = await case_service.list_cases(
        user=current_user,
        project_id=project_id,
        suite_id=suite_id,
        case_type=case_type,
        category=category,
        execution_type=execution_type,
        priority=priority,
        status_filter=case_status,
        source=source,
        search=search,
        sort_by=sort_by,
        sort_dir=sort_dir,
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
    "/projects/{project_id}/test-cases",
    response_model=TestCaseRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_test_case(
    project_id: uuid.UUID,
    payload: TestCaseCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    case_service: Annotated[TestCaseService, Depends(get_test_case_service)],
) -> TestCaseRead:
    return await case_service.create_case(
        user=current_user,
        project_id=project_id,
        payload=payload,
    )


@router.get("/projects/{project_id}/test-cases/export.csv")
async def export_test_cases_csv(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    case_service: Annotated[TestCaseService, Depends(get_test_case_service)],
) -> PlainTextResponse:
    csv_body = await case_service.export_csv(user=current_user, project_id=project_id)
    return PlainTextResponse(
        content=csv_body,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="test-cases.csv"'},
    )


@router.post("/projects/{project_id}/test-cases/import-csv", response_model=CsvImportResult)
async def import_test_cases_csv(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    case_service: Annotated[TestCaseService, Depends(get_test_case_service)],
    csv_content: Annotated[str, Body(media_type="text/plain")],
) -> CsvImportResult:
    return await case_service.import_csv(
        user=current_user,
        project_id=project_id,
        csv_text=csv_content,
    )


@router.get("/test-cases/{case_id}", response_model=TestCaseRead)
async def get_test_case(
    case_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    case_service: Annotated[TestCaseService, Depends(get_test_case_service)],
) -> TestCaseRead:
    return await case_service.get_case_authorized(user=current_user, case_id=case_id)


@router.patch("/test-cases/{case_id}", response_model=TestCaseRead)
async def update_test_case(
    case_id: uuid.UUID,
    payload: TestCaseUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    case_service: Annotated[TestCaseService, Depends(get_test_case_service)],
) -> TestCaseRead:
    return await case_service.update_case(
        user=current_user,
        case_id=case_id,
        payload=payload,
    )


@router.post(
    "/test-cases/{case_id}/duplicate",
    response_model=TestCaseRead,
    status_code=status.HTTP_201_CREATED,
)
async def duplicate_test_case(
    case_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    case_service: Annotated[TestCaseService, Depends(get_test_case_service)],
) -> TestCaseRead:
    return await case_service.duplicate_case(user=current_user, case_id=case_id)


@router.delete("/test-cases/{case_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_test_case(
    case_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    case_service: Annotated[TestCaseService, Depends(get_test_case_service)],
) -> Response:
    await case_service.delete_case(user=current_user, case_id=case_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
