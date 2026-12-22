"""Integration tests for Postman-inspired API Testing module on controlled demo_target."""

from __future__ import annotations

import asyncio
import socket
import threading
import time
from collections.abc import Iterator

import pytest
import uvicorn
from demo_target.app import demo_app
from httpx import AsyncClient

from app.core.config import get_settings


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture(scope="module")
def api_mock_url() -> Iterator[str]:
    port = _free_port()
    config = uvicorn.Config(demo_app, host="127.0.0.1", port=port, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 5
    while not server.started and time.time() < deadline:
        time.sleep(0.05)
    assert server.started
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=5)


async def test_api_methods_auth_assertions_limits_collections_and_convert(
    client: AsyncClient,
    api_mock_url: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "allow_local_targets", True)

    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "apitester@testflow.org",
            "password": "StrongPass1",
            "full_name": "API Tester",
            "role": "tester",
        },
    )
    token = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": "apitester@testflow.org", "password": "StrongPass1"},
        )
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "apioutsider@testflow.org",
            "password": "StrongPass1",
            "full_name": "API Outsider",
            "role": "developer",
        },
    )
    outsider_token = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": "apioutsider@testflow.org", "password": "StrongPass1"},
        )
    ).json()["access_token"]
    outsider_headers = {"Authorization": f"Bearer {outsider_token}"}

    project_id = (
        await client.post(
            "/api/v1/projects",
            headers=headers,
            json={"name": "API Lab", "key": "APIL", "base_url": api_mock_url},
        )
    ).json()["id"]

    # Collection + Saved Request (raw secret MUST NOT be stored!)
    col = (
        await client.post(
            f"/api/v1/projects/{project_id}/api-collections",
            headers=headers,
            json={"name": "Items & Auth", "description": "Core API endpoints"},
        )
    ).json()
    saved = (
        await client.post(
            f"/api/v1/projects/{project_id}/api-requests",
            headers=headers,
            json={
                "collection_id": col["id"],
                "name": "Secure Bearer Check",
                "method": "GET",
                "url": "/api/secure-bearer",
                "auth": {"type": "bearer", "token": "demo-secret-token"},
                "assertions": [
                    {"field": "status_code", "operator": "eq", "expected": 200},
                    {
                        "field": "content_type",
                        "operator": "contains",
                        "expected": "application/json",
                    },
                    {"field": "response_time_ms", "operator": "lt", "expected": 5000},
                    {"field": "json_key", "operator": "exists", "expected": "authenticated"},
                    {
                        "field": "json_key",
                        "operator": "eq",
                        "key": "scheme",
                        "expected": "bearer",
                        "value": "bearer",
                    },
                ],
            },
        )
    ).json()
    assert "demo-secret-token" not in str(saved["auth_config_json"])

    # Execute Bearer auth + ALL 5 assertions
    r_bearer = await client.post(
        f"/api/v1/projects/{project_id}/api-testing/execute",
        headers=headers,
        json={
            "saved_request_id": saved["id"],
            "method": "GET",
            "url": "/api/secure-bearer",
            "auth": {"type": "bearer", "token": "demo-secret-token"},
            "assertions": [
                {"field": "status_code", "operator": "eq", "expected": 200},
                {"field": "content_type", "operator": "contains", "expected": "application/json"},
                {"field": "response_time_ms", "operator": "lt", "expected": 5000},
                {"field": "json_key", "operator": "exists", "expected": "authenticated"},
                {
                    "field": "json_key",
                    "operator": "eq",
                    "key": "scheme",
                    "expected": "bearer",
                    "value": "bearer",
                },
            ],
        },
    )
    assert r_bearer.status_code == 200
    assert r_bearer.json()["ok"] is True
    assert r_bearer.json()["assertions_passed"] == 5

    # Execute API Key auth
    r_key = await client.post(
        f"/api/v1/projects/{project_id}/api-testing/execute",
        headers=headers,
        json={
            "method": "GET",
            "url": "/api/secure-apikey",
            "auth": {"type": "api_key", "header_name": "X-API-Key", "value": "demo-key-123"},
            "assertions": [{"field": "status_code", "operator": "eq", "expected": 200}],
        },
    )
    assert r_key.json()["ok"] is True

    # Execute POST, PUT, PATCH, DELETE
    for method, path, body, expected_status in [
        ("POST", "/api/items", {"name": "Bolt"}, 201),
        ("PUT", "/api/items/7", {"name": "Nut"}, 200),
        ("PATCH", "/api/items/7", {"name": "Washer"}, 200),
        ("DELETE", "/api/items/7", None, 200),
    ]:
        res = await client.post(
            f"/api/v1/projects/{project_id}/api-testing/execute",
            headers=headers,
            json={
                "method": method,
                "url": path,
                "body": body,
                "assertions": [
                    {"field": "status_code", "operator": "eq", "expected": expected_status}
                ],
            },
        )
        assert res.json()["ok"] is True, f"{method} {path} failed: {res.text}"

    # Verify response size limit (1 MiB cap) truncates large payload safely
    r_large = await client.post(
        f"/api/v1/projects/{project_id}/api-testing/execute",
        headers=headers,
        json={"method": "GET", "url": "/api/large"},
    )
    assert r_large.json()["truncated"] is True
    assert r_large.json()["response_size_bytes"] <= 1024 * 1024

    # Verify SSRF metadata host is strictly blocked
    r_ssrf = await client.post(
        f"/api/v1/projects/{project_id}/api-testing/execute",
        headers=headers,
        json={"method": "GET", "url": "http://169.254.169.254/latest/meta-data"},
    )
    assert r_ssrf.json()["ok"] is False
    assert r_ssrf.json()["status_code"] is None
    assert "metadata" in r_ssrf.json()["error_message"].lower()

    # Verify history recorded & secret not leaked
    hist = await client.get(f"/api/v1/projects/{project_id}/api-history", headers=headers)
    assert hist.status_code == 200
    assert len(hist.json()) == 8
    assert "demo-secret-token" not in hist.text
    assert "demo-key-123" not in hist.text

    # Outsider blocked with 403
    assert (
        await client.get(f"/api/v1/projects/{project_id}/api-history", headers=outsider_headers)
    ).status_code == 403

    # Convert to reusable automated test case and run inside engine!
    tc = await client.post(
        f"/api/v1/projects/{project_id}/api-testing/save-as-test-case",
        headers=headers,
        json={
            "title": "Health returns JSON healthy",
            "method": "GET",
            "url": "/health",
            "assertions": [
                {"field": "status_code", "operator": "eq", "expected": 200},
                {"field": "content_type", "operator": "contains", "expected": "application/json"},
            ],
        },
    )
    assert tc.status_code == 201
    run = await client.post(
        f"/api/v1/projects/{project_id}/runs",
        headers=headers,
        json={"name": "Converted API Case Run", "test_case_ids": [tc.json()["id"]]},
    )
    assert run.status_code == 202
    for _ in range(30):
        poll = (await client.get(f"/api/v1/runs/{run.json()['id']}", headers=headers)).json()
        if poll["status"] in {"completed", "failed"}:
            assert poll["status"] == "completed"
            assert poll["passed_count"] == 1
            break
        await asyncio.sleep(0.1)
    else:
        raise AssertionError("Converted test case run did not finish.")
