from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import require_admin
from app.database import get_db
from app.models.user import User
from app.schemas.setup import AiConfigOut, AiConfigUpdate, SetupStatus
from app.services import ai_config

router = APIRouter(prefix="/api/setup", tags=["setup"])


def _ai_config_out(db: Session) -> AiConfigOut:
    return AiConfigOut(
        anthropic_configured=ai_config.get_effective_anthropic_key(db) is not None,
        voyage_configured=ai_config.get_effective_voyage_key(db) is not None,
    )


@router.get("/status", response_model=SetupStatus)
def get_setup_status(db: Session = Depends(get_db)):
    """Public: lets the frontend decide whether to show the first-run wizard
    before any account exists to authenticate with."""
    needs_setup = db.scalar(select(User).limit(1)) is None
    ai_status = _ai_config_out(db)
    return SetupStatus(
        needs_setup=needs_setup,
        ai_scan_configured=ai_status.anthropic_configured,
        semantic_search_configured=ai_status.voyage_configured,
    )


@router.get("/ai-config", response_model=AiConfigOut)
def get_ai_config(db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    return _ai_config_out(db)


@router.put("/ai-config", response_model=AiConfigOut)
def update_ai_config(
    payload: AiConfigUpdate, db: Session = Depends(get_db), _admin: User = Depends(require_admin)
):
    if payload.clear_anthropic_key:
        ai_config.set_anthropic_key(db, None)
    elif payload.anthropic_api_key:
        ai_config.set_anthropic_key(db, payload.anthropic_api_key)

    if payload.clear_voyage_key:
        ai_config.set_voyage_key(db, None)
    elif payload.voyage_api_key:
        ai_config.set_voyage_key(db, payload.voyage_api_key)

    return _ai_config_out(db)
