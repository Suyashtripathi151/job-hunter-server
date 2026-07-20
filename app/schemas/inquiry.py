from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field, field_validator

PROFESSIONS = (
    "Software Engineer",
    "Data Scientist",
    "Product Manager",
    "Designer",
    "Marketing",
    "Sales",
    "Finance",
    "Human Resources",
    "Student",
    "Educator",
    "Healthcare",
    "Other",
)

PLATFORMS = ("windows", "macos", "linux")


class InquiryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    phone: str = Field(min_length=1, max_length=32)
    profession: str
    platform: str

    @field_validator("profession")
    @classmethod
    def _valid_profession(cls, v: str) -> str:
        if v not in PROFESSIONS:
            raise ValueError("invalid_profession")
        return v

    @field_validator("platform")
    @classmethod
    def _valid_platform(cls, v: str) -> str:
        if v not in PLATFORMS:
            raise ValueError("invalid_platform")
        return v
