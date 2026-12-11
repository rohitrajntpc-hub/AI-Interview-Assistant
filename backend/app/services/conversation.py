from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.conversation import ReplyKind, spoken
from app.models import new_id
from app.models.live import InterviewAnswer, InterviewQuestion, InterviewSession
from app.services.auth import now


def transcript(db: Session, session: InterviewSession) -> list[dict]:
    if session.conversation:
        return list(session.conversation)
    # Legacy sessions have questions and answers but predate spoken turns.
    pairs = db.execute(
        select(InterviewQuestion, InterviewAnswer)
        .outerjoin(InterviewAnswer, InterviewAnswer.question_id == InterviewQuestion.id)
        .where(InterviewQuestion.interview_id == session.interview_id)
        .order_by(InterviewQuestion.position)
    )
    items = []
    for question, answer in pairs:
        items.append({
            "id": question.id, "speaker": "interviewer", "spoken_text": spoken(question.prompt),
            "kind": "follow_up" if question.is_follow_up else "question",
            "created_at": question.created_at.isoformat(), "question_id": question.id,
        })
        if answer:
            items.append({
                "id": answer.id, "speaker": "candidate", "text": answer.text, "kind": "answer",
                "created_at": answer.created_at.isoformat(), "question_id": question.id,
            })
    return items


def append_turn(session: InterviewSession, items: list[dict], question_id: str | None,
                reply: tuple[ReplyKind, str], *, candidate: str | None = None,
                request_id: str | None = None, candidate_kind: ReplyKind = "answer"):
    stamp = now().isoformat()
    if candidate is not None:
        items.append({"id": request_id or new_id(), "speaker": "candidate", "text": candidate,
                      "kind": candidate_kind, "question_id": question_id, "created_at": stamp})
    kind, text = reply
    items.append({"id": new_id(), "speaker": "interviewer", "spoken_text": spoken(text),
                  "kind": kind, "question_id": question_id, "created_at": stamp})
    session.conversation = items
