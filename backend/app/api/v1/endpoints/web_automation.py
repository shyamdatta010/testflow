"""Web Automation endpoints: action catalog, step validation, and browser runs."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import (
    Settings,
    get_current_user,
    get_db_session,
    get_project_service,
    get_settings,
)
from app.api.v1.endpoints.runs import _spawn_run_task
from app.executors.url_guard import URLGuard
from app.executors.web_actions import (
    serialize_action_catalog,
    validate_web_steps,
)
from app.executors.web_executor import browser_catalog
from app.models.execution import TestRun
from app.models.testing import TestCase
from app.models.user import User
from app.repositories.user_repo import ActivityLogRepository
from app.schemas.run import TestRunRead
from app.schemas.web_automation import (
    WebActionCatalogRead,
    WebExecuteRequest,
    WebValidateRequest,
    WebValidateResponse,
    WebValidationIssue,
)
from app.services.browser_service import Attempt, check_attempts
from app.services.project_service import ProjectService

router = APIRouter(tags=["Web Automation"])


@router.get("/web-automation/actions", response_model=WebActionCatalogRead)
async def get_web_action_catalog() -> WebActionCatalogRead:
    """Return validated low-code Playwright actions and supported browser engines."""
    return WebActionCatalogRead.model_validate(
        {
            "actions": serialize_action_catalog(),
            "browsers": await browser_catalog(),
        }
    )


@router.post(
    "/projects/{project_id}/web-automation/validate",
    response_model=WebValidateResponse,
)
async def validate_web_automation_steps(
    project_id: uuid.UUID,
    payload: WebValidateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    project_service: Annotated[ProjectService, Depends(get_project_service)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> WebValidateResponse:
    project = await project_service.ensure_project_write_access(
        user=current_user, project_id=project_id
    )
    base_url = (payload.environment_url or project.base_url).strip()
    guard = URLGuard(allow_local_targets=settings.allow_local_targets)
    issues = validate_web_steps(
        payload.steps,
        base_url=base_url,
        guard=guard,
        enforce_same_origin=True,
    )
    return WebValidateResponse(
        valid=len(issues) == 0,
        authorized_origin=project.base_url,
        issues=[WebValidationIssue.model_validate(i) for i in issues],
    )


@router.post(
    "/projects/{project_id}/web-automation/execute",
    response_model=TestRunRead,
    status_code=status.HTTP_202_ACCEPTED,
)
async def execute_web_automation_case(
    project_id: uuid.UUID,
    payload: WebExecuteRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    project_service: Annotated[ProjectService, Depends(get_project_service)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> TestRunRead:
    project = await project_service.ensure_project_write_access(
        user=current_user, project_id=project_id
    )
    stmt = (
        select(TestCase)
        .where(TestCase.id == payload.test_case_id, TestCase.project_id == project.id)
        .options(selectinload(TestCase.steps))
    )
    test_case = (await session.execute(stmt)).scalar_one_or_none()
    if test_case is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Web test case not found in this project.",
        )
    if test_case.type != "web":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only test cases of type 'web' can be executed from Web Automation.",
        )

    guard = URLGuard(allow_local_targets=settings.allow_local_targets)
    issues = validate_web_steps(
        sorted(test_case.steps, key=lambda s: s.step_order),
        base_url=project.base_url,
        guard=guard,
        enforce_same_origin=True,
    )
    if issues:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Step validation failed: {issues[0]['message']}",
        )

    attempts: list[Attempt] = [(test_case.id, p) for p in payload.profiles()]
    await check_attempts(attempts)
    run = TestRun(
        project_id=project.id,
        suite_id=test_case.suite_id,
        name=(payload.run_name or f"Web Run — {test_case.code}").strip()[:160],
        trigger_type="web_builder",
        environment_url=project.base_url,
        status="queued",
        total_count=len(attempts),
        triggered_by=current_user.id,
    )
    session.add(run)
    await session.flush()

    await ActivityLogRepository(session).record(
        user_id=current_user.id,
        action="web_automation.run_queued",
        entity_type="run",
        entity_id=run.id,
        metadata={
            "project_id": str(project.id),
            "test_case_code": test_case.code,
            "browsers": [p.model_dump() for p in payload.profiles()],
        },
    )
    await session.commit()
    await session.refresh(run)

    _spawn_run_task(
        run_id=run.id,
        attempts=attempts,
        session=session,
        settings=settings,
        step_timeout_seconds=payload.step_timeout_seconds,
        run_timeout_seconds=payload.run_timeout_seconds,
        headless=payload.headless,
    )
    return TestRunRead.model_validate(run)
