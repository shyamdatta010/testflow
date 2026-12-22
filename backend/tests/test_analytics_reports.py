"""Integration tests verifying Analytics metrics match exact DB records + PDF/CSV exports."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.execution import TestResult, TestRun


async def test_analytics_exact_db_metrics_filters_pdf_csv_and_activity(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    # Register owner & outsider
    for email, name in [
        ("metrics@testflow.org", "Metrics QA"),
        ("outsider-rpt@testflow.org", "Outsider"),
    ]:
        await client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": "StrongPass1", "full_name": name, "role": "tester"},
        )
    owner_login = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": "metrics@testflow.org", "password": "StrongPass1"},
        )
    ).json()
    headers = {"Authorization": f"Bearer {owner_login['access_token']}"}
    owner_id = uuid.UUID(owner_login["user"]["id"])

    out_token = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": "outsider-rpt@testflow.org", "password": "StrongPass1"},
        )
    ).json()["access_token"]
    outsider_headers = {"Authorization": f"Bearer {out_token}"}

    # Create 2 projects
    p1 = (
        await client.post(
            "/api/v1/projects",
            headers=headers,
            json={"name": "Alpha App", "key": "ALPH", "base_url": "http://127.0.0.1:8001"},
        )
    ).json()
    p2 = (
        await client.post(
            "/api/v1/projects",
            headers=headers,
            json={"name": "Beta App", "key": "BETA", "base_url": "http://127.0.0.1:8002"},
        )
    ).json()
    p1_id = uuid.UUID(p1["id"])
    p2_id = uuid.UUID(p2["id"])

    s1 = (
        await client.post(
            f"/api/v1/projects/{p1['id']}/suites",
            headers=headers,
            json={"name": "Smoke Suite", "description": "Core smoke tests"},
        )
    ).json()

    # 4 test cases (2 automated, 2 manual; mix of smoke & regression)
    tc1 = (
        await client.post(
            f"/api/v1/projects/{p1['id']}/test-cases",
            headers=headers,
            json={
                "suite_id": s1["id"],
                "title": "Alpha Smoke Pass",
                "type": "api",
                "category": "smoke",
                "execution_type": "automated",
            },
        )
    ).json()
    tc2 = (
        await client.post(
            f"/api/v1/projects/{p1['id']}/test-cases",
            headers=headers,
            json={
                "suite_id": s1["id"],
                "title": "Alpha Regression Fail",
                "type": "web",
                "category": "regression",
                "execution_type": "automated",
            },
        )
    ).json()
    tc3 = (
        await client.post(
            f"/api/v1/projects/{p2['id']}/test-cases",
            headers=headers,
            json={
                "title": "Beta Error Case",
                "type": "manual",
                "category": "smoke",
                "execution_type": "manual",
            },
        )
    ).json()
    tc4 = (
        await client.post(
            f"/api/v1/projects/{p2['id']}/test-cases",
            headers=headers,
            json={
                "title": "Beta Skipped Case",
                "type": "manual",
                "category": "functional",
                "execution_type": "manual",
            },
        )
    ).json()

    # Insert deterministic TestRun + TestResult rows directly into DB
    r1 = TestRun(
        project_id=p1_id,
        suite_id=uuid.UUID(s1["id"]),
        name="Alpha Run 1",
        environment_url=p1["base_url"],
        status="failed",
        total_count=2,
        passed_count=1,
        failed_count=1,
        triggered_by=owner_id,
    )
    r2 = TestRun(
        project_id=p2_id,
        name="Beta Run 1",
        environment_url=p2["base_url"],
        status="failed",
        total_count=2,
        failed_count=1,
        skipped_count=1,
        triggered_by=owner_id,
    )
    db_session.add_all([r1, r2])
    await db_session.flush()

    now = datetime.now(UTC)
    db_session.add_all(
        [
            TestResult(
                test_run_id=r1.id,
                test_case_id=uuid.UUID(tc1["id"]),
                status="passed",
                duration_ms=100,
                executed_at=now,
            ),
            TestResult(
                test_run_id=r1.id,
                test_case_id=uuid.UUID(tc2["id"]),
                status="failed",
                duration_ms=200,
                error_message="Expected 200, got 500",
                executed_at=now,
            ),
            TestResult(
                test_run_id=r2.id,
                test_case_id=uuid.UUID(tc3["id"]),
                status="error",
                duration_ms=400,
                error_message="Timeout reached",
                executed_at=now,
            ),
            TestResult(
                test_run_id=r2.id,
                test_case_id=uuid.UUID(tc4["id"]),
                status="skipped",
                duration_ms=500,
                executed_at=now,
            ),
        ]
    )
    await db_session.commit()

    # 3 defects: 1 critical new (open), 1 medium new (open), 1 high closed (not open)
    await client.post(
        f"/api/v1/projects/{p1['id']}/defects",
        headers=headers,
        json={"title": "Critical Alpha crash", "severity": "critical", "priority": "p1"},
    )
    await client.post(
        f"/api/v1/projects/{p2['id']}/defects",
        headers=headers,
        json={"title": "Medium Beta typo", "severity": "medium", "priority": "p3"},
    )
    d3 = (
        await client.post(
            f"/api/v1/projects/{p1['id']}/defects",
            headers=headers,
            json={"title": "Closed High issue", "severity": "high", "priority": "p2"},
        )
    ).json()
    for next_st in ("open", "in_progress", "resolved", "retest", "closed"):
        await client.post(
            f"/api/v1/defects/{d3['id']}/transition",
            headers=headers,
            json={"target_status": next_st},
        )

    # 1. Unfiltered summary MUST match exact DB math
    summary = (await client.get("/api/v1/analytics/summary", headers=headers)).json()
    assert summary["total_projects"] == 2
    assert summary["total_test_cases"] == 4
    assert summary["total_test_runs"] == 2
    assert summary["total_test_executions"] == 4
    assert summary["passed_tests"] == 1
    assert summary["failed_tests"] == 1
    assert summary["error_tests"] == 1
    assert summary["skipped_tests"] == 1
    assert summary["test_pass_percentage"] == 33.3
    assert summary["average_execution_duration_ms"] == 300.0
    assert summary["open_defects"] == 2
    sev_map = {item["severity"]: item["count"] for item in summary["defects_by_severity"]}
    assert sev_map == {"critical": 1, "high": 1, "medium": 1, "low": 0}
    assert summary["requirements_coverage"]["available"] is False
    assert summary["requirements_coverage"]["percentage"] is None
    assert summary["requirements_coverage"]["execution_coverage_pct"] == 100.0
    assert summary["requirements_coverage"]["automation_coverage_pct"] == 50.0
    assert len(summary["project_quality_trends"]) == 2
    assert len(summary["execution_trends"]) == 1

    # 2. Filtered by project + category + status
    smoke_only = (
        await client.get(
            f"/api/v1/analytics/summary?project_id={p1['id']}&suite_id={s1['id']}&category=smoke",
            headers=headers,
        )
    ).json()
    assert smoke_only["total_test_executions"] == 1
    assert smoke_only["passed_tests"] == 1
    assert smoke_only["test_pass_percentage"] == 100.0

    # 3. Outsider sees zero data
    out_summary = (await client.get("/api/v1/analytics/summary", headers=outsider_headers)).json()
    assert out_summary["total_projects"] == 0
    assert out_summary["total_test_executions"] == 0

    # 4. Generate & download PDF report (real %PDF- bytes!)
    rpt = await client.post(
        "/api/v1/reports/generate",
        headers=headers,
        json={"project_id": p1["id"], "title": "Alpha Release Report", "format": "pdf"},
    )
    assert rpt.status_code == 201
    report_id = rpt.json()["id"]

    pdf_res = await client.get(f"/api/v1/reports/{report_id}/download?format=pdf", headers=headers)
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content[:5] == b"%PDF-"

    # 5. Download CSV report from same snapshot
    csv_res = await client.get(f"/api/v1/reports/{report_id}/download?format=csv", headers=headers)
    assert csv_res.status_code == 200
    csv_text = csv_res.text
    assert "Alpha App" in csv_text
    assert "Alpha Regression Fail" in csv_text
    assert "Expected 200, got 500" in csv_text
    assert "Generated At (UTC)" in csv_text

    # Outsider blocked from downloading owner's report
    assert (
        await client.get(f"/api/v1/reports/{report_id}/download", headers=outsider_headers)
    ).status_code == 403

    # 6. Live activity logs contain real generated events
    logs = (await client.get("/api/v1/activity-logs", headers=headers)).json()
    actions = {item["action"] for item in logs["items"]}
    assert "project.created" in actions
    assert "report.generated" in actions

