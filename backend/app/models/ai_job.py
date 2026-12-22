"""AIGenerationJob ORM model persisting AI draft audit history."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, JSONType, UUIDPrimaryKeyMixin


class AIGenerationJob(UUIDPrimaryKeyMixin, Base):
    """Audit record for a Gemini-assisted test case generation attempt."""

    __tablename__ = "ai_generation_jobs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('completed', 'failed')",
            name="ck_ai_generation_jobs_status_valid",
        ),
        CheckConstraint("generated_count >= 0", name="ck_ai_generation_jobs_gen_nonneg"),
        CheckConstraint("accepted_count >= 0", name="ck_ai_generation_jobs_acc_nonneg"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    input_type: Mapped[str] = mapped_column(String(48), nullable=False)
    source_summary: Mapped[str] = mapped_column(String(240), default="", nullable=False)
    model_name: Mapped[str] = mapped_column(String(80), nullable=False)
    techniques_json: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    scenario_types_json: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    generated_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    accepted_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    drafts_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONType, default=list, nullable=False
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
        index=True,
    )

