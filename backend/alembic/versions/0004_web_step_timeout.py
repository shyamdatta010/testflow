"""Add optional timeout_ms column to test_steps for per-step Playwright timeouts.

Revision ID: 0004_web_step_timeout
Revises: 0003_api_testing_tables
Create Date: 2026-12-22 15:36:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_web_step_timeout"
down_revision: str | None = "0003_api_testing_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("test_steps", sa.Column("timeout_ms", sa.Integer(), nullable=True))
    op.create_check_constraint(
        "ck_test_steps_timeout_ms_range",
        "test_steps",
        "timeout_ms IS NULL OR (timeout_ms >= 500 AND timeout_ms <= 30000)",
    )


def downgrade() -> None:
    op.drop_constraint("ck_test_steps_timeout_ms_range", "test_steps", type_="check")
    op.drop_column("test_steps", "timeout_ms")

