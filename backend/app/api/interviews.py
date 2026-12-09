from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query

from app.api.auth import CurrentUser, DB
from app.schemas.interview import Dashboard, InterviewSummary, Role, Status
from app.services import history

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
def interview(interview_id: UUID, db: DB, user: CurrentUser) -> InterviewSummary:
    return InterviewSummary.model_validate(history.owned_interview(db, user.id, str(interview_id)))
