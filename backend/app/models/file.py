import uuid
from datetime import datetime, timezone

from sqlalchemy import ARRAY, DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class CabinetFile(Base):
    """A logical 'file' belonging to a Cabinet, made up of one or more ordered Sections."""

    __tablename__ = "cabinet_files"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    cabinet_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cabinets.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    tags: Mapped[list[str]] = mapped_column(ARRAY(String), default=list, nullable=False)
    # Keyed by CustomField.id (as a string, since JSON keys must be strings).
    # Values are always stored as strings regardless of the field's declared
    # type; type-appropriateness is validated at the API layer, not enforced
    # by the column itself.
    custom_field_values: Mapped[dict[str, str]] = mapped_column(JSONB, default=dict, nullable=False)
    created_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    cabinet: Mapped["Cabinet"] = relationship("Cabinet", back_populates="files")
    sections: Mapped[list["Section"]] = relationship(
        "Section", back_populates="cabinet_file", cascade="all, delete-orphan", order_by="Section.position"
    )
