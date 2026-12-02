"""Bir marta ishga tushuriladi: Telegram webhook'ni Vercel URL'iga o'rnatadi.

Foydalanish:
    WEBHOOK_BASE_URL=https://xxx.vercel.app python -m scripts.setup_webhook

Barcha kerakli o'zgaruvchilar (BOT_TOKEN, WEBHOOK_SECRET) .env yoki Vercel
environment variables dan o'qiladi.
"""

from __future__ import annotations

import asyncio
import os
import sys

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from backend.app.core.config import get_settings
from bot.main import build_dispatcher
from bot.utils.commands import sync_bot_commands


async def main() -> None:
    settings = get_settings()
    base = (os.getenv("WEBHOOK_BASE_URL") or (sys.argv[1] if len(sys.argv) > 1 else "")).strip()
    if not base:
        raise SystemExit("WEBHOOK_BASE_URL yoki argument sifatida Vercel URL kerak")
    if not settings.token_is_set:
        raise SystemExit("BOT_TOKEN o'rnatilmagan")

    url = f"{base.rstrip('/')}/api/telegram/webhook"
    bot = Bot(token=settings.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    try:
        dp = build_dispatcher()
        await bot.set_webhook(
            url=url,
            secret_token=settings.webhook_secret or None,
            allowed_updates=dp.resolve_used_update_types(),
            drop_pending_updates=True,
        )
        await sync_bot_commands(bot, settings.admin_ids)
        info = await bot.get_webhook_info()
        print(f"Webhook o'rnatildi: {info.url}")
        print(f"Secret token: {'bor' if settings.webhook_secret else 'yo‘q'}")
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
