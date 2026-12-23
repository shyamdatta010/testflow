"""Reliable background async runner orchestrator, concurrency guard & restart recovery."""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from app.core.config import Settings
from app.executors.api_executor import ApiTestExecutor
from app.executors.base import ExecutionContext, ExecutionOutcome, TestExecutor
from app.executors.event_stream import get_run_event_broker
from app.executors.url_guard import URLGuard
from app.executors.web_executor import PlaywrightWebExecutor
from app.models.execution import Artifact, TestResult, TestRun
from app.models.testing import TestCase
from app.schemas.run import BrowserProfile

logger = logging.getLogger(__name__)

# In-process cancellation registry, concurrency guard, and weak task tracking.
_CANCEL_EVENTS: dict[uuid.UUID, asyncio.Event] = {}
_ACTIVE_TASKS: set[asyncio.Task[None]] = set()
_SEMAPHORES: dict[tuple[int, int], asyncio.Semaphore] = {}


def _get_run_semaphore(max_concurrent_runs: int) -> asyncio.Semaphore:
    """Return event-loop-scoped semaphore limiting concurrent background executions."""
    loop = asyncio.get_running_loop()
    limit = max(1, max_concurrent_runs)
    key = (id(loop), limit)
    sem = _SEMAPHORES.get(key)
    if sem is None:
        sem = asyncio.Semaphore(limit)
        _SEMAPHORES[key] = sem
    return sem


def register_run_task(task: asyncio.Task[None]) -> None:
    """Track an active run task for GC safety and graceful shutdown."""
    _ACTIVE_TASKS.add(task)
    task.add_done_callback(_ACTIVE_TASKS.discard)


async def cancel_active_run_tasks(timeout_seconds: float = 5.0) -> int:
    """Cooperatively cancel in-flight run tasks during server shutdown."""
    for event in list(_CANCEL_EVENTS.values()):
        event.set()
    tasks = [t for t in list(_ACTIVE_TASKS) if not t.done()]
    if not tasks:
        return 0
    for task in tasks:
        task.cancel()
    with suppress(TimeoutError):
        await asyncio.wait_for(
            asyncio.gather(*tasks, return_exceptions=True), timeout=timeout_seconds
        )
    return len(tasks)


async def recover_interrupted_runs(session_factory: async_sessionmaker[AsyncSession]) -> int:
    """Mark any runs left in 'queued' or 'running' after restart as 'interrupted'.

    Preserves already-committed test_results and never marks interrupted runs as passed.
    """
    now = datetime.now(UTC)
    broker = get_run_event_broker()
    recovered = 0
    async with session_factory() as session:
        stmt = select(TestRun).where(TestRun.status.in_(["queued", "running"]))
        stale_runs = list((await session.execute(stmt)).scalars().all())
        for run in stale_runs:
            run.status = "interrupted"
            run.finished_at = now
            run.error_message = (
                "Execution interrupted by backend restart or unexpected shutdown. "
                "Partial results (if any) were preserved."
            )
            recovered += 1
        if recovered:
            await session.commit()
            for run in stale_runs:
                broker.publish(
                    run.id,
                    "run.interrupted",
                    {
                        "run_id": str(run.id),
                        "status": "interrupted",
                        "total_count": run.total_count,
                        "completed": run.passed_count + run.failed_count + run.skipped_count,
                        "remaining": max(
                            0,
                            run.total_count
                            - (run.passed_count + run.failed_count + run.skipped_count),
                        ),
                        "passed_count": run.passed_count,
                        "failed_count": run.failed_count,
                        "skipped_count": run.skipped_count,
                        "elapsed_ms": run.duration_ms,
                        "message": run.error_message,
                    },
                )
    return recovered


