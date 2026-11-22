"""Jadval sxemalari."""

from __future__ import annotations

from datetime import date, time

from pydantic import BaseModel


class BellDTO(BaseModel):
    period: int
    start_time: time
    end_time: time
    break_after_minutes: int = 0


class LessonDTO(BaseModel):
    period: int
    subject: str
    teacher: str = ""
    room: str = ""
    start_time: time
    end_time: time
    topic: str | None = None
    homework: str | None = None


class DayScheduleDTO(BaseModel):
    class_name: str
    date: date
    day_name: str
    lessons: list[LessonDTO]


class WeekScheduleDTO(BaseModel):
    class_name: str
    days: list[DayScheduleDTO]


class NextLessonDTO(BaseModel):
    class_name: str
    date: date
    lesson: LessonDTO
    seconds_until: int
    status: str = "upcoming"
