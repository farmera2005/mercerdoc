"""Exercises SmbStorageBackend and check_smb_connection against a real SMB
server. Skipped automatically when one isn't reachable (e.g. most dev
machines/CI) -- these are not mocked, since a mock would only prove the mock
is self-consistent, not that the SMB integration actually works.

To stand up a local test server: install samba, add a share + user, e.g.:
    [testshare]
    path = /srv/smbtest
    writable = yes
    valid users = smbtestuser
and `smbpasswd -a smbtestuser`, then `smbd -D`.
"""

import os
import socket

import pytest

from app.services.storage_backends import SmbStorageBackend, StorageError, check_smb_connection

SMB_SERVER = os.environ.get("SMB_TEST_SERVER", "127.0.0.1")
SMB_SHARE = os.environ.get("SMB_TEST_SHARE", "testshare")
SMB_USERNAME = os.environ.get("SMB_TEST_USERNAME", "smbtestuser")
SMB_PASSWORD = os.environ.get("SMB_TEST_PASSWORD", "TestPass123!")


def _smb_reachable() -> bool:
    try:
        with socket.create_connection((SMB_SERVER, 445), timeout=1):
            return True
    except OSError:
        return False


pytestmark = pytest.mark.skipif(
    not _smb_reachable(), reason=f"no SMB test server reachable at {SMB_SERVER}:445"
)


def test_connection_check_succeeds_with_valid_credentials():
    check_smb_connection(SMB_SERVER, SMB_SHARE, "pytest-probe", SMB_USERNAME, SMB_PASSWORD)


def test_connection_check_fails_with_bad_password():
    with pytest.raises(StorageError, match="Could not connect"):
        check_smb_connection(SMB_SERVER, SMB_SHARE, "", SMB_USERNAME, "definitely-wrong", timeout=8)


def test_connection_check_fails_for_missing_share():
    with pytest.raises(StorageError, match="Timed out|Could not connect"):
        check_smb_connection(SMB_SERVER, "no-such-share-exists", "", SMB_USERNAME, SMB_PASSWORD, timeout=8)


def test_write_read_delete_roundtrip():
    backend = SmbStorageBackend(SMB_SERVER, SMB_SHARE, "pytest-roundtrip", SMB_USERNAME, SMB_PASSWORD)
    ciphertext = b"pretend this is AES-GCM ciphertext, not real plaintext"

    backend.write("doc1.enc", ciphertext)
    assert backend.read("doc1.enc") == ciphertext

    backend.delete("doc1.enc")
    with pytest.raises(StorageError):
        backend.read("doc1.enc")


def test_delete_of_already_missing_file_does_not_raise():
    backend = SmbStorageBackend(SMB_SERVER, SMB_SHARE, "pytest-roundtrip", SMB_USERNAME, SMB_PASSWORD)
    backend.delete("never-existed.enc")  # should be a no-op, not an error


def test_wrong_password_raises_on_write():
    backend = SmbStorageBackend(SMB_SERVER, SMB_SHARE, "pytest-badauth", SMB_USERNAME, "wrong-password")
    with pytest.raises(StorageError):
        backend.write("doc.enc", b"data")
