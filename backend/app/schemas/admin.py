"""Admin API sxemalari."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ClassCreateRequest(BaseModel):
    grade: int = Field(ge=5, le=11)
    letters: list[str] = Field(min_length=1, max_length=3)
    is_active: bool = True


class ClassToggleRequest(BaseModel):
    is_active: bool


class BlockRequest(BaseModel):
    blocked: bool


class ClassChangeReview(BaseModel):
    approve: bool
    note: str = ""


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
