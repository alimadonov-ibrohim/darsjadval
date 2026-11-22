"""Aiogram bot kirish nuqtasi.

Ishga tushirish:
    python -m bot
"""

from __future__ import annotations

import asyncio
import logging
import os

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.base import BaseStorage
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand, BotCommandScopeDefault, CallbackQuery, Message

from backend.app.core.config import Settings
from backend.app.core.logging import setup_logging
from backend.app.db import session as db_session
from backend.app.db.seed import seed_all

from .core.config import settings
from .handlers.admin import (
    bells as admin_bells,
    broadcast as admin_broadcast,
    excel as admin_excel,
    export as admin_export,
    panel as admin_panel,
    schedule as admin_schedule,
    settings as admin_settings,
    text_import as admin_text,
    users as admin_users,
)
from .handlers.user import (
    announcements as user_announcements,
    common as user_common,
    menu as user_menu,
    reminders as user_reminders,
    schedule as user_schedule,
    start as user_start,
)
from .services.notifier import Notifier

log = logging.getLogger(__name__)
_notifier: Notifier | None = None


class DbSessionMiddleware:
    """Har bir update uchun alohida DB sessiya (muvaffaqiyatda commit)."""

    async def __call__(self, handler, event, data):  # type: ignore[no-untyped-def]
        async with db_session.session_factory()() as session:
            data["session"] = session
            try:
                result = await handler(event, data)
                await session.commit()
                return result
            except Exception:
                await session.rollback()
                raise


class LoggingMiddleware:
    async def __call__(self, handler, event, data):  # type: ignore[no-untyped-def]
        log.debug("Update: %s", type(event).__name__)
        return await handler(event, data)


def create_storage(cfg: Settings) -> BaseStorage:
    """Production'da RedisStorage, lokal dev'da MemoryStorage."""
    if os.getenv("USE_REDIS_STORAGE", "false").lower() in ("1", "true", "yes"):
        from aiogram.fsm.storage.redis import RedisStorage

        return RedisStorage.from_url(cfg.redis_url)
    return MemoryStorage()


async def on_startup(bot: Bot) -> None:
    global _notifier
    db_session.init_engine(settings.database_url)
    if settings.is_sqlite:
        await db_session.create_all()
        async with db_session.session_scope() as session:
            await seed_all(session)
    _notifier = Notifier(bot)
    _notifier.start()
    log.info("Bot tayyor: %s", settings.database_url.split("@")[-1])


async def on_shutdown(bot: Bot) -> None:
    global _notifier
    if _notifier:
        await _notifier.stop()
        _notifier = None
    await db_session.dispose_engine()
    log.info("Bot to'xtatildi")


async def error_handler(event: object, exception: Exception) -> None:
    log.exception("Handler xatosi: %s", exception)
    if isinstance(event, (Message, CallbackQuery)):
        try:
            await event.answer("❌ Kutilmagan xatolik yuz berdi. Iltimos, keyinroq qayta urining.")
        except Exception:
            pass


def build_dispatcher() -> Dispatcher:
    dp = Dispatcher(storage=create_storage(settings))
    dp.update.middleware(LoggingMiddleware())
    dp.update.middleware(DbSessionMiddleware())

    # Foydalanuvchi handlerlari
    dp.include_router(user_start.router)
    dp.include_router(user_schedule.router)
    dp.include_router(user_reminders.router)
    dp.include_router(user_announcements.router)
    dp.include_router(user_menu.router)

    # Administrator handlerlari
    dp.include_router(admin_panel.router)
    dp.include_router(admin_schedule.router)
    dp.include_router(admin_bells.router)
    dp.include_router(admin_excel.router)
    dp.include_router(admin_text.router)
    dp.include_router(admin_export.router)
    dp.include_router(admin_settings.router)
    dp.include_router(admin_broadcast.router)
    dp.include_router(admin_users.router)

    # Fallback eng oxirida
    dp.include_router(user_common.router)

    dp.errors.register(error_handler)
    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)
    return dp


async def main() -> None:
    setup_logging(settings.log_level)
    if not settings.token_is_set:
        raise RuntimeError(
            "BOT_TOKEN o'rnatilmagan. darsjadval/.env faylida @BotFather'dan olingan tokenni yozing."
        )
    bot = Bot(token=settings.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = build_dispatcher()
    await bot.set_my_commands(
        [
            BotCommand(command="start", description="Ro'yxatdan o'tish / asosiy menyu"),
            BotCommand(command="admin", description="Administrator paneli"),
            BotCommand(command="excel", description="Excel orqali jadval yuklash"),
            BotCommand(command="help", description="Yordam"),
            BotCommand(command="cancel", description="Amalni bekor qilish"),
        ],
        scope=BotCommandScopeDefault(),
    )
    log.info("Bot polling boshlanmoqda...")
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())


if __name__ == "__main__":
    asyncio.run(main())
