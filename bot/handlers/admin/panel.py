"""Administrator paneli: kirish nuqtasi, nav va umumiy bekor qilish."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models import Announcement, ClassChangeRequest, ScheduleSlot, SchoolClass, User
from backend.app.services.ai_check import check as ai_check
from backend.app.services.classes import ClassService
from backend.app.services.schedule import ScheduleService

from ...core.config import settings
from ...core.constants import BTN_ADMIN_AI_CHECK, BTN_CANCEL
from ...keyboards.callbacks import ConfirmCb, NavCb
from ...keyboards.inline import class_picker
from ...keyboards.reply import simple_keyboard
from ...states.admin import AIChat
from ...utils.helpers import answer, require_admin, show_admin_menu

router = Router(name="admin-panel")

# class_picker() sahifalashda faqat back_action ni uzatadi: qaysi action bilan
# qayta chizish kerakligini shu xaritadan aniqlaymiz.
_PICKER_ACTIONS: dict[str, str] = {
    "admin": "pick",
    "class_edit": "class_edit",
    "quiz": "quiz",
    "schedule": "pick",
    "export": "export_class",
    "export_class": "export_class",
    "export_day": "export_day",
    "export_day_class": "export_day",
    "filter_users": "filter_users",
    "users": "filter_users",
    "broadcast_target": "broadcast_class",
    "excel_mode": "excel_class",
    "excel_day_mode": "excel_day_class",
    "text_mode": "text_class",
    "text_day_mode": "text_day_class",
}


@router.message(Command("admin"))
@router.callback_query(NavCb.filter(F.action == "admin"))
async def admin_panel(
    target: Message | CallbackQuery,
    session: AsyncSession,
    state: FSMContext,
) -> None:
    """Admin menyusini ko'rsatish."""
    if await require_admin(target, session, settings) is None:
        return
    await state.clear()
    await show_admin_menu(target)


async def admin_snapshot(session: AsyncSession) -> dict:
    """AI tekshiruvi va AI suhbati uchun umumiy ma'lumotlar kesmi."""
    classes = await ClassService.all_view(session)
    bells = await ScheduleService.bells(session)
    slot_rows = (
        await session.execute(
            select(ScheduleSlot, SchoolClass.name)
            .join(SchoolClass, ScheduleSlot.class_id == SchoolClass.id)
            .order_by(SchoolClass.name, ScheduleSlot.day_of_week, ScheduleSlot.period)
            .limit(500)
        )
    ).all()
    announcements = (
        await session.scalars(
            select(Announcement.text).order_by(Announcement.created_at.desc()).limit(10)
        )
    ).all()

    total_users = int(await session.scalar(select(func.count(User.id))) or 0)
    blocked_users = int(
        await session.scalar(select(func.count(User.id)).where(User.is_blocked.is_(True))) or 0
    )
    classless_users = int(
        await session.scalar(select(func.count(User.id)).where(User.class_name.is_(None))) or 0
    )
    pending_requests = int(
        await session.scalar(
            select(func.count(ClassChangeRequest.id)).where(ClassChangeRequest.status == "pending")
        )
        or 0
    )

    snapshot = {
        "school": settings.school_name,
        "classes": [
            {"name": row["name"], "active": bool(row.get("is_active", True))} for row in classes
        ],
        "bells": [
            {
                "period": period,
                "start": bell.start_time.strftime("%H:%M"),
                "end": bell.end_time.strftime("%H:%M"),
                "break": bell.break_after_minutes,
            }
            for period, bell in sorted(bells.items())
        ],
        "slots": [
            {
                "class": name,
                "day": slot.day_of_week,
                "period": slot.period,
                "subject": slot.subject_name,
                "teacher": slot.teacher_name,
                "room": slot.room,
                "start": slot.start_time.strftime("%H:%M") if slot.start_time else "",
                "end": slot.end_time.strftime("%H:%M") if slot.end_time else "",
            }
            for slot, name in slot_rows
        ],
        "users": {
            "total": total_users,
            "blocked": blocked_users,
            "without_class": classless_users,
            "pending_class_requests": pending_requests,
        },
        "recent_announcements": [{"text": text} for text in announcements],
    }
    return snapshot


@router.message(F.text == BTN_ADMIN_AI_CHECK)
async def admin_ai_check(message: Message, session: AsyncSession, state: FSMContext) -> None:
    """Umumiy tekshiruvdan keyin Gemini bilan suhbat rejimiga o'tish."""
    if await require_admin(message, session, settings) is None:
        return

    snapshot = await admin_snapshot(session)
    result = await ai_check("admin_full_check", snapshot)
    if not result.available:
        if result.reason == "no_key":
            text = (
                "🤖 <b>Gemini AI ulanmagan.</b>\n\n"
                "<code>GEMINI_API_KEY</code> ni .env (yoki Vercel environment variables) ga "
                "qo'shing va botni qayta ishga tushuring."
            )
        elif result.reason == "disabled":
            text = "🤖 <b>Gemini AI tekshiruvi o'chirilgan</b> (<code>GEMINI_CHECK_ENABLED=false</code>)."
        else:
            text = (
                "🤖 <b>Gemini AI vaqtincha javob bermadi.</b>\n\n"
                "Ma'lumotlar o'zgarishsiz saqlandi. Bir necha daqiqadan keyin qayta urinib ko'ring."
            )
        await answer(message, text)
        if result.reason in ("no_key", "disabled"):
            return
    else:
        await answer(message, result.note("🤖 <b>Gemini AI — umumiy tekshiruv</b>"))

    await state.set_state(AIChat.waiting)
    await state.update_data(ai_context=snapshot, ai_history=[])
    await answer(
        message,
        "💬 <b>AI suhbat rejimi</b>\n\n"
        "Endi istalgan savolingizni yozing — Gemini maktab ma'lumotlarini hisobga olib "
        "o'zbek tilida javob beradi.\n"
        "Masalan: «7-A sinfida dushanba kuni qanday darslar bor?»\n\n"
        "Chiqish uchun <b>❌ Bekor qilish</b> tugmasini bosing.",
        reply_markup=simple_keyboard(BTN_CANCEL),
    )


@router.callback_query(NavCb.filter(F.action == "classes_page"))
async def classes_page(
    callback: CallbackQuery,
    callback_data: NavCb,
    session: AsyncSession,
) -> None:
    """Sinf tanlagichning keyingi/oldingi sahifasi."""
    if await require_admin(callback, session, settings) is None:
        return
    raw = callback_data.value or "admin|0"
    parts = raw.split("|", 1)
    back_action = parts[0] or "admin"
    try:
        page = max(0, int(parts[1]))
    except (ValueError, IndexError):
        page = 0
    action = _PICKER_ACTIONS.get(back_action, "pick")
    classes = await ClassService.all_view(session)
    await answer(
        callback,
        "Sinfni tanlang:",
        reply_markup=class_picker(
            classes,
            action=action,
            back_action=back_action,
            page=page,
        ),
    )


@router.callback_query(ConfirmCb.filter(F.action == "cancel"))
async def cancel_any(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    """FSM ni tozalab, admin menyusiga qaytish."""
    if await require_admin(callback, session, settings) is None:
        return
    await state.clear()
    await show_admin_menu(callback)
