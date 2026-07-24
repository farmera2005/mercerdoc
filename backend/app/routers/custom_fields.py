import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import require_admin, require_viewer
from app.database import get_db
from app.models.cabinet import Cabinet
from app.models.custom_field import CustomField
from app.models.user import User
from app.schemas.custom_field import CustomFieldCreate, CustomFieldOut, CustomFieldUpdate
from app.services import cabinet_access
from app.services.custom_fields import CustomFieldError, clean_options

router = APIRouter(prefix="/api/cabinets/{cabinet_id}/custom-fields", tags=["custom-fields"])


@router.get("", response_model=list[CustomFieldOut])
def list_custom_fields(
    cabinet_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(require_viewer)
):
    cabinet_access.get_cabinet_or_404(db, user, cabinet_id)
    return db.scalars(
        select(CustomField).where(CustomField.cabinet_id == cabinet_id).order_by(CustomField.position)
    ).all()


@router.post("", response_model=CustomFieldOut, status_code=status.HTTP_201_CREATED)
def create_custom_field(
    cabinet_id: uuid.UUID,
    payload: CustomFieldCreate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    if not db.get(Cabinet, cabinet_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cabinet not found")

    try:
        options = clean_options(payload.field_type, payload.options)
    except CustomFieldError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    field = CustomField(
        cabinet_id=cabinet_id,
        label=payload.label,
        field_type=payload.field_type,
        options=options,
        position=payload.position,
    )
    db.add(field)
    db.commit()
    db.refresh(field)
    return field


@router.patch("/{field_id}", response_model=CustomFieldOut)
def update_custom_field(
    cabinet_id: uuid.UUID,
    field_id: uuid.UUID,
    payload: CustomFieldUpdate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    field = db.scalar(select(CustomField).where(CustomField.id == field_id, CustomField.cabinet_id == cabinet_id))
    if not field:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Custom field not found")

    if payload.label is not None:
        field.label = payload.label
    if payload.position is not None:
        field.position = payload.position

    new_type = payload.field_type if payload.field_type is not None else field.field_type
    if payload.field_type is not None or payload.options is not None:
        new_options = payload.options if payload.options is not None else field.options
        try:
            options = clean_options(new_type, new_options)
        except CustomFieldError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        field.field_type = new_type
        field.options = options

    db.commit()
    db.refresh(field)
    return field


@router.delete("/{field_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_custom_field(
    cabinet_id: uuid.UUID,
    field_id: uuid.UUID,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    field = db.scalar(select(CustomField).where(CustomField.id == field_id, CustomField.cabinet_id == cabinet_id))
    if not field:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Custom field not found")
    db.delete(field)
    db.commit()
