"""Umumiy handlerlar — ENG OXIRIDA ulanishi kerak."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from ...keyboards.callbacks import NavCb
from ...utils.helpers import answer, current_user, show_main_menu

router = Router(name="user-common")


@router.message(Command("cancel"))
async def cancel(message: Message, session: AsyncSession, state: FSMContext) -> None:
    await state.clear()
    user = await current_user(message, session)
    if user is None:
        await answer(message, "⚠️ Avval /start bilan ro'yxatdan o'ting.")
        return
    if user.is_blocked:
        await answer(message, "🚫 Siz botdan foydalanish huquqidan mahrum qilingansiz.")
        return
    await show_main_menu(message, user)


@router.callback_query(NavCb.filter(F.action == "main"))
async def nav_to_main(callback: CallbackQuery, session: AsyncSession, state: FSMContext) -> None:
    await state.clear()
    user = await current_user(callback, session)
    if user is None:
        await answer(callback, "⚠️ Avval /start bilan ro'yxatdan o'ting.")
        return
    if user.is_blocked:
        await answer(callback, "🚫 Siz botdan foydalanish huquqidan mahrum qilingansiz.")
        return
    await show_main_menu(callback, user)


@router.message(StateFilter(None))
async def unknown_message(message: Message) -> None:
    await answer(
        message,
        "🤔 Men bu xabarni tushunmadim. Pastdagi menyudan bo'lim tanlang yoki /help yozing.",
    )
