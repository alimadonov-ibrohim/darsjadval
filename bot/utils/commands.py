"""Telegram buyruqlari ro'yxati: admin buyruqlari faqat adminlarga ko'rinadi."""

from __future__ import annotations

import logging
from collections.abc import Iterable

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import BotCommand, BotCommandScopeChat, BotCommandScopeDefault

log = logging.getLogger(__name__)

USER_COMMANDS = [
    BotCommand(command="start", description="Ro'yxatdan o'tish / asosiy menyu"),
    BotCommand(command="help", description="Yordam"),
    BotCommand(command="cancel", description="Amalni bekor qilish"),
]

ADMIN_COMMANDS = [
    BotCommand(command="start", description="Ro'yxatdan o'tish / asosiy menyu"),
    BotCommand(command="admin", description="Administrator paneli"),
    BotCommand(command="excel", description="Excel orqali jadval yuklash"),
    BotCommand(command="help", description="Yordam"),
    BotCommand(command="cancel", description="Amalni bekor qilish"),
]


async def sync_bot_commands(bot: Bot, admin_ids: Iterable[int]) -> None:
    """Oddiy foydalanuvchilarga admin buyruqlari ko'rinmaydi.

    Telegram'da buyruqlar ikki xil scope'da saqlanadi:default (hamma uchun)
    va chat (ayrim foydalanuvchi uchun). Admin buyruqlari faqat ADMIN_IDS
    dagi chatlarga o'rnatiladi.
    """
    await bot.set_my_commands(USER_COMMANDS, scope=BotCommandScopeDefault())
    for admin_id in sorted({int(item) for item in admin_ids}):
        try:
            await bot.set_my_commands(
                ADMIN_COMMANDS, scope=BotCommandScopeChat(chat_id=admin_id)
            )
        except TelegramAPIError as exc:
            # Admin bot bilan hali gaplashmagan bo'lsa, chat scope o'rnatilmaydi.
            log.warning("Admin buyruqlari o'rnatilmadi (chat_id=%s): %s", admin_id, exc)
