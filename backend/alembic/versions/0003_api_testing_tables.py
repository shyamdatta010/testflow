"""Add api_collections, api_saved_requests, and api_request_history tables.

Revision ID: 0003_api_testing_tables
Revises: 0002_test_case_category_exec
Create Date: 2026-12-22 15:32:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_api_testing_tables"
down_revision: str | None = "0002_test_case_category_exec"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "api_collections",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "project_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "created_by",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("project_id", "name", name="uq_api_collections_project_name"),
    )
    op.create_index("ix_api_collections_project_id", "api_collections", ["project_id"])

    op.create_table(
        "api_saved_requests",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "project_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "collection_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("api_collections.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("method", sa.String(10), nullable=False, server_default="GET"),
        sa.Column("url", sa.String(500), nullable=False),
        sa.Column("params_json", JSON_TYPE, nullable=False),
        sa.Column("headers_json", JSON_TYPE, nullable=False),
        sa.Column("auth_config_json", JSON_TYPE, nullable=False),
        sa.Column("body_json", JSON_TYPE, nullable=True),
        sa.Column("assertions_json", JSON_TYPE, nullable=False),
        sa.Column("timeout_seconds", sa.Integer(), nullable=False, server_default="15"),
        sa.Column(
            "created_by",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "method IN ('GET', 'POST', 'PUT', 'PATCH', 'DELETE')",
            name="ck_api_saved_requests_method_valid",
        ),
        sa.CheckConstraint(
            "timeout_seconds >= 1 AND timeout_seconds <= 30",
            name="ck_api_saved_requests_timeout_valid",
        ),
    )
    op.create_index("ix_api_saved_requests_project_id", "api_saved_requests", ["project_id"])
    op.create_index("ix_api_saved_requests_collection_id", "api_saved_requests", ["collection_id"])

    op.create_table(
        "api_request_history",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "project_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "saved_request_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("api_saved_requests.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("method", sa.String(10), nullable=False),
        sa.Column("url", sa.String(500), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=True),
        sa.Column("response_time_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("response_size_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("response_truncated", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("response_content_type", sa.String(120), nullable=False, server_default=""),
        sa.Column("response_headers_json", JSON_TYPE, nullable=False),
        sa.Column("response_body_preview", sa.Text(), nullable=False, server_default=""),
        sa.Column("assertions_json", JSON_TYPE, nullable=False),
        sa.Column("assertions_passed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("assertions_total", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_api_request_history_project_id", "api_request_history", ["project_id"])
    op.create_index("ix_api_request_history_executed_at", "api_request_history", ["executed_at"])


def downgrade() -> None:
    op.drop_table("api_request_history")
    op.drop_table("api_saved_requests")
    op.drop_table("api_collections")

