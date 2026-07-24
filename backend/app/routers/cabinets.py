import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.encryption import encrypt_with_master_key
from app.core.security import require_admin, require_viewer
from app.database import get_db
from app.models.cabinet import Cabinet, CabinetAccess, StorageType
from app.models.user import User
from app.schemas.cabinet import CabinetAccessGrant, CabinetAccessOut, CabinetCreate, CabinetOut, CabinetUpdate
from app.services import cabinet_access, storage, storage_backends
from app.services.storage_backends import StorageError

router = APIRouter(prefix="/api/cabinets", tags=["cabinets"])


@router.get("", response_model=list[CabinetOut])
def list_cabinets(db: Session = Depends(get_db), user: User = Depends(require_viewer)):
    ids = cabinet_access.accessible_cabinet_ids(db, user)
    stmt = select(Cabinet).order_by(Cabinet.name)
    if ids is not None:
        if not ids:
            return []
        stmt = stmt.where(Cabinet.id.in_(ids))
    return db.scalars(stmt).all()


@router.post("", response_model=CabinetOut, status_code=status.HTTP_201_CREATED)
def create_cabinet(
    payload: CabinetCreate, db: Session = Depends(get_db), admin: User = Depends(require_admin)
):
    cabinet = Cabinet(
        name=payload.name,
        description=payload.description,
        storage_type=payload.storage_type,
        created_by=admin.id,
    )

    if payload.storage_type == StorageType.smb:
        try:
            storage_backends.check_smb_connection(
                server=payload.smb_server,
                share=payload.smb_share,
                base_path=payload.smb_path,
                username=payload.smb_username,
                password=payload.smb_password,
                domain=payload.smb_domain,
            )
        except StorageError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

        cabinet.smb_server = payload.smb_server
        cabinet.smb_share = payload.smb_share
        cabinet.smb_path = payload.smb_path
        cabinet.smb_domain = payload.smb_domain
        cabinet.smb_username = payload.smb_username
        ciphertext, nonce = encrypt_with_master_key(payload.smb_password)
        cabinet.encrypted_smb_password = ciphertext
        cabinet.smb_password_nonce = nonce

    db.add(cabinet)
    db.commit()
    db.refresh(cabinet)
    return cabinet


@router.get("/{cabinet_id}", response_model=CabinetOut)
def get_cabinet(cabinet_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(require_viewer)):
    return cabinet_access.get_cabinet_or_404(db, user, cabinet_id)


@router.patch("/{cabinet_id}", response_model=CabinetOut)
def update_cabinet(
    cabinet_id: uuid.UUID,
    payload: CabinetUpdate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    cabinet = db.get(Cabinet, cabinet_id)
    if not cabinet:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cabinet not found")

    smb_fields_provided = any(
        value is not None
        for value in (
            payload.smb_server,
            payload.smb_share,
            payload.smb_path,
            payload.smb_domain,
            payload.smb_username,
            payload.smb_password,
        )
    )
    if smb_fields_provided and cabinet.storage_type != StorageType.smb:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This cabinet uses local storage; network storage settings don't apply to it.",
        )

    if payload.name is not None:
        cabinet.name = payload.name
    if payload.description is not None:
        cabinet.description = payload.description

    if smb_fields_provided:
        server = payload.smb_server if payload.smb_server is not None else cabinet.smb_server
        share = payload.smb_share if payload.smb_share is not None else cabinet.smb_share
        path = payload.smb_path if payload.smb_path is not None else cabinet.smb_path
        domain = payload.smb_domain if payload.smb_domain is not None else cabinet.smb_domain
        username = payload.smb_username if payload.smb_username is not None else cabinet.smb_username
        password = (
            payload.smb_password
            if payload.smb_password is not None
            else storage_backends.decrypt_smb_password(cabinet)
        )

        try:
            storage_backends.check_smb_connection(
                server=server, share=share, base_path=path, username=username, password=password, domain=domain,
            )
        except StorageError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

        cabinet.smb_server = server
        cabinet.smb_share = share
        cabinet.smb_path = path
        cabinet.smb_domain = domain
        cabinet.smb_username = username
        ciphertext, nonce = encrypt_with_master_key(password)
        cabinet.encrypted_smb_password = ciphertext
        cabinet.smb_password_nonce = nonce

    db.commit()
    db.refresh(cabinet)
    return cabinet


@router.delete("/{cabinet_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_cabinet(cabinet_id: uuid.UUID, db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    cabinet = db.get(Cabinet, cabinet_id)
    if not cabinet:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cabinet not found")

    for cabinet_file in cabinet.files:
        for section in cabinet_file.sections:
            for document in section.documents:
                try:
                    backend = storage_backends.get_backend_for_document(document)
                    storage.delete_file(backend, document.storage_path)
                except StorageError:
                    pass  # best-effort cleanup; don't block deletion over unreachable storage

    db.delete(cabinet)
    db.commit()


@router.get("/{cabinet_id}/access", response_model=list[CabinetAccessOut])
def list_cabinet_access(
    cabinet_id: uuid.UUID, db: Session = Depends(get_db), _admin: User = Depends(require_admin)
):
    if not db.get(Cabinet, cabinet_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cabinet not found")
    rows = db.execute(
        select(CabinetAccess, User)
        .join(User, CabinetAccess.user_id == User.id)
        .where(CabinetAccess.cabinet_id == cabinet_id)
        .order_by(User.full_name)
    ).all()
    return [
        CabinetAccessOut(
            user_id=u.id, email=u.email, full_name=u.full_name, role=u.role,
            granted_at=grant.granted_at, granted_by=grant.granted_by,
        )
        for grant, u in rows
    ]


@router.post("/{cabinet_id}/access", response_model=CabinetAccessOut, status_code=status.HTTP_201_CREATED)
def grant_cabinet_access(
    cabinet_id: uuid.UUID,
    payload: CabinetAccessGrant,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    if not db.get(Cabinet, cabinet_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cabinet not found")
    target_user = db.get(User, payload.user_id)
    if not target_user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    existing = db.scalar(
        select(CabinetAccess).where(
            CabinetAccess.cabinet_id == cabinet_id, CabinetAccess.user_id == payload.user_id
        )
    )
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User already has access to this cabinet")

    grant = CabinetAccess(cabinet_id=cabinet_id, user_id=payload.user_id, granted_by=admin.id)
    db.add(grant)
    db.commit()
    db.refresh(grant)
    return CabinetAccessOut(
        user_id=target_user.id, email=target_user.email, full_name=target_user.full_name,
        role=target_user.role, granted_at=grant.granted_at, granted_by=grant.granted_by,
    )


@router.delete("/{cabinet_id}/access/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_cabinet_access(
    cabinet_id: uuid.UUID,
    user_id: uuid.UUID,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    grant = db.scalar(
        select(CabinetAccess).where(CabinetAccess.cabinet_id == cabinet_id, CabinetAccess.user_id == user_id)
    )
    if not grant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Access grant not found")
    db.delete(grant)
    db.commit()
