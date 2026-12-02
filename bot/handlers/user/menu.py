"""Asosiy menyu tugmalari va ichki navigatsiya."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models import User

from ...core.config import settings
from ...core.constants import BTN_BACK, BTN_EMAKTAB, BTN_HELP, BTN_MAIN, BTN_MINIAPP
from ...keyboards.callbacks import NavCb
from ...utils.helpers import answer, current_user, show_help, show_main_menu

router = Router(name="user-menu")


async def _go_main(target: Message | CallbackQuery, session: AsyncSession) -> None:
    user: User | None = await current_user(target, session)
    if user is None:
        await answer(target, "⚠️ Avval /start bilan ro'yxatdan o'ting.")
        return
    if user.is_blocked:
        await answer(target, "🚫 Siz botdan foydalanish huquqidan mahrum qilingansiz.")
        return
    await show_main_menu(target, user)


@router.message(F.text == BTN_HELP)
@router.message(Command("help"))
async def help_command(message: Message, session: AsyncSession) -> None:
    user: User | None = await current_user(message, session)
    is_admin = message.from_user.id in settings.admin_ids or bool(user and user.is_admin)
    await show_help(message, is_admin=is_admin)


@router.message(F.text == BTN_MINIAPP)
async def mini_app(message: Message) -> None:
    url = settings.mini_app_url.strip()
    if not url:
        await answer(message, "📱 Mini App hozircha sozlanmagan.")
        return
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📱 Shaxsiy kabinetni ochish", web_app=WebAppInfo(url=url))]
        ]
    )
    await answer(
        message,
        "📱 <b>Mini App</b>\n\nShaxsiy kabinetingizni oching:",
        reply_markup=keyboard,
    )


@router.message(F.text == BTN_EMAKTAB)
async def emaktab_app(message: Message) -> None:
    url = settings.emaktab_mini_app_url.strip() or "https://emaktab.uz"
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🏫 eMaktabga kirish", web_app=WebAppInfo(url=url))]
        ]
    )
    await answer(
        message,
        "🏫 <b>eMaktab kirish</b>\n\nTizimga kirish uchun tugmani bosing:",
        reply_markup=keyboard,
    )


@router.message(F.text.in_((BTN_MAIN, BTN_BACK)))
async def main_menu_button(message: Message, session: AsyncSession, state: FSMContext) -> None:
    # Asosiy menyuga qaytish har qanday FSM holatini (jumladan AI suhbatini) tugatadi.
    await state.clear()
    await _go_main(message, session)


@router.callback_query(NavCb.filter(F.action == "main"))
async def nav_main(callback: CallbackQuery, session: AsyncSession) -> None:
    await _go_main(callback, session)
