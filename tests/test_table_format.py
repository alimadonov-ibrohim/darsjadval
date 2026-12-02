"""Dars jadvali xabarlari zamonaviy jadval ko'rinishida yuboriladi."""

from __future__ import annotations

from datetime import date, time

from backend.app.schemas.schedule import DayScheduleDTO, LessonDTO, WeekScheduleDTO
from backend.app.services.schedule import ScheduleService


def _day(*, subject: str = "Matematika", room: str = "101") -> DayScheduleDTO:
    return DayScheduleDTO(
        class_name="9-A",
        date=date(2026, 11, 23),
        day_name="Dushanba",
        lessons=[
            LessonDTO(
                period=1,
                subject=subject,
                teacher="Karimova <M>",
                room=room,
                start_time=time(8, 0),
                end_time=time(8, 45),
            )
        ],
    )


def test_day_schedule_is_aligned_table() -> None:
    text = ScheduleService.format_day(_day())

    assert "<pre>" in text and "</pre>" in text
    assert "┌" in text and "└" in text
    assert "Fan" in text and "O'qituvchi" in text and "Xona" in text
    assert "Matematika" in text
    assert "08:00" in text
    assert "23.11.2026" in text
    assert "20-maktab" in text
    # O'qituvchi HTML uchun escape qilinadi, jadval esa o'qilishi oson bo'lib qoladi.
    assert "Karimova &lt;M&gt;" in text


def test_long_subject_is_truncated_but_table_stays_readable() -> None:
    text = ScheduleService.format_day(_day(subject="Juda uzun fan nomi bilan sinov"))
    assert "…" in text
    assert "<pre>" in text


def test_empty_day_still_renders_table() -> None:
    day = _day()
    day.lessons = []
    text = ScheduleService.format_day(day)
    assert "Darslar kiritilmagan" in text
    assert "└" in text


def test_week_schedule_is_table() -> None:
    week = WeekScheduleDTO(class_name="9-A", days=[_day(), _day(subject="Fizika")])
    text = ScheduleService.format_week(week)

    assert "HAFTALIK JADVAL" in text
    assert "<pre>" in text and "</pre>" in text
    assert "Birinchi dars" in text
    assert "Dushanba" in text
    assert "20-maktab" in text
