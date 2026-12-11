from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from langsmith import tracing_context
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.conversation import (
    ReplyKind,
    intent,
    memory,
    next_reply,
    side_reply,
    spoken,
)
from app.ai.provider import LLMProvider
from app.ai.workflow import Context, workflow
from app.core import settings
from app.core.personas import closing, find_persona
from app.models import User, new_id
from app.models.evaluation import FeedbackReport
from app.models.interview import Interview
from app.models.live import InterviewAnswer, InterviewQuestion, InterviewSession
from app.models.resume import Resume
from app.schemas.evaluation import AssessmentInput
from app.schemas.interview import InterviewSummary
from app.schemas.live import (
    AnswerInput,
    ConversationMessage,
    InterviewDetail,
    QuestionView,
)
from app.services.auth import now
from app.services.conversation import append_turn, transcript
from app.services.evaluation import assess, report_rows, save_evaluation, save_report
from app.services.history import owned_interview


def utc(value: datetime | None) -> datetime | None:
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value


def current_question(db: Session, row: InterviewSession) -> InterviewQuestion | None:
    return db.scalar(select(InterviewQuestion).where(InterviewQuestion.interview_id == row.interview_id,
                                                     InterviewQuestion.position == row.asked))


def view(db: Session, interview: Interview) -> InterviewDetail:
    row = db.get(InterviewSession, interview.id)
    active = interview.status == "active"
    question = current_question(db, row) if row is not None and active else None
    started = utc(row.started_at) if row else None
    count = db.scalar(select(func.count(InterviewAnswer.id)).join(InterviewQuestion).where(
        InterviewQuestion.interview_id == interview.id))
    messages = transcript(db, row) if row else []
    paused = utc(row.paused_at) if row else None
    return InterviewDetail(
        conversation=[ConversationMessage.model_validate(item) for item in messages],
        paused_at=paused if active else None,
        **InterviewSummary.model_validate(interview).model_dump(exclude={"source"}),
        source=row.source if row else settings.ai_mode, phase=row.phase if row else "profile_analysis",
        current_question=QuestionView.model_validate(question) if question else None,
        planned_questions=(row.asked + len(row.pending)) if row else 0,
        answered_questions=count or 0, started_at=started,
        ends_at=started + timedelta(minutes=interview.duration, seconds=row.paused_seconds) if started and row else None,
    )


def workflow_context(db: Session, interview: Interview, row: InterviewSession, user: User,
                     provider: LLMProvider) -> Context:
    def charge(tokens: int):
        if row.tokens + tokens > settings.max_ai_tokens:
            raise HTTPException(409, "This interview reached its AI budget. End the interview to keep completed answers.")
        row.tokens += tokens

    resume = db.get(Resume, interview.resume_id) if interview.resume_id else None
    return {
        "provider": provider, "role": interview.role, "level": interview.level,
        "interviewer_persona_id": interview.interviewer_persona_id,
        "difficulty": interview.difficulty, "duration": interview.duration, "language": user.profile.language,
        "resume": resume.details if resume and resume.user_id == user.id else None,
        "cap": settings.max_questions, "charge": charge, "asked_prompts": [], "memory_summary": [],
    }


def transition(db: Session, interview: Interview, row: InterviewSession, user: User, provider: LLMProvider,
               event: str, previous: dict | None = None, skip_follow_up: bool = False):
    if event != "complete" and row.source != provider.source:
        raise HTTPException(503, "Restore the original AI mode to continue this session.")
    context = workflow_context(db, interview, row, user, provider)
    if event == "answer":
        context["memory_summary"] = memory(transcript(db, row))
        context["asked_prompts"] = list(db.scalars(select(InterviewQuestion.prompt).where(
            InterviewQuestion.interview_id == interview.id
        ).order_by(InterviewQuestion.position)))
    try:
        with tracing_context(enabled=False):
            result = workflow.invoke({
                "event": event, "pending": row.pending, "asked": row.asked, "followups": row.followups,
                "previous": previous or {}, "skip_follow_up": skip_follow_up,
            }, context=context)
    except HTTPException:
        # Persist reserved tokens across failed attempts, before writing answers or questions.
        db.commit()
        raise
    row.phase = result["phase"]
    row.pending = result["pending"]
    row.asked = result["asked"]
    row.followups = result["followups"]
    following = result.get("current")
    if following:
        db.add(InterviewQuestion(interview_id=interview.id, position=row.asked, **following))
    if row.phase == "final_report":
        interview.status = "completed"
        interview.completed_at = now()


