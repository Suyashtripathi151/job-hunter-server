from __future__ import annotations

from tests.conftest import API, standard_user


def test_profile_defaults_before_any_write(client):
    _, _, headers = standard_user(client)
    resp = client.get(f"{API}/profile", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["full_name"] == ""
    assert body["skills"] == []
    assert body["age"] is None
    assert body["has_disability"] is False


def test_profile_put_round_trips_all_fields(client):
    _, _, headers = standard_user(client)
    payload = {
        "full_name": "Jane Doe", "email": "jane@example.com", "phone": "9999999999",
        "current_city": "Pune", "preferred_cities": ["Pune", "Bengaluru"],
        "experience_years": 4.5, "current_ctc": "12 LPA", "expected_ctc": "18 LPA",
        "notice_period": "30 days", "skills": ["python", "django"],
        "skill_experience": {"python": 4.5, "django": 3},
        "default_skill_experience_years": 2, "education": "B.Tech",
        "portfolio_url": "https://x.dev", "linkedin_url": "https://linkedin.com/in/x",
        "github_url": "https://github.com/x", "resume_headline": "Backend engineer",
        "cover_letter_template": "Dear hiring manager...", "work_authorization": "citizen",
        "current_company": "Acme", "current_role": "SDE-2", "relevant_experience": "4",
        "last_working_day": "2026-08-01", "earliest_joining_date": "2026-08-15",
        "currently_serving_notice": "yes", "can_buyout_notice": "no",
        "pref_relocate": "yes", "pref_remote": "yes",
        "age": 29, "gender": "female", "has_disability": True, "disability_details": "low vision",
    }
    resp = client.put(f"{API}/profile", headers=headers, json=payload)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    for key, value in payload.items():
        assert body[key] == value, key

    # Persists across a fresh GET.
    resp = client.get(f"{API}/profile", headers=headers)
    assert resp.json()["age"] == 29
    assert resp.json()["gender"] == "female"
    assert resp.json()["has_disability"] is True


def test_profile_is_isolated_per_user(client):
    _, _, headers_a = standard_user(client, email="a@example.com", name="PlanA")
    _, _, headers_b = standard_user(client, email="b@example.com", name="PlanB")

    client.put(f"{API}/profile", headers=headers_a, json={"full_name": "User A"})
    resp = client.get(f"{API}/profile", headers=headers_b)
    assert resp.json()["full_name"] == ""
