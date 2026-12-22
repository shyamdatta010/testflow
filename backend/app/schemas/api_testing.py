"""Pydantic v2 schemas for Postman-inspired API collections, requests & execution."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ApiAuthConfig(BaseModel):
    type: Literal["none", "bearer", "api_key"] = "none"
    token: str | None = None
    header_name: str = "X-API-Key"
    value: str | None = None


class ApiAssertionRule(BaseModel):
    field: Literal[
        "status_code",
        "response_time_ms",
        "json_key",
        "body_contains",
        "content_type",
    ]
    operator: Literal["eq", "lt", "exists", "contains"] = "eq"
    expected: str | int | float | None = None
    key: str | None = None
    value: str | None = None


class ApiCollectionCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=1000)


class ApiCollectionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    name: str
    description: str
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime


class ApiSavedRequestCreate(BaseModel):
    collection_id: uuid.UUID | None = None
    name: str = Field(min_length=2, max_length=160)
    method: Literal["GET", "POST", "PUT", "PATCH", "DELETE"] = "GET"
    url: str = Field(min_length=1, max_length=500)
    params: dict[str, Any] = Field(default_factory=dict)
    headers: dict[str, str] = Field(default_factory=dict)
    auth: ApiAuthConfig = Field(default_factory=ApiAuthConfig)
    body: Any | None = None
    assertions: list[ApiAssertionRule] = Field(default_factory=list)
    timeout_seconds: int = Field(default=15, ge=1, le=30)


class ApiSavedRequestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    collection_id: uuid.UUID | None
    name: str
    method: str
    url: str
    params_json: dict[str, Any]
    headers_json: dict[str, Any]
    auth_config_json: dict[str, Any]
    body_json: Any | None
    assertions_json: list[dict[str, Any]]
    timeout_seconds: int
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime


class ApiExecuteRequest(BaseModel):
    saved_request_id: uuid.UUID | None = None
    method: Literal["GET", "POST", "PUT", "PATCH", "DELETE"] = "GET"
    url: str = Field(min_length=1, max_length=500)
    params: dict[str, Any] = Field(default_factory=dict)
    headers: dict[str, str] = Field(default_factory=dict)
    auth: ApiAuthConfig = Field(default_factory=ApiAuthConfig)
    body: Any | None = None
    assertions: list[ApiAssertionRule] = Field(default_factory=list)
    timeout_seconds: int = Field(default=15, ge=1, le=30)


class ApiExecuteResponse(BaseModel):
    history_id: uuid.UUID
    ok: bool
    target_url: str
    status_code: int | None
    response_time_ms: int
    response_size_bytes: int
    truncated: bool
    content_type: str
    response_headers: dict[str, str]
    body_text: str
    formatted_json: Any | None
    assertions: list[dict[str, Any]]
    assertions_passed: int
    assertions_total: int
    error_message: str | None


class ApiHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    saved_request_id: uuid.UUID | None
    method: str
    url: str
    status_code: int | None
    response_time_ms: int
    response_size_bytes: int
    response_truncated: bool
    response_content_type: str
    response_headers_json: dict[str, Any]
    response_body_preview: str
    assertions_json: list[dict[str, Any]]
    assertions_passed: int
    assertions_total: int
    error_message: str | None
    executed_at: datetime


class SaveAsTestCaseRequest(BaseModel):
    suite_id: uuid.UUID | None = None
    title: str = Field(min_length=2, max_length=200)
    category: Literal["functional", "regression", "smoke", "integration"] = "integration"
    priority: Literal["critical", "high", "medium", "low"] = "high"
    method: Literal["GET", "POST", "PUT", "PATCH", "DELETE"] = "GET"
    url: str = Field(min_length=1, max_length=500)
    params: dict[str, Any] = Field(default_factory=dict)
    headers: dict[str, str] = Field(default_factory=dict)
    body: Any | None = None
    assertions: list[ApiAssertionRule] = Field(default_factory=list)
    expected_result: str = Field(default="All API assertions pass.", max_length=2000)

