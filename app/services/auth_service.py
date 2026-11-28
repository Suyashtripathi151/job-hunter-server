"""Login / refresh-rotation / logout, with auth logging.

Refresh tokens are opaque, stored hashed, and single-use: each refresh
issues a new token and revokes the old one, linking them via
replaced_by_id. If a token that was already rotated is presented again,
someone is replaying a stolen token - the whole chain is revoked and
the legitimate client simply logs in again.
"""

from __future__ import annotations

from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.mailer import send_verification_email
from app.core.security import (
    burn_password_check,
    create_access_token,
    hash_password,
    hash_refresh_token,
    hash_verification_token,
    new_refresh_token,
    new_verification_token,
    verify_password,
)
from app.core.timeutils import as_utc, utcnow
from app.db.models import AuthLog, DeviceSession, EmailVerificationToken, Subscription, SubscriptionPlan, User
from app.services import license_service

VERIFICATION_TOKEN_TTL_HOURS = 24


def _log(db: Session, *, email: str, user_id: int | None, success: bool, reason: str, ip: str, device: dict) -> None:
    db.add(
        AuthLog(
            email_attempted=email,
            user_id=user_id,
            success=success,
            reason=reason,
            ip=ip,
            device_name=(device or {}).get("name", ""),
            app_version=(device or {}).get("app_version", ""),
        )
    )


def _token_bundle(db: Session, user: User, session: DeviceSession, raw_refresh: str) -> dict:
    return {
        "access_token": create_access_token(user.id, user.role),
        "refresh_token": raw_refresh,
        "expires_in": settings.access_token_ttl_minutes * 60,
        "user": {"id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role},
        "license": license_service.build_license(db, user),
    }


def login(db: Session, email: str, password: str, device: dict, ip: str) -> dict:
    email = email.strip().lower()
    user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    if user is None:
        burn_password_check(password)  # equalize timing with a wrong password
    if user is None or not verify_password(password, user.password_hash):
        _log(db, email=email, user_id=user.id if user else None, success=False, reason="bad_credentials", ip=ip, device=device)
        db.commit()
        raise HTTPException(status_code=401, detail={"error": "bad_credentials"})
    if not user.is_active:
        _log(db, email=email, user_id=user.id, success=False, reason="account_disabled", ip=ip, device=device)
        db.commit()
        raise HTTPException(status_code=403, detail={"error": "account_disabled"})
    if not user.email_verified:
        _log(db, email=email, user_id=user.id, success=False, reason="email_not_verified", ip=ip, device=device)
        db.commit()
        raise HTTPException(status_code=403, detail={"error": "email_not_verified"})

    raw, token_hash = new_refresh_token()
    session = DeviceSession(
        user_id=user.id,
        refresh_token_hash=token_hash,
        device_name=(device or {}).get("name", ""),
        os=(device or {}).get("os", ""),
        machine_id=(device or {}).get("machine_id", ""),
        app_version=(device or {}).get("app_version", ""),
        ip=ip,
        expires_at=utcnow() + timedelta(days=settings.refresh_token_ttl_days),
    )
    db.add(session)
    user.last_login_at = utcnow()
    _log(db, email=email, user_id=user.id, success=True, reason="", ip=ip, device=device)
    db.flush()
    bundle = _token_bundle(db, user, session, raw)
    db.commit()
    return bundle


def _issue_verification_token(db: Session, user: User) -> str:
    raw, token_hash = new_verification_token()
    db.add(
        EmailVerificationToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=utcnow() + timedelta(hours=VERIFICATION_TOKEN_TTL_HOURS),
        )
    )
    return raw


