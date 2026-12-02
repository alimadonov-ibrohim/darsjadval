"""Uy vazifalarini sinf bo'yicha yuklash (eMaktab o'rniga haqiqiy ma'lumot)."""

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
from ...core.constants import BTN_ADMIN_HOMEWORK, BTN_CANCEL
from ...keyboards.reply import simple_keyboard
from ...states.admin import HomeworkImport
from ...utils.helpers import answer, require_admin, show_admin_menu

router = Router(name="admin-homework")

_SKIP = {"-", "yo'q", "yoq", "no", "skip"}


async def _ask(message: Message, text: str) -> None:
    await answer(message, text, reply_markup=simple_keyboard(BTN_CANCEL))


async def _cancel(message: Message, session: AsyncSession, state: FSMContext) -> bool:
    if (message.text or "").strip() != BTN_CANCEL:
        return False
    await state.clear()
    await answer(message, "Bekor qilindi.", reply_markup=None)
    await show_admin_menu(message)
    return True


@router.message(F.text == BTN_ADMIN_HOMEWORK)
async def homework_start(message: Message, session: AsyncSession, state: FSMContext) -> None:
    if await require_admin(message, session, settings) is None:
        return
    await state.clear()
    await state.set_state(HomeworkImport.class_name)
    await _ask(message, "📚 <b>Uy vazifa yuklash</b>\n\nSinf nomini yuboring. Masalan: <code>7-B</code>")


@router.message(HomeworkImport.class_name)
async def homework_class(message: Message, session: AsyncSession, state: FSMContext) -> None:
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
    await state.set_state(HomeworkImport.subject)
    await _ask(message, f"✅ Sinf: <b>{name}</b>\n\nFan nomini yuboring (masalan: Matematika):")


@router.message(HomeworkImport.subject)
async def homework_subject(message: Message, session: AsyncSession, state: FSMContext) -> None:
    if await require_admin(message, session, settings) is None:
        return
    if await _cancel(message, session, state):
        return
    subject = " ".join((message.text or "").split())
    if len(subject) < 2 or len(subject) > 150:
        await answer(message, "⚠️ Fan nomi 2..150 belgi bo'lishi kerak.")
        return
    await state.update_data(subject=subject)
    await state.set_state(HomeworkImport.title)
    await _ask(message, "Vazifa nomini yuboring (masalan: «Masalalar 1-5»):")


@router.message(HomeworkImport.title)
async def homework_title(message: Message, session: AsyncSession, state: FSMContext) -> None:
    if await require_admin(message, session, settings) is None:
        return
    if await _cancel(message, session, state):
        return
    title = " ".join((message.text or "").split())
    if not title or len(title) > 500:
        await answer(message, "⚠️ Vazifa nomi 1..500 belgi bo'lishi kerak.")
        return
    await state.update_data(title=title)
    await state.set_state(HomeworkImport.due_date)
    await _ask(
        message,
        "Muddati ni yuboring (YYYY-MM-DD) yoki <code>-</code> yozing (muddat yo'q):",
    )


@router.message(HomeworkImport.due_date)
async def homework_due(message: Message, session: AsyncSession, state: FSMContext) -> None:
    if await require_admin(message, session, settings) is None:
        return
    if await _cancel(message, session, state):
        return
    raw = (message.text or "").strip()
    due: date | None = None
    if raw.lower() not in _SKIP:
        try:
            due = date.fromisoformat(raw)
        except ValueError:
            await answer(message, "⚠️ Sana formati: <code>2026-11-30</code> yoki <code>-</code>.")
            return
    await state.update_data(due_date=due.isoformat() if due else None)
    await state.set_state(HomeworkImport.description)
    await _ask(message, "Qisqa izoh yuboring yoki <code>-</code> yozing:")


@router.message(HomeworkImport.description)
async def homework_save(message: Message, session: AsyncSession, state: FSMContext) -> None:
    if await require_admin(message, session, settings) is None:
        return
    if await _cancel(message, session, state):
        return
    data = await state.get_data()
    raw = (message.text or "").strip()
    description = "" if raw.lower() in _SKIP else " ".join(raw.split())[:1000]
    due = None
    if data.get("due_date"):
        due = date.fromisoformat(str(data["due_date"]))
    try:
        count = await EmaktabService.import_homework(
            session,
            class_name=str(data["class_name"]),
            subject=str(data["subject"]),
            title=str(data["title"]),
            description=description,
            due_date=due,
        )
    except AppError as exc:
        await answer(message, f"⚠️ {esc(exc.message)}")
        return
    await state.clear()
    await answer(
        message,
        f"✅ <b>{esc(str(data['class_name']))}</b> sinfining {count} nafar o'quvchisiga "
        f"«{esc(str(data['title']))}» vazifasi yuklandi.\n\n"
        "Endi ular «📚 Uy vazifalarim» bo'limida ko'radi.",
    )
    await show_admin_menu(message)
