"""Background async runner orchestrator, artifacts, and manual fallback executor."""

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
from app.executors.url_guard import URLGuard
from app.executors.web_executor import PlaywrightWebExecutor
from app.models.execution import Artifact, TestResult, TestRun
from app.models.testing import TestCase

# In-process cancellation registry (documented limitation in ADR-011).
_CANCEL_EVENTS: dict[uuid.UUID, asyncio.Event] = {}


class ManualSkipExecutor(TestExecutor):
    """Safely marks non-automated manual test cases as skipped during batch runs."""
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
            actual_summary="Skipped during automated batch run (manual test case).",
            actual_summary=(
                "Awaiting manual tester execution (skipped during automated batch run)."
            ),
            actual_output={"manual_pending": True},
        )


def request_run_cancellation(run_id: uuid.UUID) -> bool:
    event = _CANCEL_EVENTS.get(run_id)
    if event is not None:
        event.set()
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
    browser: str = "chromium",
) -> None:
    """Execute queued test cases in background without blocking API handlers."""
    cancel_event = asyncio.Event()
    _CANCEL_EVENTS[run_id] = cancel_event
    executors = _build_executors()
    guard = URLGuard(allow_local_targets=settings.allow_local_targets)
    storage_root = Path(settings.artifact_storage_dir).resolve()
    run_started = time.perf_counter()

    try:
        async with session_factory() as session:
            run = await session.get(TestRun, run_id)
            if run is None or run.status == "cancelled":
                return

            run.status = "running"
            run.started_at = datetime.now(UTC)
            run.total_count = len(test_case_ids)
            await session.commit()

            passed = failed = skipped = errors = 0
            passed = failed = skipped = errors = manual_pending = 0
            cancelled = False

            for case_id in test_case_ids:
                elapsed_run = time.perf_counter() - run_started
                if cancel_event.is_set():
                    cancelled = True
                    break
                if elapsed_run >= run_timeout_seconds:
                    errors += 1
                    session.add(
                        TestResult(
                            test_run_id=run_id,
                            test_case_id=case_id,
                            status="error",
                            duration_ms=0,
                            error_message=f"Run timeout cap ({run_timeout_seconds}s) reached.",
                        )
                    )
                    await session.commit()
                    break

                stmt = (
                    select(TestCase)
                    .where(TestCase.id == case_id)
                    .options(selectinload(TestCase.steps))
                )
                case = (await session.execute(stmt)).scalar_one_or_none()
                if case is None:
                    skipped += 1
                    continue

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
                        headless=headless,
                        browser=browser,
                        cancel_event=cancel_event,
                    )
                    outcome = await executor.execute(case, ctx, guard)

                result.status = outcome.status
                result.duration_ms = outcome.duration_ms
                result.error_message = outcome.error_message

                actual_payload: dict[str, object] = {
                    "expected": outcome.expected_summary,
                    "actual": outcome.actual_summary,
                    **outcome.actual_output,
                }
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

                if outcome.status == "passed":
                    passed += 1
                elif outcome.status == "failed":
                    failed += 1
                elif outcome.status == "skipped":
                    skipped += 1
                else:
                    errors += 1

                run.passed_count = passed
                run.failed_count = failed + errors
                run.skipped_count = skipped
                await session.commit()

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
    finally:
        _CANCEL_EVENTS.pop(run_id, None)
