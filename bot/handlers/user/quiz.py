"""Foydalanuvchi AI testlarini yechadi."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.text import esc
from backend.app.db.models import Quiz, User
from backend.app.services.quiz import QuizService

from ...core.constants import BTN_QUIZ
from ...keyboards.callbacks import QuizCb
from ...keyboards.inline import (
    back_to_main_keyboard,
    quiz_list_keyboard,
    quiz_question_keyboard,
)
from ...states.quiz import QuizTaking
from ...utils.helpers import answer, current_user

router = Router(name="user-quiz")


async def _owner(target: Message | CallbackQuery, session: AsyncSession) -> User | None:
    user = await current_user(target, session)
    if user is None:
        await answer(target, "⚠️ Avval /start bilan ro'yxatdan o'ting.")
        return None
    if user.is_blocked:
        await answer(target, "🚫 Siz botdan foydalanish huquqidan mahrum qilingansiz.")
        return None
    return user


async def _list(target: Message | CallbackQuery, session: AsyncSession) -> None:
    user = await _owner(target, session)
    if user is None:
        return
    if not user.class_id:
        await answer(
            target,
            "⚠️ Siz hali sinfga biriktirilmagansiz.",
            reply_markup=back_to_main_keyboard(),
        )
        return
    quizzes = await QuizService.list_for_class(session, user.class_id)
    if not quizzes:
        await answer(
            target,
            "📝 <b>Testlarim</b>\n\nHozircha sinfingiz uchun tayyor test yo'q.",
            reply_markup=back_to_main_keyboard(),
        )
        return
    attempts = await QuizService.attempts_for_user(session, user.id)
    items = []
    lines = ["📝 <b>Testlarim</b>\n"]
    for quiz in quizzes:
        attempt = attempts.get(quiz.id)
        total = len(quiz.questions or []) or 10
        pending = quiz.status == "pending"
        items.append(
            {
                "id": quiz.id,
                "subject": ("⏳ " if pending else "") + quiz.subject_name,
                "total": total,
                "score": attempt.score if attempt else None,
            }
        )
        if pending:
            mark = " — ⏳ tayyorlanadi"
        elif attempt:
            mark = f" — <b>{attempt.score}/{total}</b>"
        else:
            mark = f" — {total} savol"
        lines.append(f"• {esc(quiz.subject_name)}{mark}")
    await answer(target, "\n".join(lines), reply_markup=quiz_list_keyboard(items))


@router.message(F.text == BTN_QUIZ)
async def quiz_menu(message: Message, session: AsyncSession) -> None:
    await _list(message, session)


async def _question(
    target: Message | CallbackQuery, quiz: Quiz, index: int, answers: dict[str, int]
) -> None:
    questions = quiz.questions or []
    item = questions[index]
    options = item.get("options") or []
    text = (
        f"📝 <b>{esc(quiz.subject_name)}</b>\n"
        f"Savol <b>{index + 1}/{len(questions)}</b>\n\n"
        f"{esc(str(item.get('question', '')))}\n\n"
        "Javob variantini tanlang:"
    )
    await answer(
        target,
        text,
        reply_markup=quiz_question_keyboard(quiz.id, index, options, len(questions)),
    )


@router.callback_query(QuizCb.filter(F.action == "open"))
async def quiz_open(
    callback: CallbackQuery, callback_data: QuizCb, session: AsyncSession, state: FSMContext
) -> None:
    user = await _owner(callback, session)
    if user is None:
        return
    quiz = await session.get(Quiz, callback_data.quiz_id)
    if quiz is None or user.class_id is None or quiz.class_id != user.class_id:
        await answer(callback, "⚠️ Test topilmadi.")
        return
    if quiz.status != "ready" or not quiz.questions:
        ready = await QuizService.ensure_ready(session, quiz)
        if not ready:
            await answer(
                callback,
                "⏳ Test hali tayyorlanmadi. Admin «⚡ Navbatni tayyorlash» tugmasini bosing.",
            )
            await _list(callback, session)
            return
    await state.set_state(QuizTaking.active)
    await state.update_data(quiz_id=quiz.id, index=0, answers={})
    await _question(callback, quiz, 0, {})


@router.callback_query(QuizCb.filter(F.action == "answer"))
async def quiz_answer(
    callback: CallbackQuery, callback_data: QuizCb, session: AsyncSession, state: FSMContext
) -> None:
    user = await _owner(callback, session)
    if user is None:
        return
    data = await state.get_data()
    quiz = await session.get(Quiz, callback_data.quiz_id)
    if (
        await state.get_state() != QuizTaking.active
        or data.get("quiz_id") != callback_data.quiz_id
        or quiz is None
        or quiz.status != "ready"
    ):
        await state.clear()
        await answer(callback, "⚠️ Test vaqti tugadi. Qaytadan boshlang.")
        await _list(callback, session)
        return

    try:
        raw_index, raw_option = callback_data.value.split(":", 1)
        index, option = int(raw_index), int(raw_option)
    except (ValueError, TypeError):
        await answer(callback, "⚠️ Noto'g'ri javob.")
        return
    questions = quiz.questions or []
    if index != int(data.get("index", -1)) or not 0 <= option <= 3 or index >= len(questions):
        await answer(callback, "⚠️ Ketma-ket javob bering.")
        return

    answers: dict[str, int] = dict(data.get("answers") or {})
    answers[str(index)] = option
    next_index = index + 1
    if next_index < len(questions):
        await state.update_data(index=next_index, answers=answers)
        await _question(callback, quiz, next_index, answers)
        return

    attempt = await QuizService.submit(session, quiz=quiz, user=user, answers=answers)
    await state.clear()
    percent = round(attempt.score * 100 / attempt.total) if attempt.total else 0
    lines = [
        f"🏁 <b>Natija: {attempt.score}/{attempt.total}</b> ({percent}%)",
        "",
    ]
    for number, item in enumerate(questions[:10]):
        correct = int(item.get("answer", -1))
        selected = attempt.answers.get(str(number))
        icon = "✅" if selected == correct else "❌"
        correct_letter = chr(65 + correct) if 0 <= correct <= 3 else "—"
        lines.append(f"{icon} {esc(str(item.get('question', '')))[:90]} — to'g'ri: <b>{correct_letter}</b>")
        explanation = str(item.get("explanation") or "").strip()
        if explanation:
            lines.append(f"   {esc(explanation)[:180]}")
    await answer(callback, "\n".join(lines), reply_markup=back_to_main_keyboard())


@router.callback_query(QuizCb.filter(F.action.in_(("cancel", "back"))))
async def quiz_cancel(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession
) -> None:
    await state.clear()
    await _list(callback, session)
