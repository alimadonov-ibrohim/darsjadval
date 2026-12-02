"""Faqat Telegram buyruqlari ro'yxatini yangilaydi — webhook'ga tegmaydi.

Foydalanish:
    python -m scripts.sync_commands

``ADMIN_IDS`` dagi foydalanuvchilarga admin buyruqlari, qolganlarga oddiy
buyruqlar ko'rsatiladi.
"""

from __future__ import annotations

import asyncio

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from backend.app.core.config import get_settings
from bot.utils.commands import sync_bot_commands


async def main() -> None:
    settings = get_settings()
    if not settings.token_is_set:
        raise SystemExit("BOT_TOKEN o'rnatilmagan")
    bot = Bot(token=settings.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    try:
        await sync_bot_commands(bot, settings.admin_ids)
        print(f"Buyruqlar sinxronlandi. Adminlar: {sorted(settings.admin_ids)}")
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
