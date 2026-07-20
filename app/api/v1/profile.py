from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_db
from app.core.timeutils import as_utc
from app.db.models import User
from app.schemas.profile import ProfileUpdate
from app.services import profile_service

router = APIRouter(prefix="/profile", tags=["profile"])


def _row(p) -> dict:
    data = {field: getattr(p, field) for field in profile_service.PROFILE_FIELDS}
    data["updated_at"] = as_utc(p.updated_at).isoformat() if p.updated_at else None
    return data


@router.get("")
def get_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = profile_service.get_or_create(db, user.id)
    db.commit()
    return _row(profile)


@router.put("")
def update_profile(body: ProfileUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = profile_service.get_or_create(db, user.id)
    profile_service.apply_update(db, profile, body.model_dump())
    db.commit()
    db.refresh(profile)
    return _row(profile)
