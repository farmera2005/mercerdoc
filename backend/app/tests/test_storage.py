from pathlib import Path

from app.config import get_settings
from app.services import storage
from app.services.storage_backends import LocalStorageBackend


def _backend() -> LocalStorageBackend:
    return LocalStorageBackend(Path(get_settings().storage_root) / "test-cabinet")


def test_save_and_load_encrypted_file_roundtrip():
    backend = _backend()
    plaintext = b"This is the full byte content of an uploaded document."
    saved = storage.save_encrypted_file(backend, plaintext)

    assert set(saved) == {"storage_path", "file_nonce", "encrypted_data_key", "data_key_nonce"}

    data_key = storage.unwrap_document_data_key(saved["encrypted_data_key"], saved["data_key_nonce"])
    loaded = storage.load_decrypted_file(backend, saved["storage_path"], saved["file_nonce"], data_key)
    assert loaded == plaintext


def test_saved_file_is_encrypted_on_disk():
    backend = _backend()
    plaintext = b"secret contents that must not appear in the stored blob"
    saved = storage.save_encrypted_file(backend, plaintext)

    on_disk = (backend.root / saved["storage_path"]).read_bytes()
    assert plaintext not in on_disk


def test_delete_file_removes_blob():
    backend = _backend()
    saved = storage.save_encrypted_file(backend, b"some content")
    full_path = backend.root / saved["storage_path"]
    assert full_path.exists()

    storage.delete_file(backend, saved["storage_path"])
    assert not full_path.exists()
