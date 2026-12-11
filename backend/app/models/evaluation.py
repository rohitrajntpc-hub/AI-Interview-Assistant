from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models import Base
from app.schemas.live import Source


class Evaluation(Base):
    __tablename__ = "evaluations"
    answer_id: Mapped[str] = mapped_column(ForeignKey("interview_answers.id", ondelete="CASCADE"), primary_key=True)
    rubric: Mapped[str] = mapped_column(String(15))
    source: Mapped[Source] = mapped_column(String(12))
    overall: Mapped[float] = mapped_column(Float)
    confidence: Mapped[float] = mapped_column(Float)
    assessment: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class FeedbackReport(Base):
    __tablename__ = "feedback_reports"
    interview_id: Mapped[str] = mapped_column(ForeignKey("interviews.id", ondelete="CASCADE"), primary_key=True)
    source: Mapped[Source] = mapped_column(String(12))
    summary: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
