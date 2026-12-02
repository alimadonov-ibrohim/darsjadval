"""Foydalanuvchi baholari, uy vazifalari va davomati."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.text import esc
from backend.app.services.emaktab import EmaktabService

from ...core.constants import BTN_ATTENDANCE, BTN_GRADES, BTN_HOMEWORK
from ...keyboards.inline import back_to_main_keyboard
from ...utils.helpers import answer, current_user

router = Router(name="user-progress")


async def _owner(target: Message | CallbackQuery, session: AsyncSession):
    user = await current_user(target, session)
    if user is None:
        await answer(target, "⚠️ Avval /start bilan ro'yxatdan o'ting.")
        return None
    if user.is_blocked:
        await answer(target, "🚫 Siz botdan foydalanish huquqidan mahrum qilingansiz.")
        return None
    return user


async def _send(target: Message | CallbackQuery, session: AsyncSession, text: str) -> None:
    await answer(target, text, reply_markup=back_to_main_keyboard())


@router.message(F.text == BTN_GRADES)
async def grades(message: Message, session: AsyncSession) -> None:
    user = await _owner(message, session)
    if user is None:
        return
    data = await EmaktabService.grades(session, user.id)
    if not data["items"]:
        await _send(
            message,
            session,
            "📊 <b>Baholarim</b>\n\nHozircha baholar yuklanmagan. "
            "Maktab ma'lumotlari kiritilganda bu yerda ko'rinadi.",
        )
        return
    lines = ["📊 <b>Baholarim</b>\n"]
    if data["average"] is not None:
        lines.append(f"O'rtacha: <b>{data['average']}</b>\n")
    for item in data["items"][:15]:
        date = f" · {esc(item['date'])}" if item["date"] else ""
        lines.append(f"• {esc(item['subject'])}: <b>{item['value']}</b>{date}")
    await _send(message, session, "\n".join(lines))


@router.message(F.text == BTN_HOMEWORK)
async def homework(message: Message, session: AsyncSession) -> None:
    user = await _owner(message, session)
    if user is None:
        return
    data = await EmaktabService.homework(session, user.id)
    if not data["items"]:
        await _send(
            message,
            session,
            "📚 <b>Uy vazifalarim</b>\n\nHozircha uy vazifalari yuklanmagan. "
            "Maktab vazifalari kiritilganda bu yerda ko'rinadi.",
        )
        return
    lines = ["📚 <b>Uy vazifalarim</b>\n"]
    for item in data["items"][:15]:
        due = f" · muddati: <b>{esc(item['due_date'])}</b>" if item["due_date"] else ""
        lines.append(f"• <b>{esc(item['subject'])}</b>: {esc(item['title'])}{due}")
        if item["description"]:
            lines.append(f"  {esc(item['description'])[:200]}")
    await _send(message, session, "\n".join(lines))


@router.message(F.text == BTN_ATTENDANCE)
async def attendance(message: Message, session: AsyncSession) -> None:
    user = await _owner(message, session)
    if user is None:
        return
    data = await EmaktabService.attendance(session, user.id)
    if not data["items"]:
        await _send(
            message,
            session,
            "✅ <b>Davomatim</b>\n\nHozircha davomat ma'lumotlari yuklanmagan.",
        )
        return
    stats = data["stats"]
    lines = [
        "✅ <b>Davomatim</b>\n",
        f"Jami: <b>{stats['total']}</b> · Qatnashgan: <b>{stats['present']}</b>"
        + (f" · <b>{stats['percent']}%</b>" if stats["percent"] is not None else "")
        + "\n",
    ]
    for item in data["items"][:15]:
        lines.append(f"• {esc(item['date'])} · {esc(item['subject'])}: {esc(item['status'])}")
    await _send(message, session, "\n".join(lines))
