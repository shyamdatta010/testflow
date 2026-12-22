"""Independent QA Audit Suite: EP, BVA, Decision Table, Security, SQLi/XSS & Perf."""

from __future__ import annotations

import statistics
import time

import pytest
from httpx import AsyncClient

from app.executors.url_guard import UnsafeTargetURLError, URLGuard
from app.models.enums import DefectStatus
from app.services.defect_state_machine import (
    ALLOWED_DEFECT_TRANSITIONS,
    DefectStateMachine,
    InvalidDefectTransitionError,
)


def test_defect_lifecycle_exhaustive_decision_table() -> None:
    """White-box decision table testing ALL 7x7 = 49 (current, target) status pairs."""
    all_states = list(DefectStatus)
    assert len(all_states) == 7
    checked = 0
    for src in all_states:
        allowed = set(ALLOWED_DEFECT_TRANSITIONS[src])
        for dst in all_states:
            checked += 1
            if dst in allowed:
                assert DefectStateMachine.validate_transition(src, dst) == dst
            else:
                with pytest.raises(InvalidDefectTransitionError):
                    DefectStateMachine.validate_transition(src, dst)
    assert checked == 49


@pytest.mark.parametrize(
    "bad_url",
    [
        "file:///etc/passwd",
        "ftp://example.org/file",
        "javascript:alert(1)",
        "http://169.254.169.254/latest/meta-data",
        "http://metadata.google.internal/",
        "http://127.0.0.1:8000/health",
        "http://localhost:5173",
        "http://10.0.0.5/admin",
        "http://192.168.1.10/internal",
        "http://0.0.0.0:8000/",
    ],
)
def test_ssrf_url_guard_blocks_unsafe_destinations(bad_url: str) -> None:
    strict_guard = URLGuard(allow_local_targets=False)
    with pytest.raises(UnsafeTargetURLError):
        strict_guard.validate(bad_url)


async def test_security_headers_auth_fuzz_bva_and_idor(client: AsyncClient) -> None:
    # 1. OWASP security headers present on API responses
    live = await client.get("/api/v1/health/live")
    assert live.status_code == 200
    assert live.headers.get("x-content-type-options") == "nosniff"
    assert live.headers.get("x-frame-options") == "DENY"
    assert live.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
    assert "permissions-policy" in live.headers

    # 2. Tampered / malformed Bearer tokens rejected with 401
    for bad_header in ["", "Bearer invalid.jwt.token", "Basic dXNlcjpwYXNz"]:
        headers = {"Authorization": bad_header} if bad_header else {}
        res = await client.get("/api/v1/projects", headers=headers)
        assert res.status_code == 401

    # 3. BVA on registration password (7 invalid vs 8 valid)
    short_pw = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "bva1@testflow.org",
            "password": "Ab1",
            "full_name": "BVA User",
            "role": "tester",
        },
    )
    assert short_pw.status_code == 422

    seven_pw = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "bva2@testflow.org",
            "password": "Abcd123",
            "full_name": "BVA User",
            "role": "tester",
        },
    )
    assert seven_pw.status_code == 422

    eight_pw = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "bva3@testflow.org",
            "password": "Abcd1234",
            "full_name": "BVA User",
            "role": "tester",
        },
    )
    assert eight_pw.status_code == 201

    token = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": "bva3@testflow.org", "password": "Abcd1234"},
        )
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 4. BVA on pagination page_size (0 invalid, 1 valid, 100 valid, 101 invalid)
    assert (await client.get("/api/v1/projects?page_size=0", headers=headers)).status_code == 422
    assert (await client.get("/api/v1/projects?page_size=1", headers=headers)).status_code == 200
    assert (await client.get("/api/v1/projects?page_size=100", headers=headers)).status_code == 200
    assert (await client.get("/api/v1/projects?page_size=101", headers=headers)).status_code == 422

    # 5. Create project with SQLi/XSS-like string -> stored safely, never executes SQL
    proj_res = await client.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "name": "'; DROP TABLE projects; -- <script>alert(1)</script>",
            "key": "SEC1",
            "base_url": "http://127.0.0.1:8000",
        },
    )
    assert proj_res.status_code == 201
    proj_id = proj_res.json()["id"]

    # BVA on test step timeout_ms (499 invalid, 500 valid, 30000 valid, 30001 invalid)
    for bad_timeout in (499, 30001):
        res_bad = await client.post(
            f"/api/v1/projects/{proj_id}/test-cases",
            headers=headers,
            json={
                "title": "BVA Timeout Check",
                "type": "web",
                "steps": [
                    {
                        "step_order": 1,
                        "action": "goto",
                        "input_value": "/",
                        "timeout_ms": bad_timeout,
                    }
                ],
            },
        )
        assert res_bad.status_code == 422

    tc_ok = await client.post(
        f"/api/v1/projects/{proj_id}/test-cases",
        headers=headers,
        json={
            "title": "=CMD|' /C calc'!A0 formula injection check",
            "type": "web",
            "steps": [
                {"step_order": 1, "action": "goto", "input_value": "/", "timeout_ms": 500},
                {
                    "step_order": 2,
                    "action": "assert_title",
                    "expected_value": "x",
                    "timeout_ms": 30000,
                },
            ],
        },
    )
    assert tc_ok.status_code == 201

    # CSV export neutralizes leading '=' formula injection character
    csv_res = await client.get(f"/api/v1/projects/{proj_id}/test-cases/export.csv", headers=headers)
    assert csv_res.status_code == 200
    assert "'=CMD" in csv_res.text

    # BVA on AI max_cases (0 and 13 rejected with 422)
    for bad_max in (0, 13):
        ai_bad = await client.post(
            f"/api/v1/projects/{proj_id}/ai/generate-test-cases",
            headers=headers,
            json={
                "input_type": "user_story",
                "content": "Valid requirement text longer than ten chars.",
                "max_cases": bad_max,
            },
        )
        assert ai_bad.status_code == 422

    # SQLi fuzz in search query returns safely (200, never 500)
    fuzz = await client.get(
        f"/api/v1/projects/{proj_id}/test-cases?search=' OR '1'='1",
        headers=headers,
    )
    assert fuzz.status_code == 200

    # Performance smoke benchmark (20 requests each, p95 < 300 ms NFR-005 target)
    latencies: list[float] = []
    for _ in range(20):
        t0 = time.perf_counter()
        r = await client.get("/api/v1/analytics/summary", headers=headers)
        latencies.append((time.perf_counter() - t0) * 1000)
        assert r.status_code == 200
    p95 = statistics.quantiles(latencies, n=20)[18]
    assert p95 < 300.0, f"analytics/summary p95 too high: {p95:.1f} ms"
