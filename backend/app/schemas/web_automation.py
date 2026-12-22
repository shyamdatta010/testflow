"""Pydantic v2 schemas for the low-code Playwright Web Automation module."""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.testing import TestStepDTO


class WebActionSpecRead(BaseModel):
    id: str
    label: str
    category: str
    description: str
    requires_selector: bool
    requires_input: bool
    requires_expected: bool
    selector_placeholder: str = ""
    input_placeholder: str = ""
    expected_placeholder: str = ""


class BrowserOptionRead(BaseModel):
    id: str
    label: str
    available: bool
    note: str


class WebActionCatalogRead(BaseModel):
    actions: list[WebActionSpecRead]
    browsers: list[BrowserOptionRead]


class WebValidationIssue(BaseModel):
    step_order: int
    field: str
    message: str


class WebValidateRequest(BaseModel):
    steps: list[TestStepDTO] = Field(default_factory=list, max_length=100)
    environment_url: str | None = Field(default=None, max_length=500)


class WebValidateResponse(BaseModel):
    valid: bool
    authorized_origin: str
    issues: list[WebValidationIssue] = Field(default_factory=list)


class WebExecuteRequest(BaseModel):
    test_case_id: uuid.UUID
    run_name: str | None = Field(default=None, max_length=160)
    browser: Literal["chromium"] = "chromium"
    headless: bool = True
    step_timeout_seconds: int = Field(default=15, ge=1, le=30)
    run_timeout_seconds: int = Field(default=90, ge=5, le=120)

