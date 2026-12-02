"""Yakshanba kuni «Bugungi darslar» dam olish xabarini ko'rsatishi kerak."""

from __future__ import annotations

from datetime import date
from unittest.mock import MagicMock

from bot.handlers.user import schedule as handler


def _frozen(day: date):
    return lambda tz_name="Asia/Tashkent": day


def test_rest_day_text_only_on_sunday(monkeypatch) -> None:
    # 2026-11-22 — yakshanba, 2026-11-21 — shanba (o'quv kuni).
    monkeypatch.setattr(handler, "local_today", _frozen(date(2026, 11, 22)))
    assert handler._rest_day_text() == handler.WEEKEND_TEXT
    assert "dam olish kuni" in handler.WEEKEND_TEXT

    monkeypatch.setattr(handler, "local_today", _frozen(date(2026, 11, 21)))
    assert handler._rest_day_text() is None


async def test_today_button_does_not_query_schedule_on_sunday(monkeypatch) -> None:
    sent: list[str] = []

    async def fake_answer(target, text, **kwargs):
        sent.append(text)

    async def fake_student(target, session):
        return MagicMock(class_name="7-A")

    async def must_not_run(*args, **kwargs):
        raise AssertionError("Yakshanba kuni jadval so'ralmasligi kerak")

    monkeypatch.setattr(handler, "local_today", _frozen(date(2026, 11, 22)))
    monkeypatch.setattr(handler, "_student", fake_student)
    monkeypatch.setattr(handler, "answer", fake_answer)
    monkeypatch.setattr(handler.ScheduleService, "today", must_not_run)

    await handler._show_day(MagicMock(), MagicMock(), tomorrow=False)

    assert sent == [handler.WEEKEND_TEXT]
