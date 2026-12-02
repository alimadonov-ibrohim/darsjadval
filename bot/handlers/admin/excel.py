"""Excel (.xlsx/.xls) orqali jadval import qilish: preview → tasdiq → commit."""

from __future__ import annotations

from pathlib import Path

from aiogram import Bot, F, Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import BufferedInputFile, CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.constants import DAYS_UZ
from backend.app.core.text import esc
from backend.app.repositories.misc import create_import_history, get_import_history
from backend.app.services.classes import ClassService
from backend.app.services.exports import sample_workbook
from backend.app.services.ai_check import check as ai_check
from backend.app.services.imports import ImportIssue, ImportPreview, commit_import, parse_excel

from ...core.config import settings
from ...core.constants import BTN_ADMIN_EXCEL, BTN_CANCEL
from ...keyboards.callbacks import AdminCb, ClassCb, ConfirmCb, NavCb
from ...keyboards.inline import class_picker, confirm_keyboard
from ...keyboards.reply import simple_keyboard
from ...utils.helpers import answer, require_admin, school_name

router = Router(name="admin-excel")


class ExcelUpload(StatesGroup):
    """Fayl kutish va tasdiq holati."""

    file = State()


def _mode_keyboard():
    builder = InlineKeyboardBuilder()
    for mode, label in (("all", "Barcha sinflar"), ("class", "Bitta sinf"), ("day", "Bitta kun")):
        builder.button(
            text=label,
            callback_data=AdminCb(section="excel", action="mode", value=mode).pack(),
        )
    builder.button(text="📥 Namuna faylni olish", callback_data=AdminCb(section="excel", action="sample").pack())
    builder.button(text="◀️ Admin menyusi", callback_data=NavCb(action="admin").pack())
    builder.adjust(1, 1, 1, 1, 1)
    return builder.as_markup()


def _day_keyboard(class_name: str):
    builder = InlineKeyboardBuilder()
    for day, name in DAYS_UZ.items():
        builder.button(
            text=name,
            callback_data=AdminCb(
                section="excel", action="day", value=f"{class_name}|{day}"
            ).pack(),
        )
    builder.button(text="◀️ Rejimlar", callback_data=NavCb(action="excel_mode").pack())
    builder.adjust(2, 2, 2, 1)
    return builder.as_markup()


def _mode_name(mode: str) -> str:
    return {"all": "barcha sinflar", "class": "bitta sinf", "day": "bitta kun"}.get(mode, mode)


