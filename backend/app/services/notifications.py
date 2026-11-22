"""Dars eslatmalarini rejalashtirish va takrorlanishning oldini olish."""

from __future__ import annotations

import logging
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.text import esc
from ..db.models import Notification, User
from ..repositories import misc as misc_repo
from .schedule import ScheduleService

log = logging.getLogger(__name__)


class ReminderService:
    @staticmethod
    async def plan(
        session: AsyncSession,
        *,
        check_seconds: int = 30,
        tz_name: str = "Asia/Tashkent",
    ) -> list[dict]:
        """Yuborishga tayyor eslatmalar ro'yxati (faqat yozib olish, jo'natish bot vazifasi)."""
        zone = ZoneInfo(tz_name)
        now = datetime.now(zone)
        users = list(
            (
                await session.scalars(
                    select(User).where(
                        User.is_blocked.is_(False),
                        User.reminders_enabled.is_(True),
                        User.class_name.is_not(None),
                    )
                )
            ).all()
        )
        planned: list[dict] = []
        for user in users:
            try:
                schedule = await ScheduleService.day(session, user.class_name or "", now.date())
            except Exception as exc:  # pragma: no cover
                log.warning("Eslatma uchun jadval olinmadi: %s", exc)
                continue
            for lesson in schedule.lessons:
                start = datetime.combine(now.date(), lesson.start_time, zone)
                offset = user.reminder_minutes
                target = start - timedelta(minutes=offset)
                delta = (target - now).total_seconds()
                if not 0 <= delta <= check_seconds:
                    continue
                dedupe = f"reminder:{user.telegram_id}:{now.date().isoformat()}:{lesson.period}:{offset}"
                notification = await misc_repo.add_notification(
                    session,
                    user_id=user.id,
                    kind="reminder",
                    title=f"{lesson.subject} — {lesson.start_time.strftime('%H:%M')}",
                    body=(
                        f"🔔 <b>{esc(lesson.subject)}</b> darsi {offset} daqiqadan keyin boshlanadi.\n"
                        f"🕐 {lesson.start_time.strftime('%H:%M')} · 🚪 {esc(lesson.room or '—')}"
                    ),
                    dedupe_key=dedupe,
                    lesson_date=now.date(),
                    offset_minutes=offset,
                )
                if notification:
                    planned.append(
                        {
                            "telegram_id": user.telegram_id,
                            "text": notification.body,
                            "notification_id": notification.id,
                        }
                    )
        return planned


class DailyDigestService:
    """Har kuni ertalab bugungi jadvalni tayyorlaydi (jo'natish bot vazifasi).

    Bir kunda bir martadan ko'p yubormaslik ``notifications.dedupe_key``
    orqali ta'minlanadi — bot qayta ishga tushsa ham takror xabar ketmaydi.
    """

    @staticmethod
    async def plan(
        session: AsyncSession,
        *,
        tz_name: str = "Asia/Tashkent",
        hour: int = 6,
        minute: int = 0,
        window_minutes: int = 60,
        now: datetime | None = None,
    ) -> list[dict]:
        zone = ZoneInfo(tz_name)
        current = now or datetime.now(zone)
        if current.tzinfo is None:
            current = current.replace(tzinfo=zone)
        else:
            current = current.astimezone(zone)

        hour = min(23, max(0, int(hour)))
        minute = min(59, max(0, int(minute)))
        window = min(24 * 60, max(0, int(window_minutes)))
        target = datetime.combine(current.date(), time(hour, minute), zone)
        minutes_after = (current - target).total_seconds() / 60
        if not 0 <= minutes_after <= window:
            return []

        today = current.date()
        users = list(
            (
                await session.scalars(
                    select(User).where(
                        User.is_blocked.is_(False),
                        User.reminders_enabled.is_(True),
                        User.class_name.is_not(None),
                    )
                )
            ).all()
        )
        planned: list[dict] = []
        for user in users:
            dedupe = f"daily:{user.telegram_id}:{today.isoformat()}"
            already = await session.scalar(
                select(Notification.id).where(Notification.dedupe_key == dedupe)
            )
            if already:
                continue
            try:
                schedule = await ScheduleService.day(session, user.class_name or "", today)
            except Exception as exc:
                log.warning("Kundalik jadval olinmadi (telegram_id=%s): %s", user.telegram_id, exc)
                continue
            text = ScheduleService.format_day(schedule, title="☀️ BUGUNGI DARSLAR")
            text += "\n\nXayrli kun! 📚"
            notification = await misc_repo.add_notification(
                session,
                user_id=user.id,
                kind="daily_digest",
                title="Bugungi darslar",
                body=text,
                dedupe_key=dedupe,
                lesson_date=today,
            )
            if notification:
                planned.append(
                    {
                        "telegram_id": user.telegram_id,
                        "text": notification.body,
                        "notification_id": notification.id,
                    }
                )
                log.info("Kundalik jadval rejalashtirildi: telegram_id=%s", user.telegram_id)
        return planned
