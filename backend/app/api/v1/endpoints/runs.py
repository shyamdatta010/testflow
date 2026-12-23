"""Automated Test Runs, Results, Cancellation, Retry-Failed & Artifact endpoints."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy import Engine, func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from app.api.deps import (
    Settings,
    get_current_user,
    get_db_session,
    get_project_service,
    get_settings,
)
from app.executors.event_stream import (
    TERMINAL_EVENT_TYPES,
    RunStreamEvent,
    format_heartbeat,
    get_run_event_broker,
)
from app.executors.runner import (
    execute_run_job,
    register_run_task,
    request_run_cancellation,
)
from app.models.execution import Artifact, TestResult, TestRun
from app.models.testing import TestCase
from app.models.user import User
from app.repositories.user_repo import ActivityLogRepository
from app.schemas.run import (
    ArtifactRead,
    BrowserProfile,
    RunCreateRequest,
    TestResultRead,
    TestRunRead,
)
from app.services.browser_service import Attempt, check_attempts, suite_attempts
from app.services.project_service import ProjectService

router = APIRouter(tags=["Test Execution"])

# Track background tasks weakly so Python garbage collection cannot cancel them early.
_BACKGROUND_TASKS: set[asyncio.Task[None]] = set()
HEARTBEAT_SECONDS: float = 15.0


def _spawn_run_task(
    *,
    run_id: uuid.UUID,
    attempts: list[Attempt],
    session: AsyncSession,
    settings: Settings,
    step_timeout_seconds: int,
    run_timeout_seconds: int,
    headless: bool,
) -> None:
    sync_bind = session.get_bind()
    async_bind = AsyncEngine(sync_bind) if isinstance(sync_bind, Engine) else sync_bind
    session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
        bind=async_bind,  # type: ignore[arg-type]
        class_=AsyncSession,
        expire_on_commit=False,
    )
    task = asyncio.create_task(
        execute_run_job(
            run_id=run_id,
            test_case_ids=[cid for cid, _ in attempts],
            profiles=[p for _, p in attempts],
            session_factory=session_factory,
            settings=settings,
            step_timeout_seconds=step_timeout_seconds,
            run_timeout_seconds=run_timeout_seconds,
            headless=headless,
        )
    )
    register_run_task(task)


@router.post(
    "/projects/{project_id}/runs",
    response_model=TestRunRead,
    status_code=status.HTTP_202_ACCEPTED,
)
async def create_and_queue_run(
    project_id: uuid.UUID,
    payload: RunCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    project_service: Annotated[ProjectService, Depends(get_project_service)],
    settings: Annotated[Settings, Depends(get_settings)],
    idempotency_key_header: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> TestRunRead:
    project = await project_service.ensure_project_write_access(
        user=current_user, project_id=project_id
    )

    idem_key = (idempotency_key_header or payload.idempotency_key or "").strip() or None
    if idem_key is not None:
        existing = (
            await session.execute(
                select(TestRun).where(
                    TestRun.project_id == project.id,
                    TestRun.idempotency_key == idem_key,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return TestRunRead.model_validate(existing)

    # Resolve target test case IDs (single case, batch list, or suite).
    if payload.test_case_ids:
        stmt = select(TestCase.id).where(
            TestCase.project_id == project.id,
            TestCase.id.in_(payload.test_case_ids),
        )
        case_ids = list((await session.execute(stmt)).scalars().all())
    elif payload.suite_id is not None:
        stmt = (
            select(TestCase.id)
            .where(TestCase.project_id == project.id, TestCase.suite_id == payload.suite_id)
            .order_by(TestCase.code.asc())
        )
        case_ids = list((await session.execute(stmt)).scalars().all())
    else:
        stmt = (
            select(TestCase.id)
            .where(TestCase.project_id == project.id)
            .order_by(TestCase.code.asc())
            .limit(50)
        )
        case_ids = list((await session.execute(stmt)).scalars().all())

    if not case_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No executable test cases matched the selected target.",
        )

    attempts = await suite_attempts(session, case_ids, payload.profiles())
    await check_attempts(attempts)
    run = TestRun(
        project_id=project.id,
        suite_id=payload.suite_id,
        name=payload.name.strip(),
        trigger_type="manual",
        environment_url=(payload.environment_url or project.base_url).strip(),
        status="queued",
        total_count=len(attempts),
        idempotency_key=idem_key,
        max_retries=payload.max_retries,
        triggered_by=current_user.id,
    )
    session.add(run)
    await session.flush()

    await ActivityLogRepository(session).record(
        user_id=current_user.id,
        action="run.queued",
        entity_type="run",
        entity_id=run.id,
        metadata={"project_id": str(project.id), "cases": len(case_ids)},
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


@router.get("/projects/{project_id}/runs", response_model=dict[str, Any])
async def list_project_runs(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    project_service: Annotated[ProjectService, Depends(get_project_service)],
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    suite_id: Annotated[uuid.UUID | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> dict[str, Any]:
    await project_service.get_project_authorized(user=current_user, project_id=project_id)
    filters = [TestRun.project_id == project_id]
    if status_filter:
        filters.append(TestRun.status == status_filter)
    if suite_id is not None:
        filters.append(TestRun.suite_id == suite_id)

    total = int(
        (await session.execute(select(func.count(TestRun.id)).where(*filters))).scalar_one()
    )
    stmt = (
        select(TestRun)
        .where(*filters)
        .order_by(TestRun.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = list((await session.execute(stmt)).scalars().all())
    return {
        "items": [TestRunRead.model_validate(r).model_dump(mode="json") for r in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/runs/{run_id}", response_model=TestRunRead)
async def get_run(
    run_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    project_service: Annotated[ProjectService, Depends(get_project_service)],
) -> TestRunRead:
    run = await session.get(TestRun, run_id)
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test run not found.")
    await project_service.get_project_authorized(user=current_user, project_id=run.project_id)
    return TestRunRead.model_validate(run)


@router.get("/runs/{run_id}/results", response_model=list[TestResultRead])
async def get_run_results(
    run_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    project_service: Annotated[ProjectService, Depends(get_project_service)],
) -> list[TestResultRead]:
    run = await session.get(TestRun, run_id)
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test run not found.")
    await project_service.get_project_authorized(user=current_user, project_id=run.project_id)

    stmt = (
        select(TestResult, TestCase.code, TestCase.title)
        .outerjoin(TestCase, TestResult.test_case_id == TestCase.id)
        .where(TestResult.test_run_id == run_id)
        .options(selectinload(TestResult.artifacts))
        .order_by(TestResult.executed_at.asc())
    )
    rows = (await session.execute(stmt)).all()
    return [
        TestResultRead(
            id=res.id,
            test_run_id=res.test_run_id,
            test_case_id=res.test_case_id,
            test_case_code=code,
            test_case_title=title,
            status=res.status,
            duration_ms=res.duration_ms,
            error_message=res.error_message,
            actual_output=res.actual_output,
            executed_at=res.executed_at,
            artifacts=[ArtifactRead.model_validate(a) for a in res.artifacts],
        )
        for res, code, title in rows
    ]


@router.post("/runs/{run_id}/cancel", response_model=TestRunRead)
async def cancel_run(
    run_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    project_service: Annotated[ProjectService, Depends(get_project_service)],
) -> TestRunRead:
    run = await session.get(TestRun, run_id)
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test run not found.")
    await project_service.ensure_project_write_access(user=current_user, project_id=run.project_id)

    if run.status in {"completed", "failed", "cancelled"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot cancel a run already in '{run.status}' state.",
        )

    active = request_run_cancellation(run.id)
    run.status = "cancelled"
    await ActivityLogRepository(session).record(
        user_id=current_user.id,
        action="run.cancelled",
        entity_type="run",
        entity_id=run.id,
    )
    await session.commit()
    await session.refresh(run)
    if not active:
        get_run_event_broker().publish(
            run.id,
            "run.cancelled",
            {
                "run_id": str(run.id),
                "status": "cancelled",
                "total_count": run.total_count,
                "completed": run.passed_count + run.failed_count + run.skipped_count,
                "remaining": max(
                    0,
                    run.total_count - (run.passed_count + run.failed_count + run.skipped_count),
                ),
                "passed_count": run.passed_count,
                "failed_count": run.failed_count,
                "skipped_count": run.skipped_count,
                "elapsed_ms": run.duration_ms,
                "duration_ms": run.duration_ms,
                "message": "Run cancelled before execution started.",
            },
        )
    return TestRunRead.model_validate(run)


@router.get("/runs/{run_id}/events")
async def stream_run_events(
    run_id: uuid.UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    project_service: Annotated[ProjectService, Depends(get_project_service)],
    last_event_id: Annotated[str | None, Header(alias="Last-Event-ID")] = None,
) -> StreamingResponse:
    """Stream live test execution telemetry via Server-Sent Events (FR-043).

    Authenticated via Authorization header (never query params) and strictly
    authorized to project members. Execution continues uninterrupted if clients disconnect.
    """
    run = await session.get(TestRun, run_id)
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test run not found.")
    await project_service.get_project_authorized(user=current_user, project_id=run.project_id)

    try:
        parsed_last_id = max(0, int(last_event_id)) if last_event_id else 0
    except ValueError:
        parsed_last_id = 0

    snapshot_status = run.status
    snapshot_payload: dict[str, Any] = {
        "run_id": str(run.id),
        "status": run.status,
        "total_count": run.total_count,
        "completed": run.passed_count + run.failed_count + run.skipped_count,
        "remaining": max(
            0, run.total_count - (run.passed_count + run.failed_count + run.skipped_count)
        ),
        "passed_count": run.passed_count,
        "failed_count": run.failed_count,
        "skipped_count": run.skipped_count,
        "elapsed_ms": run.duration_ms,
        "duration_ms": run.duration_ms,
        "message": (
            f"Run {run.status}: {run.passed_count} passed, {run.failed_count} failed, "
            f"{run.skipped_count} skipped ({run.duration_ms} ms)."
        ),
    }

    broker = get_run_event_broker()
    queue, replay, is_finished = broker.subscribe(run_id, last_event_id=parsed_last_id)

    async def event_generator() -> AsyncIterator[str]:
        try:
            saw_terminal = False
            for ev in replay:
                if ev.event_type in TERMINAL_EVENT_TYPES:
                    saw_terminal = True
                yield ev.to_sse()

            # Already-finished run (e.g. post-restart or evicted buffer): emit DB snapshot.
            if (
                is_finished
                or snapshot_status
                in {"completed", "failed", "cancelled", "pending_manual", "interrupted"}
            ) and not saw_terminal:
                ev_type = (
                    "run.cancelled"
                    if snapshot_status == "cancelled"
                    else (
                        "run.interrupted" if snapshot_status == "interrupted" else "run.completed"
                    )
                )
                yield RunStreamEvent(
                    seq=parsed_last_id + 1,
                    event_type=ev_type,
                    timestamp=run.finished_at.isoformat()
                    if run.finished_at
                    else run.created_at.isoformat(),
                    data=snapshot_payload,
                ).to_sse()
                return

            if saw_terminal:
                return

            while True:
                if await request.is_disconnected():
                    break
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=HEARTBEAT_SECONDS)
                except TimeoutError:
                    yield format_heartbeat()
                    continue
                yield event.to_sse()
                if event.event_type in TERMINAL_EVENT_TYPES:
                    break
        except asyncio.CancelledError:
            raise
        finally:
            broker.unsubscribe(run_id, queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post(
    "/runs/{run_id}/retry-failed",
    response_model=TestRunRead,
    status_code=status.HTTP_202_ACCEPTED,
)
async def retry_failed_tests(
    run_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    project_service: Annotated[ProjectService, Depends(get_project_service)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> TestRunRead:
    original = await session.get(TestRun, run_id)
    if original is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test run not found.")
    await project_service.ensure_project_write_access(
        user=current_user, project_id=original.project_id
    )

    stmt = select(TestResult.test_case_id, TestResult.actual_output).where(
        TestResult.test_run_id == original.id,
        TestResult.status.in_(["failed", "error"]),
        TestResult.test_case_id.is_not(None),
    )
    attempts: list[Attempt] = []
    for cid, output in (await session.execute(stmt)).all():
        if cid is not None:
            data = output or {}
            profile = (
                BrowserProfile.model_validate(data.get("profile") or {"browser": data["browser"]})
                if data.get("browser")
                else None
            )
            attempts.append((cid, profile))
    await check_attempts(attempts)
    if not attempts:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No failed or errored test cases found to retry.",
        )

    retry_run = TestRun(
        project_id=original.project_id,
        suite_id=original.suite_id,
        name=f"Retry Failed — {original.name}",
        trigger_type="retry",
        environment_url=original.environment_url,
        status="queued",
        total_count=len(attempts),
        max_retries=original.max_retries,
        triggered_by=current_user.id,
    )
    session.add(retry_run)
    await session.flush()
    await ActivityLogRepository(session).record(
        user_id=current_user.id,
        action="run.retried",
        entity_type="run",
        entity_id=retry_run.id,
        metadata={"original_run_id": str(original.id), "cases": len(attempts)},
    )
    await session.commit()
    await session.refresh(retry_run)

    _spawn_run_task(
        run_id=retry_run.id,
        attempts=attempts,
        session=session,
        settings=settings,
        step_timeout_seconds=15,
        run_timeout_seconds=90,
        headless=settings.playwright_headless,
    )
    return TestRunRead.model_validate(retry_run)


@router.get("/artifacts/{artifact_id}")
async def download_artifact(
    artifact_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    project_service: Annotated[ProjectService, Depends(get_project_service)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> FileResponse:
    artifact = await session.get(Artifact, artifact_id)
    if artifact is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Artifact not found.")

    result = await session.get(TestResult, artifact.test_result_id)
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Result not found.")
    run = await session.get(TestRun, result.test_run_id)
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found.")

    await project_service.get_project_authorized(user=current_user, project_id=run.project_id)

    storage_root = Path(settings.artifact_storage_dir).resolve()
    file_path = (storage_root / artifact.storage_path).resolve()
    if not file_path.is_relative_to(storage_root) or not file_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Artifact file missing.")

    return FileResponse(path=file_path, media_type=artifact.mime_type)
