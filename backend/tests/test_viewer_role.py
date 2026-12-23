"""Comprehensive positive & negative RBAC tests for read-only Viewer role (QA-BUG-006)."""

from __future__ import annotations

import uuid

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.defect import Defect
from app.models.enums import UserRole
from app.models.execution import TestResult, TestRun
from app.models.manual_execution import ManualExecutionSession, ManualStepResult
from app.models.user import User


async def _register_and_login(
    client: AsyncClient, email: str, password: str, full_name: str, role: str
) -> tuple[dict[str, str], str]:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": full_name, "role": role},
    )
    assert reg.status_code == 201, reg.text
    uid = reg.json()["id"]
    login = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, uid


async def test_viewer_read_only_and_cross_project_isolation(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Global Viewer can read explicitly assigned Project A, gets 403 on ALL writes/exec/creds,
    and gets 403 on unassigned Project B (cross-project isolation)."""
    owner_hdr, owner_id = await _register_and_login(
        client, "owner.v@example.com", "StrongPass1!", "Project Owner", "tester"
    )
    viewer_hdr, viewer_id = await _register_and_login(
        client, "viewer.v@example.com", "StrongPass1!", "Read Only Viewer", "viewer"
    )

    # Admin registration must still be rejected
    bad_admin = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "evil@example.com",
            "password": "StrongPass1!",
            "full_name": "Evil Admin",
            "role": "admin",
        },
    )
    assert bad_admin.status_code == 422

    # Owner creates Project A (assigned to viewer) and Project B (unassigned — must stay 403!)
    pa = (
        await client.post(
            "/api/v1/projects",
            headers=owner_hdr,
            json={"name": "Alpha", "key": "ALP", "base_url": "http://127.0.0.1:8001"},
        )
    ).json()
    pb = (
        await client.post(
            "/api/v1/projects",
            headers=owner_hdr,
            json={"name": "Beta", "key": "BET", "base_url": "http://127.0.0.1:8001"},
        )
    ).json()
    pa_id, pb_id = pa["id"], pb["id"]

    # Assign viewer to Project A ONLY
    mem = await client.post(
        f"/api/v1/projects/{pa_id}/members",
        headers=owner_hdr,
        json={"user_id": viewer_id, "project_role": "viewer"},
    )
    assert mem.status_code == 201

    # Seed suite, test case, requirement, run/result, manual session, and defect in Project A
    suite = (
        await client.post(
            f"/api/v1/projects/{pa_id}/suites",
            headers=owner_hdr,
            json={"name": "Core Suite"},
        )
    ).json()
    tc = (
        await client.post(
            f"/api/v1/projects/{pa_id}/test-cases",
            headers=owner_hdr,
            json={"title": "Health Check", "suite_id": suite["id"], "type": "manual"},
        )
    ).json()
    req = (
        await client.post(
            f"/api/v1/projects/{pa_id}/requirements",
            headers=owner_hdr,
            json={
                "title": "System uptime check",
                "acceptance_criteria": "200 OK on /health",
                "test_case_ids": [tc["id"]],
            },
        )
    ).json()

    run = TestRun(
        project_id=uuid.UUID(pa_id),
        suite_id=uuid.UUID(suite["id"]),
        name="Seeded Run",
        environment_url="http://127.0.0.1:8001",
        status="failed",
        total_count=1,
        failed_count=1,
        triggered_by=uuid.UUID(owner_id),
    )
    db_session.add(run)
    await db_session.flush()
    res = TestResult(
        test_run_id=run.id,
        test_case_id=uuid.UUID(tc["id"]),
        status="failed",
        duration_ms=12,
        error_message="Boom",
    )
    db_session.add(res)
    defect = Defect(
        project_id=uuid.UUID(pa_id),
        code="ALP-BUG-001",
        title="Existing bug",
        severity="high",
        priority="p2",
        status="new",
        reported_by=uuid.UUID(owner_id),
    )
    db_session.add(defect)
    sess = ManualExecutionSession(
        project_id=uuid.UUID(pa_id),
        test_case_id=uuid.UUID(tc["id"]),
        tester_id=uuid.UUID(owner_id),
        status="in_progress",
    )
    db_session.add(sess)
    await db_session.flush()
    step = ManualStepResult(
        session_id=sess.id,
        step_order=1,
        action="Check health",
        expected_result="200 OK",
        status="pending",
    )
    db_session.add(step)
    await db_session.commit()

    # ── POSITIVE READS on explicitly assigned Project A ──
    assert (await client.get("/api/v1/projects", headers=viewer_hdr)).json()["total"] == 1
    assert (await client.get(f"/api/v1/projects/{pa_id}", headers=viewer_hdr)).status_code == 200
    assert (
        await client.get(f"/api/v1/projects/{pa_id}/stats", headers=viewer_hdr)
    ).status_code == 200
    assert (
        await client.get(f"/api/v1/projects/{pa_id}/suites", headers=viewer_hdr)
    ).status_code == 200
    assert (
        await client.get(f"/api/v1/projects/{pa_id}/test-cases", headers=viewer_hdr)
    ).status_code == 200
    assert (
        await client.get(f"/api/v1/projects/{pa_id}/test-cases/export.csv", headers=viewer_hdr)
    ).status_code == 200
    assert (
        await client.get(f"/api/v1/test-cases/{tc['id']}", headers=viewer_hdr)
    ).status_code == 200
    assert (
        await client.get(f"/api/v1/projects/{pa_id}/requirements", headers=viewer_hdr)
    ).status_code == 200
    assert (
        await client.get(f"/api/v1/projects/{pa_id}/requirements/matrix", headers=viewer_hdr)
    ).status_code == 200
    assert (
        await client.get(
            f"/api/v1/projects/{pa_id}/requirements/matrix/export.csv", headers=viewer_hdr
        )
    ).status_code == 200
    assert (
        await client.get(
            f"/api/v1/projects/{pa_id}/requirements/matrix/export.pdf", headers=viewer_hdr
        )
    ).status_code == 200
    assert (
        await client.get(f"/api/v1/projects/{pa_id}/runs", headers=viewer_hdr)
    ).status_code == 200
    assert (
        await client.get(f"/api/v1/runs/{run.id}/results", headers=viewer_hdr)
    ).status_code == 200
    assert (
        await client.get(f"/api/v1/projects/{pa_id}/manual-sessions", headers=viewer_hdr)
    ).status_code == 200
    assert (
        await client.get(f"/api/v1/manual-sessions/{sess.id}", headers=viewer_hdr)
    ).status_code == 200
    assert (
        await client.get(f"/api/v1/projects/{pa_id}/defects", headers=viewer_hdr)
    ).status_code == 200
    assert (await client.get(f"/api/v1/defects/{defect.id}", headers=viewer_hdr)).status_code == 200
    assert (
        await client.get(f"/api/v1/analytics/summary?project_id={pa_id}", headers=viewer_hdr)
    ).status_code == 200
    assert (await client.get("/api/v1/reports", headers=viewer_hdr)).status_code == 200

    # ── CROSS-PROJECT ISOLATION (Project B must be 403!) ──
    for path in [
        f"/api/v1/projects/{pb_id}",
        f"/api/v1/projects/{pb_id}/suites",
        f"/api/v1/projects/{pb_id}/test-cases",
        f"/api/v1/projects/{pb_id}/requirements",
        f"/api/v1/projects/{pb_id}/runs",
        f"/api/v1/projects/{pb_id}/defects",
        f"/api/v1/analytics/summary?project_id={pb_id}",
    ]:
        resp = await client.get(path, headers=viewer_hdr)
        assert resp.status_code == 403, (
            f"Expected 403 for unassigned {path}, got {resp.status_code}"
        )

    # ── NEGATIVE WRITES / EXECUTIONS / CREDENTIALS / USER MGMT (ALL 403!) ──
    denied: list[tuple[str, str, dict[str, object] | None]] = [
        ("GET", "/api/v1/users", None),
        (
            "POST",
            "/api/v1/projects",
            {"name": "Hack", "key": "HCK", "base_url": "http://127.0.0.1:8001"},
        ),
        ("PATCH", f"/api/v1/projects/{pa_id}", {"name": "Renamed"}),
        ("POST", f"/api/v1/projects/{pa_id}/archive", None),
        ("DELETE", f"/api/v1/projects/{pa_id}", None),
        ("POST", f"/api/v1/projects/{pa_id}/suites", {"name": "Bad Suite"}),
        ("PATCH", f"/api/v1/suites/{suite['id']}", {"name": "Renamed Suite"}),
        ("DELETE", f"/api/v1/suites/{suite['id']}", None),
        ("POST", f"/api/v1/projects/{pa_id}/test-cases", {"title": "Bad Case"}),
        ("PATCH", f"/api/v1/test-cases/{tc['id']}", {"title": "Mutated"}),
        ("POST", f"/api/v1/test-cases/{tc['id']}/duplicate", None),
        ("DELETE", f"/api/v1/test-cases/{tc['id']}", None),
        ("POST", f"/api/v1/projects/{pa_id}/runs", {"name": "Run"}),
        ("POST", f"/api/v1/runs/{run.id}/cancel", None),
        ("POST", f"/api/v1/runs/{run.id}/retry-failed", None),
        ("POST", f"/api/v1/projects/{pa_id}/manual-sessions", {"test_case_id": tc["id"]}),
        ("PATCH", f"/api/v1/manual-sessions/{sess.id}/steps/{step.id}", {"status": "passed"}),
        ("POST", f"/api/v1/manual-sessions/{sess.id}/pause", None),
        ("POST", f"/api/v1/manual-sessions/{sess.id}/complete", {}),
        ("POST", f"/api/v1/projects/{pa_id}/defects", {"title": "New Bug"}),
        ("GET", f"/api/v1/results/{res.id}/defect-draft", None),
        ("POST", f"/api/v1/defects/{defect.id}/transition", {"target_status": "open"}),
        ("POST", f"/api/v1/defects/{defect.id}/comments", {"body": "Nope"}),
        ("DELETE", f"/api/v1/defects/{defect.id}", None),
        (
            "POST",
            f"/api/v1/projects/{pa_id}/requirements",
            {"title": "New Req", "acceptance_criteria": "None"},
        ),
        ("DELETE", f"/api/v1/requirements/{req['id']}", None),
        ("PUT", f"/api/v1/test-cases/{tc['id']}/requirements", {"requirement_ids": []}),
        ("POST", "/api/v1/reports/generate", {"project_id": pa_id, "format": "csv"}),
        # Restricted credential / execution / AI modules:
        ("GET", f"/api/v1/projects/{pa_id}/api-collections", None),
        ("GET", f"/api/v1/projects/{pa_id}/api-requests", None),
        ("GET", f"/api/v1/projects/{pa_id}/api-history", None),
        (
            "POST",
            f"/api/v1/projects/{pa_id}/api-testing/execute",
            {"method": "GET", "url": "/health"},
        ),
        ("POST", f"/api/v1/projects/{pa_id}/web-automation/validate", {"steps": []}),
        ("GET", f"/api/v1/projects/{pa_id}/ai/jobs", None),
        (
            "POST",
            f"/api/v1/projects/{pa_id}/ai/generate-test-cases",
            {"input_type": "user_story", "content": "As a user I want to log in"},
        ),
    ]
    for method, path, body in denied:
        if body is None:
            r = await client.request(method, path, headers=viewer_hdr)
        else:
            r = await client.request(method, path, headers=viewer_hdr, json=body)
        assert r.status_code == 403, (
            f"Expected 403 for {method} {path}, got {r.status_code}: {r.text}"
        )


async def test_project_level_viewer_membership_blocks_tester_writes(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Even a globally 'tester' user assigned as project_role='viewer' is strictly read-only
    on that specific project."""
    owner_hdr, _ = await _register_and_login(
        client, "owner.pv@example.com", "StrongPass1!", "Owner", "tester"
    )
    guest_hdr, guest_id = await _register_and_login(
        client, "guest.pv@example.com", "StrongPass1!", "Guest Tester", "tester"
    )
    p = (
        await client.post(
            "/api/v1/projects",
            headers=owner_hdr,
            json={"name": "Scoped", "key": "SCP", "base_url": "http://127.0.0.1:8001"},
        )
    ).json()
    pid = p["id"]
    mem = await client.post(
        f"/api/v1/projects/{pid}/members",
        headers=owner_hdr,
        json={"user_id": guest_id, "project_role": "viewer"},
    )
    assert mem.status_code == 201

    assert (await client.get(f"/api/v1/projects/{pid}", headers=guest_hdr)).status_code == 200
    assert (
        await client.post(
            f"/api/v1/projects/{pid}/suites", headers=guest_hdr, json={"name": "Nope"}
        )
    ).status_code == 403

    # Verify global viewer demotion blocks writes even on originally owned projects
    owner_user = await db_session.get(
        User, uuid.UUID((await client.get("/api/v1/auth/me", headers=owner_hdr)).json()["id"])
    )
    assert owner_user is not None
    owner_user.role = UserRole.VIEWER.value
    await db_session.commit()
    assert (
        await client.post(
            f"/api/v1/projects/{pid}/suites", headers=owner_hdr, json={"name": "Demoted"}
        )
    ).status_code == 403
