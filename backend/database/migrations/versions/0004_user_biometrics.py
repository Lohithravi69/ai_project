"""user_biometrics table
Revision ID: 0004_user_biometrics
Revises: 0003_user_passkeys
Create Date: 2026-08-20
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "0004_user_biometrics"
down_revision = "0003_user_passkeys"
branch_labels = None
depends_on = None


def _has_table(table: str) -> bool:
    inspector = sa.inspect(op.get_bind())
    return inspector.has_table(table)


def upgrade() -> None:
    if not _has_table("user_biometrics"):
        op.create_table(
            "user_biometrics",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("biometric_type", sa.String(32), server_default="fingerprint", nullable=False),
            sa.Column("template_hash", sa.String(255), nullable=False),
            sa.Column("salt", sa.String(64), nullable=False),
            sa.Column("label", sa.String(128), server_default="Owner Biometric", nullable=False),
            sa.Column("confidence_threshold", sa.Float(), server_default="0.85", nullable=False),
            sa.Column("metadata_json", sa.JSON(), nullable=False),
            sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
        op.create_index("ix_user_biometrics_user_id", "user_biometrics", ["user_id"])


def downgrade() -> None:
    if _has_table("user_biometrics"):
        op.drop_index("ix_user_biometrics_user_id", table_name="user_biometrics")
        op.drop_table("user_biometrics")
