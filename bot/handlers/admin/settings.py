"""Sozlamalar: maktab ma'lumotlari, sinflar va qo'ng'iroqlarni tiklash."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.constants import GRADES, letters_for_grade, parse_class_name
from backend.app.core.text import esc
from backend.app.db.seed import DEFAULT_BELLS
from backend.app.repositories.misc import get_setting, set_setting
from backend.app.repositories.schedules import replace_bells
from backend.app.services.classes import ClassService

from ...core.config import settings
from ...core.constants import BTN_ADMIN_SETTINGS, BTN_CANCEL
from ...keyboards.callbacks import AdminCb, ConfirmCb, NavCb
from ...keyboards.inline import class_toggle_keyboard, settings_keyboard, yes_no_keyboard
from ...keyboards.reply import simple_keyboard
from ...states.admin import SettingsEdit
from ...utils.helpers import answer, require_admin

router = Router(name="admin-settings")

_VALUE_KEYS: dict[str, str] = {
    "school_name": "maktab nomi",
    "contact": "kontakt",
    "timezone": "vaqt zonasi",
    "admins": "administratorlar",
}


async def _classes_view(
    target: Message | CallbackQuery, session: AsyncSession, *, prefix: str = ""
) -> None:
    classes = await ClassService.all_view(session)
    grouped: dict[int, list[dict]] = {}
    for item in classes:
        grouped.setdefault(int(item["grade"]), []).append(item)
    lines = ["🏫 <b>Sinflar boshqaruvi</b>", ""]
    if not grouped:
        lines.append("Hozircha sinflar yo'q.")
    for grade in sorted(grouped):
        marks = "  ".join(
            f"{'✅' if item['is_active'] else '⬜'} {item['letter']}"
            for item in sorted(grouped[grade], key=lambda row: row["letter"])
        )
        lines.append(f"<b>{grade}-sinf:</b> {esc(marks)}")
    builder = InlineKeyboardBuilder()
    for grade in sorted(set(grouped) | set(GRADES)):
        builder.button(
            text=f"{grade}-sinf",
            callback_data=AdminCb(section="classes", action="grade", value=str(grade)).pack(),
        )
    builder.button(
        text="➕ Yangi sinf",
        callback_data=AdminCb(section="classes", action="create").pack(),
    )
    builder.button(text="◀️ Sozlamalar", callback_data=NavCb(action="settings").pack())
    builder.button(text="◀️ Admin menyusi", callback_data=NavCb(action="admin").pack())
    builder.adjust(4, 1, 1, 1)
    text = "\n".join(lines)
    await answer(
        target,
        f"{prefix}\n\n{text}" if prefix else text,
        reply_markup=builder.as_markup(),
    )


def _create_grade_keyboard():
    builder = InlineKeyboardBuilder()
    for grade in GRADES:
        builder.button(
            text=f"{grade}-sinf",
            callback_data=AdminCb(section="classes", action="create_grade", value=str(grade)).pack(),
        )
    builder.button(text="◀️ Sinflar", callback_data=AdminCb(section="classes", action="list").pack())
    builder.adjust(4, 3, 1)
    return builder.as_markup()


def _create_letter_keyboard(grade: int):
    builder = InlineKeyboardBuilder()
    for letter in letters_for_grade(grade):
        builder.button(
            text=f"{grade}-{letter}",
            callback_data=AdminCb(section="classes", action="create", value=f"{grade}-{letter}").pack(),
        )
    builder.button(text="◀️ Sinf raqami", callback_data=AdminCb(section="classes", action="create").pack())
    builder.adjust(3, 1)
    return builder.as_markup()


@router.message(F.text == BTN_ADMIN_SETTINGS)
async def settings_menu(message: Message, session: AsyncSession) -> None:
    if await require_admin(message, session, settings) is None:
        return
    await answer(message, "⚙️ <b>Sozlamalar</b>\n\nBo'limni tanlang:", reply_markup=settings_keyboard())


@router.callback_query(NavCb.filter(F.action == "settings"))
async def settings_back(callback: CallbackQuery, session: AsyncSession) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    await answer(callback, "⚙️ <b>Sozlamalar</b>\n\nBo'limni tanlang:", reply_markup=settings_keyboard())


@router.callback_query(AdminCb.filter(F.section == "settings"))
async def settings_action(
    callback: CallbackQuery, callback_data: AdminCb, state: FSMContext, session: AsyncSession
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    action = callback_data.action
    if action in _VALUE_KEYS:
        current = await get_setting(session, action, {"value": ""})
        await state.update_data(setting_key=action)
        await state.set_state(SettingsEdit.value)
        await answer(
            callback,
            f"✏️ <b>{_VALUE_KEYS[action]}</b> uchun yangi qiymat yuboring.\n"
            f"Hozirgi: {esc(current.get('value') or '—')}",
            reply_markup=simple_keyboard(BTN_CANCEL),
        )
        return
    if action == "classes":
        await _classes_view(callback, session)
        return
    if action == "reset_bells":
        await answer(
            callback,
            "🔄 Qo'ng'iroqlarni standart jadvalga qaytarishni tasdiqlaysizmi?",
            reply_markup=yes_no_keyboard("✅ Ha", "❌ Yo'q", value="settings_reset_bells"),
        )
        return
    await answer(callback, "⚠️ Noma'lum sozlama bo'limi.", reply_markup=settings_keyboard())


@router.message(SettingsEdit.value)
async def settings_value(message: Message, state: FSMContext, session: AsyncSession) -> None:
    if await require_admin(message, session, settings) is None:
        return
    if message.text == BTN_CANCEL:
        await state.clear()
        await answer(message, "Bekor qilindi.", reply_markup=settings_keyboard())
        return
    data = await state.get_data()
    key = str(data.get("setting_key") or "")
    if key not in _VALUE_KEYS:
        await state.clear()
        await answer(message, "⚠️ Sozlama aniqlanmadi.", reply_markup=settings_keyboard())
        return
    value = " ".join((message.text or "").split())
    if not value or len(value) > 500:
        await answer(message, "⚠️ Qiymat 1..500 belgi bo'lishi kerak.")
        return
    await set_setting(session, key, {"value": value})
    await state.clear()
    await answer(
        message,
        f"✅ <b>{_VALUE_KEYS[key]}</b> saqlandi: {esc(value)}",
        reply_markup=settings_keyboard(),
    )


@router.callback_query(AdminCb.filter(F.section == "classes"))
async def classes_action(
    callback: CallbackQuery, callback_data: AdminCb, session: AsyncSession
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    action = callback_data.action
    value = callback_data.value
    if action in {"list", "classes"} or not value:
        if action == "create":
            await answer(callback, "➕ Sinf raqamini tanlang:", reply_markup=_create_grade_keyboard())
            return
        await _classes_view(callback, session)
        return
    if action == "grade":
        try:
            grade = int(value)
        except ValueError:
            await answer(callback, "⚠️ Noto'g'ri sinf raqami.")
            return
        letters = {
            item["letter"]: item["is_active"]
            for item in await ClassService.all_view(session)
            if int(item["grade"]) == grade
        }
        await answer(
            callback,
            f"🏫 <b>{grade}-sinflar</b>\n\nFaol sinflar belgilangan. Tugmani bosib holatni o'zgartiring:",
            reply_markup=class_toggle_keyboard(grade, letters),
        )
        return
    if action == "toggle":
        parsed = parse_class_name(value)
        if parsed is None:
            await answer(callback, "⚠️ Noto'g'ri sinf nomi.")
            return
        grade, letter = parsed
        target = next(
            (
                item
                for item in await ClassService.all_view(session)
                if item["name"] == f"{grade}-{letter}"
            ),
            None,
        )
        if target is None:
            await answer(callback, "⚠️ Sinf topilmadi.")
            return
        await ClassService.toggle(session, target["id"], not target["is_active"])
        letters = {
            item["letter"]: item["is_active"]
            for item in await ClassService.all_view(session)
            if int(item["grade"]) == grade
        }
        await answer(
            callback,
            f"✅ {grade}-{letter} holati yangilandi.",
            reply_markup=class_toggle_keyboard(grade, letters),
        )
        return
    if action == "create_grade":
        try:
            grade = int(value)
        except ValueError:
            await answer(callback, "⚠️ Noto'g'ri sinf raqami.")
            return
        await answer(callback, f"➕ <b>{grade}-sinf</b> uchun harfni tanlang:", reply_markup=_create_letter_keyboard(grade))
        return
    if action == "create":
        parsed = parse_class_name(value)
        if parsed is None:
            await answer(callback, "⚠️ Noto'g'ri sinf nomi.")
            return
        grade, letter = parsed
        names = await ClassService.ensure_letters(session, grade, [letter], is_active=True)
        await _classes_view(callback, session, prefix=f"✅ {', '.join(names)} yaratildi yoki allaqachon mavjud.")
        return
    await answer(callback, "⚠️ Noma'lum amal.", reply_markup=settings_keyboard())


@router.callback_query(ConfirmCb.filter((F.action == "yes") & (F.value == "settings_reset_bells")))
async def reset_bells_confirm(callback: CallbackQuery, session: AsyncSession) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    values = [
        {
            "period": period,
            "start_time": start,
            "end_time": end,
            "break_after_minutes": pause,
            "is_active": True,
        }
        for period, start, end, pause in DEFAULT_BELLS
    ]
    await replace_bells(session, values)
    await answer(callback, "✅ Qo'ng'iroq jadvali standart holatga qaytarildi.", reply_markup=settings_keyboard())


@router.callback_query(ConfirmCb.filter((F.action == "no") & (F.value == "settings_reset_bells")))
async def reset_bells_cancel(callback: CallbackQuery, session: AsyncSession) -> None:
    await answer(callback, "Bekor qilindi.", reply_markup=settings_keyboard())
