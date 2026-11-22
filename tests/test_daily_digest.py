"""Har kuni 06:00 da bugungi jadvalni avtomatik yuborish."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select

from backend.app.db.models import Notification, User
from backend.app.services.imports import commit_import, parse_text
from backend.app.services.notifications import DailyDigestService
from backend.app.services.users import UserService

ZONE = ZoneInfo("Asia/Tashkent")
MORNING = datetime(2026, 11, 23, 6, 1, tzinfo=ZONE)  # Dushanba, 06:01


async def _prepare(session, telegram_id: int = 3001, class_name: str = "7-A") -> User:
    preview = parse_text("Sinf: 7-A\nDushanba:\n1. Matematika — 08:00\n2. Ingliz tili — 08:55\n")
    await commit_import(session, preview, admin_id=1)
    return await UserService.register(
        session, telegram_id=telegram_id, first_name="Ali", last_name="Valiyev", class_name=class_name
    )


async def test_digest_planned_once_and_deduped(session) -> None:
    await _prepare(session)

    items = await DailyDigestService.plan(session, now=MORNING)
    assert len(items) == 1
    assert items[0]["telegram_id"] == 3001
    assert "BUGUNGI DARSLAR" in items[0]["text"]
    assert "Matematika" in items[0]["text"]
    assert "Ingliz tili" in items[0]["text"]
    assert "7-A" in items[0]["text"]

    again = await DailyDigestService.plan(session, now=MORNING)
    assert again == []

    records = await session.scalars(select(Notification))
    assert len(records.all()) == 1


async def test_outside_window_not_planned(session) -> None:
    await _prepare(session)
    assert await DailyDigestService.plan(session, now=MORNING.replace(hour=5, minute=59)) == []
    assert await DailyDigestService.plan(session, now=MORNING.replace(hour=12)) == []


async def test_window_allows_late_start(session) -> None:
    await _prepare(session, telegram_id=3002)
    late = MORNING.replace(hour=6, minute=45)
    items = await DailyDigestService.plan(session, now=late)
    assert len(items) == 1
    assert items[0]["telegram_id"] == 3002


async def test_ineligible_users_skipped(session) -> None:
    blocked = await _prepare(session, telegram_id=3011)
    blocked.is_blocked = True

    no_reminders = await UserService.register(
        session, telegram_id=3012, first_name="O'ch", last_name="Og'li", class_name="7-A"
    )
    no_reminders.reminders_enabled = False

    no_class = await UserService.register(
        session, telegram_id=3013, first_name="Sinf", last_name="Siz", class_name="7-A"
    )
    no_class.class_name = None
    await session.flush()

    assert await DailyDigestService.plan(session, now=MORNING) == []


async def test_custom_time_configurable(session) -> None:
    await _prepare(session, telegram_id=3021)
    at_eight = MORNING.replace(hour=8, minute=0)
    assert await DailyDigestService.plan(session, now=at_eight) == []
    items = await DailyDigestService.plan(session, now=at_eight, hour=8, minute=0, window_minutes=10)
    assert len(items) == 1
