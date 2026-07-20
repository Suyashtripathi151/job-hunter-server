from __future__ import annotations

from tests.conftest import API, auth_headers, login, make_plan, make_user


def _admin(client):
    plan_id = make_plan(name="AdminPlan")
    make_user("admin@example.com", role="admin", plan_id=plan_id)
    bundle = login(client, "admin@example.com")
    return auth_headers(bundle)


VALID_INQUIRY = {
    "name": "Jane Doe",
    "email": "jane@example.com",
    "phone": "+1 555 0100",
    "profession": "Software Engineer",
    "platform": "windows",
}


def test_create_inquiry_requires_no_auth(client):
    resp = client.post(f"{API}/inquiries", json=VALID_INQUIRY)
    assert resp.status_code == 201, resp.text


def test_create_inquiry_rejects_invalid_profession(client):
    resp = client.post(f"{API}/inquiries", json={**VALID_INQUIRY, "profession": "Wizard"})
    assert resp.status_code == 422


def test_create_inquiry_rejects_invalid_platform(client):
    resp = client.post(f"{API}/inquiries", json={**VALID_INQUIRY, "platform": "amiga"})
    assert resp.status_code == 422


def test_admin_can_list_inquiries(client):
    admin_headers = _admin(client)
    client.post(f"{API}/inquiries", json=VALID_INQUIRY)
    client.post(f"{API}/inquiries", json={**VALID_INQUIRY, "email": "bob@example.com", "platform": "macos", "profession": "Student"})

    resp = client.get(f"{API}/admin/inquiries", headers=admin_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 2
    emails = {row["email"] for row in body["inquiries"]}
    assert emails == {"jane@example.com", "bob@example.com"}


def test_admin_inquiries_filter_and_search(client):
    admin_headers = _admin(client)
    client.post(f"{API}/inquiries", json=VALID_INQUIRY)
    client.post(f"{API}/inquiries", json={
        **VALID_INQUIRY, "name": "Bob Smith", "email": "bob@example.com", "platform": "macos", "profession": "Student",
    })

    resp = client.get(f"{API}/admin/inquiries?platform=macos", headers=admin_headers)
    assert [r["email"] for r in resp.json()["inquiries"]] == ["bob@example.com"]

    resp = client.get(f"{API}/admin/inquiries?q=jane", headers=admin_headers)
    assert [r["email"] for r in resp.json()["inquiries"]] == ["jane@example.com"]


def test_non_admin_cannot_list_inquiries(client):
    plan_id = make_plan(name="UserPlan")
    make_user("user@example.com", plan_id=plan_id)
    bundle = login(client, "user@example.com")
    resp = client.get(f"{API}/admin/inquiries", headers=auth_headers(bundle))
    assert resp.status_code == 403
