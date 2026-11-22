"""Eski .xls (BIFF8) formatini ham import qilish."""

from __future__ import annotations

import io
from datetime import datetime

import xlwt
from sqlalchemy import select

from backend.app.db.models import ScheduleSlot
from backend.app.services.imports import commit_import, parse_excel


def make_xls() -> bytes:
    book = xlwt.Workbook()
    sheet = book.add_sheet("7-A")
    headers = ("Sinf", "Kun", "Dars", "Fan", "Boshlanish", "Tugash", "O'qituvchi", "Xona")
    for column, value in enumerate(headers):
        sheet.write(0, column, value)
    rows = (
        ("7-A", "Dushanba", 1, "Matematika", "08:00", "08:45", "Aliyev", "12"),
        ("7-A", "Seshanba", 2, "Fizika", "09:00", "09:45", "Karimova", "8"),
    )
    for row_index, row in enumerate(rows, start=1):
        for column, value in enumerate(row):
            sheet.write(row_index, column, value)
    output = io.BytesIO()
    book.save(output)
    return output.getvalue()


async def test_xls_preview_and_commit(session) -> None:
    data = make_xls()
    assert data[:4] == b"\xd0\xcf\x11\xe0"  # haqiqiy OLE2/BIFF formati

    preview = parse_excel(data, "jadval.xls", mode="all")
    assert not preview.errors, preview.errors
    assert preview.stats["rows"] == 2
    assert preview.classes == ["7-A"]

    stats = await commit_import(session, preview, admin_id=7205040556, file_name="jadval.xls")
    assert stats["added"] == 2
    slots = (await session.scalars(select(ScheduleSlot))).all()
    assert {slot.subject_name for slot in slots} == {"Matematika", "Fizika"}


def test_unsupported_extension_rejected() -> None:
    preview = parse_excel(b"data", "jadval.pdf")
    assert preview.errors and "Faqat" in preview.errors[0].message