class ManualSkipExecutor(TestExecutor):
    """Flags manual test cases as awaiting tester execution during automated batch runs.

    Never falsely marks a manual test case as passed or silently completed.
    """

    def supports(self, case_type: str) -> bool:
        return case_type == "manual"

    async def execute(
        self,
        test_case: TestCase,
        ctx: ExecutionContext,  # noqa: ARG002
        guard: object,  # noqa: ARG002
    ) -> ExecutionOutcome:
        return ExecutionOutcome(
            status="skipped",
            duration_ms=0,
            expected_summary=test_case.expected_result or "Manual verification",
            actual_summary=(
                "Awaiting manual tester execution (skipped during automated batch run)."
            ),
            actual_output={"manual_pending": True},
        )


def request_run_cancellation(run_id: uuid.UUID) -> bool:
    event = _CANCEL_EVENTS.get(run_id)
    if event is not None:
        event.set()
        get_run_event_broker().publish(
            run_id,
            "run.log",
            {"level": "warn", "message": "Cancellation requested; stopping after active step."},
        )
        return True
    return False


def _save_artifact_file(storage_root: Path, suffix: str, content: bytes) -> str:
    storage_root.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex}{suffix}"
    dest = (storage_root / filename).resolve()
    if not dest.is_relative_to(storage_root.resolve()):
        raise ValueError("Unsafe artifact storage path.")
    dest.write_bytes(content)
    return filename


def _build_executors() -> list[TestExecutor]:
    return [ApiTestExecutor(), PlaywrightWebExecutor(), ManualSkipExecutor()]


async def _safe_commit(session: AsyncSession) -> None:
    """Commit DB changes and rollback cleanly on database failures."""
    try:
        await session.commit()
    except SQLAlchemyError:
        with suppress(SQLAlchemyError):
            await session.rollback()
        raise


async def _execute_with_retries(
    *,
    executor: TestExecutor,
    case: TestCase,
    ctx: ExecutionContext,
    guard: URLGuard,
    max_retries: int,
    run_started: float,
    run_timeout_seconds: int,
    elapsed_run: float,
) -> tuple[ExecutionOutcome, int]:
    """Execute one test case with bounded retries for unexpected transient crashes."""
    attempts_made = 0
    for attempt in range(max_retries + 1):
        attempts_made = attempt + 1
        remaining = run_timeout_seconds - (time.perf_counter() - run_started)
        if remaining <= 0:
            return (
                ExecutionOutcome(
                    status="error",
                    duration_ms=int((time.perf_counter() - run_started - elapsed_run) * 1000),
                    expected_summary="Finish within run budget",
                    actual_summary="Timed out",
                    error_message=f"Run timeout cap ({run_timeout_seconds}s) reached.",
                ),
                attempts_made,
            )
        try:
            async with asyncio.timeout(remaining):
                outcome = await executor.execute(case, ctx, guard)
            return outcome, attempts_made
        except TimeoutError:
            return (
                ExecutionOutcome(
                    status="error",
                    duration_ms=int((time.perf_counter() - run_started - elapsed_run) * 1000),
                    expected_summary="Finish within run budget",
                    actual_summary="Timed out",
                    error_message=f"Run timeout cap ({run_timeout_seconds}s) reached.",
                ),
                attempts_made,
            )
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Executor crash for case %s (attempt %d/%d): %s",
                case.code,
                attempts_made,
                max_retries + 1,
                type(exc).__name__,
            )
            if attempt >= max_retries or (ctx.cancel_event and ctx.cancel_event.is_set()):
                return (
                    ExecutionOutcome(
                        status="error",
                        duration_ms=int((time.perf_counter() - run_started - elapsed_run) * 1000),
                        expected_summary="Execute cleanly without runner crash",
                        actual_summary="Runner exception / browser crash",
                        error_message=(
                            f"Execution crashed after {attempts_made} attempt(s): "
                            f"{type(exc).__name__}"
                        ),
                    ),
                    attempts_made,
                )
    # Unreachable defensively
    return (
        ExecutionOutcome(
            status="error",
            duration_ms=0,
            expected_summary="Execute cleanly",
            actual_summary="Exhausted retries",
            error_message="Exhausted retry budget.",
        ),
        attempts_made,
    )


