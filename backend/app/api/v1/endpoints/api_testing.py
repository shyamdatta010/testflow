"""Postman-inspired API Testing endpoints: collections, saved requests, execute & history."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    Settings,
    get_api_exec_rate_limiter,
    get_current_user,
    get_db_session,
    get_project_service,
    get_settings,
    get_test_case_service,
)
from app.executors.http_runner import execute_safe_http_request, sanitize_headers
from app.executors.url_guard import URLGuard
from app.models.api_testing import ApiCollection, ApiRequestHistory, ApiSavedRequest
from app.models.enums import ExecutionType, TestCaseType, TestCategory, TestPriority, TestStatus
from app.models.user import User
from app.repositories.user_repo import ActivityLogRepository
from app.schemas.api_testing import (
    ApiCollectionCreateRequest,
    ApiCollectionRead,
    ApiExecuteRequest,
    ApiExecuteResponse,
    ApiHistoryRead,
    ApiSavedRequestCreate,
    ApiSavedRequestRead,
    SaveAsTestCaseRequest,
)
from app.schemas.testing import TestCaseCreateRequest, TestCaseRead
from app.services.ai_rate_limiter import SlidingWindowRateLimiter
from app.services.project_service import ProjectService
from app.services.testing_service import TestCaseService

router = APIRouter(tags=["API Testing"])


def _safe_auth_metadata(auth_dump: dict[str, object]) -> dict[str, object]:
    """Never persist raw bearer tokens or API key secrets inside saved DB JSON."""
    auth_type = str(auth_dump.get("type", "none"))
    if auth_type == "bearer":
        return {"type": "bearer", "configured": bool(auth_dump.get("token"))}
    if auth_type == "api_key":
        return {
            "type": "api_key",
            "header_name": str(auth_dump.get("header_name") or "X-API-Key"),
            "configured": bool(auth_dump.get("value")),
        }
    return {"type": "none"}


@router.get("/projects/{project_id}/api-collections", response_model=list[ApiCollectionRead])
async def list_collections(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    project_service: Annotated[ProjectService, Depends(get_project_service)],
) -> list[ApiCollectionRead]:
    await project_service.ensure_project_write_access(user=current_user, project_id=project_id)
    stmt = (
        select(ApiCollection)
        .where(ApiCollection.project_id == project_id)
        .order_by(ApiCollection.name.asc())
    )
    rows = list((await session.execute(stmt)).scalars().all())
    return [ApiCollectionRead.model_validate(r) for r in rows]


@router.post(
    "/projects/{project_id}/api-collections",
    response_model=ApiCollectionRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_collection(
    project_id: uuid.UUID,
    payload: ApiCollectionCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    project_service: Annotated[ProjectService, Depends(get_project_service)],
) -> ApiCollectionRead:
    await project_service.ensure_project_write_access(user=current_user, project_id=project_id)
    existing = (
        await session.execute(
            select(ApiCollection).where(
                ApiCollection.project_id == project_id,
                ApiCollection.name == payload.name.strip(),
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Collection '{payload.name}' already exists in this project.",
        )
    col = ApiCollection(
        project_id=project_id,
        name=payload.name.strip(),
        description=payload.description.strip(),
        created_by=current_user.id,
    )
    session.add(col)
    await session.commit()
    await session.refresh(col)
    return ApiCollectionRead.model_validate(col)


@router.delete("/api-collections/{collection_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_collection(
    collection_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    project_service: Annotated[ProjectService, Depends(get_project_service)],
) -> Response:
    col = await session.get(ApiCollection, collection_id)
    if col is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection not found.")
    await project_service.ensure_project_write_access(user=current_user, project_id=col.project_id)
    await session.delete(col)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/projects/{project_id}/api-requests", response_model=list[ApiSavedRequestRead])
async def list_saved_requests(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    project_service: Annotated[ProjectService, Depends(get_project_service)],
) -> list[ApiSavedRequestRead]:
    await project_service.ensure_project_write_access(user=current_user, project_id=project_id)
    stmt = (
        select(ApiSavedRequest)
        .where(ApiSavedRequest.project_id == project_id)
        .order_by(ApiSavedRequest.updated_at.desc())
    )
    rows = list((await session.execute(stmt)).scalars().all())
    return [ApiSavedRequestRead.model_validate(r) for r in rows]


@router.post(
    "/projects/{project_id}/api-requests",
    response_model=ApiSavedRequestRead,
    status_code=status.HTTP_201_CREATED,
)
async def save_api_request(
    project_id: uuid.UUID,
    payload: ApiSavedRequestCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    project_service: Annotated[ProjectService, Depends(get_project_service)],
) -> ApiSavedRequestRead:
    await project_service.ensure_project_write_access(user=current_user, project_id=project_id)
    if payload.collection_id is not None:
        col = await session.get(ApiCollection, payload.collection_id)
        if col is None or col.project_id != project_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Referenced collection not found in this project.",
            )
    saved = ApiSavedRequest(
        project_id=project_id,
        collection_id=payload.collection_id,
        name=payload.name.strip(),
        method=payload.method,
        url=payload.url.strip(),
        params_json=payload.params,
        headers_json=sanitize_headers(payload.headers),
        auth_config_json=_safe_auth_metadata(payload.auth.model_dump()),
        body_json=payload.body,
        assertions_json=[a.model_dump() for a in payload.assertions],
        timeout_seconds=payload.timeout_seconds,
        created_by=current_user.id,
    )
    session.add(saved)
    await session.commit()
    await session.refresh(saved)
    return ApiSavedRequestRead.model_validate(saved)


@router.delete("/api-requests/{request_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_saved_request(
    request_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    project_service: Annotated[ProjectService, Depends(get_project_service)],
) -> Response:
    req = await session.get(ApiSavedRequest, request_id)
    if req is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Saved request not found."
        )
    await project_service.ensure_project_write_access(user=current_user, project_id=req.project_id)
    await session.delete(req)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/projects/{project_id}/api-testing/execute", response_model=ApiExecuteResponse)
async def execute_api_request(
    project_id: uuid.UUID,
    payload: ApiExecuteRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    project_service: Annotated[ProjectService, Depends(get_project_service)],
    settings: Annotated[Settings, Depends(get_settings)],
    limiter: Annotated[SlidingWindowRateLimiter, Depends(get_api_exec_rate_limiter)],
) -> ApiExecuteResponse:
    allowed, retry_after = limiter.check_and_record(f"api_exec:{current_user.id}")
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"API execution rate limit reached. Retry in {retry_after}s.",
            headers={"Retry-After": str(retry_after)},
        )
    project = await project_service.ensure_project_write_access(
        user=current_user, project_id=project_id
    )
    guard = URLGuard(allow_local_targets=settings.allow_local_targets)

    result = await execute_safe_http_request(
        method=payload.method,
        base_url=project.base_url,
        raw_url=payload.url,
        params=payload.params,
        headers=payload.headers,
        auth_config=payload.auth.model_dump(),
        json_body=payload.body,
        assertions=[a.model_dump() for a in payload.assertions],
        timeout_seconds=min(payload.timeout_seconds, settings.max_step_timeout_seconds),
        guard=guard,
    )

    passed_count = sum(1 for a in result.assertions if a.get("passed"))
    total_count = len(result.assertions)

    history = ApiRequestHistory(
        project_id=project.id,
        saved_request_id=payload.saved_request_id,
        user_id=current_user.id,
        method=payload.method,
        url=result.target_url or payload.url,
        status_code=result.status_code,
        response_time_ms=result.duration_ms,
        response_size_bytes=result.size_bytes,
        response_truncated=result.truncated,
        response_content_type=result.content_type[:120],
        response_headers_json=result.response_headers,
        response_body_preview=result.body_text[:16_000],
        assertions_json=result.assertions,
        assertions_passed=passed_count,
        assertions_total=total_count,
        error_message=result.error_message,
    )
    session.add(history)
    await session.flush()

    await ActivityLogRepository(session).record(
        user_id=current_user.id,
        action="api.request_executed",
        entity_type="project",
        entity_id=project.id,
        metadata={
            "method": payload.method,
            "status_code": result.status_code,
            "duration_ms": result.duration_ms,
        },
    )
    await session.commit()

    return ApiExecuteResponse(
        history_id=history.id,
        ok=result.ok,
        target_url=result.target_url or payload.url,
        status_code=result.status_code,
        response_time_ms=result.duration_ms,
        response_size_bytes=result.size_bytes,
        truncated=result.truncated,
        content_type=result.content_type,
        response_headers=result.response_headers,
        body_text=result.body_text,
        formatted_json=result.formatted_json,
        assertions=result.assertions,
        assertions_passed=passed_count,
        assertions_total=total_count,
        error_message=result.error_message,
    )


@router.get("/projects/{project_id}/api-history", response_model=list[ApiHistoryRead])
async def list_api_history(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    project_service: Annotated[ProjectService, Depends(get_project_service)],
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> list[ApiHistoryRead]:
    await project_service.ensure_project_write_access(user=current_user, project_id=project_id)
    stmt = (
        select(ApiRequestHistory)
        .where(ApiRequestHistory.project_id == project_id)
        .order_by(ApiRequestHistory.executed_at.desc())
        .limit(limit)
    )
    rows = list((await session.execute(stmt)).scalars().all())
    return [ApiHistoryRead.model_validate(r) for r in rows]


@router.post(
    "/projects/{project_id}/api-testing/save-as-test-case",
    response_model=TestCaseRead,
    status_code=status.HTTP_201_CREATED,
)
async def save_as_test_case(
    project_id: uuid.UUID,
    payload: SaveAsTestCaseRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    case_service: Annotated[TestCaseService, Depends(get_test_case_service)],
) -> TestCaseRead:
    """Convert a Postman-style API request directly into a reusable automated TestCase."""
    request_config = {
        "method": payload.method,
        "path": payload.url,
        "params": payload.params,
        "headers": sanitize_headers(payload.headers),
        "body": payload.body,
        "assertions": [a.model_dump() for a in payload.assertions],
    }
    return await case_service.create_case(
        user=current_user,
        project_id=project_id,
        payload=TestCaseCreateRequest(
            suite_id=payload.suite_id,
            title=payload.title,
            description=f"{payload.method} {payload.url}",
            type=TestCaseType.API,
            category=TestCategory(payload.category),
            execution_type=ExecutionType.AUTOMATED,
            priority=TestPriority(payload.priority),
            status=TestStatus.ACTIVE,
            tags=["api", payload.method.lower()],
            expected_result=payload.expected_result,
            request_config=request_config,
        ),
    )
