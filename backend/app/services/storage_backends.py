"""Pluggable storage backends: where a cabinet's encrypted document blobs
physically live. Each cabinet picks one at creation time and it never
changes afterward (switching backends would mean migrating every existing
document, which this app doesn't attempt).

Backends only ever see already-encrypted ciphertext bytes -- envelope
encryption happens one layer up, in app.services.storage. A backend's job is
just "write these bytes somewhere and be able to read/delete them later,"
whether that's local disk or a network SMB/CIFS share the app connects to
directly with the credentials stored on the cabinet.
"""

import abc
import errno
import os
import subprocess
import sys
from pathlib import Path

from app.config import get_settings
from app.core.encryption import decrypt_with_master_key
from app.models.cabinet import Cabinet, StorageType
from app.models.document import Document
from app.models.file import CabinetFile

SMB_IO_TIMEOUT_SECONDS = 30
SMB_TEST_TIMEOUT_SECONDS = 10


class StorageError(RuntimeError):
    """Raised for any storage backend failure: connection, auth, I/O."""


class StorageBackend(abc.ABC):
    @abc.abstractmethod
    def write(self, relative_path: str, data: bytes) -> None: ...

    @abc.abstractmethod
    def read(self, relative_path: str) -> bytes: ...

    @abc.abstractmethod
    def delete(self, relative_path: str) -> None: ...


class LocalStorageBackend(StorageBackend):
    def __init__(self, root: Path):
        self.root = root

    def write(self, relative_path: str, data: bytes) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / relative_path).write_bytes(data)

    def read(self, relative_path: str) -> bytes:
        try:
            return (self.root / relative_path).read_bytes()
        except FileNotFoundError as exc:
            raise StorageError(f"Document blob not found at {self.root / relative_path}") from exc

    def delete(self, relative_path: str) -> None:
        (self.root / relative_path).unlink(missing_ok=True)


class SmbStorageBackend(StorageBackend):
    """One instance per cabinet, each with its own private smbclient
    connection cache (see _connection_cache below). This matters: smbclient
    caches sessions per-server and, once a session exists, silently reuses it
    for later calls to that same server *regardless of what username/password
    is passed in* -- verified empirically, not documented behavior to take on
    faith. Without a private cache, two cabinets pointing at the same SMB
    server (a plausible setup -- e.g. two shares on one file server) could
    silently operate under whichever cabinet's credentials connected first.
    A fresh, never-shared dict per instance makes that cross-contamination
    impossible instead of merely unlikely."""

    def __init__(
        self,
        server: str,
        share: str,
        base_path: str | None,
        username: str,
        password: str,
        domain: str | None = None,
    ):
        self.server = server
        self.share = share
        self.base_path = (base_path or "").strip("\\/")
        self.username = username
        self.password = password
        self.domain = domain or None
        self._connection_cache: dict = {}

    def _full_path(self, relative_path: str) -> str:
        parts = [p for p in (self.base_path, relative_path) if p]
        suffix = "\\".join(parts)
        root = f"\\\\{self.server}\\{self.share}"
        return f"{root}\\{suffix}" if suffix else root

    def _kwargs(self) -> dict:
        kwargs = {
            "username": self.username,
            "password": self.password,
            "connection_timeout": SMB_IO_TIMEOUT_SECONDS,
            "connection_cache": self._connection_cache,
        }
        if self.domain:
            kwargs["domain"] = self.domain
        return kwargs

    def write(self, relative_path: str, data: bytes) -> None:
        import smbclient

        full_path = self._full_path(relative_path)
        directory = full_path.rsplit("\\", 1)[0]
        try:
            smbclient.makedirs(directory, exist_ok=True, **self._kwargs())
            with smbclient.open_file(full_path, mode="wb", **self._kwargs()) as f:
                f.write(data)
        except Exception as exc:
            raise StorageError(f"Failed writing to \\\\{self.server}\\{self.share}: {exc}") from exc

    def read(self, relative_path: str) -> bytes:
        import smbclient

        full_path = self._full_path(relative_path)
        try:
            with smbclient.open_file(full_path, mode="rb", **self._kwargs()) as f:
                return f.read()
        except Exception as exc:
            raise StorageError(f"Failed reading from \\\\{self.server}\\{self.share}: {exc}") from exc

    def delete(self, relative_path: str) -> None:
        import smbclient

        full_path = self._full_path(relative_path)
        try:
            smbclient.remove(full_path, **self._kwargs())
        except OSError as exc:
            if exc.errno != errno.ENOENT:
                raise StorageError(f"Failed deleting from \\\\{self.server}\\{self.share}: {exc}") from exc
        except Exception as exc:
            raise StorageError(f"Failed deleting from \\\\{self.server}\\{self.share}: {exc}") from exc


