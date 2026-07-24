from fastapi import APIRouter, Depends

from app.core.security import require_admin
from app.models.user import User
from app.schemas.version import UpdateCheckOut, VersionOut
from app.services import version as version_service

router = APIRouter(prefix="/api/version", tags=["version"])


@router.get("", response_model=VersionOut)
def get_version(_admin: User = Depends(require_admin)):
    return VersionOut(version=version_service.get_current_version())


@router.get("/check", response_model=UpdateCheckOut)
def check_for_update(_admin: User = Depends(require_admin)):
    current = version_service.get_current_version()
    result = version_service.check_latest_release()
    return UpdateCheckOut(
        current=current,
        checked=result["checked"],
        latest=result["latest"],
        update_available=version_service.update_available(current, result["latest"]),
        url=result["url"],
        reason=result["reason"],
    )
