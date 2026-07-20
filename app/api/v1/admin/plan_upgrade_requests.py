from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_db, require_admin
from app.core.timeutils import utcnow
from app.db.models import PlanUpgradeRequest, SubscriptionPlan, User
from app.schemas.admin import UpgradeRequestReview
from app.services import audit_service, license_service

router = APIRouter(prefix="/upgrade-requests", tags=["admin"])


def _request_row(request: PlanUpgradeRequest) -> dict:
    return {
        "id": request.id,
        "user_id": request.user_id,
        "user_email": request.user.email,
        "requested_plan_id": request.requested_plan_id,
        "requested_plan": request.requested_plan.name,
        "note": request.note,
        "status": request.status,
        "created_at": request.created_at.isoformat(),
        "reviewed_at": request.reviewed_at.isoformat() if request.reviewed_at else None,
    }


@router.get("")
def list_upgrade_requests(
    status: str | None = None,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    query = select(PlanUpgradeRequest).order_by(PlanUpgradeRequest.created_at.desc())
    if status:
        query = query.where(PlanUpgradeRequest.status == status)
    requests = db.execute(query).scalars().all()
    return {"requests": [_request_row(r) for r in requests]}


def _get_pending(db: Session, request_id: int) -> PlanUpgradeRequest:
    request = db.get(PlanUpgradeRequest, request_id)
    if request is None:
        raise HTTPException(status_code=404, detail={"error": "request_not_found"})
    if request.status != "pending":
        raise HTTPException(status_code=409, detail={"error": "request_already_reviewed"})
    return request


@router.post("/{request_id}/approve")
def approve_upgrade_request(
    request_id: int,
    body: UpgradeRequestReview,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    request = _get_pending(db, request_id)
    if db.get(SubscriptionPlan, request.requested_plan_id) is None:
        raise HTTPException(status_code=422, detail={"error": "plan_not_found"})

    sub = license_service.get_subscription(db, request.user_id)
    if sub is None:
        raise HTTPException(status_code=422, detail={"error": "no_subscription"})
    sub.plan_id = request.requested_plan_id

    request.status = "approved"
    request.reviewed_at = utcnow()
    request.reviewed_by = admin.id
    if body.note:
        request.note = body.note

    audit_service.record(
        db, admin.id, "upgrade_request.approve", "user", request.user_id,
        {"request_id": request.id, "plan_id": request.requested_plan_id},
    )
    db.commit()
    return _request_row(request)


@router.post("/{request_id}/reject")
def reject_upgrade_request(
    request_id: int,
    body: UpgradeRequestReview,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    request = _get_pending(db, request_id)
    request.status = "rejected"
    request.reviewed_at = utcnow()
    request.reviewed_by = admin.id
    if body.note:
        request.note = body.note

    audit_service.record(
        db, admin.id, "upgrade_request.reject", "user", request.user_id,
        {"request_id": request.id, "plan_id": request.requested_plan_id},
    )
    db.commit()
    return _request_row(request)
