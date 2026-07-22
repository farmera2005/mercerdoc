"""Envelope encryption for documents at rest.

Every document gets its own random 256-bit data key. The data key encrypts the
file content (and the extracted-text / AI-summary fields) with AES-256-GCM,
then the data key itself is encrypted ("wrapped") with a single master key
before being stored in the database.

This means:
  - Stealing the database alone does not expose file contents (data keys are
    wrapped with a master key that lives only in the deployment's environment,
    never in the DB).
  - Stealing the encrypted blobs on disk alone does not expose file contents
    either (they're useless without the wrapped data key + master key).
  - Rotating the master key only requires re-wrapping data keys, not
    re-encrypting every file on disk.

The master key is read from the MASTER_KEY_B64 environment variable: a
base64-encoded 32-byte value. Generate one with:
    python -c "import base64, os; print(base64.b64encode(os.urandom(32)).decode())"
"""

import base64
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.config import get_settings

NONCE_SIZE = 12  # 96-bit nonce, standard for AES-GCM


class EncryptionNotConfiguredError(RuntimeError):
    pass


def _master_key() -> bytes:
    settings = get_settings()
    if not settings.master_key_b64:
        raise EncryptionNotConfiguredError(
            "MASTER_KEY_B64 is not set. Generate one with: "
            "python -c \"import base64, os; print(base64.b64encode(os.urandom(32)).decode())\" "
            "and set it in your .env file before storing documents."
        )
    key = base64.b64decode(settings.master_key_b64)
    if len(key) != 32:
        raise EncryptionNotConfiguredError("MASTER_KEY_B64 must decode to exactly 32 bytes.")
    return key


def generate_data_key() -> bytes:
    """A fresh random 256-bit key, unique per document."""
    return os.urandom(32)


def wrap_data_key(data_key: bytes) -> tuple[bytes, bytes]:
    """Encrypt a data key with the master key. Returns (encrypted_key, nonce)."""
    nonce = os.urandom(NONCE_SIZE)
    aesgcm = AESGCM(_master_key())
    encrypted = aesgcm.encrypt(nonce, data_key, None)
    return encrypted, nonce


def unwrap_data_key(encrypted_key: bytes, nonce: bytes) -> bytes:
    aesgcm = AESGCM(_master_key())
    return aesgcm.decrypt(nonce, encrypted_key, None)


def encrypt_bytes(data_key: bytes, plaintext: bytes) -> tuple[bytes, bytes]:
    """Encrypt arbitrary bytes with a (already-unwrapped) data key. Returns (ciphertext, nonce)."""
    nonce = os.urandom(NONCE_SIZE)
    aesgcm = AESGCM(data_key)
    ciphertext = aesgcm.encrypt(nonce, plaintext, None)
    return ciphertext, nonce


def decrypt_bytes(data_key: bytes, ciphertext: bytes, nonce: bytes) -> bytes:
    aesgcm = AESGCM(data_key)
    return aesgcm.decrypt(nonce, ciphertext, None)


def encrypt_text(data_key: bytes, plaintext: str) -> tuple[bytes, bytes]:
    return encrypt_bytes(data_key, plaintext.encode("utf-8"))


def decrypt_text(data_key: bytes, ciphertext: bytes, nonce: bytes) -> str:
    return decrypt_bytes(data_key, ciphertext, nonce).decode("utf-8")


def encrypt_with_master_key(plaintext: str) -> tuple[bytes, bytes]:
    """Encrypt a small app-wide secret (e.g. a third-party API key) directly with
    the master key. Used for singleton config values where per-row envelope
    encryption's rotation benefit doesn't apply -- there's only one row."""
    nonce = os.urandom(NONCE_SIZE)
    aesgcm = AESGCM(_master_key())
    ciphertext = aesgcm.encrypt(nonce, plaintext.encode("utf-8"), None)
    return ciphertext, nonce


def decrypt_with_master_key(ciphertext: bytes, nonce: bytes) -> str:
    aesgcm = AESGCM(_master_key())
    return aesgcm.decrypt(nonce, ciphertext, None).decode("utf-8")
