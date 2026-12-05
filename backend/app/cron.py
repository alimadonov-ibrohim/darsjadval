"""Vercel Cron orqali har kuni ertalab bugungi dars jadvalini yuborish.

Faqat kuniga bir marta chaqiriladi. Takror yuborishning oldi
``notifications.dedupe_key`` orqali olinadi (``DailyDigestService.plan``).
"""

from __future__ import annotations

import asyncio
import logging
import os

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramAPIError
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .core.config import get_settings
from .db import session as db_session
from .services.notifications import DailyDigestService, ReminderService
from .services.quiz import QuizService

log = logging.getLogger(__name__)


def _authorized(request: Request) -> bool:
    secret = os.getenv("CRON_SECRET", "")
    auth = request.headers.get("authorization", "")
    agent = request.headers.get("user-agent", "")
    # Vercel CRON_SECRET berilganda Authorization: Bearer ... yuboradi.
    if secret:
        return auth == f"Bearer {secret}" or agent.startswith("vercel-cron/")
    # Mahalliy sinovda faqat Vercel cron agenti ruxsat etiladi.
    return agent.startswith("vercel-cron/")


async def daily_digest(request: Request) -> JSONResponse:
    if not _authorized(request):
        return JSONResponse(status_code=403, content={"ok": False, "error": "forbidden"})

    settings = get_settings()
    if not settings.daily_digest_enabled:
        return JSONResponse(status_code=200, content={"ok": True, "skipped": "disabled"})

    db_session.init_engine(settings.database_url)
    if settings.auto_create_schema:
        await db_session.ensure_schema()

    async with db_session.session_scope() as session:
        planned = await DailyDigestService.plan(
            session,
            tz_name=settings.timezone,
            hour=settings.daily_digest_hour,
            minute=settings.daily_digest_minute,
            window_minutes=settings.daily_digest_window_minutes,
        )

    # AI testlari alohida /api/cron/quiz chaqiruvida tayyorlanadi: bitta
    # serverless funksiyada digest + Gemini generatsiyasi 30 s dan oshib ketardi.
    bot = Bot(token=settings.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    sent = failed = 0
    try:
        for item in planned:
            try:
                await bot.send_message(
                    chat_id=item["telegram_id"],
                    text=item["text"],
                    parse_mode="HTML",
                )
                sent += 1
            except TelegramAPIError as exc:
                failed += 1
                log.warning("Kundalik jadval yetkazilmadi (user=%s): %s", item["telegram_id"], exc)
            await asyncio.sleep(0.05)
    finally:
        await bot.session.close()

    log.info("Kundalik jadval: rejalashtirilgan=%s, yuborilgan=%s, xato=%s", len(planned), sent, failed)
    return JSONResponse(
        status_code=200,
        content={
            "ok": True,
            "planned": len(planned),
            "sent": sent,
            "failed": failed,
        },
    )


async def quiz_generator(request: Request) -> JSONResponse:
    """Navbatdagi AI testlarni tayyorlaydi (webhook'ni kutmaydigan fon ishi)."""
    if not _authorized(request):
        return JSONResponse(status_code=403, content={"ok": False, "error": "forbidden"})

    settings = get_settings()
    if not settings.quiz_enabled:
        return JSONResponse(status_code=200, content={"ok": True, "skipped": "disabled"})

    db_session.init_engine(settings.database_url)
    if settings.auto_create_schema:
        await db_session.ensure_schema()

    async with db_session.session_scope() as session:
        result = await QuizService.generate_pending(session, limit=3)

    log.info("AI test navbati: %s", result)
    return JSONResponse(status_code=200, content={"ok": True, **result})


async def reminders(request: Request) -> JSONResponse:
    """Dars oldi eslatmalarini bir marta tekshiradi (tashqi cron uchun).

    ``?window=300`` yuborilsa, eslatma 5 daqiqalik oyna ichida ham topiladi;
    takror yuborishning oldi ``notifications.dedupe_key`` orqali olinadi.
    """
    if not _authorized(request):
        return JSONResponse(status_code=403, content={"ok": False, "error": "forbidden"})

    settings = get_settings()
    raw_window = request.query_params.get("window", "")
    try:
        window = int(raw_window) if raw_window else settings.reminder_check_seconds
    except ValueError:
        window = settings.reminder_check_seconds
    window = max(30, min(window, 900))

    db_session.init_engine(settings.database_url)
    if settings.auto_create_schema:
        await db_session.ensure_schema()

    async with db_session.session_scope() as session:
        planned = await ReminderService.plan(
            session,
            check_seconds=window,
            tz_name=settings.timezone,
        )

    bot = Bot(token=settings.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    sent = failed = 0
    try:
        for index, item in enumerate(planned):
            try:
                await bot.send_message(chat_id=item["telegram_id"], text=item["text"])
                sent += 1
            except TelegramAPIError as exc:
                failed += 1
                log.warning("Eslatma yetkazilmadi (user=%s): %s", item["telegram_id"], exc)
            if index < len(planned) - 1:
                await asyncio.sleep(0.05)
    finally:
        await bot.session.close()

    return JSONResponse(
        status_code=200,
        content={"ok": True, "planned": len(planned), "sent": sent, "failed": failed},
    )


async def status(request: Request) -> JSONResponse:
    """Baza holati: "doimiy ishlash" monitoringi uchun qisqa hisobot.

    Faqat ``CRON_SECRET`` bilan himoyalangan; hech qanday shaxsiy ma'lumot
    (ism, telefon) qaytarmaydi — faqat sanagichlar.
    """
    if not _authorized(request):
        return JSONResponse(status_code=403, content={"ok": False, "error": "forbidden"})

    from sqlalchemy import func, select

    from .db.models import Notification, School, SchoolClass, User

    settings = get_settings()
    db_session.init_engine(settings.database_url)
    if settings.auto_create_schema:
        await db_session.ensure_schema()

    async with db_session.session_scope() as session:
        users = await session.scalar(select(func.count()).select_from(User))
        active = await session.scalar(
            select(func.count())
            .select_from(User)
            .where(User.is_blocked.is_(False), User.reminders_enabled.is_(True))
        )
        with_class = await session.scalar(
            select(func.count()).select_from(User).where(User.class_name.is_not(None))
        )
        classes = await session.scalar(select(func.count()).select_from(SchoolClass))
        schools = await session.scalar(select(func.count()).select_from(School))
        notifications = await session.scalar(select(func.count()).select_from(Notification))

    return JSONResponse(
        status_code=200,
        content={
            "ok": True,
            "db": settings.database_url.split("@")[-1],
            "users": users,
            "users_active": active,
            "users_with_class": with_class,
            "classes": classes,
            "schools": schools,
            "notifications": notifications,
        },
    )


def attach_cron(app: FastAPI) -> None:
    """Cron endpoint'ini asosiy FastAPI ilovasiga qo'shadi."""
    app.add_api_route(
        "/api/cron/reminders",
        reminders,
        methods=["GET", "POST"],
        include_in_schema=False,
        name="reminders_cron",
    )
    app.add_api_route(
        "/api/cron/digest",
        daily_digest,
        methods=["GET", "POST"],
        include_in_schema=False,
        name="daily_digest_cron",
    )
    app.add_api_route(
        "/api/cron/quiz",
        quiz_generator,
        methods=["GET", "POST"],
        include_in_schema=False,
        name="quiz_generator_cron",
    )
    app.add_api_route(
        "/api/cron/status",
        status,
        methods=["GET"],
        include_in_schema=False,
        name="status_cron",
    )
