"""Matn orqali jadval import qilish: parse → preview → tasdiq → commit."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.constants import DAYS_UZ
from backend.app.core.text import esc
from backend.app.repositories.misc import create_import_history, get_import_history
from backend.app.services.classes import ClassService
from backend.app.services.ai_check import check as ai_check
from backend.app.services.imports import ImportIssue, ImportPreview, commit_import, parse_text

from ...core.config import settings
from ...core.constants import BTN_ADMIN_TEXT, BTN_CANCEL
from ...keyboards.callbacks import AdminCb, ClassCb, ConfirmCb, NavCb
from ...keyboards.inline import class_picker, confirm_keyboard
from ...keyboards.reply import simple_keyboard
from ...states.admin import TextImport
from ...utils.helpers import answer, require_admin, school_name

router = Router(name="admin-text-import")


def _mode_keyboard():
    builder = InlineKeyboardBuilder()
    for mode, label in (("all", "Barcha sinflar"), ("class", "Bitta sinf"), ("day", "Bitta kun")):
        builder.button(
            text=label,
            callback_data=AdminCb(section="text", action="mode", value=mode).pack(),
        )
    builder.button(text="◀️ Admin menyusi", callback_data=NavCb(action="admin").pack())
    builder.adjust(1, 1, 1, 1)
    return builder.as_markup()


def _day_keyboard(class_name: str):
    builder = InlineKeyboardBuilder()
    for day, name in DAYS_UZ.items():
        builder.button(
            text=name,
            callback_data=AdminCb(
                section="text", action="day", value=f"{class_name}|{day}"
            ).pack(),
        )
    builder.button(text="◀️ Rejimlar", callback_data=NavCb(action="text_mode").pack())
    builder.adjust(2, 2, 2, 1)
    return builder.as_markup()


def _preview_text(preview: ImportPreview) -> str:
    stats = preview.stats
    lines = [
        "📩 <b>Matn importi — ko'rib chiqish</b>",
        "",
        f"Qatorlar: {stats['rows']} · sinflar: {stats['classes']} · fanlar: {stats['subjects']}",
    ]
    if preview.classes:
        lines.append("Sinflar: " + esc(", ".join(preview.classes)))
    lines.append("")
    if preview.rows:
        lines.append("<b>Birinchi qatorlar:</b>")
        for row in preview.rows[:12]:
            day = DAYS_UZ.get(row["day_of_week"], str(row["day_of_week"]))
            times = row.get("start_time") or "—"
            if row.get("end_time"):
                times += f"–{row['end_time']}"
            lines.append(
                f"• {esc(row['class_name'])} · {esc(day)} · {row['period']}-dars · "
                f"{esc(row['subject'])} · {esc(times)}"
            )
        if len(preview.rows) > 12:
            lines.append(f"… yana {len(preview.rows) - 12} qator")
    else:
        lines.append("Qatorlar topilmadi.")
    if preview.errors:
        lines.append("")
        lines.append(f"❌ <b>Xatolar ({len(preview.errors)}):</b>")
        for issue in preview.errors[:8]:
            lines.append(f"• qator {issue.row}: {esc(issue.message)}")
    if preview.warnings:
        lines.append("")
        lines.append(f"⚠️ <b>Ogohlantirishlar ({len(preview.warnings)}):</b>")
        for issue in preview.warnings[:8]:
            lines.append(f"• qator {issue.row}: {esc(issue.message)}")
    lines.append("")
    if preview.errors:
        lines.append("❌ Xatolarni tuzatib, matnni qaytadan yuboring.")
    else:
        lines.append("Ma'lumotlarni bazaga yozishni tasdiqlaysizmi?")
    return "\n".join(lines)


@router.message(F.text == BTN_ADMIN_TEXT)
async def text_menu(message: Message, session: AsyncSession) -> None:
    if await require_admin(message, session, settings) is None:
        return
    await answer(
        message,
        "📩 <b>Matn orqali import</b>\n\nKo'lamni tanlang:",
        reply_markup=_mode_keyboard(),
    )


@router.callback_query(NavCb.filter(F.action == "text_mode"))
async def text_mode_back(callback: CallbackQuery, session: AsyncSession) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    await answer(callback, "📩 <b>Matn orqali import</b>\n\nKo'lamni tanlang:", reply_markup=_mode_keyboard())


@router.callback_query(NavCb.filter(F.action == "text_day_mode"))
async def text_day_mode_back(callback: CallbackQuery, session: AsyncSession) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    classes = [row for row in await ClassService.all_view(session) if row["is_active"]]
    await answer(
        callback,
        "🏫 Sinfni tanlang:",
        reply_markup=class_picker(classes, action="text_day_class", back_action="text_day_mode"),
    )


@router.callback_query(AdminCb.filter((F.section == "text") & (F.action == "mode")))
async def text_mode(
    callback: CallbackQuery, callback_data: AdminCb, state: FSMContext, session: AsyncSession
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    mode = callback_data.value if callback_data.value in {"all", "class", "day"} else "all"
    await state.update_data(import_mode=mode, target_class="", target_day=0)
    if mode == "all":
        await state.set_state(TextImport.text)
        await answer(
            callback,
            "✍️ Jadval matnini yuboring.\n\n"
            "<i>Sinf: 7-A\nDushanba:\n1. Matematika 08:00-08:45 (Aliyev, 12)</i>",
            reply_markup=simple_keyboard(BTN_CANCEL),
        )
        return
    classes = [row for row in await ClassService.all_view(session) if row["is_active"]]
    await answer(
        callback,
        "🏫 Sinfni tanlang:" if mode == "class" else "🏫 Avval sinfni tanlang:",
        reply_markup=class_picker(
            classes,
            action="text_class" if mode == "class" else "text_day_class",
            back_action="text_mode" if mode == "class" else "text_day_mode",
        ),
    )


@router.callback_query(ClassCb.filter(F.action == "text_class"))
async def text_class(
    callback: CallbackQuery, callback_data: ClassCb, state: FSMContext, session: AsyncSession
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    await state.update_data(target_class=callback_data.value, target_day=0)
    await state.set_state(TextImport.text)
    await answer(
        callback,
        f"✍️ {esc(callback_data.value)} sinfi uchun jadval matnini yuboring:",
        reply_markup=simple_keyboard(BTN_CANCEL),
    )


@router.callback_query(ClassCb.filter(F.action == "text_day_class"))
async def text_day_class(
    callback: CallbackQuery, callback_data: ClassCb, session: AsyncSession
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    await answer(callback, f"📅 {esc(callback_data.value)} uchun kun tanlang:", reply_markup=_day_keyboard(callback_data.value))


@router.callback_query(AdminCb.filter((F.section == "text") & (F.action == "day")))
async def text_day(
    callback: CallbackQuery, callback_data: AdminCb, state: FSMContext, session: AsyncSession
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    class_name, _, raw_day = callback_data.value.partition("|")
    try:
        day = int(raw_day)
    except ValueError:
        day = 1
    await state.update_data(target_class=class_name, target_day=day)
    await state.set_state(TextImport.text)
    await answer(
        callback,
        f"✍️ {esc(class_name)} · {esc(DAYS_UZ.get(day, str(day)))} uchun matn yuboring:",
        reply_markup=simple_keyboard(BTN_CANCEL),
    )


@router.message(TextImport.text)
async def text_message(
    message: Message, state: FSMContext, session: AsyncSession
) -> None:
    if await require_admin(message, session, settings) is None:
        return
    if message.text == BTN_CANCEL:
        await state.clear()
        await answer(message, "Import bekor qilindi.", reply_markup=_mode_keyboard())
        return
    text = message.text or ""
    if len(text) < 3 or len(text) > 100_000:
        await answer(message, "⚠️ Matn 3..100000 belgi bo'lishi kerak.")
        return
    values = await state.get_data()
    raw_day = values.get("target_day") or 0
    try:
        preview = parse_text(
            text,
            mode=str(values.get("import_mode") or "all"),
            target_class=str(values.get("target_class") or "") or None,
            target_day=int(raw_day) if raw_day else None,
        )
    except Exception as exc:
        await answer(message, f"⚠️ Matn tahlil qilinmadi: {esc(exc)}")
        return
    ai_result = await ai_check("text_import", preview.as_dict())
    for issue in ai_result.issues:
        preview.warnings.append(ImportIssue(0, f"🤖 {issue.message}", "warning"))
    history = await create_import_history(
        session,
        admin_id=message.from_user.id,
        mode=preview.mode,
        file_name="matn-import.txt",
        stats=preview.stats,
        payload=preview.as_dict(),
    )
    await state.update_data(history_id=history.id)
    markup = confirm_keyboard(yes_value=str(history.id)) if not preview.errors else simple_keyboard(BTN_CANCEL)
    await answer(message, _preview_text(preview), reply_markup=markup)


@router.callback_query(ConfirmCb.filter(F.action == "yes"), TextImport.text)
async def text_confirm(
    callback: CallbackQuery,
    callback_data: ConfirmCb,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    raw = callback_data.value
    if not raw.isdigit():
        await answer(callback, "⚠️ Import identifikatori topilmadi.")
        return
    history = await get_import_history(session, int(raw))
    if history is None:
        await state.clear()
        await answer(callback, "⚠️ Import tarixi topilmadi. Matnni qaytadan yuboring.")
        return
    payload = dict(history.payload or {})
    preview = ImportPreview(
        mode=str(payload.get("mode") or history.mode or "all"),
        rows=list(payload.get("rows") or []),
        classes=list(payload.get("classes") or []),
    )
    for item in payload.get("errors") or []:
        if isinstance(item, dict):
            preview.errors.append(ImportIssue(**item))
    for item in payload.get("warnings") or []:
        if isinstance(item, dict):
            preview.warnings.append(ImportIssue(**item))
    try:
        stats = await commit_import(
            session,
            preview,
            admin_id=callback.from_user.id,
            file_name=history.file_name or "matn-import.txt",
            history_id=history.id,
        )
    except Exception as exc:
        await state.clear()
        await answer(callback, f"❌ Import qilinmadi: {esc(exc)}")
        return
    await state.clear()
    await answer(
        callback,
        "✅ <b>Import tugallandi</b>\n"
        f"🏫 {school_name()}\n\n"
        f"Qo'shildi: {stats['added']} · o'chirildi: {stats['deleted']} · "
        f"sinflar: {stats['classes']} · xatolar: {stats['errors']}",
    )


@router.callback_query(ConfirmCb.filter((F.action == "no") & (F.value == "")), TextImport.text)
async def text_reject(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await answer(callback, "Import bekor qilindi.", reply_markup=_mode_keyboard())
