"""Manual Test Execution session, step result, and evidence attachment ORM models."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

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

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import ManualSessionStatus, ManualStepStatus


class ManualExecutionSession(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Interactive tester-driven execution session for a manual test case."""

    __tablename__ = "manual_execution_sessions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('in_progress', 'paused', 'completed', 'cancelled')",
            name="ck_manual_sessions_status_valid",
        ),
        CheckConstraint(
            "final_result IS NULL OR final_result IN ('passed', 'failed', 'blocked', 'skipped')",
            name="ck_manual_sessions_final_result_valid",
        ),
        CheckConstraint(
            "accumulated_duration_ms >= 0",
            name="ck_manual_sessions_duration_nonneg",
        ),
        Index(
            "ix_manual_sessions_project_case_status",
            "project_id",
            "test_case_id",
            "status",
        ),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    test_case_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("test_cases.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    test_run_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("test_runs.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    test_result_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("test_results.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    retest_of_session_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("manual_execution_sessions.id", ondelete="SET NULL"),
        nullable=True,
    )
    tester_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(20),
        default=ManualSessionStatus.IN_PROGRESS.value,
        nullable=False,
    )
    final_result: Mapped[str | None] = mapped_column(String(20), nullable=True)
    preconditions_snapshot: Mapped[str] = mapped_column(Text, default="", nullable=False)
    expected_result_snapshot: Mapped[str] = mapped_column(Text, default="", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    accumulated_duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    paused_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    step_results: Mapped[list[ManualStepResult]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="ManualStepResult.step_order",
    )
    evidence_attachments: Mapped[list[ManualEvidenceAttachment]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="ManualEvidenceAttachment.created_at",
    )


class ManualStepResult(UUIDPrimaryKeyMixin, Base):
    """Per-step expected/actual outcome recorded by a tester during a manual session."""

    __tablename__ = "manual_step_results"
    __table_args__ = (
        UniqueConstraint("session_id", "step_order", name="uq_manual_step_results_order"),
        CheckConstraint("step_order >= 1", name="ck_manual_step_results_order_pos"),
        CheckConstraint(
            "status IN ('pending', 'passed', 'failed', 'blocked', 'skipped')",
            name="ck_manual_step_results_status_valid",
        ),
    )

    session_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("manual_execution_sessions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    test_step_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("test_steps.id", ondelete="SET NULL"),
        nullable=True,
    )
    step_order: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[str] = mapped_column(String(48), nullable=False)
    selector: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    input_value: Mapped[str] = mapped_column(Text, default="", nullable=False)
    expected_result: Mapped[str] = mapped_column(Text, default="", nullable=False)
    actual_result: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(
        String(16),
        default=ManualStepStatus.PENDING.value,
        nullable=False,
    )
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    session: Mapped[ManualExecutionSession] = relationship(back_populates="step_results")


class ManualEvidenceAttachment(UUIDPrimaryKeyMixin, Base):
    """Magic-byte validated screenshot/evidence file uploaded during a manual session."""

    __tablename__ = "manual_evidence_attachments"

    session_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("manual_execution_sessions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    step_result_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("manual_step_results.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    uploaded_by: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    original_filename: Mapped[str] = mapped_column(String(200), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(500), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    session: Mapped[ManualExecutionSession] = relationship(back_populates="evidence_attachments")

