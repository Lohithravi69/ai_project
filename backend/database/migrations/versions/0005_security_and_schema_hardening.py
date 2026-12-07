"""security and schema hardening (sessions, scoped api keys, ownership, indexes, float types)

Revision ID: 0005_security_and_schema_hardening
Revises: 0004_user_biometrics
Create Date: 2026-12-06
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "0005_security_and_schema_hardening"
down_revision = "0004_user_biometrics"
branch_labels = None
depends_on = None


def _has_table(table: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(table)


def _columns(table: str) -> set[str]:
    if not _has_table(table):
        return set()
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(table)}


def _indexes(table: str) -> set[str]:
    if not _has_table(table):
        return set()
    return {idx["name"] for idx in sa.inspect(op.get_bind()).get_indexes(table) if idx.get("name")}


def _add_column_if_missing(table: str, col: sa.Column) -> None:
    if _has_table(table) and col.name not in _columns(table):
        op.add_column(table, col)


def _create_index_if_missing(name: str, table: str, cols: list[str], *, unique: bool = False) -> None:
    if _has_table(table) and name not in _indexes(table):
        op.create_index(name, table, cols, unique=unique)


def upgrade() -> None:
    # 1. Auth & session tables
    if not _has_table("api_keys"):
        op.create_table(
            "api_keys",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("name", sa.String(255), nullable=False),
            sa.Column("key_prefix", sa.String(16), nullable=False),
            sa.Column("key_hash", sa.String(128), nullable=False),
            sa.Column("scopes_json", sa.JSON(), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
    _create_index_if_missing("ix_api_keys_user_id", "api_keys", ["user_id"])
    _create_index_if_missing("ix_api_keys_key_hash", "api_keys", ["key_hash"], unique=True)
    _create_index_if_missing("ix_api_keys_expires_at", "api_keys", ["expires_at"])
    _create_index_if_missing("ix_api_keys_revoked_at", "api_keys", ["revoked_at"])

    if not _has_table("refresh_tokens"):
        op.create_table(
            "refresh_tokens",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("jti", sa.String(64), nullable=False),
            sa.Column("token_family", sa.String(64), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("replaced_by_jti", sa.String(64), nullable=True),
            sa.Column("client_name", sa.String(128), server_default="web", nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
    _create_index_if_missing("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"])
    _create_index_if_missing("ix_refresh_tokens_jti", "refresh_tokens", ["jti"], unique=True)
    _create_index_if_missing("ix_refresh_tokens_token_family", "refresh_tokens", ["token_family"])
    _create_index_if_missing("ix_refresh_tokens_expires_at", "refresh_tokens", ["expires_at"])

    if not _has_table("revoked_tokens"):
        op.create_table(
            "revoked_tokens",
            sa.Column("jti", sa.String(64), primary_key=True),
            sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("token_type", sa.String(16), server_default="access", nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("revoked_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
    _create_index_if_missing("ix_revoked_tokens_user_id", "revoked_tokens", ["user_id"])
    _create_index_if_missing("ix_revoked_tokens_expires_at", "revoked_tokens", ["expires_at"])

    # 2. User, biometric, ownership, and approval binding columns
    _add_column_if_missing("users", sa.Column("token_version", sa.Integer(), server_default="0", nullable=False))
    _add_column_if_missing("user_biometrics", sa.Column("encrypted_template", sa.Text(), nullable=True))

    for tbl in ("github_connections", "repositories", "chat_sessions", "action_plans", "execution_plans", "autonomous_tasks"):
        _add_column_if_missing(tbl, sa.Column("owner_id", sa.String(36), nullable=True))
        _create_index_if_missing(f"ix_{tbl}_owner_id", tbl, ["owner_id"])

    _add_column_if_missing("execution_plans", sa.Column("created_by_user_id", sa.String(36), nullable=True))
    _add_column_if_missing("approval_requests", sa.Column("repository_id", sa.String(36), nullable=True))
    _add_column_if_missing("approval_requests", sa.Column("base_commit_sha", sa.String(128), nullable=True))
    _add_column_if_missing("approval_requests", sa.Column("diff_hash", sa.String(64), nullable=True))
    _add_column_if_missing("approval_requests", sa.Column("approved_by_user_id", sa.String(36), nullable=True))

    # 3. Indexes on high-frequency foreign/query columns
    _create_index_if_missing("ix_users_api_key_hash", "users", ["api_key_hash"], unique=True)
    _create_index_if_missing("ix_repositories_connection_id", "repositories", ["connection_id"])
    _create_index_if_missing("ix_scan_runs_repository_id", "scan_runs", ["repository_id"])
    _create_index_if_missing("ix_files_repository_id", "files", ["repository_id"])
    _create_index_if_missing("ix_chunks_file_id", "chunks", ["file_id"])
    _create_index_if_missing("ix_chunks_repository_id", "chunks", ["repository_id"])
    _create_index_if_missing("ix_chat_sessions_repository_id", "chat_sessions", ["repository_id"])
    _create_index_if_missing("ix_chat_messages_session_id", "chat_messages", ["session_id"])
    _create_index_if_missing("ix_action_plans_repository_id", "action_plans", ["repository_id"])
    _create_index_if_missing("ix_execution_plans_execution_id", "execution_plans", ["execution_id"])
    _create_index_if_missing("ix_tool_executions_plan_id", "tool_executions", ["plan_id"])
    _create_index_if_missing("ix_tool_executions_execution_id", "tool_executions", ["execution_id"])
    _create_index_if_missing("ix_workspaces_plan_id", "workspaces", ["plan_id"])
    _create_index_if_missing("ix_workspaces_repository_id", "workspaces", ["repository_id"])
    _create_index_if_missing("ix_workspaces_status", "workspaces", ["status"])
    _create_index_if_missing("ix_approval_requests_plan_id", "approval_requests", ["plan_id"])
    _create_index_if_missing("ix_approval_requests_repository_id", "approval_requests", ["repository_id"])
    _create_index_if_missing("ix_approval_requests_status", "approval_requests", ["status"])
    _create_index_if_missing("ix_checkpoints_plan_id", "checkpoints", ["plan_id"])
    _create_index_if_missing("ix_checkpoints_workspace_id", "checkpoints", ["workspace_id"])
    _create_index_if_missing("ix_checkpoints_repository_id", "checkpoints", ["repository_id"])
    _create_index_if_missing("ix_rollback_history_checkpoint_id", "rollback_history", ["checkpoint_id"])
    _create_index_if_missing("ix_rollback_history_plan_id", "rollback_history", ["plan_id"])
    _create_index_if_missing("ix_execution_logs_plan_id", "execution_logs", ["plan_id"])
    _create_index_if_missing("ix_execution_logs_level", "execution_logs", ["level"])
    _create_index_if_missing("ix_autonomous_tasks_repository_id", "autonomous_tasks", ["repository_id"])
    _create_index_if_missing("ix_task_progress_task_id", "task_progress", ["task_id"])
    _create_index_if_missing("ix_failure_analyses_task_id", "failure_analyses", ["task_id"])
    _create_index_if_missing("ix_repair_attempts_task_id", "repair_attempts", ["task_id"])
    _create_index_if_missing("ix_analytics_trends_metric_name", "analytics_trends", ["metric_name"])
    _create_index_if_missing("ix_analytics_trends_repository_id", "analytics_trends", ["repository_id"])

    # 4. Fix Integer -> Float types and FileRecord uniqueness constraint
    if _has_table("files"):
        with op.batch_alter_table("files") as batch_op:
            existing_uqs = {
                uq.get("name")
                for uq in sa.inspect(op.get_bind()).get_unique_constraints("files")
                if uq.get("name")
            }
            if "uq_files_repo_path" not in existing_uqs:
                batch_op.create_unique_constraint("uq_files_repo_path", ["repository_id", "path"])

    for tbl, col_defs in (
        ("task_progress", [("score", sa.Float(), True)]),
        ("repair_attempts", [("score_before", sa.Float(), True), ("score_after", sa.Float(), True)]),
        ("engineering_experiences", [("success_rate", sa.Float(), False)]),
        ("architecture_recommendations", [("confidence", sa.Float(), False)]),
        ("debt_items", [("metric_value", sa.Float(), False)]),
        ("analytics_trends", [("metric_value", sa.Float(), False), ("change_percent", sa.Float(), False)]),
    ):
        if _has_table(tbl):
            with op.batch_alter_table(tbl) as batch_op:
                for col_name, col_type, nullable in col_defs:
                    batch_op.alter_column(col_name, existing_type=sa.Integer(), type_=col_type, existing_nullable=nullable)


def downgrade() -> None:
    for tbl, col_defs in (
        ("analytics_trends", [("metric_value", sa.Integer(), False), ("change_percent", sa.Integer(), False)]),
        ("debt_items", [("metric_value", sa.Integer(), False)]),
        ("architecture_recommendations", [("confidence", sa.Integer(), False)]),
        ("engineering_experiences", [("success_rate", sa.Integer(), False)]),
        ("repair_attempts", [("score_before", sa.Integer(), True), ("score_after", sa.Integer(), True)]),
        ("task_progress", [("score", sa.Integer(), True)]),
    ):
        if _has_table(tbl):
            with op.batch_alter_table(tbl) as batch_op:
                for col_name, col_type, nullable in col_defs:
                    batch_op.alter_column(col_name, existing_type=sa.Float(), type_=col_type, existing_nullable=nullable)

    if _has_table("files"):
        existing_uqs = {
            uq.get("name")
            for uq in sa.inspect(op.get_bind()).get_unique_constraints("files")
            if uq.get("name")
        }
        if "uq_files_repo_path" in existing_uqs:
            with op.batch_alter_table("files") as batch_op:
                batch_op.drop_constraint("uq_files_repo_path", type_="unique")

    for tbl, idx in (
        ("analytics_trends", "ix_analytics_trends_repository_id"),
        ("analytics_trends", "ix_analytics_trends_metric_name"),
        ("repair_attempts", "ix_repair_attempts_task_id"),
        ("failure_analyses", "ix_failure_analyses_task_id"),
        ("task_progress", "ix_task_progress_task_id"),
        ("autonomous_tasks", "ix_autonomous_tasks_repository_id"),
        ("execution_logs", "ix_execution_logs_level"),
        ("execution_logs", "ix_execution_logs_plan_id"),
        ("rollback_history", "ix_rollback_history_plan_id"),
        ("rollback_history", "ix_rollback_history_checkpoint_id"),
        ("checkpoints", "ix_checkpoints_repository_id"),
        ("checkpoints", "ix_checkpoints_workspace_id"),
        ("checkpoints", "ix_checkpoints_plan_id"),
        ("approval_requests", "ix_approval_requests_status"),
        ("approval_requests", "ix_approval_requests_repository_id"),
        ("approval_requests", "ix_approval_requests_plan_id"),
        ("workspaces", "ix_workspaces_status"),
        ("workspaces", "ix_workspaces_repository_id"),
        ("workspaces", "ix_workspaces_plan_id"),
        ("tool_executions", "ix_tool_executions_execution_id"),
        ("tool_executions", "ix_tool_executions_plan_id"),
        ("execution_plans", "ix_execution_plans_execution_id"),
        ("action_plans", "ix_action_plans_repository_id"),
        ("chat_messages", "ix_chat_messages_session_id"),
        ("chat_sessions", "ix_chat_sessions_repository_id"),
        ("chunks", "ix_chunks_repository_id"),
        ("chunks", "ix_chunks_file_id"),
        ("files", "ix_files_repository_id"),
        ("scan_runs", "ix_scan_runs_repository_id"),
        ("repositories", "ix_repositories_connection_id"),
        ("users", "ix_users_api_key_hash"),
    ):
        if idx in _indexes(tbl):
            op.drop_index(idx, table_name=tbl)

    for tbl, col in (
        ("approval_requests", "approved_by_user_id"),
        ("approval_requests", "diff_hash"),
        ("approval_requests", "base_commit_sha"),
        ("approval_requests", "repository_id"),
        ("execution_plans", "created_by_user_id"),
        ("user_biometrics", "encrypted_template"),
        ("users", "token_version"),
    ):
        if col in _columns(tbl):
            with op.batch_alter_table(tbl) as batch_op:
                batch_op.drop_column(col)

    for tbl in ("autonomous_tasks", "execution_plans", "action_plans", "chat_sessions", "repositories", "github_connections"):
        idx = f"ix_{tbl}_owner_id"
        if idx in _indexes(tbl):
            op.drop_index(idx, table_name=tbl)
        if "owner_id" in _columns(tbl):
            with op.batch_alter_table(tbl) as batch_op:
                batch_op.drop_column("owner_id")

    for tbl in ("revoked_tokens", "refresh_tokens", "api_keys"):
        if _has_table(tbl):
            op.drop_table(tbl)
