from app.services import storage


def test_save_and_load_encrypted_file_roundtrip():
    plaintext = b"This is the full byte content of an uploaded document."
    saved = storage.save_encrypted_file(plaintext)

    assert set(saved) == {"storage_path", "file_nonce", "encrypted_data_key", "data_key_nonce"}

    data_key = storage.unwrap_document_data_key(saved["encrypted_data_key"], saved["data_key_nonce"])
    loaded = storage.load_decrypted_file(saved["storage_path"], saved["file_nonce"], data_key)
    assert loaded == plaintext


def test_saved_file_is_encrypted_on_disk():
    from pathlib import Path

    from app.config import get_settings

    plaintext = b"secret contents that must not appear in the stored blob"
    saved = storage.save_encrypted_file(plaintext)

    on_disk = (Path(get_settings().storage_root) / saved["storage_path"]).read_bytes()
    assert plaintext not in on_disk


def test_delete_file_removes_blob():
    from pathlib import Path

    from app.config import get_settings

    saved = storage.save_encrypted_file(b"some content")
    full_path = Path(get_settings().storage_root) / saved["storage_path"]
    assert full_path.exists()

    storage.delete_file(saved["storage_path"])
    assert not full_path.exists()
