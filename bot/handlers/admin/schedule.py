"""Jadvalni qo'lda boshqarish: sinf → kun → dars qo'shish/tahrirlash/o'chirish."""

from __future__ import annotations

from datetime import datetime, time

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.constants import DAYS_UZ
from backend.app.core.text import esc
from backend.app.db.models import ScheduleSlot
from backend.app.repositories import schedules as slot_repo
from backend.app.services.ai_check import check as ai_check
from backend.app.services.classes import ClassService
from backend.app.services.schedule import ScheduleService

from ...core.config import settings
from ...core.constants import BTN_ADMIN_SCHEDULE, BTN_CANCEL
from ...keyboards.callbacks import AdminCb, ClassCb, ConfirmCb, NavCb
from ...keyboards.inline import class_picker, confirm_keyboard, yes_no_keyboard
from ...keyboards.reply import simple_keyboard
from ...states.admin import AddSchedule
from ...utils.helpers import answer, require_admin, show_admin_menu

router = Router(name="admin-schedule")


def _time(value: object) -> tuple[bool, str]:
    """(muvaffaqiyat, 'HH:MM') — bo'sh qiymat ham muvaffaqiyat hisoblanadi."""
    text = str(value or "").strip().replace(".", ":")
    if not text or text in {"-", "—", "0", "0:0"}:
        return True, ""
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            return True, datetime.strptime(text, fmt).strftime("%H:%M")
        except ValueError:
            continue
    return False, ""


def _parse_context(value: str) -> tuple[str, int]:
    class_name, _, raw_day = value.partition("|")
    try:
        day = int(raw_day)
    except ValueError:
        day = 1
    return class_name, day if day in DAYS_UZ else 1


def _slot_value(action: str, slot_id: int, class_name: str, day: int) -> str:
    return f"{action}|{slot_id}|{class_name}|{day}"


def _parse_slot_value(value: str) -> tuple[int, str, int] | None:
    parts = value.split("|")
    if len(parts) != 4:
        return None
    try:
        return int(parts[1]), parts[2], int(parts[3])
    except ValueError:
        return None


def _days_keyboard(class_name: str):
    builder = InlineKeyboardBuilder()
    for day, name in DAYS_UZ.items():
        builder.button(
            text=name,
            callback_data=AdminCb(
                section="schedule", action="day", value=f"{class_name}|{day}"
            ).pack(),
        )
    builder.button(text="◀️ Sinflar", callback_data=NavCb(action="schedule").pack())
    builder.button(text="◀️ Admin menyusi", callback_data=NavCb(action="admin").pack())
    builder.adjust(2, 2, 2, 1, 1)
    return builder.as_markup()


async def _day_text(session: AsyncSession, class_name: str, day: int) -> str:
    classes = await ClassService.all_view(session)
    item = next((row for row in classes if row["name"] == class_name.upper()), None)
    if item is None:
        return f"⚠️ {esc(class_name)} sinfi topilmadi."
    bells = await ScheduleService.bells(session)
    slots = await slot_repo.list_slots(session, class_id=item["id"], day_of_week=day)
    lines = [f"📅 <b>{esc(DAYS_UZ[day])} — {esc(class_name)}</b>", ""]
    if not slots:
        lines.append("Bu kunga darslar kiritilmagan.")
    for slot in slots:
        bell = bells.get(slot.period)
        start = slot.start_time or (bell.start_time if bell else None)
        end = slot.end_time or (bell.end_time if bell else None)
        times = f"{start.strftime('%H:%M') if start else '—'}–{end.strftime('%H:%M') if end else '—'}"
        lines.append(f"<b>{slot.period}.</b> {esc(slot.subject_name)} · {esc(times)}")
        details: list[str] = []
        if slot.teacher_name:
            details.append(f"👤 {esc(slot.teacher_name)}")
        if slot.room:
            details.append(f"🚪 {esc(slot.room)}")
        if details:
            lines.append("   " + "  ".join(details))
    return "\n".join(lines)


