from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.core import Source

Item = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=280)]


class ResumeDetails(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(default=None, max_length=120)
    education: list[Item] = Field(max_length=20)
    skills: list[Item] = Field(max_length=40)
    projects: list[Item] = Field(max_length=20)
    experience: list[Item] = Field(max_length=20)
    languages: list[Item] = Field(max_length=20)


class ResumeView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    filename: str
    created_at: datetime
    source: Source
    details: ResumeDetails
