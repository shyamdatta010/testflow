"""Unit and integration tests for Requirements Management & RTM Traceability."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.defect import Defect
from app.models.execution import TestResult, TestRun
from app.services.requirement_service import classify_requirement_status


def test_classify_requirement_status_strict_invariants() -> None:
    # 0 linked cases => untested (never verified)
    assert classify_requirement_status(
        linked_cases_count=0,
        executed_cases_count=0,
        latest_statuses=[],
        has_unresolved_defect=False,
    ) == ("untested", "untested")

    # Linked test case alone MUST NOT verify a requirement
    assert classify_requirement_status(
        linked_cases_count=2,
        executed_cases_count=0,
        latest_statuses=[],
        has_unresolved_defect=False,
    ) == ("linked_not_executed", "not_executed")

    # Partial pass with unexecuted case => partially_verified (never verified)
    assert classify_requirement_status(
        linked_cases_count=2,
        executed_cases_count=1,
        latest_statuses=["passed"],
        has_unresolved_defect=False,
    ) == ("partially_executed", "partially_verified")

    # All passed BUT unresolved defect => blocked_by_defect
    assert classify_requirement_status(
        linked_cases_count=1,
        executed_cases_count=1,
        latest_statuses=["passed"],
        has_unresolved_defect=True,
    ) == ("fully_executed", "blocked_by_defect")

    # Failing overrides unresolved defect
    assert classify_requirement_status(
        linked_cases_count=2,
        executed_cases_count=2,
        latest_statuses=["passed", "failed"],
        has_unresolved_defect=True,
    ) == ("fully_executed", "failing")

    # All passed & 0 unresolved defects => verified
    assert classify_requirement_status(
        linked_cases_count=2,
        executed_cases_count=2,
        latest_statuses=["passed", "passed"],
        has_unresolved_defect=False,
    ) == ("fully_executed", "verified")

    # Only skipped => skipped
    assert classify_requirement_status(
        linked_cases_count=1,
        executed_cases_count=1,
        latest_statuses=["skipped"],
        has_unresolved_defect=False,
    ) == ("fully_executed", "skipped")


async def _register_and_login(
    client: AsyncClient, email: str, password: str, name: str
) -> tuple[str, dict[str, str]]:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": name},
    )
    assert reg.status_code == 201, reg.text
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200, login.text
    tok = login.json()["access_token"]
    return reg.json()["id"], {"Authorization": f"Bearer {tok}"}


@pytest.mark.asyncio
async def test_requirements_rtm_end_to_end_and_rbac(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    user_id, owner_headers = await _register_and_login(
        client, "rtm.owner@demo.testflow.org", "RtmOwner!2026", "RTM Owner"
    )
    _, outsider_headers = await _register_and_login(
        client, "rtm.outsider@demo.testflow.org", "RtmOut!2026", "RTM Outsider"
    )

    # Create two projects (to verify cross-project link rejection)
    p1 = await client.post(
        "/api/v1/projects",
        headers=owner_headers,
        json={
            "name": "RTM Project",
            "key": "RTM",
            "description": "Traceability test project",
            "base_url": "http://127.0.0.1:8001",
        },
    )
    assert p1.status_code == 201
    p1_id = p1.json()["id"]

    p2 = await client.post(
        "/api/v1/projects",
        headers=owner_headers,
        json={
            "name": "Other Project",
            "key": "OTH",
            "description": "Isolation target",
            "base_url": "http://127.0.0.1:8001",
        },
    )
    assert p2.status_code == 201
    p2_id = p2.json()["id"]

    # Create test cases
    tc_ids: list[str] = []
    for title in ["Login passes", "Login rejects bad pw", "Checkout fails"]:
        r = await client.post(
            f"/api/v1/projects/{p1_id}/test-cases",
            headers=owner_headers,
            json={"title": title, "type": "manual", "execution_type": "manual"},
        )
        assert r.status_code == 201
        tc_ids.append(r.json()["id"])

    other_tc = await client.post(
        f"/api/v1/projects/{p2_id}/test-cases",
        headers=owner_headers,
        json={"title": "Other project case", "type": "manual", "execution_type": "manual"},
    )
    assert other_tc.status_code == 201

    # 1. Create 5 requirements (4 active + 1 deprecated excluded from denominator)
    r_verified = await client.post(
        f"/api/v1/projects/{p1_id}/requirements",
        headers=owner_headers,
        json={
            "title": "=CMD Formula Safe Auth <script>",
            "description": "User authentication & greeting",
            "category": "functional",
            "acceptance_criteria": "Valid login succeeds",
            "priority": "critical",
            "moscow": "must_have",
            "status": "implemented",
            "version": "1.0",
            "test_case_ids": [tc_ids[0], tc_ids[1]],
        },
    )
    assert r_verified.status_code == 201
    assert r_verified.json()["code"] == "RTM-FR-001"

    r_failing = await client.post(
        f"/api/v1/projects/{p1_id}/requirements",
        headers=owner_headers,
        json={
            "title": "Checkout error handling",
            "category": "functional",
            "moscow": "must_have",
            "status": "in_progress",
            "test_case_ids": [tc_ids[2]],
        },
    )
    assert r_failing.status_code == 201
    assert r_failing.json()["code"] == "RTM-FR-002"

    r_blocked = await client.post(
        f"/api/v1/projects/{p1_id}/requirements",
        headers=owner_headers,
        json={
            "title": "Session persistence NFR",
            "category": "non_functional",
            "moscow": "should_have",
            "status": "approved",
            "test_case_ids": [tc_ids[0]],
        },
    )
    assert r_blocked.status_code == 201
    assert r_blocked.json()["code"] == "RTM-NFR-001"

    r_untested = await client.post(
        f"/api/v1/projects/{p1_id}/requirements",
        headers=owner_headers,
        json={
            "title": "Untested requirement",
            "category": "non_functional",
            "moscow": "could_have",
            "status": "draft",
        },
    )
    assert r_untested.status_code == 201

    r_deprecated = await client.post(
        f"/api/v1/projects/{p1_id}/requirements",
        headers=owner_headers,
        json={
            "code": "RTM-OLD-001",
            "title": "Legacy requirement",
            "status": "deprecated",
        },
    )
    assert r_deprecated.status_code == 201

    # Duplicate code rejected (409)
    dup = await client.post(
        f"/api/v1/projects/{p1_id}/requirements",
        headers=owner_headers,
        json={"code": "RTM-FR-001", "title": "Duplicate"},
    )
    assert dup.status_code == 409

    # Cross-project link rejected (400)
    bad_link = await client.post(
        f"/api/v1/requirements/{r_untested.json()['id']}/test-cases",
        headers=owner_headers,
        json={"test_case_ids": [other_tc.json()["id"]]},
    )
    assert bad_link.status_code == 400

    # Bidirectional sync on test case returns linked requirements
    sync_res = await client.put(
        f"/api/v1/test-cases/{tc_ids[0]}/requirements",
        headers=owner_headers,
        json={"requirement_ids": [r_verified.json()["id"], r_blocked.json()["id"]]},
    )
    assert sync_res.status_code == 200
    assert len(sync_res.json()) == 2

    # 2. BEFORE execution: linked tests MUST NOT be marked verified!
    pre_mat = await client.get(
        f"/api/v1/projects/{p1_id}/requirements/matrix", headers=owner_headers
    )
    assert pre_mat.status_code == 200
    pre_s = pre_mat.json()["summary"]
    assert pre_s["total_requirements"] == 4
    assert pre_s["deprecated_count"] == 1
    assert pre_s["test_design_coverage_pct"] == 75.0
    assert pre_s["execution_coverage_pct"] == 0.0
    assert pre_s["verification_coverage_pct"] == 0.0
    assert pre_s["untested_requirements_count"] == 1

    # 3. Record real TestRun + TestResults + Defect (linked to tc_ids[2])
    now = datetime.now(UTC)
    run = TestRun(
        project_id=uuid.UUID(p1_id),
        name="RTM Regression Run",
        environment_url="http://127.0.0.1:8001",
        status="completed",
        total_count=3,
        passed_count=2,
        failed_count=1,
        duration_ms=900,
        triggered_by=uuid.UUID(user_id),
        started_at=now,
        finished_at=now,
    )
    db_session.add(run)
    await db_session.flush()
    res_pass_0 = TestResult(
        test_run_id=run.id,
        test_case_id=uuid.UUID(tc_ids[0]),
        status="passed",
        duration_ms=250,
        executed_at=now,
    )
    res_pass_1 = TestResult(
        test_run_id=run.id,
        test_case_id=uuid.UUID(tc_ids[1]),
        status="passed",
        duration_ms=300,
        executed_at=now,
    )
    res_fail_2 = TestResult(
        test_run_id=run.id,
        test_case_id=uuid.UUID(tc_ids[2]),
        status="failed",
        duration_ms=350,
        error_message="Expected 200 got 500",
        executed_at=now,
    )
    db_session.add_all([res_pass_0, res_pass_1, res_fail_2])
    await db_session.flush()
    defect = Defect(
        project_id=uuid.UUID(p1_id),
        code="RTM-BUG-001",
        title="Checkout crashes",
        severity="high",
        priority="p2",
        status="open",
        test_case_id=uuid.UUID(tc_ids[2]),
        test_run_id=run.id,
        test_result_id=res_fail_2.id,
        reported_by=uuid.UUID(user_id),
    )
    db_session.add(defect)
    await db_session.commit()

    # 4. AFTER execution: RTM reflects 2 verified (FR-001 & NFR-001), 1 failing, 1 untested
    mat = await client.get(f"/api/v1/projects/{p1_id}/requirements/matrix", headers=owner_headers)
    assert mat.status_code == 200
    s = mat.json()["summary"]
    assert s["total_requirements"] == 4
    assert s["with_linked_tests_count"] == 3
    assert s["executed_requirements_count"] == 3
    assert s["verified_requirements_count"] == 2
    assert s["untested_requirements_count"] == 1
    assert s["failing_requirements_count"] == 1
    assert s["unresolved_defect_requirements_count"] == 1
    assert s["test_design_coverage_pct"] == 75.0
    assert s["execution_coverage_pct"] == 75.0
    assert s["verification_coverage_pct"] == 50.0

    # Verify Analytics Summary replaced unavailable with live DB values
    analytics = await client.get(
        f"/api/v1/analytics/summary?project_id={p1_id}", headers=owner_headers
    )
    assert analytics.status_code == 200
    rc = analytics.json()["requirements_coverage"]
    assert rc["available"] is True
    assert rc["percentage"] == 50.0
    assert rc["req_test_design_coverage_pct"] == 75.0
    assert rc["req_execution_coverage_pct"] == 75.0
    assert rc["req_verification_coverage_pct"] == 50.0
    assert rc["untested_requirements_count"] == 1

    # Verify Project Stats integrated
    stats = await client.get(f"/api/v1/projects/{p1_id}/stats", headers=owner_headers)
    assert stats.status_code == 200
    assert stats.json()["total_requirements"] == 4
    assert stats.json()["verified_requirements"] == 2
    assert stats.json()["requirement_verification_pct"] == 50.0

    # Filter matrix by verification_status=failing
    failing_only = await client.get(
        f"/api/v1/projects/{p1_id}/requirements/matrix?verification_status=failing",
        headers=owner_headers,
    )
    assert len(failing_only.json()["rows"]) == 1
    assert failing_only.json()["rows"][0]["code"] == "RTM-FR-002"
    assert failing_only.json()["rows"][0]["linked_defects"][0]["code"] == "RTM-BUG-001"

    # CSV export formula-neutralized & PDF export valid
    csv_res = await client.get(
        f"/api/v1/projects/{p1_id}/requirements/matrix/export.csv",
        headers=owner_headers,
    )
    assert csv_res.status_code == 200
    assert "'=CMD Formula Safe" in csv_res.text
    assert "RTM-BUG-001" in csv_res.text

    pdf_res = await client.get(
        f"/api/v1/projects/{p1_id}/requirements/matrix/export.pdf",
        headers=owner_headers,
    )
    assert pdf_res.status_code == 200
    assert pdf_res.content.startswith(b"%PDF-")

    # Main QA Report snapshot + exports include RTM section
    rep = await client.post(
        "/api/v1/reports/generate",
        headers=owner_headers,
        json={"project_id": p1_id, "format": "pdf"},
    )
    assert rep.status_code == 201
    rep_id = rep.json()["id"]
    rep_pdf = await client.get(
        f"/api/v1/reports/{rep_id}/download?format=pdf", headers=owner_headers
    )
    assert rep_pdf.status_code == 200 and rep_pdf.content.startswith(b"%PDF-")
    rep_csv = await client.get(
        f"/api/v1/reports/{rep_id}/download?format=csv", headers=owner_headers
    )
    assert rep_csv.status_code == 200 and "Requirements Traceability Summary" in rep_csv.text

    # 5. Outsider RBAC isolation (403 on all RTM endpoints)
    for ep in [
        f"/api/v1/projects/{p1_id}/requirements",
        f"/api/v1/projects/{p1_id}/requirements/matrix",
        f"/api/v1/projects/{p1_id}/requirements/matrix/export.csv",
        f"/api/v1/projects/{p1_id}/requirements/matrix/export.pdf",
    ]:
        denied = await client.get(ep, headers=outsider_headers)
        assert denied.status_code == 403

    # 6. Deleting requirement preserves linked test case
    del_req = await client.delete(
        f"/api/v1/requirements/{r_untested.json()['id']}", headers=owner_headers
    )
    assert del_req.status_code == 204
    tc_still_exists = await client.get(f"/api/v1/test-cases/{tc_ids[0]}", headers=owner_headers)
    assert tc_still_exists.status_code == 200
