"""Fault-injection & reliability recovery tests for TestFlow's async execution engine."""

from __future__ import annotations

import asyncio
import uuid

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.executors.base import ExecutionOutcome
from app.executors.event_stream import get_run_event_broker
from app.executors.runner import (
    _CANCEL_EVENTS,
    _execute_with_retries,
    execute_run_job,
    recover_interrupted_runs,
)
from app.executors.url_guard import URLGuard
from app.models.execution import TestRun
from app.models.testing import TestCase
from app.models.user import User


async def _register_login(client: AsyncClient, email: str, name: str) -> tuple[str, str]:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPass1", "full_name": name, "role": "tester"},
    )
    tok = (
        await client.post("/api/v1/auth/login", json={"email": email, "password": "StrongPass1"})
    ).json()["access_token"]
    return reg.json()["id"], tok


async def test_restart_recovery_marks_stale_runs_interrupted_never_passed(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user_id, tok = await _register_login(client, "rel_rec@testflow.org", "Recovery User")
    headers = {"Authorization": f"Bearer {tok}"}
    proj_id = (
        await client.post(
            "/api/v1/projects",
            headers=headers,
            json={"name": "RelProj", "key": "RELP", "base_url": "http://127.0.0.1:8000"},
        )
    ).json()["id"]
    user = await db_session.get(User, uuid.UUID(user_id))
    assert user is not None

    stale_queued = TestRun(
        project_id=uuid.UUID(proj_id),
        name="Stale Queued",
        trigger_type="manual",
        environment_url="http://127.0.0.1:8000",
        status="queued",
        total_count=2,
        triggered_by=user.id,
    )
    stale_running = TestRun(
        project_id=uuid.UUID(proj_id),
        name="Stale Running",
        trigger_type="manual",
        environment_url="http://127.0.0.1:8000",
        status="running",
        total_count=3,
        passed_count=1,
        triggered_by=user.id,
    )
    already_done = TestRun(
        project_id=uuid.UUID(proj_id),
        name="Already Done",
        trigger_type="manual",
        environment_url="http://127.0.0.1:8000",
        status="completed",
        total_count=1,
        passed_count=1,
        triggered_by=user.id,
    )
    db_session.add_all([stale_queued, stale_running, already_done])
    await db_session.commit()
    q_id, r_id, d_id = stale_queued.id, stale_running.id, already_done.id

    broker = get_run_event_broker()
    broker.clear_run(q_id)
    broker.clear_run(r_id)

    bind = db_session.bind
    assert bind is not None
    session_factory = async_sessionmaker(bind=bind, class_=AsyncSession, expire_on_commit=False)  # type: ignore[arg-type]

    recovered = await recover_interrupted_runs(session_factory)
    assert recovered == 2

    db_session.expire_all()
    q_after = await db_session.get(TestRun, q_id)
    r_after = await db_session.get(TestRun, r_id)
    d_after = await db_session.get(TestRun, d_id)
    assert q_after is not None and q_after.status == "interrupted"
    assert r_after is not None and r_after.status == "interrupted"
    assert r_after.error_message and "restart" in r_after.error_message.lower()
    assert r_after.passed_count == 1  # partial result preserved, NOT marked completed
    assert d_after is not None and d_after.status == "completed"

    # SSE terminal event published for interrupted run
    assert any(e.event_type == "run.interrupted" for e in broker.buffered_events(r_id))


async def test_idempotency_key_prevents_duplicate_execution_requests(
    client: AsyncClient,
) -> None:
    _, tok = await _register_login(client, "rel_idem@testflow.org", "Idem User")
    headers = {"Authorization": f"Bearer {tok}"}
    proj_id = (
        await client.post(
            "/api/v1/projects",
            headers=headers,
            json={"name": "IdemProj", "key": "IDEM", "base_url": "http://127.0.0.1:8000"},
        )
    ).json()["id"]
    case = (
        await client.post(
            f"/api/v1/projects/{proj_id}/test-cases",
            headers=headers,
            json={"title": "Manual check", "type": "manual", "execution_type": "manual"},
        )
    ).json()

    r1 = await client.post(
        f"/api/v1/projects/{proj_id}/runs",
        headers={**headers, "Idempotency-Key": "dedupe-key-001"},
        json={
            "name": "Idempotent Run",
            "test_case_ids": [case["id"]],
            "max_retries": 2,
        },
    )
    assert r1.status_code == 202
    r2 = await client.post(
        f"/api/v1/projects/{proj_id}/runs",
        headers={**headers, "Idempotency-Key": "dedupe-key-001"},
        json={
            "name": "Idempotent Run Duplicate",
            "test_case_ids": [case["id"]],
        },
    )
    assert r2.status_code == 202
    assert r1.json()["id"] == r2.json()["id"]
    assert r1.json()["max_retries"] == 2

    # Allow background task to finish cleanly
    await asyncio.sleep(0.1)


async def test_controlled_retry_on_browser_crash_and_exhaustion() -> None:
    calls = {"count": 0}

    class FlakyCrashExecutor:
        def supports(self, case_type: str) -> bool:
            return case_type == "web"

        async def execute(self, *_args: object, **_kwargs: object) -> ExecutionOutcome:
            calls["count"] += 1
            if calls["count"] == 1:
                raise RuntimeError("Simulated Playwright TargetClosedError crash")
            return ExecutionOutcome(
                status="passed",
                duration_ms=10,
                expected_summary="OK",
                actual_summary="Recovered on retry",
            )

    class AlwaysCrashExecutor:
        def supports(self, case_type: str) -> bool:
            return case_type == "web"

        async def execute(self, *_args: object, **_kwargs: object) -> ExecutionOutcome:
            raise RuntimeError("Persistent browser crash")

    fake_case = TestCase(
        project_id=uuid.uuid4(),
        code="REL-TC-001",
        title="Crash test",
        type="web",
        category="functional",
        execution_type="automated",
        priority="high",
        status="active",
        source="manual",
        created_by=uuid.uuid4(),
    )

    import time
    from pathlib import Path

    from app.executors.base import ExecutionContext

    ctx = ExecutionContext(
        run_id=uuid.uuid4(),
        result_id=uuid.uuid4(),
        base_url="http://127.0.0.1:8000",
        storage_dir=Path("./storage"),
        step_timeout_seconds=5,
        headless=True,
    )
    guard = URLGuard(allow_local_targets=True)

    # 1. Transient crash recovers on attempt 2
    outcome, attempts = await _execute_with_retries(
        executor=FlakyCrashExecutor(),  # type: ignore[arg-type]
        case=fake_case,
        ctx=ctx,
        guard=guard,
        max_retries=2,
        run_started=time.perf_counter(),
        run_timeout_seconds=30,
        elapsed_run=0.0,
    )
    assert outcome.status == "passed"
    assert attempts == 2

    # 2. Persistent crash exhausts retries -> status='error', NEVER 'passed'
    outcome2, attempts2 = await _execute_with_retries(
        executor=AlwaysCrashExecutor(),  # type: ignore[arg-type]
        case=fake_case,
        ctx=ctx,
        guard=guard,
        max_retries=1,
        run_started=time.perf_counter(),
        run_timeout_seconds=30,
        elapsed_run=0.0,
    )
    assert outcome2.status == "error"
    assert attempts2 == 2
    assert outcome2.error_message and "RuntimeError" in outcome2.error_message


async def test_cancellation_cleans_up_cancel_registry(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user_id, tok = await _register_login(client, "rel_cancel@testflow.org", "Cancel User")
    headers = {"Authorization": f"Bearer {tok}"}
    proj_id = (
        await client.post(
            "/api/v1/projects",
            headers=headers,
            json={"name": "CancelProj", "key": "CNCL", "base_url": "http://127.0.0.1:8000"},
        )
    ).json()["id"]
    user = await db_session.get(User, uuid.UUID(user_id))
    assert user is not None

    run = TestRun(
        project_id=uuid.UUID(proj_id),
        name="Pre-cancelled",
        trigger_type="manual",
        environment_url="http://127.0.0.1:8000",
        status="cancelled",
        total_count=1,
        triggered_by=user.id,
    )
    db_session.add(run)
    await db_session.commit()
    run_id = run.id

    bind = db_session.bind
    assert bind is not None
    session_factory = async_sessionmaker(bind=bind, class_=AsyncSession, expire_on_commit=False)  # type: ignore[arg-type]
    await execute_run_job(
        run_id=run_id,
        test_case_ids=[],
        session_factory=session_factory,
        settings=get_settings(),
        step_timeout_seconds=5,
        run_timeout_seconds=30,
    )
    # Registry is always cleaned up in finally
    assert run_id not in _CANCEL_EVENTS