def start(db: Session, user: User, interview_id: str, provider: LLMProvider) -> InterviewDetail:
    interview = owned_interview(db, user.id, interview_id, lock=True)
    if interview.status != "ready":
        return view(db, interview)
    row = db.get(InterviewSession, interview.id)
    if row is None:
        row = InterviewSession(interview_id=interview.id, source=provider.source, phase="profile_analysis",
                               pending=[], asked=0, followups=0, tokens=0)
        db.add(row)
    transition(db, interview, row, user, provider, "start")
    row.started_at = now()
    interview.status = "active"
    question = current_question(db, row)
    if question:
        append_turn(row, [], question.id, ("question", spoken(question.prompt)))
    db.commit()
    return view(db, interview)


def score_answer(db: Session, user: User, interview: Interview, row: InterviewSession,
                 question: InterviewQuestion, answer: InterviewAnswer, provider: LLMProvider):
    if row.source != provider.source:
        raise HTTPException(503, "Restore the original AI mode to score this interview.")
    context = workflow_context(db, interview, row, user, provider)
    try:
        return assess(
            provider, AssessmentInput(prompt=question.prompt, category=question.category, answer=answer.text,
                                      mode=answer.mode, pause_seconds=answer.pause_seconds),
            charge=context["charge"],
            interview_context={key: context[key] for key in ("role", "level", "difficulty", "language")},
        )
    except HTTPException:
        db.commit()
        raise


def answer(db: Session, user: User, interview_id: str, payload: AnswerInput, provider: LLMProvider) -> InterviewDetail:
    interview = owned_interview(db, user.id, interview_id, lock=True)
    row = db.get(InterviewSession, interview.id)
    items = transcript(db, row) if row is not None else []
    request_id = str(payload.turn_id) if payload.turn_id else None
    if request_id and any(item["id"] == request_id for item in items):
        return view(db, interview)
    submitted_id = str(payload.question_id)
    submitted = db.scalar(select(InterviewAnswer).join(InterviewQuestion).where(
        InterviewQuestion.interview_id == interview.id, InterviewAnswer.question_id == submitted_id))
    if submitted and submitted.text == payload.text:
        return view(db, interview)
    if interview.status != "active" or row is None:
        raise HTTPException(409, "Start an active interview before answering.")
    started = utc(row.started_at)
    if started is None:
        raise HTTPException(409, "This interview has no start time. End it and start another session.")
    paused_at = utc(row.paused_at)
    if (paused_at or now()) >= started + timedelta(minutes=interview.duration, seconds=row.paused_seconds):
        raise HTTPException(409, "Time is up. End the interview to keep completed answers.")
    question = current_question(db, row)
    if not question or question.id != submitted_id:
        raise HTTPException(409, "This question has already changed. Reload the interview.")
    kind = intent(payload.text)
    persona = find_persona(interview.interviewer_persona_id)
    if paused_at and kind not in ("resume", "repeat", "disclosure", "pause"):
        raise HTTPException(409, "The interview is paused. Resume before answering.")
    if kind == "resume" and paused_at:
        row.paused_at = None
        row.paused_seconds += max(0, round((now() - paused_at).total_seconds()))
    if kind == "pause" and not paused_at:
        row.paused_at = now()

    if kind in ("hint", "clarification", "encouragement"):
        # Offer one chance to clarify. A second short answer advances normally.
        if any(item["speaker"] == "interviewer" and item["question_id"] == question.id
               and item["kind"] in {"hint", "clarification", "encouragement"} for item in items):
            kind = "answer"
    if kind != "answer":
        handle_conversation_action(db, interview, row, user, question, payload, provider, items, kind, request_id)
        return view(db, interview)

    if not row.pending:
        restore_missing_evaluations(db, user, interview, row, provider)
    response = InterviewAnswer(id=new_id(), question_id=question.id, text=payload.text, mode=payload.mode,
                               pause_seconds=min(payload.pause_seconds, interview.duration * 60))
    feedback = score_answer(db, user, interview, row, question, response, provider)
    previous = {"prompt": question.prompt, "category": question.category, "answer": payload.text,
                "is_follow_up": question.is_follow_up, "score": feedback.overall,
                "missing_concept": next(iter(feedback.assessment.missing_concepts), None)}
    transition(db, interview, row, user, provider, "answer", previous, payload.skip_follow_up)
    following = current_question(db, row) if interview.status == "active" else None
    reply: tuple[ReplyKind, str] = ("closing", closing(persona))
    if following:
        reply = next_reply(persona, items, payload.text, feedback.overall,
                           {"prompt": following.prompt, "category": following.category, "is_follow_up": following.is_follow_up},
                           question.category)
    append_turn(row, items, question.id, reply, candidate=payload.text, request_id=request_id)
    db.add(response)
    db.flush()
    save_evaluation(db, response.id, feedback)
    if interview.status == "completed":
        save_report(db, interview, row.source)
    db.commit()
    return view(db, interview)


