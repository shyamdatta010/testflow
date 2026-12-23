"""Create requirements and requirement_test_cases RTM join tables.

Revision ID: 0009_requirements_rtm
Revises: 0008_perf_indexes
Create Date: 2026-12-23 14:10:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009_requirements_rtm"
down_revision: str | None = "0008_perf_indexes"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "requirements",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "project_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("category", sa.String(length=24), nullable=False, server_default="functional"),
        sa.Column("acceptance_criteria", sa.Text(), nullable=False, server_default=""),
        sa.Column("priority", sa.String(length=16), nullable=False, server_default="medium"),
        sa.Column("moscow", sa.String(length=20), nullable=False, server_default="must_have"),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="approved"),
        sa.Column("version", sa.String(length=24), nullable=False, server_default="1.0"),
        sa.Column(
            "owner_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_by",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("project_id", "code", name="uq_requirements_project_code"),
        sa.CheckConstraint(
            "category IN ('functional', 'non_functional')",
            name="ck_requirements_category_valid",
        ),
        sa.CheckConstraint(
            "priority IN ('critical', 'high', 'medium', 'low')",
            name="ck_requirements_priority_valid",
        ),
        sa.CheckConstraint(
            "moscow IN ('must_have', 'should_have', 'could_have', 'wont_have')",
            name="ck_requirements_moscow_valid",
        ),
        sa.CheckConstraint(
            "status IN ('draft', 'approved', 'in_progress', 'implemented', 'deprecated')",
            name="ck_requirements_status_valid",
        ),
    )
    op.create_index("ix_requirements_project_id", "requirements", ["project_id"])
    op.create_index("ix_requirements_owner_id", "requirements", ["owner_id"])
    op.create_index(
        "ix_requirements_filter",
        "requirements",
        ["project_id", "category", "moscow", "status", "priority"],
    )

    op.create_table(
        "requirement_test_cases",
        sa.Column(
            "requirement_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("requirements.id", ondelete="CASCADE"),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "test_case_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("test_cases.id", ondelete="CASCADE"),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "linked_by",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("linked_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_requirement_test_cases_test_case_id",
        "requirement_test_cases",
        ["test_case_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_requirement_test_cases_test_case_id", table_name="requirement_test_cases")
    op.drop_table("requirement_test_cases")
    op.drop_index("ix_requirements_filter", table_name="requirements")
    op.drop_index("ix_requirements_owner_id", table_name="requirements")
    op.drop_index("ix_requirements_project_id", table_name="requirements")
    op.drop_table("requirements")
