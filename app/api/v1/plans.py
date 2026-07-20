from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_db
from app.db.models import PlanUpgradeRequest, Subscription, SubscriptionPlan, User
from app.schemas.plans import PlanUpgradeRequestCreate
from app.services import license_service

router = APIRouter(tags=["plans"])


def _plan_row(plan: SubscriptionPlan, current_plan_id: int | None) -> dict:
    return {
        "id": plan.id,
        "name": plan.name,
        "description": plan.description,
        "max_applications_per_day": plan.max_applications_per_day,
        "max_ai_requests_per_day": plan.max_ai_requests_per_day,
        "max_ai_requests_per_month": plan.max_ai_requests_per_month,
        "features": plan.features or {},
        "is_current": plan.id == current_plan_id,
    }


@router.get("/plans")
def list_plans(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Plans a user can browse and request to upgrade into. "admin_only"
    plans (custom/negotiated deals) are excluded unless it's the plan the
    user already holds, so nothing appears the user couldn't actually pick."""
    sub = license_service.get_subscription(db, user.id)
    current_plan_id = sub.plan_id if sub else None

    plans = db.execute(
        select(SubscriptionPlan).where(SubscriptionPlan.is_active).order_by(SubscriptionPlan.id)
    ).scalars().all()
    visible = [p for p in plans if p.visibility == "public" or p.id == current_plan_id]
    return {"plans": [_plan_row(p, current_plan_id) for p in visible]}


@router.post("/plans/upgrade-request", status_code=201)
def request_upgrade(
    body: PlanUpgradeRequestCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    plan = db.get(SubscriptionPlan, body.plan_id)
    if plan is None or not plan.is_active:
        raise HTTPException(status_code=422, detail={"error": "plan_not_found"})

    sub = license_service.get_subscription(db, user.id)
    if sub is not None and sub.plan_id == body.plan_id:
        raise HTTPException(status_code=422, detail={"error": "already_on_plan"})

    existing = db.execute(
        select(PlanUpgradeRequest).where(
            PlanUpgradeRequest.user_id == user.id,
            PlanUpgradeRequest.status == "pending",
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(status_code=409, detail={"error": "request_already_pending"})

    request = PlanUpgradeRequest(user_id=user.id, requested_plan_id=body.plan_id, note=body.note)
    db.add(request)
    db.commit()
    db.refresh(request)
    return {"id": request.id, "status": request.status, "requested_plan": plan.name}


@router.get("/plans/upgrade-request")
def get_my_upgrade_request(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """The user's most recent upgrade request, if any - lets the client
    show "request pending" instead of the form after a submit."""
    request = db.execute(
        select(PlanUpgradeRequest)
        .where(PlanUpgradeRequest.user_id == user.id)
        .order_by(PlanUpgradeRequest.created_at.desc())
    ).scalars().first()
    if request is None:
        return {"request": None}
    return {
        "request": {
            "id": request.id,
            "status": request.status,
            "requested_plan": request.requested_plan.name,
            "note": request.note,
            "created_at": request.created_at.isoformat(),
        }
    }
