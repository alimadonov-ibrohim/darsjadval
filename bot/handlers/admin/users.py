"""Foydalanuvchilar: ro'yxat, qidirish, bloklash va sinf so'rovlari."""

from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.text import esc
from backend.app.repositories import classes as class_repo
from backend.app.repositories import users as user_repo
from backend.app.repositories.misc import list_class_change_requests
from backend.app.services.classes import ClassService
from backend.app.services.users import UserService

from ...core.config import settings
from ...core.constants import BTN_ADMIN_USERS, BTN_CANCEL
from ...keyboards.callbacks import AdminCb, ClassCb, NavCb
from ...keyboards.inline import admin_users_keyboard, class_picker, request_keyboard, user_card_keyboard
from ...keyboards.reply import simple_keyboard
from ...states.admin import ChangeReview
from ...utils.helpers import answer, require_admin, user_card

router = Router(name="admin-users")


async def _show_users(
    target: Message | CallbackQuery,
    session: AsyncSession,
    *,
    class_name: str | None = None,
    search: str | None = None,
    prefix: str = "",
) -> None:
    users = await UserService.list_for_admin(session, class_name=class_name, search=search)
    shown = users[:30]
    lines = ["👥 <b>Foydalanuvchilar</b>", ""]
    if search:
        lines.append(f"🔍 Qidiruv: {esc(search)}")
    if class_name:
        lines.append(f"🏫 Sinf: {esc(class_name)}")
    lines.append(f"Topildi: {len(users)}" + (" (birinchi 30 ta)" if len(users) > 30 else ""))
    lines.append("")
    if not shown:
        lines.append("Foydalanuvchilar topilmadi.")
    for index, item in enumerate(shown, start=1):
        lines.append(
            f"{index}. {esc(item.full_name)} · <code>{item.telegram_id}</code> · "
            f"{esc(item.class_name or '—')} · {'🚫' if item.is_blocked else '✅'}"
        )
    builder = InlineKeyboardBuilder()
    for item in shown:
        builder.button(
            text=f"{item.full_name[:18]} · {item.telegram_id}",
            callback_data=AdminCb(
                section="users", action="card", value=str(item.telegram_id)
            ).pack(),
        )
    builder.button(text="◀️ Foydalanuvchilar", callback_data=AdminCb(section="users", action="menu").pack())
    builder.adjust(1)
    text = "\n".join(lines)
    await answer(
        target,
        f"{prefix}\n\n{text}" if prefix else text,
        reply_markup=builder.as_markup(),
    )


async def _show_card(
    target: Message | CallbackQuery, session: AsyncSession, telegram_id: int, *, prefix: str = ""
) -> None:
    users = await UserService.list_for_admin(session, search=str(telegram_id))
    item = next((row for row in users if row.telegram_id == telegram_id), None)
    if item is None:
        await answer(target, "⚠️ Foydalanuvchi topilmadi.")
        return
    card = user_card(item)
    await answer(
        target,
        f"{prefix}\n\n{card}" if prefix else card,
        reply_markup=user_card_keyboard(telegram_id, item.is_blocked),
    )


async def _show_requests(
    target: Message | CallbackQuery, session: AsyncSession, *, prefix: str = ""
) -> None:
    requests = await list_class_change_requests(session)
    if not requests:
        await answer(
            target,
            f"{prefix}\n\n📨 Faol sinf o'zgartirish so'rovi yo'q." if prefix else "📨 Faol sinf o'zgartirish so'rovi yo'q.",
            reply_markup=admin_users_keyboard(),
        )
        return
    lines = [f"📨 <b>Sinf o'zgartirish so'rovlari ({len(requests)})</b>", ""]
    builder = InlineKeyboardBuilder()
    for request in requests[:10]:
        user = await user_repo.get_by_id(session, request.user_id)
        old_class = (
            await class_repo.get_by_id(session, request.from_class_id)
            if request.from_class_id
            else None
        )
        new_class = await class_repo.get_by_id(session, request.to_class_id)
        name = esc(user.full_name) if user else f"ID {request.user_id}"
        old_name = old_class.name if old_class else "—"
        new_name = new_class.name if new_class else "—"
        lines.append(f"• <b>#{request.id}</b> {name}: {esc(old_name)} → {esc(new_name)}")
        builder.button(
            text=f"#{request.id} ✅",
            callback_data=AdminCb(section="users", action="req_approve", value=str(request.id)).pack(),
        )
        builder.button(
            text=f"#{request.id} ❌",
            callback_data=AdminCb(section="users", action="req_reject", value=str(request.id)).pack(),
        )
    if len(requests) > 10:
        lines.append(f"… yana {len(requests) - 10} ta so'rov")
    markup = (
        request_keyboard(requests[0].id)
        if len(requests) == 1
        else builder.as_markup()
    )
    text = "\n".join(lines)
    await answer(
        target,
        f"{prefix}\n\n{text}" if prefix else text,
        reply_markup=markup,
    )


