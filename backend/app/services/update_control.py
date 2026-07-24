"""Shared file-based protocol for triggering and reporting an in-app update.

The actual git pull / image rebuild / container restart happens on the host,
driven by update-daemon.sh -- a process outside any container, so it's never
a casualty of the very container it's replacing (unlike having the backend
trigger its own replacement, which risks dying mid-sequence and leaving the
stack down with nothing ever finishing the restart). This module only
handles the part that's safe to run inside the container: writing what the
daemon should do, and reporting status back, via two small JSON files on the
shared storage volume that survive the backend container being recreated.
"""

import base64
import json
from datetime import datetime, timezone
from pathlib import Path

from app.config import get_settings

CONTROL_DIR_NAME = ".update-control"
TRIGGER_FILENAME = "trigger.json"
STATUS_FILENAME = "status.json"

# Terminal/idle states: safe to accept a new trigger.
ACCEPTING_STATES = {None, "idle", "success", "failed"}


def _control_dir() -> Path:
    d = Path(get_settings().storage_root) / CONTROL_DIR_NAME
    d.mkdir(parents=True, exist_ok=True)
    return d


def _trigger_path() -> Path:
    return _control_dir() / TRIGGER_FILENAME


def _status_path() -> Path:
    return _control_dir() / STATUS_FILENAME


def backup_output_path(timestamp: str) -> Path:
    return _control_dir() / f"backup-{timestamp}.zip"


def read_status() -> dict:
    try:
        return json.loads(_status_path().read_text())
    except FileNotFoundError:
        return {"status": "idle"}


def write_status(status: str, **fields) -> dict:
    data = {"status": status, "updated_at": datetime.now(timezone.utc).isoformat(), **fields}
    _status_path().write_text(json.dumps(data))
    return data


def write_trigger(requested_by: str, encrypted_password: bytes, password_nonce: bytes) -> None:
    data = {
        "requested_at": datetime.now(timezone.utc).isoformat(),
        "requested_by": requested_by,
        "encrypted_password_b64": base64.b64encode(encrypted_password).decode(),
        "password_nonce_b64": base64.b64encode(password_nonce).decode(),
    }
    _trigger_path().write_text(json.dumps(data))


def read_and_consume_trigger() -> dict | None:
    """Reads the trigger file and deletes it immediately, before any slow
    work happens -- so a retried or overlapping daemon tick can never
    process the same trigger twice."""
    path = _trigger_path()
    try:
        data = json.loads(path.read_text())
    except FileNotFoundError:
        return None
    path.unlink(missing_ok=True)
    return data


def decode_trigger_password(trigger: dict) -> tuple[bytes, bytes]:
    return (
        base64.b64decode(trigger["encrypted_password_b64"]),
        base64.b64decode(trigger["password_nonce_b64"]),
    )
