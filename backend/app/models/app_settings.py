from datetime import datetime, timezone

from sqlalchemy import DateTime, Integer, LargeBinary
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class AppSettings(Base):
    """Singleton row (id is always 1) holding app-wide config set through the
    setup wizard or the admin Settings page, instead of only via environment
    variables. Secrets here are encrypted with the master key -- see
    app.core.encryption.encrypt_with_master_key."""

    __tablename__ = "app_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    encrypted_anthropic_key: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    anthropic_key_nonce: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    encrypted_voyage_key: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    voyage_key_nonce: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