def signup(db: Session, email: str, password: str, full_name: str, verify_base_url: str) -> None:
    email = email.strip().lower()
    if db.execute(select(User).where(User.email == email)).scalar_one_or_none() is not None:
        raise HTTPException(status_code=409, detail={"error": "email_exists"})

    user = User(email=email, password_hash=hash_password(password), full_name=full_name, email_verified=False)
    db.add(user)
    db.flush()

    plan = db.execute(select(SubscriptionPlan).order_by(SubscriptionPlan.id)).scalars().first()
    if plan is not None:
        db.add(Subscription(user_id=user.id, plan_id=plan.id))

    raw_token = _issue_verification_token(db, user)
    db.commit()
    send_verification_email(email, f"{verify_base_url}/api/v1/auth/verify-email?token={raw_token}")


def verify_email(db: Session, raw_token: str) -> User:
    token_hash = hash_verification_token(raw_token)
    record = db.execute(
        select(EmailVerificationToken).where(EmailVerificationToken.token_hash == token_hash)
    ).scalar_one_or_none()
    if record is None or record.used_at is not None or as_utc(record.expires_at) <= utcnow():
        raise HTTPException(status_code=400, detail={"error": "invalid_or_expired_token"})
    user = db.get(User, record.user_id)
    if user is None:
        raise HTTPException(status_code=400, detail={"error": "invalid_or_expired_token"})
    record.used_at = utcnow()
    user.email_verified = True
    db.commit()
    return user


def resend_verification(db: Session, email: str, verify_base_url: str) -> None:
    email = email.strip().lower()
    user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    if user is None or user.email_verified:
        return  # don't reveal whether the account exists
    raw_token = _issue_verification_token(db, user)
    db.commit()
    send_verification_email(email, f"{verify_base_url}/api/v1/auth/verify-email?token={raw_token}")


def _revoke_chain(db: Session, session: DeviceSession) -> None:
    current: DeviceSession | None = session
    while current is not None:
        current.revoked_at = current.revoked_at or utcnow()
        current = db.get(DeviceSession, current.replaced_by_id) if current.replaced_by_id else None


def refresh(db: Session, raw_refresh: str) -> dict:
    token_hash = hash_refresh_token(raw_refresh)
    session = db.execute(
        select(DeviceSession).where(DeviceSession.refresh_token_hash == token_hash)
    ).scalar_one_or_none()
    if session is None:
        raise HTTPException(status_code=401, detail={"error": "invalid_refresh_token"})
    if session.revoked_at is not None:
        # Rotated-token replay: revoke everything descending from it.
        _revoke_chain(db, session)
        db.commit()
        raise HTTPException(status_code=401, detail={"error": "refresh_token_reused"})
    if as_utc(session.expires_at) <= utcnow():
        raise HTTPException(status_code=401, detail={"error": "refresh_token_expired"})

    user = db.get(User, session.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=403, detail={"error": "account_disabled"})

    raw, token_hash = new_refresh_token()
    new_session = DeviceSession(
        user_id=user.id,
        refresh_token_hash=token_hash,
        device_name=session.device_name,
        os=session.os,
        machine_id=session.machine_id,
        app_version=session.app_version,
        ip=session.ip,
        expires_at=utcnow() + timedelta(days=settings.refresh_token_ttl_days),
    )
    db.add(new_session)
    db.flush()
    session.revoked_at = utcnow()
    session.replaced_by_id = new_session.id
    new_session.last_used_at = utcnow()
    bundle = _token_bundle(db, user, new_session, raw)
    db.commit()
    return bundle


def revoke_all_sessions(db: Session, user_id: int) -> None:
    """Invalidate every refresh token the user holds (caller commits).
    Outstanding access tokens still expire on their own within
    ACCESS_TOKEN_TTL_MINUTES."""
    for session in db.execute(select(DeviceSession).where(DeviceSession.user_id == user_id)).scalars():
        session.revoked_at = session.revoked_at or utcnow()


def logout(db: Session, raw_refresh: str) -> None:
    token_hash = hash_refresh_token(raw_refresh)
    session = db.execute(
        select(DeviceSession).where(DeviceSession.refresh_token_hash == token_hash)
    ).scalar_one_or_none()
    if session is not None and session.revoked_at is None:
        session.revoked_at = utcnow()
    db.commit()
