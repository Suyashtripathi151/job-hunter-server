from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.deps import get_db
from app.core.rate_limit import limiter
from app.db.models import Inquiry
from app.schemas.inquiry import InquiryCreate

router = APIRouter(tags=["inquiries"])

INQUIRY_LIMIT = "10/minute"


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else ""


@router.post("/inquiries", status_code=201)
@limiter.limit(INQUIRY_LIMIT)
def create_inquiry(request: Request, body: InquiryCreate, db: Session = Depends(get_db)):
    inquiry = Inquiry(
        name=body.name.strip(),
        email=body.email.strip().lower(),
        phone=body.phone.strip(),
        profession=body.profession,
        platform=body.platform,
        ip=_client_ip(request),
    )
    db.add(inquiry)
    db.commit()
    return {"status": "ok"}
