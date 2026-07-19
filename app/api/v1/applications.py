from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import get_current_user, get_db
from app.core.timeutils import as_utc, quota_today
from app.db.models import ApplicationLog, User
from app.schemas.runs import ApplicationReport
from app.services import license_service, quota_service

router = APIRouter(tags=["applications"])


def _row(a: ApplicationLog) -> dict:
    return {
        "id": a.id,
        "company": a.company,
        "role": a.title,
        "location": a.location,
        "salary": a.salary,
        "job_link": a.job_link,
        "applied_time": as_utc(a.ts).isoformat(),
        "status": a.status,
        "resume_used": a.resume_used,
        "notes": a.notes,
    }


@router.get("/applications")
def list_applications(
    limit: int = Query(default=200, ge=1, le=1000),
    since: str | None = Query(default=None, description="ISO datetime; only applications reported after this"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Server-authoritative applied-job history for the Applied Jobs /
    Dashboard tabs - this is the same data every one of the user's
    devices sees, unlike the client's local applied_jobs table (which
    only exists for offline dedupe during a run)."""
    stmt = select(ApplicationLog).where(ApplicationLog.user_id == user.id)
    if since:
        try:
            since_dt = datetime.fromisoformat(since)
        except ValueError:
            raise HTTPException(status_code=422, detail={"error": "invalid_since"})
        stmt = stmt.where(ApplicationLog.ts >= since_dt)
    stmt = stmt.order_by(ApplicationLog.ts.desc()).limit(limit)
    rows = db.execute(stmt).scalars().all()
    return {"applications": [_row(a) for a in rows]}


@router.get("/applications/summary")
def applications_summary(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Aggregates for the Dashboard tab: today/week counts, top
    companies, and common failure reasons - all computed server-side
    against the centralized application_logs table."""
    today = quota_today()
    week_start_local = today - timedelta(days=today.weekday())
    week_start_utc = datetime.combine(week_start_local, datetime.min.time(), tzinfo=ZoneInfo(settings.quota_tz))

    applied_today = quota_service.applications_today(db, user.id)

    applied_week = db.execute(
        select(func.count()).select_from(ApplicationLog).where(
            ApplicationLog.user_id == user.id,
            ApplicationLog.status == "applied",
            ApplicationLog.ts >= week_start_utc,
        )
    ).scalar_one()

    top_companies = db.execute(
        select(ApplicationLog.company, func.count().label("applications"))
        .where(ApplicationLog.user_id == user.id, ApplicationLog.status == "applied")
        .group_by(ApplicationLog.company)
        .order_by(func.count().desc())
        .limit(10)
    ).all()

    failure_reasons = db.execute(
        select(ApplicationLog.notes, func.count().label("count"))
        .where(ApplicationLog.user_id == user.id, ApplicationLog.status == "failed", ApplicationLog.notes != "")
        .group_by(ApplicationLog.notes)
        .order_by(func.count().desc())
        .limit(10)
    ).all()

    total_applied = db.execute(
        select(func.count()).select_from(ApplicationLog).where(
            ApplicationLog.user_id == user.id, ApplicationLog.status == "applied"
        )
    ).scalar_one()

    total_attempts = db.execute(
        select(func.count()).select_from(ApplicationLog).where(ApplicationLog.user_id == user.id)
    ).scalar_one()

    return {
        "applied_today": applied_today,
        "applied_week": applied_week,
        "total_applied": total_applied,
        "total_attempts": total_attempts,
        "top_companies": [{"company": c or "Unknown", "applications": n} for c, n in top_companies],
        "common_failure_reasons": [{"reason": r, "count": n} for r, n in failure_reasons],
    }


@router.post("/applications")
def report_application(
    body: ApplicationReport,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """THE quota enforcement point. Idempotent on client_event_id so the
    client's offline outbox can retry safely. Only status=='applied'
    consumes quota."""
    sub, limits = license_service.require_operational(db, user)

    existing = db.execute(
        select(ApplicationLog).where(ApplicationLog.client_event_id == body.client_event_id)
    ).scalar_one_or_none()
    if existing is not None:
        applied_today = quota_service.applications_today(db, user.id)
        return {
            "recorded": True,
            "duplicate": True,
            "applied_today": applied_today,
            "remaining_today": max(limits["max_applications_per_day"] - applied_today, 0),
        }

    if body.status == "applied":
        allowed, applied_today = quota_service.try_increment_applications(
            db, user.id, limits["max_applications_per_day"]
        )
        if not allowed:
            db.commit()
            raise HTTPException(status_code=429, detail={"error": "daily_cap_reached", "remaining_today": 0})
    else:
        applied_today = quota_service.applications_today(db, user.id)

    reported_at = None
    if body.client_reported_at:
        try:
            reported_at = datetime.fromisoformat(body.client_reported_at)
        except ValueError:
            reported_at = None

    db.add(ApplicationLog(
        user_id=user.id,
        run_id=body.run_id,
        client_event_id=body.client_event_id,
        company=body.company,
        title=body.title,
        location=body.location,
        salary=body.salary,
        job_link=body.job_link,
        status=body.status,
        resume_used=body.resume_used,
        notes=body.notes,
        client_reported_at=reported_at,
    ))
    db.commit()
    return {
        "recorded": True,
        "duplicate": False,
        "applied_today": applied_today,
        "remaining_today": max(limits["max_applications_per_day"] - applied_today, 0),
    }
