"""Maktab nomi barcha bot xabarlarida «20-maktab» ko'rinadi."""

from __future__ import annotations

from datetime import date, time
from unittest.mock import MagicMock

from backend.app.core.config import get_settings
from backend.app.schemas.schedule import DayScheduleDTO, LessonDTO, NextLessonDTO
from backend.app.services.schedule import ScheduleService
from bot.utils import helpers


def test_school_name_setting() -> None:
    assert get_settings().school_name == "20-maktab"
    assert helpers.school_name() == "20-maktab"


async def test_main_menu_shows_school_name(monkeypatch) -> None:
    sent: list[str] = []

    async def fake_answer(target, text, **kwargs):
        sent.append(text)

    monkeypatch.setattr(helpers, "answer", fake_answer)
    user = MagicMock(first_name="Ali", class_name="7-A")

    await helpers.show_main_menu(MagicMock(), user)

    assert "20-maktab" in sent[0]


def test_schedule_messages_show_school_name() -> None:
    lesson = LessonDTO(
        period=1,
        subject="Matematika",
        start_time=time(8, 0),
        end_time=time(8, 45),
    )
    day = DayScheduleDTO(
        class_name="7-A",
        date=date(2026, 11, 23),
        day_name="Dushanba",
        lessons=[lesson],
    )
    assert "20-maktab" in ScheduleService.format_day(day)
    assert "20-maktab" in ScheduleService.format_day(day, title="ERTANGI DARSLAR")

    nxt = NextLessonDTO(class_name="7-A", date=day.date, lesson=lesson, seconds_until=600)
    assert "20-maktab" in ScheduleService.format_next(nxt)
