"""Qo'ng'iroq jadvali: ko'rish, tahrirlash va standartga qaytarish."""

from __future__ import annotations

from datetime import datetime, time

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.text import esc
from backend.app.db.seed import DEFAULT_BELLS
from backend.app.repositories import schedules as slot_repo
from backend.app.services.ai_check import check as ai_check
from backend.app.services.schedule import ScheduleService

from ...core.config import settings
from ...core.constants import BTN_ADMIN_BELLS, BTN_CANCEL
from ...keyboards.callbacks import AdminCb, ConfirmCb, NavCb
from ...keyboards.inline import yes_no_keyboard
from ...keyboards.reply import simple_keyboard
from ...states.admin import BellEdit
from ...utils.helpers import answer, require_admin

router = Router(name="admin-bells")


def _time(value: object) -> tuple[bool, str]:
    text = str(value or "").strip().replace(".", ":")
    if not text:
        return False, ""
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            return True, datetime.strptime(text, fmt).strftime("%H:%M")
        except ValueError:
            continue
    return False, ""


def _bells_keyboard(periods: list[int]):
    builder = InlineKeyboardBuilder()
    for period in periods:
        builder.button(
            text=f"✏️ {period}-dars",
            callback_data=AdminCb(section="bells", action="edit", value=str(period)).pack(),
        )
    builder.button(
        text="🔄 Standartga qaytarish",
        callback_data=AdminCb(section="bells", action="reset").pack(),
    )
    builder.button(text="◀️ Admin menyusi", callback_data=NavCb(action="admin").pack())
    builder.adjust(3, 1, 1)
    return builder.as_markup()


async def _bells_view(
    target: Message | CallbackQuery, session: AsyncSession, *, prefix: str = ""
) -> None:
    bells = await ScheduleService.bells(session)
    lines = ["⏰ <b>Qo'ng'iroq jadvali</b>", ""]
    if not bells:
        lines.append("Qo'ng'iroq jadvali bo'sh.")
    for period, bell in bells.items():
        lines.append(
            f"<b>{period}.</b> {bell.start_time.strftime('%H:%M')} – "
            f"{bell.end_time.strftime('%H:%M')} · tanaffus {bell.break_after_minutes} daqiqa"
        )
    text = "\n".join(lines)
    await answer(
        target,
        f"{prefix}\n\n{text}" if prefix else text,
        reply_markup=_bells_keyboard(sorted(bells)),
    )


@router.message(F.text == BTN_ADMIN_BELLS)
async def bells_menu(message: Message, session: AsyncSession) -> None:
    if await require_admin(message, session, settings) is None:
        return
    await _bells_view(message, session)


