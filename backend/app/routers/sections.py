import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import require_admin, require_editor, require_viewer
from app.database import get_db
from app.models.file import CabinetFile
from app.models.section import Section
from app.models.user import User
from app.schemas.section import SectionCreate, SectionOut
from app.services import storage

router = APIRouter(prefix="/api/files/{file_id}/sections", tags=["sections"])

# Standalone lookup by section id alone, for callers that don't already know the parent file id
# (e.g. the frontend's section detail page, linked to directly as /sections/{section_id}).
section_lookup_router = APIRouter(prefix="/api/sections", tags=["sections"])


def _get_file_or_404(db: Session, file_id: uuid.UUID) -> CabinetFile:
    cabinet_file = db.get(CabinetFile, file_id)
    if not cabinet_file:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
    return cabinet_file


@router.get("", response_model=list[SectionOut])
def list_sections(
    file_id: uuid.UUID, db: Session = Depends(get_db), _user: User = Depends(require_viewer)
):
    _get_file_or_404(db, file_id)
    return db.scalars(select(Section).where(Section.file_id == file_id).order_by(Section.position)).all()


@router.post("", response_model=SectionOut, status_code=status.HTTP_201_CREATED)
def create_section(
    file_id: uuid.UUID,
    payload: SectionCreate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_editor),
):
    _get_file_or_404(db, file_id)
    section = Section(file_id=file_id, title=payload.title, position=payload.position)
    db.add(section)
    db.commit()
    db.refresh(section)
    return section


@router.delete("/{section_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_section(
    file_id: uuid.UUID,
    section_id: uuid.UUID,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    section = db.scalar(select(Section).where(Section.id == section_id, Section.file_id == file_id))
    if not section:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Section not found")
    for document in section.documents:
        storage.delete_file(document.storage_path)
    db.delete(section)
    db.commit()


@section_lookup_router.get("/{section_id}", response_model=SectionOut)
def get_section(section_id: uuid.UUID, db: Session = Depends(get_db), _user: User = Depends(require_viewer)):
    section = db.get(Section, section_id)
    if not section:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Section not found")
    return section
