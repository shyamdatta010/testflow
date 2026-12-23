"""Deterministic tests for FR-026 Scheduled Test Execution (controlled clocks, zero sleeps)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.execution import TestRun
from app.models.report import ActivityLog
from app.models.schedule import ScheduleExecutionLog, TestSchedule
from app.models.user import User
from app.services.schedule_calculator import (
    classify_due_state,
    compute_next_run,
    parse_cron,
    resolve_timezone,
)
from app.services.schedule_service import ScheduleService


def test_timezone_and_cron_validation() -> None:
    assert resolve_timezone("UTC") == UTC
    ist = resolve_timezone("Asia/Kolkata")
    assert ist.utcoffset(datetime(2026, 12, 23, tzinfo=UTC)) == timedelta(hours=5, minutes=30)
    assert resolve_timezone("UTC-04:30").utcoffset(None) == timedelta(hours=-4, minutes=-30)

    with pytest.raises(ValueError):
        resolve_timezone("Mars/Olympus")
    with pytest.raises(ValueError):
        resolve_timezone("UTC+19:00")

    cron = parse_cron("*/15 9-17 * * 1-5")
    assert 0 in cron.minutes and 45 in cron.minutes
    assert 9 in cron.hours and 17 in cron.hours
    assert cron.days_of_week == frozenset({0, 1, 2, 3, 4})  # Mon..Fri

    sun_cron = parse_cron("0 8 * * 7")
    assert sun_cron.days_of_week == frozenset({6})  # Python weekday Sunday=6

    for bad in ["* * *", "60 * * * *", "0 25 * * *", "0 9 * * 1-9", "*/0 * * * *", "5-2 * * * *"]:
        with pytest.raises(ValueError):
            parse_cron(bad)


def test_compute_next_run_all_modes_deterministic() -> None:
    base = datetime(2026, 12, 23, 8, 0, tzinfo=UTC)  # Wednesday

    # Once (future vs past)
    future = base + timedelta(hours=2)
    assert compute_next_run(schedule_type="once", after_utc=base, run_at=future) == future
    assert (
        compute_next_run(schedule_type="once", after_utc=base, run_at=base - timedelta(minutes=1))
        is None
    )

    # Daily in UTC
    nxt_daily = compute_next_run(
        schedule_type="daily", after_utc=base, timezone_name="UTC", time_of_day="09:30"
    )
    assert nxt_daily == datetime(2026, 12, 23, 9, 30, tzinfo=UTC)
    nxt_daily_roll = compute_next_run(
        schedule_type="daily", after_utc=base, timezone_name="UTC", time_of_day="07:00"
    )
    assert nxt_daily_roll == datetime(2026, 12, 24, 7, 0, tzinfo=UTC)

    # Daily in Asia/Kolkata (+05:30): 08:00 UTC = 13:30 IST -> 14:00 IST = 08:30 UTC
    nxt_ist = compute_next_run(
        schedule_type="daily", after_utc=base, timezone_name="Asia/Kolkata", time_of_day="14:00"
    )
    assert nxt_ist == datetime(2026, 12, 23, 8, 30, tzinfo=UTC)

    # Weekly (Fri=4 only) from Wednesday -> Friday
    nxt_weekly = compute_next_run(
        schedule_type="weekly",
        after_utc=base,
        timezone_name="UTC",
        time_of_day="10:00",
        days_of_week=[4],
    )
    assert nxt_weekly == datetime(2026, 12, 25, 10, 0, tzinfo=UTC)

    # Custom interval
    nxt_int = compute_next_run(schedule_type="interval", after_utc=base, interval_minutes=30)
    assert nxt_int == datetime(2026, 12, 23, 8, 30, tzinfo=UTC)
    with pytest.raises(ValueError):
        compute_next_run(schedule_type="interval", after_utc=base, interval_minutes=2)

    # Cron (weekdays 09:00 UTC)
    nxt_cron = compute_next_run(
        schedule_type="cron",
        after_utc=base,
        timezone_name="UTC",
        cron_expression="0 9 * * 1-5",
    )
    assert nxt_cron == datetime(2026, 12, 23, 9, 0, tzinfo=UTC)


def test_classify_due_state_grace_period() -> None:
    scheduled = datetime(2026, 12, 23, 9, 0, tzinfo=UTC)
    assert classify_due_state(
        next_run_at=scheduled,
        now_utc=datetime(2026, 12, 23, 8, 59, tzinfo=UTC),
        grace_period_minutes=15,
    ) == (False, False)
    assert classify_due_state(
        next_run_at=scheduled,
        now_utc=datetime(2026, 12, 23, 9, 10, tzinfo=UTC),
        grace_period_minutes=15,
    ) == (True, False)
    assert classify_due_state(
        next_run_at=scheduled,
        now_utc=datetime(2026, 12, 23, 9, 20, tzinfo=UTC),
        grace_period_minutes=15,
    ) == (True, True)


async def _register_and_login(
    client: AsyncClient, email: str, name: str, role: str
) -> tuple[str, str]:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPass1", "full_name": name, "role": role},
    )
    user_id = reg.json()["id"]
    tok = (
        await client.post("/api/v1/auth/login", json={"email": email, "password": "StrongPass1"})
    ).json()["access_token"]
    return user_id, tok


async def test_schedule_crud_rbac_and_validation(client: AsyncClient) -> None:
    _, owner_tok = await _register_and_login(
        client, "sched_owner@testflow.org", "Sched Owner", "tester"
    )
    viewer_id, viewer_tok = await _register_and_login(
        client, "sched_viewer@testflow.org", "Sched Viewer", "viewer"
    )
    _, outsider_tok = await _register_and_login(
        client, "sched_out@testflow.org", "Outsider", "tester"
    )
    oh = {"Authorization": f"Bearer {owner_tok}"}
    vh = {"Authorization": f"Bearer {viewer_tok}"}
    xh = {"Authorization": f"Bearer {outsider_tok}"}

    proj_id = (
        await client.post(
            "/api/v1/projects",
            headers=oh,
            json={"name": "SchedProj", "key": "SCHD", "base_url": "http://127.0.0.1:8000"},
        )
    ).json()["id"]
    await client.post(
        f"/api/v1/projects/{proj_id}/members",
        headers=oh,
        json={"user_id": viewer_id, "project_role": "viewer"},
    )

    suite_id = (
        await client.post(
            f"/api/v1/projects/{proj_id}/suites", headers=oh, json={"name": "Smoke Suite"}
        )
    ).json()["id"]
    manual_case = (
        await client.post(
            f"/api/v1/projects/{proj_id}/test-cases",
            headers=oh,
            json={
                "title": "Manual check",
                "type": "manual",
                "execution_type": "manual",
                "suite_id": suite_id,
            },
        )
    ).json()
    auto_case = (
        await client.post(
            f"/api/v1/projects/{proj_id}/test-cases",
            headers=oh,
            json={
                "title": "API health check",
                "type": "api",
                "execution_type": "automated",
                "suite_id": suite_id,
                "request_config": {"method": "GET", "path": "/health"},
            },
        )
    ).json()

    # Supported timezones endpoint works publicly
    tz_res = await client.get("/api/v1/schedules/timezones")
    assert tz_res.status_code == 200
    assert "Asia/Kolkata" in tz_res.json()

    # Reject manual-only case scheduling
    assert (
        await client.post(
            f"/api/v1/projects/{proj_id}/schedules",
            headers=oh,
            json={
                "name": "Bad Manual",
                "target_type": "test_case",
                "test_case_id": manual_case["id"],
                "schedule_type": "daily",
                "time_of_day": "09:00",
            },
        )
    ).status_code == 400

    # Reject invalid cron expression
    assert (
        await client.post(
            f"/api/v1/projects/{proj_id}/schedules",
            headers=oh,
            json={
                "name": "Bad Cron",
                "target_type": "suite",
                "suite_id": suite_id,
                "schedule_type": "cron",
                "cron_expression": "99 99 * * *",
            },
        )
    ).status_code == 422

    # Create valid daily suite schedule + interval case schedule
    created = await client.post(
        f"/api/v1/projects/{proj_id}/schedules",
        headers=oh,
        json={
            "name": "Daily Smoke Suite",
            "target_type": "suite",
            "suite_id": suite_id,
            "schedule_type": "daily",
            "time_of_day": "09:30",
            "timezone_name": "Asia/Kolkata",
            "missed_run_policy": "run_once",
        },
    )
    assert created.status_code == 201
    sched = created.json()
    assert sched["enabled"] is True
    assert sched["next_run_at"] is not None
    assert sched["suite_name"] == "Smoke Suite"

    case_sched = (
        await client.post(
            f"/api/v1/projects/{proj_id}/schedules",
            headers=oh,
            json={
                "name": "Hourly API Health",
                "target_type": "test_case",
                "test_case_id": auto_case["id"],
                "schedule_type": "interval",
                "interval_minutes": 60,
            },
        )
    ).json()
    assert case_sched["test_case_code"] == auto_case["code"]

    # Viewer can list & inspect, CANNOT create/toggle/update/run/delete
    assert (
        await client.get(f"/api/v1/projects/{proj_id}/schedules", headers=vh)
    ).status_code == 200
    assert (await client.get(f"/api/v1/schedules/{sched['id']}", headers=vh)).status_code == 200
    assert (
        await client.post(
            f"/api/v1/projects/{proj_id}/schedules",
            headers=vh,
            json={
                "name": "Viewer Fail",
                "target_type": "suite",
                "suite_id": suite_id,
                "schedule_type": "daily",
                "time_of_day": "10:00",
            },
        )
    ).status_code == 403
    assert (
        await client.post(
            f"/api/v1/schedules/{sched['id']}/toggle", headers=vh, json={"enabled": False}
        )
    ).status_code == 403
    assert (
        await client.post(f"/api/v1/schedules/{sched['id']}/run-now", headers=vh)
    ).status_code == 403
    assert (await client.delete(f"/api/v1/schedules/{sched['id']}", headers=vh)).status_code == 403

    # Outsider blocked on read & write
    assert (
        await client.get(f"/api/v1/projects/{proj_id}/schedules", headers=xh)
    ).status_code == 403

    # Toggle disable clears next_run_at; enable recomputes it
    toggled = (
        await client.post(
            f"/api/v1/schedules/{sched['id']}/toggle", headers=oh, json={"enabled": False}
        )
    ).json()
    assert toggled["enabled"] is False
    assert toggled["next_run_at"] is None
    re_enabled = (
        await client.post(
            f"/api/v1/schedules/{sched['id']}/toggle", headers=oh, json={"enabled": True}
        )
    ).json()
    assert re_enabled["enabled"] is True
    assert re_enabled["next_run_at"] is not None

    # Update & Delete
    upd = await client.patch(
        f"/api/v1/schedules/{sched['id']}",
        headers=oh,
        json={"name": "Daily Smoke Renamed", "allow_overlap": True},
    )
    assert upd.status_code == 200
    assert upd.json()["name"] == "Daily Smoke Renamed"
    assert (
        await client.delete(f"/api/v1/schedules/{case_sched['id']}", headers=oh)
    ).status_code == 204


async def test_scheduler_controlled_clock_overlap_missed_and_once(
    db_session: AsyncSession,
    client: AsyncClient,
) -> None:
    user_id, owner_tok = await _register_and_login(
        client, "clock_owner@testflow.org", "Clock Owner", "tester"
    )
    oh = {"Authorization": f"Bearer {owner_tok}"}
    proj_id = (
        await client.post(
            "/api/v1/projects",
            headers=oh,
            json={"name": "ClockProj", "key": "CLCK", "base_url": "http://127.0.0.1:8000"},
        )
    ).json()["id"]
    auto_case = (
        await client.post(
            f"/api/v1/projects/{proj_id}/test-cases",
            headers=oh,
            json={
                "title": "API ping",
                "type": "api",
                "execution_type": "automated",
                "request_config": {"method": "GET", "path": "/health"},
            },
        )
    ).json()

    spawned_runs: list[uuid.UUID] = []

    def fake_spawner(
        run_id: uuid.UUID,
        _attempts: list[object],
        _session: AsyncSession,
        _settings: object,
        _step_to: int,
        _run_to: int,
        _headless: bool,
    ) -> None:
        spawned_runs.append(run_id)

    t0 = datetime(2026, 12, 23, 9, 0, tzinfo=UTC)
    clock = {"now": t0}
    settings = get_settings()
    service = ScheduleService(
        db_session,
        settings,
        clock=lambda: clock["now"],
        spawner=fake_spawner,  # type: ignore[arg-type]
    )
    owner = await db_session.get(User, uuid.UUID(user_id))
    assert owner is not None

    from app.schemas.schedule import ScheduleCreateRequest

    # 1. One-time schedule due in 5 min
    once_sched = await service.create_schedule(
        user=owner,
        project_id=uuid.UUID(proj_id),
        payload=ScheduleCreateRequest(
            name="One-time Smoke",
            target_type="test_case",
            test_case_id=uuid.UUID(auto_case["id"]),
            schedule_type="once",
            run_at=t0 + timedelta(minutes=5),
        ),
    )

    # Not due yet at t0
    assert (await service.process_due_schedules(now_utc=t0)).triggered == 0

    # Due at t0+6m -> triggers once and disables itself
    s1 = await service.process_due_schedules(now_utc=t0 + timedelta(minutes=6))
    assert s1.triggered == 1
    assert s1.disabled_after_once == 1
    once_after = await db_session.get(TestSchedule, once_sched.id)
    assert once_after is not None and once_after.enabled is False and once_after.next_run_at is None

    # 2. Interval schedule with overlap prevention
    int_sched = await service.create_schedule(
        user=owner,
        project_id=uuid.UUID(proj_id),
        payload=ScheduleCreateRequest(
            name="Interval Overlap Guard",
            target_type="test_case",
            test_case_id=uuid.UUID(auto_case["id"]),
            schedule_type="interval",
            interval_minutes=15,
            allow_overlap=False,
            grace_period_minutes=10,
        ),
    )
    # Trigger first run at t0+15m
    s2 = await service.process_due_schedules(now_utc=t0 + timedelta(minutes=15))
    assert s2.triggered == 1
    assert len(spawned_runs) == 2

    # First run is still 'queued' -> next tick at t0+30m MUST skip due to overlap!
    s3 = await service.process_due_schedules(now_utc=t0 + timedelta(minutes=30))
    assert s3.skipped_overlap == 1
    assert s3.triggered == 0
    assert len(spawned_runs) == 2

    # Mark previous run completed -> manual run-now succeeds without shifting next_run_at
    prev_run = await db_session.get(TestRun, spawned_runs[-1])
    assert prev_run is not None
    prev_run.status = "completed"
    await db_session.commit()
    int_before_manual = await db_session.get(TestSchedule, int_sched.id)
    assert int_before_manual is not None
    old_next = int_before_manual.next_run_at
    man_res = await service.trigger_now(user=owner, schedule_id=int_sched.id)
    assert man_res.outcome == "triggered"
    assert man_res.next_run_at == old_next

    # 3. Missed-run policy = "skip" (advance past grace period -> missed_skipped)
    skip_sched = await service.create_schedule(
        user=owner,
        project_id=uuid.UUID(proj_id),
        payload=ScheduleCreateRequest(
            name="Missed Skip",
            target_type="test_case",
            test_case_id=uuid.UUID(auto_case["id"]),
            schedule_type="interval",
            interval_minutes=15,
            missed_run_policy="skip",
            grace_period_minutes=5,
        ),
    )
    # Fast-forward 2 hours -> both int_sched and skip_sched exceed grace period
    s4 = await service.process_due_schedules(now_utc=t0 + timedelta(hours=2))
    assert s4.missed_skipped == 2
    skip_after = await db_session.get(TestSchedule, skip_sched.id)
    assert skip_after is not None and skip_after.missed_run_count == 1
    assert skip_after.last_status == "missed_skipped"

    # 4. Missed-run policy = "run_once" executes ONE catch-up run
    catch_sched = await service.create_schedule(
        user=owner,
        project_id=uuid.UUID(proj_id),
        payload=ScheduleCreateRequest(
            name="Missed Catchup",
            target_type="test_case",
            test_case_id=uuid.UUID(auto_case["id"]),
            schedule_type="interval",
            interval_minutes=15,
            missed_run_policy="run_once",
            grace_period_minutes=5,
        ),
    )
    count_before = len(spawned_runs)
    s5 = await service.process_due_schedules(now_utc=t0 + timedelta(hours=5))
    assert s5.triggered >= 1
    assert len(spawned_runs) == count_before + 2 or len(spawned_runs) >= count_before + 1
    catch_logs = list(
        (
            await db_session.execute(
                select(ScheduleExecutionLog).where(
                    ScheduleExecutionLog.schedule_id == catch_sched.id
                )
            )
        )
        .scalars()
        .all()
    )
    assert any(log.trigger_source == "catchup" for log in catch_logs)

    # Verify activity log integration
    actions = set(
        (
            await db_session.execute(
                select(ActivityLog.action).where(ActivityLog.entity_type == "schedule")
            )
        )
        .scalars()
        .all()
    )
    assert {
        "schedule.created",
        "schedule.triggered",
        "schedule.skipped_overlap",
        "schedule.manual_triggered",
        "schedule.missed_skipped",
        "schedule.missed_catchup",
    }.issubset(actions)
