"""Add ai_generation_jobs table for audited AI test case generation history.

Revision ID: 0006_ai_generation_jobs
Revises: 0005_defect_module_upgrade
Create Date: 2026-12-22 15:53:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006_ai_generation_jobs"
down_revision: str | None = "0005_defect_module_upgrade"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "ai_generation_jobs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "project_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("input_type", sa.String(48), nullable=False),
        sa.Column("source_summary", sa.String(240), nullable=False, server_default=""),
        sa.Column("model_name", sa.String(80), nullable=False),
        sa.Column("techniques_json", JSON_TYPE, nullable=False),
        sa.Column("scenario_types_json", JSON_TYPE, nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("generated_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("accepted_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("drafts_json", JSON_TYPE, nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('completed', 'failed')",
            name="ck_ai_generation_jobs_status_valid",
        ),
        sa.CheckConstraint("generated_count >= 0", name="ck_ai_generation_jobs_gen_nonneg"),
        sa.CheckConstraint("accepted_count >= 0", name="ck_ai_generation_jobs_acc_nonneg"),
    )
    op.create_index("ix_ai_generation_jobs_project_id", "ai_generation_jobs", ["project_id"])
    op.create_index("ix_ai_generation_jobs_created_at", "ai_generation_jobs", ["created_at"])


def downgrade() -> None:
    op.drop_table("ai_generation_jobs")

