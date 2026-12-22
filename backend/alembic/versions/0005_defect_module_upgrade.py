"""Upgrade defects table for full lifecycle, expected/actual fields, links & attachments.

Revision ID: 0005_defect_module_upgrade
Revises: 0004_web_step_timeout
Create Date: 2026-12-22 15:46:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_defect_module_upgrade"
down_revision: str | None = "0004_web_step_timeout"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "defects",
        sa.Column("expected_behavior", sa.Text(), nullable=False, server_default=""),
    )
    op.add_column(
        "defects",
        sa.Column("actual_behavior", sa.Text(), nullable=False, server_default=""),
    )
    op.add_column(
        "defects",
        sa.Column(
            "test_case_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("test_cases.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column(
        "defects",
        sa.Column(
            "test_run_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("test_runs.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index("ix_defects_test_case_id", "defects", ["test_case_id"])
    op.create_index("ix_defects_test_run_id", "defects", ["test_run_id"])
    op.create_index("ix_defects_test_result_id", "defects", ["test_result_id"])

    # Migrate any legacy 'verified' statuses to 'retest' before tightening check constraint.
    op.execute("UPDATE defects SET status = 'retest' WHERE status = 'verified'")
    op.drop_constraint("ck_defects_status_valid", "defects", type_="check")
    op.create_check_constraint(
        "ck_defects_status_valid",
        "defects",
        "status IN ('new', 'open', 'in_progress', 'resolved', 'retest', 'closed', 'reopened')",
    )
    op.alter_column("defects", "status", server_default="new")

    op.create_table(
        "defect_attachments",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "defect_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("defects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "uploaded_by",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("original_filename", sa.String(200), nullable=False),
        sa.Column("storage_path", sa.String(500), nullable=False),
        sa.Column("mime_type", sa.String(100), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_defect_attachments_defect_id", "defect_attachments", ["defect_id"])


def downgrade() -> None:
    op.drop_table("defect_attachments")
    op.alter_column("defects", "status", server_default="open")
    op.drop_constraint("ck_defects_status_valid", "defects", type_="check")
    op.execute("UPDATE defects SET status = 'verified' WHERE status = 'retest'")
    op.execute("UPDATE defects SET status = 'open' WHERE status = 'new'")
    op.create_check_constraint(
        "ck_defects_status_valid",
        "defects",
        "status IN ('open', 'in_progress', 'resolved', 'verified', 'closed', 'reopened')",
    )
    op.drop_index("ix_defects_test_result_id", table_name="defects")
    op.drop_index("ix_defects_test_run_id", table_name="defects")
    op.drop_index("ix_defects_test_case_id", table_name="defects")
    op.drop_column("defects", "test_run_id")
    op.drop_column("defects", "test_case_id")
    op.drop_column("defects", "actual_behavior")
    op.drop_column("defects", "expected_behavior")

