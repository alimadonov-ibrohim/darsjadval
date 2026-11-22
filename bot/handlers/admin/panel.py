"""Administrator paneli: kirish nuqtasi, nav va umumiy bekor qilish."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.services.classes import ClassService

from ...core.config import settings
from ...keyboards.callbacks import ConfirmCb, NavCb
from ...keyboards.inline import class_picker
from ...utils.helpers import answer, require_admin, show_admin_menu

router = Router(name="admin-panel")

# class_picker() sahifalashda faqat back_action ni uzatadi: qaysi action bilan
# qayta chizish kerakligini shu xaritadan aniqlaymiz.
_PICKER_ACTIONS: dict[str, str] = {
    "admin": "pick",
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