def _preview_text(preview: ImportPreview) -> str:
    stats = preview.stats
    lines = [
        "📊 <b>Import ko'rib chiqish</b>",
        "",
        f"Rejim: {esc(_mode_name(preview.mode))} · "
        f"qatorlar: {stats['rows']} · sinflar: {stats['classes']} · fanlar: {stats['subjects']}",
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
        lines.append("❌ Xatolarni tuzatib, faylni qaytadan yuboring.")
    else:
        lines.append("Ma'lumotlarni bazaga yozishni tasdiqlaysizmi?")
    return "\n".join(lines)


@router.message(Command("excel"))
@router.message(F.text == BTN_ADMIN_EXCEL)
async def excel_menu(message: Message, session: AsyncSession) -> None:
    if await require_admin(message, session, settings) is None:
        return
    await answer(
        message,
        "📊 <b>Excel import</b>\n\nQaysi ko'lamda yuklamoqchisiz?\n"
        "Yoki <b>.xlsx</b> faylini to'g'ridan-to'g'ri yuboring — avtomatik qabul qilinadi.",
        reply_markup=_mode_keyboard(),
    )


@router.callback_query(AdminCb.filter((F.section == "excel") & (F.action == "sample")))
async def excel_sample(callback: CallbackQuery, session: AsyncSession) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    target = callback.message
    if target is not None:
        await target.answer_document(
            BufferedInputFile(sample_workbook(), filename="namuna.xlsx"),
            caption="📥 <b>Namuna Excel fayli</b>\n\n"
            "Ustunlar: Sinf | Kun | Dars | Fan | Boshlanish | Tugash | O'qituvchi | Xona.\n"
            "To'ldirib botga qayta yuboring.",
        )
    await answer(
        callback,
        "✅ Namuna fayl yuborildi. To'ldirib botga qayta yuboring.",
        reply_markup=_mode_keyboard(),
    )


@router.callback_query(NavCb.filter(F.action == "excel_mode"))
async def excel_mode_back(callback: CallbackQuery, session: AsyncSession) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    await answer(callback, "📊 <b>Excel import</b>\n\nKo'lamni tanlang:", reply_markup=_mode_keyboard())


@router.callback_query(NavCb.filter(F.action == "excel_day_mode"))
async def excel_day_mode_back(callback: CallbackQuery, session: AsyncSession) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    classes = [row for row in await ClassService.all_view(session) if row["is_active"]]
    await answer(
        callback,
        "🏫 Sinfni tanlang:",
        reply_markup=class_picker(classes, action="excel_day_class", back_action="excel_day_mode"),
    )


@router.callback_query(AdminCb.filter((F.section == "excel") & (F.action == "mode")))
async def excel_mode(
    callback: CallbackQuery, callback_data: AdminCb, state: FSMContext, session: AsyncSession
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    mode = callback_data.value if callback_data.value in {"all", "class", "day"} else "all"
    await state.update_data(import_mode=mode, target_class="", target_day=0)
    if mode == "all":
        await state.set_state(ExcelUpload.file)
        await answer(
            callback,
            "📎 <b>.xlsx</b> yoki <b>.xls</b> faylini yuboring "
            "(ustunlar: Sinf, Kun, Dars, Fan, Boshlanish, Tugash, O'qituvchi, Xona):",
            reply_markup=simple_keyboard(BTN_CANCEL),
        )
        return
    classes = [row for row in await ClassService.all_view(session) if row["is_active"]]
    await answer(
        callback,
        "🏫 Sinfni tanlang:" if mode == "class" else "🏫 Avval sinfni tanlang:",
        reply_markup=class_picker(
            classes,
            action="excel_class" if mode == "class" else "excel_day_class",
            back_action="excel_mode" if mode == "class" else "excel_day_mode",
        ),
    )


@router.callback_query(ClassCb.filter(F.action == "excel_class"))
async def excel_class(
    callback: CallbackQuery, callback_data: ClassCb, state: FSMContext, session: AsyncSession
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    await state.update_data(target_class=callback_data.value, target_day=0)
    await state.set_state(ExcelUpload.file)
    await answer(
        callback,
        f"📎 {esc(callback_data.value)} sinfi uchun <b>.xlsx/.xls</b> faylini yuboring:",
        reply_markup=simple_keyboard(BTN_CANCEL),
    )


@router.callback_query(ClassCb.filter(F.action == "excel_day_class"))
async def excel_day_class(
    callback: CallbackQuery, callback_data: ClassCb, session: AsyncSession
) -> None:
    if await require_admin(callback, session, settings) is None:
        return
    await answer(callback, f"📅 {esc(callback_data.value)} uchun kun tanlang:", reply_markup=_day_keyboard(callback_data.value))


@router.callback_query(AdminCb.filter((F.section == "excel") & (F.action == "day")))
async def excel_day(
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
    await state.set_state(ExcelUpload.file)
    await answer(
        callback,
        f"📎 {esc(class_name)} · {esc(DAYS_UZ.get(day, str(day)))} uchun <b>.xlsx/.xls</b> faylini yuboring:",
        reply_markup=simple_keyboard(BTN_CANCEL),
    )


def _save_debug_copy(data: bytes, file_name: str) -> None:
    """Oxirgi yuklangan faylni saqlaydi — noto'g'ri formatlarni tahlil qilish uchun."""
    try:
        folder = Path("imports/debug")
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.glob("last_upload.*"):
            old.unlink(missing_ok=True)
        suffix = Path(file_name).suffix.lower()
        if suffix not in {".xls", ".xlsx", ".xlsm"}:
            suffix = ".bin"
        (folder / f"last_upload{suffix}").write_bytes(data)
    except OSError:
        pass  # diagnostika xizmati importni to'xtatmasligi kerak


async def _process_file(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    bot: Bot,
) -> None:
    """Faylni tekshirib, preview ko'rsatadi va tasdiq kutadi."""
    if await require_admin(message, session, settings) is None:
        return
    document = message.document
    if document is None:
        await answer(message, "⚠️ Hujjat topilmadi.")
        return
    file_name = document.file_name or "import.xlsx"
    if not file_name.lower().endswith((".xlsx", ".xlsm", ".xls")):
        await answer(message, "⚠️ Faqat <b>.xlsx</b> yoki <b>.xls</b> fayli qabul qilinadi.")
        return
    limit = settings.max_upload_mb * 1024 * 1024
    if document.file_size and document.file_size > limit:
        await answer(message, f"⚠️ Fayl hajmi {settings.max_upload_mb} MB dan oshmasligi kerak.")
        return
    buffer = await bot.download(document)
    if buffer is None:
        await answer(message, "⚠️ Faylni yuklab bo'lmadi, qaytadan urining.")
        return
    data = buffer.read()
    if len(data) > limit:
        await answer(message, f"⚠️ Fayl hajmi {settings.max_upload_mb} MB dan oshmasligi kerak.")
        return
    _save_debug_copy(data, file_name)
    values = await state.get_data()
    target_class = str(values.get("target_class") or "") or None
    raw_day = values.get("target_day") or 0
    target_day = int(raw_day) if raw_day else None
    try:
        preview = parse_excel(
            data,
            file_name,
            mode=str(values.get("import_mode") or "all"),
            target_class=target_class,
            target_day=target_day,
            max_mb=settings.max_upload_mb,
        )
    except Exception as exc:
        await answer(message, f"⚠️ Fayl tahlil qilinmadi: {esc(exc)}")
        return
    ai_result = await ai_check("excel_import", preview.as_dict())
    for issue in ai_result.issues:
        preview.warnings.append(ImportIssue(0, f"🤖 {issue.message}", "warning"))
    history = await create_import_history(
        session,
        admin_id=message.from_user.id,
        mode=preview.mode,
        file_name=file_name,
        stats=preview.stats,
        payload=preview.as_dict(),
    )
    await state.update_data(history_id=history.id)
    # Xatolar bor bo'lsa, tasdiqlash tugmasi ko'rsatilmaydi (commit baribir rad etilardi)
    markup = confirm_keyboard(yes_value=str(history.id)) if not preview.errors else simple_keyboard(BTN_CANCEL)
    await answer(message, _preview_text(preview), reply_markup=markup)


@router.message(ExcelUpload.file, F.document)
async def excel_document(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    bot: Bot,
) -> None:
    await _process_file(message, state, session, bot)


@router.message(StateFilter(None), F.document)
async def direct_excel_document(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    bot: Bot,
) -> None:
    """Admin istalgan vaqtda .xlsx yuborsa, import oqimini boshlaydi."""
    document = message.document
    if document is None or not (document.file_name or "").lower().endswith((".xlsx", ".xlsm", ".xls")):
        return
    if await require_admin(message, session, settings) is None:
        return
    await state.set_state(ExcelUpload.file)
    await state.update_data(import_mode="all", target_class="", target_day=0)
    await answer(message, "📥 Fayl qabul qilindi. Tahlil qilinmoqda...")
    await _process_file(message, state, session, bot)


@router.message(ExcelUpload.file, F.text == BTN_CANCEL)
async def excel_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await answer(message, "Import bekor qilindi.", reply_markup=_mode_keyboard())


@router.callback_query(ConfirmCb.filter(F.action == "yes"), ExcelUpload.file)
async def excel_confirm(
    callback: CallbackQuery,
    callback_data: ConfirmCb,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    raw = callback_data.value
    if raw is None or not raw.isdigit():
        await answer(callback, "⚠️ Import identifikatori topilmadi.")
        return
    history = await get_import_history(session, int(raw))
    if history is None:
        await state.clear()
        await answer(callback, "⚠️ Import tarixi topilmadi. Faylni qaytadan yuklang.")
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
            file_name=history.file_name or "import.xlsx",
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


@router.callback_query(ConfirmCb.filter((F.action == "no") & (F.value == "")), ExcelUpload.file)
async def excel_reject(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await answer(callback, "Import bekor qilindi.", reply_markup=_mode_keyboard())
