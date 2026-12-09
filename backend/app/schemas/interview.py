from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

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
    overall: float | None = None
    created_at: datetime
    completed_at: datetime | None = None


class Dashboard(BaseModel):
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
