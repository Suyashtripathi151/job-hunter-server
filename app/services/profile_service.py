"""Server-authoritative candidate profile (see db/models/profile.py)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import UserProfile

# Every user-editable column on UserProfile except id/user_id/timestamps.
PROFILE_FIELDS = [
    "full_name", "email", "phone", "current_city", "preferred_cities",
    "experience_years", "current_ctc", "expected_ctc", "notice_period",
    "skills", "skill_experience", "default_skill_experience_years",
    "education", "portfolio_url", "linkedin_url", "github_url",
    "resume_headline", "cover_letter_template", "work_authorization",
    "current_company", "current_role", "relevant_experience",
    "last_working_day", "earliest_joining_date",
    "currently_serving_notice", "can_buyout_notice",
    "pref_relocate", "pref_anywhere_india", "pref_international",
    "pref_travel", "pref_wfo", "pref_hybrid", "pref_remote",
    "pref_rotational_shifts", "pref_night_shifts", "pref_weekends",
    "pref_overtime", "pref_f2f_interviews",
    "age", "gender", "has_disability", "disability_details",
]


def get_or_create(db: Session, user_id: int) -> UserProfile:
    profile = db.execute(select(UserProfile).where(UserProfile.user_id == user_id)).scalar_one_or_none()
    if profile is None:
        profile = UserProfile(user_id=user_id)
        db.add(profile)
        db.flush()
    return profile


def apply_update(db: Session, profile: UserProfile, data: dict) -> UserProfile:
    """Sets only the keys present in data (both a full-replace payload
    from ProfileUpdate.model_dump() and a partial AdminProfilePatch
    payload work here - caller decides which keys to include)."""
    for field in PROFILE_FIELDS:
        if field in data:
            setattr(profile, field, data[field])
    return profile
