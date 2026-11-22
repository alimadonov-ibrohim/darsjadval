"""Dars eslatmalarini Telegramga yuboradigan fon xizmati."""

from __future__ import annotations

import asyncio
import contextlib
import logging

from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError

from backend.app.db.session import session_scope
from backend.app.services.notifications import DailyDigestService, ReminderService

from ..core.config import settings

log = logging.getLogger(__name__)


class Notifier:
    """Har ``reminder_check_seconds`` da eslatma va kundalik jadvalni jo'natadi.

    ``ReminderService`` / ``DailyDigestService`` takror yuborish yozuvlarini o'zlari
    yozadi; bu sinf faqat tayyor matnlarni bot orqali yuboradi va hech qachon
    to'xtab qolmaydi.
    """

    def __init__(self, bot: Bot) -> None:
        self.bot = bot
        self._task: asyncio.Task[None] | None = None
        self._stop = asyncio.Event()

    def start(self) -> None:
        """Fon vazifasini ishga tushiradi (alliqa ishlab turgan bo'lsa takrorlamaydi)."""
        if self._task is not None and not self._task.done():
            return
        self._stop.clear()
        self._task = asyncio.create_task(self._run(), name="darsjadval-notifier")

    async def stop(self) -> None:
        """Fon vazifasini tozalab to'xtatadi."""
        self._stop.set()
        task = self._task
        self._task = None
        if task is None:
            return
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task

    async def _run(self) -> None:
        interval = max(1, settings.reminder_check_seconds)
        while not self._stop.is_set():
            try:
                await self._tick()
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("Eslatmalarni tekshirish chog'ida xatolik")
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=interval)
            except asyncio.TimeoutError:
                continue
            except asyncio.CancelledError:
                raise
            else:
                break

    async def _tick(self) -> None:
        async with session_scope() as session:
            items = await ReminderService.plan(
                session,
                check_seconds=settings.reminder_check_seconds,
                tz_name=settings.timezone,
            )
            if settings.daily_digest_enabled:
                try:
                    items.extend(
                        await DailyDigestService.plan(
                            session,
                            tz_name=settings.timezone,
                            hour=settings.daily_digest_hour,
                            minute=settings.daily_digest_minute,
                            window_minutes=settings.daily_digest_window_minutes,
                        )
                    )
                except Exception:
                    log.exception("Kundalik jadval tayyorlanmadi — eslatmalar yuborilishda davom etadi")
        for index, item in enumerate(items):
            try:
                await self.bot.send_message(chat_id=item["telegram_id"], text=item["text"])
            except TelegramForbiddenError:
                log.warning(
                    "Eslatma yuborilmadi: foydalanuvchi botni bloklagan (telegram_id=%s)",
                    item.get("telegram_id"),
                )
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception(
                    "Eslatma yuborilmadi (telegram_id=%s)",
                    item.get("telegram_id"),
                )
            # Telegram sekundiga ~30 xabarga ruxsat beradi — oraliq qo'yamiz
            if index < len(items) - 1:
                await asyncio.sleep(0.05)
