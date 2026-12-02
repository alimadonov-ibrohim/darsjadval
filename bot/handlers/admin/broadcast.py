"""E'lon yuborish: matn → auditoriya → tasdiq → tarqatish."""

from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.text import esc
from backend.app.repositories.misc import add_delivery_log
from backend.app.repositories.users import list_users
from backend.app.services.ai_check import check as ai_check
from backend.app.services.announcements import AnnouncementService
from backend.app.services.classes import ClassService

from ...core.config import settings
from ...core.constants import BTN_ADMIN_BROADCAST, BTN_CANCEL
from ...keyboards.callbacks import AdminCb, ClassCb, ConfirmCb, NavCb
from ...keyboards.inline import class_picker, yes_no_keyboard
from ...keyboards.reply import simple_keyboard
from ...states.admin import Broadcast
from ...utils.helpers import answer, require_admin, show_admin_menu

router = Router(name="admin-broadcast")


def _target_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(
        text="👥 Barcha foydalanuvchilar",
        callback_data=AdminCb(section="broadcast", action="target", value="all").pack(),
    )
    builder.button(
        text="🏫 Sinf tanlash",
        callback_data=AdminCb(section="broadcast", action="target", value="class").pack(),
    )
    builder.button(text="◀️ Admin menyusi", callback_data=NavCb(action="admin").pack())
    builder.adjust(1, 1, 1)
    return builder.as_markup()


async def _confirm_target(
    target: Message | CallbackQuery, state: FSMContext, audience: str
) -> None:
    await state.update_data(audience=audience)
    data = await state.get_data()
    ai_note = await ai_check(
        "broadcast",
        {"text": str(data.get("text") or ""), "school": settings.school_name, "audience": audience},
    )
    note = ai_note.note()
    await answer(
        target,
        f"📣 <b>E'lon tasdiqi</b>\n\nAuditoriya: {esc(audience)}\n\nYuborishni tasdiqlaysizmi?"
        + (f"\n\n{note}" if note else ""),
        reply_markup=yes_no_keyboard("✅ Yuborish", "✏️ Qayta tanlash", value="broadcast_send"),
    )


@router.message(F.text == BTN_ADMIN_BROADCAST)
async def broadcast_start(message: Message, state: FSMContext, session: AsyncSession) -> None:
    if await require_admin(message, session, settings) is None:
        return
    await state.set_state(Broadcast.text)
    await answer(
        message,
        "📣 <b>Yangi e'lon</b>\n\nE'lon matnini yuboring:",
        reply_markup=simple_keyboard(BTN_CANCEL),
    )


@router.message(Broadcast.text)
async def broadcast_text(message: Message, state: FSMContext, session: AsyncSession) -> None:
    if await require_admin(message, session, settings) is None:
        return
    if message.text == BTN_CANCEL:
        await state.clear()
        await show_admin_menu(message)
        return
    text = " ".join((message.text or "").split())
    if not text or len(text) > 4000:
        await answer(message, "⚠️ E'lon matni 1..4000 belgi bo'lishi kerak.")
        return
    await state.update_data(text=text)
    await state.set_state(Broadcast.target)
    await answer(message, "🎯 Auditoriyani tanlang:", reply_markup=_target_keyboard())


@router.callback_query(NavCb.filter(F.action == "broadcast_target"), Broadcast.target)
async def broadcast_target_back(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    await answer(callback, "🎯 Auditoriyani tanlang:", reply_markup=_target_keyboard())


@router.callback_query(AdminCb.filter((F.section == "broadcast") & (F.action == "target")))
async def broadcast_target(
    callback: CallbackQuery, callback_data: AdminCb, state: FSMContext, session: AsyncSession
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    if callback_data.value == "class":
        classes = [row for row in await ClassService.all_view(session) if row["is_active"]]
        await answer(
            callback,
            "🏫 Sinfni tanlang:",
            reply_markup=class_picker(classes, action="broadcast_class", back_action="broadcast_target"),
        )
        return
    await _confirm_target(callback, state, "Barcha foydalanuvchilar")


@router.callback_query(ClassCb.filter(F.action == "broadcast_class"))
async def broadcast_class(
    callback: CallbackQuery, callback_data: ClassCb, state: FSMContext, session: AsyncSession
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    await _confirm_target(callback, state, callback_data.value)


@router.callback_query(
    ConfirmCb.filter((F.action == "yes") & (F.value == "broadcast_send")), Broadcast.target
)
async def broadcast_send(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
    bot: Bot,
) -> None:
    data = await state.get_data()
    text = str(data.get("text") or "").strip()
    audience = str(data.get("audience") or "Barcha foydalanuvchilar")
    if not text:
        await state.clear()
        await answer(callback, "⚠️ E'lon matni topilmadi, qaytadan urining.")
        return
    target_class = None if audience == "Barcha foydalanuvchilar" else audience
    announcement = await AnnouncementService.create(
        session,
        text=text,
        author_id=callback.from_user.id,
        target_class_name=target_class,
        author_name="Administrator",
    )
    users = await list_users(session, class_name=target_class, limit=500)
    message_text = f"📢 <b>{esc(settings.school_name)}</b>\n\n{esc(text)}"
    for user in users:
        try:
            await bot.send_message(chat_id=user.telegram_id, text=message_text)
            status = "sent"
            error = None
        except Exception as exc:
            status = "failed"
            error = str(exc)[:200]
        await add_delivery_log(session, announcement.id, user.telegram_id, status, error)
    stats = await AnnouncementService.stats(session, announcement.id)
    await state.clear()
    await answer(
        callback,
        "✅ <b>E'lon tarqatildi</b>\n\n"
        f"Auditoriya: {esc(audience)}\n"
        f"Yuborildi: {stats['sent']} · xatolik: {stats['failed']}",
    )


@router.callback_query(
    ConfirmCb.filter((F.action == "no") & (F.value == "broadcast_send")), Broadcast.target
)
async def broadcast_cancel(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession
) -> None:
    await state.clear()
    await answer(callback, "E'lon yuborish bekor qilindi.")
