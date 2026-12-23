"""Integration tests for the low-code Playwright Web Automation module."""

from __future__ import annotations

import asyncio
import socket
import threading
import time
from collections.abc import Iterator
from pathlib import Path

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
def web_demo_url() -> Iterator[str]:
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


async def _poll_run(client: AsyncClient, headers: dict[str, str], run_id: str) -> dict[str, object]:
    for _ in range(300):
        res = await client.get(f"/api/v1/runs/{run_id}", headers=headers)
        assert res.status_code == 200
        body = res.json()
        if body["status"] in {"completed", "failed", "cancelled", "pending_manual"}:
            return body  # type: ignore[no-any-return]
        await asyncio.sleep(0.2)
    raise AssertionError(f"Web run {run_id} did not finish in time.")


async def test_web_automation_catalog_and_validation(
    client: AsyncClient,
    web_demo_url: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "allow_local_targets", True)

    catalog = (await client.get("/api/v1/web-automation/actions")).json()
    action_ids = {a["id"] for a in catalog["actions"]}
    expected_actions = {
        "goto",
        "click",
        "fill",
        "select",
        "check",
        "wait_for",
        "assert_text",
        "assert_title",
        "assert_visible",
        "assert_url",
        "screenshot",
    }
    assert expected_actions | {"press", "uncheck"} == action_ids
    browsers = {b["id"]: b["available"] for b in catalog["browsers"]}
    assert browsers["chromium"] is True
    assert browsers == {"chromium": True, "firefox": True, "webkit": True}
    assert len(action_ids) == 13

    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "webqa@testflow.org",
            "password": "StrongPass1",
            "full_name": "Web QA",
            "role": "tester",
        },
    )
    token = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": "webqa@testflow.org", "password": "StrongPass1"},
        )
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    project_id = (
        await client.post(
            "/api/v1/projects",
            headers=headers,
            json={"name": "Web Lab", "key": "WEBL", "base_url": web_demo_url},
        )
    ).json()["id"]

    # Rejects missing selector, file:// scheme, and cross-origin URL
    bad_val = (
        await client.post(
            f"/api/v1/projects/{project_id}/web-automation/validate",
            headers=headers,
            json={
                "steps": [
                    {"step_order": 1, "action": "goto", "input_value": "file:///etc/passwd"},
                    {"step_order": 2, "action": "goto", "input_value": "https://example.org/login"},
                    {"step_order": 3, "action": "click", "selector": ""},
                ]
            },
        )
    ).json()
    assert bad_val["valid"] is False
    assert len(bad_val["issues"]) == 3