async def execute_run_job(
    *,
    run_id: uuid.UUID,
    test_case_ids: list[uuid.UUID],
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
    step_timeout_seconds: int,
    run_timeout_seconds: int,
    headless: bool = True,
    profiles: list[BrowserProfile | None] | None = None,
) -> None:
    """Execute queued test cases reliably with concurrency cap, retries & cleanup."""
    cancel_event = asyncio.Event()
    _CANCEL_EVENTS[run_id] = cancel_event
    executors = _build_executors()
    broker = get_run_event_broker()
    guard = URLGuard(allow_local_targets=settings.allow_local_targets)
    storage_root = Path(settings.artifact_storage_dir).resolve()
    run_started = time.perf_counter()
    sem = _get_run_semaphore(settings.max_concurrent_runs)

    try:
        async with sem:
            if cancel_event.is_set():
                return
            async with session_factory() as session:
                run = await session.get(TestRun, run_id)
                if run is None or run.status in {"cancelled", "interrupted"}:
                    return

                total_count = len(test_case_ids)
                max_retries = min(3, max(0, run.max_retries))
                run.status = "running"
                run.started_at = datetime.now(UTC)
                run.worker_heartbeat_at = datetime.now(UTC)
                run.attempt_count += 1
                run.total_count = total_count
                await _safe_commit(session)

                broker.publish(
                    run_id,
                    "run.started",
                    {
                        "run_id": str(run_id),
                        "status": "running",
                        "total_count": total_count,
                        "completed": 0,
                        "remaining": total_count,
                        "passed_count": 0,
                        "failed_count": 0,
                        "skipped_count": 0,
                        "elapsed_ms": 0,
                        "message": f"Started execution of {total_count} test case(s).",
                    },
                )

                passed = failed = skipped = errors = manual_pending = 0
                completed = 0
                cancelled = False

                run_timeout_seconds = min(run_timeout_seconds, settings.max_run_timeout_seconds)
                for case_id, profile in zip(
                    test_case_ids, profiles or [None] * len(test_case_ids), strict=True
                ):
                    elapsed_run = time.perf_counter() - run_started
                    if cancel_event.is_set():
                        cancelled = True
                        break
                    if elapsed_run >= run_timeout_seconds:
                        errors += 1
                        completed += 1
                        run.failed_count = failed + errors
                        run.worker_heartbeat_at = datetime.now(UTC)
                        err_msg = f"Run timeout cap ({run_timeout_seconds}s) reached."
                        session.add(
                            TestResult(
                                test_run_id=run_id,
                                test_case_id=case_id,
                                status="error",
                                duration_ms=0,
                                actual_output={
                                    "browser": profile.browser,
                                    "profile": profile.model_dump(),
                                }
                                if profile
                                else None,
                                error_message=err_msg,
                            )
                        )
                        await _safe_commit(session)
                        broker.publish(
                            run_id,
                            "run.failure",
                            {
                                "test_case_id": str(case_id),
                                "status": "error",
                                "message": err_msg,
                                "elapsed_ms": int((time.perf_counter() - run_started) * 1000),
                            },
                        )
                        continue

                    stmt = (
                        select(TestCase)
                        .where(TestCase.id == case_id)
                        .options(selectinload(TestCase.steps))
                    )
                    case = (await session.execute(stmt)).scalar_one_or_none()
                    if case is None:
                        skipped += 1
                        completed += 1
                        continue

                    broker.publish(
                        run_id,
                        "case.started",
                        {
                            "test_case_id": str(case.id),
                            "test_case_code": case.code,
                            "test_case_title": case.title,
                            "case_type": case.type,
                            "completed": completed,
                            "remaining": max(0, total_count - completed),
                            "total_count": total_count,
                            "passed_count": passed,
                            "failed_count": failed + errors,
                            "skipped_count": skipped,
                            "elapsed_ms": int((time.perf_counter() - run_started) * 1000),
                            "message": f"Running {case.code}: {case.title}",
                        },
                    )

                    result = TestResult(
                        test_run_id=run_id,
                        test_case_id=case.id,
                        status="skipped",
                        duration_ms=0,
                    )
                    session.add(result)
                    await session.flush()

                    executor = next((ex for ex in executors if ex.supports(case.type)), None)
                    attempts_made = 1
                    if executor is None:
                        outcome = ExecutionOutcome(
                            status="error",
                            duration_ms=0,
                            expected_summary="Supported test type",
                            actual_summary=f"Unsupported type '{case.type}'",
                            error_message=(
                                f"No executor registered for test case type '{case.type}'."
                            ),
                        )
                    else:
                        ctx = ExecutionContext(
                            run_id=run_id,
                            result_id=result.id,
                            base_url=run.environment_url,
                            storage_dir=storage_root,
                            step_timeout_seconds=min(
                                step_timeout_seconds,
                                settings.max_step_timeout_seconds,
                            ),
                            headless=profile.headless if profile else headless,
                            browser=profile.browser if profile else "chromium",
                            width=profile.width if profile else 1280,
                            height=profile.height if profile else 720,
                            cancel_event=cancel_event,
                        )
                        outcome, attempts_made = await _execute_with_retries(
                            executor=executor,
                            case=case,
                            ctx=ctx,
                            guard=guard,
                            max_retries=max_retries,
                            run_started=run_started,
                            run_timeout_seconds=run_timeout_seconds,
                            elapsed_run=elapsed_run,
                        )

                    result.status = outcome.status
                    result.duration_ms = outcome.duration_ms
                    result.error_message = outcome.error_message

                    actual_payload: dict[str, object] = {
                        "expected": outcome.expected_summary,
                        "actual": outcome.actual_summary,
                        "retry_attempts": attempts_made,
                        **outcome.actual_output,
                    }
                    if case.type == "web":
                        effective = profile or BrowserProfile(browser="chromium", headless=headless)
                        actual_payload.update(
                            browser=effective.browser, profile=effective.model_dump()
                        )
                    if actual_payload.get("manual_pending") is True:
                        manual_pending += 1

                    step_artifact_map: dict[int, str] = {}
                    for art in outcome.artifacts:
                        rel_name = _save_artifact_file(
                            storage_root, art.filename_suffix, art.content
                        )
                        saved_art = Artifact(
                            test_result_id=result.id,
                            type=art.artifact_type,
                            storage_path=rel_name,
                            mime_type=art.mime_type,
                            size_bytes=len(art.content),
                        )
                        session.add(saved_art)
                        await session.flush()
                        if art.step_order is not None and art.artifact_type == "screenshot":
                            step_artifact_map[art.step_order] = str(saved_art.id)

                    steps_list = actual_payload.get("steps")
                    if step_artifact_map and isinstance(steps_list, list):
                        for step_entry in steps_list:
                            if isinstance(step_entry, dict):
                                s_order = step_entry.get("step")
                                if isinstance(s_order, int) and s_order in step_artifact_map:
                                    step_entry["artifact_id"] = step_artifact_map[s_order]

                    result.actual_output = actual_payload

                    if isinstance(steps_list, list):
                        for step_entry in steps_list:
                            if isinstance(step_entry, dict):
                                step_label = str(
                                    step_entry.get("action") or step_entry.get("name") or "step"
                                )
                                step_status = str(step_entry.get("status") or "done")
                                broker.publish(
                                    run_id,
                                    "step.progress",
                                    {
                                        "test_case_code": case.code,
                                        "step": step_entry.get("step"),
                                        "action": step_label,
                                        "status": step_status,
                                        "elapsed_ms": int(
                                            (time.perf_counter() - run_started) * 1000
                                        ),
                                        "message": f"[{case.code}] Step {step_entry.get('step')}: "
                                        f"{step_label} -> {step_status}",
                                    },
                                )

                    if outcome.status == "passed":
                        passed += 1
                    elif outcome.status == "failed":
                        failed += 1
                    elif outcome.status == "skipped":
                        skipped += 1
                    else:
                        errors += 1
                    completed += 1

                    run.passed_count = passed
                    run.failed_count = failed + errors
                    run.skipped_count = skipped
                    run.worker_heartbeat_at = datetime.now(UTC)
                    await _safe_commit(session)

                    elapsed_ms = int((time.perf_counter() - run_started) * 1000)
                    broker.publish(
                        run_id,
                        "case.completed",
                        {
                            "test_case_id": str(case.id),
                            "test_case_code": case.code,
                            "test_case_title": case.title,
                            "status": outcome.status,
                            "duration_ms": outcome.duration_ms,
                            "error_message": outcome.error_message,
                            "completed": completed,
                            "remaining": max(0, total_count - completed),
                            "total_count": total_count,
                            "passed_count": passed,
                            "failed_count": failed + errors,
                            "skipped_count": skipped,
                            "elapsed_ms": elapsed_ms,
                            "message": f"{case.code} finished: {outcome.status.upper()} "
                            f"({outcome.duration_ms} ms)",
                        },
                    )
                    if outcome.status in {"failed", "error"}:
                        broker.publish(
                            run_id,
                            "run.failure",
                            {
                                "test_case_id": str(case.id),
                                "test_case_code": case.code,
                                "test_case_title": case.title,
                                "status": outcome.status,
                                "message": outcome.error_message or outcome.actual_summary,
                                "elapsed_ms": elapsed_ms,
                            },
                        )

                run.duration_ms = int((time.perf_counter() - run_started) * 1000)
                run.finished_at = datetime.now(UTC)
                run.worker_heartbeat_at = datetime.now(UTC)
                if cancelled or cancel_event.is_set():
                    run.status = "cancelled"
                elif failed > 0 or errors > 0:
                    run.status = "failed"
                elif manual_pending > 0:
                    run.status = "pending_manual"
                else:
                    run.status = "completed"
                await _safe_commit(session)

                terminal_event = "run.cancelled" if run.status == "cancelled" else "run.completed"
                broker.publish(
                    run_id,
                    terminal_event,
                    {
                        "run_id": str(run_id),
                        "status": run.status,
                        "total_count": total_count,
                        "completed": completed,
                        "remaining": max(0, total_count - completed),
                        "passed_count": passed,
                        "failed_count": failed + errors,
                        "skipped_count": skipped,
                        "elapsed_ms": run.duration_ms,
                        "duration_ms": run.duration_ms,
                        "message": (
                            f"Run {run.status}: {passed} passed, {failed + errors} failed/error, "
                            f"{skipped} skipped ({run.duration_ms} ms)."
                        ),
                    },
                )
    except asyncio.CancelledError:
        with suppress(SQLAlchemyError):
            async with session_factory() as err_session:
                r = await err_session.get(TestRun, run_id)
                if r is not None and r.status in {"queued", "running"}:
                    r.status = "interrupted"
                    r.finished_at = datetime.now(UTC)
                    r.error_message = "Run task cancelled during server shutdown."
                    await err_session.commit()
        broker.publish(
            run_id,
            "run.interrupted",
            {
                "run_id": str(run_id),
                "status": "interrupted",
                "message": "Run task cancelled during server shutdown.",
            },
        )
        raise
    except Exception as exc:  # noqa: BLE001
        logger.exception("Run %s aborted due to unhandled error: %s", run_id, type(exc).__name__)
        with suppress(SQLAlchemyError):
            async with session_factory() as err_session:
                r = await err_session.get(TestRun, run_id)
                if r is not None and r.status in {"queued", "running"}:
                    r.status = "interrupted"
                    r.finished_at = datetime.now(UTC)
                    r.error_message = f"Run aborted by internal error: {type(exc).__name__}"
                    await err_session.commit()
        broker.publish(
            run_id,
            "run.interrupted",
            {
                "run_id": str(run_id),
                "status": "interrupted",
                "message": f"Run aborted by internal error: {type(exc).__name__}",
            },
        )
    finally:
        _CANCEL_EVENTS.pop(run_id, None)
