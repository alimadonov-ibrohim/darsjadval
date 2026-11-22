"""Excel (.xlsx/.xlsm/.xls) va matn orqali jadval import qilish.

Fayl avval tahlil qilinib preview qaytariladi; ma'lumotlar faqat commit_import()
chaqirilganda bazaga yoziladi (admin tasdiqi).

Eski .xls (BIFF8) formati xlrd bilan o'qilib, ichki .xlsx ga aylantiriladi
va keyin yagona parserdan o'tkaziladi — ikki xil validatsiya yo'q.
"""

from __future__ import annotations

import io
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, time

from openpyxl import Workbook, load_workbook
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.constants import DAYS_UZ, DAY_ALIASES, parse_class_name
from ..core.errors import ValidationAppError
from ..core.text import clean
from ..repositories import classes as class_repo
from ..repositories import misc as misc_repo
from ..repositories import schedules as slot_repo

log = logging.getLogger(__name__)

SKIP_SHEETS = {"ko'rsatma", "ko rsatma", "instructions", "qo'ng'iroqlar", "bells", "settings", "sozlamalar"}

HEADER_ALIASES: dict[str, tuple[str, ...]] = {
    "class_name": ("sinf", "sinf nomi", "class", "class name", "klass"),
    "day": ("kun", "kun nomi", "day", "day of week", "hafta kuni"),
    "period": ("dars", "dars raqami", "dars nomeri", "period", "lesson", "lesson no", "no"),
    "subject": ("fan", "fan nomi", "dars nomi", "subject", "mavzu", "predmet"),
    "start_time": ("boshlanish", "boshlanish vaqti", "start", "start time", "boshlanish18"),
    "end_time": ("tugash", "tugash vaqti", "end", "end time", "tugash vaqti"),
    "teacher": ("o'qituvchi", "oqituvchi", "teacher", "ustoz", "muallim"),
    "room": ("xona", "kabinet", "room", "auditoriya", "sinf xonasi"),
}


@dataclass(slots=True)
class ImportIssue:
    row: int
    message: str
    level: str = "error"

    def as_dict(self) -> dict:
        return {"row": self.row, "message": self.message, "level": self.level}


@dataclass(slots=True)
class ImportPreview:
    mode: str
    rows: list[dict] = field(default_factory=list)
    errors: list[ImportIssue] = field(default_factory=list)
    warnings: list[ImportIssue] = field(default_factory=list)
    classes: list[str] = field(default_factory=list)

    @property
    def stats(self) -> dict:
        return {
            "rows": len(self.rows),
            "classes": len(self.classes),
            "subjects": len({row["subject"] for row in self.rows}),
            "errors": len(self.errors),
            "warnings": len(self.warnings),
        }

    def as_dict(self) -> dict:
        return {
            "mode": self.mode,
            "rows": self.rows,
            "errors": [item.as_dict() for item in self.errors],
            "warnings": [item.as_dict() for item in self.warnings],
            "classes": self.classes,
            "stats": self.stats,
        }


def parse_day(value: object) -> int | None:
    text = clean(value, limit=40).lower().replace("ь", "").replace("'", "")
    return DAY_ALIASES.get(text)


