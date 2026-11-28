"""Regression tests for the security/robustness fixes: production config
guard, user deletion with FK-linked rows, session revocation on password
change, admin self-lockout, input bounds, and resume content types."""

from __future__ import annotations

import uuid

import pytest

from app.core.config import Settings, validate_for_production
from app.core.mailer import send_email
from app.db.models import PlanUpgradeRequest, UserProfile, UserResume
from app.db.session import SessionLocal
from tests.conftest import API, auth_headers, login, make_plan, make_user, standard_user


def _admin(client):
    plan_id = make_plan(name="AdminPlan")
    admin_id = make_user("admin@example.com", role="admin", plan_id=plan_id)
    return admin_id, auth_headers(login(client, "admin@example.com")), plan_id


# --- production config guard -------------------------------------------------

@pytest.mark.parametrize("secret", ["dev-secret-change-me", "change-me", "short-but-not-placeholder"])
def test_production_refuses_weak_jwt_secret(secret):
    with pytest.raises(RuntimeError):
        validate_for_production(Settings(environment="production", jwt_secret=secret))


def test_production_accepts_strong_secret_and_dev_allows_default():
    validate_for_production(Settings(environment="production", jwt_secret="x" * 48))
    validate_for_production(Settings(environment="development", jwt_secret="dev-secret-change-me"))


# --- user deletion -----------------------------------------------------------

def test_delete_user_with_upgrade_request_profile_and_resume(client):
    """Used to fail on PostgreSQL (FK from plan_upgrade_requests) and to
    leave profile rows and resume files on disk."""
    _, admin_headers, _ = _admin(client)
    pro_id = make_plan(name="Pro")
    user_id, _, headers = standard_user(client)

    assert client.post(f"{API}/plans/upgrade-request", headers=headers, json={"plan_id": pro_id}).status_code == 201
    assert client.put(f"{API}/profile", headers=headers, json={"full_name": "X"}).status_code == 200
    resp = client.post(f"{API}/resumes", headers=headers, data={"label": "cv"},
                       files={"file": ("cv.pdf", b"%PDF-1.4 test", "application/pdf")})
    assert resp.status_code == 201, resp.text
    with SessionLocal() as db:
        stored = db.get(UserResume, resp.json()["id"])
        from app.services import resume_service
        resume_file = resume_service.resolve_path(stored)
    assert resume_file.exists()

    assert client.delete(f"{API}/admin/users/{user_id}", headers=admin_headers).status_code == 204

    assert not resume_file.exists()
    with SessionLocal() as db:
        for model in (PlanUpgradeRequest, UserProfile, UserResume):
            assert db.query(model).filter(model.user_id == user_id).count() == 0


def test_delete_admin_who_reviewed_requests_keeps_history(client):
    _, admin_headers, _ = _admin(client)
    make_user("admin2@example.com", role="admin", plan_id=make_plan(name="P2"))
    admin2_headers = auth_headers(login(client, "admin2@example.com"))
    pro_id = make_plan(name="Pro")
    _, _, headers = standard_user(client, email="u2@example.com")
    req_id = client.post(f"{API}/plans/upgrade-request", headers=headers, json={"plan_id": pro_id}).json()["id"]
    assert client.post(f"{API}/admin/upgrade-requests/{req_id}/approve", headers=admin2_headers, json={}).status_code == 200

    admin2_id = client.get(f"{API}/admin/users?q=admin2", headers=admin_headers).json()["users"][0]["id"]
    assert client.delete(f"{API}/admin/users/{admin2_id}", headers=admin_headers).status_code == 204
    with SessionLocal() as db:
        req = db.get(PlanUpgradeRequest, req_id)
        assert req is not None and req.status == "approved" and req.reviewed_by is None


# --- sessions ----------------------------------------------------------------

def test_password_change_revokes_refresh_tokens(client):
    _, bundle, headers = standard_user(client)
    resp = client.put(f"{API}/me/password", headers=headers,
                      json={"current_password": "password123", "new_password": "newpassword456"})
    assert resp.status_code == 204
    assert client.post(f"{API}/auth/refresh", json={"refresh_token": bundle["refresh_token"]}).status_code == 401


# --- admin self-lockout ------------------------------------------------------

@pytest.mark.parametrize("patch", [{"is_active": False}, {"role": "user"}])
def test_admin_cannot_disable_or_demote_self(client, patch):
    admin_id, admin_headers, _ = _admin(client)
    resp = client.patch(f"{API}/admin/users/{admin_id}", headers=admin_headers, json=patch)
    assert resp.status_code == 422
    assert resp.json()["detail"]["error"] == "cannot_demote_self"


def test_admin_create_user_bad_expiry_is_422_not_500(client):
    _, admin_headers, _ = _admin(client)
    resp = client.post(f"{API}/admin/users", headers=admin_headers, json={
        "email": "x@example.com", "password": "password123", "expires_at": "not-a-date",
    })
    assert resp.status_code == 422


# --- input bounds ------------------------------------------------------------

def test_oversized_password_rejected_before_hashing(client):
    resp = client.post(f"{API}/auth/login", json={"email": "a@example.com", "password": "x" * 10_000})
    assert resp.status_code == 422


def test_application_report_truncates_long_scraped_fields(client):
    _, _, headers = standard_user(client)
    resp = client.post(f"{API}/applications", headers=headers, json={
        "client_event_id": str(uuid.uuid4()), "company": "C" * 1000, "title": "T" * 1000, "status": "applied",
    })
    assert resp.status_code == 200, resp.text
    row = client.get(f"{API}/applications", headers=headers).json()["applications"][0]
    assert len(row["company"]) == 255 and len(row["role"]) == 255


def test_ai_answer_rejects_huge_profile_context(client):
    _, _, headers = standard_user(client)
    resp = client.post(f"{API}/ai/answer", headers=headers,
                       json={"question": "Relocate?", "profile_context": "x" * 50_000})
    assert resp.status_code == 422


# --- resumes -----------------------------------------------------------------

def test_resume_served_with_extension_content_type_not_uploaders(client):
    _, _, headers = standard_user(client)
    resp = client.post(f"{API}/resumes", headers=headers, data={"label": "cv"},
                       files={"file": ("cv.pdf", b"<script>alert(1)</script>", "text/html")})
    assert resp.status_code == 201
    dl = client.get(f"{API}/resumes/{resp.json()['id']}/download", headers=headers)
    assert dl.headers["content-type"] == "application/pdf"
    assert dl.headers["content-disposition"].startswith("attachment")


# --- mailer ------------------------------------------------------------------

def test_mailer_does_not_log_body_when_really_sending(monkeypatch, caplog):
    from app.core import mailer

    monkeypatch.setattr(mailer.settings, "brevo_api_key", "key")
    monkeypatch.setattr(mailer, "_send_via_brevo", lambda *a: None)
    mailer.logger.propagate = True
    try:
        with caplog.at_level("INFO", logger="app.mailer"):
            send_email("u@example.com", "Verify", "secret-link-token")
    finally:
        mailer.logger.propagate = False
    assert "secret-link-token" not in caplog.text
    assert "u@example.com" in caplog.text
