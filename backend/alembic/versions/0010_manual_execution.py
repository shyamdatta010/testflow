"""Add Manual Test Execution tables and extend run/result status constraints.

Revision ID: 0010_manual_execution
Revises: 0009_requirements_rtm
Create Date: 2026-12-23 14:40:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010_manual_execution"
down_revision: str | None = "0009_requirements_rtm"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        with op.batch_alter_table("test_runs") as batch:
            batch.drop_constraint("ck_test_runs_status_valid", type_="check")
            batch.create_check_constraint(
                "ck_test_runs_status_valid",
                "status IN ('queued', 'running', 'pending_manual', "
                "'completed', 'failed', 'cancelled')",
            )
        with op.batch_alter_table("test_results") as batch:
            batch.drop_constraint("ck_test_results_status_valid", type_="check")
            batch.create_check_constraint(
                "ck_test_results_status_valid",
                "status IN ('passed', 'flaky', 'failed', 'blocked', 'skipped', 'error')",
            )
    else:
        op.drop_constraint("ck_test_runs_status_valid", "test_runs", type_="check")
        op.create_check_constraint(
            "ck_test_runs_status_valid",
            "test_runs",
            "status IN ('queued', 'running', 'pending_manual', 'completed', 'failed', 'cancelled')",
        )
        op.drop_constraint("ck_test_results_status_valid", "test_results", type_="check")
        op.create_check_constraint(
            "ck_test_results_status_valid",
            "test_results",
            "status IN ('passed', 'flaky', 'failed', 'blocked', 'skipped', 'error')",
        )

    op.create_table(
        "manual_execution_sessions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "project_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "test_case_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("test_cases.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "test_run_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("test_runs.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "test_result_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("test_results.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "retest_of_session_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("manual_execution_sessions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "tester_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="in_progress"),
        sa.Column("final_result", sa.String(length=20), nullable=True),
        sa.Column("preconditions_snapshot", sa.Text(), nullable=False, server_default=""),
        sa.Column("expected_result_snapshot", sa.Text(), nullable=False, server_default=""),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("accumulated_duration_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("paused_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('in_progress', 'paused', 'completed', 'cancelled')",
            name="ck_manual_sessions_status_valid",
        ),
        sa.CheckConstraint(
            "final_result IS NULL OR final_result IN ('passed', 'failed', 'blocked', 'skipped')",
            name="ck_manual_sessions_final_result_valid",
        ),
        sa.CheckConstraint(
            "accumulated_duration_ms >= 0",
            name="ck_manual_sessions_duration_nonneg",
        ),
    )
    op.create_index(
        "ix_manual_execution_sessions_project_id", "manual_execution_sessions", ["project_id"]
    )
    op.create_index(
        "ix_manual_execution_sessions_test_case_id", "manual_execution_sessions", ["test_case_id"]
    )
    op.create_index(
        "ix_manual_execution_sessions_test_run_id", "manual_execution_sessions", ["test_run_id"]
    )
    op.create_index(
        "ix_manual_execution_sessions_test_result_id",
        "manual_execution_sessions",
        ["test_result_id"],
    )
    op.create_index(
        "ix_manual_execution_sessions_tester_id", "manual_execution_sessions", ["tester_id"]
    )
    op.create_index(
        "ix_manual_sessions_project_case_status",
        "manual_execution_sessions",
        ["project_id", "test_case_id", "status"],
    )

    op.create_table(
        "manual_step_results",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "session_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("manual_execution_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "test_step_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("test_steps.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("step_order", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(length=48), nullable=False),
        sa.Column("selector", sa.String(length=300), nullable=False, server_default=""),
        sa.Column("input_value", sa.Text(), nullable=False, server_default=""),
        sa.Column("expected_result", sa.Text(), nullable=False, server_default=""),
        sa.Column("actual_result", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="pending"),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("session_id", "step_order", name="uq_manual_step_results_order"),
        sa.CheckConstraint("step_order >= 1", name="ck_manual_step_results_order_pos"),
        sa.CheckConstraint(
            "status IN ('pending', 'passed', 'failed', 'blocked', 'skipped')",
            name="ck_manual_step_results_status_valid",
        ),
    )
    op.create_index("ix_manual_step_results_session_id", "manual_step_results", ["session_id"])

    op.create_table(
        "manual_evidence_attachments",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "session_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("manual_execution_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "step_result_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("manual_step_results.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "uploaded_by",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("original_filename", sa.String(length=200), nullable=False),
        sa.Column("storage_path", sa.String(length=500), nullable=False),
        sa.Column("mime_type", sa.String(length=100), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_manual_evidence_attachments_session_id",
        "manual_evidence_attachments",
        ["session_id"],
    )
    op.create_index(
        "ix_manual_evidence_attachments_step_result_id",
        "manual_evidence_attachments",
        ["step_result_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_manual_evidence_attachments_step_result_id",
        table_name="manual_evidence_attachments",
    )
    op.drop_index(
        "ix_manual_evidence_attachments_session_id",
        table_name="manual_evidence_attachments",
    )
    op.drop_table("manual_evidence_attachments")
    op.drop_index("ix_manual_step_results_session_id", table_name="manual_step_results")
    op.drop_table("manual_step_results")
    op.drop_index(
        "ix_manual_sessions_project_case_status",
        table_name="manual_execution_sessions",
    )
    op.drop_index(
        "ix_manual_execution_sessions_tester_id", table_name="manual_execution_sessions"
    )
    op.drop_index(
        "ix_manual_execution_sessions_test_result_id", table_name="manual_execution_sessions"
    )
    op.drop_index(
        "ix_manual_execution_sessions_test_run_id", table_name="manual_execution_sessions"
    )
    op.drop_index(
        "ix_manual_execution_sessions_test_case_id", table_name="manual_execution_sessions"
    )
    op.drop_index(
        "ix_manual_execution_sessions_project_id", table_name="manual_execution_sessions"
    )
    op.drop_table("manual_execution_sessions")

    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        with op.batch_alter_table("test_results") as batch:
            batch.drop_constraint("ck_test_results_status_valid", type_="check")
            batch.create_check_constraint(
                "ck_test_results_status_valid",
                "status IN ('passed', 'flaky', 'failed', 'skipped', 'error')",
            )
        with op.batch_alter_table("test_runs") as batch:
            batch.drop_constraint("ck_test_runs_status_valid", type_="check")
            batch.create_check_constraint(
                "ck_test_runs_status_valid",
                "status IN ('queued', 'running', 'completed', 'failed', 'cancelled')",
            )
    else:
        op.drop_constraint("ck_test_results_status_valid", "test_results", type_="check")
        op.create_check_constraint(
            "ck_test_results_status_valid",
            "test_results",
            "status IN ('passed', 'flaky', 'failed', 'skipped', 'error')",
        )
        op.drop_constraint("ck_test_runs_status_valid", "test_runs", type_="check")
        op.create_check_constraint(
            "ck_test_runs_status_valid",
            "test_runs",
            "status IN ('queued', 'running', 'completed', 'failed', 'cancelled')",
        )

