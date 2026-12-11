from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query

from app.api.auth import DB, CurrentUser
from app.core.personas import choose_persona
from app.models.interview import Interview
from app.schemas.interview import (
    Dashboard,
    InterviewCreate,
    InterviewSummary,
    Role,
    Status,
)
from app.schemas.live import InterviewDetail
from app.services import history, live, resumes
from app.services.storage import lock_owner

router = APIRouter(tags=["interviews"])


@router.get("/dashboard")
def dashboard(db: DB, user: CurrentUser) -> Dashboard:
    return history.dashboard(db, user.id)


@router.get("/interviews")
def interviews(
    db: DB, user: CurrentUser, role: Role | None = None, status: Status | None = None,
    search: Annotated[str | None, Query(max_length=80)] = None,
    sort: Literal["newest", "oldest", "score"] = "newest",
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[InterviewSummary]:
    rows = history.list_interviews(db, user.id, role=role, status=status, search=search,
                                  sort=sort, offset=offset, limit=limit)
    return [InterviewSummary.model_validate(row) for row in rows]


@router.get("/interviews/{interview_id}")
def interview(interview_id: UUID, db: DB, user: CurrentUser) -> InterviewDetail:
    return live.view(db, history.owned_interview(db, user.id, str(interview_id)))


@router.post("/interviews/create", status_code=201)
def create_interview(payload: InterviewCreate, db: DB, user: CurrentUser) -> InterviewSummary:
    resume_id = str(payload.resume_id) if payload.resume_id else None
    lock_owner(db, user.id)
    if resume_id:
        resumes.owned_resume(db, user.id, resume_id)
    selected = choose_persona(payload.interviewer_persona_id, user.profile.default_interviewer_persona)
    row = Interview(user_id=user.id, resume_id=resume_id, interviewer_persona_id=selected,
                    **payload.model_dump(exclude={"resume_id", "interviewer_persona_id"}))
    db.add(row)
    db.commit()
    return InterviewSummary.model_validate(row)
