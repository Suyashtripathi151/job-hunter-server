from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.deps import get_db, require_admin
from app.core.timeutils import as_utc
from app.db.models import Inquiry, User

router = APIRouter(prefix="/inquiries", tags=["admin"])


@router.get("")
def list_inquiries(
    q: str = Query(default="", description="search name/email"),
    profession: str | None = None,
    platform: str | None = None,
    limit: int = Query(default=50, le=500),
    offset: int = 0,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    stmt = select(Inquiry).order_by(Inquiry.ts.desc())
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(or_(func.lower(Inquiry.name).like(like), func.lower(Inquiry.email).like(like)))
    if profession:
        stmt = stmt.where(Inquiry.profession == profession)
    if platform:
        stmt = stmt.where(Inquiry.platform == platform)
    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    rows = db.execute(stmt.limit(limit).offset(offset)).scalars().all()
    return {
        "total": total,
        "inquiries": [
            {
                "id": r.id,
                "ts": as_utc(r.ts).isoformat() if r.ts else None,
                "name": r.name,
                "email": r.email,
                "phone": r.phone,
                "profession": r.profession,
                "platform": r.platform,
                "ip": r.ip,
            }
            for r in rows
        ],
    }
