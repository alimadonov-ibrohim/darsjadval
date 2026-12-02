"""Jurnal baholarini sinf bo'yicha yuklash."""

from __future__ import annotations

from datetime import date

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.constants import parse_class_name
from backend.app.core.errors import AppError
from backend.app.core.text import esc
from backend.app.services.classes import ClassService
from backend.app.services.emaktab import EmaktabService

from ...core.config import settings
from ...core.constants import BTN_ADMIN_GRADE, BTN_CANCEL
from ...keyboards.reply import simple_keyboard
from ...states.admin import GradeImport
from ...utils.helpers import answer, require_admin, show_admin_menu

router = Router(name="admin-grade-import")


async def _ask(message: Message, text: str) -> None:
    await answer(message, text, reply_markup=simple_keyboard(BTN_CANCEL))


async def _cancel(message: Message, session: AsyncSession, state: FSMContext) -> bool:
    if (message.text or "").strip() != BTN_CANCEL:
        return False
    await state.clear()
    await show_admin_menu(message)
    return True


@router.message(F.text == BTN_ADMIN_GRADE)
async def grade_start(message: Message, session: AsyncSession, state: FSMContext) -> None:
    if await require_admin(message, session, settings) is None:
        return
    await state.clear()
    await state.set_state(GradeImport.class_name)
    await _ask(message, "📊 <b>Baho yuklash</b>\n\nSinf nomini yuboring. Masalan: <code>7-B</code>")


@router.message(GradeImport.class_name)
async def grade_class(message: Message, session: AsyncSession, state: FSMContext) -> None:
    if await require_admin(message, session, settings) is None:
        return
    if await _cancel(message, session, state):
        return
    parsed = parse_class_name((message.text or "").strip())
    name = f"{parsed[0]}-{parsed[1]}" if parsed else ""
    if not any(row["name"] == name for row in await ClassService.all_view(session)):
        await answer(message, "⚠️ Bunday sinf yo'q. Masalan: <code>7-B</code>")
        return
    await state.update_data(class_name=name)
    await state.set_state(GradeImport.subject)
    await _ask(message, f"✅ Sinf: <b>{name}</b>\n\nFan nomini yuboring:")


@router.message(GradeImport.subject)
async def grade_subject(message: Message, session: AsyncSession, state: FSMContext) -> None:
    if await require_admin(message, session, settings) is None:
        return
    if await _cancel(message, session, state):
        return
    subject = " ".join((message.text or "").split())
    if len(subject) < 2 or len(subject) > 150:
        await answer(message, "⚠️ Fan nomi 2..150 belgi bo'lishi kerak.")
        return
    await state.update_data(subject=subject)
    await state.set_state(GradeImport.value)
    await _ask(message, "Bahoni yuboring (1..5):")


@router.message(GradeImport.value)
async def grade_value(message: Message, session: AsyncSession, state: FSMContext) -> None:
    if await require_admin(message, session, settings) is None:
        return
    if await _cancel(message, session, state):
        return
    raw = (message.text or "").strip()
    if not raw.isdigit() or not 1 <= int(raw) <= 5:
        await answer(message, "⚠️ Faqat 1..5 oralig'idagi butun son yuboring.")
        return
    await state.update_data(value=int(raw))
    await state.set_state(GradeImport.grade_date)
    await _ask(message, "Sana ni yuboring (YYYY-MM-DD) yoki <code>-</code> yozing:")


@router.message(GradeImport.grade_date)
async def grade_save(message: Message, session: AsyncSession, state: FSMContext) -> None:
    if await require_admin(message, session, settings) is None:
        return
    if await _cancel(message, session, state):
        return
    raw = (message.text or "").strip()
    grade_date: date | None = None
    if raw.lower() not in {"-", "yo'q", "yoq", "no", "skip"}:
        try:
            grade_date = date.fromisoformat(raw)
        except ValueError:
            await answer(message, "⚠️ Sana formati: <code>2026-11-30</code> yoki <code>-</code>.")
            return
    data = await state.get_data()
    try:
        count = await EmaktabService.import_grade(
            session,
            class_name=str(data["class_name"]),
            subject=str(data["subject"]),
            value=int(data["value"]),
            grade_date=grade_date,
        )
    except AppError as exc:
        await answer(message, f"⚠️ {esc(exc.message)}")
        return
    await state.clear()
    await answer(
        message,
        f"✅ <b>{esc(str(data['class_name']))}</b> sinfining {count} nafar o'quvchisiga "
        f"<b>{data['value']}</b> bahosi qo'yildi ({esc(str(data['subject']))}).",
    )
    await show_admin_menu(message)
