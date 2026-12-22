"""Allow 'pdf' format in reports.ck_reports_format_valid check constraint.

Revision ID: 0007_report_format_pdf
Revises: 0006_ai_generation_jobs
Create Date: 2026-12-22 16:00:00
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0007_report_format_pdf"
down_revision: str | None = "0006_ai_generation_jobs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("ck_reports_format_valid", "reports", type_="check")
    op.create_check_constraint(
        "ck_reports_format_valid",
        "reports",
        "format IN ('json', 'csv', 'html', 'pdf')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_reports_format_valid", "reports", type_="check")
    op.execute("UPDATE reports SET format = 'html' WHERE format = 'pdf'")
    op.create_check_constraint(
        "ck_reports_format_valid",
        "reports",
        "format IN ('json', 'csv', 'html')",
    )

