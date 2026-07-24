"""Maintenance CLI, run inside the backend container (e.g. by update.sh) for
tasks that need direct DB/storage access without going through an admin HTTP
session. Invoke as: python -m app.cli <command> [options]
"""

import argparse
import sys
from pathlib import Path

from app.database import SessionLocal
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


def main() -> int:
    parser = argparse.ArgumentParser(description="Mercer Filing Cabinet maintenance CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    export_parser = subparsers.add_parser("export-backup", help="Export a full encrypted backup ZIP")
    export_parser.add_argument("--password", required=True, help="Passphrase to encrypt the backup ZIP with")
    export_parser.add_argument("--output", required=True, help="Path to write the backup ZIP to")

    args = parser.parse_args()
    if args.command == "export-backup":
        return _export_backup(args.password, args.output)
    return 1


if __name__ == "__main__":
    sys.exit(main())
