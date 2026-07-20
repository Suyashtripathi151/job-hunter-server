from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.v1.profile import _row as profile_row
from app.api.v1.resumes import _row as resume_row
from app.api.v1.resumes import _split_keywords
from app.core.deps import get_db, require_admin
from app.db.models import User
from app.schemas.admin import AdminProfilePatch, AdminResumePatch
from app.services import audit_service, profile_service, resume_service

router = APIRouter(prefix="/users", tags=["admin"])


@router.get("/{user_id}/profile")
def get_user_profile(user_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail={"error": "user_not_found"})
    profile = profile_service.get_or_create(db, user_id)
    db.commit()
    return profile_row(profile)


@router.patch("/{user_id}/profile")
def patch_user_profile(
    user_id: int, body: AdminProfilePatch, admin: User = Depends(require_admin), db: Session = Depends(get_db),
):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail={"error": "user_not_found"})
    profile = profile_service.get_or_create(db, user_id)
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    profile_service.apply_update(db, profile, changes)
    audit_service.record(db, admin.id, "user.profile_update", "user", user_id, changes)
    db.commit()
    db.refresh(profile)
    return profile_row(profile)


@router.get("/{user_id}/resumes")
def list_user_resumes(user_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail={"error": "user_not_found"})
    return {"resumes": [resume_row(r) for r in resume_service.list_for_user(db, user_id)]}


@router.post("/{user_id}/resumes", status_code=201)
def upload_user_resume(
    user_id: int,
    file: UploadFile = File(...),
    label: str = Form(...),
    keywords: str = Form(""),
    is_default: bool = Form(False),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail={"error": "user_not_found"})
    resume = resume_service.save_upload(db, user_id, file, label, _split_keywords(keywords), is_default)
    audit_service.record(db, admin.id, "user.resume_upload", "user", user_id, {"label": label})
    db.commit()
    db.refresh(resume)
    return resume_row(resume)


@router.patch("/{user_id}/resumes/{resume_id}")
def patch_user_resume(
    user_id: int, resume_id: int, body: AdminResumePatch,
    admin: User = Depends(require_admin), db: Session = Depends(get_db),
):
    resume = resume_service.update_meta(db, user_id, resume_id, **body.model_dump(exclude_unset=True))
    if resume is None:
        raise HTTPException(status_code=404, detail={"error": "resume_not_found"})
    audit_service.record(db, admin.id, "user.resume_update", "user", user_id, {"resume_id": resume_id})
    db.commit()
    db.refresh(resume)
    return resume_row(resume)


@router.delete("/{user_id}/resumes/{resume_id}", status_code=204)
def delete_user_resume(
    user_id: int, resume_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db),
):
    if not resume_service.delete(db, user_id, resume_id):
        raise HTTPException(status_code=404, detail={"error": "resume_not_found"})
    audit_service.record(db, admin.id, "user.resume_delete", "user", user_id, {"resume_id": resume_id})
    db.commit()


@router.get("/{user_id}/resumes/{resume_id}/download")
def download_user_resume(
    user_id: int, resume_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db),
):
    resume = resume_service.get_for_user(db, user_id, resume_id)
    if resume is None:
        raise HTTPException(status_code=404, detail={"error": "resume_not_found"})
    path = resume_service.resolve_path(resume)
    if not path.exists():
        raise HTTPException(status_code=404, detail={"error": "file_missing"})
    return FileResponse(path, filename=resume.original_filename, media_type=resume.content_type or "application/octet-stream")