async def _show_day(
    target: Message | CallbackQuery,
    session: AsyncSession,
    class_name: str,
    day: int,
    *,
    prefix: str = "",
) -> None:
    classes = await ClassService.all_view(session)
    item = next((row for row in classes if row["name"] == class_name.upper()), None)
    if item is None:
        await answer(target, f"⚠️ {esc(class_name)} sinfi topilmadi.")
        return
    slots = await slot_repo.list_slots(session, class_id=item["id"], day_of_week=day)
    builder = InlineKeyboardBuilder()
    builder.button(
        text="➕ Qo'shish",
        callback_data=AdminCb(
            section="schedule", action="add", value=f"{class_name}|{day}"
        ).pack(),
    )
    for slot in slots:
        builder.button(
            text=f"✏️ {slot.period}-dars",
            callback_data=AdminCb(
                section="schedule",
                action="edit",
                value=_slot_value("edit", slot.id, class_name, day),
            ).pack(),
        )
        builder.button(
            text=f"🗑 {slot.period}-dars",
            callback_data=AdminCb(
                section="schedule",
                action="delete",
                value=_slot_value("del", slot.id, class_name, day),
            ).pack(),
        )
    builder.button(
        text="◀️ Kunlar",
        callback_data=NavCb(action="schedule_days", value=class_name).pack(),
    )
    builder.button(text="◀️ Admin menyusi", callback_data=NavCb(action="admin").pack())
    builder.adjust(1)
    text = await _day_text(session, class_name, day)
    await answer(target, f"{prefix}\n\n{text}" if prefix else text, reply_markup=builder.as_markup())


@router.message(F.text == BTN_ADMIN_SCHEDULE)
async def schedule_menu(message: Message, session: AsyncSession) -> None:
    if await require_admin(message, session, settings) is None:
        return
    classes = await ClassService.all_view(session)
    await answer(
        message,
        "📝 <b>Jadvalni boshqarish</b>\n\nSinfni tanlang:",
        reply_markup=class_picker(classes, action="pick", back_action="schedule"),
    )


@router.callback_query(NavCb.filter(F.action == "schedule"))
async def schedule_back(callback: CallbackQuery, session: AsyncSession) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    classes = await ClassService.all_view(session)
    await answer(
        callback,
        "📝 <b>Jadvalni boshqarish</b>\n\nSinfni tanlang:",
        reply_markup=class_picker(classes, action="pick", back_action="schedule"),
    )


