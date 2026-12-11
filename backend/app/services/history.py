from fastapi import HTTPException
from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session
from sqlalchemy.sql import ColumnElement

from app.core import settings
from app.models.interview import Interview
from app.schemas.interview import Dashboard, InterviewSummary


def owned_interview(db: Session, user_id: str, interview_id: str, *, lock: bool = False) -> Interview:
    query = select(Interview).where(Interview.user_id == user_id, Interview.id == interview_id)
    interview = db.scalar(query.with_for_update() if lock else query)
    if not interview:
        raise HTTPException(404, "Interview not found.")
    return interview


def list_interviews(db: Session, user_id: str, *, role=None, status=None, search=None,
                    sort="newest", offset=0, limit=50) -> list[Interview]:
    query = select(Interview).where(Interview.user_id == user_id)
    if role:
        query = query.where(Interview.role == role)
    if status:
        query = query.where(Interview.status == status)
    if search and search.strip():
        term = search.strip()
        query = query.where(or_(*(column.icontains(term, autoescape=True)
                                 for column in (Interview.role, Interview.level, Interview.difficulty))))
    ordering: dict[str, ColumnElement] = {
        "newest": Interview.created_at.desc(),
        "oldest": Interview.created_at.asc(),
        "score": Interview.overall.desc().nulls_last(),
    }
    return list(db.scalars(query.order_by(ordering[sort], Interview.id.desc()).offset(offset).limit(limit)))


def dashboard(db: Session, user_id: str) -> Dashboard:
    total, completed, active, score = db.execute(select(
        func.count(Interview.id),
        func.sum(case((Interview.status == "completed", 1), else_=0)),
        func.sum(case((Interview.status == "active", 1), else_=0)),
        func.avg(case((Interview.source == settings.ai_mode, Interview.overall), else_=None)),
    ).where(Interview.user_id == user_id)).one()
    trend = list(db.scalars(select(Interview).where(
        Interview.user_id == user_id, Interview.status == "completed", Interview.overall.is_not(None),
        Interview.source == settings.ai_mode,
    ).order_by(Interview.completed_at.desc(), Interview.id.desc()).limit(10)))
    return Dashboard(
        source=settings.ai_mode, total=total, completed=completed or 0, active=active or 0,
        average_score=round(score, 1) if score is not None else None,
        recent=[InterviewSummary.model_validate(row) for row in list_interviews(db, user_id, limit=5)],
        trend=[InterviewSummary.model_validate(row) for row in reversed(trend)],
    )
