"""Unit and integration tests for Manual Test Execution & Mixed Suite semantics."""

from __future__ import annotations

import asyncio
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import Engine
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.executors.runner import ManualSkipExecutor, execute_run_job
from app.models.execution import TestResult, TestRun
from app.models.testing import TestCase
from app.services.manual_execution_service import calculate_manual_final_result

VALID_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00"
    b"\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
)


def test_calculate_manual_final_result_rules() -> None:
    assert calculate_manual_final_result(["passed", "failed", "blocked"]) == "failed"
    assert calculate_manual_final_result(["passed", "blocked", "skipped"]) == "blocked"
    assert calculate_manual_final_result(["passed", "skipped"]) == "passed"
    assert calculate_manual_final_result(["passed", "passed"]) == "passed"
    assert calculate_manual_final_result(["passed", "pending"]) == "skipped"
    assert calculate_manual_final_result(["skipped", "skipped"]) == "skipped"
    assert calculate_manual_final_result([]) == "skipped"


@pytest.mark.asyncio
async def test_manual_skip_executor_flags_manual_pending() -> None:
    ex = ManualSkipExecutor()
    assert ex.supports("manual") is True
    assert ex.supports("api") is False
    tc = TestCase(
        project_id=uuid.uuid4(),
        code="MAN-TC-001",
        title="Manual check",
        type="manual",
        execution_type="manual",
        expected_result="Works visually",
        created_by=uuid.uuid4(),
    )
    outcome = await ex.execute(tc, None, None)  # type: ignore[arg-type]
    assert outcome.status == "skipped"
    assert outcome.actual_output.get("manual_pending") is True


async def _register_login(
    client: AsyncClient, email: str, pw: str, name: str
) -> tuple[str, dict[str, str]]:
    r = await client.post(
        "/api/v1/auth/register", json={"email": email, "password": pw, "full_name": name}
    )
    assert r.status_code == 201
    lg = await client.post("/api/v1/auth/login", json={"email": email, "password": pw})
    assert lg.status_code == 200
    return r.json()["id"], {"Authorization": f"Bearer {lg.json()['access_token']}"}


