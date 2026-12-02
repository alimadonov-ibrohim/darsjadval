"""Admin: AI testlarni navbatga qo'yish."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.text import esc
from backend.app.services.classes import ClassService
from backend.app.services.quiz import QuizService

from ...core.config import settings
from ...core.constants import BTN_ADMIN_QUIZ
from ...keyboards.callbacks import AdminCb, ClassCb, NavCb
from ...keyboards.inline import class_picker, quiz_subjects_keyboard
from ...utils.helpers import answer, require_admin, show_admin_menu

router = Router(name="admin-quiz")


@router.message(F.text == BTN_ADMIN_QUIZ)
async def quiz_start(message: Message, session: AsyncSession) -> None:
    if await require_admin(message, session, settings) is None:
        return
    classes = await ClassService.all_view(session)
    await answer(
        message,
        "🤖 <b>AI test yaratish</b>\n\nTest qilish uchun sinfni tanlang:",
        reply_markup=class_picker(
            classes, action="quiz", back_action="admin", per_page=max(len(classes), 1)
        ),
    )


@router.callback_query(ClassCb.filter(F.action == "quiz"))
async def quiz_class(
    callback: CallbackQuery, callback_data: ClassCb, session: AsyncSession
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    class_name = callback_data.value.strip()
    from backend.app.repositories.classes import get_by_name

    school_class = await get_by_name(session, class_name)
    if school_class is None:
        await answer(callback, f"⚠️ <b>{esc(class_name)}</b> sinfi topilmadi.")
        return
    subjects = await QuizService.subjects_for_class(session, school_class.id)
    if not subjects:
        await answer(
            callback,
            f"⚠️ <b>{esc(class_name)}</b> sinfida fan topilmadi. "
            "Avval jadvalni yuklang.",
            reply_markup=class_picker(
                await ClassService.all_view(session),
                action="quiz",
                back_action="admin",
                per_page=max(len(await ClassService.all_view(session)), 1),
            ),
        )
        return
    await answer(
        callback,
        f"🤖 <b>{esc(class_name)}</b> uchun test\n\n"
        f"{len(subjects)} ta fan topildi. Testlar AI tomonidan 1-3 daqiqada tayyorlanadi.",
        reply_markup=quiz_subjects_keyboard(class_name, subjects),
    )


@router.callback_query(AdminCb.filter(F.section == "quiz"))
async def quiz_action(
    callback: CallbackQuery, callback_data: AdminCb, session: AsyncSession
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    action = callback_data.action
    value = callback_data.value
    from backend.app.repositories.classes import get_by_name

    if action == "back":
        await show_admin_menu(callback)
        return

    class_name = value if "|" not in value else value.split("|", 1)[0]
    school_class = await get_by_name(session, class_name.strip())
    if school_class is None:
        await answer(callback, "⚠️ Sinf topilmadi.")
        return

    if action == "prepare":
        result = await QuizService.generate_pending(session, class_id=school_class.id, limit=2)
        all_subjects = await QuizService.subjects_for_class(session, school_class.id)
        await answer(
            callback,
            f"⚡ Tayyorlandi: <b>{result['ready']}</b> ta test.\n"
            f"Navbatda yana {result['pending']} ta test bor — "
            "keyingi bosishda yoki kundalik cron'da tayyorlanadi.",
            reply_markup=quiz_subjects_keyboard(class_name, all_subjects),
        )
        return

    if action == "status":
        items = await QuizService.ready_for_class(session, school_class.id)
        text = (
            f"📊 <b>{esc(class_name)}</b> — tayyor testlar: {len(items)}\n\n"
            + (
                "\n".join(
                    f"• {esc(item.subject_name)} — {len(item.questions or [])} savol"
                    for item in items[:20]
                )
                if items
                else "Hozircha tayyor test yo'q."
            )
        )
        subjects = await QuizService.subjects_for_class(session, school_class.id)
        await answer(callback, text, reply_markup=quiz_subjects_keyboard(class_name, subjects))
        return

    subjects: list[str] | None = None
    if action == "subject":
        parts = value.split("|", 1)
        if len(parts) != 2:
            await answer(callback, "⚠️ Noto'g'ri tanlov.")
            return
        subjects = [parts[1]]
    elif action != "all":
        await answer(callback, "⚠️ Noma'lum amal.")
        return

    created = await QuizService.queue_for_class(
        session,
        class_id=school_class.id,
        admin_id=callback.from_user.id,
        subjects=subjects,
    )
    all_subjects = await QuizService.subjects_for_class(session, school_class.id)
    if not created:
        await answer(
            callback,
            "✅ Bu fanlar allaqachon navbatda yoki tayyor.\n"
            "Yangi test yaratish uchun avval mavjudini o'chirish kerak.",
            reply_markup=quiz_subjects_keyboard(class_name, all_subjects),
        )
        return
    # Birinchi testlarni darhol tayyorlaymiz: o'quvchi testni kundalik crondan
    # oldin ham ko'ra oladi. Qolganlari keyingi "prepare"/cron orqali bajariladi.
    prepared = await QuizService.generate_pending(session, class_id=school_class.id, limit=2)
    await answer(
        callback,
        f"⏳ <b>{len(created)}</b> ta test navbatga qo'yildi.\n"
        f"⚡ Hoziroq tayyorlandi: <b>{prepared['ready']}</b> ta.\n\n"
        "Qolganlari «⚡ Navbatni tayyorlash» tugmasi yoki kundalik cron orqali "
        "tayyorlanadi. O'quvchilar «📝 Testlarim» bo'limida ko'radi.",
        reply_markup=quiz_subjects_keyboard(class_name, all_subjects),
    )
