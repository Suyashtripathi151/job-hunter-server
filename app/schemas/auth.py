from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field


# Upper bound on password input: argon2 hashes any length, so without a
# cap one request can make the server hash megabytes of "password".
MAX_PASSWORD_LENGTH = 128


class DeviceInfo(BaseModel):
    # Lengths match the device_sessions / auth_logs columns; a longer
    # value would otherwise be a DB error (500) on PostgreSQL.
    name: str = Field(default="", max_length=255)
    os: str = Field(default="", max_length=255)
    machine_id: str = Field(default="", max_length=64)
    app_version: str = Field(default="", max_length=32)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(max_length=MAX_PASSWORD_LENGTH)
    device: DeviceInfo = Field(default_factory=DeviceInfo)


class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=MAX_PASSWORD_LENGTH)
    full_name: str = Field(default="", max_length=255)


class ResendVerificationRequest(BaseModel):
    email: EmailStr


class RefreshRequest(BaseModel):
    refresh_token: str


class LogoutRequest(BaseModel):
    refresh_token: str


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(max_length=MAX_PASSWORD_LENGTH)
    new_password: str = Field(min_length=8, max_length=MAX_PASSWORD_LENGTH)
