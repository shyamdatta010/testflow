"""Add run reliability fields (interrupted status, idempotency, retries, heartbeat).

Revision ID: 0013_run_reliability
Revises: 0012_scheduled_runs
Create Date: 2026-12-23
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0013_run_reliability"
down_revision: str | None = "0012_scheduled_runs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        with op.batch_alter_table("test_runs") as batch:
            batch.add_column(sa.Column("idempotency_key", sa.String(length=128), nullable=True))
            batch.add_column(
                sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0")
            )
            batch.add_column(
                sa.Column("max_retries", sa.Integer(), nullable=False, server_default="0")
            )
            batch.add_column(sa.Column("error_message", sa.Text(), nullable=True))
            batch.add_column(
                sa.Column("worker_heartbeat_at", sa.DateTime(timezone=True), nullable=True)
            )
            batch.drop_constraint("ck_test_runs_status_valid", type_="check")
            batch.create_check_constraint(
                "ck_test_runs_status_valid",
                "status IN ('queued', 'running', 'pending_manual', 'completed', "
                "'failed', 'cancelled', 'interrupted')",
            )
            batch.create_check_constraint(
                "ck_test_runs_retries_range",
                "max_retries >= 0 AND max_retries <= 3",
            )
            batch.create_unique_constraint(
                "uq_test_runs_project_idempotency",
                ["project_id", "idempotency_key"],
            )
            batch.create_index("ix_test_runs_idempotency_key", ["idempotency_key"])
    else:
        op.add_column(
            "test_runs", sa.Column("idempotency_key", sa.String(length=128), nullable=True)
        )
        op.add_column(
            "test_runs",
            sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        )
        op.add_column(
            "test_runs",
            sa.Column("max_retries", sa.Integer(), nullable=False, server_default="0"),
        )
        op.add_column("test_runs", sa.Column("error_message", sa.Text(), nullable=True))
        op.add_column(
            "test_runs",
            sa.Column("worker_heartbeat_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.drop_constraint("ck_test_runs_status_valid", "test_runs", type_="check")
        op.create_check_constraint(
            "ck_test_runs_status_valid",
            "test_runs",
            "status IN ('queued', 'running', 'pending_manual', 'completed', "
            "'failed', 'cancelled', 'interrupted')",
        )
        op.create_check_constraint(
            "ck_test_runs_retries_range",
            "test_runs",
            "max_retries >= 0 AND max_retries <= 3",
        )
        op.create_unique_constraint(
            "uq_test_runs_project_idempotency",
            "test_runs",
            ["project_id", "idempotency_key"],
        )
        op.create_index("ix_test_runs_idempotency_key", "test_runs", ["idempotency_key"])


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        with op.batch_alter_table("test_runs") as batch:
            batch.drop_index("ix_test_runs_idempotency_key")
            batch.drop_constraint("uq_test_runs_project_idempotency", type_="unique")
            batch.drop_constraint("ck_test_runs_retries_range", type_="check")
            batch.drop_constraint("ck_test_runs_status_valid", type_="check")
            batch.create_check_constraint(
                "ck_test_runs_status_valid",
                "status IN ('queued', 'running', 'pending_manual', 'completed', "
                "'failed', 'cancelled')",
            )
            batch.drop_column("worker_heartbeat_at")
            batch.drop_column("error_message")
            batch.drop_column("max_retries")
            batch.drop_column("attempt_count")
            batch.drop_column("idempotency_key")
    else:
        op.drop_index("ix_test_runs_idempotency_key", table_name="test_runs")
        op.drop_constraint("uq_test_runs_project_idempotency", "test_runs", type_="unique")
        op.drop_constraint("ck_test_runs_retries_range", "test_runs", type_="check")
        op.drop_constraint("ck_test_runs_status_valid", "test_runs", type_="check")
        op.create_check_constraint(
            "ck_test_runs_status_valid",
            "test_runs",
            "status IN ('queued', 'running', 'pending_manual', 'completed', 'failed', 'cancelled')",
        )
        op.drop_column("test_runs", "worker_heartbeat_at")
        op.drop_column("test_runs", "error_message")
        op.drop_column("test_runs", "max_retries")
        op.drop_column("test_runs", "attempt_count")
        op.drop_column("test_runs", "idempotency_key")
