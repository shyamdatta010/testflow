"""Unit and integration tests for the complete TestFlow Defect Tracking module."""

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
from app.models.enums import DefectStatus
from app.services.defect_state_machine import (
    DefectStateMachine,
    InvalidDefectTransitionError,
)

# Minimal valid 1x1 PNG bytes for attachment upload tests.
_MINIMAL_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\x0bIDATx\x9cc`\x00\x02"
    b"\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture(scope="module")
def defect_demo_url() -> Iterator[str]:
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


def test_defect_state_machine_lifecycle_and_reopen() -> None:
    # Full happy path: New -> Open -> In Progress -> Resolved -> Retest -> Closed
    chain = [
        (DefectStatus.NEW, DefectStatus.OPEN),
        (DefectStatus.OPEN, DefectStatus.IN_PROGRESS),
        (DefectStatus.IN_PROGRESS, DefectStatus.RESOLVED),
        (DefectStatus.RESOLVED, DefectStatus.RETEST),
        (DefectStatus.RETEST, DefectStatus.CLOSED),
    ]
    for src, dst in chain:
        assert DefectStateMachine.validate_transition(src, dst) == dst

    # Reopen paths when retesting fails or issue regresses
    assert DefectStateMachine.validate_transition(DefectStatus.RETEST, DefectStatus.REOPENED)
    assert DefectStateMachine.validate_transition(DefectStatus.RESOLVED, DefectStatus.REOPENED)
    assert DefectStateMachine.validate_transition(DefectStatus.CLOSED, DefectStatus.REOPENED)
    assert DefectStateMachine.validate_transition(DefectStatus.REOPENED, DefectStatus.IN_PROGRESS)

    # Disallowed jumps
    for src, dst in [
        (DefectStatus.NEW, DefectStatus.CLOSED),
        (DefectStatus.NEW, DefectStatus.RETEST),
        (DefectStatus.OPEN, DefectStatus.RESOLVED),
        (DefectStatus.IN_PROGRESS, DefectStatus.CLOSED),
    ]:
        with pytest.raises(InvalidDefectTransitionError):
            DefectStateMachine.validate_transition(src, dst)


async def test_defect_crud_filters_attachments_lifecycle_and_auto_confirm(
    client: AsyncClient,
    defect_demo_url: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "artifact_storage_dir", str(tmp_path))
    monkeypatch.setattr(settings, "allow_local_targets", True)

    # Verify lifecycle endpoint
    lc = (await client.get("/api/v1/defects/lifecycle")).json()
    assert [s["id"] for s in lc["states"]] == [
        "new",
        "open",
        "in_progress",
        "resolved",
        "retest",
        "reopened",
        "closed",
    ]

    # Register reporter, developer, and outsider
    for email, name, role in [
        ("reporter@testflow.org", "QA Reporter", "tester"),
        ("dev@testflow.org", "Lead Dev", "developer"),
        ("outsider-bug@testflow.org", "Outsider", "developer"),
    ]:
        await client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": "StrongPass1", "full_name": name, "role": role},
        )

    rep_token = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": "reporter@testflow.org", "password": "StrongPass1"},
        )
    ).json()["access_token"]
    dev_login = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": "dev@testflow.org", "password": "StrongPass1"},
        )
    ).json()
    dev_id = dev_login["user"]["id"]
    out_token = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": "outsider-bug@testflow.org", "password": "StrongPass1"},
        )
    ).json()["access_token"]

    headers = {"Authorization": f"Bearer {rep_token}"}
    outsider_headers = {"Authorization": f"Bearer {out_token}"}

    project_id = (
        await client.post(
            "/api/v1/projects",
            headers=headers,
            json={"name": "Defect Shop", "key": "DSHP", "base_url": defect_demo_url},
        )
    ).json()["id"]

    # Add dev as project member
    await client.post(
        f"/api/v1/projects/{project_id}/members",
        headers=headers,
        json={"user_id": dev_id, "project_role": "developer"},
    )

    # Create a failing web test case and execute it to produce a screenshot
    fail_case = (
        await client.post(
            f"/api/v1/projects/{project_id}/test-cases",
            headers=headers,
            json={
                "title": "Checkout fails on wrong title",
                "type": "web",
                "priority": "critical",
                "expected_result": "Expected Playground title",
                "steps": [
                    {"step_order": 1, "action": "goto", "input_value": "/playground"},
                    {
                        "step_order": 2,
                        "action": "assert_title",
                        "expected_value": "Nonexistent Title",
                        "timeout_ms": 600,
                    },
                ],
            },
        )
    ).json()

    # Manual defect creation -> starts in 'new' with unique code
    d1 = (
        await client.post(
            f"/api/v1/projects/{project_id}/defects",
            headers=headers,
            json={
                "title": "Button label truncated on mobile",
                "description": "Primary CTA overflows viewport",
                "steps_to_reproduce": "1. Open /playground at 375px width",
                "expected_behavior": "Button fits cleanly inside form",
                "actual_behavior": "Right edge clipped",
                "severity": "medium",
                "priority": "p3",
                "assigned_to": dev_id,
                "test_case_id": fail_case["id"],
            },
        )
    ).json()
    assert d1["code"] == "DSHP-BUG-001"
    assert d1["status"] == "new"
    assert d1["assignee_name"] == "Lead Dev"
    assert d1["test_case_code"] == fail_case["code"]

    # Invalid lifecycle jump returns 409 Conflict
    bad_jump = await client.post(
        f"/api/v1/defects/{d1['id']}/transition",
        headers=headers,
        json={"target_status": "closed"},
    )
    assert bad_jump.status_code == 409

    # Walk full lifecycle + reopen on failed retest + close
    for target in [
        "open",
        "in_progress",
        "resolved",
        "retest",
        "reopened",
        "in_progress",
        "resolved",
        "retest",
        "closed",
    ]:
        tr = await client.post(
            f"/api/v1/defects/{d1['id']}/transition",
            headers=headers,
            json={"target_status": target, "comment": f"Moved to {target}"},
        )
        assert tr.status_code == 200
        assert tr.json()["status"] == target

    # Attachment validation & upload
    bad_mime = await client.post(
        f"/api/v1/defects/{d1['id']}/attachments",
        headers={**headers, "Content-Type": "text/plain", "X-Filename": "note.txt"},
        content=b"not an image",
    )
    assert bad_mime.status_code == 415

    fake_png = await client.post(
        f"/api/v1/defects/{d1['id']}/attachments",
        headers={**headers, "Content-Type": "image/png", "X-Filename": "fake.png"},
        content=b"definitely not png bytes",
    )
    assert fake_png.status_code == 400

    good_png = await client.post(
        f"/api/v1/defects/{d1['id']}/attachments",
        headers={**headers, "Content-Type": "image/png", "X-Filename": "mobile-bug.png"},
        content=_MINIMAL_PNG,
    )
    assert good_png.status_code == 201
    att_id = good_png.json()["id"]

    # Outsider blocked from downloading attachment
    assert (
        await client.get(f"/api/v1/defect-attachments/{att_id}", headers=outsider_headers)
    ).status_code == 403
    dl = await client.get(f"/api/v1/defect-attachments/{att_id}", headers=headers)
    assert dl.status_code == 200
    assert dl.content == _MINIMAL_PNG

    # Detail includes comments, attachments, and activity history
    detail = (await client.get(f"/api/v1/defects/{d1['id']}", headers=headers)).json()
    assert len(detail["comments"]) == 9
    assert len(detail["attachments"]) == 1
    assert len(detail["activity"]) >= 11

    # Run failing Playwright execution and test auto-draft + confirmation workflow
    run_q = await client.post(
        f"/api/v1/projects/{project_id}/web-automation/execute",
        headers=headers,
        json={"test_case_id": fail_case["id"], "browser": "chromium", "headless": True},
    )
    assert run_q.status_code == 202
    run_id = run_q.json()["id"]
    for _ in range(80):
        st = (await client.get(f"/api/v1/runs/{run_id}", headers=headers)).json()["status"]
        if st in {"completed", "failed"}:
            break
        await asyncio.sleep(0.2)
    results = (await client.get(f"/api/v1/runs/{run_id}/results", headers=headers)).json()
    failed_result_id = results[0]["id"]

    # Draft MUST NOT create a defect before user confirmation
    draft_res = await client.get(
        f"/api/v1/results/{failed_result_id}/defect-draft", headers=headers
    )
    assert draft_res.status_code == 200
    draft = draft_res.json()
    assert draft["test_case_id"] == fail_case["id"]
    assert draft["test_run_id"] == run_id
    assert draft["severity"] == "critical"
    assert len(draft["screenshot_artifact_ids"]) == 1

    before_count = (
        await client.get(f"/api/v1/projects/{project_id}/defects", headers=headers)
    ).json()["total"]
    assert before_count == 1

    # Confirm creation copies failure screenshot into defect_attachments
    confirmed = await client.post(
        f"/api/v1/results/{failed_result_id}/create-defect",
        headers=headers,
        json={
            "title": draft["title"],
            "description": draft["description"],
            "steps_to_reproduce": draft["steps_to_reproduce"],
            "expected_behavior": draft["expected_behavior"],
            "actual_behavior": draft["actual_behavior"],
            "severity": draft["severity"],
            "priority": draft["priority"],
            "attach_failure_screenshots": True,
        },
    )
    assert confirmed.status_code == 201
    d2 = confirmed.json()
    assert d2["code"] == "DSHP-BUG-002"
    assert d2["status"] == "new"
    assert d2["test_run_id"] == run_id
    assert d2["test_case_id"] == fail_case["id"]
    assert len(d2["attachments"]) == 1

    # Filtering by severity, priority, assignee & status works accurately
    crit_only = (
        await client.get(
            f"/api/v1/projects/{project_id}/defects?severity=critical&priority=p1&assigned_to=unassigned",
            headers=headers,
        )
    ).json()
    assert crit_only["total"] == 1
    assert crit_only["items"][0]["code"] == "DSHP-BUG-002"

    # Project stats reflect 1 open defect (d1 is closed, d2 is new)
    stats = (await client.get(f"/api/v1/projects/{project_id}/stats", headers=headers)).json()
    assert stats["open_defects"] == 1
