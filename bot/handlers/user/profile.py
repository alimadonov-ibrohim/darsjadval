"""Foydalanuvchi ma'lumotlarini tahrirlash: ism, familiya va sinf so'rovi."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.constants import normalize_class_name, parse_class_name
from backend.app.core.errors import AppError
from backend.app.core.text import esc
from backend.app.services.classes import ClassService
from backend.app.services.users import UserService

from ...core.constants import BTN_CANCEL, BTN_EDIT_PROFILE
from ...keyboards.callbacks import NavCb, RegCb
from ...keyboards.inline import grades_keyboard, letters_keyboard
from ...keyboards.reply import simple_keyboard
from ...states.profile import ProfileEdit
from ...utils.helpers import answer, current_user, show_main_menu

router = Router(name="user-profile")


async def _card(target: Message | CallbackQuery, session: AsyncSession, *, prefix: str = "") -> None:
    user = await current_user(target, session)
    if user is None:
        await answer(target, "⚠️ Avval /start bilan ro'yxatdan o'ting.")
        return
    if user.is_blocked:
        await answer(target, "🚫 Siz botdan foydalanish huquqidan mahrum qilingansiz.")
        return
    builder = InlineKeyboardBuilder()
    builder.button(text="✏️ Ism", callback_data=NavCb(action="profile_edit", value="first_name").pack())
    builder.button(text="✏️ Familiya", callback_data=NavCb(action="profile_edit", value="last_name").pack())
    builder.button(text="🏫 Sinf o'zgartirish", callback_data=NavCb(action="profile_edit", value="class").pack())
    builder.button(text="◀️ Asosiy menyu", callback_data=NavCb(action="main").pack())
    builder.adjust(2, 1, 1)
    text = (
        "👤 <b>Ma'lumotlarim</b>\n\n"
        f"Ism: <b>{esc(user.first_name)}</b>\n"
        f"Familiya: <b>{esc(user.last_name)}</b>\n"
        f"🏫 Sinf: <b>{esc(user.class_name or '—')}</b>\n\n"
        "Nimani o'zgartirmoqchisiz?"
    )
    await answer(target, f"{prefix}\n\n{text}" if prefix else text, reply_markup=builder.as_markup())


async def _active_map(session: AsyncSession) -> dict[int, list[str]]:
    return await ClassService.registration_map(session)


@router.message(F.text == BTN_EDIT_PROFILE)
async def profile_menu(message: Message, session: AsyncSession, state: FSMContext) -> None:
    await state.clear()
    await _card(message, session)


@router.callback_query(NavCb.filter(F.action == "profile"))
async def profile_back(callback: CallbackQuery, session: AsyncSession, state: FSMContext) -> None:
    await state.clear()
    await _card(callback, session)


@router.callback_query(NavCb.filter(F.action == "profile_edit"))
async def profile_action(
    callback: CallbackQuery, callback_data: NavCb, session: AsyncSession, state: FSMContext
) -> None:
    user = await current_user(callback, session)
    if user is None:
        await answer(callback, "⚠️ Avval /start bilan ro'yxatdan o'ting.")
        return
    if user.is_blocked:
        await answer(callback, "🚫 Siz botdan foydalanish huquqidan mahrum qilingansiz.")
        return
    field = callback_data.value
    if field in {"first_name", "last_name"}:
        label = "Ism" if field == "first_name" else "Familiya"
        await state.update_data(field=field)
        await state.set_state(ProfileEdit.value)
        await answer(
            callback,
            f"✏️ Yangi <b>{label}</b>ni yuboring.\n\nBekor qilish uchun tugmani bosing.",
            reply_markup=simple_keyboard(BTN_CANCEL),
        )
        return
    if field == "class":
        active = await _active_map(session)
        if not active:
            await answer(callback, "⚠️ Hozircha faol sinflar yo'q.")
            return
        await state.set_state(ProfileEdit.grade)
        await answer(callback, "🏫 Yangi sinfingizni tanlang:", reply_markup=grades_keyboard())
        return
    await answer(callback, "⚠️ Noma'lum amal.")


@router.message(ProfileEdit.value, F.text == BTN_CANCEL)
async def cancel_value(message: Message, session: AsyncSession, state: FSMContext) -> None:
    await state.clear()
    await _card(message, session, prefix="Bekor qilindi.")


@router.message(ProfileEdit.value)
async def save_value(message: Message, session: AsyncSession, state: FSMContext) -> None:
    user = await current_user(message, session)
    if user is None:
        await state.clear()
        await answer(message, "⚠️ Avval /start bilan ro'yxatdan o'ting.")
        return
    field = str((await state.get_data()).get("field") or "")
    if field not in {"first_name", "last_name"}:
        await state.clear()
        await _card(message, session)
        return
    label = "Ism" if field == "first_name" else "Familiya"
    try:
        await UserService.update_profile(session, user, **{field: (message.text or "")})
    except AppError as exc:
        await answer(message, f"⚠️ {esc(exc.message)}\n\nQayta yuboring:")
        return
    await state.clear()
    await _card(message, session, prefix=f"✅ {label} yangilandi.")


@router.message(ProfileEdit.grade, F.text == BTN_CANCEL)
async def cancel_grade(message: Message, session: AsyncSession, state: FSMContext) -> None:
    await state.clear()
    await _card(message, session, prefix="Bekor qilindi.")


@router.message(ProfileEdit.grade)
async def grade_text(message: Message, session: AsyncSession, state: FSMContext) -> None:
    active = await _active_map(session)
    digits = "".join(char for char in (message.text or "")[:2] if char.isdigit())
    grade = int(digits) if digits.isdigit() else 0
    if grade not in active:
        await answer(message, "⚠️ Bu sinf faol emas. Pastdagi tugmalardan tanlang.", reply_markup=grades_keyboard())
        return
    await _set_grade(message, session, state, grade, active)


@router.callback_query(ProfileEdit.grade, RegCb.filter(F.action == "register"))
async def grade_callback(
    callback: CallbackQuery, callback_data: RegCb, session: AsyncSession, state: FSMContext
) -> None:
    active = await _active_map(session)
    try:
        grade = int(callback_data.value)
    except (TypeError, ValueError):
        grade = 0
    if grade not in active:
        await answer(callback, "⚠️ Bu sinf hozir faol emas.", reply_markup=grades_keyboard())
        return
    await _set_grade(callback, session, state, grade, active)


async def _set_grade(
    target: Message | CallbackQuery,
    session: AsyncSession,
    state: FSMContext,
    grade: int,
    active: dict[int, list[str]],
) -> None:
    await state.update_data(grade=grade)
    await state.set_state(ProfileEdit.letter)
    await answer(target, "Qaysi harf? Tanlang yoki yozing:", reply_markup=letters_keyboard(grade, active.get(grade, [])))


@router.callback_query(ProfileEdit.letter, RegCb.filter(F.action == "back"))
async def letter_back(callback: CallbackQuery, session: AsyncSession, state: FSMContext) -> None:
    await state.set_state(ProfileEdit.grade)
    await answer(callback, "🏫 Sinf raqamini tanlang:", reply_markup=grades_keyboard())


async def _request_change(
    target: Message | CallbackQuery, session: AsyncSession, state: FSMContext, class_name: str
) -> None:
    user = await current_user(target, session)
    if user is None:
        await state.clear()
        await answer(target, "⚠️ Avval /start bilan ro'yxatdan o'ting.")
        return
    try:
        await UserService.request_class_change(session, user, class_name)
    except AppError as exc:
        await answer(target, f"⚠️ {esc(exc.message)}")
        return
    await state.clear()
    await _card(
        target,
        session,
        prefix=f"✅ <b>{esc(class_name)}</b> sinfiga o'tish so'rovi yuborildi. Administrator tasdiqlaydi.",
    )


@router.callback_query(ProfileEdit.letter, RegCb.filter(F.action == "letter"))
async def letter_callback(
    callback: CallbackQuery, callback_data: RegCb, session: AsyncSession, state: FSMContext
) -> None:
    grade = int((await state.get_data()).get("grade") or 0)
    active = await _active_map(session)
    parsed = parse_class_name(callback_data.value)
    if parsed is None or parsed[0] != grade or parsed[1] not in active.get(grade, []):
        await answer(callback, "⚠️ Noto'g'ri tanlov.", reply_markup=letters_keyboard(grade, active.get(grade, [])))
        return
    await _request_change(callback, session, state, normalize_class_name(*parsed))


@router.message(ProfileEdit.letter, F.text == BTN_CANCEL)
async def cancel_letter(message: Message, session: AsyncSession, state: FSMContext) -> None:
    await state.clear()
    await _card(message, session, prefix="Bekor qilindi.")


@router.message(ProfileEdit.letter)
async def letter_text(message: Message, session: AsyncSession, state: FSMContext) -> None:
    grade = int((await state.get_data()).get("grade") or 0)
    active = await _active_map(session)
    available = active.get(grade, [])
    value = "".join((message.text or "").upper().split())
    parsed = parse_class_name(value)
    letter = parsed[1] if parsed is not None and parsed[0] == grade else value if len(value) == 1 else ""
    if letter not in available:
        await answer(message, "⚠️ Noto'g'ri sinf.", reply_markup=letters_keyboard(grade, available))
        return
    await _request_change(message, session, state, normalize_class_name(grade, letter))
