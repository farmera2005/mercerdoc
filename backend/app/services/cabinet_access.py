"""Cabinet-level access control.

A Cabinet is visible to admins (always, implicitly) and to any user an admin
has explicitly granted access to (a CabinetAccess row). This is a separate
dimension from role (admin/editor/viewer): role governs *what* a user can do
once inside a cabinet they can see; this governs *which cabinets* they can
see at all.

A cabinet (or anything inside it) that a user can't access returns 404, not
403 -- same as a genuinely nonexistent resource, so its existence isn't
leaked to users without access to it.
"""

import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.cabinet import Cabinet, CabinetAccess
from app.models.document import Document
from app.models.file import CabinetFile
from app.models.section import Section
from app.models.user import Role, User

NOT_FOUND = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cabinet not found")


def accessible_cabinet_ids(db: Session, user: User) -> set[uuid.UUID] | None:
    """None means "every cabinet" (admin). Otherwise the set of cabinet ids
    the user has been explicitly granted access to."""
    if user.role == Role.admin:
        return None
    rows = db.scalars(select(CabinetAccess.cabinet_id).where(CabinetAccess.user_id == user.id)).all()
    return set(rows)


def has_cabinet_access(db: Session, user: User, cabinet_id: uuid.UUID) -> bool:
    ids = accessible_cabinet_ids(db, user)
    return ids is None or cabinet_id in ids


def get_cabinet_or_404(db: Session, user: User, cabinet_id: uuid.UUID) -> Cabinet:
    cabinet = db.get(Cabinet, cabinet_id)
    if not cabinet or not has_cabinet_access(db, user, cabinet_id):
        raise NOT_FOUND
    return cabinet


def ensure_file_access(db: Session, user: User, cabinet_file: CabinetFile) -> None:
    if not has_cabinet_access(db, user, cabinet_file.cabinet_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")


def ensure_section_access(db: Session, user: User, section: Section) -> None:
    if not has_cabinet_access(db, user, section.cabinet_file.cabinet_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Section not found")


def ensure_document_access(db: Session, user: User, document: Document) -> None:
    if not has_cabinet_access(db, user, document.section.cabinet_file.cabinet_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
