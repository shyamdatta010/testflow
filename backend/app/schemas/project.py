"""Pydantic v2 schemas for projects and project memberships."""

from __future__ import annotations

import uuid
from datetime import datetime
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import ProjectStatus, UserRole


def _validate_http_url(value: str) -> str:
    parsed = urlparse(value.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("base_url must be a valid http:// or https:// URL.")
    return value.strip()


class ProjectCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    key: str = Field(min_length=2, max_length=16, pattern=r"^[A-Za-z][A-Za-z0-9_-]*$")
    description: str = Field(default="", max_length=2000)
    base_url: str = Field(min_length=7, max_length=500)

    @field_validator("key")
    @classmethod
    def normalize_key(cls, value: str) -> str:
        return value.strip().upper()

    @field_validator("base_url")
    @classmethod
    def check_url(cls, value: str) -> str:
        return _validate_http_url(value)


class ProjectUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    base_url: str | None = Field(default=None, min_length=7, max_length=500)
    status: ProjectStatus | None = None

    @field_validator("base_url")
    @classmethod
    def check_url(cls, value: str | None) -> str | None:
        return _validate_http_url(value) if value is not None else None


class ProjectMemberCreateRequest(BaseModel):
    user_id: uuid.UUID
    project_role: UserRole = UserRole.TESTER


class ProjectMemberRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    project_id: uuid.UUID
    user_id: uuid.UUID
    project_role: UserRole
    joined_at: datetime
    full_name: str | None = None
    email: str | None = None


class ProjectStatsRead(BaseModel):
    project_id: uuid.UUID
    total_suites: int
    total_cases: int
    automated_cases: int
    manual_cases: int
    total_runs: int
    pass_rate: float
    open_defects: int
    member_count: int
    total_requirements: int = 0
    verified_requirements: int = 0
    requirement_verification_pct: float | None = None


class ProjectActivityRead(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID | None
    actor_name: str | None = None
    action: str
    entity_type: str
    entity_id: uuid.UUID | None
    metadata_json: dict[str, object]
    created_at: datetime


class ProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    key: str
    description: str
    base_url: str
    status: ProjectStatus
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime
