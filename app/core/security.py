"""Password hashing and token primitives.

- Passwords: argon2id (argon2-cffi defaults).
- Access tokens: short-lived HS256 JWTs carrying {sub, role, type}.
- Refresh tokens: opaque random strings; only their SHA-256 hash is
  stored (device_sessions.refresh_token_hash), so a DB leak does not
  leak usable refresh tokens. Rotation + reuse detection happen in
  services/auth_service.py.
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError

from app.core.config import settings
from app.core.timeutils import utcnow

_hasher = PasswordHasher()

JWT_ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    return _hasher.hash(password)


# Verified against when the login email doesn't exist, so an unknown
# email costs the same argon2 work as a wrong password - otherwise the
# response time reveals which emails have accounts.
_DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(16))


def burn_password_check(password: str) -> None:
    verify_password(password, _DUMMY_HASH)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except VerificationError:
        return False
    except Exception:
        return False


def create_access_token(user_id: int, role: str) -> str:
    now = utcnow()
    payload = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.access_token_ttl_minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    """Raises jwt.PyJWTError on anything invalid/expired."""
    payload = jwt.decode(token, settings.jwt_secret, algorithms=[JWT_ALGORITHM])
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("not an access token")
    return payload


def _sha256(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def new_refresh_token() -> tuple[str, str]:
    """Returns (raw_token_for_client, sha256_hash_for_storage)."""
    raw = secrets.token_urlsafe(48)
    return raw, _sha256(raw)


def hash_refresh_token(raw: str) -> str:
    return _sha256(raw)


def new_verification_token() -> tuple[str, str]:
    """Returns (raw_token_for_email_link, sha256_hash_for_storage)."""
    raw = secrets.token_urlsafe(32)
    return raw, _sha256(raw)


def hash_verification_token(raw: str) -> str:
    return _sha256(raw)


def generate_temp_password() -> str:
    return secrets.token_urlsafe(9)
