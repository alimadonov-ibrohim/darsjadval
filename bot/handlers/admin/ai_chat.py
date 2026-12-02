"""«🤖 AI tekshiruv» rejimi: admin yozgan savolga Gemini javob beradi.

Router oxirida ulanadi: oddiy menyu tugmalari va boshqa admin bo'limlari
avval o'z handlerlariga tushadi, faqat qolgan matn AI'ga yuboriladi.
"""

from __future__ import annotations

import re

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.text import esc
from backend.app.services.ai_chat import ask as ask_gemini

from ...core.config import settings
from ...core.constants import (
    ADMIN_BUTTONS,
    BTN_BACK,
    BTN_CANCEL,
    BTN_HELP,
    BTN_MAIN,
    MAIN_BUTTONS,
)
from ...keyboards.reply import simple_keyboard
from ...states.admin import AIChat
from ...utils.helpers import answer, require_admin, show_admin_menu

router = Router(name="admin-ai-chat")

# Menyu tugmalari oldingi routerlarda ishlangan: ularni AI'ga yubormaymiz.
_BUTTONS = set(ADMIN_BUTTONS) | set(MAIN_BUTTONS) | {BTN_CANCEL, BTN_MAIN, BTN_BACK, BTN_HELP}


def _format(text: str) -> str:
    """AI javobini HTML uchun xavfsiz qilib, **qalin** belgilarini tarjima qilish."""
    safe = esc(text)
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", safe)


@router.message(AIChat.waiting, Command("cancel"))
@router.message(AIChat.waiting, F.text == BTN_CANCEL)
async def exit_chat(message: Message, session: AsyncSession, state: FSMContext) -> None:
    """Suhbatni tozalab, admin menyusiga qaytish."""
    if await require_admin(message, session, settings) is None:
        return
    await state.clear()
    await show_admin_menu(message)


@router.message(AIChat.waiting, F.text)
async def ai_chat_message(message: Message, session: AsyncSession, state: FSMContext) -> None:
    """Admin yozgan matnni kontekst va suhbat tarixi bilan Gemini'ga yuborish."""
    if await require_admin(message, session, settings) is None:
        return

    question = (message.text or "").strip()
    if question in _BUTTONS:
        # Tegishli handler oldin ishlagan; suhbat holatini yopamiz.
        await state.clear()
        return
    data = await state.get_data()
    history = list(data.get("ai_history") or [])
    result = await ask_gemini(
        question,
        context=data.get("ai_context"),
        history=history,
    )

    if not result.available:
        if result.reason == "no_key":
            text = "🤖 <b>Gemini ulanmagan.</b> <code>GEMINI_API_KEY</code> sozlanmagan."
        elif result.reason == "disabled":
            text = "🤖 <b>Gemini o'chirilgan.</b> <code>GEMINI_CHECK_ENABLED=false</code>."
        elif result.reason == "empty":
            text = "✍️ Savol yozing — men unga javob beraman."
        else:
            text = (
                "🤖 <b>Gemini vaqtincha javob bermadi.</b>\n"
                "Bir necha soniyadan keyin qayta yozing yoki «❌ Bekor qilish» bosing."
            )
        await answer(message, text, reply_markup=simple_keyboard(BTN_CANCEL))
        return

    history.extend(
        [
            {"role": "user", "text": question[:2000]},
            {"role": "model", "text": result.text[:2000]},
        ]
    )
    await state.update_data(ai_history=history[-10:])
    await answer(
        message,
        f"🤖 <b>Gemini AI</b>\n\n{_format(result.text)}",
        reply_markup=simple_keyboard(BTN_CANCEL),
    )
