"""Scheduled test execution service & lightweight single-worker dispatcher (FR-026)."""

from __future__ import annotations

import asyncio
import logging
import uuid
from collections.abc import Callable
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import Engine, func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.executors.runner import execute_run_job
from app.models.execution import TestRun
from app.models.project import Project
from app.models.schedule import ScheduleExecutionLog, TestSchedule
from app.models.testing import TestCase, TestSuite
from app.models.user import User
from app.repositories.user_repo import ActivityLogRepository
from app.schemas.run import BrowserProfile
from app.schemas.schedule import (
    ScheduleCreateRequest,
    ScheduleExecutionLogRead,
    ScheduleRead,
    ScheduleTickSummary,
    ScheduleTriggerResponse,
    ScheduleUpdateRequest,
)
from app.services.browser_service import Attempt, suite_attempts
from app.services.project_service import ProjectService
from app.services.schedule_calculator import classify_due_state, compute_next_run, ensure_utc

logger = logging.getLogger(__name__)

# Single-worker dispatch guard & weak task tracking (avoids GC cancelling active runs).
_DISPATCH_LOCK = asyncio.Lock()
_SCHEDULED_TASKS: set[asyncio.Task[None]] = set()
_STALE_LOCK_SECONDS = 120

RunSpawner = Callable[
    [uuid.UUID, list[Attempt], AsyncSession, Settings, int, int, bool],
    None,
]


def _default_spawn_run(
    run_id: uuid.UUID,
    attempts: list[Attempt],
    session: AsyncSession,
    settings: Settings,
    step_timeout_seconds: int,
    run_timeout_seconds: int,
    headless: bool,
) -> None:
    sync_bind = session.get_bind()
    async_bind = AsyncEngine(sync_bind) if isinstance(sync_bind, Engine) else sync_bind
    session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
        bind=async_bind,  # type: ignore[arg-type]
        class_=AsyncSession,
        expire_on_commit=False,
    )
    task = asyncio.create_task(
        execute_run_job(
            run_id=run_id,
            test_case_ids=[cid for cid, _ in attempts],
            profiles=[p for _, p in attempts],
            session_factory=session_factory,
            settings=settings,
            step_timeout_seconds=step_timeout_seconds,
            run_timeout_seconds=run_timeout_seconds,
            headless=headless,
        )
    )
    _SCHEDULED_TASKS.add(task)
    task.add_done_callback(_SCHEDULED_TASKS.discard)


