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
from app.schemas.file import CabinetFileCreate, CabinetFileDetail, CabinetFileOut
from app.services import storage

router = APIRouter(prefix="/api/files", tags=["files"])


@router.get("", response_model=list[CabinetFileOut])
def list_files(db: Session = Depends(get_db), _user: User = Depends(require_viewer)):
    return db.scalars(select(CabinetFile).order_by(CabinetFile.updated_at.desc())).all()


@router.post("", response_model=CabinetFileOut, status_code=status.HTTP_201_CREATED)
def create_file(
    payload: CabinetFileCreate, db: Session = Depends(get_db), user: User = Depends(require_editor)
):
    section_titles: list[str] = []
    if payload.template_id:
        template = db.get(FileTemplate, payload.template_id)
        if not template:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found")
        section_titles = template.section_titles

    cabinet_file = CabinetFile(
        title=payload.title,
        description=payload.description,
        tags=payload.tags,
        created_by=user.id,
    )
    db.add(cabinet_file)
    db.flush()  # assign cabinet_file.id before creating dependent sections

    for position, title in enumerate(section_titles):
        db.add(Section(file_id=cabinet_file.id, title=title, position=position))

    db.commit()
    db.refresh(cabinet_file)
    return cabinet_file


@router.get("/{file_id}", response_model=CabinetFileDetail)
def get_file(file_id: uuid.UUID, db: Session = Depends(get_db), _user: User = Depends(require_viewer)):
    cabinet_file = db.scalar(
        select(CabinetFile).where(CabinetFile.id == file_id).options(selectinload(CabinetFile.sections))
    )
    if not cabinet_file:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
    return cabinet_file


@router.delete("/{file_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_file(file_id: uuid.UUID, db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    cabinet_file = db.scalar(
        select(CabinetFile).where(CabinetFile.id == file_id).options(selectinload(CabinetFile.sections))
    )
    if not cabinet_file:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
    for section in cabinet_file.sections:
        for document in section.documents:
            storage.delete_file(document.storage_path)
    db.delete(cabinet_file)
    db.commit()
