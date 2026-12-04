"""user_passkeys table and master_passkey_hash column

Revision ID: 0003_user_passkeys
Revises: 0002_users_and_encryption
Create Date: 2026-08-20
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "0003_user_passkeys"
down_revision = "0002_users_and_encryption"
branch_labels = None
depends_on = None


def _columns(table: str) -> set[str]:
    inspector = sa.inspect(op.get_bind())
    return {c["name"] for c in inspector.get_columns(table)}


def _has_table(table: str) -> bool:
    inspector = sa.inspect(op.get_bind())
    return inspector.has_table(table)


def upgrade() -> None:
    if _has_table("users") and "master_passkey_hash" not in _columns("users"):
        op.add_column("users", sa.Column("master_passkey_hash", sa.String(255), nullable=True))

    if not _has_table("user_passkeys"):
        op.create_table(
            "user_passkeys",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("credential_id", sa.String(512), nullable=False),
            sa.Column("public_key", sa.Text(), nullable=False),
            sa.Column("sign_count", sa.Integer(), server_default="0", nullable=False),
            sa.Column("device_name", sa.String(255), server_default="Windows Hello / Passkey", nullable=False),
            sa.Column("aaguid", sa.String(64), nullable=True),
            sa.Column("transports", sa.JSON(), nullable=False),
            sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
        op.create_index("ix_user_passkeys_user_id", "user_passkeys", ["user_id"])
        op.create_index("ix_user_passkeys_credential_id", "user_passkeys", ["credential_id"], unique=True)


def downgrade() -> None:
    if _has_table("user_passkeys"):
        op.drop_index("ix_user_passkeys_credential_id", table_name="user_passkeys")
        op.drop_index("ix_user_passkeys_user_id", table_name="user_passkeys")
        op.drop_table("user_passkeys")
    if _has_table("users") and "master_passkey_hash" in _columns("users"):
        op.drop_column("users", "master_passkey_hash")
