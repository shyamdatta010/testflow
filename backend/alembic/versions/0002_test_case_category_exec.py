"""Add category and execution_type columns to test_cases.

Revision ID: 0002_test_case_category_exec
Revises: 0001_initial_schema
Create Date: 2026-12-22 14:46:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_test_case_category_exec"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "test_cases",
        sa.Column("category", sa.String(24), nullable=False, server_default="functional"),
    )
    op.add_column(
        "test_cases",
        sa.Column("execution_type", sa.String(16), nullable=False, server_default="automated"),
    )
    op.create_check_constraint(
        "ck_test_cases_category_valid",
        "test_cases",
        "category IN ('functional', 'regression', 'smoke', 'integration')",
    )
    op.create_check_constraint(
        "ck_test_cases_execution_type_valid",
        "test_cases",
        "execution_type IN ('manual', 'automated')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_test_cases_execution_type_valid", "test_cases", type_="check")
    op.drop_constraint("ck_test_cases_category_valid", "test_cases", type_="check")
    op.drop_column("test_cases", "execution_type")
    op.drop_column("test_cases", "category")
