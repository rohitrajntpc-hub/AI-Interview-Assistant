from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.ai.conversation import ReplyKind
from app.core import Source as Source
from app.schemas.interview import InterviewSummary

Category = Literal["intro", "technical", "dsa", "project", "behavioral", "situational", "hr"]
Prompt = Annotated[str, StringConstraints(strip_whitespace=True, min_length=12, max_length=650)]


class QuestionPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    prompts: list[Prompt] = Field(min_length=1, max_length=23)

    @field_validator("prompts")
    @classmethod
    def distinct_prompts(cls, value: list[str]) -> list[str]:
        if len({prompt.casefold() for prompt in value}) != len(value):
            raise ValueError("Question prompts must be distinct")
        return value


class FollowUp(BaseModel):
    model_config = ConfigDict(extra="forbid")
    prompt: Prompt


class QuestionView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    position: int
    category: Category
    prompt: Prompt
    is_follow_up: bool


class ConversationMessage(BaseModel):
    id: str
    speaker: Literal["candidate", "interviewer"]
    text: str | None = None
    spoken_text: str | None = None
    kind: ReplyKind
    created_at: datetime
    question_id: str | None = None


class InterviewDetail(InterviewSummary):
    conversation: list[ConversationMessage] = Field(default_factory=list)
    paused_at: datetime | None = None
    source: Source
    phase: str
    current_question: QuestionView | None
    planned_questions: int
    answered_questions: int
    started_at: datetime | None
    ends_at: datetime | None


class AnswerInput(BaseModel):
    question_id: UUID
    turn_id: UUID | None = None
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=3200)]
    mode: Literal["text", "voice"] = "text"
    pause_seconds: float = Field(default=0, ge=0, le=1800, allow_inf_nan=False)
    skip_follow_up: bool = False

    @model_validator(mode="after")
    def normalize_mode(self):
        if self.mode == "text":
            self.pause_seconds = 0
        return self


class GeneratedQuestions(BaseModel):
    source: Source
    questions: list[dict[str, str]]
