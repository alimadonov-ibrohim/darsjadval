"""Jadvalni Excel formatida eksport qilish."""

from __future__ import annotations

import io

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.constants import DAYS_UZ
from ..core.text import prevent_formula
from ..db.models import ScheduleSlot
from ..repositories import classes as class_repo

HEADERS = ("Sinf", "Kun", "Dars", "Fan", "Boshlanish", "Tugash", "O'qituvchi", "Xona")


def _style(sheet) -> None:
    for index, header in enumerate(HEADERS, start=1):
        cell = sheet.cell(row=1, column=index, value=header)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F4E79")
        cell.alignment = Alignment(horizontal="center")
        sheet.column_dimensions[get_column_letter(index)].width = 16 if index not in (4, 7) else 24
    sheet.freeze_panes = "A2"


def _write_row(sheet, row_index: int, values: tuple) -> None:
    for column, value in enumerate(values, start=1):
        safe = prevent_formula(str(value)) if isinstance(value, str) else value
        sheet.cell(row=row_index, column=column, value=safe)


def build_workbook(rows: list[dict]) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Jadval"
    _style(sheet)
    for index, row in enumerate(rows, start=2):
        _write_row(
            sheet,
            index,
            (
                row["class_name"],
                row["day_name"],
                row["period"],
                row["subject"],
                row["start_time"],
                row["end_time"],
                row["teacher"],
                row["room"],
            ),
        )
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()


def sample_workbook() -> bytes:
    return build_workbook(
        [
            {
                "class_name": "7-A",
                "day_name": DAYS_UZ[1],
                "period": 1,
                "subject": "Matematika",
                "start_time": "08:00",
                "end_time": "08:45",
                "teacher": "Aliyev",
                "room": "12",
            },
            {
                "class_name": "7-A",
                "day_name": DAYS_UZ[1],
                "period": 2,
                "subject": "Ingliz tili",
                "start_time": "08:55",
                "end_time": "09:40",
                "teacher": "Karimova",
                "room": "15",
            },
        ]
    )


def _slot_rows(slots: list[tuple[ScheduleSlot, str]], bells: dict[int, tuple[str, str]]) -> list[dict]:
    rows: list[dict] = []
    for slot, class_name in slots:
        start, end = bells.get(slot.period, ("", ""))
        rows.append(
            {
                "class_name": class_name,
                "day_name": DAYS_UZ.get(slot.day_of_week, ""),
                "period": slot.period,
                "subject": slot.subject_name,
                "teacher": slot.teacher_name,
                "room": slot.room,
                "start_time": slot.start_time.strftime("%H:%M") if slot.start_time else start,
                "end_time": slot.end_time.strftime("%H:%M") if slot.end_time else end,
            }
        )
    rows.sort(key=lambda item: (item["class_name"], item["day_name"], item["period"]))
    return rows


async def _slots(
    session: AsyncSession, *, class_name: str | None = None, day_of_week: int | None = None
) -> list[tuple[ScheduleSlot, str]]:
    query = select(ScheduleSlot)
    if class_name:
        class_item = await class_repo.get_by_name(session, class_name)
        if class_item is None:
            return []
        query = query.where(ScheduleSlot.class_id == class_item.id)
    if day_of_week is not None:
        query = query.where(ScheduleSlot.day_of_week == day_of_week)
    slots = list((await session.scalars(query.order_by(ScheduleSlot.class_id, ScheduleSlot.day_of_week, ScheduleSlot.period))).all())
    names = {item.id: item.name for item in await class_repo.list_all(session)}
    return [(slot, names.get(slot.class_id, "")) for slot in slots]


async def export_all(session: AsyncSession, bells: dict[int, tuple[str, str]]) -> bytes:
    return build_workbook(_slot_rows(await _slots(session), bells))


async def export_class(session: AsyncSession, class_name: str, bells: dict[int, tuple[str, str]]) -> bytes:
    return build_workbook(_slot_rows(await _slots(session, class_name=class_name), bells))


async def export_day(
    session: AsyncSession, class_name: str, day_of_week: int, bells: dict[int, tuple[str, str]]
) -> bytes:
    return build_workbook(_slot_rows(await _slots(session, class_name=class_name, day_of_week=day_of_week), bells))
