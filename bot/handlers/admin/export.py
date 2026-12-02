"""Jadvalni Excelga eksport qilish."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.types import BufferedInputFile, CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.constants import DAYS_UZ
from backend.app.core.text import esc
from backend.app.services.classes import ClassService
from backend.app.services.exports import export_all, export_class, export_day, sample_workbook
from backend.app.services.schedule import ScheduleService

from ...core.config import settings
from ...core.constants import BTN_ADMIN_EXPORT
from ...keyboards.callbacks import AdminCb, ClassCb, NavCb
from ...keyboards.inline import class_picker, export_keyboard
from ...utils.helpers import answer, require_admin, school_name

router = Router(name="admin-export")


async def _bells_map(session: AsyncSession) -> dict[int, tuple[str, str]]:
    return {
        period: (bell.start_time.strftime("%H:%M"), bell.end_time.strftime("%H:%M"))
        for period, bell in (await ScheduleService.bells(session)).items()
    }


def _day_keyboard(class_name: str):
    builder = InlineKeyboardBuilder()
    for day, name in DAYS_UZ.items():
        builder.button(
            text=name,
            callback_data=AdminCb(section="export", action="day", value=f"{class_name}|{day}").pack(),
        )
    builder.button(text="◀️ Sinflar", callback_data=NavCb(action="export_day_class").pack())
    builder.button(text="◀️ Eksport", callback_data=NavCb(action="export").pack())
    builder.adjust(2, 2, 2, 1, 1)
    return builder.as_markup()


async def _send_document(
    target: Message | CallbackQuery, data: bytes, filename: str
) -> None:
    document = BufferedInputFile(data, filename=filename)
    if isinstance(target, CallbackQuery):
        if target.message is not None:
            await target.message.answer_document(document)
        else:
            await target.answer("⚠️ Xabar topilmadi.")
    else:
        await target.answer_document(document)


@router.message(F.text == BTN_ADMIN_EXPORT)
async def export_menu(message: Message, session: AsyncSession) -> None:
    if await require_admin(message, session, settings) is None:
        return
    await answer(
        message,
        f"🏫 <b>{school_name()}</b>\n📤 <b>Eksport</b>\n\nNima eksport qilmoqchisiz?",
        reply_markup=export_keyboard(),
    )


@router.callback_query(NavCb.filter(F.action == "export"))
async def export_back(callback: CallbackQuery, session: AsyncSession) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    await answer(
        callback,
        f"🏫 <b>{school_name()}</b>\n📤 <b>Eksport</b>\n\nNima eksport qilmoqchisiz?",
        reply_markup=export_keyboard(),
    )


@router.callback_query(AdminCb.filter((F.section == "export") & (F.action == "all")))
async def export_all_handler(callback: CallbackQuery, session: AsyncSession) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    data = await export_all(session, await _bells_map(session))
    await answer(callback, f"✅ Barcha jadval tayyor.\n🏫 {school_name()}")
    await _send_document(callback, data, "dars-jadvali-hammasi.xlsx")


@router.callback_query(AdminCb.filter((F.section == "export") & (F.action == "class")))
async def export_class_ask(callback: CallbackQuery, session: AsyncSession) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    classes = await ClassService.all_view(session)
    await answer(callback, "🏫 Sinfni tanlang:", reply_markup=class_picker(classes, action="export_class", back_action="export"))


@router.callback_query(NavCb.filter(F.action == "export_day_class"))
async def export_day_class_back(callback: CallbackQuery, session: AsyncSession) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    classes = await ClassService.all_view(session)
    await answer(callback, "🏫 Sinfni tanlang:", reply_markup=class_picker(classes, action="export_day", back_action="export_day_class"))


@router.callback_query(AdminCb.filter((F.section == "export") & (F.action == "day")))
async def export_day_action(
    callback: CallbackQuery, callback_data: AdminCb, session: AsyncSession
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    if not callback_data.value or "|" not in callback_data.value:
        classes = await ClassService.all_view(session)
        await answer(
            callback,
            "🏫 Sinfni tanlang:",
            reply_markup=class_picker(classes, action="export_day", back_action="export_day_class"),
        )
        return
    class_name, _, raw_day = callback_data.value.partition("|")
    try:
        day = int(raw_day)
    except ValueError:
        await answer(callback, "⚠️ Noto'g'ri kun.")
        return
    data = await export_day(session, class_name, day, await _bells_map(session))
    await answer(
        callback,
        f"✅ {esc(class_name)} · {esc(DAYS_UZ.get(day, str(day)))} jadvali tayyor.\n🏫 {school_name()}",
    )
    await _send_document(callback, data, f"jadval-{class_name}-{day}-kun.xlsx")


@router.callback_query(ClassCb.filter(F.action == "export_class"))
async def export_one_class(
    callback: CallbackQuery, callback_data: ClassCb, session: AsyncSession
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    class_name = callback_data.value
    data = await export_class(session, class_name, await _bells_map(session))
    await answer(callback, f"✅ {esc(class_name)} jadvali tayyor.\n🏫 {school_name()}")
    await _send_document(callback, data, f"jadval-{class_name}.xlsx")


@router.callback_query(ClassCb.filter(F.action == "export_day"))
async def export_day_class(
    callback: CallbackQuery, callback_data: ClassCb, session: AsyncSession
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    await answer(callback, f"📅 {esc(callback_data.value)} uchun kun tanlang:", reply_markup=_day_keyboard(callback_data.value))


@router.callback_query(AdminCb.filter((F.section == "export") & (F.action == "sample")))
async def export_sample(callback: CallbackQuery, session: AsyncSession) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    await answer(callback, "✅ Namuna fayl tayyor.")
    await _send_document(callback, sample_workbook(), "jadval-namuna.xlsx")
