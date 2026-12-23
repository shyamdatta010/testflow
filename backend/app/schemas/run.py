"""Pydantic v2 schemas for automated test runs, results, and artifacts."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

BrowserName = Literal["chromium", "firefox", "webkit"]


class BrowserProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    browser: BrowserName
    width: int = Field(default=1280, ge=240, le=2560)
    height: int = Field(default=720, ge=240, le=2560)
    headless: bool = True


class BrowserSelection(BaseModel):
    browser: BrowserName = "chromium"
    headless: bool = True
    browsers: list[BrowserProfile] | None = Field(default=None, min_length=1, max_length=3)

    @model_validator(mode="after")
    def distinct_engines(self) -> Self:
        if self.browsers:
            if "browser" in self.model_fields_set:
                raise ValueError("Specify browser or browsers, not both.")
            if len({p.browser for p in self.browsers}) != len(self.browsers):
                raise ValueError("Select each browser only once.")
        return self

    def profiles(self) -> list[BrowserProfile]:
        if self.browsers:
            return [
                p
                if "headless" in p.model_fields_set
                else p.model_copy(update={"headless": self.headless})
                for p in self.browsers
            ]
        return [BrowserProfile(browser=self.browser, headless=self.headless)]


class RunCreateRequest(BrowserSelection):
    name: str = Field(min_length=2, max_length=160)
    suite_id: uuid.UUID | None = None
    test_case_ids: list[uuid.UUID] = Field(default_factory=list, max_length=50)
    environment_url: str | None = Field(default=None, max_length=500)
    step_timeout_seconds: int = Field(default=15, ge=1, le=30)
    run_timeout_seconds: int = Field(default=90, ge=5, le=120)
    max_retries: int = Field(default=0, ge=0, le=3)
    idempotency_key: str | None = Field(default=None, max_length=128)


class ArtifactRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    test_result_id: uuid.UUID
    type: str
    mime_type: str
    size_bytes: int
    created_at: datetime


class TestResultRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    test_run_id: uuid.UUID
    test_case_id: uuid.UUID | None
    test_case_code: str | None = None
    test_case_title: str | None = None
    status: str
    duration_ms: int
    error_message: str | None
    actual_output: dict[str, Any] | None
    executed_at: datetime
    artifacts: list[ArtifactRead] = Field(default_factory=list)


class TestRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    suite_id: uuid.UUID | None
    name: str
    trigger_type: str
    environment_url: str
    status: str
    total_count: int
    passed_count: int
    flaky_count: int
    failed_count: int
    skipped_count: int
    duration_ms: int
    idempotency_key: str | None = None
    attempt_count: int = 0
    max_retries: int = 0
    error_message: str | None = None
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime
    triggered_by: uuid.UUID
