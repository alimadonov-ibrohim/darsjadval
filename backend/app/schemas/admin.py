"""Admin API sxemalari."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field


class ClassCreateRequest(BaseModel):
    grade: int = Field(ge=5, le=11)
    letters: list[str] = Field(min_length=1, max_length=3)
    is_active: bool = True


class ClassToggleRequest(BaseModel):
    is_active: bool | None = None
    name: str | None = Field(default=None, min_length=3, max_length=8)


class BlockRequest(BaseModel):
    blocked: bool


class ClassChangeReview(BaseModel):
    approve: bool
    note: str = ""


class GradeImportRequest(BaseModel):
    class_name: str = Field(min_length=3, max_length=8)
    subject: str = Field(min_length=1, max_length=150)
    value: int = Field(ge=1, le=5)
    grade_date: date | None = None
    quarter: int | None = Field(default=None, ge=1, le=4)
    kind: str = "current"


class HomeworkImportRequest(BaseModel):
    class_name: str = Field(min_length=3, max_length=8)
    subject: str = Field(min_length=1, max_length=150)
    title: str = Field(min_length=1, max_length=500)
    description: str = ""
    due_date: date | None = None


class ChangeClassRequest(BaseModel):
    class_name: str = Field(min_length=3, max_length=8)


class AnnouncementCreate(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    target_class_name: str | None = None


class ImportCommitRequest(BaseModel):
    preview_id: int


class SettingRequest(BaseModel):
    key: str = Field(min_length=1, max_length=64)
    value: dict
