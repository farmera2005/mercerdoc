import enum
import uuid
from datetime import datetime, timezone

from pgvector.sqlalchemy import Vector
from sqlalchemy import ARRAY, DateTime, Enum, ForeignKey, Integer, LargeBinary, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.config import get_settings
from app.database import Base

settings = get_settings()


class ScanStatus(str, enum.Enum):
    pending = "pending"
    processing = "processing"
    complete = "complete"
    failed = "failed"


class Document(Base):
    """An uploaded file, stored encrypted at rest, belonging to a Section."""

    __tablename__ = "documents"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    section_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sections.id", ondelete="CASCADE"), nullable=False
    )
    original_filename: Mapped[str] = mapped_column(String(512), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(255), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)

    # Encrypted-at-rest file content (envelope encryption; see app.core.encryption).
    storage_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    file_nonce: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    encrypted_data_key: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    data_key_nonce: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)

    uploaded_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    # AI scan pipeline (OCR -> Claude classification -> Voyage embedding).
    scan_status: Mapped[ScanStatus] = mapped_column(
        Enum(ScanStatus, name="scan_status"), default=ScanStatus.pending, nullable=False
    )
    scan_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_tags: Mapped[list[str]] = mapped_column(ARRAY(String), default=list, nullable=False)

    # Extracted text and AI summary are sensitive document content, so they are
    # encrypted at rest with the same per-document data key as the file itself.
    encrypted_extracted_text: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    extracted_text_nonce: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    encrypted_ai_summary: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    ai_summary_nonce: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)

    # Semantic search embedding. Stored as plaintext vector components (pgvector
    # cannot index encrypted values); the embedding is a lossy numeric projection
    # of the extracted text, not the reversible original document. See README
    # "Security model" for this documented trade-off.
    embedding: Mapped[list[float] | None] = mapped_column(Vector(settings.embedding_dim), nullable=True)

    section: Mapped["Section"] = relationship("Section", back_populates="documents")
