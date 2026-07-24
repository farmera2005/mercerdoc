"""Maintenance CLI, run inside the backend container (e.g. by update.sh) for
tasks that need direct DB/storage access without going through an admin HTTP
session. Invoke as: python -m app.cli <command> [options]
"""

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

from app.core.encryption import decrypt_with_master_key
from app.database import SessionLocal
from app.services import update_control
from app.services.backup import BackupError, export_backup


def _export_backup(password: str, output: str) -> int:
    db = SessionLocal()
    try:
        export_backup(db, password, Path(output))
    except BackupError as exc:
        print(f"Backup failed: {exc}", file=sys.stderr)
        return 1
    finally:
        db.close()
    print(f"Backup written to {output}")
    return 0


def _run_triggered_update() -> int:
    """Reads and consumes the pending update trigger (written by
    POST /api/update/apply), decrypts the backup password, and runs the
    backup -- the one part of an in-app-triggered update that's safe to do
    inside the container. update-daemon.sh calls this, then takes over for
    the git pull / rebuild / restart, which must happen outside the
    container being replaced."""
    trigger = update_control.read_and_consume_trigger()
    if trigger is None:
        print("No pending update trigger found.", file=sys.stderr)
        return 1

    try:
        ciphertext, nonce = update_control.decode_trigger_password(trigger)
        password = decrypt_with_master_key(ciphertext, nonce)
    except Exception as exc:
        update_control.write_status("failed", error=f"Could not decrypt backup password: {exc}")
        print(f"Could not decrypt backup password: {exc}", file=sys.stderr)
        return 1

    update_control.write_status("backing_up", requested_by=trigger.get("requested_by"))

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    output_path = update_control.backup_output_path(timestamp)

    db = SessionLocal()
    try:
        export_backup(db, password, output_path)
    except BackupError as exc:
        update_control.write_status("failed", error=f"Backup failed: {exc}")
        print(f"Backup failed: {exc}", file=sys.stderr)
        return 1
    finally:
        db.close()

    update_control.write_status("backed_up", backup_container_path=str(output_path))
    print(str(output_path))
    return 0


def _write_update_status(status: str, field_args: list[str]) -> int:
    fields = {}
    for item in field_args:
        key, _, value = item.partition("=")
        fields[key] = value
    update_control.write_status(status, **fields)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Mercer Filing Cabinet maintenance CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    export_parser = subparsers.add_parser("export-backup", help="Export a full encrypted backup ZIP")
    export_parser.add_argument("--password", required=True, help="Passphrase to encrypt the backup ZIP with")
    export_parser.add_argument("--output", required=True, help="Path to write the backup ZIP to")

    subparsers.add_parser(
        "run-triggered-update", help="Consume a pending in-app update trigger and run its backup step"
    )

    status_parser = subparsers.add_parser(
        "write-update-status", help="Write the shared in-app-update status file (used by update-daemon.sh)"
    )
    status_parser.add_argument("status", help="Status value, e.g. updating / success / failed")
    status_parser.add_argument(
        "--field", action="append", default=[], metavar="KEY=VALUE", help="Extra field to include; repeatable"
    )

    args = parser.parse_args()
    if args.command == "export-backup":
        return _export_backup(args.password, args.output)
    if args.command == "run-triggered-update":
        return _run_triggered_update()
    if args.command == "write-update-status":
        return _write_update_status(args.status, args.field)
    return 1


if __name__ == "__main__":
    sys.exit(main())
