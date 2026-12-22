"""Integration tests running real HTTPX API & Playwright Chrome tests on demo_target."""

from __future__ import annotations

import asyncio
import socket
import threading
import time
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
import uvicorn
from demo_target.app import demo_app
from httpx import AsyncClient

from app.core.config import get_settings
from app.executors.url_guard import UnsafeTargetURLError, URLGuard


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture(scope="module")
def demo_server_url() -> Iterator[str]:
    """Run our controlled demo_target FastAPI app on an ephemeral localhost port."""
    port = _find_free_port()
    config = uvicorn.Config(demo_app, host="127.0.0.1", port=port, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 5
    while not server.started and time.time() < deadline:
        time.sleep(0.05)
    assert server.started, "Controlled demo_target server failed to start."
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=5)


def test_url_guard_blocks_unsafe_schemes_metadata_and_local_when_disabled() -> None:
    strict_guard = URLGuard(allow_local_targets=False)
    with pytest.raises(UnsafeTargetURLError):
        strict_guard.validate("file:///etc/passwd")
    with pytest.raises(UnsafeTargetURLError):
        strict_guard.validate("http://169.254.169.254/latest/meta-data")
    with pytest.raises(UnsafeTargetURLError):
        strict_guard.validate("http://127.0.0.1:8000/health")
    assert strict_guard.validate("https://example.org/health") == "https://example.org/health"

    local_guard = URLGuard(allow_local_targets=True)
    assert local_guard.validate("http://127.0.0.1:8000/health") == "http://127.0.0.1:8000/health"


async def _wait_for_terminal_run(
    client: AsyncClient, headers: dict[str, str], run_id: str
) -> dict[str, object]:
    for _ in range(150):
        res = await client.get(f"/api/v1/runs/{run_id}", headers=headers)
        assert res.status_code == 200
        body = res.json()
        if body["status"] in {"completed", "failed", "cancelled"}:
            return body  # type: ignore[no-any-return]
        await asyncio.sleep(0.2)
    raise AssertionError(f"Run {run_id} did not finish within timeout.")


