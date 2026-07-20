from __future__ import annotations

from tests.conftest import API, auth_headers, login, make_plan, make_user


def _admin(client):
    plan_id = make_plan(name="AdminPlan")
    make_user("admin@example.com", role="admin", plan_id=plan_id)
    bundle = login(client, "admin@example.com")
    return auth_headers(bundle)


def test_list_plans_hides_admin_only_unless_current(client):
    free_id = make_plan(name="Free")
    make_plan(name="Custom Deal", visibility="admin_only")
    user_id = make_user("user@example.com", plan_id=free_id)
    headers = auth_headers(login(client, "user@example.com"))

    resp = client.get(f"{API}/plans", headers=headers)
    assert resp.status_code == 200
    names = {p["name"] for p in resp.json()["plans"]}
    assert "Free" in names and "Custom Deal" not in names

    # Now put the user on the admin_only plan directly - it should appear
    # for them once it's their current plan, even though it's still hidden
    # from everyone else.
    admin_headers = _admin(client)
    custom = next(p for p in client.get(f"{API}/admin/plans", headers=admin_headers).json()["plans"]
                  if p["name"] == "Custom Deal")
    client.patch(f"{API}/admin/subscriptions/{user_id}", headers=admin_headers, json={"plan_id": custom["id"]})

    resp = client.get(f"{API}/plans", headers=headers)
    plans = resp.json()["plans"]
    names = {p["name"] for p in plans}
    assert "Free" in names and "Custom Deal" in names
    current = next(p for p in plans if p["name"] == "Custom Deal")
    assert current["is_current"] is True


def test_upgrade_request_full_cycle(client):
    free_id = make_plan(name="Free")
    pro_id = make_plan(name="Pro", max_applications_per_day=500)
    make_user("user@example.com", plan_id=free_id)
    headers = auth_headers(login(client, "user@example.com"))
    admin_headers = _admin(client)

    # No pending request yet.
    assert client.get(f"{API}/plans/upgrade-request", headers=headers).json()["request"] is None

    resp = client.post(f"{API}/plans/upgrade-request", headers=headers, json={"plan_id": pro_id, "note": "please"})
    assert resp.status_code == 201, resp.text

    # A second request while one is pending is rejected.
    resp = client.post(f"{API}/plans/upgrade-request", headers=headers, json={"plan_id": pro_id})
    assert resp.status_code == 409

    mine = client.get(f"{API}/plans/upgrade-request", headers=headers).json()["request"]
    assert mine["status"] == "pending" and mine["requested_plan"] == "Pro"

    pending = client.get(f"{API}/admin/upgrade-requests?status=pending", headers=admin_headers).json()["requests"]
    assert len(pending) == 1
    request_id = pending[0]["id"]

    resp = client.post(f"{API}/admin/upgrade-requests/{request_id}/approve", headers=admin_headers, json={})
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "approved"

    # Subscription actually switched.
    me = client.get(f"{API}/me", headers=headers).json()
    assert me["license"]["plan"] == "Pro"

    # Approving twice is rejected (already reviewed).
    resp = client.post(f"{API}/admin/upgrade-requests/{request_id}/approve", headers=admin_headers, json={})
    assert resp.status_code == 409


def test_reject_upgrade_request_leaves_plan_unchanged(client):
    free_id = make_plan(name="Free")
    pro_id = make_plan(name="Pro")
    make_user("user@example.com", plan_id=free_id)
    headers = auth_headers(login(client, "user@example.com"))
    admin_headers = _admin(client)

    client.post(f"{API}/plans/upgrade-request", headers=headers, json={"plan_id": pro_id})
    request_id = client.get(f"{API}/admin/upgrade-requests", headers=admin_headers).json()["requests"][0]["id"]

    resp = client.post(f"{API}/admin/upgrade-requests/{request_id}/reject", headers=admin_headers,
                       json={"note": "not eligible yet"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "rejected"

    me = client.get(f"{API}/me", headers=headers).json()
    assert me["license"]["plan"] == "Free"

    # A new request can be submitted after rejection.
    resp = client.post(f"{API}/plans/upgrade-request", headers=headers, json={"plan_id": pro_id})
    assert resp.status_code == 201


def test_cannot_request_current_plan(client):
    free_id = make_plan(name="Free")
    make_user("user@example.com", plan_id=free_id)
    headers = auth_headers(login(client, "user@example.com"))
    resp = client.post(f"{API}/plans/upgrade-request", headers=headers, json={"plan_id": free_id})
    assert resp.status_code == 422
