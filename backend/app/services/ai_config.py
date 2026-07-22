"""Resolves the Anthropic/Voyage API keys actually in effect, and lets an admin
(via the setup wizard or the Settings page) set them from the browser instead
of only through environment variables.

Precedence: a key stored in the database (set through the app) always wins;
an environment-configured key (.env / docker-compose) is the fallback. This
means existing deployments that configure keys via .env keep working exactly
as before, while new ones can be fully configured from the browser with no
shell access at all.
"""

from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.encryption import decrypt_with_master_key, encrypt_with_master_key
from app.models.app_settings import AppSettings

_SINGLETON_ID = 1


def _get_or_create(db: Session) -> AppSettings:
    row = db.get(AppSettings, _SINGLETON_ID)
    if row is None:
        row = AppSettings(id=_SINGLETON_ID)
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


def get_effective_anthropic_key(db: Session) -> str | None:
    row = db.get(AppSettings, _SINGLETON_ID)
    if row and row.encrypted_anthropic_key and row.anthropic_key_nonce:
        return decrypt_with_master_key(row.encrypted_anthropic_key, row.anthropic_key_nonce)
    return get_settings().anthropic_api_key or None


def get_effective_voyage_key(db: Session) -> str | None:
    row = db.get(AppSettings, _SINGLETON_ID)
    if row and row.encrypted_voyage_key and row.voyage_key_nonce:
        return decrypt_with_master_key(row.encrypted_voyage_key, row.voyage_key_nonce)
    return get_settings().voyage_api_key or None


def set_anthropic_key(db: Session, api_key: str | None) -> None:
    row = _get_or_create(db)
    if api_key:
        ciphertext, nonce = encrypt_with_master_key(api_key)
        row.encrypted_anthropic_key = ciphertext
        row.anthropic_key_nonce = nonce
    else:
        row.encrypted_anthropic_key = None
        row.anthropic_key_nonce = None
    db.commit()


def set_voyage_key(db: Session, api_key: str | None) -> None:
    row = _get_or_create(db)
    if api_key:
        ciphertext, nonce = encrypt_with_master_key(api_key)
        row.encrypted_voyage_key = ciphertext
        row.voyage_key_nonce = nonce
    else:
        row.encrypted_voyage_key = None
        row.voyage_key_nonce = None
    db.commit()
