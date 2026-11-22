"""Maktab eksportidagi matritsa formati: kunlar ustun, fan kataklarda ko'p qatorli."""

from __future__ import annotations

import io

import xlwt

from backend.app.services.imports import parse_excel


def make_matrix_xls(*, class_name: str = "9-A") -> bytes:
    book = xlwt.Workbook()
    sheet = book.add_sheet("Calendar")
    sheet.write(0, 0, f"Sinf: {class_name}")
    sheet.write(1, 0, "2 chorak, 16 - 22 noyabr 2026")
    for column, value in enumerate(("", "", "Dush", "Sesh", "Chor", "Pay", "Jum", "Shan")):
        sheet.write(2, column, value)
    for column, value in enumerate(("", "", "16 noy", "17 noy", "18 noy", "19 noy", "20 noy", "21 noy")):
        sheet.write(3, column, value)
    for row, period in enumerate((1, 2), start=4):
        sheet.write(row, 1, float(period))
        for column in range(2, 8):
            sheet.write(
                row,
                column,
                f"Fan{column}\nO'qituvich {column}.A.\n08:00 - 08:45\nKabinet yo'q",
            )
    output = io.BytesIO()
    book.save(output)
    return output.getvalue()


def test_matrix_sheet_parsed() -> None:
    preview = parse_excel(make_matrix_xls(), "schedule.xls", mode="all")
    assert not preview.errors, preview.errors
    assert preview.stats["rows"] == 12
    assert preview.classes == ["9-A"]
    first = preview.rows[0]
    assert first == {
        "class_name": "9-A",
        "day_of_week": 1,
        "period": 1,
        "subject": "Fan2",
        "teacher": "O'qituvich 2.A.",
        "room": "",
        "start_time": "08:00",
        "end_time": "08:45",
    }


def test_matrix_sheet_respects_class_filter() -> None:
    preview = parse_excel(make_matrix_xls(), "schedule.xls", mode="class", target_class="9-A")
    assert not preview.errors, preview.errors
    assert len(preview.rows) == 12

    # Faylda "Sinf: 9-A" yozilgan — noto'g'ri sinf tanlansa ham fayldagi sinf ishlatiladi
    other = parse_excel(make_matrix_xls(), "schedule.xls", mode="class", target_class="8-B")
    assert not other.errors, other.errors
    assert len(other.rows) == 12
    assert {row["class_name"] for row in other.rows} == {"9-A"}
    assert any("ishlatildi" in warning.message for warning in other.warnings)


def test_matrix_sheet_respects_day_filter() -> None:
    preview = parse_excel(make_matrix_xls(), "schedule.xls", mode="day", target_day=1)
    assert not preview.errors, preview.errors
    assert len(preview.rows) == 2
    assert {row["day_of_week"] for row in preview.rows} == {1}


def test_short_day_aliases() -> None:
    from backend.app.core.constants import DAY_ALIASES

    assert DAY_ALIASES["dush"] == 1
    assert DAY_ALIASES["sesh"] == 2
    assert DAY_ALIASES["chor"] == 3
    assert DAY_ALIASES["pay"] == 4
    assert DAY_ALIASES["jum"] == 5
    assert DAY_ALIASES["shan"] == 6
