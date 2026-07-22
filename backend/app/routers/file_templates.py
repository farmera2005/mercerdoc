import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import require_admin, require_editor
from app.database import get_db
from app.models.file_template import FileTemplate
from app.models.user import User
from app.schemas.file_template import FileTemplateCreate, FileTemplateOut, FileTemplateUpdate

router = APIRouter(prefix="/api/file-templates", tags=["file-templates"])


@router.get("", response_model=list[FileTemplateOut])
def list_file_templates(db: Session = Depends(get_db), _user: User = Depends(require_editor)):
    return db.scalars(select(FileTemplate).order_by(FileTemplate.name)).all()


@router.post("", response_model=FileTemplateOut, status_code=status.HTTP_201_CREATED)
def create_file_template(
    payload: FileTemplateCreate, db: Session = Depends(get_db), user: User = Depends(require_editor)
):
    template = FileTemplate(
        name=payload.name,
        description=payload.description,
        section_titles=payload.section_titles,
        created_by=user.id,
    )
    db.add(template)
    db.commit()
    db.refresh(template)
    return template


@router.patch("/{template_id}", response_model=FileTemplateOut)
def update_file_template(
    template_id: uuid.UUID,
    payload: FileTemplateUpdate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_editor),
):
    template = db.get(FileTemplate, template_id)
    if not template:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found")
    if payload.name is not None:
        template.name = payload.name
    if payload.description is not None:
        template.description = payload.description
    if payload.section_titles is not None:
        template.section_titles = payload.section_titles
    db.commit()
    db.refresh(template)
    return template


@router.delete("/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_file_template(
    template_id: uuid.UUID, db: Session = Depends(get_db), _admin: User = Depends(require_admin)
):
    template = db.get(FileTemplate, template_id)
    if not template:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found")
    db.delete(template)
    db.commit()
