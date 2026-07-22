"""initial schema: users, cabinet_files, sections, documents

Revision ID: 0001
Revises:
Create Date: 2026-07-22

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from pgvector.sqlalchemy import Vector

# revision identifiers, used by Alembic.
revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

EMBEDDING_DIM = 1024  # must match Settings.embedding_dim (voyage-3)


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")

    user_role = postgresql.ENUM("admin", "editor", "viewer", name="user_role")
    user_role.create(op.get_bind(), checkfirst=True)

    scan_status = postgresql.ENUM("pending", "processing", "complete", "failed", name="scan_status")
    scan_status.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("role", postgresql.ENUM("admin", "editor", "viewer", name="user_role", create_type=False), nullable=False),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "cabinet_files",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("tags", postgresql.ARRAY(sa.String), nullable=False, server_default="{}"),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "sections",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "file_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("cabinet_files.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("position", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_sections_file_id", "sections", ["file_id"])

    op.create_table(
        "documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "section_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("sections.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("original_filename", sa.String(512), nullable=False),
        sa.Column("mime_type", sa.String(255), nullable=False),
        sa.Column("size_bytes", sa.Integer, nullable=False),
        sa.Column("storage_path", sa.String(1024), nullable=False),
        sa.Column("file_nonce", sa.LargeBinary, nullable=False),
        sa.Column("encrypted_data_key", sa.LargeBinary, nullable=False),
        sa.Column("data_key_nonce", sa.LargeBinary, nullable=False),
        sa.Column("uploaded_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column(
            "scan_status",
            postgresql.ENUM("pending", "processing", "complete", "failed", name="scan_status", create_type=False),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("scan_error", sa.Text, nullable=True),
        sa.Column("ai_tags", postgresql.ARRAY(sa.String), nullable=False, server_default="{}"),
        sa.Column("encrypted_extracted_text", sa.LargeBinary, nullable=True),
        sa.Column("extracted_text_nonce", sa.LargeBinary, nullable=True),
        sa.Column("encrypted_ai_summary", sa.LargeBinary, nullable=True),
        sa.Column("ai_summary_nonce", sa.LargeBinary, nullable=True),
        sa.Column("embedding", Vector(EMBEDDING_DIM), nullable=True),
    )
    op.create_index("ix_documents_section_id", "documents", ["section_id"])
    op.execute(
        "CREATE INDEX ix_documents_embedding ON documents "
        "USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100)"
    )


def downgrade() -> None:
    op.drop_index("ix_documents_embedding", table_name="documents")
    op.drop_index("ix_documents_section_id", table_name="documents")
    op.drop_table("documents")
    op.drop_index("ix_sections_file_id", table_name="sections")
    op.drop_table("sections")
    op.drop_table("cabinet_files")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")

    scan_status = postgresql.ENUM("pending", "processing", "complete", "failed", name="scan_status")
    scan_status.drop(op.get_bind(), checkfirst=True)
    user_role = postgresql.ENUM("admin", "editor", "viewer", name="user_role")
    user_role.drop(op.get_bind(), checkfirst=True)
