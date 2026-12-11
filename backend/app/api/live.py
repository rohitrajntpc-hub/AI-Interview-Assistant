import asyncio
import json
import re
from collections.abc import AsyncIterator
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse

from app.ai.questions import build_plan, resume_context
from app.api.auth import DB, CurrentUser
from app.api.resumes import Provider
from app.core import settings
from app.core.personas import choose_persona
from app.core.rate_limit import RateLimiter
from app.schemas.interview import InterviewCreate
from app.schemas.live import AnswerInput, GeneratedQuestions, InterviewDetail
from app.services import live, resumes
from app.services.history import owned_interview

router = APIRouter(tags=["interview sessions"])
ai_limit = Depends(RateLimiter(35, 60))


@router.post("/interviews/{interview_id}/start", dependencies=[ai_limit])
def start(interview_id: UUID, db: DB, user: CurrentUser, provider: Provider) -> InterviewDetail:
    return live.start(db, user, str(interview_id), provider)


def answer_event(event: str, data: object) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post("/interviews/{interview_id}/answer", dependencies=[ai_limit], response_model=InterviewDetail,
             responses={200: {"content": {"text/event-stream": {}}}})
def answer(interview_id: UUID, payload: AnswerInput, db: DB, user: CurrentUser, provider: Provider,
           request: Request) -> InterviewDetail | StreamingResponse:
    interview_key = str(interview_id)
    types = {value.split(";", 1)[0].strip() for value in request.headers.get("accept", "").split(",")}
    if "text/event-stream" not in types:
        return live.answer(db, user, interview_key, payload, provider)
    if payload.turn_id is None:
        raise HTTPException(422, "A turn ID is required to stream an answer.")
    owned_interview(db, user.id, interview_key)

    async def events() -> AsyncIterator[str]:
        yield answer_event("working", {})
        try:
            detail = await run_in_threadpool(live.answer, db, user, interview_key, payload, provider)
        except HTTPException as error:
            yield answer_event("error", {"status": error.status_code, "detail": error.detail})
            return

        turns = detail.conversation
        if len(turns) >= 2 and turns[-2].id == str(payload.turn_id) and turns[-1].spoken_text:
            for sentence in re.split(r"(?<=[.!?])\s+", turns[-1].spoken_text):
                yield answer_event("sentence", sentence)
                await asyncio.sleep(0.09)
        yield answer_event("complete", detail.model_dump(mode="json"))

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-store, no-transform", "X-Accel-Buffering": "no"})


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
