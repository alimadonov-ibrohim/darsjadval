"""Dars jadvali bo'limi (faqat foydalanuvchining o'z sinfi)."""

from __future__ import annotations

import logging
from datetime import timedelta

from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.errors import AppError, NotFoundAppError
from backend.app.core.text import esc
from backend.app.core.timeutils import day_name, is_school_day, local_today
from backend.app.db.models import User
from backend.app.schemas.schedule import WeekScheduleDTO
from backend.app.services.schedule import ScheduleService

from ...core.config import settings
from ...core.constants import BTN_NEXT, BTN_TODAY, BTN_TOMORROW, BTN_WEEK
from ...keyboards.callbacks import NavCb
from ...keyboards.reply import main_menu
from ...utils.helpers import answer, current_user, school_name

log = logging.getLogger(__name__)
router = Router(name="user-schedule")

NOT_FOUND = "⚠️ Bu sinf uchun jadval topilmadi."
WEEKEND_TEXT = (
    f"🏫 <b>{school_name()}</b>\n"
    "😴 <b>Bugun dam olish kuni</b>\n\n"
    "Darslar yo'q — ertaga, dushanba kuni boshlanadi. Yaxshi dam oling! 🌿"
)


async def _student(target: Message | CallbackQuery, session: AsyncSession) -> User | None:
    user: User | None = await current_user(target, session)
    if user is None:
        await answer(target, "⚠️ Avval /start bilan ro'yxatdan o'ting.")
        return None
    if user.is_blocked:
        await answer(target, "🚫 Siz botdan foydalanish huquqidan mahrum qilingansiz.")
        return None
    if not user.class_name:
        await answer(target, "⚠️ Sinfingiz aniqlanmagan. Administrator bilan bog'laning.")
        return None
    return user


def _day_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for index in range(1, 7):
        builder.button(text=day_name(index), callback_data=NavCb(action="week_day", value=str(index)))
    builder.button(text="🏠 Asosiy menyu", callback_data=NavCb(action="main"))
    builder.adjust(2, 2, 2, 1)
    return builder.as_markup()


def _details_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="◀️ Haftalik jadval", callback_data=NavCb(action="week"))
    builder.button(text="🏠 Asosiy menyu", callback_data=NavCb(action="main"))
    builder.adjust(1)
    return builder.as_markup()


def _week_text(dto: WeekScheduleDTO) -> str:
    return ScheduleService.format_week(dto)


def _rest_day_text() -> str | None:
    """Yakshanba kuni «Bugungi darslar» uchun dam olish xabari."""
    return None if is_school_day(local_today(settings.timezone)) else WEEKEND_TEXT


async def _show_day(target: Message | CallbackQuery, session: AsyncSession, *, tomorrow: bool) -> None:
    user = await _student(target, session)
    if user is None:
        return
    if not tomorrow:
        rest_text = _rest_day_text()
        if rest_text:
            await answer(target, rest_text, reply_markup=main_menu())
            return
    try:
        loader = ScheduleService.tomorrow if tomorrow else ScheduleService.today
        dto = await loader(session, user.class_name or "", settings.timezone)
    except NotFoundAppError:
        await answer(target, NOT_FOUND)
        return
    except AppError as exc:
        await answer(target, f"⚠️ {esc(exc.message)}")
        return
    title = "ERTANGI DARSLAR" if tomorrow else "BUGUNGI DARSLAR"
    await answer(target, ScheduleService.format_day(dto, title=title))


async def _show_week(target: Message | CallbackQuery, session: AsyncSession) -> None:
    user = await _student(target, session)
    if user is None:
        return
    try:
        dto = await ScheduleService.week(session, user.class_name or "", settings.timezone)
    except NotFoundAppError:
        await answer(target, NOT_FOUND)
        return
    except AppError as exc:
        await answer(target, f"⚠️ {esc(exc.message)}")
        return
    await answer(target, _week_text(dto), reply_markup=_day_keyboard())


@router.message(F.text == BTN_TODAY)
async def today_schedule(message: Message, session: AsyncSession) -> None:
    await _show_day(message, session, tomorrow=False)


@router.message(F.text == BTN_TOMORROW)
async def tomorrow_schedule(message: Message, session: AsyncSession) -> None:
    await _show_day(message, session, tomorrow=True)


@router.message(F.text == BTN_NEXT)
async def next_lesson(message: Message, session: AsyncSession) -> None:
    user = await _student(message, session)
    if user is None:
        return
    try:
        dto = await ScheduleService.next_lesson(session, user.class_name or "", settings.timezone)
    except NotFoundAppError:
        await answer(message, "⚠️ Keyingi dars topilmadi. Jadval hozircha bo'sh bo'lishi mumkin.")
        return
    except AppError as exc:
        await answer(message, f"⚠️ {esc(exc.message)}")
        return
    await answer(message, ScheduleService.format_next(dto))


@router.message(F.text == BTN_WEEK)
async def week_schedule(message: Message, session: AsyncSession) -> None:
    await _show_week(message, session)


@router.callback_query(NavCb.filter(F.action == "week"))
async def week_callback(callback: CallbackQuery, session: AsyncSession) -> None:
    await _show_week(callback, session)


@router.callback_query(NavCb.filter(F.action == "week_day"))
async def week_day_callback(
    callback: CallbackQuery, callback_data: NavCb, session: AsyncSession
) -> None:
    try:
        index = int(callback_data.value)
    except (TypeError, ValueError):
        index = 0
    if not 1 <= index <= 6:
        await answer(callback, "⚠️ Noto'g'ri kun tanlandi.", reply_markup=_day_keyboard())
        return
    user = await _student(callback, session)
    if user is None:
        return
    today = local_today(settings.timezone)
    target_date = today - timedelta(days=today.weekday()) + timedelta(days=index - 1)
    try:
        dto = await ScheduleService.day(session, user.class_name or "", target_date)
    except NotFoundAppError:
        await answer(callback, NOT_FOUND, reply_markup=_day_keyboard())
        return
    except AppError as exc:
        await answer(callback, f"⚠️ {esc(exc.message)}", reply_markup=_day_keyboard())
        return
    await answer(
        callback,
        ScheduleService.format_day(dto, title=f"{dto.day_name.upper()} DARSLAR"),
        reply_markup=_details_keyboard(),
    )
