"""Handlerlar uchun umumiy yordamchilar."""

from __future__ import annotations

import logging

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, MenuButtonWebApp, Message, ReplyKeyboardMarkup, WebAppInfo
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import Settings
from backend.app.core.text import esc
from backend.app.db.models import User
from backend.app.repositories import users as user_repo

from ..core.config import settings as bot_settings
from ..core.constants import BTN_HELP, BTN_MAIN
from ..keyboards.reply import admin_menu, main_menu

log = logging.getLogger(__name__)


def school_name() -> str:
    """Bot xabarlarida ko'rsatiladigan maktab nomi (HTML uchun escape qilingan)."""
    return esc((bot_settings.school_name or "Maktab").strip())


async def answer(
    target: Message | CallbackQuery,
    text: str,
    *,
    reply_markup=None,
    answer_callback: bool = True,
    callback_text: str | None = None,
) -> None:
    """Xabar yuborish yoki mavjud xabarni tahrirlash."""
    if isinstance(target, CallbackQuery):
        message = target.message
        if message is not None:
            if isinstance(reply_markup, ReplyKeyboardMarkup):
                # Reply-klaviatura bilan mavjud xabarni tahrirlash mumkin emas
                await message.answer(text, reply_markup=reply_markup)
            else:
                try:
                    await message.edit_text(text, reply_markup=reply_markup)
                except TelegramBadRequest:
                    await message.answer(text, reply_markup=reply_markup)
        if answer_callback:
            await target.answer(callback_text or "")
    else:
        await target.answer(text, reply_markup=reply_markup)


async def sync_emaktab_menu_button(target: Message | CallbackQuery) -> None:
    """Bot menyusidagi doimiy «emaktab kirish» tugmasini o'rnatish."""
    url = (bot_settings.emaktab_mini_app_url or "").strip() or "https://emaktab.uz"
    try:
        await target.bot.set_chat_menu_button(
            chat_id=target.from_user.id,
            menu_button=MenuButtonWebApp(
                text="emaktab kirish", web_app=WebAppInfo(url=url)
            ),
        )
    except Exception:  # noqa: BLE001 — menyu tugmasi ishlamasa, asosiy oqim buzilmasin
        log.debug("emaktab menyu tugmasi o'rnatilmadi", exc_info=True)


async def current_user(target: Message | CallbackQuery, session: AsyncSession) -> User | None:
    return await user_repo.get_by_telegram_id(session, target.from_user.id)


async def show_main_menu(target: Message | CallbackQuery, user: User, *, welcome: bool = False) -> None:
    prefix = "🎉 Ro'yxatdan o'tish tugallandi!\n\n" if welcome else ""
    text = (
        f"{prefix}👋 <b>Assalomu alaykum, {esc(user.first_name)}!</b>\n"
        f"🏫 <b>{school_name()}</b>\n\n"
        f"🎓 Sinfingiz: <b>{esc(user.class_name or '—')}</b>\n"
        f"📚 Dars jadvali, baholar va e'lonlar — bir joyda.\n\n"
        f"Pastdagi menyudan kerakli bo'limni tanlang 👇"
    )
    await answer(target, text, reply_markup=main_menu())


async def show_admin_menu(target: Message | CallbackQuery) -> None:
    await answer(
        target,
        f"🏫 <b>{school_name()}</b>\n🛠 <b>Administrator paneli</b>\n\nKerakli bo'limni tanlang:",
        reply_markup=admin_menu(),
    )


async def require_admin(
    target: Message | CallbackQuery, session: AsyncSession, settings: Settings
) -> User | None:
    user = await current_user(target, session)
    is_admin = target.from_user.id in settings.admin_ids or bool(user and user.is_admin)
    if not is_admin:
        await answer(target, "⛔ Bu bo'lim faqat administratorlar uchun.")
        return None
    if user and user.is_blocked:
        await answer(target, "🚫 Administrator akkaunti bloklangan.")
        return None
    return user


def creator_card() -> str:
    """«👤 Yaratuvchi» bo'limi: yordam xabari va alohida tugma uchun umumiy matn."""
    return (
        "👤 <b>Yaratuvchi</b>\n"
        "Alimardonov Ibrohim\n"
        "• Telegram: <a href=\"https://t.me/ibrohim_alimardonov\">@ibrohim_alimardonov</a>\n"
        "• Sayt: <a href=\"https://alimardonovi.uz\">alimardonovi.uz</a>\n"
        "• projects: <a href=\"https://englify.alimardonovi.uz\">englify.alimardonovi.uz</a>"
    )


async def show_help(target: Message | CallbackQuery, is_admin: bool = False) -> None:
    text = (
        f"🏫 <b>{school_name()}</b>\nℹ️ <b>Yordam</b>\n\n"
        "• <b>Bugungi darslar</b> — faqat o'z sinfingiz jadvali.\n"
        "• <b>Keyingi dars</b> — qolgan vaqt bilan.\n"
        "• <b>Ertangi / Haftalik jadval</b> — kun tanlash imkoniyati.\n"
        "• <b>Eslatmalar</b> — dars boshlanishidan 5/10/15 daqiqa oldin.\n"
        "• <b>E'lonlar</b> — maktab xabarlari.\n"
        "• <b>Mini App</b> — shaxsiy kabinet.\n"
        "• <b>emaktab kirish</b> — eMaktab tizimiga kirish.\n\n"
        "Sinfni o'zgartirish uchun profildan so'rov yuboring, administrator tasdiqlaydi.\n\n"
        "Buyruqlar: /start, /help, /cancel"
        + (
            "\n/admin — administrator paneli\n/excel — Excel orqali jadval yuklash\n"
            "Admin .xlsx/.xls faylini to'g'ridan-to'g'ri yuborsa ham import boshlanadi."
            if is_admin
            else ""
        )
        + "\n\n"
        + creator_card()
    )
    await answer(target, text, reply_markup=main_menu())


def user_card(user: User) -> str:
    return (
        f"👤 <b>{esc(user.full_name)}</b>\n"
        f"🆔 Telegram ID: <code>{user.telegram_id}</code>\n"
        f"🏫 Sinf: {esc(user.class_name or '—')}\n"
        f"🔔 Eslatma: {'yoqilgan' if user.reminders_enabled else 'o‘chirilgan'}"
        f" ({user.reminder_minutes} daqiqa)\n"
        f"📛 Holat: {'bloklangan' if user.is_blocked else 'faol'}\n"
        f"📅 Ro'yxatdan o'tgan: {user.created_at.strftime('%d.%m.%Y') if user.created_at else '—'}"
    )
