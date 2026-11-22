"""Eslatmalar paneli: yoqish/o'chirish va vaqtni tanlash."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.errors import AppError
from backend.app.core.text import esc
from backend.app.db.models import User
from backend.app.services.users import UserService

from ...core.constants import BTN_REMINDERS
from ...keyboards.callbacks import AdminCb, NavCb
from ...keyboards.inline import reminders_keyboard
from ...utils.helpers import answer, current_user

router = Router(name="user-reminders")


async def _get_user(target: Message | CallbackQuery, session: AsyncSession) -> User | None:
    user: User | None = await current_user(target, session)
    if user is None:
        await answer(target, "⚠️ Avval /start bilan ro'yxatdan o'ting.")
        return None
    if user.is_blocked:
        await answer(target, "🚫 Siz botdan foydalanish huquqidan mahrum qilingansiz.")
        return None
    return user


async def _panel(target: Message | CallbackQuery, session: AsyncSession) -> None:
    user = await _get_user(target, session)
    if user is None:
        return
    status = "yoqilgan" if user.reminders_enabled else "o‘chirilgan"
    text = (
        "🔔 <b>Eslatmalar</b>\n\n"
        f"Holat: <b>{status}</b>\n"
        f"☀️ Har kuni <b>06:00</b> da bugungi darslar jadvali yuboriladi.\n"
        f"⏰ Dars boshlanishidan <b>{user.reminder_minutes} daqiqa</b> oldin eslatma keladi.\n\n"
        "Eslatmalarni o'chirsangiz, ertalabki jadval ham to'xtaydi.\n\n"
        "Sozlamani tanlang:"
    )
    await answer(
        target,
        text,
        reply_markup=reminders_keyboard(user.reminders_enabled, user.reminder_minutes),
    )


@router.message(F.text == BTN_REMINDERS)
async def reminders_menu(message: Message, session: AsyncSession) -> None:
    await _panel(message, session)


@router.callback_query(NavCb.filter(F.action == "reminders"))
async def reminders_panel_callback(callback: CallbackQuery, session: AsyncSession) -> None:
    await _panel(callback, session)


@router.callback_query(AdminCb.filter((F.section == "reminder") & (F.action == "toggle")))
async def toggle_reminders(callback: CallbackQuery, session: AsyncSession) -> None:
    user = await _get_user(callback, session)
    if user is None:
        return
    try:
        await UserService.set_reminders(session, user, not user.reminders_enabled)
    except AppError as exc:
        await answer(callback, f"⚠️ {esc(exc.message)}")
        return
    await _panel(callback, session)


@router.callback_query(AdminCb.filter((F.section == "reminder") & (F.action == "minutes")))
async def set_reminder_minutes(
    callback: CallbackQuery, callback_data: AdminCb, session: AsyncSession
) -> None:
    user = await _get_user(callback, session)
    if user is None:
        return
    try:
        minutes = int(callback_data.value)
    except (TypeError, ValueError):
        minutes = 0
    try:
        await UserService.set_reminders(session, user, user.reminders_enabled, minutes=minutes)
    except AppError as exc:
        await answer(callback, f"⚠️ {esc(exc.message)}")
        return
    await _panel(callback, session)