async def test_web_automation_full_playground_and_failure_steps(
    client: AsyncClient,
    web_demo_url: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "allow_local_targets", True)
    monkeypatch.setattr(settings, "artifact_storage_dir", str(tmp_path))

    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "webrunner@testflow.org",
            "password": "StrongPass1",
            "full_name": "Web Runner",
            "role": "tester",
        },
    )
    token = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": "webrunner@testflow.org", "password": "StrongPass1"},
        )
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    project_id = (
        await client.post(
            "/api/v1/projects",
            headers=headers,
            json={"name": "Playground App", "key": "PLAY", "base_url": web_demo_url},
        )
    ).json()["id"]

    suite_id = (
        await client.post(
            f"/api/v1/projects/{project_id}/suites", headers=headers, json={"name": "Browser suite"}
        )
    ).json()["id"]
    full_case = (
        await client.post(
            f"/api/v1/projects/{project_id}/test-cases",
            headers=headers,
            json={
                "title": "Complete Playground Order Flow",
                "suite_id": suite_id,
                "type": "web",
                "category": "smoke",
                "execution_type": "automated",
                "expected_result": "Order confirmed and summary page reached",
                "steps": [
                    {"step_order": 1, "action": "goto", "input_value": "/playground"},
                    {
                        "step_order": 2,
                        "action": "assert_title",
                        "expected_value": "Demo Shop Playground",
                        "timeout_ms": 5000,
                    },
                    {
                        "step_order": 3,
                        "action": "fill",
                        "selector": "#customer-name",
                        "input_value": "Ada Lovelace",
                    },
                    {
                        "step_order": 4,
                        "action": "select",
                        "selector": "#shipping-method",
                        "input_value": "express",
                    },
                    {"step_order": 5, "action": "check", "selector": "#accept-terms"},
                    {"step_order": 6, "action": "uncheck", "selector": "#accept-terms"},
                    {"step_order": 7, "action": "check", "selector": "#accept-terms"},
                    {
                        "step_order": 8,
                        "action": "press",
                        "selector": "#customer-name",
                        "input_value": "End",
                    },
                    {"step_order": 9, "action": "click", "selector": "#place-order"},
                    {
                        "step_order": 10,
                        "action": "wait_for",
                        "selector": "#order-status",
                        "timeout_ms": 5000,
                    },
                    {"step_order": 11, "action": "assert_visible", "selector": "#order-status"},
                    {
                        "step_order": 12,
                        "action": "assert_text",
                        "selector": "#order-status",
                        "expected_value": "Order confirmed for Ada Lovelace via express shipping",
                    },
                    {"step_order": 13, "action": "screenshot", "input_value": "confirmed-order"},
                    {"step_order": 14, "action": "click", "selector": "#nav-summary"},
                    {
                        "step_order": 15,
                        "action": "assert_url",
                        "expected_value": "/playground/summary",
                    },
                    {
                        "step_order": 16,
                        "action": "assert_title",
                        "expected_value": "Demo Shop Order Summary",
                    },
                ],
            },
        )
    ).json()
    assert full_case["steps"][1]["timeout_ms"] == 5000

    # Duplicating preserves per-step timeout_ms
    dup = (
        await client.post(f"/api/v1/test-cases/{full_case['id']}/duplicate", headers=headers)
    ).json()
    assert dup["steps"][1]["timeout_ms"] == 5000

    # Reject unknown browser engine cleanly
    bad_browser = await client.post(
        f"/api/v1/projects/{project_id}/web-automation/execute",
        headers=headers,
        json={"test_case_id": full_case["id"], "browser": "unknown"},
    )
    assert bad_browser.status_code == 422

    profiles = [
        {"browser": b, "width": 390, "height": 844} for b in ("chromium", "firefox", "webkit")
    ]
    # Execute the same order in each isolated engine

    queue = await client.post(
        f"/api/v1/projects/{project_id}/web-automation/execute",
        headers=headers,
        json={"test_case_id": full_case["id"], "browsers": profiles},
    )
    assert queue.status_code == 202
    run_id = queue.json()["id"]
    final_run = await _poll_run(client, headers, run_id)
    assert final_run["status"] == "completed"
    assert final_run["passed_count"] == 3

    results = (await client.get(f"/api/v1/runs/{run_id}/results", headers=headers)).json()
    assert {r["actual_output"]["browser"] for r in results} == {"chromium", "firefox", "webkit"}
    for r in results:
        shot = r["actual_output"]["steps"][12]["artifact_id"]
        image = (await client.get(f"/api/v1/artifacts/{shot}", headers=headers)).content
        assert image.startswith(b"\x89PNG")
        assert r["actual_output"]["viewport"] == {"width": 390, "height": 844}
    steps = results[0]["actual_output"]["steps"]
    assert len(steps) == 16
    assert all(s["status"] == "passed" for s in steps)
    assert all(s["duration_ms"] >= 0 for s in steps)
    shot_step = steps[12]
    assert shot_step["action"] == "screenshot"
    assert shot_step["artifact_id"] is not None
    shot_bytes = (
        await client.get(f"/api/v1/artifacts/{shot_step['artifact_id']}", headers=headers)
    ).content
    assert shot_bytes[:8] == b"\x89PNG\r\n\x1a\n"

    # Execute failing case to confirm failed step + skipped trailing steps + failure screenshot
    fail_case = (
        await client.post(
            f"/api/v1/projects/{project_id}/test-cases",
            headers=headers,
            json={
                "title": "Failing Title Check",
                "type": "web",
                "steps": [
                    {"step_order": 1, "action": "goto", "input_value": "/playground"},
                    {
                        "step_order": 2,
                        "action": "assert_title",
                        "expected_value": "Wrong Page Title",
                        "timeout_ms": 600,
                    },
                    {"step_order": 3, "action": "screenshot", "input_value": "never-reached"},
                ],
            },
        )
    ).json()
    fail_q = await client.post(
        f"/api/v1/projects/{project_id}/web-automation/execute",
        headers=headers,
        json={"test_case_id": fail_case["id"], "browsers": profiles},
    )
    assert fail_q.status_code == 202
    fail_run = await _poll_run(client, headers, fail_q.json()["id"])
    assert fail_run["status"] == "failed"

    fail_results = (
        await client.get(f"/api/v1/runs/{fail_q.json()['id']}/results", headers=headers)
    ).json()
    assert len(fail_results) == 3
    for r in fail_results:
        assert r["status"] == "failed"
        assert r["actual_output"]["steps"][1]["artifact_id"]
    f_steps = fail_results[0]["actual_output"]["steps"]
    assert f_steps[0]["status"] == "passed"
    assert f_steps[1]["status"] == "failed"
    assert f_steps[1]["artifact_id"] is not None
    assert "Wrong Page Title" in f_steps[1]["error_message"]
    assert f_steps[2]["status"] == "skipped"

    # A mixed suite expands the web case and its duplicate. Manual work stays pending once.
    await client.post(
        f"/api/v1/projects/{project_id}/test-cases",
        headers=headers,
        json={"suite_id": suite_id, "type": "manual", "title": "Visual review"},
    )
    batch = await client.post(
        f"/api/v1/projects/{project_id}/runs",
        headers=headers,
        json={
            "name": "Desktop suite",
            "suite_id": suite_id,
            "browsers": [{"browser": p["browser"]} for p in profiles],
        },
    )
    assert batch.status_code == 202
    suite_run = batch.json()["id"]
    assert (await _poll_run(client, headers, suite_run))["status"] == "pending_manual"
    rows = (await client.get(f"/api/v1/runs/{suite_run}/results", headers=headers)).json()
    assert len(rows) == 7
    assert {r["test_case_id"] for r in rows if r["status"] == "passed"} == {
        dup["id"],
        full_case["id"],
    }
    assert [r["actual_output"].get("viewport") for r in rows if r["status"] == "passed"] == [
        {"width": 1280, "height": 720}
    ] * 6
    summary = (
        await client.get(f"/api/v1/analytics/summary?project_id={project_id}", headers=headers)
    ).json()
    metrics = summary["browser_comparison"]
    assert len(metrics) == 3
    assert all(b["passed"] == 3 and b["failed"] == 1 and b["avg_duration_ms"] > 0 for b in metrics)
    for fmt in ("csv", "pdf"):
        report = (
            await client.post(
                "/api/v1/reports/generate",
                headers=headers,
                json={"project_id": project_id, "test_run_id": suite_run, "format": fmt},
            )
        ).json()
        assert len(report["summary_payload"]["browser_comparison"]) == 3
        download = await client.get(f"/api/v1/reports/{report['id']}/download", headers=headers)
        assert (
            download.content.startswith(b"%PDF") if fmt == "pdf" else b"webkit" in download.content
        )

    retry = await client.post(f"/api/v1/runs/{fail_q.json()['id']}/retry-failed", headers=headers)
    retry_id = retry.json()["id"]
    assert (await _poll_run(client, headers, retry_id))["failed_count"] == 3
    retries = (await client.get(f"/api/v1/runs/{retry_id}/results", headers=headers)).json()
    assert {r["actual_output"]["browser"] for r in retries} == {"chromium", "firefox", "webkit"}
    assert all(r["actual_output"]["profile"]["width"] == 390 for r in retries)

    monkeypatch.setenv("PLAYWRIGHT_BROWSERS_PATH", str(tmp_path / "empty"))
    missing = await client.post(
        f"/api/v1/projects/{project_id}/web-automation/execute",
        headers=headers,
        json={"test_case_id": full_case["id"], "browser": "firefox"},
    )
    assert missing.status_code == 503 and "install firefox" in missing.text


async def test_browser_selection_bounds() -> None:
    import uuid

    from fastapi import HTTPException
    from pydantic import ValidationError

    from app.schemas.run import RunCreateRequest
    from app.services.browser_service import check_attempts

    default = RunCreateRequest(name="Default").profiles()[0]
    assert default.browser == "chromium"
    for profiles in (
        [],
        [{"browser": "webkit", "width": 0}],
        [{"browser": "firefox", "height": 30000}],
        [{"browser": "webkit"}] * 2,
    ):
        with pytest.raises(ValidationError):
            RunCreateRequest.model_validate({"name": "Invalid", "browsers": profiles})
    with pytest.raises(HTTPException) as exc:
        await check_attempts([(uuid.uuid4(), default)] * 51)
    assert exc.value.status_code == 422
