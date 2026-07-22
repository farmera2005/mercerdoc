"""Reads and writes document blobs, always encrypted at rest, under storage_root.

Each document gets its own data key (see app.core.encryption). Callers get back
plaintext bytes in memory only for as long as they need it; nothing plaintext
ever touches disk.
"""

import uuid
from pathlib import Path

from app.config import get_settings
from app.core.encryption import (
    decrypt_bytes,
    encrypt_bytes,
    generate_data_key,
    unwrap_data_key,
    wrap_data_key,
)


def _storage_root() -> Path:
    root = Path(get_settings().storage_root)
    root.mkdir(parents=True, exist_ok=True)
    return root


def save_encrypted_file(plaintext: bytes) -> dict:
    """Encrypt plaintext with a fresh data key and write it to disk.

    Returns the fields needed to reconstruct/decrypt it later:
    storage_path, file_nonce, encrypted_data_key, data_key_nonce.
    """
    data_key = generate_data_key()
    ciphertext, file_nonce = encrypt_bytes(data_key, plaintext)
    encrypted_data_key, data_key_nonce = wrap_data_key(data_key)

    relative_path = f"{uuid.uuid4()}.enc"
    full_path = _storage_root() / relative_path
    full_path.write_bytes(ciphertext)

    return {
        "storage_path": relative_path,
        "file_nonce": file_nonce,
        "encrypted_data_key": encrypted_data_key,
        "data_key_nonce": data_key_nonce,
    }


def unwrap_document_data_key(encrypted_data_key: bytes, data_key_nonce: bytes) -> bytes:
    return unwrap_data_key(encrypted_data_key, data_key_nonce)


def load_decrypted_file(storage_path: str, file_nonce: bytes, data_key: bytes) -> bytes:
    full_path = _storage_root() / storage_path
    ciphertext = full_path.read_bytes()
    return decrypt_bytes(data_key, ciphertext, file_nonce)


def delete_file(storage_path: str) -> None:
    full_path = _storage_root() / storage_path
    full_path.unlink(missing_ok=True)