class ScheduleService:
    """Manages persisted test schedules, overlap prevention & restart recovery."""

    def __init__(
        self,
        session: AsyncSession,
        settings: Settings,
        *,
        clock: Callable[[], datetime] | None = None,
        spawner: RunSpawner | None = None,
    ) -> None:
        self._session = session
        self._settings = settings
        self._clock = clock or (lambda: datetime.now(UTC))
        self._spawner = spawner or _default_spawn_run
        self._projects = ProjectService(session)
        self._logs = ActivityLogRepository(session)

    def _now(self) -> datetime:
        return ensure_utc(self._clock())

    async def _enrich(self, schedule: TestSchedule) -> ScheduleRead:
        case_code: str | None = None
        case_title: str | None = None
        suite_name: str | None = None
        if schedule.test_case_id is not None:
            tc = await self._session.get(TestCase, schedule.test_case_id)
            if tc is not None:
                case_code = tc.code
                case_title = tc.title
        if schedule.suite_id is not None:
            suite = await self._session.get(TestSuite, schedule.suite_id)
            if suite is not None:
                suite_name = suite.name
        base = ScheduleRead.model_validate(schedule)
        return base.model_copy(
            update={
                "test_case_code": case_code,
                "test_case_title": case_title,
                "suite_name": suite_name,
            }
        )

    async def _validate_target(
        self,
        *,
        project_id: uuid.UUID,
        target_type: str,
        test_case_id: uuid.UUID | None,
        suite_id: uuid.UUID | None,
    ) -> tuple[uuid.UUID | None, uuid.UUID | None]:
        if target_type == "test_case":
            if test_case_id is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="test_case_id is required when target_type is 'test_case'.",
                )
            tc = await self._session.get(TestCase, test_case_id)
            if tc is None or tc.project_id != project_id:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Selected test case was not found in this project.",
                )
            if tc.execution_type != "automated" or tc.type == "manual":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        "Only automated API or Web test cases can be scheduled individually. "
                        "Manual test cases require human interaction."
                    ),
                )
            return tc.id, None

        if target_type == "suite":
            if suite_id is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="suite_id is required when target_type is 'suite'.",
                )
            suite = await self._session.get(TestSuite, suite_id)
            if suite is None or suite.project_id != project_id:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Selected test suite was not found in this project.",
                )
            auto_count = int(
                (
                    await self._session.execute(
                        select(func.count(TestCase.id)).where(
                            TestCase.project_id == project_id,
                            TestCase.suite_id == suite.id,
                            TestCase.execution_type == "automated",
                        )
                    )
                ).scalar_one()
            )
            if auto_count == 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Selected suite must contain at least one automated test case.",
                )
            return None, suite.id

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="target_type must be 'test_case' or 'suite'.",
        )

    def _compute_initial_next_run(
        self,
        *,
        schedule_type: str,
        timezone_name: str,
        run_at: datetime | None,
        time_of_day: str | None,
        days_of_week: list[int],
        interval_minutes: int | None,
        cron_expression: str | None,
        now_utc: datetime,
        enabled: bool,
    ) -> datetime | None:
        if not enabled:
            return None
        try:
            nxt = compute_next_run(
                schedule_type=schedule_type,
                after_utc=now_utc,
                timezone_name=timezone_name,
                run_at=run_at,
                time_of_day=time_of_day,
                days_of_week=days_of_week,
                interval_minutes=interval_minutes,
                cron_expression=cron_expression,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=str(exc),
            ) from exc
        if schedule_type == "once" and nxt is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="One-time schedule run_at must be in the future.",
            )
        return nxt

    async def create_schedule(
        self,
        *,
        user: User,
        project_id: uuid.UUID,
        payload: ScheduleCreateRequest,
    ) -> ScheduleRead:
        project = await self._projects.ensure_project_write_access(user=user, project_id=project_id)

        existing_count = int(
            (
                await self._session.execute(
                    select(func.count(TestSchedule.id)).where(TestSchedule.project_id == project.id)
                )
            ).scalar_one()
        )
        if existing_count >= self._settings.max_schedules_per_project:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Project schedule limit ({self._settings.max_schedules_per_project}) reached."
                ),
            )

        tc_id, suite_id = await self._validate_target(
            project_id=project.id,
            target_type=payload.target_type,
            test_case_id=payload.test_case_id,
            suite_id=payload.suite_id,
        )
        now = self._now()
        next_run_at = self._compute_initial_next_run(
            schedule_type=payload.schedule_type,
            timezone_name=payload.timezone_name,
            run_at=payload.run_at,
            time_of_day=payload.time_of_day,
            days_of_week=payload.days_of_week,
            interval_minutes=payload.interval_minutes,
            cron_expression=payload.cron_expression,
            now_utc=now,
            enabled=payload.enabled,
        )

        schedule = TestSchedule(
            project_id=project.id,
            created_by=user.id,
            name=payload.name.strip(),
            description=payload.description.strip(),
            target_type=payload.target_type,
            test_case_id=tc_id,
            suite_id=suite_id,
            schedule_type=payload.schedule_type,
            run_at=ensure_utc(payload.run_at) if payload.run_at else None,
            time_of_day=payload.time_of_day,
            days_of_week=list(payload.days_of_week),
            interval_minutes=payload.interval_minutes,
            cron_expression=payload.cron_expression,
            timezone_name=payload.timezone_name,
            environment_url=(payload.environment_url or project.base_url).strip(),
            step_timeout_seconds=payload.step_timeout_seconds,
            run_timeout_seconds=payload.run_timeout_seconds,
            headless=payload.headless,
            enabled=payload.enabled,
            allow_overlap=payload.allow_overlap,
            missed_run_policy=payload.missed_run_policy,
            grace_period_minutes=payload.grace_period_minutes,
            next_run_at=next_run_at,
        )
        self._session.add(schedule)
        await self._session.flush()
        await self._logs.record(
            user_id=user.id,
            action="schedule.created",
            entity_type="schedule",
            entity_id=schedule.id,
            metadata={
                "project_id": str(project.id),
                "name": schedule.name,
                "schedule_type": schedule.schedule_type,
                "next_run_at": next_run_at.isoformat() if next_run_at else None,
            },
        )
        await self._session.commit()
        await self._session.refresh(schedule)
        return await self._enrich(schedule)

    async def list_schedules(
        self,
        *,
        user: User,
        project_id: uuid.UUID,
        enabled: bool | None = None,
    ) -> list[ScheduleRead]:
        await self._projects.get_project_authorized(user=user, project_id=project_id)
        stmt = select(TestSchedule).where(TestSchedule.project_id == project_id)
        if enabled is not None:
            stmt = stmt.where(TestSchedule.enabled.is_(enabled))
        stmt = stmt.order_by(TestSchedule.created_at.desc())
        rows = list((await self._session.execute(stmt)).scalars().all())
        return [await self._enrich(r) for r in rows]

    async def get_schedule(self, *, user: User, schedule_id: uuid.UUID) -> ScheduleRead:
        schedule = await self._session.get(TestSchedule, schedule_id)
        if schedule is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Schedule not found.")
        await self._projects.get_project_authorized(user=user, project_id=schedule.project_id)
        return await self._enrich(schedule)

    async def update_schedule(
        self,
        *,
        user: User,
        schedule_id: uuid.UUID,
        payload: ScheduleUpdateRequest,
    ) -> ScheduleRead:
        schedule = await self._session.get(TestSchedule, schedule_id)
        if schedule is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Schedule not found.")
        await self._projects.ensure_project_write_access(user=user, project_id=schedule.project_id)

        data = payload.model_dump(exclude_unset=True)
        for field in (
            "name",
            "description",
            "target_type",
            "test_case_id",
            "suite_id",
            "schedule_type",
            "run_at",
            "time_of_day",
            "days_of_week",
            "interval_minutes",
            "cron_expression",
            "timezone_name",
            "environment_url",
            "step_timeout_seconds",
            "run_timeout_seconds",
            "headless",
            "enabled",
            "allow_overlap",
            "missed_run_policy",
            "grace_period_minutes",
        ):
            if field in data:
                val = data[field]
                if field == "run_at" and val is not None:
                    val = ensure_utc(val)
                setattr(schedule, field, val)

        tc_id, suite_id = await self._validate_target(
            project_id=schedule.project_id,
            target_type=schedule.target_type,
            test_case_id=schedule.test_case_id,
            suite_id=schedule.suite_id,
        )
        schedule.test_case_id = tc_id
        schedule.suite_id = suite_id

        schedule.next_run_at = self._compute_initial_next_run(
            schedule_type=schedule.schedule_type,
            timezone_name=schedule.timezone_name,
            run_at=schedule.run_at,
            time_of_day=schedule.time_of_day,
            days_of_week=list(schedule.days_of_week or []),
            interval_minutes=schedule.interval_minutes,
            cron_expression=schedule.cron_expression,
            now_utc=self._now(),
            enabled=schedule.enabled,
        )
        await self._logs.record(
            user_id=user.id,
            action="schedule.updated",
            entity_type="schedule",
            entity_id=schedule.id,
            metadata={"fields": sorted(data.keys())},
        )
        await self._session.commit()
        await self._session.refresh(schedule)
        return await self._enrich(schedule)

    async def set_enabled(
        self,
        *,
        user: User,
        schedule_id: uuid.UUID,
        enabled: bool,
    ) -> ScheduleRead:
        schedule = await self._session.get(TestSchedule, schedule_id)
        if schedule is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Schedule not found.")
        await self._projects.ensure_project_write_access(user=user, project_id=schedule.project_id)
        schedule.enabled = enabled
        schedule.next_run_at = (
            self._compute_initial_next_run(
                schedule_type=schedule.schedule_type,
                timezone_name=schedule.timezone_name,
                run_at=schedule.run_at,
                time_of_day=schedule.time_of_day,
                days_of_week=list(schedule.days_of_week or []),
                interval_minutes=schedule.interval_minutes,
                cron_expression=schedule.cron_expression,
                now_utc=self._now(),
                enabled=True,
            )
            if enabled
            else None
        )
        await self._logs.record(
            user_id=user.id,
            action="schedule.enabled" if enabled else "schedule.disabled",
            entity_type="schedule",
            entity_id=schedule.id,
        )
        await self._session.commit()
        await self._session.refresh(schedule)
        return await self._enrich(schedule)

    async def delete_schedule(self, *, user: User, schedule_id: uuid.UUID) -> None:
        schedule = await self._session.get(TestSchedule, schedule_id)
        if schedule is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Schedule not found.")
        await self._projects.ensure_project_write_access(user=user, project_id=schedule.project_id)
        await self._logs.record(
            user_id=user.id,
            action="schedule.deleted",
            entity_type="schedule",
            entity_id=schedule.id,
            metadata={"name": schedule.name},
        )
        await self._session.delete(schedule)
        await self._session.commit()

    async def get_history(
        self,
        *,
        user: User,
        schedule_id: uuid.UUID,
        limit: int = 50,
    ) -> list[ScheduleExecutionLogRead]:
        schedule = await self._session.get(TestSchedule, schedule_id)
        if schedule is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Schedule not found.")
        await self._projects.get_project_authorized(user=user, project_id=schedule.project_id)
        stmt = (
            select(ScheduleExecutionLog)
            .where(ScheduleExecutionLog.schedule_id == schedule.id)
            .order_by(ScheduleExecutionLog.executed_at.desc())
            .limit(min(limit, 200))
        )
        rows = list((await self._session.execute(stmt)).scalars().all())
        return [ScheduleExecutionLogRead.model_validate(r) for r in rows]

    async def _is_overlapping(self, schedule: TestSchedule) -> bool:
        if schedule.allow_overlap or schedule.last_run_id is None:
            return False
        last_run = await self._session.get(TestRun, schedule.last_run_id)
        return last_run is not None and last_run.status in {"queued", "running"}

    async def _resolve_case_ids(self, schedule: TestSchedule) -> list[uuid.UUID]:
        if schedule.target_type == "test_case" and schedule.test_case_id is not None:
            tc = await self._session.get(TestCase, schedule.test_case_id)
            if tc is None or tc.project_id != schedule.project_id:
                return []
            return [tc.id]
        if schedule.target_type == "suite" and schedule.suite_id is not None:
            stmt = (
                select(TestCase.id)
                .where(
                    TestCase.project_id == schedule.project_id,
                    TestCase.suite_id == schedule.suite_id,
                )
                .order_by(TestCase.code.asc())
            )
            return list((await self._session.execute(stmt)).scalars().all())
        return []

    async def _advance_schedule(self, schedule: TestSchedule, now_utc: datetime) -> None:
        if schedule.schedule_type == "once":
            schedule.enabled = False
            schedule.next_run_at = None
            return
        schedule.next_run_at = compute_next_run(
            schedule_type=schedule.schedule_type,
            after_utc=now_utc,
            timezone_name=schedule.timezone_name,
            run_at=schedule.run_at,
            time_of_day=schedule.time_of_day,
            days_of_week=list(schedule.days_of_week or []),
            interval_minutes=schedule.interval_minutes,
            cron_expression=schedule.cron_expression,
        )

    async def _dispatch_schedule(
        self,
        *,
        schedule: TestSchedule,
        trigger_source: str,
        triggered_by: uuid.UUID,
        scheduled_for: datetime | None,
        now_utc: datetime,
        advance: bool,
    ) -> ScheduleTriggerResponse:
        # Lightweight single-worker DB lock check to prevent duplicate execution.
        if (
            schedule.active_run_lock_at is not None
            and (now_utc - ensure_utc(schedule.active_run_lock_at)).total_seconds()
            < _STALE_LOCK_SECONDS
        ):
            log_row = ScheduleExecutionLog(
                schedule_id=schedule.id,
                project_id=schedule.project_id,
                trigger_source=trigger_source,
                outcome="skipped_overlap",
                scheduled_for=scheduled_for,
                executed_at=now_utc,
                detail="Dispatch lock active; skipped duplicate trigger.",
            )
            self._session.add(log_row)
            if advance:
                await self._advance_schedule(schedule, now_utc)
            await self._session.commit()
            return ScheduleTriggerResponse(
                schedule_id=schedule.id,
                outcome="skipped_overlap",
                detail=log_row.detail,
                next_run_at=schedule.next_run_at,
            )

        if await self._is_overlapping(schedule):
            schedule.last_status = "skipped_overlap"
            log_row = ScheduleExecutionLog(
                schedule_id=schedule.id,
                project_id=schedule.project_id,
                test_run_id=schedule.last_run_id,
                trigger_source=trigger_source,
                outcome="skipped_overlap",
                scheduled_for=scheduled_for,
                executed_at=now_utc,
                detail="Previous run is still queued or running; overlap prevented.",
            )
            self._session.add(log_row)
            await self._logs.record(
                user_id=triggered_by,
                action="schedule.skipped_overlap",
                entity_type="schedule",
                entity_id=schedule.id,
                metadata={"last_run_id": str(schedule.last_run_id)},
            )
            if advance:
                await self._advance_schedule(schedule, now_utc)
            await self._session.commit()
            return ScheduleTriggerResponse(
                schedule_id=schedule.id,
                outcome="skipped_overlap",
                test_run_id=schedule.last_run_id,
                detail=log_row.detail,
                next_run_at=schedule.next_run_at,
            )

        case_ids = await self._resolve_case_ids(schedule)
        if not case_ids:
            schedule.last_status = "failed_to_trigger"
            log_row = ScheduleExecutionLog(
                schedule_id=schedule.id,
                project_id=schedule.project_id,
                trigger_source=trigger_source,
                outcome="failed_to_trigger",
                scheduled_for=scheduled_for,
                executed_at=now_utc,
                detail="No executable test cases matched schedule target.",
            )
            self._session.add(log_row)
            if advance:
                await self._advance_schedule(schedule, now_utc)
            await self._session.commit()
            return ScheduleTriggerResponse(
                schedule_id=schedule.id,
                outcome="failed_to_trigger",
                detail=log_row.detail,
                next_run_at=schedule.next_run_at,
            )

        project = await self._session.get(Project, schedule.project_id)
        env_url = (
            schedule.environment_url.strip()
            if schedule.environment_url
            else (project.base_url if project else "http://127.0.0.1:8000")
        )
        attempts = await suite_attempts(
            self._session, case_ids, [BrowserProfile(browser="chromium")]
        )

        schedule.active_run_lock_at = now_utc
        try:
            run = TestRun(
                project_id=schedule.project_id,
                suite_id=schedule.suite_id,
                name=f"[Scheduled] {schedule.name}",
                trigger_type="scheduled",
                environment_url=env_url,
                status="queued",
                total_count=len(attempts),
                triggered_by=triggered_by,
            )
            self._session.add(run)
            await self._session.flush()

            schedule.last_run_id = run.id
            schedule.last_run_at = now_utc
            schedule.last_status = "queued"
            schedule.total_triggers += 1
            if advance:
                await self._advance_schedule(schedule, now_utc)

            log_row = ScheduleExecutionLog(
                schedule_id=schedule.id,
                project_id=schedule.project_id,
                test_run_id=run.id,
                trigger_source=trigger_source,
                outcome="triggered",
                scheduled_for=scheduled_for,
                executed_at=now_utc,
                detail=f"Queued {len(attempts)} test attempt(s) via {trigger_source} trigger.",
            )
            self._session.add(log_row)
            await self._logs.record(
                user_id=triggered_by,
                action=(
                    "schedule.manual_triggered"
                    if trigger_source == "manual"
                    else (
                        "schedule.missed_catchup"
                        if trigger_source == "catchup"
                        else "schedule.triggered"
                    )
                ),
                entity_type="schedule",
                entity_id=schedule.id,
                metadata={
                    "project_id": str(schedule.project_id),
                    "test_run_id": str(run.id),
                    "trigger_source": trigger_source,
                    "cases": len(attempts),
                },
            )
        finally:
            schedule.active_run_lock_at = None

        await self._session.commit()
        await self._session.refresh(run)
        self._spawner(
            run.id,
            attempts,
            self._session,
            self._settings,
            schedule.step_timeout_seconds,
            schedule.run_timeout_seconds,
            schedule.headless,
        )
        return ScheduleTriggerResponse(
            schedule_id=schedule.id,
            outcome="triggered",
            test_run_id=run.id,
            detail=log_row.detail,
            next_run_at=schedule.next_run_at,
        )

    async def trigger_now(self, *, user: User, schedule_id: uuid.UUID) -> ScheduleTriggerResponse:
        schedule = await self._session.get(TestSchedule, schedule_id)
        if schedule is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Schedule not found.")
        await self._projects.ensure_project_write_access(user=user, project_id=schedule.project_id)
        async with _DISPATCH_LOCK:
            return await self._dispatch_schedule(
                schedule=schedule,
                trigger_source="manual",
                triggered_by=user.id,
                scheduled_for=None,
                now_utc=self._now(),
                advance=False,
            )

    async def process_due_schedules(
        self, *, now_utc: datetime | None = None
    ) -> ScheduleTickSummary:
        """Process all enabled schedules due at or before now_utc (deterministic clock safe)."""
        now = ensure_utc(now_utc) if now_utc is not None else self._now()
        processed = 0
        triggered = 0
        skipped_overlap = 0
        missed_skipped = 0
        disabled_after_once = 0

        async with _DISPATCH_LOCK:
            stmt = (
                select(TestSchedule)
                .where(
                    TestSchedule.enabled.is_(True),
                    TestSchedule.next_run_at.is_not(None),
                    TestSchedule.next_run_at <= now,
                )
                .order_by(TestSchedule.next_run_at.asc())
            )
            due = list((await self._session.execute(stmt)).scalars().all())
            for schedule in due:
                processed += 1
                scheduled_for = ensure_utc(schedule.next_run_at)  # type: ignore[arg-type]
                _, is_missed = classify_due_state(
                    next_run_at=scheduled_for,
                    now_utc=now,
                    grace_period_minutes=schedule.grace_period_minutes,
                )
                was_once = schedule.schedule_type == "once"

                if is_missed and schedule.missed_run_policy == "skip":
                    schedule.missed_run_count += 1
                    schedule.last_status = "missed_skipped"
                    log_row = ScheduleExecutionLog(
                        schedule_id=schedule.id,
                        project_id=schedule.project_id,
                        trigger_source="scheduled",
                        outcome="missed_skipped",
                        scheduled_for=scheduled_for,
                        executed_at=now,
                        detail=(
                            f"Missed window exceeded grace period "
                            f"({schedule.grace_period_minutes}m); skipped per policy."
                        ),
                    )
                    self._session.add(log_row)
                    await self._logs.record(
                        user_id=schedule.created_by,
                        action="schedule.missed_skipped",
                        entity_type="schedule",
                        entity_id=schedule.id,
                        metadata={"scheduled_for": scheduled_for.isoformat()},
                    )
                    await self._advance_schedule(schedule, now)
                    await self._session.commit()
                    missed_skipped += 1
                    if was_once and not schedule.enabled:
                        disabled_after_once += 1
                    continue

                if is_missed and schedule.missed_run_policy == "run_once":
                    schedule.missed_run_count += 1
                    res = await self._dispatch_schedule(
                        schedule=schedule,
                        trigger_source="catchup",
                        triggered_by=schedule.created_by,
                        scheduled_for=scheduled_for,
                        now_utc=now,
                        advance=True,
                    )
                else:
                    res = await self._dispatch_schedule(
                        schedule=schedule,
                        trigger_source="scheduled",
                        triggered_by=schedule.created_by,
                        scheduled_for=scheduled_for,
                        now_utc=now,
                        advance=True,
                    )

                if res.outcome == "triggered":
                    triggered += 1
                elif res.outcome == "skipped_overlap":
                    skipped_overlap += 1
                if was_once and not schedule.enabled:
                    disabled_after_once += 1

        return ScheduleTickSummary(
            processed=processed,
            triggered=triggered,
            skipped_overlap=skipped_overlap,
            missed_skipped=missed_skipped,
            disabled_after_once=disabled_after_once,
        )


async def run_scheduler_loop(
    *,
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
    stop_event: asyncio.Event,
) -> None:
    """Lightweight single-worker background loop with startup missed-run recovery."""
    logger.info(
        "TestFlow single-worker scheduler started (poll=%ss)", settings.scheduler_poll_seconds
    )
    try:
        async with session_factory() as session:
            summary = await ScheduleService(session, settings).process_due_schedules()
            if summary.processed:
                logger.info("Scheduler startup recovery summary: %s", summary.model_dump())
    except Exception:  # noqa: BLE001
        logger.exception("Scheduler startup recovery encountered an error.")

    poll = max(5, settings.scheduler_poll_seconds)
    while not stop_event.is_set():
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=poll)
            break
        except TimeoutError:
            pass
        try:
            async with session_factory() as session:
                await ScheduleService(session, settings).process_due_schedules()
        except Exception:  # noqa: BLE001
            logger.exception("Scheduler tick encountered an error.")
    logger.info("TestFlow scheduler stopped cleanly.")
