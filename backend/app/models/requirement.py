"""Requirement and RequirementTestCaseLink (many-to-many RTM) ORM models."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import (
    RequirementCategory,
    RequirementMoscow,
    RequirementStatus,
    TestPriority,
)


class Requirement(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Software requirement (FR/NFR) managed per project for end-to-end RTM traceability."""

    __tablename__ = "requirements"
    __table_args__ = (
        UniqueConstraint("project_id", "code", name="uq_requirements_project_code"),
        CheckConstraint(
            "category IN ('functional', 'non_functional')",
            name="ck_requirements_category_valid",
        ),
        CheckConstraint(
            "priority IN ('critical', 'high', 'medium', 'low')",
            name="ck_requirements_priority_valid",
        ),
        CheckConstraint(
            "moscow IN ('must_have', 'should_have', 'could_have', 'wont_have')",
            name="ck_requirements_moscow_valid",
        ),
        CheckConstraint(
            "status IN ('draft', 'approved', 'in_progress', 'implemented', 'deprecated')",
            name="ck_requirements_status_valid",
        ),
        Index(
            "ix_requirements_filter",
            "project_id",
            "category",
            "moscow",
            "status",
            "priority",
        ),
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
    category: Mapped[str] = mapped_column(
        String(24),
        default=RequirementCategory.FUNCTIONAL.value,
        nullable=False,
    )
    acceptance_criteria: Mapped[str] = mapped_column(Text, default="", nullable=False)
    priority: Mapped[str] = mapped_column(
        String(16),
        default=TestPriority.MEDIUM.value,
        nullable=False,
    )
    moscow: Mapped[str] = mapped_column(
        String(20),
        default=RequirementMoscow.MUST_HAVE.value,
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(24),
        default=RequirementStatus.APPROVED.value,
        nullable=False,
    )
    version: Mapped[str] = mapped_column(String(24), default="1.0", nullable=False)
    owner_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    test_case_links: Mapped[list[RequirementTestCaseLink]] = relationship(
        back_populates="requirement",
        cascade="all, delete-orphan",
    )


class RequirementTestCaseLink(Base):
    """Many-to-many join table linking software requirements to test cases."""

    __tablename__ = "requirement_test_cases"

    requirement_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("requirements.id", ondelete="CASCADE"),
        primary_key=True,
        nullable=False,
    )
    test_case_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("test_cases.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
        nullable=False,
    )
    linked_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    linked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    requirement: Mapped[Requirement] = relationship(back_populates="test_case_links")