@pytest.mark.asyncio
async def test_manual_execution_full_lifecycle_evidence_defect_and_rtm(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    _, owner_hdr = await _register_login(
        client, "manual.qa@demo.testflow.org", "ManualQa!2026", "Manual QA"
    )
    _, outsider_hdr = await _register_login(
        client, "manual.out@demo.testflow.org", "ManualOut!2026", "Manual Out"
    )

    proj = await client.post(
        "/api/v1/projects",
        headers=owner_hdr,
        json={
            "name": "Manual QA Project",
            "key": "MAN",
            "description": "Tests manual execution",
            "base_url": "http://127.0.0.1:8001",
        },
    )
    assert proj.status_code == 201
    pid = proj.json()["id"]

    mc = await client.post(
        f"/api/v1/projects/{pid}/test-cases",
        headers=owner_hdr,
        json={
            "title": "Checkout accessibility manual check",
            "type": "manual",
            "execution_type": "manual",
            "preconditions": "Logged in as shopper with 1 item in cart.",
            "expected_result": "Keyboard can complete checkout.",
            "steps": [
                {
                    "step_order": 1,
                    "action": "Tab to Checkout button",
                    "expected_value": "Button shows visible focus ring.",
                },
                {
                    "step_order": 2,
                    "action": "Press Enter to submit",
                    "expected_value": "Order confirmation renders.",
                },
            ],
        },
    )
    assert mc.status_code == 201
    mc_id = mc.json()["id"]

    req = await client.post(
        f"/api/v1/projects/{pid}/requirements",
        headers=owner_hdr,
        json={
            "title": "Keyboard checkout NFR",
            "category": "non_functional",
            "test_case_ids": [mc_id],
        },
    )
    assert req.status_code == 201

    start = await client.post(
        f"/api/v1/projects/{pid}/manual-sessions",
        headers=owner_hdr,
        json={"test_case_id": mc_id, "notes": "Starting manual run"},
    )
    assert start.status_code == 201
    sess = start.json()
    sid = sess["id"]
    assert sess["preconditions_snapshot"] == "Logged in as shopper with 1 item in cart."
    assert len(sess["step_results"]) == 2
    s1_id, s2_id = sess["step_results"][0]["id"], sess["step_results"][1]["id"]

    assert (
        await client.get(f"/api/v1/manual-sessions/{sid}", headers=outsider_hdr)
    ).status_code == 403

    await asyncio.sleep(0.05)
    paused = await client.post(f"/api/v1/manual-sessions/{sid}/pause", headers=owner_hdr)
    assert paused.status_code == 200
    assert paused.json()["status"] == "paused"
    assert paused.json()["computed_duration_ms"] >= 0
    assert (
        await client.post(f"/api/v1/manual-sessions/{sid}/pause", headers=owner_hdr)
    ).status_code == 409
    resumed = await client.post(f"/api/v1/manual-sessions/{sid}/resume", headers=owner_hdr)
    assert resumed.status_code == 200
    assert resumed.json()["status"] == "in_progress"

    u1 = await client.patch(
        f"/api/v1/manual-sessions/{sid}/steps/{s1_id}",
        headers=owner_hdr,
        json={"status": "passed", "actual_result": "Focus ring clearly visible."},
    )
    assert u1.status_code == 200
    bad_done = await client.post(
        f"/api/v1/manual-sessions/{sid}/complete",
        headers=owner_hdr,
        json={"skip_pending": False},
    )
    assert bad_done.status_code == 400

    u2 = await client.patch(
        f"/api/v1/manual-sessions/{sid}/steps/{s2_id}",
        headers=owner_hdr,
        json={"status": "failed", "actual_result": "Enter key ignored.", "notes": "Checked twice"},
    )
    assert u2.status_code == 200
    assert u2.json()["computed_final_result"] == "failed"

    # Upload raw PNG evidence matching defects.py convention (zero python-multipart dependency)
    ev_ok = await client.post(
        f"/api/v1/manual-sessions/{sid}/evidence?step_result_id={s2_id}",
        headers={**owner_hdr, "Content-Type": "image/png", "X-Filename": "bug.png"},
        content=VALID_PNG,
    )
    assert ev_ok.status_code == 201
    ev_id = ev_ok.json()["id"]
    assert (
        await client.get(f"/api/v1/manual-evidence/{ev_id}", headers=owner_hdr)
    ).status_code == 200
    assert (
        await client.get(f"/api/v1/manual-evidence/{ev_id}", headers=outsider_hdr)
    ).status_code == 403

    ev_spoof = await client.post(
        f"/api/v1/manual-sessions/{sid}/evidence",
        headers={**owner_hdr, "Content-Type": "image/png", "X-Filename": "fake.png"},
        content=b"not-a-png",
    )
    assert ev_spoof.status_code == 400

    ev_bad_mime = await client.post(
        f"/api/v1/manual-sessions/{sid}/evidence",
        headers={**owner_hdr, "Content-Type": "text/plain", "X-Filename": "note.txt"},
        content=b"hello",
    )
    assert ev_bad_mime.status_code == 415

    done = await client.post(
        f"/api/v1/manual-sessions/{sid}/complete",
        headers=owner_hdr,
        json={"notes": "Confirmed keyboard bug."},
    )
    assert done.status_code == 200
    assert done.json()["status"] == "completed"
    assert done.json()["final_result"] == "failed"
    assert done.json()["test_result_id"] is not None

    bug_res = await client.post(
        f"/api/v1/manual-sessions/{sid}/steps/{s2_id}/create-defect",
        headers=owner_hdr,
        json={"severity": "high", "priority": "p2", "attach_step_evidence": True},
    )
    assert bug_res.status_code == 201
    assert bug_res.json()["copied_attachments"] == 1

    bad_bug = await client.post(
        f"/api/v1/manual-sessions/{sid}/steps/{s1_id}/create-defect",
        headers=owner_hdr,
        json={"severity": "low", "priority": "p4"},
    )
    assert bad_bug.status_code == 400

    mat_fail = await client.get(f"/api/v1/projects/{pid}/requirements/matrix", headers=owner_hdr)
    assert mat_fail.json()["rows"][0]["verification_status"] == "failing"

    retest = await client.post(f"/api/v1/manual-sessions/{sid}/retest", headers=owner_hdr)
    assert retest.status_code == 201
    rs = retest.json()
    assert rs["retest_of_session_id"] == sid
    for st in rs["step_results"]:
        await client.patch(
            f"/api/v1/manual-sessions/{rs['id']}/steps/{st['id']}",
            headers=owner_hdr,
            json={"status": "passed", "actual_result": "Fixed and passing"},
        )
    retest_done = await client.post(
        f"/api/v1/manual-sessions/{rs['id']}/complete",
        headers=owner_hdr,
        json={},
    )
    assert retest_done.status_code == 200
    assert retest_done.json()["final_result"] == "passed"

    mat_blocked = await client.get(f"/api/v1/projects/{pid}/requirements/matrix", headers=owner_hdr)
    assert mat_blocked.json()["rows"][0]["verification_status"] == "blocked_by_defect"

    mc_zero = await client.post(
        f"/api/v1/projects/{pid}/test-cases",
        headers=owner_hdr,
        json={"title": "Zero-step manual case", "type": "manual", "execution_type": "manual"},
    )
    sz = await client.post(
        f"/api/v1/projects/{pid}/manual-sessions",
        headers=owner_hdr,
        json={"test_case_id": mc_zero.json()["id"]},
    )
    assert sz.status_code == 201
    assert len(sz.json()["step_results"]) == 1
    assert sz.json()["step_results"][0]["action"] == "manual_verify"

    assert (
        await client.delete(f"/api/v1/manual-evidence/{ev_id}", headers=owner_hdr)
    ).status_code == 204
    assert db_session is not None


@pytest.mark.asyncio
async def test_mixed_suite_batch_marks_pending_manual_until_completed(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    user_id, owner_hdr = await _register_login(
        client, "mixed.qa@demo.testflow.org", "MixedQa!2026", "Mixed QA"
    )
    proj = await client.post(
        "/api/v1/projects",
        headers=owner_hdr,
        json={
            "name": "Mixed Suite Project",
            "key": "MIX",
            "description": "Mixed automated + manual",
            "base_url": "http://127.0.0.1:8001",
        },
    )
    pid = proj.json()["id"]
    mc = await client.post(
        f"/api/v1/projects/{pid}/test-cases",
        headers=owner_hdr,
        json={"title": "Manual sign-off check", "type": "manual", "execution_type": "manual"},
    )
    mc_id = mc.json()["id"]

    run = TestRun(
        project_id=uuid.UUID(pid),
        name="Mixed Batch",
        environment_url="http://127.0.0.1:8001",
        status="queued",
        total_count=1,
        triggered_by=uuid.UUID(user_id),
    )
    db_session.add(run)
    await db_session.commit()
    run_id = run.id

    sync_bind = db_session.get_bind()
    async_bind = AsyncEngine(sync_bind) if isinstance(sync_bind, Engine) else sync_bind
    factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
        bind=async_bind,  # type: ignore[arg-type]
        class_=AsyncSession,
        expire_on_commit=False,
    )
    await execute_run_job(
        run_id=run_id,
        test_case_ids=[uuid.UUID(mc_id)],
        session_factory=factory,
        settings=get_settings(),
        step_timeout_seconds=10,
        run_timeout_seconds=30,
    )
    db_session.expire_all()

    run_after = await client.get(f"/api/v1/runs/{run_id}", headers=owner_hdr)
    assert run_after.status_code == 200
    assert run_after.json()["status"] == "pending_manual"
    res_list = (await client.get(f"/api/v1/runs/{run_id}/results", headers=owner_hdr)).json()
    assert res_list[0]["actual_output"]["manual_pending"] is True

    sess = await client.post(
        f"/api/v1/projects/{pid}/manual-sessions",
        headers=owner_hdr,
        json={
            "test_case_id": mc_id,
            "test_run_id": str(run_id),
            "test_result_id": res_list[0]["id"],
        },
    )
    sid = sess.json()["id"]
    st_id = sess.json()["step_results"][0]["id"]
    await client.patch(
        f"/api/v1/manual-sessions/{sid}/steps/{st_id}",
        headers=owner_hdr,
        json={"status": "passed", "actual_result": "Verified manually."},
    )
    done = await client.post(f"/api/v1/manual-sessions/{sid}/complete", headers=owner_hdr, json={})
    assert done.status_code == 200

    final_run = (await client.get(f"/api/v1/runs/{run_id}", headers=owner_hdr)).json()
    assert final_run["status"] == "completed"
    assert final_run["passed_count"] == 1
    assert final_run["skipped_count"] == 0
    assert isinstance(await db_session.get(TestResult, uuid.UUID(res_list[0]["id"])), TestResult)
