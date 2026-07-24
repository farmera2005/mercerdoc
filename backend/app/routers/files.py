import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.security import require_admin, require_editor, require_viewer
from app.database import get_db
from app.models.file import CabinetFile
from app.models.file_template import FileTemplate
from app.models.section import Section
from app.models.user import User
from app.schemas.file import CabinetFileCreate, CabinetFileDetail, CabinetFileOut, CabinetFileUpdate
from app.services import cabinet_access, storage, storage_backends
from app.services.custom_fields import CustomFieldError, validate_values
from app.services.storage_backends import StorageError

# Nested under a cabinet: listing/creating files always happens in the context
# of one cabinet the caller has access to.
router = APIRouter(prefix="/api/cabinets/{cabinet_id}/files", tags=["files"])

# Flat lookup by file id alone, for callers (FileDetail, SectionDetail's
# breadcrumb, etc.) that don't already know which cabinet a file lives in --
# mirrors the section_lookup_router pattern in sections.py.
file_lookup_router = APIRouter(prefix="/api/files", tags=["files"])


@router.get("", response_model=list[CabinetFileOut])
def list_files(
    cabinet_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(require_viewer)
):
    cabinet_access.get_cabinet_or_404(db, user, cabinet_id)
    return db.scalars(
        select(CabinetFile).where(CabinetFile.cabinet_id == cabinet_id).order_by(CabinetFile.updated_at.desc())
    ).all()


@router.post("", response_model=CabinetFileOut, status_code=status.HTTP_201_CREATED)
def create_file(
    cabinet_id: uuid.UUID,
    payload: CabinetFileCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_editor),
):
    cabinet_access.get_cabinet_or_404(db, user, cabinet_id)

    section_titles: list[str] = []
    if payload.template_id:
        template = db.get(FileTemplate, payload.template_id)
        if not template:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found")
        section_titles = template.section_titles

    try:
        validate_values(db, cabinet_id, payload.custom_field_values)
    except CustomFieldError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    cabinet_file = CabinetFile(
        cabinet_id=cabinet_id,
        title=payload.title,
        description=payload.description,
        tags=payload.tags,
        custom_field_values=payload.custom_field_values,
        created_by=user.id,
    )
    db.add(cabinet_file)
    db.flush()  # assign cabinet_file.id before creating dependent sections

    for position, title in enumerate(section_titles):
        db.add(Section(file_id=cabinet_file.id, title=title, position=position))

    db.commit()
    db.refresh(cabinet_file)
    return cabinet_file


@file_lookup_router.get("/{file_id}", response_model=CabinetFileDetail)
def get_file(file_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(require_viewer)):
    cabinet_file = db.scalar(
        select(CabinetFile).where(CabinetFile.id == file_id).options(selectinload(CabinetFile.sections))
    )
    if not cabinet_file:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
    cabinet_access.ensure_file_access(db, user, cabinet_file)
    return cabinet_file


@file_lookup_router.patch("/{file_id}", response_model=CabinetFileOut)
def update_file(
    file_id: uuid.UUID,
    payload: CabinetFileUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_editor),
):
    cabinet_file = db.get(CabinetFile, file_id)
    if not cabinet_file:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
    cabinet_access.ensure_file_access(db, user, cabinet_file)
    if payload.custom_field_values is not None:
        try:
            validate_values(db, cabinet_file.cabinet_id, payload.custom_field_values)
        except CustomFieldError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    if payload.title is not None:
        cabinet_file.title = payload.title
    if payload.description is not None:
        cabinet_file.description = payload.description
    if payload.tags is not None:
        cabinet_file.tags = payload.tags
    if payload.custom_field_values is not None:
        cabinet_file.custom_field_values = payload.custom_field_values
    db.commit()
    db.refresh(cabinet_file)
    return cabinet_file


@file_lookup_router.delete("/{file_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_file(file_id: uuid.UUID, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    cabinet_file = db.scalar(
        select(CabinetFile).where(CabinetFile.id == file_id).options(selectinload(CabinetFile.sections))
    )
    if not cabinet_file:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
    cabinet_access.ensure_file_access(db, admin, cabinet_file)
    for section in cabinet_file.sections:
        for document in section.documents:
            try:
                backend = storage_backends.get_backend_for_document(document)
                storage.delete_file(backend, document.storage_path)
            except StorageError:
                pass  # best-effort cleanup; don't block deletion over unreachable storage
    db.delete(cabinet_file)
    db.commit()
