from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_db
from app.core.timeutils import as_utc
from app.db.models import User
from app.schemas.profile import ResumeMetaPatch
from app.services import resume_service

router = APIRouter(prefix="/resumes", tags=["resumes"])


def _row(r) -> dict:
    return {
        "id": r.id,
        "label": r.label,
        "original_filename": r.original_filename,
        "keywords": r.keywords,
        "is_default": r.is_default,
        "size_bytes": r.size_bytes,
        "uploaded_at": as_utc(r.uploaded_at).isoformat() if r.uploaded_at else None,
    }


def _split_keywords(keywords: str) -> list[str]:
    return [k.strip() for k in (keywords or "").split(",") if k.strip()]


@router.get("")
def list_resumes(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"resumes": [_row(r) for r in resume_service.list_for_user(db, user.id)]}


@router.post("", status_code=201)
def upload_resume(
    file: UploadFile = File(...),
    label: str = Form(..., max_length=255),
    keywords: str = Form(""),
    is_default: bool = Form(False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    resume = resume_service.save_upload(db, user.id, file, label, _split_keywords(keywords), is_default)
    db.commit()
    db.refresh(resume)
    return _row(resume)


@router.patch("/{resume_id}")
def update_resume(
    resume_id: int, body: ResumeMetaPatch, user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    resume = resume_service.update_meta(db, user.id, resume_id, **body.model_dump(exclude_unset=True))
    if resume is None:
        raise HTTPException(status_code=404, detail={"error": "resume_not_found"})
    db.commit()
    db.refresh(resume)
    return _row(resume)


@router.delete("/{resume_id}", status_code=204)
def delete_resume(resume_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not resume_service.delete(db, user.id, resume_id):
        raise HTTPException(status_code=404, detail={"error": "resume_not_found"})
    db.commit()


@router.get("/{resume_id}/download")
def download_resume(resume_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    resume = resume_service.get_for_user(db, user.id, resume_id)
    if resume is None:
        raise HTTPException(status_code=404, detail={"error": "resume_not_found"})
    path = resume_service.resolve_path(resume)
    if not path.exists():
        raise HTTPException(status_code=404, detail={"error": "file_missing"})
    return FileResponse(path, filename=resume.original_filename, media_type=resume_service.media_type(resume))
