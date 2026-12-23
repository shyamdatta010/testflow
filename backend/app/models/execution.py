"""TestRun, TestResult, and Artifact ORM models."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JSONType, UUIDPrimaryKeyMixin
from app.models.enums import ResultStatus, RunStatus


class TestRun(UUIDPrimaryKeyMixin, Base):
    """A single execution batch of one or more automated or manual test cases."""

    __tablename__ = "test_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'running', 'pending_manual', 'completed', "
            "'failed', 'cancelled', 'interrupted')",
            name="ck_test_runs_status_valid",
        ),
        CheckConstraint("total_count >= 0", name="ck_test_runs_total_nonneg"),
        CheckConstraint("max_retries >= 0 AND max_retries <= 3", name="ck_test_runs_retries_range"),
        UniqueConstraint("project_id", "idempotency_key", name="uq_test_runs_project_idempotency"),
        Index("ix_test_runs_project_status_started", "project_id", "status", "started_at"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    suite_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("test_suites.id", ondelete="SET NULL"),
        nullable=True,
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    trigger_type: Mapped[str] = mapped_column(String(24), default="manual", nullable=False)
    environment_url: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default=RunStatus.QUEUED.value, nullable=False)
    total_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    passed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    flaky_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    skipped_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_retries: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    worker_heartbeat_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    triggered_by: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    results: Mapped[list[TestResult]] = relationship(
        back_populates="test_run",
        cascade="all, delete-orphan",
    )


class TestResult(UUIDPrimaryKeyMixin, Base):
    """Per-test-case execution outcome within a TestRun."""

    __tablename__ = "test_results"
    __table_args__ = (
        CheckConstraint(
            "status IN ('passed', 'flaky', 'failed', 'blocked', 'skipped', 'error')",
            name="ck_test_results_status_valid",
        ),
        Index("ix_test_results_run_status", "test_run_id", "status"),
    )

    test_run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("test_runs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    test_case_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("test_cases.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    status: Mapped[str] = mapped_column(
        String(16),
        default=ResultStatus.PASSED.value,
        nullable=False,
    )
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    actual_output: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    executed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    test_run: Mapped[TestRun] = relationship(back_populates="results")
    artifacts: Mapped[list[Artifact]] = relationship(
        back_populates="test_result",
        cascade="all, delete-orphan",
    )


class Artifact(UUIDPrimaryKeyMixin, Base):
    """Metadata for UUID-named screenshots, console logs, and API response dumps."""

    __tablename__ = "artifacts"

    test_result_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("test_results.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    type: Mapped[str] = mapped_column(String(32), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(500), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    test_result: Mapped[TestResult] = relationship(back_populates="artifacts")
