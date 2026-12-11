from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy import select

from app.ai.provider import LLMProvider, get_provider
from app.api.auth import DB, CurrentUser
from app.core.rate_limit import RateLimiter
from app.models.resume import Resume
from app.schemas.resume import ResumeView
from app.services import resumes

router = APIRouter(prefix="/resume", tags=["resumes"])
Provider = Annotated[LLMProvider, Depends(get_provider)]
limit = Depends(RateLimiter(12, 60))


@router.post("/upload", status_code=201, dependencies=[limit])
def upload(file: Annotated[UploadFile, File()], db: DB, user: CurrentUser, provider: Provider) -> ResumeView:
    row = resumes.upload(db, user.id, file.file, file.filename or "", file.content_type or "", provider)
    return ResumeView.model_validate(row)


@router.get("")
def list_resumes(db: DB, user: CurrentUser) -> list[ResumeView]:
    rows = db.scalars(select(Resume).where(Resume.user_id == user.id)
                      .order_by(Resume.created_at.desc(), Resume.id.desc()))
    return [ResumeView.model_validate(row) for row in rows]


@router.delete("/{resume_id}", status_code=204)
def delete_resume(resume_id: UUID, db: DB, user: CurrentUser):
    resumes.remove(db, user.id, str(resume_id))
