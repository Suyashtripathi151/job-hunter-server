from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field


class AdminUserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str = ""
    role: str = "user"
    plan_id: int | None = None
    expires_at: str | None = None  # ISO datetime, null = never


class AdminUserPatch(BaseModel):
    full_name: str | None = None
    role: str | None = None
    is_active: bool | None = None
    email_verified: bool | None = None
    notes: str | None = None


class PlanCreate(BaseModel):
    name: str
    description: str = ""
    max_applications_per_day: int = 50
    max_ai_requests_per_day: int = 200
    max_ai_requests_per_month: int = 3000
    features: dict = Field(default_factory=lambda: {"ai": True, "scheduler": True})
    is_active: bool = True
    visibility: str = "public"  # "public" | "admin_only" - see SubscriptionPlan.visibility


class PlanPatch(BaseModel):
    name: str | None = None
    description: str | None = None
    max_applications_per_day: int | None = None
    max_ai_requests_per_day: int | None = None
    max_ai_requests_per_month: int | None = None
    features: dict | None = None
    is_active: bool | None = None
    visibility: str | None = None


class UpgradeRequestReview(BaseModel):
    note: str = Field(default="", max_length=500)


class SubscriptionPatch(BaseModel):
    plan_id: int | None = None
    expires_at: str | None = None  # "" clears the expiry (never expires)
    is_active: bool | None = None
    override_max_apps_per_day: int | None = None
    override_max_ai_per_day: int | None = None
    override_max_ai_per_month: int | None = None
    override_features: dict | None = None
    clear_overrides: bool = False


class AIConfigUpdate(BaseModel):
    provider: str | None = None  # none | openai | claude | ollama
    openai_api_key: str | None = None  # blank/None keeps the existing key
    openai_model: str | None = None
    anthropic_api_key: str | None = None
    claude_model: str | None = None
    ollama_base_url: str | None = None
    ollama_model: str | None = None
    clear_openai_key: bool = False
    clear_anthropic_key: bool = False


class AdminProfilePatch(BaseModel):
    """Partial override for a user's profile - unlike ProfileUpdate (the
    user-facing full-replace shape), every field here is optional and
    None means "leave unchanged"."""

    full_name: str | None = None
    email: str | None = None
    phone: str | None = None
    current_city: str | None = None
    preferred_cities: list[str] | None = None
    experience_years: float | None = None
    current_ctc: str | None = None
    expected_ctc: str | None = None
    notice_period: str | None = None
    skills: list[str] | None = None
    skill_experience: dict[str, float] | None = None
    default_skill_experience_years: float | None = None
    education: str | None = None
    portfolio_url: str | None = None
    linkedin_url: str | None = None
    github_url: str | None = None
    resume_headline: str | None = None
    cover_letter_template: str | None = None
    work_authorization: str | None = None

    current_company: str | None = None
    current_role: str | None = None
    relevant_experience: str | None = None
    last_working_day: str | None = None
    earliest_joining_date: str | None = None
    currently_serving_notice: str | None = None
    can_buyout_notice: str | None = None

    pref_relocate: str | None = None
    pref_anywhere_india: str | None = None
    pref_international: str | None = None
    pref_travel: str | None = None
    pref_wfo: str | None = None
    pref_hybrid: str | None = None
    pref_remote: str | None = None
    pref_rotational_shifts: str | None = None
    pref_night_shifts: str | None = None
    pref_weekends: str | None = None
    pref_overtime: str | None = None
    pref_f2f_interviews: str | None = None

    age: int | None = None
    gender: str | None = None
    has_disability: bool | None = None
    disability_details: str | None = None


class AdminResumePatch(BaseModel):
    label: str | None = None
    keywords: list[str] | None = None
    is_default: bool | None = None


class ClientConfigUpdate(BaseModel):
    min_client_version: str | None = None
    latest_client_version: str | None = None
    flags: dict | None = None
    message_of_the_day: str | None = None
