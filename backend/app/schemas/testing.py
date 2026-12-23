"""Pydantic v2 schemas for test suites, test cases, steps, and CSV import/export."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import (
    ExecutionType,
    RunStatus,
    TestCaseType,
    TestCategory,
    TestPriority,
    TestSource,
    TestStatus,
)


class TestSuiteCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=2000)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Suite name must be at least 2 characters.")
        return cleaned


class TestSuiteUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=2000)


class TestSuiteRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    name: str
    description: str
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime
    case_count: int = 0
    last_run_status: str | None = None


class SuiteRunHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    suite_id: uuid.UUID | None
    name: str
    status: RunStatus
    total_count: int
    passed_count: int
    flaky_count: int
    failed_count: int
    duration_ms: int
    started_at: datetime | None
    created_at: datetime


class TestStepDTO(BaseModel):
    step_order: int = Field(ge=1)
    action: str = Field(min_length=1, max_length=48)
    selector: str = Field(default="", max_length=300)
    input_value: str = Field(default="", max_length=4000)
    expected_value: str = Field(default="", max_length=4000)
    timeout_ms: int | None = Field(default=None, ge=500, le=30000)


class TestStepRead(TestStepDTO):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID


class TestCaseCreateRequest(BaseModel):
    suite_id: uuid.UUID | None = None
    title: str = Field(min_length=2, max_length=200)
    description: str = Field(default="", max_length=4000)
    type: TestCaseType = TestCaseType.WEB
    category: TestCategory = TestCategory.FUNCTIONAL
    execution_type: ExecutionType = ExecutionType.AUTOMATED
    priority: TestPriority = TestPriority.MEDIUM
    status: TestStatus = TestStatus.ACTIVE
    tags: list[str] = Field(default_factory=list)
    preconditions: str = Field(default="", max_length=4000)
    expected_result: str = Field(default="", max_length=4000)
    request_config: dict[str, Any] | None = None
    steps: list[TestStepDTO] = Field(default_factory=list)


class TestCaseUpdateRequest(BaseModel):
    suite_id: uuid.UUID | None = None
    title: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    type: TestCaseType | None = None
    category: TestCategory | None = None
    execution_type: ExecutionType | None = None
    priority: TestPriority | None = None
    status: TestStatus | None = None
    tags: list[str] | None = None
    preconditions: str | None = Field(default=None, max_length=4000)
    expected_result: str | None = Field(default=None, max_length=4000)
    request_config: dict[str, Any] | None = None
    steps: list[TestStepDTO] | None = None


class TestCaseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    suite_id: uuid.UUID | None
    suite_name: str | None = None
    code: str
    title: str
    description: str
    type: TestCaseType
    category: TestCategory
    execution_type: ExecutionType
    priority: TestPriority
    status: TestStatus
    tags: list[str]
    source: TestSource
    preconditions: str
    expected_result: str
    request_config: dict[str, Any] | None
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime
    steps: list[TestStepRead] = Field(default_factory=list)
    linked_requirements: list[dict[str, str]] = Field(default_factory=list)


class CsvImportError(BaseModel):
    row: int
    message: str


class CsvImportResult(BaseModel):
    imported_count: int
    failed_count: int
    errors: list[CsvImportError] = Field(default_factory=list)
    created_codes: list[str] = Field(default_factory=list)
