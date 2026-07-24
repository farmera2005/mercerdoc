import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Enum, ForeignKey, LargeBinary, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class StorageType(str, enum.Enum):
    local = "local"
    smb = "smb"


class Cabinet(Base):
    """Top-level container above CabinetFile. Access is opt-in per user (see
    CabinetAccess) -- admins implicitly see every cabinet; editors/viewers only
    see cabinets an admin has granted them. Each cabinet picks where its
    documents physically live: the app's own local storage, or a network SMB
    share the app connects to directly."""

    __tablename__ = "cabinets"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    storage_type: Mapped[StorageType] = mapped_column(
        Enum(StorageType, name="storage_type"), nullable=False, default=StorageType.local
    )

    # SMB connection details, only populated when storage_type == smb.
    smb_server: Mapped[str | None] = mapped_column(String(255), nullable=True)
    smb_share: Mapped[str | None] = mapped_column(String(255), nullable=True)
    smb_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    smb_domain: Mapped[str | None] = mapped_column(String(255), nullable=True)
    smb_username: Mapped[str | None] = mapped_column(String(255), nullable=True)
    encrypted_smb_password: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    smb_password_nonce: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)

    created_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    files: Mapped[list["CabinetFile"]] = relationship(
        "CabinetFile", back_populates="cabinet", cascade="all, delete-orphan"
    )
    access_grants: Mapped[list["CabinetAccess"]] = relationship(
        "CabinetAccess", back_populates="cabinet", cascade="all, delete-orphan"
    )
    custom_fields: Mapped[list["CustomField"]] = relationship(
        "CustomField", back_populates="cabinet", cascade="all, delete-orphan", order_by="CustomField.position"
    )


class CabinetAccess(Base):
    """Grants a single user permission to see/use one cabinet. Rows here are
    irrelevant for admins, who can always access every cabinet."""

    __tablename__ = "cabinet_access"
    __table_args__ = (UniqueConstraint("cabinet_id", "user_id", name="uq_cabinet_access_cabinet_user"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    cabinet_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cabinets.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    granted_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    granted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    cabinet: Mapped["Cabinet"] = relationship("Cabinet", back_populates="access_grants")
