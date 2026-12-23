"""Unit & integration tests for FR-043 Server-Sent Events live execution monitoring."""

from __future__ import annotations

import asyncio
import uuid

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.executors.event_stream import (
    RunEventBroker,
    format_heartbeat,
    get_run_event_broker,
    scrub_payload,
    scrub_sensitive_text,
)
from app.models.execution import TestRun
from app.models.user import User


def test_secret_scrubbing_and_heartbeat_format() -> None:
    raw = "Authorization: Bearer supersecretjwt123456 api_key=AIzaFakeSecretValue1234567890"
    cleaned = scrub_sensitive_text(raw)
    assert "supersecretjwt123456" not in cleaned
    assert "AIzaFakeSecretValue1234567890" not in cleaned
    assert "[REDACTED]" in cleaned

    nested = scrub_payload({"password": "MyPassword!1", "detail": "sk-1234567890abcdef1234"})
    assert nested["password"] == "[REDACTED]"
    assert "sk-1234567890abcdef1234" not in nested["detail"]

    hb = format_heartbeat()
    assert hb.startswith(": heartbeat ")
    assert hb.endswith("\n\n")


async def test_broker_bounded_buffer_replay_backpressure_and_cleanup() -> None:
    broker = RunEventBroker(max_buffer_size=3, max_queue_size=2)
    run_id = uuid.uuid4()

    # Publish 5 events into maxlen=3 ring buffer -> keeps seq 3, 4, 5
    for i in range(1, 6):
        broker.publish(run_id, "run.log", {"message": f"line-{i}"})
    assert [e.seq for e in broker.buffered_events(run_id)] == [3, 4, 5]

    # Subscribe with Last-Event-ID=3 -> replays seq 4, 5 only
    queue, replay, finished = broker.subscribe(run_id, last_event_id=3)
    assert [e.seq for e in replay] == [4, 5]
    assert finished is False
    assert broker.subscriber_count(run_id) == 1

    # Publish 3 events into max_queue_size=2 -> drops oldest cleanly without blocking
    broker.publish(run_id, "run.log", {"message": "live-6"})
    broker.publish(run_id, "run.log", {"message": "live-7"})
    broker.publish(run_id, "run.completed", {"status": "completed", "message": "done"})
    assert queue.qsize() == 2
    ev1 = queue.get_nowait()
    ev2 = queue.get_nowait()
    assert [ev1.seq, ev2.seq] == [7, 8]
    assert ev2.event_type == "run.completed"

    # Unsubscribe cleans up subscriber set
    broker.unsubscribe(run_id, queue)
    assert broker.subscriber_count(run_id) == 0


async def _register_login(client: AsyncClient, email: str, name: str, role: str) -> tuple[str, str]:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPass1", "full_name": name, "role": role},
    )
    tok = (
        await client.post("/api/v1/auth/login", json={"email": email, "password": "StrongPass1"})
    ).json()["access_token"]
    return reg.json()["id"], tok


async def test_sse_endpoint_auth_isolation_replay_cancellation_and_completion(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    owner_id, owner_tok = await _register_login(
        client, "sse_owner@testflow.org", "SSE Owner", "tester"
    )
    viewer_id, viewer_tok = await _register_login(
        client, "sse_viewer@testflow.org", "SSE Viewer", "viewer"
    )
    _, outsider_tok = await _register_login(
        client, "sse_out@testflow.org", "SSE Outsider", "tester"
    )
    oh = {"Authorization": f"Bearer {owner_tok}"}
    vh = {"Authorization": f"Bearer {viewer_tok}"}
    xh = {"Authorization": f"Bearer {outsider_tok}"}

    proj_id = (
        await client.post(
            "/api/v1/projects",
            headers=oh,
            json={"name": "SSEProj", "key": "SSEP", "base_url": "http://127.0.0.1:8000"},
        )
    ).json()["id"]
    await client.post(
        f"/api/v1/projects/{proj_id}/members",
        headers=oh,
        json={"user_id": viewer_id, "project_role": "viewer"},
    )

    owner = await db_session.get(User, uuid.UUID(owner_id))
    assert owner is not None

    # Create a queued run in DB
    run = TestRun(
        project_id=uuid.UUID(proj_id),
        name="Live SSE Demo Run",
        trigger_type="manual",
        environment_url="http://127.0.0.1:8000",
        status="running",
        total_count=2,
        triggered_by=owner.id,
    )
    db_session.add(run)
    await db_session.commit()
    await db_session.refresh(run)

    broker = get_run_event_broker()
    broker.clear_run(run.id)

    # 1. Unauthenticated -> 401
    assert (await client.get(f"/api/v1/runs/{run.id}/events")).status_code == 401

    # 2. Unauthorized outsider -> 403
    assert (await client.get(f"/api/v1/runs/{run.id}/events", headers=xh)).status_code == 403

    # 3. Missing run -> 404
    assert (await client.get(f"/api/v1/runs/{uuid.uuid4()}/events", headers=oh)).status_code == 404

    # 4. Pre-publish events + terminal completion, verify Viewer replays via Last-Event-ID
    broker.publish(run.id, "run.started", {"status": "running", "total_count": 2, "message": "go"})
    broker.publish(
        run.id,
        "case.completed",
        {
            "test_case_code": "SSEP-TC-001",
            "status": "passed",
            "completed": 1,
            "remaining": 1,
            "passed_count": 1,
            "failed_count": 0,
            "message": "Bearer secret-do-not-stream-12345 passed",
        },
    )
    broker.publish(
        run.id,
        "run.completed",
        {
            "status": "completed",
            "total_count": 2,
            "completed": 2,
            "remaining": 0,
            "passed_count": 2,
            "failed_count": 0,
            "duration_ms": 120,
            "message": "finished",
        },
    )

    resp = await client.get(
        f"/api/v1/runs/{run.id}/events",
        headers={**vh, "Last-Event-ID": "1"},
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/event-stream")
    assert resp.headers["x-accel-buffering"] == "no"
    body = resp.text
    assert "event: case.completed" in body
    assert "event: run.completed" in body
    assert "event: run.started" not in body  # skipped via Last-Event-ID: 1
    assert "secret-do-not-stream-12345" not in body
    assert "[REDACTED]" in body
    assert broker.subscriber_count(run.id) == 0

    # 5. Cancellation emits run.cancelled immediately even for queued run
    cancel_run = TestRun(
        project_id=uuid.UUID(proj_id),
        name="Cancelled Run",
        trigger_type="manual",
        environment_url="http://127.0.0.1:8000",
        status="queued",
        total_count=1,
        triggered_by=owner.id,
    )
    db_session.add(cancel_run)
    await db_session.commit()
    await db_session.refresh(cancel_run)

    broker.clear_run(cancel_run.id)
    assert (
        await client.post(f"/api/v1/runs/{cancel_run.id}/cancel", headers=oh)
    ).status_code == 200
    c_resp = await client.get(f"/api/v1/runs/{cancel_run.id}/events", headers=oh)
    assert c_resp.status_code == 200
    assert "event: run.cancelled" in c_resp.text

    # 6. Post-restart snapshot fallback for completed run with empty buffer
    broker.clear_run(run.id)
    run.status = "completed"
    run.passed_count = 2
    await db_session.commit()
    snap = await client.get(f"/api/v1/runs/{run.id}/events", headers=oh)
    assert snap.status_code == 200
    assert "event: run.completed" in snap.text
    assert '"passed_count": 2' in snap.text

    # Ensure no dangling event tasks remain
    await asyncio.sleep(0)
    assert broker.subscriber_count(run.id) == 0
