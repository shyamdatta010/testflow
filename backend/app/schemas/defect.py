"""Pydantic v2 schemas for Defect Tracking, lifecycle transitions, comments & attachments."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import DefectPriority, DefectSeverity, DefectStatus


class DefectLifecycleRead(BaseModel):
    states: list[dict[str, str]]
    transitions: dict[str, list[str]]


class DefectCommentCreateRequest(BaseModel):
    body: str = Field(min_length=1, max_length=4000)

    @field_validator("body")
    @classmethod
    def strip_body(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Comment cannot be empty.")
        return cleaned


class DefectCommentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    defect_id: uuid.UUID
    author_id: uuid.UUID
    author_name: str | None = None
    body: str
    created_at: datetime


class DefectAttachmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    defect_id: uuid.UUID
    uploaded_by: uuid.UUID
    original_filename: str
    mime_type: str
    size_bytes: int
    created_at: datetime


class DefectActivityRead(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID | None
    actor_name: str | None = None
    action: str
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class DefectCreateRequest(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(default="", max_length=5000)
    steps_to_reproduce: str = Field(default="", max_length=5000)
    expected_behavior: str = Field(default="", max_length=4000)
    actual_behavior: str = Field(default="", max_length=4000)
    severity: DefectSeverity = DefectSeverity.MEDIUM
    priority: DefectPriority = DefectPriority.P3
    assigned_to: uuid.UUID | None = None
    test_case_id: uuid.UUID | None = None
    test_run_id: uuid.UUID | None = None
    test_result_id: uuid.UUID | None = None

    @field_validator("title")
    @classmethod
    def strip_title(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("Defect title must be at least 3 characters.")
        return cleaned


class DefectFromResultConfirmRequest(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(default="", max_length=5000)
    steps_to_reproduce: str = Field(default="", max_length=5000)
    expected_behavior: str = Field(default="", max_length=4000)
    actual_behavior: str = Field(default="", max_length=4000)
    severity: DefectSeverity = DefectSeverity.HIGH
    priority: DefectPriority = DefectPriority.P2
    assigned_to: uuid.UUID | None = None
    attach_failure_screenshots: bool = True


class DefectDraftFromResultRead(BaseModel):
    project_id: uuid.UUID
    project_name: str
    test_case_id: uuid.UUID | None
    test_case_code: str | None
    test_case_title: str | None
    test_run_id: uuid.UUID
    test_run_name: str
    test_result_id: uuid.UUID
    title: str
    description: str
    steps_to_reproduce: str
    expected_behavior: str
    actual_behavior: str
    severity: DefectSeverity
    priority: DefectPriority
    screenshot_artifact_ids: list[uuid.UUID] = Field(default_factory=list)


class DefectUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    steps_to_reproduce: str | None = Field(default=None, max_length=5000)
    expected_behavior: str | None = Field(default=None, max_length=4000)
    actual_behavior: str | None = Field(default=None, max_length=4000)
    severity: DefectSeverity | None = None
    priority: DefectPriority | None = None
    assigned_to: uuid.UUID | None = None
    test_case_id: uuid.UUID | None = None
    test_run_id: uuid.UUID | None = None


class DefectTransitionRequest(BaseModel):
    target_status: DefectStatus
    comment: str = Field(default="", max_length=2000)


class DefectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    project_name: str | None = None
    code: str
    title: str
    description: str
    steps_to_reproduce: str
    expected_behavior: str
    actual_behavior: str
    severity: DefectSeverity
    priority: DefectPriority
    status: DefectStatus
    test_case_id: uuid.UUID | None
    test_case_code: str | None = None
    test_case_title: str | None = None
    test_run_id: uuid.UUID | None
    test_run_name: str | None = None
    test_result_id: uuid.UUID | None
    reported_by: uuid.UUID
    reporter_name: str | None = None
    assigned_to: uuid.UUID | None
    assignee_name: str | None = None
    allowed_transitions: list[DefectStatus] = Field(default_factory=list)
    comment_count: int = 0
    attachment_count: int = 0
    created_at: datetime
    updated_at: datetime


class DefectDetailRead(DefectRead):
    comments: list[DefectCommentRead] = Field(default_factory=list)
    attachments: list[DefectAttachmentRead] = Field(default_factory=list)
    activity: list[DefectActivityRead] = Field(default_factory=list)