@router.callback_query(ClassCb.filter(F.action == "pick"))
async def pick_class(
    callback: CallbackQuery, callback_data: ClassCb, session: AsyncSession
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    class_name = callback_data.value
    await answer(
        callback,
        f"📅 <b>{esc(class_name)}</b> uchun kun tanlang:",
        reply_markup=_days_keyboard(class_name),
    )


@router.callback_query(NavCb.filter(F.action == "schedule_days"))
async def back_to_days(
    callback: CallbackQuery, callback_data: NavCb, session: AsyncSession
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    class_name = callback_data.value
    if not class_name:
        classes = await ClassService.all_view(session)
        await answer(
            callback,
            "Sinfni tanlang:",
            reply_markup=class_picker(classes, action="pick", back_action="schedule"),
        )
        return
    await answer(
        callback,
        f"📅 <b>{esc(class_name)}</b> uchun kun tanlang:",
        reply_markup=_days_keyboard(class_name),
    )


@router.callback_query(AdminCb.filter((F.section == "schedule") & (F.action == "day")))
async def show_day(
    callback: CallbackQuery, callback_data: AdminCb, session: AsyncSession
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    class_name, day = _parse_context(callback_data.value)
    await _show_day(callback, session, class_name, day)


@router.callback_query(AdminCb.filter((F.section == "schedule") & (F.action == "add")))
async def add_slot_start(
    callback: CallbackQuery,
    callback_data: AdminCb,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    class_name, day = _parse_context(callback_data.value)
    item = next(
        (
            row
            for row in await ClassService.all_view(session)
            if row["name"] == class_name.upper()
        ),
        None,
    )
    if item is None:
        await answer(callback, "⚠️ Sinf topilmadi.")
        return
    existing = await slot_repo.list_slots(session, class_id=item["id"], day_of_week=day)
    used = {slot.period for slot in existing}
    period = next((number for number in range(1, 13) if number not in used), None)
    if period is None:
        await answer(callback, "⚠️ Bu kunga 12 tadan ortiq dars qo'shib bo'lmaydi.")
        return
    await state.update_data(
        mode="add", class_name=class_name, day=day, period=period
    )
    await state.set_state(AddSchedule.subject)
    await answer(
        callback,
        f"➕ <b>{esc(class_name)} · {esc(DAYS_UZ[day])} · {period}-dars</b>\n\nFan nomini yuboring:",
        reply_markup=simple_keyboard(BTN_CANCEL),
    )


@router.callback_query(AdminCb.filter((F.section == "schedule") & (F.action == "edit")))
async def edit_slot_start(
    callback: CallbackQuery,
    callback_data: AdminCb,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    parsed = _parse_slot_value(callback_data.value)
    if parsed is None:
        await answer(callback, "⚠️ Noto'g'ri dars identifikatori.")
        return
    slot_id, class_name, day = parsed
    slot = await slot_repo.get_slot(session, slot_id)
    if slot is None:
        await answer(callback, "⚠️ Dars topilmadi.")
        return
    await state.update_data(
        mode="edit",
        slot_id=slot_id,
        class_name=class_name,
        day=day,
        period=slot.period,
        subject=slot.subject_name,
        teacher=slot.teacher_name,
        room=slot.room,
        start_time=slot.start_time.strftime("%H:%M") if slot.start_time else "",
        end_time=slot.end_time.strftime("%H:%M") if slot.end_time else "",
    )
    await state.set_state(AddSchedule.subject)
    await answer(
        callback,
        f"✏️ <b>{esc(class_name)} · {esc(DAYS_UZ[day])} · {slot.period}-dars</b>\n\n"
        f"Hozirgi fan: {esc(slot.subject_name)}\nYangi fan nomini yuboring:",
        reply_markup=simple_keyboard(BTN_CANCEL),
    )


@router.callback_query(AdminCb.filter((F.section == "schedule") & (F.action == "delete")))
async def delete_slot_ask(
    callback: CallbackQuery, callback_data: AdminCb, session: AsyncSession
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    parsed = _parse_slot_value(callback_data.value)
    if parsed is None:
        await answer(callback, "⚠️ Noto'g'ri dars identifikatori.")
        return
    slot_id, _, _ = parsed
    slot = await slot_repo.get_slot(session, slot_id)
    if slot is None:
        await answer(callback, "⚠️ Dars topilmadi.")
        return
    await answer(
        callback,
        f"🗑 <b>{esc(slot.subject_name)}</b> ({slot.period}-dars) ni o'chirishni tasdiqlaysizmi?",
        reply_markup=yes_no_keyboard(
            "🗑 Ha, o'chirish", "◀️ Yo'q", value=callback_data.value
        ),
    )


@router.callback_query(ConfirmCb.filter((F.action == "yes") & (F.value.startswith("del|"))))
async def delete_slot_confirm(
    callback: CallbackQuery, callback_data: ConfirmCb, session: AsyncSession
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    parsed = _parse_slot_value(callback_data.value)
    if parsed is None:
        await answer(callback, "⚠️ Noto'g'ri dars identifikatori.")
        return
    slot_id, class_name, day = parsed
    await session.execute(delete(ScheduleSlot).where(ScheduleSlot.id == slot_id))
    await session.flush()
    await _show_day(callback, session, class_name, day, prefix="✅ Dars o'chirildi.")


@router.callback_query(ConfirmCb.filter((F.action == "no") & (F.value.startswith("del|"))))
async def delete_slot_cancel(
    callback: CallbackQuery, callback_data: ConfirmCb, session: AsyncSession
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    parsed = _parse_slot_value(callback_data.value)
    if parsed is None:
        _, class_name, day = "", "", 1
    else:
        _, class_name, day = parsed
    if not class_name:
        await answer(callback, "Bekor qilindi.")
        return
    await _show_day(callback, session, class_name, day)


@router.message(AddSchedule.subject)
async def fsm_subject(message: Message, state: FSMContext) -> None:
    if message.text == BTN_CANCEL:
        await state.clear()
        await show_admin_menu(message)
        return
    value = " ".join((message.text or "").split())
    if not value or len(value) > 150:
        await answer(message, "⚠️ Fan nomi 1..150 belgi bo'lishi kerak.")
        return
    await state.update_data(subject=value)
    await state.set_state(AddSchedule.teacher)
    await answer(
        message,
        "👤 O'qituvchi ismini yuboring (ixtiyoriy — '-' yuboring yoki bo'sh qoldiring):",
        reply_markup=simple_keyboard(BTN_CANCEL),
    )


@router.message(AddSchedule.teacher)
async def fsm_teacher(message: Message, state: FSMContext) -> None:
    if message.text == BTN_CANCEL:
        await state.clear()
        await show_admin_menu(message)
        return
    raw = " ".join((message.text or "").split())
    value = "" if raw in {"-", "—"} else raw[:150]
    await state.update_data(teacher=value)
    await state.set_state(AddSchedule.room)
    await answer(
        message,
        "🚪 Xona/kabinetni yuboring (ixtiyoriy — '-' yuboring):",
        reply_markup=simple_keyboard(BTN_CANCEL),
    )


@router.message(AddSchedule.room)
async def fsm_room(message: Message, state: FSMContext) -> None:
    if message.text == BTN_CANCEL:
        await state.clear()
        await show_admin_menu(message)
        return
    raw = " ".join((message.text or "").split())
    value = "" if raw in {"-", "—"} else raw[:50]
    await state.update_data(room=value)
    await state.set_state(AddSchedule.start_time)
    await answer(
        message,
        "🕐 Boshlanish vaqtini HH:MM formatida yuboring "
        "(bo'sh qoldirsangiz qo'ng'iroq jadvalidan olinadi):",
        reply_markup=simple_keyboard(BTN_CANCEL),
    )


@router.message(AddSchedule.start_time)
async def fsm_start_time(message: Message, state: FSMContext) -> None:
    if message.text == BTN_CANCEL:
        await state.clear()
        await show_admin_menu(message)
        return
    ok, value = _time(message.text)
    if not ok:
        await answer(message, "⚠️ Vaqtni HH:MM formatida yuboring (masalan: 08:55).")
        return
    await state.update_data(start_time=value)
    await state.set_state(AddSchedule.end_time)
    await answer(
        message,
        "🕑 Tugash vaqtini HH:MM formatida yuboring (bo'sh = qo'ng'iroq jadvalidan):",
        reply_markup=simple_keyboard(BTN_CANCEL),
    )


@router.message(AddSchedule.end_time)
async def fsm_end_time(message: Message, state: FSMContext) -> None:
    if message.text == BTN_CANCEL:
        await state.clear()
        await show_admin_menu(message)
        return
    ok, value = _time(message.text)
    if not ok:
        await answer(message, "⚠️ Vaqtni HH:MM formatida yuboring (masalan: 09:40).")
        return
    data = await state.get_data()
    if data.get("start_time") and value and value <= data["start_time"]:
        await answer(message, "⚠️ Tugash vaqti boshlanishdan keyin bo'lishi kerak.")
        return
    await state.update_data(end_time=value)
    await state.set_state(AddSchedule.confirm)
    data = await state.get_data()
    lines = [
        "✅ <b>Jadvalni tasdiqlang</b>",
        "",
        f"📚 Fan: {esc(data['subject'])}",
        f"👤 O'qituvchi: {esc(data.get('teacher') or '—')}",
        f"🚪 Xona: {esc(data.get('room') or '—')}",
        f"🕐 Vaqt: {esc(data.get('start_time') or 'standart vaqt')} – "
        f"{esc(data.get('end_time') or 'standart vaqt')}",
        f"📅 {esc(data['class_name'])} · {esc(DAYS_UZ[int(data['day'])])} · {data['period']}-dars",
    ]
    ai_note = await ai_check(
        "schedule_slot",
        {
            "class": data.get("class_name"),
            "day": DAYS_UZ[int(data["day"])],
            "period": data.get("period"),
            "subject": data.get("subject"),
            "teacher": data.get("teacher"),
            "room": data.get("room"),
            "start_time": data.get("start_time"),
            "end_time": data.get("end_time"),
        },
    )
    note = ai_note.note()
    if note:
        lines.extend(["", note])
    await answer(message, "\n".join(lines), reply_markup=confirm_keyboard("schedule_save", "schedule_restart"))


@router.callback_query(
    ConfirmCb.filter((F.action == "yes") & (F.value == "schedule_save")),
    AddSchedule.confirm,
)
async def save_slot(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession
) -> None:
    data = await state.get_data()
    class_name = str(data.get("class_name", ""))
    day = int(data.get("day", 1))
    item = next(
        (
            row
            for row in await ClassService.all_view(session)
            if row["name"] == class_name.upper()
        ),
        None,
    )
    if item is None:
        await state.clear()
        await answer(callback, "⚠️ Sinf topilmadi, o'zgarish saqlanmadi.")
        return
    if data.get("mode") == "edit" and data.get("slot_id"):
        await session.execute(
            delete(ScheduleSlot).where(ScheduleSlot.id == int(data["slot_id"]))
        )
        await session.flush()
    start = time.fromisoformat(data["start_time"]) if data.get("start_time") else None
    end = time.fromisoformat(data["end_time"]) if data.get("end_time") else None
    await slot_repo.add_slot(
        session,
        class_id=item["id"],
        day_of_week=day,
        period=int(data["period"]),
        subject_name=str(data["subject"]),
        teacher_name=str(data.get("teacher") or ""),
        room=str(data.get("room") or ""),
        start_time=start,
        end_time=end,
    )
    await state.clear()
    await _show_day(callback, session, class_name, day, prefix="✅ Jadval saqlandi.")


@router.callback_query(
    ConfirmCb.filter((F.action == "no") & (F.value == "schedule_restart")),
    AddSchedule.confirm,
)
async def restart_slot(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AddSchedule.subject)
    await answer(
        callback,
        "✏️ Fan nomini qaytadan yuboring:",
        reply_markup=simple_keyboard(BTN_CANCEL),
    )
