"""Server-authoritative candidate profile and resume storage.

The client used to hold this data (and resume files) only in its local
SQLite DB. It now keeps a read cache only; these two tables are the
source of truth, matching the UserAnswer pattern in answers.py."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.timeutils import utcnow
from app.db.base import Base


class UserProfile(Base):
    __tablename__ = "user_profiles"
    __table_args__ = (UniqueConstraint("user_id", name="uq_profile_user"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True)

    full_name: Mapped[str] = mapped_column(String(255), default="")
    email: Mapped[str] = mapped_column(String(255), default="")
    phone: Mapped[str] = mapped_column(String(64), default="")
    current_city: Mapped[str] = mapped_column(String(128), default="")
    preferred_cities: Mapped[list] = mapped_column(JSON, default=list)
    experience_years: Mapped[float] = mapped_column(Float, default=0)
    current_ctc: Mapped[str] = mapped_column(String(64), default="")
    expected_ctc: Mapped[str] = mapped_column(String(64), default="")
    notice_period: Mapped[str] = mapped_column(String(64), default="")
    skills: Mapped[list] = mapped_column(JSON, default=list)
    skill_experience: Mapped[dict] = mapped_column(JSON, default=dict)
    default_skill_experience_years: Mapped[float] = mapped_column(Float, default=0)
    education: Mapped[str] = mapped_column(Text, default="")
    portfolio_url: Mapped[str] = mapped_column(String(512), default="")
    linkedin_url: Mapped[str] = mapped_column(String(512), default="")
    github_url: Mapped[str] = mapped_column(String(512), default="")
    resume_headline: Mapped[str] = mapped_column(Text, default="")
    cover_letter_template: Mapped[str] = mapped_column(Text, default="")
    work_authorization: Mapped[str] = mapped_column(String(128), default="")

    # Employment (factual)
    current_company: Mapped[str] = mapped_column(String(255), default="")
    current_role: Mapped[str] = mapped_column(String(255), default="")
    relevant_experience: Mapped[str] = mapped_column(String(64), default="")
    last_working_day: Mapped[str] = mapped_column(String(64), default="")
    earliest_joining_date: Mapped[str] = mapped_column(String(64), default="")
    currently_serving_notice: Mapped[str] = mapped_column(String(8), default="")  # '' | yes | no
    can_buyout_notice: Mapped[str] = mapped_column(String(8), default="")

    # Preferences (tri-state: '' = not specified)
    pref_relocate: Mapped[str] = mapped_column(String(8), default="")
    pref_anywhere_india: Mapped[str] = mapped_column(String(8), default="")
    pref_international: Mapped[str] = mapped_column(String(8), default="")
    pref_travel: Mapped[str] = mapped_column(String(8), default="")
    pref_wfo: Mapped[str] = mapped_column(String(8), default="")
    pref_hybrid: Mapped[str] = mapped_column(String(8), default="")
    pref_remote: Mapped[str] = mapped_column(String(8), default="")
    pref_rotational_shifts: Mapped[str] = mapped_column(String(8), default="")
    pref_night_shifts: Mapped[str] = mapped_column(String(8), default="")
    pref_weekends: Mapped[str] = mapped_column(String(8), default="")
    pref_overtime: Mapped[str] = mapped_column(String(8), default="")
    pref_f2f_interviews: Mapped[str] = mapped_column(String(8), default="")

    # Personal details
    age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    gender: Mapped[str] = mapped_column(String(32), default="")
    has_disability: Mapped[bool] = mapped_column(Boolean, default=False)
    disability_details: Mapped[str] = mapped_column(Text, default="")

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class UserResume(Base):
    __tablename__ = "user_resumes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    label: Mapped[str] = mapped_column(String(255), default="")
    original_filename: Mapped[str] = mapped_column(String(255), default="")
    stored_filename: Mapped[str] = mapped_column(String(255), default="")
    content_type: Mapped[str] = mapped_column(String(128), default="")
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    keywords: Mapped[list] = mapped_column(JSON, default=list)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
