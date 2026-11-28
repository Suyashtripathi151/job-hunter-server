from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.core.deps import client_ip, get_db
from app.core.rate_limit import LOGIN_LIMIT, SIGNUP_LIMIT, limiter
from app.schemas.auth import LoginRequest, LogoutRequest, RefreshRequest, ResendVerificationRequest, SignupRequest
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])

_INVALID_TOKEN_HTML = (
    "<h1>Verification link is invalid or expired</h1>"
    "<p>Request a new one from the Sign In screen in the Job Hunter app.</p>"
)
_VERIFIED_HTML = "<h1>Email verified</h1><p>You can now sign in from the Job Hunter app.</p>"


@router.post("/login")
@limiter.limit(LOGIN_LIMIT)
def login(request: Request, body: LoginRequest, db: Session = Depends(get_db)):
    return auth_service.login(db, body.email, body.password, body.device.model_dump(), client_ip(request))


@router.post("/signup", status_code=201)
@limiter.limit(SIGNUP_LIMIT)
def signup(request: Request, body: SignupRequest, db: Session = Depends(get_db)):
    auth_service.signup(db, body.email, body.password, body.full_name, str(request.base_url).rstrip("/"))
    return {"status": "verification_email_sent"}


@router.get("/verify-email", response_class=HTMLResponse, include_in_schema=False)
def verify_email(token: str, db: Session = Depends(get_db)):
    try:
        auth_service.verify_email(db, token)
    except HTTPException:
        return HTMLResponse(_INVALID_TOKEN_HTML, status_code=400)
    return HTMLResponse(_VERIFIED_HTML)


@router.post("/resend-verification", status_code=204)
@limiter.limit(SIGNUP_LIMIT)
def resend_verification(request: Request, body: ResendVerificationRequest, db: Session = Depends(get_db)):
    auth_service.resend_verification(db, body.email, str(request.base_url).rstrip("/"))
    return Response(status_code=204)


@router.post("/refresh")
@limiter.limit("20/minute")
def refresh(request: Request, body: RefreshRequest, db: Session = Depends(get_db)):
    return auth_service.refresh(db, body.refresh_token)


@router.post("/logout", status_code=204)
def logout(body: LogoutRequest, db: Session = Depends(get_db)):
    auth_service.logout(db, body.refresh_token)
    return Response(status_code=204)
