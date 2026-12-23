"""Add test_schedules and schedule_execution_logs tables for FR-026.

Revision ID: 0012_scheduled_runs
Revises: 0011_viewer_role
Create Date: 2026-12-23
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0012_scheduled_runs"
down_revision: str | None = "0011_viewer_role"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "test_schedules",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("target_type", sa.String(length=20), nullable=False),
        sa.Column("test_case_id", sa.Uuid(), nullable=True),
        sa.Column("suite_id", sa.Uuid(), nullable=True),
        sa.Column("schedule_type", sa.String(length=20), nullable=False),
        sa.Column("run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("time_of_day", sa.String(length=5), nullable=True),
        sa.Column("days_of_week", sa.JSON(), nullable=False),
        sa.Column("interval_minutes", sa.Integer(), nullable=True),
        sa.Column("cron_expression", sa.String(length=120), nullable=True),
        sa.Column("timezone_name", sa.String(length=64), nullable=False, server_default="UTC"),
        sa.Column("environment_url", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("step_timeout_seconds", sa.Integer(), nullable=False, server_default="15"),
        sa.Column("run_timeout_seconds", sa.Integer(), nullable=False, server_default="90"),
        sa.Column("headless", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("allow_overlap", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("missed_run_policy", sa.String(length=20), nullable=False, server_default="skip"),
        sa.Column("grace_period_minutes", sa.Integer(), nullable=False, server_default="15"),
        sa.Column("last_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_run_id", sa.Uuid(), nullable=True),
        sa.Column("last_status", sa.String(length=32), nullable=True),
        sa.Column("missed_run_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_triggers", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("active_run_lock_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "target_type IN ('test_case', 'suite')",
            name="ck_test_schedules_target_type_valid",
        ),
        sa.CheckConstraint(
            "schedule_type IN ('once', 'daily', 'weekly', 'interval', 'cron')",
            name="ck_test_schedules_schedule_type_valid",
        ),
        sa.CheckConstraint(
            "missed_run_policy IN ('skip', 'run_once')",
            name="ck_test_schedules_missed_policy_valid",
        ),
        sa.CheckConstraint(
            "step_timeout_seconds >= 1 AND step_timeout_seconds <= 30",
            name="ck_test_schedules_step_timeout_range",
        ),
        sa.CheckConstraint(
            "run_timeout_seconds >= 5 AND run_timeout_seconds <= 120",
            name="ck_test_schedules_run_timeout_range",
        ),
        sa.CheckConstraint(
            "grace_period_minutes >= 1 AND grace_period_minutes <= 1440",
            name="ck_test_schedules_grace_range",
        ),
        sa.CheckConstraint("missed_run_count >= 0", name="ck_test_schedules_missed_nonneg"),
        sa.CheckConstraint("total_triggers >= 0", name="ck_test_schedules_triggers_nonneg"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["test_case_id"], ["test_cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["suite_id"], ["test_suites.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["last_run_id"], ["test_runs.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_test_schedules_project_id", "test_schedules", ["project_id"])
    op.create_index(
        "ix_test_schedules_enabled_next_run",
        "test_schedules",
        ["enabled", "next_run_at"],
    )
    op.create_index(
        "ix_test_schedules_project_enabled",
        "test_schedules",
        ["project_id", "enabled"],
    )

    op.create_table(
        "schedule_execution_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("schedule_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("test_run_id", sa.Uuid(), nullable=True),
        sa.Column("trigger_source", sa.String(length=20), nullable=False),
        sa.Column("outcome", sa.String(length=32), nullable=False),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=True),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("detail", sa.Text(), nullable=False, server_default=""),
        sa.CheckConstraint(
            "trigger_source IN ('scheduled', 'manual', 'catchup')",
            name="ck_schedule_logs_source_valid",
        ),
        sa.CheckConstraint(
            "outcome IN ("
            "'triggered', 'skipped_overlap', 'missed_skipped', "
            "'disabled_after_once', 'failed_to_trigger'"
            ")",
            name="ck_schedule_logs_outcome_valid",
        ),
        sa.ForeignKeyConstraint(["schedule_id"], ["test_schedules.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["test_run_id"], ["test_runs.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_schedule_execution_logs_schedule_id",
        "schedule_execution_logs",
        ["schedule_id"],
    )
    op.create_index(
        "ix_schedule_execution_logs_project_id",
        "schedule_execution_logs",
        ["project_id"],
    )
    op.create_index(
        "ix_schedule_logs_schedule_executed",
        "schedule_execution_logs",
        ["schedule_id", "executed_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_schedule_logs_schedule_executed", table_name="schedule_execution_logs")
    op.drop_index("ix_schedule_execution_logs_project_id", table_name="schedule_execution_logs")
    op.drop_index("ix_schedule_execution_logs_schedule_id", table_name="schedule_execution_logs")
    op.drop_table("schedule_execution_logs")

    op.drop_index("ix_test_schedules_project_enabled", table_name="test_schedules")
    op.drop_index("ix_test_schedules_enabled_next_run", table_name="test_schedules")
    op.drop_index("ix_test_schedules_project_id", table_name="test_schedules")
    op.drop_table("test_schedules")
