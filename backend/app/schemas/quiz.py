from __future__ import annotations

from pydantic import BaseModel, Field


class QuizGenerateRequest(BaseModel):
    class_name: str = Field(min_length=3, max_length=8)
    subjects: list[str] | None = None


class QuizSubmitRequest(BaseModel):
    answers: dict[str, int] = Field(default_factory=dict)
