"""TestSchedule and ScheduleExecutionLog ORM models (FR-026)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin


class TestSchedule(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Persisted schedule configuration for automated test cases or test suites."""

    __tablename__ = "test_schedules"
    __table_args__ = (
        CheckConstraint(
            "target_type IN ('test_case', 'suite')",
            name="ck_test_schedules_target_type_valid",
        ),
        CheckConstraint(
            "schedule_type IN ('once', 'daily', 'weekly', 'interval', 'cron')",
            name="ck_test_schedules_schedule_type_valid",
        ),
        CheckConstraint(
            "missed_run_policy IN ('skip', 'run_once')",
            name="ck_test_schedules_missed_policy_valid",
        ),
        CheckConstraint(
            "step_timeout_seconds >= 1 AND step_timeout_seconds <= 30",
            name="ck_test_schedules_step_timeout_range",
        ),
        CheckConstraint(
            "run_timeout_seconds >= 5 AND run_timeout_seconds <= 120",
            name="ck_test_schedules_run_timeout_range",
        ),
        CheckConstraint(
            "grace_period_minutes >= 1 AND grace_period_minutes <= 1440",
            name="ck_test_schedules_grace_range",
        ),
        CheckConstraint("missed_run_count >= 0", name="ck_test_schedules_missed_nonneg"),
        CheckConstraint("total_triggers >= 0", name="ck_test_schedules_triggers_nonneg"),
        Index("ix_test_schedules_enabled_next_run", "enabled", "next_run_at"),
        Index("ix_test_schedules_project_enabled", "project_id", "enabled"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    target_type: Mapped[str] = mapped_column(String(20), nullable=False)
    test_case_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("test_cases.id", ondelete="CASCADE"),
        nullable=True,
    )
    suite_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("test_suites.id", ondelete="CASCADE"),
        nullable=True,
    )
    schedule_type: Mapped[str] = mapped_column(String(20), nullable=False)
    run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    time_of_day: Mapped[str | None] = mapped_column(String(5), nullable=True)
    days_of_week: Mapped[list[int]] = mapped_column(JSONType, default=list, nullable=False)
    interval_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cron_expression: Mapped[str | None] = mapped_column(String(120), nullable=True)
    timezone_name: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    environment_url: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    step_timeout_seconds: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    run_timeout_seconds: Mapped[int] = mapped_column(Integer, default=90, nullable=False)
    headless: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    allow_overlap: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    missed_run_policy: Mapped[str] = mapped_column(String(20), default="skip", nullable=False)
    grace_period_minutes: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_run_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("test_runs.id", ondelete="SET NULL"),
        nullable=True,
    )
    last_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    missed_run_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_triggers: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    active_run_lock_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    execution_logs: Mapped[list[ScheduleExecutionLog]] = relationship(
        back_populates="schedule",
        cascade="all, delete-orphan",
    )


class ScheduleExecutionLog(UUIDPrimaryKeyMixin, Base):
    """Audit history of schedule trigger attempts, overlap skips, and missed runs."""

    __tablename__ = "schedule_execution_logs"
    __table_args__ = (
        CheckConstraint(
            "trigger_source IN ('scheduled', 'manual', 'catchup')",
            name="ck_schedule_logs_source_valid",
        ),
        CheckConstraint(
            "outcome IN ("
            "'triggered', 'skipped_overlap', 'missed_skipped', "
            "'disabled_after_once', 'failed_to_trigger'"
            ")",
            name="ck_schedule_logs_outcome_valid",
        ),
        Index("ix_schedule_logs_schedule_executed", "schedule_id", "executed_at"),
    )

    schedule_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("test_schedules.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    test_run_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("test_runs.id", ondelete="SET NULL"),
        nullable=True,
    )
    trigger_source: Mapped[str] = mapped_column(String(20), nullable=False)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    scheduled_for: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    executed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    detail: Mapped[str] = mapped_column(Text, default="", nullable=False)

    schedule: Mapped[TestSchedule] = relationship(back_populates="execution_logs")
