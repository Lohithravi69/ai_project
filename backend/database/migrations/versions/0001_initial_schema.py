"""initial schema (frozen DDL without metadata.create_all)

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-07-07
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def _has_table(table: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(table)


def upgrade() -> None:
    if not _has_table("github_connections"):
        op.create_table(
            "github_connections",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("account_name", sa.String(255), nullable=False),
            sa.Column("token_masked", sa.String(32), nullable=False),
            sa.Column("user_login", sa.String(255), nullable=True),
            sa.Column("metadata_json", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("repositories"):
        op.create_table(
            "repositories",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("connection_id", sa.String(36), sa.ForeignKey("github_connections.id", ondelete="CASCADE"), nullable=False),
            sa.Column("github_id", sa.Integer(), nullable=False),
            sa.Column("full_name", sa.String(512), nullable=False, unique=True),
            sa.Column("clone_url", sa.String(1024), nullable=False),
            sa.Column("local_path", sa.String(1024), nullable=False),
            sa.Column("default_branch", sa.String(255), server_default="main", nullable=False),
            sa.Column("language_summary", sa.JSON(), nullable=False),
            sa.Column("framework_summary", sa.JSON(), nullable=False),
            sa.Column("scan_status", sa.String(64), server_default="pending", nullable=False),
            sa.Column("summary", sa.Text(), server_default="", nullable=False),
            sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("scan_runs"):
        op.create_table(
            "scan_runs",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("repository_id", sa.String(36), sa.ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False),
            sa.Column("status", sa.String(64), server_default="queued", nullable=False),
            sa.Column("file_count", sa.Integer(), server_default="0", nullable=False),
            sa.Column("function_count", sa.Integer(), server_default="0", nullable=False),
            sa.Column("class_count", sa.Integer(), server_default="0", nullable=False),
            sa.Column("route_count", sa.Integer(), server_default="0", nullable=False),
            sa.Column("error_message", sa.Text(), server_default="", nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("files"):
        op.create_table(
            "files",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("repository_id", sa.String(36), sa.ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False),
            sa.Column("path", sa.String(1024), nullable=False),
            sa.Column("language", sa.String(128), server_default="unknown", nullable=False),
            sa.Column("content_hash", sa.String(128), nullable=False),
            sa.Column("summary", sa.Text(), server_default="", nullable=False),
            sa.Column("symbols_json", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("chunks"):
        op.create_table(
            "chunks",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("file_id", sa.String(36), sa.ForeignKey("files.id", ondelete="CASCADE"), nullable=False),
            sa.Column("repository_id", sa.String(36), sa.ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False),
            sa.Column("chunk_index", sa.Integer(), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("embedding_id", sa.String(255), nullable=False),
            sa.Column("metadata_json", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("chat_sessions"):
        op.create_table(
            "chat_sessions",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("repository_id", sa.String(36), sa.ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False),
            sa.Column("title", sa.String(255), server_default="Repository Chat", nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("chat_messages"):
        op.create_table(
            "chat_messages",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("session_id", sa.String(36), sa.ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False),
            sa.Column("role", sa.String(32), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("agent_executions"):
        op.create_table(
            "agent_executions",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("repository_id", sa.String(36), sa.ForeignKey("repositories.id", ondelete="SET NULL"), nullable=True),
            sa.Column("agent_name", sa.String(255), nullable=False),
            sa.Column("task_name", sa.String(255), nullable=False),
            sa.Column("status", sa.String(64), server_default="queued", nullable=False),
            sa.Column("step_logs", sa.JSON(), nullable=False),
            sa.Column("metadata_json", sa.JSON(), nullable=False),
            sa.Column("error_message", sa.Text(), server_default="", nullable=False),
            sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("duration_ms", sa.Integer(), server_default="0", nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("action_plans"):
        op.create_table(
            "action_plans",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("repository_id", sa.String(36), sa.ForeignKey("repositories.id", ondelete="SET NULL"), nullable=True),
            sa.Column("objective", sa.Text(), nullable=False),
            sa.Column("reasoning", sa.Text(), server_default="", nullable=False),
            sa.Column("affected_repositories_json", sa.JSON(), nullable=False),
            sa.Column("affected_files_json", sa.JSON(), nullable=False),
            sa.Column("estimated_risk", sa.String(32), server_default="medium", nullable=False),
            sa.Column("required_tools_json", sa.JSON(), nullable=False),
            sa.Column("rollback_strategy", sa.Text(), server_default="", nullable=False),
            sa.Column("approval_status", sa.String(32), server_default="pending_approval", nullable=False),
            sa.Column("execution_order_json", sa.JSON(), nullable=False),
            sa.Column("plan_json", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("execution_checkpoints"):
        op.create_table(
            "execution_checkpoints",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("plan_id", sa.String(36), sa.ForeignKey("action_plans.id", ondelete="SET NULL"), nullable=True),
            sa.Column("repository_id", sa.String(36), sa.ForeignKey("repositories.id", ondelete="SET NULL"), nullable=True),
            sa.Column("branch_name", sa.String(255), nullable=False),
            sa.Column("git_sha", sa.String(128), nullable=False),
            sa.Column("modified_files_json", sa.JSON(), nullable=False),
            sa.Column("reasoning", sa.Text(), server_default="", nullable=False),
            sa.Column("plan_json", sa.JSON(), nullable=False),
            sa.Column("metadata_json", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("tool_invocation_logs"):
        op.create_table(
            "tool_invocation_logs",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("plan_id", sa.String(36), sa.ForeignKey("action_plans.id", ondelete="SET NULL"), nullable=True),
            sa.Column("checkpoint_id", sa.String(36), sa.ForeignKey("execution_checkpoints.id", ondelete="SET NULL"), nullable=True),
            sa.Column("repository_id", sa.String(36), sa.ForeignKey("repositories.id", ondelete="SET NULL"), nullable=True),
            sa.Column("tool_name", sa.String(255), nullable=False),
            sa.Column("inputs_json", sa.JSON(), nullable=False),
            sa.Column("outputs_json", sa.JSON(), nullable=False),
            sa.Column("dry_run", sa.Boolean(), server_default=sa.text("true"), nullable=False),
            sa.Column("success", sa.Boolean(), server_default=sa.text("false"), nullable=False),
            sa.Column("execution_ms", sa.Integer(), server_default="0", nullable=False),
            sa.Column("exception_message", sa.Text(), server_default="", nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("embeddings_meta"):
        op.create_table(
            "embeddings_meta",
            sa.Column("embedding_id", sa.String(36), primary_key=True),
            sa.Column("chunk_id", sa.String(36), sa.ForeignKey("chunks.id", ondelete="CASCADE"), nullable=False),
            sa.Column("chroma_id", sa.Text(), nullable=True),
            sa.Column("model_name", sa.Text(), nullable=True),
            sa.Column("dimension", sa.Integer(), nullable=True),
            sa.Column("vector", sa.JSON(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("project_graph_nodes"):
        op.create_table(
            "project_graph_nodes",
            sa.Column("node_id", sa.String(36), primary_key=True),
            sa.Column("repository_id", sa.String(36), sa.ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False),
            sa.Column("node_type", sa.String(64), nullable=False),
            sa.Column("name", sa.Text(), nullable=False),
            sa.Column("canonical_path", sa.Text(), nullable=True),
            sa.Column("metadata_json", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("project_graph_edges"):
        op.create_table(
            "project_graph_edges",
            sa.Column("edge_id", sa.String(36), primary_key=True),
            sa.Column("repository_id", sa.String(36), sa.ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False),
            sa.Column("from_node", sa.String(36), sa.ForeignKey("project_graph_nodes.node_id", ondelete="CASCADE"), nullable=False),
            sa.Column("to_node", sa.String(36), sa.ForeignKey("project_graph_nodes.node_id", ondelete="CASCADE"), nullable=False),
            sa.Column("edge_type", sa.String(64), nullable=False),
            sa.Column("metadata_json", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("conversation_memory"):
        op.create_table(
            "conversation_memory",
            sa.Column("memory_id", sa.String(36), primary_key=True),
            sa.Column("session_id", sa.Text(), nullable=True),
            sa.Column("memory_type", sa.String(32), nullable=False),
            sa.Column("title", sa.Text(), nullable=True),
            sa.Column("content", sa.Text(), nullable=True),
            sa.Column("metadata_json", sa.JSON(), nullable=False),
            sa.Column("embedding_ref", sa.String(36), sa.ForeignKey("embeddings_meta.embedding_id"), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("last_accessed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("agent_memory"):
        op.create_table(
            "agent_memory",
            sa.Column("agent_memory_id", sa.String(36), primary_key=True),
            sa.Column("repository_id", sa.String(36), sa.ForeignKey("repositories.id"), nullable=True),
            sa.Column("agent_name", sa.Text(), nullable=True),
            sa.Column("artifact_type", sa.Text(), nullable=True),
            sa.Column("content", sa.JSON(), nullable=False),
            sa.Column("metadata_json", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("retrieval_logs"):
        op.create_table(
            "retrieval_logs",
            sa.Column("retrieval_id", sa.String(36), primary_key=True),
            sa.Column("repository_id", sa.String(36), nullable=True),
            sa.Column("query_text", sa.Text(), nullable=True),
            sa.Column("query_meta", sa.JSON(), nullable=False),
            sa.Column("results", sa.JSON(), nullable=False),
            sa.Column("top_k", sa.Integer(), nullable=True),
            sa.Column("latency_ms", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("chat_history"):
        op.create_table(
            "chat_history",
            sa.Column("chat_id", sa.String(36), primary_key=True),
            sa.Column("session_id", sa.Text(), nullable=True),
            sa.Column("repository_id", sa.String(36), nullable=True),
            sa.Column("user_message", sa.Text(), nullable=True),
            sa.Column("assistant_message", sa.Text(), nullable=True),
            sa.Column("context_chunks", sa.JSON(), nullable=False),
            sa.Column("metadata_json", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("execution_plans"):
        op.create_table(
            "execution_plans",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("objective", sa.Text(), nullable=False),
            sa.Column("reasoning", sa.Text(), server_default="", nullable=False),
            sa.Column("repository_ids_json", sa.JSON(), nullable=False),
            sa.Column("affected_files_json", sa.JSON(), nullable=False),
            sa.Column("required_tools_json", sa.JSON(), nullable=False),
            sa.Column("execution_order_json", sa.JSON(), nullable=False),
            sa.Column("risk_score", sa.String(32), server_default="medium", nullable=False),
            sa.Column("estimated_duration_ms", sa.Integer(), server_default="0", nullable=False),
            sa.Column("rollback_strategy", sa.Text(), server_default="", nullable=False),
            sa.Column("approval_required", sa.Boolean(), server_default=sa.text("true"), nullable=False),
            sa.Column("approval_status", sa.String(32), server_default="pending", nullable=False),
            sa.Column("plan_json", sa.JSON(), nullable=False),
            sa.Column("ai_reasoning_json", sa.JSON(), nullable=False),
            sa.Column("agent_trace_json", sa.JSON(), nullable=False),
            sa.Column("architecture_json", sa.JSON(), nullable=False),
            sa.Column("agent_status", sa.String(32), server_default="pending", nullable=False),
            sa.Column("execution_id", sa.String(36), nullable=True),
            sa.Column("pipeline_stage", sa.String(64), server_default="plan", nullable=False),
            sa.Column("metrics_json", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("tool_registry"):
        op.create_table(
            "tool_registry",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("name", sa.String(255), nullable=False, unique=True),
            sa.Column("description", sa.Text(), server_default="", nullable=False),
            sa.Column("version", sa.String(32), server_default="1.0.0", nullable=False),
            sa.Column("permission_level", sa.String(32), server_default="read", nullable=False),
            sa.Column("timeout_seconds", sa.Integer(), server_default="30", nullable=False),
            sa.Column("rollback_support", sa.Boolean(), server_default=sa.text("false"), nullable=False),
            sa.Column("dry_run_support", sa.Boolean(), server_default=sa.text("true"), nullable=False),
            sa.Column("input_schema_json", sa.JSON(), nullable=False),
            sa.Column("output_schema_json", sa.JSON(), nullable=False),
            sa.Column("enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("workspaces"):
        op.create_table(
            "workspaces",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("plan_id", sa.String(36), sa.ForeignKey("execution_plans.id", ondelete="SET NULL"), nullable=True),
            sa.Column("repository_id", sa.String(36), sa.ForeignKey("repositories.id", ondelete="SET NULL"), nullable=True),
            sa.Column("repository_full_name", sa.String(512), server_default="", nullable=False),
            sa.Column("workspace_path", sa.Text(), nullable=False),
            sa.Column("branch_name", sa.String(255), nullable=False),
            sa.Column("base_branch", sa.String(255), nullable=False),
            sa.Column("status", sa.String(32), server_default="created", nullable=False),
            sa.Column("commit_sha", sa.String(128), nullable=True),
            sa.Column("metadata_json", sa.JSON(), nullable=False),
            sa.Column("execution_id", sa.String(36), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("tool_executions"):
        op.create_table(
            "tool_executions",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("plan_id", sa.String(36), sa.ForeignKey("execution_plans.id", ondelete="SET NULL"), nullable=True),
            sa.Column("tool_name", sa.String(255), nullable=False),
            sa.Column("tool_version", sa.String(32), server_default="1.0.0", nullable=False),
            sa.Column("input_json", sa.JSON(), nullable=False),
            sa.Column("output_json", sa.JSON(), nullable=False),
            sa.Column("workspace_id", sa.String(36), nullable=True),
            sa.Column("status", sa.String(32), server_default="pending", nullable=False),
            sa.Column("dry_run", sa.Boolean(), server_default=sa.text("true"), nullable=False),
            sa.Column("success", sa.Boolean(), server_default=sa.text("false"), nullable=False),
            sa.Column("execution_ms", sa.Integer(), server_default="0", nullable=False),
            sa.Column("exception_message", sa.Text(), server_default="", nullable=False),
            sa.Column("execution_id", sa.String(36), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("approval_requests"):
        op.create_table(
            "approval_requests",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("plan_id", sa.String(36), sa.ForeignKey("execution_plans.id", ondelete="CASCADE"), nullable=False),
            sa.Column("diff_preview", sa.Text(), server_default="", nullable=False),
            sa.Column("explanation", sa.Text(), server_default="", nullable=False),
            sa.Column("status", sa.String(32), server_default="pending", nullable=False),
            sa.Column("reviewer", sa.String(255), nullable=True),
            sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("rejection_reason", sa.Text(), server_default="", nullable=False),
            sa.Column("execution_id", sa.String(36), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("checkpoints"):
        op.create_table(
            "checkpoints",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("plan_id", sa.String(36), sa.ForeignKey("execution_plans.id", ondelete="SET NULL"), nullable=True),
            sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id", ondelete="SET NULL"), nullable=True),
            sa.Column("repository_id", sa.String(36), nullable=True),
            sa.Column("branch_name", sa.String(255), nullable=False),
            sa.Column("git_sha", sa.String(128), nullable=False),
            sa.Column("tool_name", sa.String(255), server_default="", nullable=False),
            sa.Column("modified_files_json", sa.JSON(), nullable=False),
            sa.Column("reasoning", sa.Text(), server_default="", nullable=False),
            sa.Column("plan_json", sa.JSON(), nullable=False),
            sa.Column("metadata_json", sa.JSON(), nullable=False),
            sa.Column("execution_id", sa.String(36), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("rollback_history"):
        op.create_table(
            "rollback_history",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("checkpoint_id", sa.String(36), sa.ForeignKey("checkpoints.id", ondelete="CASCADE"), nullable=False),
            sa.Column("plan_id", sa.String(36), nullable=True),
            sa.Column("repository_id", sa.String(36), nullable=True),
            sa.Column("rollback_type", sa.String(32), server_default="git", nullable=False),
            sa.Column("status", sa.String(32), server_default="pending", nullable=False),
            sa.Column("summary", sa.Text(), server_default="", nullable=False),
            sa.Column("restored_branch", sa.String(255), nullable=True),
            sa.Column("restored_git_sha", sa.String(128), nullable=True),
            sa.Column("execution_ms", sa.Integer(), server_default="0", nullable=False),
            sa.Column("exception_message", sa.Text(), server_default="", nullable=False),
            sa.Column("execution_id", sa.String(36), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("execution_logs"):
        op.create_table(
            "execution_logs",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("plan_id", sa.String(36), nullable=True),
            sa.Column("tool_execution_id", sa.String(36), nullable=True),
            sa.Column("level", sa.String(16), server_default="info", nullable=False),
            sa.Column("message", sa.Text(), nullable=False),
            sa.Column("metadata_json", sa.JSON(), nullable=False),
            sa.Column("execution_id", sa.String(36), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("autonomous_tasks"):
        op.create_table(
            "autonomous_tasks",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("objective", sa.Text(), nullable=False),
            sa.Column("status", sa.String(32), server_default="pending", nullable=False),
            sa.Column("mode", sa.String(32), server_default="full", nullable=False),
            sa.Column("repository_id", sa.String(36), nullable=True),
            sa.Column("plan_id", sa.String(36), nullable=True),
            sa.Column("result_summary", sa.Text(), server_default="", nullable=False),
            sa.Column("error_message", sa.Text(), server_default="", nullable=False),
            sa.Column("repair_attempts", sa.Integer(), server_default="0", nullable=False),
            sa.Column("max_repair_attempts", sa.Integer(), server_default="3", nullable=False),
            sa.Column("progress_json", sa.JSON(), nullable=False),
            sa.Column("metrics_json", sa.JSON(), nullable=False),
            sa.Column("execution_id", sa.String(36), nullable=True),
            sa.Column("celery_task_id", sa.String(255), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("task_progress"):
        op.create_table(
            "task_progress",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("task_id", sa.String(36), sa.ForeignKey("autonomous_tasks.id"), nullable=False),
            sa.Column("agent_name", sa.String(64), nullable=False),
            sa.Column("stage", sa.String(64), server_default="", nullable=False),
            sa.Column("status", sa.String(32), server_default="running", nullable=False),
            sa.Column("message", sa.Text(), server_default="", nullable=False),
            sa.Column("duration_ms", sa.Integer(), server_default="0", nullable=False),
            sa.Column("score", sa.Integer(), nullable=True),
            sa.Column("details_json", sa.JSON(), nullable=False),
            sa.Column("execution_id", sa.String(36), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("failure_analyses"):
        op.create_table(
            "failure_analyses",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("task_id", sa.String(36), sa.ForeignKey("autonomous_tasks.id"), nullable=False),
            sa.Column("category", sa.String(64), server_default="unknown", nullable=False),
            sa.Column("severity", sa.String(32), server_default="medium", nullable=False),
            sa.Column("summary", sa.Text(), nullable=False),
            sa.Column("details_json", sa.JSON(), nullable=False),
            sa.Column("recovery_strategy", sa.Text(), server_default="", nullable=False),
            sa.Column("recovery_command_json", sa.JSON(), nullable=False),
            sa.Column("resolved", sa.Boolean(), server_default=sa.text("false"), nullable=False),
            sa.Column("execution_id", sa.String(36), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("repair_attempts"):
        op.create_table(
            "repair_attempts",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("task_id", sa.String(36), sa.ForeignKey("autonomous_tasks.id"), nullable=False),
            sa.Column("attempt_number", sa.Integer(), server_default="1", nullable=False),
            sa.Column("agent_name", sa.String(64), nullable=False),
            sa.Column("status", sa.String(32), server_default="pending", nullable=False),
            sa.Column("summary", sa.Text(), server_default="", nullable=False),
            sa.Column("changes_json", sa.JSON(), nullable=False),
            sa.Column("score_before", sa.Integer(), nullable=True),
            sa.Column("score_after", sa.Integer(), nullable=True),
            sa.Column("error_message", sa.Text(), server_default="", nullable=False),
            sa.Column("execution_id", sa.String(36), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("engineering_experiences"):
        op.create_table(
            "engineering_experiences",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("title", sa.String(255), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("category", sa.String(64), server_default="general", nullable=False),
            sa.Column("keywords_json", sa.JSON(), nullable=False),
            sa.Column("solution_json", sa.JSON(), nullable=False),
            sa.Column("success_rate", sa.Integer(), server_default="0", nullable=False),
            sa.Column("use_count", sa.Integer(), server_default="0", nullable=False),
            sa.Column("tags_json", sa.JSON(), nullable=False),
            sa.Column("execution_id", sa.String(36), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("engineering_patterns"):
        op.create_table(
            "engineering_patterns",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("name", sa.String(255), nullable=False, unique=True),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("category", sa.String(64), server_default="architecture", nullable=False),
            sa.Column("applicability_json", sa.JSON(), nullable=False),
            sa.Column("implementation_json", sa.JSON(), nullable=False),
            sa.Column("consequences_json", sa.JSON(), nullable=False),
            sa.Column("related_patterns_json", sa.JSON(), nullable=False),
            sa.Column("tags_json", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("execution_reports"):
        op.create_table(
            "execution_reports",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("task_id", sa.String(36), sa.ForeignKey("autonomous_tasks.id"), nullable=True),
            sa.Column("plan_id", sa.String(36), nullable=True),
            sa.Column("title", sa.String(255), nullable=False),
            sa.Column("report_type", sa.String(64), server_default="engineering", nullable=False),
            sa.Column("summary", sa.Text(), server_default="", nullable=False),
            sa.Column("sections_json", sa.JSON(), nullable=False),
            sa.Column("metrics_json", sa.JSON(), nullable=False),
            sa.Column("recommendations_json", sa.JSON(), nullable=False),
            sa.Column("execution_id", sa.String(36), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("architecture_recommendations"):
        op.create_table(
            "architecture_recommendations",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("task_id", sa.String(36), sa.ForeignKey("autonomous_tasks.id"), nullable=True),
            sa.Column("title", sa.String(255), nullable=False),
            sa.Column("category", sa.String(64), server_default="design", nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("rationale", sa.Text(), server_default="", nullable=False),
            sa.Column("affected_files_json", sa.JSON(), nullable=False),
            sa.Column("tradeoffs_json", sa.JSON(), nullable=False),
            sa.Column("confidence", sa.Integer(), server_default="0", nullable=False),
            sa.Column("status", sa.String(32), server_default="proposed", nullable=False),
            sa.Column("execution_id", sa.String(36), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("recommendations"):
        op.create_table(
            "recommendations",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("category", sa.String(64), nullable=False),
            sa.Column("title", sa.String(255), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("severity", sa.String(32), server_default="medium", nullable=False),
            sa.Column("priority", sa.String(32), server_default="medium", nullable=False),
            sa.Column("status", sa.String(32), server_default="open", nullable=False),
            sa.Column("rationale", sa.Text(), server_default="", nullable=False),
            sa.Column("effort_estimate", sa.String(32), server_default="medium", nullable=False),
            sa.Column("affected_files_json", sa.JSON(), nullable=False),
            sa.Column("metadata_json", sa.JSON(), nullable=False),
            sa.Column("repository_id", sa.String(36), nullable=True),
            sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("execution_id", sa.String(36), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("debt_items"):
        op.create_table(
            "debt_items",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("category", sa.String(64), nullable=False),
            sa.Column("file_path", sa.String(512), nullable=False),
            sa.Column("line_start", sa.Integer(), server_default="0", nullable=False),
            sa.Column("line_end", sa.Integer(), server_default="0", nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("severity", sa.String(32), server_default="medium", nullable=False),
            sa.Column("metric_name", sa.String(64), server_default="", nullable=False),
            sa.Column("metric_value", sa.Integer(), server_default="0", nullable=False),
            sa.Column("suggestion", sa.Text(), server_default="", nullable=False),
            sa.Column("status", sa.String(32), server_default="open", nullable=False),
            sa.Column("repository_id", sa.String(36), nullable=True),
            sa.Column("execution_id", sa.String(36), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("version_plans"):
        op.create_table(
            "version_plans",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("current_version", sa.String(32), nullable=False),
            sa.Column("suggested_version", sa.String(32), nullable=False),
            sa.Column("title", sa.String(255), nullable=False),
            sa.Column("summary", sa.Text(), nullable=False),
            sa.Column("reasons_json", sa.JSON(), nullable=False),
            sa.Column("changes_json", sa.JSON(), nullable=False),
            sa.Column("risks_json", sa.JSON(), nullable=False),
            sa.Column("estimated_effort", sa.String(32), server_default="medium", nullable=False),
            sa.Column("status", sa.String(32), server_default="proposed", nullable=False),
            sa.Column("repository_id", sa.String(36), nullable=True),
            sa.Column("execution_id", sa.String(36), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not _has_table("analytics_trends"):
        op.create_table(
            "analytics_trends",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("metric_name", sa.String(128), nullable=False),
            sa.Column("metric_value", sa.Integer(), server_default="0", nullable=False),
            sa.Column("metric_unit", sa.String(32), server_default="", nullable=False),
            sa.Column("direction", sa.String(16), server_default="stable", nullable=False),
            sa.Column("change_percent", sa.Integer(), server_default="0", nullable=False),
            sa.Column("repository_id", sa.String(36), nullable=True),
            sa.Column("snapshot_json", sa.JSON(), nullable=False),
            sa.Column("execution_id", sa.String(36), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )


def downgrade() -> None:
    for table in (
        "analytics_trends",
        "version_plans",
        "debt_items",
        "recommendations",
        "architecture_recommendations",
        "execution_reports",
        "engineering_patterns",
        "engineering_experiences",
        "repair_attempts",
        "failure_analyses",
        "task_progress",
        "autonomous_tasks",
        "execution_logs",
        "rollback_history",
        "checkpoints",
        "approval_requests",
        "tool_executions",
        "workspaces",
        "tool_registry",
        "execution_plans",
        "chat_history",
        "retrieval_logs",
        "agent_memory",
        "conversation_memory",
        "project_graph_edges",
        "project_graph_nodes",
        "embeddings_meta",
        "tool_invocation_logs",
        "execution_checkpoints",
        "action_plans",
        "agent_executions",
        "chat_messages",
        "chat_sessions",
        "chunks",
        "files",
        "scan_runs",
        "repositories",
        "github_connections",
    ):
        if _has_table(table):
            op.drop_table(table)
