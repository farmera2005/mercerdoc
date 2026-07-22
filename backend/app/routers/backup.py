import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from starlette.background import BackgroundTask

from app.core.encryption import EncryptionNotConfiguredError
from app.core.security import require_admin
from app.database import get_db
from app.models.user import User
from app.schemas.backup import BackupExportRequest, BackupImportSummary
from app.services.backup import IMPORT_CONFIRM_PHRASE, BackupError, export_backup, import_backup

router = APIRouter(prefix="/api/backup", tags=["backup"])


@router.post("/export")
def export(
    payload: BackupExportRequest,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    fd, tmp_name = tempfile.mkstemp(suffix=".zip")
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        export_backup(db, payload.password, tmp_path)
    except (BackupError, EncryptionNotConfiguredError) as exc:
        tmp_path.unlink(missing_ok=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise

    filename = f"mercer-filing-cabinet-backup-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}.zip"
    return FileResponse(
        tmp_path,
        media_type="application/zip",
        filename=filename,
        background=BackgroundTask(tmp_path.unlink, missing_ok=True),
    )


@router.post("/import", response_model=BackupImportSummary)
async def import_(
    file: UploadFile,
    password: str = Form(...),
    confirm: str = Form(...),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    if confirm != IMPORT_CONFIRM_PHRASE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f'Type "{IMPORT_CONFIRM_PHRASE}" exactly to confirm this destructive restore.',
        )

    fd, tmp_name = tempfile.mkstemp(suffix=".zip")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as f:
            while chunk := await file.read(1024 * 1024):
                f.write(chunk)

        try:
            summary = import_backup(db, tmp_path, password)
        except BackupError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        except EncryptionNotConfiguredError as exc:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc
    finally:
        tmp_path.unlink(missing_ok=True)

    return summary
