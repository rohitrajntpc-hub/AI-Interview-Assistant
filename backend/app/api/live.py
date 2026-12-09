from uuid import UUID

from fastapi import APIRouter, Depends

from app.ai.questions import build_plan, resume_context
from app.api.auth import CurrentUser, DB
from app.api.resumes import Provider
from app.core import settings
from app.core.personas import choose_persona
from app.core.rate_limit import RateLimiter
from app.schemas.interview import InterviewCreate
from app.schemas.live import AnswerInput, GeneratedQuestions, InterviewDetail
from app.services import live, resumes

router = APIRouter(tags=["interview sessions"])
ai_limit = Depends(RateLimiter(35, 60))


@router.post("/interviews/{interview_id}/start", dependencies=[ai_limit])
def start(interview_id: UUID, db: DB, user: CurrentUser, provider: Provider) -> InterviewDetail:
    return live.start(db, user, str(interview_id), provider)


@router.post("/interviews/{interview_id}/answer", dependencies=[ai_limit])
def answer(interview_id: UUID, payload: AnswerInput, db: DB, user: CurrentUser, provider: Provider) -> InterviewDetail:
    return live.answer(db, user, str(interview_id), payload, provider)


@router.post("/interviews/{interview_id}/complete", dependencies=[ai_limit])
def complete(interview_id: UUID, db: DB, user: CurrentUser, provider: Provider) -> InterviewDetail:
    return live.complete(db, user, str(interview_id), provider)


@router.post("/ai/generate-questions", dependencies=[ai_limit])
def generate_questions(payload: InterviewCreate, db: DB, user: CurrentUser, provider: Provider) -> GeneratedQuestions:
    resume = resumes.owned_resume(db, user.id, str(payload.resume_id)) if payload.resume_id else None
    selected = choose_persona(payload.interviewer_persona_id, user.profile.default_interviewer_persona)
    profile = {**payload.model_dump(exclude={"resume_id", "interviewer_persona_id"}), "language": user.profile.language,
               "interviewer_persona_id": selected,
               "resume": resume_context(resume.details if resume else None)}
    plan = build_plan(provider, profile, settings.max_questions)
    return GeneratedQuestions(source=provider.source, questions=[
        {"category": item["category"], "prompt": item["prompt"]} for item in plan
    ])
