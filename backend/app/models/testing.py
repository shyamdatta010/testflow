"""TestSuite, TestCase, and TestStep ORM models."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import (
    ExecutionType,
    TestCaseType,
    TestCategory,
    TestPriority,
    TestSource,
    TestStatus,
)


class TestSuite(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Logical grouping of test cases within a project."""

    __tablename__ = "test_suites"
    __table_args__ = (UniqueConstraint("project_id", "name", name="uq_test_suites_project_name"),)

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_by: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )


class TestCase(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Automated (web/api) or manual test case definition."""

    __tablename__ = "test_cases"
    __table_args__ = (
        UniqueConstraint("project_id", "code", name="uq_test_cases_project_code"),
        CheckConstraint("type IN ('web', 'api', 'manual')", name="ck_test_cases_type_valid"),
        CheckConstraint(
            "category IN ('functional', 'regression', 'smoke', 'integration')",
            name="ck_test_cases_category_valid",
        ),
        CheckConstraint(
            "execution_type IN ('manual', 'automated')",
            name="ck_test_cases_execution_type_valid",
        ),
        CheckConstraint(
            "priority IN ('critical', 'high', 'medium', 'low')",
            name="ck_test_cases_priority_valid",
        ),
        CheckConstraint(
            "status IN ('draft', 'active', 'deprecated')",
            name="ck_test_cases_status_valid",
        ),
        CheckConstraint(
            "source IN ('manual', 'ai_generated')",
            name="ck_test_cases_source_valid",
        ),
        Index("ix_test_cases_filter", "project_id", "suite_id", "type", "status", "priority"),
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
        index=True,
        nullable=True,
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    type: Mapped[str] = mapped_column(String(16), default=TestCaseType.WEB.value, nullable=False)
    category: Mapped[str] = mapped_column(
        String(24),
        default=TestCategory.FUNCTIONAL.value,
        nullable=False,
    )
    execution_type: Mapped[str] = mapped_column(
        String(16),
        default=ExecutionType.AUTOMATED.value,
        nullable=False,
    )
    priority: Mapped[str] = mapped_column(
        String(16),
        default=TestPriority.MEDIUM.value,
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(16),
        default=TestStatus.ACTIVE.value,
        nullable=False,
    )
    tags: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    source: Mapped[str] = mapped_column(
        String(24),
        default=TestSource.MANUAL.value,
        nullable=False,
    )
    preconditions: Mapped[str] = mapped_column(Text, default="", nullable=False)
    expected_result: Mapped[str] = mapped_column(Text, default="", nullable=False)
    request_config: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    steps: Mapped[list[TestStep]] = relationship(
        back_populates="test_case",
        cascade="all, delete-orphan",
        order_by="TestStep.step_order",
    )


class TestStep(UUIDPrimaryKeyMixin, Base):
    """Ordered deterministic action/assertion step for a web or manual test case."""

    __tablename__ = "test_steps"
    __table_args__ = (
        UniqueConstraint("test_case_id", "step_order", name="uq_test_steps_case_order"),
        CheckConstraint("step_order >= 1", name="ck_test_steps_order_positive"),
        CheckConstraint(
            "timeout_ms IS NULL OR (timeout_ms >= 500 AND timeout_ms <= 30000)",
            name="ck_test_steps_timeout_ms_range",
        ),
    )

    test_case_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("test_cases.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    step_order: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[str] = mapped_column(String(48), nullable=False)
    selector: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    input_value: Mapped[str] = mapped_column(Text, default="", nullable=False)
    expected_value: Mapped[str] = mapped_column(Text, default="", nullable=False)
    timeout_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)

    test_case: Mapped[TestCase] = relationship(back_populates="steps")
