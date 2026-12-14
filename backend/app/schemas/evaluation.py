from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.schemas.interview import InterviewSummary
from app.schemas.live import Category, Prompt, Source

Score = Annotated[float, Field(ge=0, le=10, allow_inf_nan=False, strict=True)]
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]
CandidateAnswer = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=3200)]


class TechnicalScores(BaseModel):
    model_config = ConfigDict(extra="forbid")
    technical_accuracy: Score
    relevance: Score
    communication: Score
    problem_solving: Score
    conceptual_understanding: Score
    completeness: Score


class BehaviorScores(BaseModel):
    model_config = ConfigDict(extra="forbid")
    situation_context: Score
    task_ownership: Score
    action_quality: Score
    result_evidence: Score
    reflection: Score
    communication: Score


class Assessment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    correct_answer_summary: str = Field(min_length=1, max_length=850)
    missing_concepts: list[Short] = Field(max_length=8)
    strengths: list[Short] = Field(max_length=8)
    weaknesses: list[Short] = Field(max_length=8)
    suggestions: list[Short] = Field(max_length=8)


class TechnicalAssessment(Assessment):
    scores: TechnicalScores


class BehaviorAssessment(Assessment):
    scores: BehaviorScores


class AssessmentInput(BaseModel):
    prompt: Prompt
    category: Category
    answer: CandidateAnswer
    mode: Literal["text", "voice"] = "text"
    pause_seconds: float = Field(default=0, ge=0, le=1800, allow_inf_nan=False)


class EvaluationFeedback(BaseModel):
    source: Source
    rubric: Literal["technical", "behavioral"]
    overall: Score
    confidence: Score
    confidence_label: Literal["estimated"] = "estimated"
    assessment: TechnicalAssessment | BehaviorAssessment


class OverallMetrics(BaseModel):
    technical: Score | None = None
    communication: Score | None = None
    problem_solving: Score | None = None
    confidence: Score | None = None


class ReportSummary(BaseModel):
    metrics: OverallMetrics
    strengths: list[str]
    weaknesses: list[str]
    learning_topics: list[str]
    next_steps: list[str]


class ReportQuestion(BaseModel):
    position: int
    category: Category
    prompt: str
    answer: str | None
    mode: Literal["text", "voice"] | None
    evaluation: EvaluationFeedback | None


class PreviousAttempt(BaseModel):
    id: str
    completed_at: datetime
    overall: Score
    metrics: OverallMetrics


class ReportDetail(InterviewSummary):
    previous_attempt: PreviousAttempt | None = None
    source: Source
    answered_questions: int
    closing_message: str
    summary: ReportSummary
    questions: list[ReportQuestion]


class FeedbackRequest(BaseModel):
    interview_id: UUID
