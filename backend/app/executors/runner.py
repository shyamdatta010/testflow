"""Background async runner orchestrator, live SSE telemetry, artifacts & manual fallback."""

from __future__ import annotations

import asyncio
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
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

# In-process cancellation registry (documented limitation in ADR-011).
_CANCEL_EVENTS: dict[uuid.UUID, asyncio.Event] = {}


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
    """Execute queued test cases in background without blocking API handlers or SSE clients."""
    cancel_event = asyncio.Event()
    _CANCEL_EVENTS[run_id] = cancel_event
    executors = _build_executors()
    broker = get_run_event_broker()
    guard = URLGuard(allow_local_targets=settings.allow_local_targets)
    storage_root = Path(settings.artifact_storage_dir).resolve()
    run_started = time.perf_counter()

    try:
        async with session_factory() as session:
            run = await session.get(TestRun, run_id)
            if run is None or run.status == "cancelled":
                return

            total_count = len(test_case_ids)
            run.status = "running"
            run.started_at = datetime.now(UTC)
            run.total_count = total_count
            await session.commit()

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
                    await session.commit()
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
                if executor is None:
                    outcome = ExecutionOutcome(
                        status="error",
                        duration_ms=0,
                        expected_summary="Supported test type",
                        actual_summary=f"Unsupported type '{case.type}'",
                        error_message=f"No executor registered for test case type '{case.type}'.",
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
                    try:
                        async with asyncio.timeout(
                            run_timeout_seconds - (time.perf_counter() - run_started)
                        ):
                            outcome = await executor.execute(case, ctx, guard)
                    except TimeoutError:
                        outcome = ExecutionOutcome(
                            status="error",
                            duration_ms=int(
                                (time.perf_counter() - run_started - elapsed_run) * 1000
                            ),
                            expected_summary="Finish within run budget",
                            actual_summary="Timed out",
                            error_message=f"Run timeout cap ({run_timeout_seconds}s) reached.",
                        )

                result.status = outcome.status
                result.duration_ms = outcome.duration_ms
                result.error_message = outcome.error_message

                actual_payload: dict[str, object] = {
                    "expected": outcome.expected_summary,
                    "actual": outcome.actual_summary,
                    **outcome.actual_output,
                }
                if case.type == "web":
                    effective = profile or BrowserProfile(browser="chromium", headless=headless)
                    actual_payload.update(browser=effective.browser, profile=effective.model_dump())
                if actual_payload.get("manual_pending") is True:
                    manual_pending += 1

                step_artifact_map: dict[int, str] = {}
                for art in outcome.artifacts:
                    rel_name = _save_artifact_file(storage_root, art.filename_suffix, art.content)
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
                                    "elapsed_ms": int((time.perf_counter() - run_started) * 1000),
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
                await session.commit()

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
            if cancelled or cancel_event.is_set():
                run.status = "cancelled"
            elif failed > 0 or errors > 0:
                run.status = "failed"
            elif manual_pending > 0:
                run.status = "pending_manual"
            else:
                run.status = "completed"
            await session.commit()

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
    finally:
        _CANCEL_EVENTS.pop(run_id, None)
