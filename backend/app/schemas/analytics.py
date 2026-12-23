"""Pydantic v2 schemas for database-backed Analytics, Reports, and Activity Logs."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class DailyExecutionTrendPoint(BaseModel):
    date: str
    passed: int
    failed: int
    skipped: int
    error: int
    total: int
    pass_rate: float | None
    avg_duration_ms: float


class ProjectQualityTrendPoint(BaseModel):
    project_id: uuid.UUID
    project_key: str
    project_name: str
    total_cases: int
    total_runs: int
    passed_tests: int
    failed_tests: int
    skipped_tests: int
    pass_rate: float | None
    open_defects: int
    avg_duration_ms: float


class DefectsBySeverityItem(BaseModel):
    severity: str
    count: int


class MetricDefinition(BaseModel):
    key: str
    label: str
    formula: str


class RequirementsCoverageInfo(BaseModel):
    available: bool = False
    percentage: float | None = None
    note: str
    execution_coverage_pct: float | None = None
    automation_coverage_pct: float | None = None
    total_requirements: int = 0
    deprecated_requirements: int = 0
    with_linked_tests_count: int = 0
    executed_requirements_count: int = 0
    verified_requirements_count: int = 0
    untested_requirements_count: int = 0
    failing_requirements_count: int = 0
    unresolved_defect_requirements_count: int = 0
    req_test_design_coverage_pct: float | None = None
    req_execution_coverage_pct: float | None = None
    req_verification_coverage_pct: float | None = None


class AnalyticsSummaryRead(BaseModel):
    generated_at: datetime
    total_projects: int
    total_test_cases: int
    total_test_runs: int
    total_test_executions: int
    passed_tests: int
    failed_tests: int
    error_tests: int
    skipped_tests: int
    test_pass_percentage: float | None
    open_defects: int
    defects_by_severity: list[DefectsBySeverityItem]
    average_execution_duration_ms: float
    execution_trends: list[DailyExecutionTrendPoint]
    project_quality_trends: list[ProjectQualityTrendPoint]
    requirements_coverage: RequirementsCoverageInfo
    browser_comparison: list[dict[str, Any]] = Field(default_factory=list)
    recent_results: list[dict[str, Any]]
    metric_definitions: list[MetricDefinition]


class ReportGenerateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=160)
    project_id: uuid.UUID
    test_run_id: uuid.UUID | None = None
    suite_id: uuid.UUID | None = None
    category: str | None = None
    status: str | None = None
    date_from: date | None = None
    date_to: date | None = None
    format: Literal["pdf", "csv"] = "pdf"


class ReportRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    project_name: str | None = None
    test_run_id: uuid.UUID | None
    code: str
    title: str
    format: str
    total_cases: int
    passed_count: int
    flaky_count: int
    failed_count: int
    summary_payload: dict[str, Any]
    generated_by: uuid.UUID
    generated_by_name: str | None = None
    created_at: datetime


class ActivityLogRead(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID | None
    actor_name: str | None
    actor_role: str | None
    action: str
    entity_type: str
    entity_id: uuid.UUID | None
    metadata_json: dict[str, Any]
    created_at: datetime
