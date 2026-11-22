"""Eslatma rejalashtirish va dublikat nazorati."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from backend.app.db.models import User
from backend.app.services.imports import commit_import, parse_text
from backend.app.services.notifications import ReminderService
from backend.app.services.users import UserService

TARGET = datetime(2026, 11, 23, 7, 55, tzinfo=ZoneInfo("Asia/Tashkent"))  # Dushanba


class FrozenDatetime(datetime):
    @classmethod
    def now(cls, tz=None):
        return TARGET


async def test_reminder_plan_and_dedupe(session, monkeypatch) -> None:
    preview = parse_text("Sinf: 7-A\nDushanba:\n1. Matematika — 08:00\n")
    await commit_import(session, preview, admin_id=1)
    user = await UserService.register(
        session, telegram_id=3001, first_name="Ali", last_name="Valiyev", class_name="7-A"
    )
    user.reminder_minutes = 5
    await session.flush()

    monkeypatch.setattr("backend.app.services.notifications.datetime", FrozenDatetime)
    first = await ReminderService.plan(session, check_seconds=300, tz_name="Asia/Tashkent")
    assert len(first) == 1
    assert first[0]["telegram_id"] == 3001
    assert "Matematika" in first[0]["text"]

    second = await ReminderService.plan(session, check_seconds=300, tz_name="Asia/Tashkent")
    assert second == []  # bir dars uchun faqat bir marta
