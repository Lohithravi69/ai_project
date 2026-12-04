"""users table and encrypted token column

Revision ID: 0002_users_and_encryption
Revises: 0001_initial_schema
Create Date: 2026-08-02
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision = "0002_users_and_encryption"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def _columns(table: str) -> set[str]:
    inspector = sa.inspect(op.get_bind())
    return {c["name"] for c in inspector.get_columns(table)}


def _has_table(table: str) -> bool:
    inspector = sa.inspect(op.get_bind())
    return inspector.has_table(table)


def upgrade() -> None:
    if not _has_table("users"):
        op.create_table(
            "users",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("username", sa.String(128), nullable=False),
            sa.Column("password_hash", sa.String(255), nullable=False),
            sa.Column("role", sa.String(32), server_default="developer", nullable=False),
            sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
            sa.Column("api_key_hash", sa.String(128), nullable=True),
            sa.Column("api_key_name", sa.String(255), nullable=True),
            sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
        op.create_index("ix_users_username", "users", ["username"], unique=True)

    if _has_table("github_connections") and "token_encrypted" not in _columns("github_connections"):
        op.add_column("github_connections", sa.Column("token_encrypted", sa.Text(), nullable=True))


def downgrade() -> None:
    if _has_table("github_connections") and "token_encrypted" in _columns("github_connections"):
        op.drop_column("github_connections", "token_encrypted")
    if _has_table("users"):
        op.drop_index("ix_users_username", table_name="users")
        op.drop_table("users")
