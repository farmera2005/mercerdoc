from fastapi import APIRouter, Depends, HTTPException, status

from app.core.encryption import encrypt_with_master_key
from app.core.security import require_admin
from app.models.user import User
from app.schemas.update import ApplyUpdateRequest
from app.services import update_control
from app.services.version import get_current_version

router = APIRouter(prefix="/api/update", tags=["update"])


@router.get("/status")
def get_update_status(_admin: User = Depends(require_admin)):
    return update_control.read_status()


@router.post("/apply", status_code=status.HTTP_202_ACCEPTED)
def apply_update(payload: ApplyUpdateRequest, admin: User = Depends(require_admin)):
    """Queues an update for the host-side update-daemon.sh to pick up. Does
    not perform the git pull / rebuild / restart itself -- see
    app.services.update_control and update-daemon.sh for why that work has
    to happen outside the container being replaced."""
    current = update_control.read_status()
    if current.get("status") not in update_control.ACCEPTING_STATES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"An update is already in progress (status: {current.get('status')}).",
        )

    ciphertext, nonce = encrypt_with_master_key(payload.backup_password)
    update_control.write_trigger(requested_by=str(admin.id), encrypted_password=ciphertext, password_nonce=nonce)
    return update_control.write_status(
        "queued", requested_by=str(admin.id), current_version=get_current_version()
    )
