"""Test Suite CRUD and execution-history endpoints."""

from __future__ import annotations

import json
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.responses import JSONResponse

from app.api.deps import get_current_user, get_suite_service, get_test_case_service
from app.models.user import User
from app.schemas.testing import (
    SuiteRunHistoryRead,
    TestSuiteCreateRequest,
    TestSuiteRead,
    TestSuiteUpdateRequest,
)
from app.services.test_case_exchange import JsonExportBundle
from app.services.testing_service import TestCaseService, TestSuiteService

router = APIRouter(tags=["Test Suites"])


@router.get("/projects/{project_id}/suites", response_model=dict[str, Any])
async def list_project_suites(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    suite_service: Annotated[TestSuiteService, Depends(get_suite_service)],
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    items, total = await suite_service.list_suites(
        user=current_user,
        project_id=project_id,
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
    "/projects/{project_id}/suites",
    response_model=TestSuiteRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_suite(
    project_id: uuid.UUID,
    payload: TestSuiteCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    suite_service: Annotated[TestSuiteService, Depends(get_suite_service)],
) -> TestSuiteRead:
    return await suite_service.create_suite(
        user=current_user,
        project_id=project_id,
        payload=payload,
    )


@router.patch("/suites/{suite_id}", response_model=TestSuiteRead)
async def update_suite(
    suite_id: uuid.UUID,
    payload: TestSuiteUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    suite_service: Annotated[TestSuiteService, Depends(get_suite_service)],
) -> TestSuiteRead:
    return await suite_service.update_suite(
        user=current_user,
        suite_id=suite_id,
        payload=payload,
    )


@router.delete("/suites/{suite_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_suite(
    suite_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    suite_service: Annotated[TestSuiteService, Depends(get_suite_service)],
) -> Response:
    await suite_service.delete_suite(user=current_user, suite_id=suite_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/suites/{suite_id}/export.json", response_model=JsonExportBundle)
async def export_suite_test_cases_json(
    suite_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    case_service: Annotated[TestCaseService, Depends(get_test_case_service)],
) -> JSONResponse:
    bundle = await case_service.export_json_suite(user=current_user, suite_id=suite_id)
    slug = (bundle.source_suite_name or "suite").lower().replace(" ", "-")[:40]
    return JSONResponse(
        content=json.loads(bundle.model_dump_json()),
        headers={"Content-Disposition": f'attachment; filename="{slug}-cases.json"'},
    )


@router.get("/suites/{suite_id}/runs", response_model=list[SuiteRunHistoryRead])
async def list_suite_runs(
    suite_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    suite_service: Annotated[TestSuiteService, Depends(get_suite_service)],
    limit: int = Query(default=20, ge=1, le=100),
) -> list[SuiteRunHistoryRead]:
    runs = await suite_service.list_suite_runs(user=current_user, suite_id=suite_id, limit=limit)
    return [SuiteRunHistoryRead.model_validate(r) for r in runs]
