"""Resume file storage: DB metadata (UserResume) + the actual bytes on
local disk under settings.resumes_dir/<user_id>/. No cloud storage -
this server is VM-hosted, same dependency-free posture as the rest of
the stack."""

from __future__ import annotations

import re
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.timeutils import utcnow
from app.db.models import UserResume

# Extension -> the only Content-Type we'll ever serve that file as. The
# uploader's own Content-Type header is ignored: trusting it would let
# someone store a ".pdf" that downloads as text/html.
_CONTENT_TYPES = {
    ".pdf": "application/pdf",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
ALLOWED_EXTENSIONS = set(_CONTENT_TYPES)
MAX_SIZE_BYTES = 10 * 1024 * 1024
_CHUNK_SIZE = 1024 * 1024


def _safe_name(name: str) -> str:
    name = Path(name or "resume").name  # strip any path separators
    return re.sub(r"[^A-Za-z0-9._-]", "_", name) or "resume"


def list_for_user(db: Session, user_id: int) -> list[UserResume]:
    return list(
        db.execute(select(UserResume).where(UserResume.user_id == user_id).order_by(UserResume.id)).scalars()
    )


def get_for_user(db: Session, user_id: int, resume_id: int) -> UserResume | None:
    resume = db.get(UserResume, resume_id)
    if resume is None or resume.user_id != user_id:
        return None
    return resume


def resolve_path(resume: UserResume) -> Path:
    return Path(settings.resumes_dir) / str(resume.user_id) / resume.stored_filename


def media_type(resume: UserResume) -> str:
    """Content-Type to serve on download - from the extension, so rows
    stored before uploads were normalized are covered too."""
    return _CONTENT_TYPES.get(Path(resume.original_filename).suffix.lower(), "application/octet-stream")


def save_upload(
    db: Session, user_id: int, upload_file: UploadFile, label: str, keywords: list[str], is_default: bool,
) -> UserResume:
    original = _safe_name(upload_file.filename or "resume")
    ext = Path(original).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=422, detail={"error": "unsupported_file_type"})

    user_dir = Path(settings.resumes_dir) / str(user_id)
    user_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}_{original}"
    dest = user_dir / stored_name

    size = 0
    try:
        with open(dest, "wb") as out:
            while True:
                chunk = upload_file.file.read(_CHUNK_SIZE)
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX_SIZE_BYTES:
                    raise HTTPException(status_code=413, detail={"error": "file_too_large"})
                out.write(chunk)
    except HTTPException:
        dest.unlink(missing_ok=True)
        raise

    if is_default:
        for row in list_for_user(db, user_id):
            row.is_default = False

    resume = UserResume(
        user_id=user_id,
        label=label,
        original_filename=original,
        stored_filename=stored_name,
        content_type=_CONTENT_TYPES[ext],
        size_bytes=size,
        keywords=keywords,
        is_default=is_default,
        uploaded_at=utcnow(),
    )
    db.add(resume)
    db.flush()
    return resume


def update_meta(db: Session, user_id: int, resume_id: int, **fields) -> UserResume | None:
    resume = get_for_user(db, user_id, resume_id)
    if resume is None:
        return None
    if fields.get("is_default"):
        for row in list_for_user(db, user_id):
            row.is_default = False
    for key in ("label", "keywords", "is_default"):
        if key in fields and fields[key] is not None:
            setattr(resume, key, fields[key])
    return resume


def delete(db: Session, user_id: int, resume_id: int) -> bool:
    resume = get_for_user(db, user_id, resume_id)
    if resume is None:
        return False
    resolve_path(resume).unlink(missing_ok=True)
    db.delete(resume)
    return True
