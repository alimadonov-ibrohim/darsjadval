"""Calendar kabi yordamchi varaqlar importni buzmasligi kerak."""

from __future__ import annotations

import io

import xlwt

from backend.app.services.imports import parse_excel


def _book(*, with_calendar: bool, with_schedule: bool) -> bytes:
    book = xlwt.Workbook()
    if with_calendar:
        sheet = book.add_sheet("Calendar")
        for column, value in enumerate(("Sana", "Oy", "Hafta")):
            sheet.write(0, column, value)
        sheet.write(1, 0, "01.09")
    if with_schedule:
        sheet = book.add_sheet("7-A")
        headers = ("Sinf", "Kun", "Dars", "Fan", "Boshlanish", "Tugash", "O'qituvchi", "Xona")
        row = ("7-A", "Dushanba", 1, "Matematika", "08:00", "08:45", "Aliyev", "12")
        for column, value in enumerate(headers):
            sheet.write(0, column, value)
        for column, value in enumerate(row):
            sheet.write(1, column, value)
    output = io.BytesIO()
    book.save(output)
    return output.getvalue()


def test_calendar_only_gives_helpful_error() -> None:
    preview = parse_excel(_book(with_calendar=True, with_schedule=False), "schedule.xls")
    assert len(preview.errors) == 1
    message = preview.errors[0].message
    assert "Calendar" in message
    assert "Fan" in message and "Sinf" in message


def test_calendar_plus_schedule_imports_fine() -> None:
    preview = parse_excel(_book(with_calendar=True, with_schedule=True), "schedule.xls")
    assert not preview.errors, preview.errors
    assert len(preview.rows) == 1
    assert preview.rows[0]["subject"] == "Matematika"
