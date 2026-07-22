import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, UploadFile, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import require_admin, require_editor, require_viewer
from app.database import get_db
from app.models.document import Document
from app.models.section import Section
from app.models.user import User
from app.schemas.document import DocumentDetail, DocumentOut
from app.services import cabinet_access, storage, storage_backends
from app.services.ai_scan import process_document_scan
from app.services.decrypt import decrypt_document_text_fields
from app.services.storage_backends import StorageError

router = APIRouter(prefix="/api/sections/{section_id}/documents", tags=["documents"])

MAX_UPLOAD_BYTES = 50 * 1024 * 1024  # 50 MB


def _get_section_with_access(db: Session, user: User, section_id: uuid.UUID) -> Section:
    section = db.get(Section, section_id)
    if not section:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Section not found")
    cabinet_access.ensure_section_access(db, user, section)
    return section


def _get_document_with_access(
    db: Session, user: User, section_id: uuid.UUID, document_id: uuid.UUID
) -> Document:
    document = db.scalar(
        select(Document).where(Document.id == document_id, Document.section_id == section_id)
    )
    if not document:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    cabinet_access.ensure_document_access(db, user, document)
    return document


@router.get("", response_model=list[DocumentOut])
def list_documents(
    section_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(require_viewer)
):
    _get_section_with_access(db, user, section_id)
    return db.scalars(
        select(Document).where(Document.section_id == section_id).order_by(Document.uploaded_at)
    ).all()


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    section_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    file: UploadFile,
    db: Session = Depends(get_db),
    user: User = Depends(require_editor),
):
    section = _get_section_with_access(db, user, section_id)

    contents = await file.read()
    if len(contents) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds the {MAX_UPLOAD_BYTES // (1024 * 1024)}MB upload limit",
        )
    if not contents:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty")

    try:
        backend = storage_backends.get_backend_for_cabinet_file(section.cabinet_file)
        encrypted = storage.save_encrypted_file(backend, contents)
    except StorageError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    document = Document(
        section_id=section_id,
        original_filename=file.filename or "untitled",
        mime_type=file.content_type or "application/octet-stream",
        size_bytes=len(contents),
        storage_path=encrypted["storage_path"],
        file_nonce=encrypted["file_nonce"],
        encrypted_data_key=encrypted["encrypted_data_key"],
        data_key_nonce=encrypted["data_key_nonce"],
        uploaded_by=user.id,
    )
    db.add(document)
    db.commit()
    db.refresh(document)

    background_tasks.add_task(process_document_scan, document.id)

    return document


@router.get("/{document_id}", response_model=DocumentDetail)
def get_document(
    section_id: uuid.UUID,
    document_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(require_viewer),
):
    document = _get_document_with_access(db, user, section_id, document_id)

    extracted_text, ai_summary = decrypt_document_text_fields(document)
    detail = DocumentDetail.model_validate(document)
    detail.extracted_text = extracted_text
    if ai_summary:
        detail.ai_summary = ai_summary.summary
        detail.document_type = ai_summary.document_type
        detail.key_entities = ai_summary.key_entities
    return detail


@router.get("/{document_id}/download")
def download_document(
    section_id: uuid.UUID,
    document_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(require_viewer),
):
    document = _get_document_with_access(db, user, section_id, document_id)

    try:
        backend = storage_backends.get_backend_for_document(document)
        data_key = storage.unwrap_document_data_key(document.encrypted_data_key, document.data_key_nonce)
        plaintext = storage.load_decrypted_file(backend, document.storage_path, document.file_nonce, data_key)
    except StorageError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    return Response(
        content=plaintext,
        media_type=document.mime_type,
        headers={"Content-Disposition": f'attachment; filename="{document.original_filename}"'},
    )


@router.post("/{document_id}/rescan", response_model=DocumentOut)
def rescan_document(
    section_id: uuid.UUID,
    document_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    user: User = Depends(require_editor),
):
    document = _get_document_with_access(db, user, section_id, document_id)
    document.scan_status = "pending"
    document.scan_error = None
    db.commit()
    db.refresh(document)
    background_tasks.add_task(process_document_scan, document.id)
    return document


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    section_id: uuid.UUID,
    document_id: uuid.UUID,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    document = _get_document_with_access(db, admin, section_id, document_id)
    try:
        backend = storage_backends.get_backend_for_document(document)
        storage.delete_file(backend, document.storage_path)
    except StorageError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    db.delete(document)
    db.commit()
