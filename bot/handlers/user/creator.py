"""«👤 Yaratuvchi» bo'limi."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.types import Message

from ...core.constants import BTN_CREATOR
from ...keyboards.reply import main_menu
from ...utils.helpers import answer, creator_card

router = Router(name="user-creator")


@router.message(F.text == BTN_CREATOR)
async def creator(message: Message) -> None:
    await answer(
        message,
        f"🧑‍💻 <b>Yaratuvchi haqida</b>\n\n{creator_card()}",
        reply_markup=main_menu(),
    )
