"""app_settings singleton table for wizard/admin-managed API keys

Revision ID: 0002
Revises: 0001
Create Date: 2026-07-22

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "app_settings",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("encrypted_anthropic_key", sa.LargeBinary, nullable=True),
        sa.Column("anthropic_key_nonce", sa.LargeBinary, nullable=True),
        sa.Column("encrypted_voyage_key", sa.LargeBinary, nullable=True),
        sa.Column("voyage_key_nonce", sa.LargeBinary, nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("app_settings")
