"""custom_fields: per-cabinet field definitions, cabinet_files.custom_field_values

Revision ID: 0005
Revises: 0004
Create Date: 2026-07-24

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    custom_field_type = postgresql.ENUM("text", "number", "date", "dropdown", name="custom_field_type")
    custom_field_type.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "custom_fields",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "cabinet_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("cabinets.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("label", sa.String(255), nullable=False),
        sa.Column(
            "field_type",
            postgresql.ENUM("text", "number", "date", "dropdown", name="custom_field_type", create_type=False),
            nullable=False,
            server_default="text",
        ),
        sa.Column("options", postgresql.ARRAY(sa.String), nullable=False, server_default="{}"),
        sa.Column("position", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_custom_fields_cabinet_id", "custom_fields", ["cabinet_id"])

    op.add_column(
        "cabinet_files",
        sa.Column("custom_field_values", postgresql.JSONB, nullable=False, server_default="{}"),
    )


def downgrade() -> None:
    op.drop_column("cabinet_files", "custom_field_values")

    op.drop_index("ix_custom_fields_cabinet_id", table_name="custom_fields")
    op.drop_table("custom_fields")

    custom_field_type = postgresql.ENUM("text", "number", "date", "dropdown", name="custom_field_type")
    custom_field_type.drop(op.get_bind(), checkfirst=True)
