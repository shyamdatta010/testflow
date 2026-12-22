"""Regression tests for Security & Performance Audit fixes (SEC-001..005, PERF-001)."""

from __future__ import annotations

import statistics
import time
import uuid
from datetime import UTC, datetime

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_api_exec_rate_limiter, get_auth_rate_limiter
from app.main import app
from app.models.execution import TestResult, TestRun
from app.services.ai_rate_limiter import SlidingWindowRateLimiter


async def test_pdf_xml_escaping_prevents_markup_injection_crash(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "pdfsec@testflow.org",
            "password": "StrongPass1",
            "full_name": "PDF Sec",
            "role": "tester",
        },
    )
    login = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": "pdfsec@testflow.org", "password": "StrongPass1"},
        )
    ).json()
    headers = {"Authorization": f"Bearer {login['access_token']}"}
    user_id = uuid.UUID(login["user"]["id"])

    proj = (
        await client.post(
            "/api/v1/projects",
            headers=headers,
            json={
                "name": "Proj <script>alert(1)</script> & Co",
                "key": "PDFS",
                "base_url": "http://127.0.0.1:8000",
            },
        )
    ).json()
    tc = (
        await client.post(
            f"/api/v1/projects/{proj['id']}/test-cases",
            headers=headers,
            json={"title": "<b>Unclosed & <img src=x onerror=alert(1)>", "type": "web"},
        )
    ).json()
    run = TestRun(
        project_id=uuid.UUID(proj["id"]),
        name="Markup Test Run",
        environment_url=proj["base_url"],
        status="failed",
        total_count=1,
        failed_count=1,
        triggered_by=user_id,
    )
    db_session.add(run)
    await db_session.flush()
    db_session.add(
        TestResult(
            test_run_id=run.id,
            test_case_id=uuid.UUID(tc["id"]),
            status="failed",
            duration_ms=120,
            error_message="Bad HTML: <div>&raw <script>alert('xss')</script>",
            executed_at=datetime.now(UTC),
        )
    )
    await db_session.commit()

    rpt = await client.post(
        "/api/v1/reports/generate",
        headers=headers,
        json={"project_id": proj["id"], "title": "Security <Test> & Report", "format": "pdf"},
    )
    assert rpt.status_code == 201
    dl = await client.get(
        f"/api/v1/reports/{rpt.json()['id']}/download?format=pdf", headers=headers
    )
    assert dl.status_code == 200
    assert dl.content[:5] == b"%PDF-"


async def test_auth_csrf_origin_and_rate_limiting(client: AsyncClient) -> None:
    auth_limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=60)
    app.dependency_overrides[get_auth_rate_limiter] = lambda: auth_limiter
    try:
        r1 = await client.post(
            "/api/v1/auth/login",
            json={"email": "nobody1@testflow.org", "password": "WrongPass1"},
        )
        r2 = await client.post(
            "/api/v1/auth/login",
            json={"email": "nobody2@testflow.org", "password": "WrongPass1"},
        )
        r3 = await client.post(
            "/api/v1/auth/login",
            json={"email": "nobody3@testflow.org", "password": "WrongPass1"},
        )
        assert r1.status_code == 401
        assert r2.status_code == 401
        assert r3.status_code == 429
        assert "retry-after" in r3.headers
    finally:
        app.dependency_overrides.pop(get_auth_rate_limiter, None)

    # CSRF origin rejection on cookie-based refresh
    csrf = await client.post(
        "/api/v1/auth/refresh",
        headers={"Origin": "https://evil.example"},
        cookies={"testflow_refresh": "fake-cookie-token"},
    )
    assert csrf.status_code == 403


async def test_api_exec_rate_limit_and_suite_batch_counts(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "perfsec@testflow.org",
            "password": "StrongPass1",
            "full_name": "Perf Sec",
            "role": "tester",
        },
    )
    token = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": "perfsec@testflow.org", "password": "StrongPass1"},
        )
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    proj_id = (
        await client.post(
            "/api/v1/projects",
            headers=headers,
            json={"name": "Perf Project", "key": "PERF", "base_url": "http://127.0.0.1:8000"},
        )
    ).json()["id"]

    # Create 4 suites with distinct counts to validate batched GROUP BY query (PERF-001)
    for idx in range(4):
        suite = (
            await client.post(
                f"/api/v1/projects/{proj_id}/suites",
                headers=headers,
                json={"name": f"Suite {idx}", "description": ""},
            )
        ).json()
        for c in range(idx):
            await client.post(
                f"/api/v1/projects/{proj_id}/test-cases",
                headers=headers,
                json={"suite_id": suite["id"], "title": f"Case {idx}-{c}", "type": "manual"},
            )
    listed = (await client.get(f"/api/v1/projects/{proj_id}/suites", headers=headers)).json()
    assert listed["total"] == 4
    by_name = {s["name"]: s["case_count"] for s in listed["items"]}
    assert by_name == {"Suite 0": 0, "Suite 1": 1, "Suite 2": 2, "Suite 3": 3}

    # Latency benchmark (printed for PERFORMANCE_REPORT.md)
    for label, path in [
        ("health_live", "/api/v1/health/live"),
        ("projects_list", "/api/v1/projects"),
        ("suites_list", f"/api/v1/projects/{proj_id}/suites"),
        ("analytics_summary", "/api/v1/analytics/summary"),
    ]:
        samples: list[float] = []
        for _ in range(15):
            t0 = time.perf_counter()
            r = await client.get(path, headers=headers)
            samples.append((time.perf_counter() - t0) * 1000)
            assert r.status_code == 200
        p50 = round(statistics.median(samples), 2)
        p95 = round(statistics.quantiles(samples, n=20)[18], 2)
        print(f"BENCH {label}: p50={p50}ms p95={p95}ms max={round(max(samples), 2)}ms")

    # API testing execute rate limit
    exec_limiter = SlidingWindowRateLimiter(max_requests=1, window_seconds=60)
    app.dependency_overrides[get_api_exec_rate_limiter] = lambda: exec_limiter
    try:
        r_ok = await client.post(
            f"/api/v1/projects/{proj_id}/api-testing/execute",
            headers=headers,
            json={"method": "GET", "url": "http://169.254.169.254/latest/meta-data"},
        )
        assert r_ok.status_code == 200
        r_rl = await client.post(
            f"/api/v1/projects/{proj_id}/api-testing/execute",
            headers=headers,
            json={"method": "GET", "url": "http://169.254.169.254/latest/meta-data"},
        )
        assert r_rl.status_code == 429
        assert "retry-after" in r_rl.headers
    finally:
        app.dependency_overrides.pop(get_api_exec_rate_limiter, None)
