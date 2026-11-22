"""Vaqt bilan ishlash yordamchilari."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from ..core.constants import DAYS_UZ

UTC = timezone.utc


def utcnow() -> datetime:
    """Naive UTC vaqt (bazada barcha created_at shunday saqlanadi)."""
    return datetime.now(UTC).replace(tzinfo=None)


def zone(tz_name: str) -> ZoneInfo:
    return ZoneInfo(tz_name)


def local_now(tz_name: str = "Asia/Tashkent") -> datetime:
    return datetime.now(zone(tz_name))


def local_today(tz_name: str = "Asia/Tashkent") -> date:
    return local_now(tz_name).date()


def day_of_week(value: date) -> int:
    """1 = Dushanba ... 6 = Shanba, 7 = Yakshanba."""
    return value.isoweekday()


def is_school_day(value: date) -> bool:
    return day_of_week(value) <= 6


def next_school_day(value: date) -> date:
    candidate = value + timedelta(days=1)
    while not is_school_day(candidate):
        candidate += timedelta(days=1)
    return candidate


def shift_date(value: date, days: int) -> date:
    return value + timedelta(days=days)


def format_time(value: time) -> str:
    return value.strftime("%H:%M")


def day_name(value: int | date, tz_name: str = "Asia/Tashkent") -> str:
    index = day_of_week(value) if isinstance(value, date) else value
    return DAYS_UZ.get(index, "Noma'lum")