@router.message(F.text == BTN_ADMIN_USERS)
async def users_menu(message: Message, session: AsyncSession) -> None:
    if await require_admin(message, session, settings) is None:
        return
    await answer(message, "👥 <b>Foydalanuvchilar</b>\n\nAmalni tanlang:", reply_markup=admin_users_keyboard())


@router.callback_query(NavCb.filter(F.action == "users"))
async def users_back(callback: CallbackQuery, session: AsyncSession) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    await answer(callback, "👥 <b>Foydalanuvchilar</b>\n\nAmalni tanlang:", reply_markup=admin_users_keyboard())


@router.callback_query(ClassCb.filter(F.action == "filter_users"))
async def users_by_class(
    callback: CallbackQuery, callback_data: ClassCb, session: AsyncSession
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    await _show_users(callback, session, class_name=callback_data.value, prefix="✅ Sinf bo'yicha natijalar.")


@router.message(ChangeReview.note)
async def users_search_text(
    message: Message, state: FSMContext, session: AsyncSession
) -> None:
    if await require_admin(message, session, settings) is None:
        return
    data = await state.get_data()
    if not data.get("user_search"):
        return
    if message.text == BTN_CANCEL:
        await state.clear()
        await answer(message, "Qidirish bekor qilindi.", reply_markup=admin_users_keyboard())
        return
    term = " ".join((message.text or "").split())
    if not term or len(term) > 100:
        await answer(message, "⚠️ Qidiruv so'zi 1..100 belgi bo'lishi kerak.")
        return
    await state.clear()
    await _show_users(message, session, search=term, prefix="🔍 Qidiruv natijalari.")


@router.callback_query(AdminCb.filter(F.section == "users"))
async def users_action(
    callback: CallbackQuery,
    callback_data: AdminCb,
    state: FSMContext,
    session: AsyncSession,
    bot: Bot,
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    action = callback_data.action
    value = callback_data.value
    if action == "menu":
        await answer(callback, "👥 <b>Foydalanuvchilar</b>\n\nAmalni tanlang:", reply_markup=admin_users_keyboard())
        return
    if action == "all":
        await _show_users(callback, session)
        return
    if action == "filter":
        classes = await ClassService.all_view(session)
        await answer(
            callback,
            "🏫 Sinfni tanlang:",
            reply_markup=class_picker(classes, action="filter_users", back_action="users"),
        )
        return
    if action == "search":
        await state.update_data(user_search=True)
        await state.set_state(ChangeReview.note)
        await answer(
            callback,
            "🔍 Ism, familiya, username yoki Telegram ID yuboring:",
            reply_markup=simple_keyboard(BTN_CANCEL),
        )
        return
    if action == "requests":
        await _show_requests(callback, session)
        return
    if action == "card":
        try:
            telegram_id = int(value)
        except ValueError:
            await answer(callback, "⚠️ Noto'g'ri foydalanuvchi ID.")
            return
        await _show_card(callback, session, telegram_id)
        return
    if action in {"block", "unblock"}:
        try:
            telegram_id = int(value)
        except ValueError:
            await answer(callback, "⚠️ Noto'g'ri foydalanuvchi ID.")
            return
        try:
            await UserService.set_blocked(session, telegram_id, action == "block")
        except Exception as exc:
            await answer(callback, f"⚠️ Holat o'zgartirilmadi: {esc(exc)}")
            return
        label = "bloklandi" if action == "block" else "blokdan chiqarildi"
        await _show_card(callback, session, telegram_id, prefix=f"✅ Foydalanuvchi {label}.")
        return
    if action in {"req_approve", "req_reject"}:
        try:
            request_id = int(value)
        except ValueError:
            await answer(callback, "⚠️ Noto'g'ri so'rov raqami.")
            return
        approve = action == "req_approve"
        try:
            item, _ = await UserService.review_class_change(
                session,
                request_id,
                approve,
                callback.from_user.id,
                note="",
            )
        except Exception as exc:
            await answer(callback, f"⚠️ So'rov ko'rib chiqilmadi: {esc(exc)}")
            return
        user = await user_repo.get_by_id(session, item.user_id)
        if user is not None:
            notice = (
                "✅ Sizning sinf o'zgartirish so'rovingiz tasdiqlandi."
                if approve
                else "❌ Sizning sinf o'zgartirish so'rovingiz rad etildi."
            )
            try:
                await bot.send_message(chat_id=user.telegram_id, text=notice)
            except Exception:
                pass
        await _show_requests(callback, session, prefix="✅ So'rov ko'rib chiqildi.")
        return
    await answer(callback, "⚠️ Noma'lum amal.", reply_markup=admin_users_keyboard())
