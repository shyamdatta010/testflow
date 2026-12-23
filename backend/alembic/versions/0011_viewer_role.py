"""Add read-only 'viewer' role to users and project_members check constraints.

Revision ID: 0011_viewer_role
Revises: 0010_manual_execution
Create Date: 2026-12-23
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0011_viewer_role"
down_revision: str | None = "0010_manual_execution"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        with op.batch_alter_table("users") as batch:
            batch.drop_constraint("ck_users_role_valid", type_="check")
            batch.create_check_constraint(
                "ck_users_role_valid",
                "role IN ('admin', 'tester', 'developer', 'viewer')",
            )
        with op.batch_alter_table("project_members") as batch:
            batch.drop_constraint("ck_project_members_role_valid", type_="check")
            batch.create_check_constraint(
                "ck_project_members_role_valid",
                "project_role IN ('admin', 'tester', 'developer', 'viewer')",
            )
    else:
        op.drop_constraint("ck_users_role_valid", "users", type_="check")
        op.create_check_constraint(
            "ck_users_role_valid",
            "users",
            "role IN ('admin', 'tester', 'developer', 'viewer')",
        )
        op.drop_constraint("ck_project_members_role_valid", "project_members", type_="check")
        op.create_check_constraint(
            "ck_project_members_role_valid",
            "project_members",
            "project_role IN ('admin', 'tester', 'developer', 'viewer')",
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        with op.batch_alter_table("project_members") as batch:
            batch.drop_constraint("ck_project_members_role_valid", type_="check")
            batch.create_check_constraint(
                "ck_project_members_role_valid",
                "project_role IN ('admin', 'tester', 'developer')",
            )
        with op.batch_alter_table("users") as batch:
            batch.drop_constraint("ck_users_role_valid", type_="check")
            batch.create_check_constraint(
                "ck_users_role_valid",
                "role IN ('admin', 'tester', 'developer')",
            )
    else:
        op.drop_constraint("ck_project_members_role_valid", "project_members", type_="check")
        op.create_check_constraint(
            "ck_project_members_role_valid",
            "project_members",
            "project_role IN ('admin', 'tester', 'developer')",
        )
        op.drop_constraint("ck_users_role_valid", "users", type_="check")
        op.create_check_constraint(
            "ck_users_role_valid",
            "users",
            "role IN ('admin', 'tester', 'developer')",
        )
