"""cabinets layer above files: Cabinet, CabinetAccess, cabinet_files.cabinet_id

Revision ID: 0004
Revises: 0003
Create Date: 2026-07-22

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    storage_type = postgresql.ENUM("local", "smb", name="storage_type")
    storage_type.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "cabinets",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column(
            "storage_type",
            postgresql.ENUM("local", "smb", name="storage_type", create_type=False),
            nullable=False,
            server_default="local",
        ),
        sa.Column("smb_server", sa.String(255), nullable=True),
        sa.Column("smb_share", sa.String(255), nullable=True),
        sa.Column("smb_path", sa.String(1024), nullable=True),
        sa.Column("smb_domain", sa.String(255), nullable=True),
        sa.Column("smb_username", sa.String(255), nullable=True),
        sa.Column("encrypted_smb_password", sa.LargeBinary, nullable=True),
        sa.Column("smb_password_nonce", sa.LargeBinary, nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "cabinet_access",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "cabinet_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("cabinets.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("granted_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("granted_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("cabinet_id", "user_id", name="uq_cabinet_access_cabinet_user"),
    )
    op.create_index("ix_cabinet_access_cabinet_id", "cabinet_access", ["cabinet_id"])
    op.create_index("ix_cabinet_access_user_id", "cabinet_access", ["user_id"])

    op.add_column(
        "cabinet_files", sa.Column("cabinet_id", postgresql.UUID(as_uuid=True), nullable=True)
    )

    # Backfill any files that predate the Cabinet concept into a default cabinet,
    # so cabinet_id can become NOT NULL below regardless of whether this
    # database already has data.
    connection = op.get_bind()
    existing_file_count = connection.execute(sa.text("SELECT COUNT(*) FROM cabinet_files")).scalar()
    if existing_file_count:
        owner_id = connection.execute(sa.text("SELECT id FROM users ORDER BY created_at LIMIT 1")).scalar()
        default_cabinet_id = connection.execute(
            sa.text(
                "INSERT INTO cabinets (id, name, description, storage_type, created_by, created_at, updated_at) "
                "VALUES (gen_random_uuid(), 'Default Cabinet', "
                "'Auto-created to hold files that existed before cabinets were introduced.', "
                "'local', :owner_id, now(), now()) RETURNING id"
            ),
            {"owner_id": owner_id},
        ).scalar()
        connection.execute(
            sa.text("UPDATE cabinet_files SET cabinet_id = :cid WHERE cabinet_id IS NULL"),
            {"cid": default_cabinet_id},
        )

    op.create_foreign_key(
        "fk_cabinet_files_cabinet_id", "cabinet_files", "cabinets", ["cabinet_id"], ["id"], ondelete="CASCADE"
    )
    op.alter_column("cabinet_files", "cabinet_id", nullable=False)
    op.create_index("ix_cabinet_files_cabinet_id", "cabinet_files", ["cabinet_id"])


def downgrade() -> None:
    op.drop_index("ix_cabinet_files_cabinet_id", table_name="cabinet_files")
    op.drop_constraint("fk_cabinet_files_cabinet_id", "cabinet_files", type_="foreignkey")
    op.drop_column("cabinet_files", "cabinet_id")

    op.drop_index("ix_cabinet_access_user_id", table_name="cabinet_access")
    op.drop_index("ix_cabinet_access_cabinet_id", table_name="cabinet_access")
    op.drop_table("cabinet_access")
    op.drop_table("cabinets")

    storage_type = postgresql.ENUM("local", "smb", name="storage_type")
    storage_type.drop(op.get_bind(), checkfirst=True)
