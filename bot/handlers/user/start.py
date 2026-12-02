"""Ro'yxatdan o'tish: besh bosqichli oqim."""

from __future__ import annotations

import logging
import re

from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.constants import normalize_class_name, parse_class_name
from backend.app.core.errors import AppError
from backend.app.core.text import esc
from backend.app.services.classes import ClassService
from backend.app.services.users import UserService

from ...core.config import settings
from ...keyboards.callbacks import ConfirmCb, RegCb
from ...keyboards.inline import confirm_keyboard, grades_keyboard, letters_keyboard
from ...states.registration import Registration
from ...utils.helpers import (
    answer,
    current_user,
    school_name,
    show_main_menu,
    sync_emaktab_menu_button,
)

log = logging.getLogger(__name__)
router = Router(name="user-start")

GREETING = (
    "Assalomu alaykum! 👋\n"
    f"🏫 <b>{school_name()}</b> — DarsJadval botiga xush kelibsiz!\n\n"
    "Iltimos, ismingizni kiriting."
)
ASK_LAST_NAME = "Familiyangizni kiriting."
ASK_GRADE = "Nechanchi sinfda o‘qiysiz?"
ASK_LETTER = "Qaysi sinfda o‘qiysiz?"
ASK_NAME_AGAIN = "Iltimos, ismingizni kiriting."
NO_ACTIVE_CLASSES = "⚠️ Hozircha faol sinflar mavjud emas. Administrator bilan bog'laning."


async def _active_map(session: AsyncSession) -> dict[int, list[str]]:
    """Faqat faol sinflar xaritasi: {7: ['A', 'B']}."""
    return await ClassService.registration_map(session)


def _grade_from_text(value: str, active: dict[int, list[str]]) -> int | None:
    match = re.match(r"^\s*(\d{1,2})", value or "")
    if match is None:
        return None
    grade = int(match.group(1))
    return grade if grade in active else None


async def _set_grade(
    target: Message | CallbackQuery,
    session: AsyncSession,
    state: FSMContext,
    grade: int,
    active: dict[int, list[str]],
) -> None:
    await state.update_data(grade=grade)
    await state.set_state(Registration.letter)
    await answer(target, ASK_LETTER, reply_markup=letters_keyboard(grade, active.get(grade, [])))


async def _finish_letter(
    target: Message | CallbackQuery,
    state: FSMContext,
    first_name: str,
    last_name: str,
    class_name: str,
) -> None:
    await state.update_data(class_name=class_name)
    await state.set_state(Registration.confirm)
    text = (
        "📋 <b>Ma'lumotlaringizni tasdiqlang</b>\n\n"
        f"👤 Ism: <b>{esc(first_name)}</b>\n"
        f"👤 Familiya: <b>{esc(last_name)}</b>\n"
        f"🏫 Sinf: <b>{esc(class_name)}</b>\n\n"
        "Ma'lumotlar to'g'rimi?"
    )
    await answer(target, text, reply_markup=confirm_keyboard())


@router.message(CommandStart())
async def cmd_start(message: Message, session: AsyncSession, state: FSMContext) -> None:
    await state.clear()
    await sync_emaktab_menu_button(message)
    user = await current_user(message, session)
    if user is not None:
        if user.is_blocked:
            await answer(message, "🚫 Siz botdan foydalanish huquqidan mahrum qilingansiz.")
            return
        await show_main_menu(message, user)
        return
    await state.set_state(Registration.first_name)
    await answer(message, GREETING)


@router.message(Registration.first_name)
async def process_first_name(message: Message, state: FSMContext) -> None:
    try:
        first_name = UserService.validate_name(message.text or "", "Ism")
    except AppError as exc:
        await answer(message, f"⚠️ {esc(exc.message)}\n\nIltimos, ismingizni qayta kiriting.")
        return
    await state.update_data(first_name=first_name)
    await state.set_state(Registration.last_name)
    await answer(message, ASK_LAST_NAME)


@router.message(Registration.last_name)
async def process_last_name(message: Message, session: AsyncSession, state: FSMContext) -> None:
    try:
        last_name = UserService.validate_name(message.text or "", "Familiya")
    except AppError as exc:
        await answer(message, f"⚠️ {esc(exc.message)}\n\nFamiliyangizni qayta kiriting.")
        return
    active = await _active_map(session)
    if not active:
        await answer(message, NO_ACTIVE_CLASSES)
        return
    await state.update_data(last_name=last_name)
    await state.set_state(Registration.grade)
    await answer(message, ASK_GRADE, reply_markup=grades_keyboard())