def parse_time(value: object) -> time | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.time().replace(tzinfo=None)
    if isinstance(value, time):
        return value.replace(tzinfo=None)
    if isinstance(value, (int, float)) and 0 <= float(value) < 1:
        seconds = int(round(float(value) * 86400))
        return time(seconds // 3600, (seconds % 3600) // 60, seconds % 60)
    text = clean(value, limit=20).replace(".", ":").strip()
    parts = text.split(":")
    try:
        if len(parts) >= 2 and all(part.isdigit() for part in parts[:2]):
            hour, minute = int(parts[0]), int(parts[1])
            second = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0
            if 0 <= hour < 24 and 0 <= minute < 60 and 0 <= second < 60:
                return time(hour, minute, second)
    except ValueError:
        return None
    return None


def _time_string(value: time | None) -> str:
    return value.strftime("%H:%M") if value else ""


def _normalize_row(
    raw: dict,
    *,
    row_number: int,
    sheet_class: str | None,
    mode: str,
    target_class: str | None,
    target_day: int | None,
    preview: ImportPreview,
) -> dict | None:
    class_raw = clean(raw.get("class_name"))
    class_name = parse_class_name(class_raw) if class_raw else None
    if class_name is None and sheet_class:
        class_name = parse_class_name(sheet_class)
    if class_name is None:
        preview.errors.append(ImportIssue(row_number, "Sinf nomi aniqlanmadi yoki noto'g'ri (masalan: 7-A)"))
        return None
    name = f"{class_name[0]}-{class_name[1]}"

    day = parse_day(raw.get("day"))
    if day is None:
        preview.errors.append(ImportIssue(row_number, f"Kun noto'g'ri: {clean(raw.get('day'))!r}"))
        return None
    if day == 7:
        preview.warnings.append(ImportIssue(row_number, "Yakshanba o'quv kuni emas — qator o'tkazib yuborildi", "warning"))
        return None

    period_raw = clean(raw.get("period"))
    period_match = re.search(r"\d+", period_raw)
    period = int(period_match.group()) if period_match else 0
    if not 1 <= period <= 12:
        preview.errors.append(ImportIssue(row_number, f"Dars raqami noto'g'ri: {period_raw!r}"))
        return None

    subject = clean(raw.get("subject"), limit=150)
    if not subject:
        preview.errors.append(ImportIssue(row_number, "Fan nomi bo'sh"))
        return None

    start = parse_time(raw.get("start_time"))
    end = parse_time(raw.get("end_time"))
    if raw.get("start_time") not in (None, "") and start is None:
        preview.errors.append(ImportIssue(row_number, f"Boshlanish vaqti noto'g'ri: {raw.get('start_time')!r}"))
        return None
    if raw.get("end_time") not in (None, "") and end is None:
        preview.errors.append(ImportIssue(row_number, f"Tugash vaqti noto'g'ri: {raw.get('end_time')!r}"))
        return None
    if start and end and end <= start:
        preview.errors.append(ImportIssue(row_number, "Tugash vaqti boshlanishdan keyin bo'lishi kerak"))
        return None

    if mode == "class" and target_class and name != target_class.upper():
        preview.warnings.append(ImportIssue(row_number, f"{name} qatori tanlangan sinfga tegishli emas", "warning"))
        return None
    if mode == "day" and target_day is not None and day != target_day:
        preview.warnings.append(ImportIssue(row_number, f"{name} {day}-kun qatori o'tkazib yuborildi", "warning"))
        return None

    return {
        "class_name": name,
        "day_of_week": day,
        "period": period,
        "subject": subject,
        "teacher": clean(raw.get("teacher"), limit=150),
        "room": clean(raw.get("room"), limit=50),
        "start_time": _time_string(start),
        "end_time": _time_string(end),
    }


_TIME_RANGE = re.compile(r"(\d{1,2}:\d{2})\s*[-–—]\s*(\d{1,2}:\d{2})")
_ROOM_PREFIX = re.compile(r"^(kabinet|xona|room|кабинет|аудитория)\s*[:—–-]?\s*", re.IGNORECASE)
_EMPTY_ROOM = {"", "-", "—", "yo'q", "yoq", "yo\uFFFDq", "йўқ", "нет", "йок", "yo‘q"}
_DATE_PREFIX = re.compile(
    r"^\d{1,2}\s+(noy|dek|yan|feb|mar|apr|may|iy|avg|sen|okt|ноя|дек|янв|фев|мар|апр|май|июн|июл|авг|сен|окт)",
    re.IGNORECASE,
)


def _parse_cell_text(value: object) -> dict[str, str] | None:
    """Katakdagi ko'p qatorli matnni ajratadi: fan / o'qituvchi / vaqt / xona.

    Maktab eksportlarida katak shunday ko'rinadi:
        Algebra
        Karimov S.K.
        08:00 - 08:45
        Kabinet 12
    """
    text = str(value or "").replace("\r", "")
    lines = [clean(line, limit=150) for line in text.split("\n")]
    lines = [line for line in lines if line]
    if not lines:
        return None

    start = end = ""
    for line in lines:
        match = _TIME_RANGE.search(line)
        if match:
            start, end = match.group(1), match.group(2)
            break

    subject = teacher = room = ""
    for line in lines:
        if _TIME_RANGE.search(line):
            continue
        lowered = line.lower().replace("\uFFFD", "'")
        if _ROOM_PREFIX.match(lowered):
            room = _ROOM_PREFIX.sub("", line).strip().replace("\uFFFD", "'")
            if room.lower() in _EMPTY_ROOM:
                room = ""
            continue
        if _DATE_PREFIX.match(lowered):
            continue
        # Manba faylda buzilgan kirill belgilar — o'qituvchi sifatida qabul qilmaymiz
        if line.count("\uFFFD") >= 2:
            continue
        if not subject:
            subject = line
        elif not teacher:
            teacher = line

    if not subject:
        return None
    return {"subject": subject, "teacher": teacher, "room": room, "start_time": start, "end_time": end}


def _parse_matrix_sheet(
    sheet: object,
    preview: ImportPreview,
    *,
    mode: str,
    target_class: str | None,
    target_day: int | None,
    sheet_class: str | None,
) -> bool:
    """Kunlar ustun, darslar qator bo'lgan jadval (Calendar) formatini o'qiydi."""
    rows = list(sheet.iter_rows(values_only=True))  # type: ignore[attr-defined]
    day_columns: dict[int, int] = {}
    header_index = -1
    for index, row in enumerate(rows[:15]):
        found: dict[int, int] = {}
        for column_index, cell in enumerate(row):
            first_line = clean(str(cell or "").split("\n")[0], limit=30)
            day = parse_day(first_line)
            if day is not None and 1 <= day <= 6:
                found[day] = column_index
        if len(found) >= 2:
            day_columns = found
            header_index = index
            break
    if header_index < 0:
        return False

    class_name: str | None = None
    class_from_file = False
    for row in rows[: header_index + 1]:
        for cell in row:
            text = clean(cell, limit=100)
            match = re.search(r"(?:Sinf|Class|Kluss?)\s*:\s*(.+)", text, re.IGNORECASE)
            if match:
                parsed = parse_class_name(clean(match.group(1)))
                if parsed:
                    class_name = f"{parsed[0]}-{parsed[1]}"
                    class_from_file = True
                    break
        if class_name:
            break
    if class_name is None and sheet_class:
        parsed = parse_class_name(sheet_class)
        if parsed:
            class_name = f"{parsed[0]}-{parsed[1]}"
            class_from_file = True
    if class_name is None and target_class:
        parsed = parse_class_name(target_class)
        if parsed:
            class_name = f"{parsed[0]}-{parsed[1]}"
    if class_name is None:
        return False

    # Faylda sinf yozilgan bo'lsa, u ustun turadi — menyuda boshqa sinf tanlansa ham
    effective_target = target_class
    if class_from_file and target_class:
        selected = parse_class_name(target_class)
        selected_name = f"{selected[0]}-{selected[1]}" if selected else None
        if selected_name and selected_name != class_name:
            preview.warnings.append(
                ImportIssue(
                    0,
                    f"Fayldagi sinf ({class_name}) ishlatildi — tanlangan sinf ({selected_name}) bilan farq qiladi",
                    "warning",
                )
            )
            effective_target = class_name

    first_day_column = min(day_columns.values())
    period_column = first_day_column - 1 if first_day_column > 0 else None
    added = 0
    processed = 0
    for row_number, row in enumerate(rows[header_index + 1 :], start=header_index + 2):
        period: int | None = None
        if period_column is not None and period_column < len(row):
            value = row[period_column]
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                period = int(value)
            else:
                match = re.search(r"\d+", clean(value))
                if match:
                    period = int(match.group())
        if period is None or not 1 <= period <= 12:
            continue
        processed += 1
        for day, column in day_columns.items():
            if column >= len(row):
                continue
            cell = _parse_cell_text(row[column])
            if cell is None:
                continue
            normalized = _normalize_row(
                {
                    "class_name": class_name,
                    "day": DAYS_UZ[day],
                    "period": period,
                    **cell,
                },
                row_number=row_number,
                sheet_class=class_name,
                mode=mode,
                target_class=effective_target,
                target_day=target_day,
                preview=preview,
            )
            if normalized:
                preview.rows.append(normalized)
                added += 1
    return processed > 0


def _finish(preview: ImportPreview) -> ImportPreview:
    seen: dict[tuple[str, int, int], int] = {}
    unique: list[dict] = []
    for row in preview.rows:
        key = (row["class_name"], row["day_of_week"], row["period"])
        if key in seen:
            preview.warnings.append(
                ImportIssue(
                    seen[key],
                    f"Dublikat: {row['class_name']} / {row['day_of_week']}-kun / {row['period']}-dars "
                    "— oxirgi qiymat saqlanadi",
                    "warning",
                )
            )
            unique = [item for item in unique if (item["class_name"], item["day_of_week"], item["period"]) != key]
        seen[key] = len(unique) + 1
        unique.append(row)
    preview.rows = unique
    preview.classes = sorted({row["class_name"] for row in unique})
    preview.errors.sort(key=lambda issue: issue.row)
    preview.warnings.sort(key=lambda issue: issue.row)
    return preview


def _xls_to_xlsx(data: bytes) -> bytes:
    """Eski .xls (BIFF) faylini openpyxl o'qiydigan .xlsx ga aylantiradi."""
    import xlrd  # faqat .xls uchun kerak — lazy import

    source = xlrd.open_workbook(file_contents=data)
    target = Workbook()
    target.remove(target.active)
    for sheet in source.sheets():
        if clean(sheet.name).lower() in SKIP_SHEETS:
            continue
        # Excel varaq nomidagi taqiqlangan belgilar openpyxl'da xato beradi
        safe_name = re.sub(r"[\\/*?:\[\]]", "_", sheet.name).strip() or "Sheet"
        target_sheet = target.create_sheet(title=safe_name[:31])
        for row_index in range(sheet.nrows):
            values: list[object] = []
            for column_index in range(sheet.ncols):
                cell = sheet.cell(row_index, column_index)
                value = cell.value
                if cell.ctype == xlrd.XL_CELL_DATE and value:
                    try:
                        value = xlrd.xldate_as_datetime(value, source.datemode)
                    except (ValueError, OverflowError):
                        pass
                values.append(value)
            target_sheet.append(values)
    if not target.sheetnames:
        target.create_sheet("Sheet")
    output = io.BytesIO()
    target.save(output)
    return output.getvalue()


def parse_excel(
    data: bytes,
    filename: str,
    *,
    mode: str = "all",
    target_class: str | None = None,
    target_day: int | None = None,
    max_mb: int = 20,
) -> ImportPreview:
    preview = ImportPreview(mode=mode)
    if not filename.lower().endswith((".xlsx", ".xlsm", ".xls")):
        preview.errors.append(ImportIssue(0, "Faqat .xlsx, .xlsm yoki .xls fayli qabul qilinadi"))
        return preview
    if not data:
        preview.errors.append(ImportIssue(0, "Fayl bo'sh"))
        return preview
    if len(data) > max_mb * 1024 * 1024:
        preview.errors.append(ImportIssue(0, f"Fayl {max_mb} MB dan katta"))
        return preview
    try:
        if filename.lower().endswith(".xls"):
            data = _xls_to_xlsx(data)
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except ImportError:
        preview.errors.append(ImportIssue(0, "Eski .xls formatini o'qish uchun xlrd kutubxonasi kerak"))
        return preview
    except Exception as exc:
        preview.errors.append(ImportIssue(0, f"Excel fayli o'qilmadi: {type(exc).__name__}"))
        log.warning("Excel o'qish xatosi: %s", exc)
        return preview

    skipped_sheets: dict[str, str] = {}
    try:
        for sheet in workbook.worksheets:
            if clean(sheet.title).lower() in SKIP_SHEETS:
                continue
            rows = sheet.iter_rows(values_only=True)
            header_row: tuple[object, ...] | None = None
            for candidate in rows:
                if sum(1 for cell in candidate if cell not in (None, "")) >= 2:
                    header_row = tuple(candidate)
                    break
            if header_row is None:
                continue

            columns: dict[str, int] = {}
            for index, cell in enumerate(header_row):
                key = clean(cell, limit=40).lower().replace("'", "").replace(" ", "")
                for field_name, aliases in HEADER_ALIASES.items():
                    for alias in aliases:
                        if key == alias.replace(" ", ""):
                            columns[field_name] = index
                            break
            sheet_class = sheet.title if parse_class_name(clean(sheet.title)) else None
            # "Fan/Dars" ustunlari yo'q bo'lsa — kunlar ustun bo'lgan matritsa formatini sinaymiz
            if "subject" not in columns or "period" not in columns:
                if _parse_matrix_sheet(
                    sheet,
                    preview,
                    mode=mode,
                    target_class=target_class,
                    target_day=target_day,
                    sheet_class=sheet_class,
                ):
                    continue
                found = " | ".join(str(cell) for cell in header_row if cell not in (None, ""))[:250]
                skipped_sheets[sheet.title] = f"'Fan' va 'Dars' ustunlari yo'q; topilgan ustunlar: {found}"
                continue
            if "class_name" not in columns and sheet_class is None:
                skipped_sheets[sheet.title] = "'Sinf' ustuni yo'q"
                continue

            for row_number, values in enumerate(rows, start=2):
                if all(cell in (None, "") for cell in values):
                    continue
                raw = {
                    name: values[index] if index < len(values) else None
                    for name, index in columns.items()
                }
                normalized = _normalize_row(
                    raw,
                    row_number=row_number,
                    sheet_class=sheet_class,
                    mode=mode,
                    target_class=target_class,
                    target_day=target_day,
                    preview=preview,
                )
                if normalized:
                    preview.rows.append(normalized)
    finally:
        workbook.close()
    if not preview.rows and not preview.errors:
        if preview.warnings:
            preview.errors.append(
                ImportIssue(
                    0,
                    "Faylda jadval bor, lekin tanlangan sinf/kun bilan mos qator yo'q. "
                    "Barcha sinflar uchun yuklashni tanlab qaytadan urining.",
                )
            )
        else:
            skipped = ", ".join(
                f"'{name}' ({reason})" for name, reason in skipped_sheets.items()
            ) or "varaq topilmadi"
            preview.errors.append(
                ImportIssue(
                    0,
                    f"Jadval ma'lumotlari topilmadi. Varaqlar: {skipped}. "
                    "Kerakli ustunlar: Sinf, Kun, Dars, Fan, Boshlanish, Tugash, O'qituvchi, Xona.",
                )
            )
    return _finish(preview)


def parse_text(
    text: str,
    *,
    mode: str = "all",
    target_class: str | None = None,
    target_day: int | None = None,
) -> ImportPreview:
    preview = ImportPreview(mode=mode)
    current_class: str | None = None
    current_day: int | None = None

    for number, raw_line in enumerate(str(text or "").splitlines(), start=1):
        line = clean(raw_line, limit=300)
        if not line:
            continue
        class_match = re.match(r"^(?:Sinf|Class|Kluss?)\s*:\s*(.+)$", line, re.IGNORECASE)
        if class_match:
            parsed = parse_class_name(clean(class_match.group(1)))
            if parsed:
                current_class = f"{parsed[0]}-{parsed[1]}"
            else:
                preview.errors.append(ImportIssue(number, "Sinf nomi noto'g'ri"))
            continue

        if line.endswith(":"):
            day = parse_day(line[:-1])
            if day:
                current_day = day
                continue

        match = re.match(r"^(\d{1,2})[\.\)]\s*(.+)$", line)
        if not match:
            if current_day is not None:
                preview.warnings.append(ImportIssue(number, "Qator tahlil qilinmadi", "warning"))
            continue
        period = int(match.group(1))
        body = match.group(2)
        teacher = ""
        room = ""
        parenthesis = re.search(r"\(([^)]+)\)\s*$", body)
        if parenthesis:
            extras = [part.strip() for part in parenthesis.group(1).split(",")]
            teacher = extras[0] if extras else ""
            room = extras[1] if len(extras) > 1 else ""
            body = body[: parenthesis.start()].strip()

        start_raw = ""
        end_raw = ""
        time_match = re.split(r"\s*[—–-]\s*|\s+to\s+", body, maxsplit=1)
        if len(time_match) == 2:
            subject = time_match[0].strip(" :.,-–—")
            times = time_match[1]
            range_match = re.match(r"^(.+?)\s*(?:-|—|–|to)\s*(.+)$", times)
            if range_match:
                start_raw, end_raw = range_match.group(1), range_match.group(2)
            else:
                start_raw = times
        else:
            subject = body.strip(" :.,-–—")

        normalized = _normalize_row(
            {
                "class_name": current_class or "",
                "day": current_day or "",
                "period": period,
                "subject": subject,
                "teacher": teacher,
                "room": room,
                "start_time": start_raw,
                "end_time": end_raw,
            },
            row_number=number,
            sheet_class=None,
            mode=mode,
            target_class=target_class,
            target_day=target_day,
            preview=preview,
        )
        if normalized:
            preview.rows.append(normalized)
    return _finish(preview)


async def commit_import(
    session: AsyncSession,
    preview: ImportPreview,
    *,
    admin_id: int,
    file_name: str = "manual",
    history_id: int | None = None,
) -> dict:
    """Tasdiqlangan previewni bazaga yozish (eski slotlarni almashtiradi)."""
    if preview.errors:
        raise ValidationAppError("Faylda xatolar bor, import qilinmaydi")
    if not preview.rows:
        raise ValidationAppError("Import qilish uchun qatorlar topilmadi")

    class_names = sorted({row["class_name"] for row in preview.rows})
    class_ids: dict[str, int] = {}
    for name in class_names:
        item = await class_repo.get_by_name(session, name)
        if item is None:
            raise ValidationAppError(f"{name} sinfi bazada yo'q — avval uni yarating")
        class_ids[name] = item.id

    affected: dict[int, set[int]] = {}
    for row in preview.rows:
        affected.setdefault(class_ids[row["class_name"]], set()).add(row["day_of_week"])

    deleted = 0
    for class_id, days in affected.items():
        deleted += await slot_repo.delete_slots(session, class_ids={class_id}, days=days)

    added = 0
    for row in preview.rows:
        start = time.fromisoformat(row["start_time"]) if row["start_time"] else None
        end = time.fromisoformat(row["end_time"]) if row["end_time"] else None
        await slot_repo.add_slot(
            session,
            class_id=class_ids[row["class_name"]],
            day_of_week=row["day_of_week"],
            period=row["period"],
            subject_name=row["subject"],
            teacher_name=row["teacher"],
            room=row["room"],
            start_time=start,
            end_time=end,
        )
        added += 1

    stats = {**preview.stats, "deleted": deleted, "added": added}
    from ..core.timeutils import utcnow

    if history_id is not None:
        history = await misc_repo.get_import_history(session, history_id)
        if history is None:
            raise ValidationAppError("Import tarixi topilmadi")
        history.status = "committed"
        history.stats = stats
        history.committed_at = utcnow()
    else:
        await misc_repo.create_import_history(
            session,
            admin_id=admin_id,
            mode=preview.mode,
            file_name=file_name,
            stats=stats,
            payload={"rows": preview.rows, "classes": preview.classes},
        )
    await session.flush()
    return stats