@router.callback_query(AdminCb.filter((F.section == "bells") & (F.action == "edit")))
async def edit_bell_start(
    callback: CallbackQuery,
    callback_data: AdminCb,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    try:
        period = int(callback_data.value)
    except ValueError:
        await answer(callback, "⚠️ Noto'g'ri dars raqami.")
        return
    bells = await ScheduleService.bells(session)
    bell = bells.get(period)
    if bell is None:
        await answer(callback, "⚠️ Bu dars uchun qo'ng'iroq topilmadi.")
        return
    await state.update_data(
        period=period,
        start_time=bell.start_time.strftime("%H:%M"),
        end_time=bell.end_time.strftime("%H:%M"),
        break_after=bell.break_after_minutes,
    )
    await state.set_state(BellEdit.start_time)
    await answer(
        callback,
        f"✏️ <b>{period}-dars</b> boshlanish vaqti: {bell.start_time.strftime('%H:%M')}\n"
        "Yangi vaqtni HH:MM formatida yuboring:",
        reply_markup=simple_keyboard(BTN_CANCEL),
    )


@router.message(BellEdit.start_time)
async def bell_start_time(message: Message, state: FSMContext) -> None:
    if message.text == BTN_CANCEL:
        await state.clear()
        await answer(message, "Bekor qilindi.")
        return
    ok, value = _time(message.text)
    if not ok:
        await answer(message, "⚠️ Vaqtni HH:MM formatida yuboring.")
        return
    await state.update_data(start_time=value)
    await state.set_state(BellEdit.end_time)
    await answer(message, "🕑 Tugash vaqtini HH:MM formatida yuboring:")


@router.message(BellEdit.end_time)
async def bell_end_time(message: Message, state: FSMContext) -> None:
    if message.text == BTN_CANCEL:
        await state.clear()
        await answer(message, "Bekor qilindi.")
        return
    ok, value = _time(message.text)
    if not ok:
        await answer(message, "⚠️ Vaqtni HH:MM formatida yuboring.")
        return
    data = await state.get_data()
    if value <= data["start_time"]:
        await answer(message, "⚠️ Tugash vaqti boshlanishdan keyin bo'lishi kerak.")
        return
    await state.update_data(end_time=value)
    await state.set_state(BellEdit.break_after)
    await answer(message, "☕ Tanaffus (daviyligi) daqiqalarda yuboring (0..60):")


@router.message(BellEdit.break_after)
async def bell_break_after(message: Message, state: FSMContext) -> None:
    if message.text == BTN_CANCEL:
        await state.clear()
        await answer(message, "Bekor qilindi.")
        return
    try:
        pause = int(str(message.text).strip())
    except ValueError:
        await answer(message, "⚠️ Tanaffusni butun son sifatida yuboring (masalan: 10).")
        return
    if not 0 <= pause <= 60:
        await answer(message, "⚠️ Tanaffus 0..60 daqiqa oralig'ida bo'lishi kerak.")
        return
    await state.update_data(break_after=pause)
    data = await state.get_data()
    period = int(data["period"])
    ai_note = await ai_check(
        "bell",
        {
            "period": period,
            "start_time": data["start_time"],
            "end_time": data["end_time"],
            "break_after_minutes": pause,
        },
    )
    note = ai_note.note()
    await answer(
        message,
        f"✅ <b>{period}-dars</b>: {esc(data['start_time'])} – {esc(data['end_time'])}, "
        f"tanaffus {pause} daqiqa.\n\nSaqlashni tasdiqlaysizmi?"
        + (f"\n\n{note}" if note else ""),
        reply_markup=yes_no_keyboard("✅ Saqlash", "✏️ Qayta kiritish", value=f"bell:{period}"),
    )


@router.callback_query(ConfirmCb.filter((F.action == "yes") & (F.value.startswith("bell:"))))
async def bell_save(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    data = await state.get_data()
    if not data.get("period"):
        await state.clear()
        await answer(callback, "⚠️ Ma'lumotlar topilmadi, qaytadan urining.")
        return
    period = int(data["period"])
    values = [
        {
            "period": item.period,
            "start_time": item.start_time,
            "end_time": item.end_time,
            "break_after_minutes": item.break_after_minutes,
            "is_active": item.is_active,
        }
        for item in await slot_repo.list_bells(session)
    ]
    target = next((item for item in values if item["period"] == period), None)
    if target is None:
        target = {
            "period": period,
            "start_time": time(8, 0),
            "end_time": time(8, 45),
            "break_after_minutes": 0,
            "is_active": True,
        }
        values.append(target)
    target["start_time"] = time.fromisoformat(data["start_time"])
    target["end_time"] = time.fromisoformat(data["end_time"])
    target["break_after_minutes"] = int(data["break_after"])
    values.sort(key=lambda item: item["period"])
    await slot_repo.replace_bells(session, values)
    await state.clear()
    await _bells_view(callback, session, prefix="✅ Qo'ng'iroq jadvali saqlandi.")


@router.callback_query(ConfirmCb.filter((F.action == "no") & (F.value.startswith("bell:"))))
async def bell_restart(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    data = await state.get_data()
    period = int(data.get("period", 0))
    await state.set_state(BellEdit.start_time)
    await answer(
        callback,
        f"✏️ <b>{period}-dars</b> uchun yangi boshlanish vaqtini HH:MM formatida yuboring:",
        reply_markup=simple_keyboard(BTN_CANCEL),
    )


@router.callback_query(AdminCb.filter((F.section == "bells") & (F.action == "reset")))
async def reset_bells_ask(callback: CallbackQuery, session: AsyncSession) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    await answer(
        callback,
        "🔄 Qo'ng'iroq jadvalini standart (08:00–13:25) holatga qaytarishni tasdiqlaysizmi?",
        reply_markup=yes_no_keyboard("✅ Ha, tiklash", "❌ Yo'q", value="reset_bells"),
    )


@router.callback_query(ConfirmCb.filter((F.action == "yes") & (F.value == "reset_bells")))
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
    await slot_repo.replace_bells(session, values)
    await _bells_view(callback, session, prefix="✅ Standart jadval tiklandi.")


@router.callback_query(ConfirmCb.filter((F.action == "no") & (F.value == "reset_bells")))
async def reset_bells_cancel(callback: CallbackQuery, session: AsyncSession) -> None:
    await _bells_view(callback, session)
