"""Encrypts/decrypts document blobs and hands the ciphertext to a cabinet's
storage backend (local disk or SMB -- see storage_backends.py) to actually
persist. Each document gets its own data key (see app.core.encryption).
Callers get back plaintext bytes in memory only for as long as they need it;
nothing plaintext ever touches the storage backend.
"""

import uuid

from app.core.encryption import (
    decrypt_bytes,
    encrypt_bytes,
    generate_data_key,
    unwrap_data_key,
    wrap_data_key,
)
from app.services.storage_backends import StorageBackend


def save_encrypted_file(backend: StorageBackend, plaintext: bytes) -> dict:
    """Encrypt plaintext with a fresh data key and write it via the given backend.

    Returns the fields needed to reconstruct/decrypt it later:
    storage_path, file_nonce, encrypted_data_key, data_key_nonce.
    """
    data_key = generate_data_key()
    ciphertext, file_nonce = encrypt_bytes(data_key, plaintext)
    encrypted_data_key, data_key_nonce = wrap_data_key(data_key)

    relative_path = f"{uuid.uuid4()}.enc"
    backend.write(relative_path, ciphertext)

    return {
        "storage_path": relative_path,
        "file_nonce": file_nonce,
        "encrypted_data_key": encrypted_data_key,
        "data_key_nonce": data_key_nonce,
    }


def unwrap_document_data_key(encrypted_data_key: bytes, data_key_nonce: bytes) -> bytes:
    return unwrap_data_key(encrypted_data_key, data_key_nonce)


def load_decrypted_file(backend: StorageBackend, storage_path: str, file_nonce: bytes, data_key: bytes) -> bytes:
    ciphertext = backend.read(storage_path)
    return decrypt_bytes(data_key, ciphertext, file_nonce)


def delete_file(backend: StorageBackend, storage_path: str) -> None:
    backend.delete(storage_path)
