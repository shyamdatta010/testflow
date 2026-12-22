"""Defect, DefectComment, and DefectAttachment ORM models."""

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
from app.models.enums import DefectPriority, DefectSeverity, DefectStatus


class Defect(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Tracked software defect optionally linked to a test case, run, and failed result."""

    __tablename__ = "defects"
    __table_args__ = (
        UniqueConstraint("project_id", "code", name="uq_defects_project_code"),
        CheckConstraint(
            "severity IN ('critical', 'high', 'medium', 'low')",
            name="ck_defects_severity_valid",
        ),
        CheckConstraint(
            "priority IN ('p1', 'p2', 'p3', 'p4')",
            name="ck_defects_priority_valid",
        ),
        CheckConstraint(
            "status IN ('new', 'open', 'in_progress', 'resolved', 'retest', 'closed', 'reopened')",
            name="ck_defects_status_valid",
        ),
        Index("ix_defects_filter", "project_id", "status", "severity", "assigned_to"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    steps_to_reproduce: Mapped[str] = mapped_column(Text, default="", nullable=False)
    expected_behavior: Mapped[str] = mapped_column(Text, default="", nullable=False)
    actual_behavior: Mapped[str] = mapped_column(Text, default="", nullable=False)
    severity: Mapped[str] = mapped_column(
        String(16),
        default=DefectSeverity.MEDIUM.value,
        nullable=False,
    )
    priority: Mapped[str] = mapped_column(
        String(8),
        default=DefectPriority.P3.value,
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(20),
        default=DefectStatus.NEW.value,
        nullable=False,
    )
    test_case_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("test_cases.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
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
    reported_by: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    assigned_to: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    comments: Mapped[list[DefectComment]] = relationship(
        back_populates="defect",
        cascade="all, delete-orphan",
        order_by="DefectComment.created_at",
    )
    attachments: Mapped[list[DefectAttachment]] = relationship(
        back_populates="defect",
        cascade="all, delete-orphan",
        order_by="DefectAttachment.created_at",
    )


class DefectComment(UUIDPrimaryKeyMixin, Base):
    """Timestamped discussion comment attached to a Defect."""

    __tablename__ = "defect_comments"

    defect_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("defects.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    author_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    defect: Mapped[Defect] = relationship(back_populates="comments")


class DefectAttachment(UUIDPrimaryKeyMixin, Base):
    """Uploaded or copied screenshot attachment linked to a Defect."""

    __tablename__ = "defect_attachments"

    defect_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("defects.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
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

    defect: Mapped[Defect] = relationship(back_populates="attachments")