@router.message(Registration.grade)
async def process_grade_text(message: Message, session: AsyncSession, state: FSMContext) -> None:
    active = await _active_map(session)
    if not active:
        await answer(message, NO_ACTIVE_CLASSES)
        return
    grade = _grade_from_text(message.text or "", active)
    if grade is None:
        await answer(
            message,
            "⚠️ Bu sinf faol emas yoki mavjud emas. Pastdagi tugmalardan birini tanlang.",
            reply_markup=grades_keyboard(),
        )
        return
    await _set_grade(message, session, state, grade, active)


@router.callback_query(Registration.grade, RegCb.filter(F.action == "register"))
async def process_grade_callback(
    callback: CallbackQuery, callback_data: RegCb, session: AsyncSession, state: FSMContext
) -> None:
    active = await _active_map(session)
    try:
        grade = int(callback_data.value)
    except (TypeError, ValueError):
        grade = 0
    if grade not in active:
        await answer(
            callback,
            "⚠️ Bu sinf hozir faol emas. Mavjud sinflardan birini tanlang.",
            reply_markup=grades_keyboard(),
        )
        return
    await _set_grade(callback, session, state, grade, active)


@router.callback_query(Registration.letter, RegCb.filter(F.action == "back"))
async def back_to_grade(callback: CallbackQuery, session: AsyncSession, state: FSMContext) -> None:
    active = await _active_map(session)
    if not active:
        await answer(callback, NO_ACTIVE_CLASSES)
        return
    await state.set_state(Registration.grade)
    await answer(callback, ASK_GRADE, reply_markup=grades_keyboard())


@router.callback_query(Registration.letter, RegCb.filter(F.action == "letter"))
async def process_letter_callback(
    callback: CallbackQuery, callback_data: RegCb, session: AsyncSession, state: FSMContext
) -> None:
    data = await state.get_data()
    try:
        grade = int(data.get("grade", 0))
    except (TypeError, ValueError):
        grade = 0
    active = await _active_map(session)
    parsed = parse_class_name(callback_data.value)
    if parsed is None or parsed[0] != grade or parsed[1] not in active.get(grade, []):
        await answer(
            callback,
            "⚠️ Bu sinf tanlash uchun mavjud emas. Qayta tanlang.",
            reply_markup=letters_keyboard(grade, active.get(grade, [])),
        )
        return
    await _finish_letter(
        callback,
        state,
        str(data.get("first_name", "")),
        str(data.get("last_name", "")),
        normalize_class_name(*parsed),
    )


@router.message(Registration.letter)
async def process_letter_text(message: Message, session: AsyncSession, state: FSMContext) -> None:
    data = await state.get_data()
    try:
        grade = int(data.get("grade", 0))
    except (TypeError, ValueError):
        grade = 0
    active = await _active_map(session)
    available = active.get(grade, [])
    value = "".join((message.text or "").upper().split())
    parsed = parse_class_name(value)
    if parsed is not None and parsed[0] == grade and parsed[1] in available:
        class_name = normalize_class_name(*parsed)
    elif len(value) == 1 and value in available:
        class_name = normalize_class_name(grade, value)
    else:
        await answer(
            message,
            "⚠️ Noto'g'ri sinf. Pastdagi tugmalardan birini tanlang.",
            reply_markup=letters_keyboard(grade, available),
        )
        return
    await _finish_letter(
        message,
        state,
        str(data.get("first_name", "")),
        str(data.get("last_name", "")),
        class_name,
    )


@router.message(Registration.confirm)
async def confirm_hint(message: Message) -> None:
    await answer(message, "Iltimos, «✅ Tasdiqlash» yoki «✏️ Qayta kiritish» tugmasini bosing.")


@router.callback_query(Registration.confirm, ConfirmCb.filter(F.action == "yes"))
async def confirm_yes(callback: CallbackQuery, session: AsyncSession, state: FSMContext) -> None:
    data = await state.get_data()
    try:
        user = await UserService.register(
            session,
            telegram_id=callback.from_user.id,
            first_name=str(data.get("first_name", "")),
            last_name=str(data.get("last_name", "")),
            class_name=str(data.get("class_name", "")),
            username=callback.from_user.username,
            admin_ids=settings.admin_ids,
        )
    except AppError as exc:
        await answer(callback, f"⚠️ {esc(exc.message)}\n\nQaytadan /start bilan urinib ko'ring.")
        return
    await state.clear()
    await sync_emaktab_menu_button(callback)
    log.info("Yangi foydalanuvchi: %s (%s)", user.telegram_id, user.class_name)
    await show_main_menu(callback, user, welcome=True)


@router.callback_query(Registration.confirm, ConfirmCb.filter(F.action == "no"))
async def confirm_no(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(Registration.first_name)
    await answer(callback, ASK_NAME_AGAIN)