async def test_batch_api_playwright_manual_artifacts_and_retry(
    client: AsyncClient,
    demo_server_url: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "artifact_storage_dir", str(tmp_path))
    monkeypatch.setattr(settings, "allow_local_targets", True)

    # Register owner & outsider
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "runner@testflow.org",
            "password": "StrongPass1",
            "full_name": "Runner QA",
            "role": "tester",
        },
    )
    owner_token = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": "runner@testflow.org", "password": "StrongPass1"},
        )
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {owner_token}"}

    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "other-runner@testflow.org",
            "password": "StrongPass1",
            "full_name": "Other User",
            "role": "developer",
        },
    )
    outsider_token = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": "other-runner@testflow.org", "password": "StrongPass1"},
        )
    ).json()["access_token"]
    outsider_headers = {"Authorization": f"Bearer {outsider_token}"}

    # Create project targeting owned demo_target server
    proj = (
        await client.post(
            "/api/v1/projects",
            headers=headers,
            json={
                "name": "Demo Shop",
                "key": "DEMO",
                "base_url": demo_server_url,
            },
        )
    ).json()
    project_id = proj["id"]

    # 1. Passing API test
    api_pass = (
        await client.post(
            f"/api/v1/projects/{project_id}/test-cases",
            headers=headers,
            json={
                "title": "Demo health returns healthy",
                "type": "api",
                "category": "smoke",
                "execution_type": "automated",
                "request_config": {
                    "method": "GET",
                    "path": "/health",
                    "assertions": [
                        {"field": "status_code", "operator": "eq", "expected": 200},
                        {
                            "field": "json_key",
                            "operator": "eq",
                            "key": "status",
                            "expected": "healthy",
                            "value": "healthy",
                        },
                    ],
                },
            },
        )
    ).json()

    # 2. Failing API test (expects 200 on 500 endpoint)
    api_fail = (
        await client.post(
            f"/api/v1/projects/{project_id}/test-cases",
            headers=headers,
            json={
                "title": "Intentional API 500 failure",
                "type": "api",
                "category": "regression",
                "execution_type": "automated",
                "request_config": {
                    "method": "GET",
                    "path": "/api/fail",
                    "assertions": [{"field": "status_code", "operator": "eq", "expected": 200}],
                },
            },
        )
    ).json()

    # 3. Timeout API test (1s step timeout against 3s slow endpoint)
    api_timeout = (
        await client.post(
            f"/api/v1/projects/{project_id}/test-cases",
            headers=headers,
            json={
                "title": "Slow endpoint timeout check",
                "type": "api",
                "category": "integration",
                "execution_type": "automated",
                "request_config": {"method": "GET", "path": "/api/slow"},
            },
        )
    ).json()

    # 4. Disallowed web action rejected safely (no arbitrary commands!)
    web_unsafe = (
        await client.post(
            f"/api/v1/projects/{project_id}/test-cases",
            headers=headers,
            json={
                "title": "Reject arbitrary shell action",
                "type": "web",
                "category": "functional",
                "execution_type": "automated",
                "steps": [{"step_order": 1, "action": "exec_shell", "input_value": "whoami"}],
            },
        )
    ).json()

    # 5. Manual case skipped automatically during batch execution
    manual_case = (
        await client.post(
            f"/api/v1/projects/{project_id}/test-cases",
            headers=headers,
            json={
                "title": "Manual visual review",
                "type": "manual",
                "execution_type": "manual",
            },
        )
    ).json()

    # 6. Real Playwright passing web test
    web_pass = (
        await client.post(
            f"/api/v1/projects/{project_id}/test-cases",
            headers=headers,
            json={
                "title": "Demo Shop valid login",
                "type": "web",
                "category": "smoke",
                "execution_type": "automated",
                "expected_result": "Welcome heading displayed",
                "steps": [
                    {"step_order": 1, "action": "goto", "input_value": "/login"},
                    {
                        "step_order": 2,
                        "action": "fill",
                        "selector": "input[name='email']",
                        "input_value": "demo@testflow.org",
                    },
                    {
                        "step_order": 3,
                        "action": "fill",
                        "selector": "input[name='password']",
                        "input_value": "DemoPass1",
                    },
                    {
                        "step_order": 4,
                        "action": "click",
                        "selector": "button[type='submit']",
                    },
                    {
                        "step_order": 5,
                        "action": "assert_text",
                        "selector": "#welcome",
                        "expected_value": "Welcome Demo Tester",
                    },
                ],
            },
        )
    ).json()

    # 7. Real Playwright failing web test -> must produce PNG screenshot artifact!
    web_fail = (
        await client.post(
            f"/api/v1/projects/{project_id}/test-cases",
            headers=headers,
            json={
                "title": "Demo Shop wrong welcome assertion",
                "type": "web",
                "category": "functional",
                "execution_type": "automated",
                "steps": [
                    {"step_order": 1, "action": "goto", "input_value": "/login"},
                    {
                        "step_order": 2,
                        "action": "assert_text",
                        "selector": "h1",
                        "expected_value": "Text That Does Not Exist",
                        "timeout_ms": 1000,
                    },
                ],
            },
        )
    ).json()

    # Trigger batch run -> must return 202 Accepted immediately
    queue_res = await client.post(
        f"/api/v1/projects/{project_id}/runs",
        headers=headers,
        json={
            "name": "Controlled Demo Batch",
            "test_case_ids": [
                api_pass["id"],
                api_fail["id"],
                api_timeout["id"],
                web_unsafe["id"],
                manual_case["id"],
                web_pass["id"],
                web_fail["id"],
            ],
            "step_timeout_seconds": 1,
            "run_timeout_seconds": 60,
            "headless": True,
        },
    )
    assert queue_res.status_code == 202
    run_id = queue_res.json()["id"]

    final_run = await _wait_for_terminal_run(client, headers, run_id)
    assert final_run["status"] == "failed"
    assert final_run["total_count"] == 7
    assert final_run["passed_count"] == 2
    assert final_run["skipped_count"] == 1
    assert final_run["failed_count"] == 4

    results_res = await client.get(f"/api/v1/runs/{run_id}/results", headers=headers)
    assert results_res.status_code == 200
    by_code = {r["test_case_code"]: r for r in results_res.json()}
    assert by_code[api_pass["code"]]["status"] == "passed"
    assert by_code[api_fail["code"]]["status"] == "failed"
    assert by_code[api_timeout["code"]]["status"] == "error"
    assert by_code[web_unsafe["code"]]["status"] == "error"
    assert by_code[manual_case["code"]]["status"] == "skipped"
    assert by_code[web_pass["code"]]["status"] == "passed"
    assert by_code[web_fail["code"]]["status"] == "failed"

    # Verify screenshot artifact exists, returns PNG bytes, and blocks outsider with 403
    fail_artifacts = by_code[web_fail["code"]]["artifacts"]
    screenshots = [a for a in fail_artifacts if a["type"] == "screenshot"]
    assert len(screenshots) == 1
    shot_id = screenshots[0]["id"]
    assert (
        await client.get(f"/api/v1/artifacts/{shot_id}", headers=outsider_headers)
    ).status_code == 403
    shot_resp = await client.get(f"/api/v1/artifacts/{shot_id}", headers=headers)
    assert shot_resp.status_code == 200
    assert shot_resp.content[:8] == b"\x89PNG\r\n\x1a\n"

    # Verify project stats updated from persisted run
    stats = (await client.get(f"/api/v1/projects/{project_id}/stats", headers=headers)).json()
    assert stats["total_runs"] == 1

    # Verify Retry Failed queues ONLY the 4 failed/errored cases
    retry_res = await client.post(f"/api/v1/runs/{run_id}/retry-failed", headers=headers)
    assert retry_res.status_code == 202
    assert retry_res.json()["total_count"] == 4
    await _wait_for_terminal_run(client, headers, retry_res.json()["id"])

    # Sanity check invalid run ID returns 404
    assert (await client.get(f"/api/v1/runs/{uuid.uuid4()}", headers=headers)).status_code == 404
