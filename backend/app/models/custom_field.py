import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import ARRAY, DateTime, Enum, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class CustomFieldType(str, enum.Enum):
    text = "text"
    number = "number"
    date = "date"
    dropdown = "dropdown"


class CustomField(Base):
    """A field definition an admin adds to a Cabinet (e.g. "Case Number", a
    date, a dropdown of statuses). Every CabinetFile in that cabinet shares
    this same schema; each file stores its own values keyed by field id (see
    CabinetFile.custom_field_values)."""

    __tablename__ = "custom_fields"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    cabinet_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cabinets.id", ondelete="CASCADE"), nullable=False
    )
    label: Mapped[str] = mapped_column(String(255), nullable=False)
    field_type: Mapped[CustomFieldType] = mapped_column(
        Enum(CustomFieldType, name="custom_field_type"), nullable=False, default=CustomFieldType.text
    )
    # Only meaningful (and non-empty) when field_type == dropdown.
    options: Mapped[list[str]] = mapped_column(ARRAY(String), default=list, nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    cabinet: Mapped["Cabinet"] = relationship("Cabinet", back_populates="custom_fields")
