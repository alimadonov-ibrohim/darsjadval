"""Inline-klaviaturalar."""

from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from backend.app.core.constants import GRADES, letters_for_grade

from .callbacks import AdminCb, ClassCb, ConfirmCb, NavCb, QuizCb, RegCb


def back_to_main_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="◀️ Asosiy menyu", callback_data=NavCb(action="main").pack())]
        ]
    )


def quiz_subjects_keyboard(class_name: str, subjects: list[str]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text="🌐 Hamma fanlar bo'yicha",
        callback_data=AdminCb(section="quiz", action="all", value=class_name).pack(),
    )
    for subject in subjects:
        builder.button(
            text=subject[:60],
            callback_data=AdminCb(
                section="quiz", action="subject", value=f"{class_name}|{subject}"
            ).pack(),
        )
    builder.button(
        text="⚡ Navbatni tayyorlash",
        callback_data=AdminCb(section="quiz", action="prepare", value=class_name).pack(),
    )
    builder.button(
        text="📊 Tayyor testlar",
        callback_data=AdminCb(section="quiz", action="status", value=class_name).pack(),
    )
    builder.button(text="◀️ Admin menyusi", callback_data=NavCb(action="admin").pack())
    builder.adjust(1, *([2] * ((len(subjects) + 1) // 2)), 2, 1)
    return builder.as_markup()


def quiz_list_keyboard(items: list[dict]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for item in items:
        score = item.get("score")
        total = item.get("total", 0)
        suffix = f" — {score}/{total} ✅" if score is not None else f" — {total} savol"
        builder.button(
            text=f"{item['subject']}{suffix}"[:64],
            callback_data=QuizCb(action="open", quiz_id=int(item["id"])).pack(),
        )
    builder.button(text="◀️ Asosiy menyu", callback_data=NavCb(action="main").pack())
    builder.adjust(1)
    return builder.as_markup()


def quiz_question_keyboard(
    quiz_id: int, index: int, options: list[str], total: int
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for number, option in enumerate(options):
        builder.button(
            text=f"{chr(65 + number)}) {str(option)[:70]}",
            callback_data=QuizCb(
                action="answer", quiz_id=quiz_id, value=f"{index}:{number}"
            ).pack(),
        )
    builder.button(text="❌ Testni tashlash", callback_data=QuizCb(action="cancel", quiz_id=quiz_id).pack())
    builder.button(text="◀️ Testlar ro'yxati", callback_data=QuizCb(action="back", quiz_id=quiz_id).pack())
    builder.adjust(1)
    return builder.as_markup()


def grades_keyboard(action: str = "register") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for grade in GRADES:
        builder.button(text=f"{grade}-sinf", callback_data=RegCb(action=action, value=str(grade)))
    builder.adjust(3, 4)
    return builder.as_markup()


def letters_keyboard(grade: int, available: list[str], action: str = "register") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for letter in available:
        builder.button(
            text=f"{grade}-{letter}",
            callback_data=RegCb(action="letter", value=f"{grade}-{letter}"),
        )
    builder.button(text="◀️ Sinf raqami", callback_data=RegCb(action="back"))
    builder.adjust(min(max(len(available), 1), 3), 1)
    return builder.as_markup()


def confirm_keyboard(yes_value: str = "", no_value: str = "") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=ConfirmCb(action="yes", value=yes_value).pack()),
                InlineKeyboardButton(text="✏️ Qayta kiritish", callback_data=ConfirmCb(action="no", value=no_value).pack()),
            ]
        ]
    )


def yes_no_keyboard(yes_text: str = "✅ Ha", no_text: str = "❌ Yo'q", value: str = "") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=yes_text, callback_data=ConfirmCb(action="yes", value=value).pack()),
                InlineKeyboardButton(text=no_text, callback_data=ConfirmCb(action="no", value=value).pack()),
            ]
        ]
    )


