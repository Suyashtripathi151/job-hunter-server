from __future__ import annotations

from pydantic import BaseModel, Field


class ProfileUpdate(BaseModel):
    """Full-replace shape for PUT /profile - every field defaulted, same
    convention as the client's Profile dataclass (models/profile.py)."""

    full_name: str = ""
    email: str = ""
    phone: str = ""
    current_city: str = ""
    preferred_cities: list[str] = Field(default_factory=list)
    experience_years: float = 0
    current_ctc: str = ""
    expected_ctc: str = ""
    notice_period: str = ""
    skills: list[str] = Field(default_factory=list)
    skill_experience: dict[str, float] = Field(default_factory=dict)
    default_skill_experience_years: float = 0
    education: str = ""
    portfolio_url: str = ""
    linkedin_url: str = ""
    github_url: str = ""
    resume_headline: str = ""
    cover_letter_template: str = ""
    work_authorization: str = ""

    current_company: str = ""
    current_role: str = ""
    relevant_experience: str = ""
    last_working_day: str = ""
    earliest_joining_date: str = ""
    currently_serving_notice: str = ""
    can_buyout_notice: str = ""

    pref_relocate: str = ""
    pref_anywhere_india: str = ""
    pref_international: str = ""
    pref_travel: str = ""
    pref_wfo: str = ""
    pref_hybrid: str = ""
    pref_remote: str = ""
    pref_rotational_shifts: str = ""
    pref_night_shifts: str = ""
    pref_weekends: str = ""
    pref_overtime: str = ""
    pref_f2f_interviews: str = ""

    age: int | None = None
    gender: str = ""
    has_disability: bool = False
    disability_details: str = ""


class ResumeMeta(BaseModel):
    id: int
    label: str
    original_filename: str
    keywords: list[str]
    is_default: bool
    size_bytes: int
    uploaded_at: str


class ResumeMetaPatch(BaseModel):
    label: str | None = None
    keywords: list[str] | None = None
    is_default: bool | None = None
