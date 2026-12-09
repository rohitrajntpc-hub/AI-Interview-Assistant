from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, field_validator

from app.core.personas import DEFAULT_PERSONA, PersonaId, PersonaPreference

Role = Literal["Python", "Java", "C++", "Full Stack", "Frontend", "Backend", "Data Analyst",
               "ML Engineer", "GenAI Engineer", "Software Engineer"]
Level = Literal["Entry", "Mid", "Senior"]
Difficulty = Literal["Easy", "Medium", "Hard"]
Status = Literal["ready", "active", "completed"]


class InterviewSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    role: Role
    level: Level
    difficulty: Difficulty
    duration: int
    status: Status
    resume_id: str | None = None
    interviewer_persona_id: PersonaId = DEFAULT_PERSONA
    overall: float | None = None
    source: Literal["mock", "openai"] | None = None
    created_at: datetime
    completed_at: datetime | None = None


    @field_validator("created_at", "completed_at", mode="after")
    @classmethod
    def utc_timestamp(cls, value: datetime | None) -> datetime | None:
        return value.replace(tzinfo=timezone.utc) if value is not None and value.tzinfo is None else value


class Dashboard(BaseModel):
    source: Literal["mock", "openai"]
    total: int
    completed: int
    active: int
    average_score: float | None
    recent: list[InterviewSummary]
    trend: list[InterviewSummary]


class InterviewCreate(BaseModel):
    role: Role
    level: Level
    difficulty: Difficulty
    duration: Literal[10, 15, 20, 30, 45]
    resume_id: UUID | None = None
    interviewer_persona_id: PersonaPreference | None = None