def handle_conversation_action(db: Session, interview: Interview, row: InterviewSession, user: User,
                               question: InterviewQuestion, payload: AnswerInput, provider: LLMProvider,
                               items: list[dict], kind: ReplyKind, request_id: str | None):
    persona = find_persona(interview.interviewer_persona_id)
    if kind == "skip":
        transition(db, interview, row, user, provider, "answer", {}, True)
        following = current_question(db, row) if interview.status == "active" else None
        reply: tuple[ReplyKind, str] = ("closing", closing(persona))
        if following:
            reply = next_reply(persona, items, "", 0, {"prompt": following.prompt, "category": following.category,
                               "is_follow_up": False}, question.category, skipped=True)
        else:
            restore_missing_evaluations(db, user, interview, row, provider)
            save_report(db, interview, row.source)
    else:
        reply = (kind, side_reply(kind, persona, question.prompt))
    append_turn(row, items, question.id, reply, candidate=payload.text, request_id=request_id, candidate_kind=kind)
    db.commit()


def restore_missing_evaluations(db: Session, user: User, interview: Interview, row: InterviewSession,
                                provider: LLMProvider):
    db.flush()
    for question, response, score in report_rows(db, interview.id):
        if response and score is None:
            feedback = score_answer(db, user, interview, row, question, response, provider)
            save_evaluation(db, response.id, feedback)


def complete(db: Session, user: User, interview_id: str, provider: LLMProvider) -> InterviewDetail:
    interview = owned_interview(db, user.id, interview_id, lock=True)
    finished = interview.status == "completed"
    if finished and db.get(FeedbackReport, interview.id) is not None:
        return view(db, interview)
    row = db.get(InterviewSession, interview.id)
    if interview.status not in ("active", "completed") or row is None:
        raise HTTPException(409, "Start the interview before ending it.")
    restore_missing_evaluations(db, user, interview, row, provider)
    if not finished:
        items = transcript(db, row)
        transition(db, interview, row, user, provider, "complete")
        append_turn(row, items, None, ("closing", closing(find_persona(interview.interviewer_persona_id))))
    save_report(db, interview, row.source)
    db.commit()
    return view(db, interview)
