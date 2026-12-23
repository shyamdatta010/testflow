"""Pydantic v2 schemas for Requirements Management and Traceability Matrix (RTM)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import (
    RequirementCategory,
    RequirementMoscow,
    RequirementStatus,
    TestPriority,
)
from app.schemas.analytics import MetricDefinition

CoverageStatus = Literal[
    "untested",
    "linked_not_executed",
    "partially_executed",
    "fully_executed",
]

VerificationStatus = Literal[
    "untested",
    "not_executed",
    "failing",
    "blocked_by_defect",
    "partially_verified",
    "skipped",
    "verified",
]


class RequirementCreateRequest(BaseModel):
    code: str | None = Field(
        default=None,
        min_length=2,
        max_length=32,
        pattern=r"^[A-Za-z][A-Za-z0-9_-]*$",
    )
    title: str = Field(min_length=2, max_length=200)
    description: str = Field(default="", max_length=5000)
    category: RequirementCategory = RequirementCategory.FUNCTIONAL
    acceptance_criteria: str = Field(default="", max_length=5000)
    priority: TestPriority = TestPriority.MEDIUM
    moscow: RequirementMoscow = RequirementMoscow.MUST_HAVE
    status: RequirementStatus = RequirementStatus.APPROVED
    version: str = Field(default="1.0", min_length=1, max_length=24)
    owner_id: uuid.UUID | None = None
    test_case_ids: list[uuid.UUID] = Field(default_factory=list)

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str | None) -> str | None:
        return value.strip().upper() if value is not None else None

    @field_validator("title", "version")
    @classmethod
    def strip_required(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be empty.")
        return cleaned


class RequirementUpdateRequest(BaseModel):
    code: str | None = Field(
        default=None,
        min_length=2,
        max_length=32,
        pattern=r"^[A-Za-z][A-Za-z0-9_-]*$",
    )
    title: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    category: RequirementCategory | None = None
    acceptance_criteria: str | None = Field(default=None, max_length=5000)
    priority: TestPriority | None = None
    moscow: RequirementMoscow | None = None
    status: RequirementStatus | None = None
    version: str | None = Field(default=None, min_length=1, max_length=24)
    owner_id: uuid.UUID | None = None

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str | None) -> str | None:
        return value.strip().upper() if value is not None else None


class RequirementLinkRequest(BaseModel):
    test_case_ids: list[uuid.UUID] = Field(min_length=1, max_length=100)


class TestCaseRequirementsSyncRequest(BaseModel):
    requirement_ids: list[uuid.UUID] = Field(default_factory=list, max_length=100)


class LinkedTestCaseSummary(BaseModel):
    id: uuid.UUID
    code: str
    title: str
    type: str
    execution_type: str
    priority: str
    status: str


class RequirementRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    code: str
    title: str
    description: str
    category: RequirementCategory
    acceptance_criteria: str
    priority: TestPriority
    moscow: RequirementMoscow
    status: RequirementStatus
    version: str
    owner_id: uuid.UUID | None
    owner_name: str | None = None
    created_by: uuid.UUID
    linked_test_case_count: int = 0
    linked_test_cases: list[LinkedTestCaseSummary] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class TraceDefectRead(BaseModel):
    id: uuid.UUID
    code: str
    title: str
    severity: str
    priority: str
    status: str
    is_unresolved: bool
    test_case_id: uuid.UUID | None
    test_run_id: uuid.UUID | None
    test_result_id: uuid.UUID | None


class TraceExecutionResultRead(BaseModel):
    id: uuid.UUID
    test_run_id: uuid.UUID
    run_name: str
    run_status: str
    status: str
    duration_ms: int
    executed_at: datetime
    error_message: str | None = None


class TraceTestCaseRead(BaseModel):
    id: uuid.UUID
    code: str
    title: str
    type: str
    execution_type: str
    priority: str
    status: str
    latest_result: TraceExecutionResultRead | None = None
    defects: list[TraceDefectRead] = Field(default_factory=list)


class TraceabilityRowRead(BaseModel):
    requirement_id: uuid.UUID
    project_id: uuid.UUID
    code: str
    title: str
    description: str
    category: RequirementCategory
    acceptance_criteria: str
    priority: TestPriority
    moscow: RequirementMoscow
    status: RequirementStatus
    version: str
    owner_id: uuid.UUID | None
    owner_name: str | None = None
    linked_test_cases: list[TraceTestCaseRead]
    linked_defects: list[TraceDefectRead]
    latest_execution_summary: str
    coverage_status: CoverageStatus
    verification_status: VerificationStatus


class TraceabilitySummaryRead(BaseModel):
    total_requirements: int
    deprecated_count: int
    wont_have_count: int
    with_linked_tests_count: int
    executed_requirements_count: int
    verified_requirements_count: int
    untested_requirements_count: int
    failing_requirements_count: int
    unresolved_defect_requirements_count: int
    test_design_coverage_pct: float | None
    execution_coverage_pct: float | None
    verification_coverage_pct: float | None
    denominator_note: str


class TraceabilityMatrixRead(BaseModel):
    project_id: uuid.UUID
    project_key: str
    project_name: str
    generated_at: datetime
    summary: TraceabilitySummaryRead
    rows: list[TraceabilityRowRead]
    metric_definitions: list[MetricDefinition]
