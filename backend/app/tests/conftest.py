import base64
import os

import pytest


@pytest.fixture(autouse=True)
def _configure_settings(tmp_path, monkeypatch):
    """Point every test at a throwaway master key and storage dir, and clear the settings cache."""
    from app.config import get_settings

    monkeypatch.setenv("MASTER_KEY_B64", base64.b64encode(os.urandom(32)).decode())
    monkeypatch.setenv("STORAGE_ROOT", str(tmp_path / "storage"))
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost:5432/dummy")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
