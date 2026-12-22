"""Add composite performance indexes for analytics, runs, defects, and API history.

Revision ID: 0008_perf_indexes
Revises: 0007_report_format_pdf
Create Date: 2026-12-22 16:15:00
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0008_perf_indexes"
down_revision: str | None = "0007_report_format_pdf"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index("ix_test_results_executed_at", "test_results", ["executed_at"])
    op.create_index("ix_test_runs_project_created", "test_runs", ["project_id", "created_at"])
    op.create_index("ix_defects_project_created", "defects", ["project_id", "created_at"])
    op.create_index(
        "ix_api_history_project_executed",
        "api_request_history",
        ["project_id", "executed_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_api_history_project_executed", table_name="api_request_history")
    op.drop_index("ix_defects_project_created", table_name="defects")
    op.drop_index("ix_test_runs_project_created", table_name="test_runs")
    op.drop_index("ix_test_results_executed_at", table_name="test_results")

