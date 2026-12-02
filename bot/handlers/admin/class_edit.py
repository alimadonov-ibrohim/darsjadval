"""Sinf ma'lumotlarini tahrirlash: nomi/harfi va faol holati."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.constants import parse_class_name
from backend.app.core.errors import AppError
from backend.app.core.text import esc
from backend.app.services.ai_check import check as ai_check
from backend.app.services.classes import ClassService

from ...core.config import settings
from ...core.constants import BTN_ADMIN_CLASS_EDIT, BTN_CANCEL
from ...keyboards.callbacks import AdminCb, ClassCb, ConfirmCb, NavCb
from ...keyboards.inline import class_picker, yes_no_keyboard
from ...keyboards.reply import simple_keyboard
from ...states.admin import ClassEdit
from ...utils.helpers import answer, require_admin

router = Router(name="admin-class-edit")


async def _picker(target: Message | CallbackQuery, session: AsyncSession, *, prefix: str = "") -> None:
    classes = await ClassService.all_view(session)
    if not classes:
        await answer(target, "⚠️ Hozircha sinflar yo'q.")
        return
    builder = class_picker(
        classes,
        action="class_edit",
        back_action="admin",
        per_page=max(len(classes), 1),  # barcha sinflar bitta sahifada (7-C ham ko'rinadi)
    )
    builder.inline_keyboard.insert(
        0,
        [
            InlineKeyboardButton(
                text="🔍 Sinf nomini yozing",
                callback_data=AdminCb(section="class_edit", action="find").pack(),
            )
        ],
    )
    await answer(
        target,
        (f"{prefix}\n\n" if prefix else "")
        + "✏️ <b>Sinf ma'lumotlarini o'zgartirish</b>\n\nTahrir qilish uchun sinfni tanlang:",
        reply_markup=builder,
    )


def _card_keyboard(class_name: str, active: bool) -> InlineKeyboardBuilder:
    builder = InlineKeyboardBuilder()
    builder.button(
        text="✏️ Nomi / harfi",
        callback_data=AdminCb(section="class_edit", action="rename", value=class_name).pack(),
    )
    builder.button(
        text="✅ Faol" if active else "⬜ Faol emas",
        callback_data=AdminCb(section="class_edit", action="toggle", value=class_name).pack(),
    )
    builder.button(
        text="🗑 Sinfni o'chirish",
        callback_data=AdminCb(section="class_edit", action="delete", value=class_name).pack(),
    )
    builder.button(text="◀️ Sinflar", callback_data=NavCb(action="class_edit").pack())
    builder.button(text="🏠 Admin menyusi", callback_data=NavCb(action="admin").pack())
    builder.adjust(1, 1, 1, 2)
    return builder


async def _show_card(
    target: Message | CallbackQuery, session: AsyncSession, class_name: str, *, prefix: str = ""
) -> None:
    item = next(
        (row for row in await ClassService.all_view(session) if row["name"] == class_name),
        None,
    )
    if item is None:
        await answer(target, "⚠️ Sinf topilmadi.")
        return
    text = (
        "🏫 <b>Sinf ma'lumotlari</b>\n\n"
        f"Nomi: <b>{esc(item['name'])}</b>\n"
        f"Sinf: <b>{item['grade']}</b> · Harf: <b>{esc(item['letter'])}</b>\n"
        f"Holat: {'✅ Faol' if item['is_active'] else '⬜ Faol emas'}"
    )
    await answer(
        target,
        f"{prefix}\n\n{text}" if prefix else text,
        reply_markup=_card_keyboard(item["name"], bool(item["is_active"])).as_markup(),
    )


@router.message(F.text == BTN_ADMIN_CLASS_EDIT)
async def class_edit_menu(message: Message, session: AsyncSession, state: FSMContext) -> None:
    if await require_admin(message, session, settings) is None:
        return
    await state.clear()
    await _picker(message, session)


@router.callback_query(NavCb.filter(F.action == "class_edit"))
async def class_edit_back(
    callback: CallbackQuery, session: AsyncSession, state: FSMContext
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    await state.clear()
    await _picker(callback, session)


@router.callback_query(ClassCb.filter(F.action == "class_edit"))
async def class_edit_pick(
    callback: CallbackQuery, callback_data: ClassCb, session: AsyncSession
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    await _show_card(callback, session, callback_data.value)


@router.callback_query(AdminCb.filter(F.section == "class_edit"))
async def class_edit_action(
    callback: CallbackQuery, callback_data: AdminCb, state: FSMContext, session: AsyncSession
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    class_name = callback_data.value
    if callback_data.action == "find":
        await state.set_state(ClassEdit.find)
        await answer(
            callback,
            "🔍 Sinf nomini yuboring. Masalan: <code>7-C</code>\n\nBekor qilish uchun tugmani bosing.",
            reply_markup=simple_keyboard(BTN_CANCEL),
        )
        return
    if callback_data.action == "rename":
        await state.update_data(class_name=class_name)
        await state.set_state(ClassEdit.new_name)
        await answer(
            callback,
            f"✏️ <b>{esc(class_name)}</b> uchun yangi nom yuboring.\n"
            "Masalan: <code>7-B</code>\n\nBekor qilish uchun tugmani bosing.",
            reply_markup=simple_keyboard(BTN_CANCEL),
        )
        return
    if callback_data.action == "toggle":
        item = next(
            (row for row in await ClassService.all_view(session) if row["name"] == class_name),
            None,
        )
        if item is None:
            await answer(callback, "⚠️ Sinf topilmadi.")
            return
        await ClassService.toggle(session, item["id"], not item["is_active"])
        await _show_card(callback, session, class_name, prefix="✅ Holat yangilandi.")
        return
    if callback_data.action == "delete":
        items = await ClassService.all_view(session)
        current = next((row for row in items if row["name"] == class_name), None)
        if current is None:
            await answer(callback, "⚠️ Sinf topilmadi.")
            return
        summary = await ClassService.delete_summary(session, current["id"])
        await answer(
            callback,
            "🗑 <b>Sinfni o'chirish</b>\n\n"
            f"Sinf: <b>{esc(class_name)}</b>\n"
            f"👥 Foydalanuvchilar: <b>{summary['users']}</b>\n"
            f"📅 Haftalik jadval: <b>{summary['schedules']}</b> dars\n"
            f"📆 Aniq darslar: <b>{summary['lessons']}</b>\n\n"
            "Foydalanuvchilar sinfsiz qoladi, ularning jadvali o'chiriladi. "
            "Sinfga yo'naltirilgan e'lonlar umumiy bo'ladi.\n\n"
            "Rostdan ham o'chirishni xohlaysizmi?",
            reply_markup=yes_no_keyboard(
                yes_text="🗑 Ha, o'chirish",
                no_text="❌ Yo'q",
                value=f"delclass:{class_name}",
            ),
        )
        return
    await answer(callback, "⚠️ Noma'lum amal.")


@router.message(ClassEdit.find, F.text == BTN_CANCEL)
async def find_cancel(message: Message, session: AsyncSession, state: FSMContext) -> None:
    if await require_admin(message, session, settings) is None:
        return
    await state.clear()
    await _picker(message, session, prefix="Bekor qilindi.")


@router.message(ClassEdit.find)
async def find_class(message: Message, session: AsyncSession, state: FSMContext) -> None:
    if await require_admin(message, session, settings) is None:
        return
    parsed = parse_class_name((message.text or "").strip())
    name = f"{parsed[0]}-{parsed[1]}" if parsed else "".join((message.text or "").upper().split())
    item = next(
        (row for row in await ClassService.all_view(session) if row["name"] == name),
        None,
    )
    if item is None:
        await answer(message, f"⚠️ <b>{esc(name)}</b> sinfi topilmadi. Masalan: <code>7-C</code>")
        return
    await state.clear()
    await _show_card(message, session, name)


@router.callback_query(ConfirmCb.filter((F.action == "yes") & (F.value.startswith("delclass:"))))
async def delete_confirm(
    callback: CallbackQuery, callback_data: ConfirmCb, state: FSMContext, session: AsyncSession
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    class_name = callback_data.value.split(":", 1)[1]
    current = next(
        (row for row in await ClassService.all_view(session) if row["name"] == class_name),
        None,
    )
    if current is None:
        await answer(callback, "⚠️ Sinf topilmadi.")
        return
    try:
        result = await ClassService.delete(session, current["id"])
    except AppError as exc:
        await answer(callback, f"⚠️ {esc(exc.message)}")
        return
    await state.clear()
    await _picker(
        callback,
        session,
        prefix=(
            f"✅ <b>{esc(result['name'])}</b> o'chirildi.\n"
            f"{result['users']} nafar foydalanuvchi sinfsiz qoldi, "
            f"{result['schedules'] + result['lessons']} ta dars o'chirildi."
        ),
    )


@router.callback_query(ConfirmCb.filter((F.action == "no") & (F.value.startswith("delclass:"))))
async def delete_cancel(
    callback: CallbackQuery, callback_data: ConfirmCb, session: AsyncSession
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    class_name = callback_data.value.split(":", 1)[1]
    await _show_card(callback, session, class_name, prefix="Bekor qilindi.")


@router.message(ClassEdit.new_name)
async def class_edit_save(
    message: Message, state: FSMContext, session: AsyncSession
) -> None:
    if await require_admin(message, session, settings) is None:
        return
    data = await state.get_data()
    old_name = str(data.get("class_name") or "")
    if message.text == BTN_CANCEL:
        await state.clear()
        await _picker(message, session, prefix="Bekor qilindi.")
        return
    parsed = parse_class_name((message.text or "").strip())
    if parsed is None:
        await answer(message, "⚠️ Noto'g'ri nom. Masalan: <code>7-B</code>")
        return
    value = f"{parsed[0]}-{parsed[1]}"
    items = await ClassService.all_view(session)
    current = next((row for row in items if row["name"] == old_name), None)
    if current is None:
        await state.clear()
        await answer(message, "⚠️ Sinf topilmadi.")
        return
    try:
        updated = await ClassService.rename(session, current["id"], value)
    except AppError as exc:
        await answer(message, f"⚠️ {esc(exc.message)}")
        return
    ai_note = await ai_check(
        "class_edit",
        {"old_name": old_name, "new_name": value, "active": updated["is_active"]},
    )
    await state.clear()
    await _show_card(
        message,
        session,
        value,
        prefix=f"✅ {esc(old_name)} → <b>{esc(value)}</b>\nFoydalanuvchilar ham yangilandi."
        + (f"\n\n{ai_note.note()}" if ai_note.available else ""),
    )
