"""Foydalanuvchi sxemalari."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class UserDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    telegram_id: int
    username: str | None = None
    first_name: str
    last_name: str
    class_name: str | None = None
    class_grade: int | None = None
    class_letter: str | None = None
    is_admin: bool = False
    is_blocked: bool = False
    reminders_enabled: bool = True
    reminder_minutes: int = 10
    emaktab_connected: bool = False
    created_at: datetime | None = None

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()


class ProfileUpdateRequest(BaseModel):
    first_name: str | None = Field(default=None, min_length=2, max_length=100)
    last_name: str | None = Field(default=None, min_length=2, max_length=100)
