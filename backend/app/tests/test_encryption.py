import base64
import os

import pytest

from app.core import encryption
from app.config import get_settings


def test_wrap_unwrap_data_key_roundtrip():
    data_key = encryption.generate_data_key()
    encrypted, nonce = encryption.wrap_data_key(data_key)
    assert encrypted != data_key
    unwrapped = encryption.unwrap_data_key(encrypted, nonce)
    assert unwrapped == data_key


def test_encrypt_decrypt_bytes_roundtrip():
    data_key = encryption.generate_data_key()
    plaintext = b"quarterly report contents, definitely sensitive"
    ciphertext, nonce = encryption.encrypt_bytes(data_key, plaintext)
    assert ciphertext != plaintext
    assert encryption.decrypt_bytes(data_key, ciphertext, nonce) == plaintext


def test_encrypt_decrypt_text_roundtrip():
    data_key = encryption.generate_data_key()
    text = "Deed of Trust between Mercer Landmark and Acme Farms, dated 2026-01-01."
    ciphertext, nonce = encryption.encrypt_text(data_key, text)
    assert encryption.decrypt_text(data_key, ciphertext, nonce) == text


def test_decrypt_with_wrong_data_key_fails():
    data_key = encryption.generate_data_key()
    other_key = encryption.generate_data_key()
    ciphertext, nonce = encryption.encrypt_bytes(data_key, b"secret")
    with pytest.raises(Exception):
        encryption.decrypt_bytes(other_key, ciphertext, nonce)


def test_missing_master_key_raises(monkeypatch):
    monkeypatch.setenv("MASTER_KEY_B64", "")
    get_settings.cache_clear()
    with pytest.raises(encryption.EncryptionNotConfiguredError):
        encryption.wrap_data_key(b"0" * 32)
    get_settings.cache_clear()


def test_tampered_ciphertext_fails_authentication():
    data_key = encryption.generate_data_key()
    ciphertext, nonce = encryption.encrypt_bytes(data_key, b"original content")
    tampered = bytes([ciphertext[0] ^ 0xFF]) + ciphertext[1:]
    with pytest.raises(Exception):
        encryption.decrypt_bytes(data_key, tampered, nonce)
