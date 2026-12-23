"""Pydantic v2 schemas for Scheduled Test Execution (FR-026)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.services.schedule_calculator import parse_cron, parse_time_of_day, resolve_timezone

ScheduleTargetTypeLiteral = Literal["test_case", "suite"]
ScheduleTypeLiteral = Literal["once", "daily", "weekly", "interval", "cron"]
MissedRunPolicyLiteral = Literal["skip", "run_once"]


class ScheduleCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    description: str = Field(default="", max_length=1000)
    target_type: ScheduleTargetTypeLiteral
    test_case_id: uuid.UUID | None = None
    suite_id: uuid.UUID | None = None
    schedule_type: ScheduleTypeLiteral
    run_at: datetime | None = None
    time_of_day: str | None = None
    days_of_week: list[int] = Field(default_factory=list, max_length=7)
    interval_minutes: int | None = Field(default=None, ge=5, le=43200)
    cron_expression: str | None = Field(default=None, max_length=120)
    timezone_name: str = Field(default="UTC", max_length=64)
    environment_url: str = Field(default="", max_length=500)
    step_timeout_seconds: int = Field(default=15, ge=1, le=30)
    run_timeout_seconds: int = Field(default=90, ge=5, le=120)
    headless: bool = True
    enabled: bool = True
    allow_overlap: bool = False
    missed_run_policy: MissedRunPolicyLiteral = "skip"
    grace_period_minutes: int = Field(default=15, ge=1, le=1440)

    @field_validator("timezone_name")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        resolve_timezone(value)
        return value.strip()

    @field_validator("time_of_day")
    @classmethod
    def validate_time_of_day(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        parse_time_of_day(value)
        return value.strip()

    @field_validator("cron_expression")
    @classmethod
    def validate_cron(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return parse_cron(value).expression

    @field_validator("days_of_week")
    @classmethod
    def validate_days(cls, value: list[int]) -> list[int]:
        cleaned = sorted({d for d in value})
        for d in cleaned:
            if d < 0 or d > 6:
                raise ValueError("days_of_week values must be integers from 0 (Mon) to 6 (Sun).")
        return cleaned


class ScheduleUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=1000)
    target_type: ScheduleTargetTypeLiteral | None = None
    test_case_id: uuid.UUID | None = None
    suite_id: uuid.UUID | None = None
    schedule_type: ScheduleTypeLiteral | None = None
    run_at: datetime | None = None
    time_of_day: str | None = None
    days_of_week: list[int] | None = Field(default=None, max_length=7)
    interval_minutes: int | None = Field(default=None, ge=5, le=43200)
    cron_expression: str | None = Field(default=None, max_length=120)
    timezone_name: str | None = Field(default=None, max_length=64)
    environment_url: str | None = Field(default=None, max_length=500)
    step_timeout_seconds: int | None = Field(default=None, ge=1, le=30)
    run_timeout_seconds: int | None = Field(default=None, ge=5, le=120)
    headless: bool | None = None
    enabled: bool | None = None
    allow_overlap: bool | None = None
    missed_run_policy: MissedRunPolicyLiteral | None = None
    grace_period_minutes: int | None = Field(default=None, ge=1, le=1440)

    @field_validator("timezone_name")
    @classmethod
    def validate_timezone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        resolve_timezone(value)
        return value.strip()

    @field_validator("time_of_day")
    @classmethod
    def validate_time_of_day(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        parse_time_of_day(value)
        return value.strip()

    @field_validator("cron_expression")
    @classmethod
    def validate_cron(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return parse_cron(value).expression

    @field_validator("days_of_week")
    @classmethod
    def validate_days(cls, value: list[int] | None) -> list[int] | None:
        if value is None:
            return None
        cleaned = sorted({d for d in value})
        for d in cleaned:
            if d < 0 or d > 6:
                raise ValueError("days_of_week values must be integers from 0 (Mon) to 6 (Sun).")
        return cleaned


class ScheduleToggleRequest(BaseModel):
    enabled: bool


class ScheduleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    created_by: uuid.UUID
    name: str
    description: str
    target_type: str
    test_case_id: uuid.UUID | None
    test_case_code: str | None = None
    test_case_title: str | None = None
    suite_id: uuid.UUID | None
    suite_name: str | None = None
    schedule_type: str
    run_at: datetime | None
    time_of_day: str | None
    days_of_week: list[int]
    interval_minutes: int | None
    cron_expression: str | None
    timezone_name: str
    environment_url: str
    step_timeout_seconds: int
    run_timeout_seconds: int
    headless: bool
    enabled: bool
    allow_overlap: bool
    missed_run_policy: str
    grace_period_minutes: int
    last_run_at: datetime | None
    next_run_at: datetime | None
    last_run_id: uuid.UUID | None
    last_status: str | None
    missed_run_count: int
    total_triggers: int
    created_at: datetime
    updated_at: datetime


class ScheduleExecutionLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    schedule_id: uuid.UUID
    project_id: uuid.UUID
    test_run_id: uuid.UUID | None
    trigger_source: str
    outcome: str
    scheduled_for: datetime | None
    executed_at: datetime
    detail: str


class ScheduleTriggerResponse(BaseModel):
    schedule_id: uuid.UUID
    outcome: str
    test_run_id: uuid.UUID | None = None
    detail: str
    next_run_at: datetime | None = None


class ScheduleTickSummary(BaseModel):
    processed: int
    triggered: int
    skipped_overlap: int
    missed_skipped: int
    disabled_after_once: int
