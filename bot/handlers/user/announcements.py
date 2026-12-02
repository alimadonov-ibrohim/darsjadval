"""Foydalanuvchi ko'radigan e'lonlar."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.services.announcements import AnnouncementService

from ...core.constants import BTN_ANNOUNCEMENTS
from ...keyboards.callbacks import NavCb
from ...utils.helpers import answer, current_user, school_name

router = Router(name="user-announcements")

MAX_LENGTH = 3600
HEADER = f"🏫 <b>{school_name()}</b>\n📢 <b>E'LONLAR</b>\n\n"


async def _show_announcements(target: Message | CallbackQuery, session: AsyncSession) -> None:
    user = await current_user(target, session)
    if user is None:
        await answer(target, "⚠️ Avval /start bilan ro'yxatdan o'ting.")
        return
    if user.is_blocked:
        await answer(target, "🚫 Siz botdan foydalanish huquqidan mahrum qilingansiz.")
        return
    items = await AnnouncementService.for_user(session, user.class_id, limit=10)
    if not items:
        await answer(target, "📢 Hozircha siz uchun e'lonlar yo'q.")
        return
    parts = [HEADER]
    used = len(HEADER)
    for item in items:
        block = AnnouncementService.format(item) + "\n\n"
        if used + len(block) > MAX_LENGTH:
            parts.append("…")
            break
        parts.append(block)
        used += len(block)
    await answer(target, "".join(parts).strip())


@router.message(F.text == BTN_ANNOUNCEMENTS)
async def announcements_menu(message: Message, session: AsyncSession) -> None:
    await _show_announcements(message, session)


@router.callback_query(NavCb.filter(F.action == "announcements"))
async def announcements_callback(callback: CallbackQuery, session: AsyncSession) -> None:
    await _show_announcements(callback, session)