def _decrypt_smb_password(cabinet: Cabinet) -> str:
    if not cabinet.encrypted_smb_password or not cabinet.smb_password_nonce:
        raise StorageError(f"Cabinet {cabinet.id} is missing its stored SMB password.")
    return decrypt_with_master_key(cabinet.encrypted_smb_password, cabinet.smb_password_nonce)


def get_backend_for_cabinet(cabinet: Cabinet) -> StorageBackend:
    if cabinet.storage_type == StorageType.local:
        root = Path(get_settings().storage_root) / "cabinets" / str(cabinet.id)
        return LocalStorageBackend(root)
    if cabinet.storage_type == StorageType.smb:
        return SmbStorageBackend(
            server=cabinet.smb_server,
            share=cabinet.smb_share,
            base_path=cabinet.smb_path,
            username=cabinet.smb_username,
            password=_decrypt_smb_password(cabinet),
            domain=cabinet.smb_domain,
        )
    raise StorageError(f"Unknown storage_type: {cabinet.storage_type}")


def get_backend_for_cabinet_file(cabinet_file: CabinetFile) -> StorageBackend:
    return get_backend_for_cabinet(cabinet_file.cabinet)


def get_backend_for_document(document: Document) -> StorageBackend:
    return get_backend_for_cabinet(document.section.cabinet_file.cabinet)


# --- SMB connectivity test, used when a cabinet is created ---
#
# Runs in a subprocess with a hard wall-clock timeout: some SMB failure modes
# (e.g. a nonexistent share name against a reachable host) can hang the
# underlying client library well past any connection_timeout kwarg passed to
# it, which would otherwise stall the request indefinitely. A subprocess can
# be forcibly killed on timeout; an in-process call cannot.
_SMB_PROBE_SCRIPT = """
import os, sys
import smbclient
server, share, base_path = sys.argv[1], sys.argv[2], sys.argv[3]
username = os.environ["SMB_PROBE_USERNAME"]
password = os.environ["SMB_PROBE_PASSWORD"]
domain = os.environ.get("SMB_PROBE_DOMAIN") or None
root = "\\\\\\\\" + server + "\\\\" + share
target = root + "\\\\" + base_path if base_path else root
kwargs = {"username": username, "password": password, "connection_timeout": 8}
if domain:
    kwargs["domain"] = domain
smbclient.makedirs(target, exist_ok=True, **kwargs)
"""


def check_smb_connection(
    server: str,
    share: str,
    base_path: str | None,
    username: str,
    password: str,
    domain: str | None = None,
    timeout: int = SMB_TEST_TIMEOUT_SECONDS,
) -> None:
    """Raises StorageError with a clear message if the share isn't reachable,
    the credentials are rejected, or the connection attempt doesn't resolve
    within `timeout` seconds. Also creates base_path on the share if needed,
    so a freshly created cabinet has somewhere to write immediately."""
    env = dict(os.environ)
    env["SMB_PROBE_USERNAME"] = username
    env["SMB_PROBE_PASSWORD"] = password
    if domain:
        env["SMB_PROBE_DOMAIN"] = domain

    try:
        result = subprocess.run(
            [sys.executable, "-c", _SMB_PROBE_SCRIPT, server, share, base_path or ""],
            env=env,
            timeout=timeout,
            capture_output=True,
            text=True,
        )
    except subprocess.TimeoutExpired as exc:
        raise StorageError(
            f"Timed out connecting to \\\\{server}\\{share} after {timeout}s. "
            "Check the server address/share name and that it's reachable from this container."
        ) from exc

    if result.returncode != 0:
        message = result.stderr.strip().splitlines()[-1] if result.stderr.strip() else "unknown error"
        raise StorageError(f"Could not connect to \\\\{server}\\{share}: {message}")
