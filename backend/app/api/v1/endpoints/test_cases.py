"""Test Case CRUD, duplication, filtering/sorting, and CSV + versioned JSON import/export."""

from __future__ import annotations

import json
import uuid
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import JSONResponse, PlainTextResponse

from app.api.deps import get_current_user, get_test_case_service
from app.core.exceptions import error_payload
from app.models.user import User
from app.schemas.testing import (
    CsvImportResult,
    TestCaseCreateRequest,
    TestCaseRead,
    TestCaseUpdateRequest,
)
from app.services.test_case_exchange import (
    CSV_EXAMPLE_TEMPLATE,
    MAX_IMPORT_BYTES,
    BulkExportRequest,
    JsonExportBundle,
    JsonImportPreviewResult,
    JsonImportResult,
    build_json_example_template,
)
from app.services.testing_service import TestCaseService

router = APIRouter(tags=["Test Cases"])


def _parse_uuid_list(raw: str | None) -> list[uuid.UUID] | None:
    if not raw or not raw.strip():
        return None
    try:
        return [uuid.UUID(part.strip()) for part in raw.split(",") if part.strip()]
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Query parameter 'ids' must be comma-separated UUID values.",
        ) from exc


@router.get("/test-cases/templates/json")
async def download_json_template() -> JSONResponse:
    """Downloadable versioned JSON example template (manual, API & web cases; zero secrets)."""
    return JSONResponse(
        content=build_json_example_template(),
        headers={"Content-Disposition": 'attachment; filename="testflow-cases-template.json"'},
    )


@router.get("/test-cases/templates/csv")
async def download_csv_template() -> PlainTextResponse:
    """Downloadable CSV example template matching TestFlow CSV import columns."""
    return PlainTextResponse(
        content=CSV_EXAMPLE_TEMPLATE,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="testflow-cases-template.csv"'},
    )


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
    suite_id: Annotated[uuid.UUID | None, Query()] = None,
    ids: Annotated[str | None, Query()] = None,
) -> PlainTextResponse:
    csv_body = await case_service.export_csv(
        user=current_user,
        project_id=project_id,
        suite_id=suite_id,
        case_ids=_parse_uuid_list(ids),
    )
    return PlainTextResponse(
        content=csv_body,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="test-cases.csv"'},
    )


@router.get("/projects/{project_id}/test-cases/export.json", response_model=JsonExportBundle)
async def export_test_cases_json(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    case_service: Annotated[TestCaseService, Depends(get_test_case_service)],
    suite_id: Annotated[uuid.UUID | None, Query()] = None,
    ids: Annotated[str | None, Query()] = None,
) -> JSONResponse:
    bundle = await case_service.export_json_project(
        user=current_user,
        project_id=project_id,
        suite_id=suite_id,
        case_ids=_parse_uuid_list(ids),
    )
    fname = f"{bundle.source_project_key.lower()}-test-cases.json"
    return JSONResponse(
        content=json.loads(bundle.model_dump_json()),
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@router.post("/projects/{project_id}/test-cases/export-bulk.json", response_model=JsonExportBundle)
async def export_bulk_test_cases_json(
    project_id: uuid.UUID,
    payload: BulkExportRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    case_service: Annotated[TestCaseService, Depends(get_test_case_service)],
) -> JSONResponse:
    try:
        parsed_ids = [uuid.UUID(cid) for cid in payload.test_case_ids]
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="test_case_ids must contain valid UUIDs.",
        ) from exc
    bundle = await case_service.export_json_project(
        user=current_user,
        project_id=project_id,
        case_ids=parsed_ids,
    )
    fname = f"{bundle.source_project_key.lower()}-selected-cases.json"
    return JSONResponse(
        content=json.loads(bundle.model_dump_json()),
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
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


@router.post(
    "/projects/{project_id}/test-cases/import-json/preview",
    response_model=JsonImportPreviewResult,
)
async def preview_import_test_cases_json(
    project_id: uuid.UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    case_service: Annotated[TestCaseService, Depends(get_test_case_service)],
) -> JsonImportPreviewResult:
    raw = await request.body()
    if len(raw) > MAX_IMPORT_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Import file exceeds the {MAX_IMPORT_BYTES // (1024 * 1024)} MiB limit.",
        )
    return await case_service.preview_json_import(
        user=current_user,
        project_id=project_id,
        raw_bytes=raw,
    )


@router.post("/projects/{project_id}/test-cases/import-json", response_model=JsonImportResult)
async def import_test_cases_json(
    project_id: uuid.UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    case_service: Annotated[TestCaseService, Depends(get_test_case_service)],
    atomic: Annotated[bool, Query()] = True,
    duplicate_strategy: Annotated[Literal["skip", "create_new"], Query()] = "skip",
) -> Response:
    raw = await request.body()
    if len(raw) > MAX_IMPORT_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Import file exceeds the {MAX_IMPORT_BYTES // (1024 * 1024)} MiB limit.",
        )
    ok, result = await case_service.import_json(
        user=current_user,
        project_id=project_id,
        raw_bytes=raw,
        atomic=atomic,
        duplicate_strategy=duplicate_strategy,
    )
    if not ok:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=error_payload(
                code="IMPORT_VALIDATION_FAILED",
                message=(
                    f"Atomic import rolled back: {result.failed_count} invalid test case(s). "
                    "Zero records were saved."
                ),
                details=result.model_dump(mode="json"),
            ),
        )
    return JSONResponse(status_code=status.HTTP_200_OK, content=result.model_dump(mode="json"))


@router.get("/test-cases/{case_id}/export.json", response_model=JsonExportBundle)
async def export_single_test_case_json(
    case_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    case_service: Annotated[TestCaseService, Depends(get_test_case_service)],
) -> JSONResponse:
    bundle = await case_service.export_json_single(user=current_user, case_id=case_id)
    code = bundle.test_cases[0].code if bundle.test_cases and bundle.test_cases[0].code else "case"
    return JSONResponse(
        content=json.loads(bundle.model_dump_json()),
        headers={"Content-Disposition": f'attachment; filename="{code.lower()}.json"'},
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
