from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

from app.api.auth import DB, CurrentUser
from app.api.live import ai_limit
from app.api.resumes import Provider
from app.schemas.evaluation import (
    AssessmentInput,
    EvaluationFeedback,
    FeedbackRequest,
    ReportDetail,
)
from app.schemas.interview import InterviewSummary, Role
from app.services import evaluation, history, live, reports
from app.services.storage import lock_owner

router = APIRouter(tags=["feedback reports"])


@router.get("/reports")
def list_reports(
    db: DB, user: CurrentUser, role: Role | None = None,
    search: Annotated[str | None, Query(max_length=80)] = None,
    sort: Literal["newest", "oldest", "score"] = "newest",
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[InterviewSummary]:
    return [InterviewSummary.model_validate(row) for row in history.list_interviews(
        db, user.id, role=role, status="completed", search=search, sort=sort, offset=offset, limit=limit)]


@router.get("/reports/{report_id}")
def get_report(report_id: UUID, db: DB, user: CurrentUser) -> ReportDetail:
    return reports.detail(db, user.id, str(report_id))


@router.get("/reports/{report_id}/pdf", response_class=FileResponse)
def get_pdf(report_id: UUID, db: DB, user: CurrentUser):
    lock_owner(db, user.id)
    report = reports.detail(db, user.id, str(report_id))
    path = reports.pdf_file(user.id, report)
    return FileResponse(path, media_type="application/pdf", filename=f"interview-feedback-{report.id}.pdf",
                        headers={"Cache-Control": "private, no-store"})


@router.post("/ai/evaluate-answer", dependencies=[ai_limit])
def evaluate_answer(payload: AssessmentInput, user: CurrentUser, provider: Provider) -> EvaluationFeedback:
    return evaluation.assess(provider, payload)


@router.post("/ai/generate-feedback", dependencies=[ai_limit])
def generate_feedback(payload: FeedbackRequest, db: DB, user: CurrentUser, provider: Provider) -> ReportDetail:
    interview = history.owned_interview(db, user.id, str(payload.interview_id))
    if interview.status != "completed":
        raise HTTPException(409, "Complete the interview before generating feedback.")
    live.complete(db, user, interview.id, provider)
    return reports.detail(db, user.id, interview.id)
