from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import get_settings
from app.models.app_settings import AppSettings
from app.services import ai_config


def _sqlite_session():
    """app_settings has no Postgres-specific columns, so a throwaway SQLite
    engine is enough to test the service layer without a live Postgres."""
    engine = create_engine("sqlite:///:memory:")
    AppSettings.metadata.create_all(bind=engine, tables=[AppSettings.__table__])
    return sessionmaker(bind=engine)()


def test_falls_back_to_env_when_nothing_stored(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "env-anthropic-key")
    monkeypatch.setenv("VOYAGE_API_KEY", "env-voyage-key")
    get_settings.cache_clear()
    db = _sqlite_session()
    try:
        assert ai_config.get_effective_anthropic_key(db) == "env-anthropic-key"
        assert ai_config.get_effective_voyage_key(db) == "env-voyage-key"
    finally:
        db.close()
        get_settings.cache_clear()


def test_stored_key_wins_over_env(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "env-anthropic-key")
    get_settings.cache_clear()
    db = _sqlite_session()
    try:
        ai_config.set_anthropic_key(db, "wizard-entered-key")
        assert ai_config.get_effective_anthropic_key(db) == "wizard-entered-key"
    finally:
        db.close()
        get_settings.cache_clear()


def test_clearing_stored_key_falls_back_to_env(monkeypatch):
    monkeypatch.setenv("VOYAGE_API_KEY", "env-voyage-key")
    get_settings.cache_clear()
    db = _sqlite_session()
    try:
        ai_config.set_voyage_key(db, "wizard-entered-key")
        assert ai_config.get_effective_voyage_key(db) == "wizard-entered-key"
        ai_config.set_voyage_key(db, None)
        assert ai_config.get_effective_voyage_key(db) == "env-voyage-key"
    finally:
        db.close()
        get_settings.cache_clear()


def test_no_key_anywhere_returns_none():
    db = _sqlite_session()
    try:
        assert ai_config.get_effective_anthropic_key(db) is None
        assert ai_config.get_effective_voyage_key(db) is None
    finally:
        db.close()
