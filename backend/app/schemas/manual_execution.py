"""Pydantic v2 schemas for Manual Test Execution sessions, steps, and evidence."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import DefectPriority, DefectSeverity, ManualSessionStatus, ManualStepStatus

ManualFinalResult = Literal["passed", "failed", "blocked", "skipped"]


class ManualSessionCreateRequest(BaseModel):
    test_case_id: uuid.UUID
    test_run_id: uuid.UUID | None = None
    test_result_id: uuid.UUID | None = None
    retest_of_session_id: uuid.UUID | None = None
    notes: str = Field(default="", max_length=4000)


class ManualStepUpdateRequest(BaseModel):
    actual_result: str | None = Field(default=None, max_length=4000)
    status: ManualStepStatus | None = None
    notes: str | None = Field(default=None, max_length=2000)


class ManualSessionNotesRequest(BaseModel):
    notes: str = Field(default="", max_length=4000)


class ManualSessionCompleteRequest(BaseModel):
    notes: str | None = Field(default=None, max_length=4000)
    skip_pending: bool = False


class ManualDefectFromStepRequest(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    severity: DefectSeverity = DefectSeverity.HIGH
    priority: DefectPriority = DefectPriority.P2
    attach_step_evidence: bool = True


class ManualEvidenceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID
    step_result_id: uuid.UUID | None
    uploaded_by: uuid.UUID
    original_filename: str
    mime_type: str
    size_bytes: int
    created_at: datetime


class ManualStepResultRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID
    test_step_id: uuid.UUID | None
    step_order: int
    action: str
    selector: str
    input_value: str
    expected_result: str
    actual_result: str
    status: str
    notes: str
    executed_at: datetime | None


class ManualSessionSummaryRead(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    test_case_id: uuid.UUID
    test_case_code: str | None = None
    test_case_title: str | None = None
    test_run_id: uuid.UUID | None
    test_result_id: uuid.UUID | None
    retest_of_session_id: uuid.UUID | None
    tester_id: uuid.UUID
    tester_name: str | None = None
    status: ManualSessionStatus
    final_result: str | None
    computed_duration_ms: int
    step_count: int
    completed_step_count: int
    started_at: datetime
    paused_at: datetime | None
    completed_at: datetime | None
    created_at: datetime


class ManualSessionDetailRead(ManualSessionSummaryRead):
    preconditions_snapshot: str
    expected_result_snapshot: str
    notes: str
    accumulated_duration_ms: int
    resumed_at: datetime | None
    computed_final_result: str
    step_results: list[ManualStepResultRead] = Field(default_factory=list)
    evidence_attachments: list[ManualEvidenceRead] = Field(default_factory=list)
    final_result_rule: str

