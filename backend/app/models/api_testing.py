"""ORM models for Postman-inspired API collections, saved requests, and history."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin


class ApiCollection(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Logical folder of saved API requests scoped to a project."""

    __tablename__ = "api_collections"
    __table_args__ = (
        UniqueConstraint("project_id", "name", name="uq_api_collections_project_name"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_by: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )


class ApiSavedRequest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Reusable API request definition (credentials are never logged in history)."""

    __tablename__ = "api_saved_requests"
    __table_args__ = (
        CheckConstraint(
            "method IN ('GET', 'POST', 'PUT', 'PATCH', 'DELETE')",
            name="ck_api_saved_requests_method_valid",
        ),
        CheckConstraint(
            "timeout_seconds >= 1 AND timeout_seconds <= 30",
            name="ck_api_saved_requests_timeout_valid",
        ),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    collection_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("api_collections.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    method: Mapped[str] = mapped_column(String(10), default="GET", nullable=False)
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    params_json: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    headers_json: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    # Only auth metadata/type is persisted; raw secrets stay in request runtime where appropriate.
    auth_config_json: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    body_json: Mapped[Any | None] = mapped_column(JSONType, nullable=True)
    assertions_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONType,
        default=list,
        nullable=False,
    )
    timeout_seconds: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    created_by: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )


class ApiRequestHistory(UUIDPrimaryKeyMixin, Base):
    """Sanitized execution log for ad-hoc and saved API requests."""

    __tablename__ = "api_request_history"

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    saved_request_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("api_saved_requests.id", ondelete="SET NULL"),
        nullable=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    method: Mapped[str] = mapped_column(String(10), nullable=False)
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    response_time_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    response_size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    response_truncated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    response_content_type: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    response_headers_json: Mapped[dict[str, Any]] = mapped_column(
        JSONType,
        default=dict,
        nullable=False,
    )
    response_body_preview: Mapped[str] = mapped_column(Text, default="", nullable=False)
    assertions_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONType,
        default=list,
        nullable=False,
    )
    assertions_passed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    assertions_total: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    executed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        index=True,
        nullable=False,
    )