def class_picker(
    classes: list[dict],
    *,
    action: str = "pick",
    back_action: str = "admin",
    page: int = 0,
    per_page: int = 8,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    start = page * per_page
    for item in classes[start:start + per_page]:
        builder.button(
            text=item["name"],
            callback_data=ClassCb(action=action, value=item["name"], page=page).pack(),
        )
    if page > 0:
        builder.button(text="◀️ Oldingi", callback_data=NavCb(action="classes_page", value=f"{back_action}|{page - 1}").pack())
    if start + per_page < len(classes):
        builder.button(text="Keyingi ▶️", callback_data=NavCb(action="classes_page", value=f"{back_action}|{page + 1}").pack())
    builder.button(text="◀️ Orqaga", callback_data=NavCb(action=back_action).pack())
    builder.adjust(4)
    return builder.as_markup()


def reminders_keyboard(enabled: bool, minutes: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text="🔕 Eslatmalarni o'chirish" if enabled else "🔔 Eslatmalarni yoqish",
        callback_data=AdminCb(section="reminder", action="toggle").pack(),
    )
    for value in (5, 10, 15):
        marker = "✅ " if minutes == value and enabled else ""
        builder.button(text=f"{marker}{value} daqiqa", callback_data=AdminCb(section="reminder", action="minutes", value=str(value)).pack())
    builder.button(text="🏠 Asosiy menyu", callback_data=NavCb(action="main").pack())
    builder.adjust(1, 3, 1)
    return builder.as_markup()


def export_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="Barcha sinflar", callback_data=AdminCb(section="export", action="all").pack())
    builder.button(text="Bitta sinf", callback_data=AdminCb(section="export", action="class").pack())
    builder.button(text="Tanlangan kun", callback_data=AdminCb(section="export", action="day").pack())
    builder.button(text="Namuna fayl", callback_data=AdminCb(section="export", action="sample").pack())
    builder.button(text="◀️ Admin menyusi", callback_data=NavCb(action="admin").pack())
    builder.adjust(2, 2, 1)
    return builder.as_markup()


def class_toggle_keyboard(grade: int, letters: dict[str, bool]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for letter in letters_for_grade(grade):
        active = letters.get(letter, False)
        builder.button(
            text=f"{'✅' if active else '⬜'} {grade}-{letter}",
            callback_data=AdminCb(section="classes", action="toggle", value=f"{grade}-{letter}").pack(),
        )
    builder.button(
        text="✏️ Tahrirlash / 🗑 O'chirish",
        callback_data=NavCb(action="class_edit").pack(),
    )
    builder.button(text="◀️ Sinflar ro'yxati", callback_data=AdminCb(section="classes", action="list").pack())
    builder.adjust(3, 1, 1)
    return builder.as_markup()


def settings_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for action, text in (
        ("school_name", "🏫 Maktab nomi"),
        ("contact", "📞 Kontakt"),
        ("timezone", "🌏 Vaqt zonasi"),
        ("admins", "👑 Administratorlar"),
        ("schools", "🏫 Maktablar"),
        ("classes", "🏫 Sinflar (qo'shish/faollik)"),
        ("reset_bells", "🔄 Qo'ng'iroqlarni tiklash"),
    ):
        builder.button(text=text, callback_data=AdminCb(section="settings", action=action).pack())
    builder.button(
        text="✏️ Sinf tahrirlash / 🗑 o'chirish",
        callback_data=NavCb(action="class_edit").pack(),
    )
    builder.button(text="◀️ Admin menyusi", callback_data=NavCb(action="admin").pack())
    builder.adjust(2, 2, 2, 1, 1)
    return builder.as_markup()


def admin_users_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for action, text in (
        ("all", "Barcha foydalanuvchilar"),
        ("filter", "Sinf bo'yicha"),
        ("search", "🔍 Qidirish"),
        ("requests", "Sinf o'zgartirish so'rovlari"),
    ):
        builder.button(text=text, callback_data=AdminCb(section="users", action=action).pack())
    builder.button(text="◀️ Admin menyusi", callback_data=NavCb(action="admin").pack())
    builder.adjust(2, 2, 1)
    return builder.as_markup()


def user_card_keyboard(telegram_id: int, blocked: bool) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🚫 Bloklash" if not blocked else "✅ Blokdan chiqarish",
                    callback_data=AdminCb(section="users", action="unblock" if blocked else "block", value=str(telegram_id)).pack(),
                )
            ],
            [InlineKeyboardButton(text="◀️ Foydalanuvchilar", callback_data=AdminCb(section="users", action="menu").pack())],
        ]
    )


def request_keyboard(request_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=AdminCb(section="users", action="req_approve", value=str(request_id)).pack()),
                InlineKeyboardButton(text="❌ Rad etish", callback_data=AdminCb(section="users", action="req_reject", value=str(request_id)).pack()),
            ]
        ]
    )
