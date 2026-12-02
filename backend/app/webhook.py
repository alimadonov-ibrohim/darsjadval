"""Telegram webhook uchun FastAPI endpoint (Vercel serverless).

Polling o'rniga Telegram yangilanishlari shu endpointga POST qilinadi.
``Dispatcher.feed_update`` ishlatiladi — startup/shutdown chaqirilmaydi,
shuning uchun fon vazifalari (eslatmalar) boshlanmaydi.
"""

from __future__ import annotations

import logging
import time

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import Update
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from bot.main import build_dispatcher

from .core.config import Settings, get_settings
from .db import session as db_session

log = logging.getLogger(__name__)

_bot: Bot | None = None
_dispatcher: Dispatcher | None = None


async def get_runtime(settings: Settings | None = None) -> tuple[Bot, Dispatcher]:
    """Bot va dispatcher'ni bir marta yaratib, sovuq ishga tushirishda qayta ishlatadi."""
    global _bot, _dispatcher
    settings = settings or get_settings()
    if _bot is None or _dispatcher is None:
        db_session.init_engine(settings.database_url)
        if settings.auto_create_schema:
            await db_session.ensure_schema()
        _bot = Bot(
            token=settings.bot_token,
            default=DefaultBotProperties(parse_mode=ParseMode.HTML),
        )
        # Buyruqlar Telegram'da doimiy saqlanadi: har sovuq ishga tushirishda
        # qayta sinxronlash sekinlik keltirar edi. scripts/sync_commands.py ishlating.
        _dispatcher = build_dispatcher()
    return _bot, _dispatcher


async def telegram_webhook(request: Request) -> JSONResponse:
    settings = get_settings()

    # Telegram yuborgan maxfiy sarlavha — boshqa hech kim update yubora olmaydi.
    incoming_secret = request.headers.get("x-telegram-bot-api-secret-token")
    if settings.webhook_secret and incoming_secret != settings.webhook_secret:
        log.warning("Webhook rad etildi: noto'g'ri secret token")
        return JSONResponse(status_code=403, content={"ok": False, "error": "forbidden"})

    try:
        payload = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content={"ok": False, "error": "invalid json"})

    try:
        update = Update.model_validate(payload)
    except ValidationError:
        # Telegram xatolik javobini qayta yuboradi, shuning uchun 200 qaytaramiz.
        log.warning("Webhook noto'g'ri Update formatida keldi")
        return JSONResponse(status_code=200, content={"ok": False, "error": "invalid update"})

    try:
        started = time.perf_counter()
        bot, dispatcher = await get_runtime(settings)
        ready_ms = int((time.perf_counter() - started) * 1000)
        await dispatcher.feed_update(bot, update)
        log.info(
            "Webhook %s: tayyorgarlik=%dms, ishlash=%dms",
            update.update_id,
            ready_ms,
            int((time.perf_counter() - started) * 1000) - ready_ms,
        )
    except Exception:
        log.exception("Webhook update ishlashda xato")
        return JSONResponse(status_code=200, content={"ok": False, "error": "internal"})

    return JSONResponse(status_code=200, content={"ok": True})


def attach_webhook(app: FastAPI) -> None:
    """FastAPI ilovaga Telegram webhook route'ini qo'shadi."""
    app.add_api_route(
        "/api/telegram/webhook",
        telegram_webhook,
        methods=["POST"],
        include_in_schema=False,
        name="telegram_webhook",
    )
