"""2-bosqich: ro'yxatdan o'tish, sinflar, jadval, import/eksport."""

from __future__ import annotations

import io
from datetime import date, time

from openpyxl import load_workbook
from sqlalchemy import select

from backend.app.core.errors import ValidationAppError
from backend.app.core.security import TelegramUser
from backend.app.db.models import SchoolClass, ScheduleSlot
from backend.app.services import exports, imports
from backend.app.services.announcements import AnnouncementService
from backend.app.services.classes import ClassService
from backend.app.services.schedule import ScheduleService
from backend.app.services.users import UserService


async def test_registration_only_active_classes(session) -> None:
    classes = await ClassService.registration_map(session)
    assert 7 in classes and "A" in classes[7]
    item = await session.scalar(select(SchoolClass).where(SchoolClass.name == "7-C"))
    await ClassService.toggle(session, item.id, False)
    classes = await ClassService.registration_map(session)
    assert "C" not in classes[7]

    user = await UserService.register(
        session,
        telegram_id=1001,
        first_name="Ali",
        last_name="Valiyev",
        class_name="7-A",
    )
    assert user.class_name == "7-A"
    assert user.full_name == "Ali Valiyev"

    try:
        await UserService.register(
            session,
            telegram_id=1002,
            first_name="Vali",
            last_name="Karimov",
            class_name="7-C",
        )
    except ValidationAppError:
        pass
    else:
        raise AssertionError("Faol bo'lmagan sinf qabul qilinmasligi kerak")


async def test_from_telegram_requires_registration(session) -> None:
    from backend.app.core.errors import RegistrationRequired

    try:
        await UserService.from_telegram(session, TelegramUser(id=999, first_name="No"))
    except RegistrationRequired:
        pass
    else:
        raise AssertionError("Ro'yxatdan o'tmagan foydalanuvchi rad etilishi kerak")


def xlsx_bytes(rows: list[list]) -> bytes:
    from openpyxl import Workbook

    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["Sinf", "Kun", "Dars", "Fan", "Boshlanish", "Tugash", "O'qituvchi", "Xona"])
    for row in rows:
        sheet.append(row)
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()


async def test_excel_preview_and_commit(session) -> None:
    data = xlsx_bytes(
        [
            ["7-A", "Dushanba", 1, "Matematika", "08:00", "08:45", "Aliyev", "12"],
            ["7-A", "Dushanba", 2, "Ingliz tili", "08:55", "09:40", "Karimova", "15"],
            ["7-B", "Seshanba", 1, "Fizika", "08:00", "08:45", "Hasanov", "10"],
            ["8-A", "Juma", 1, "Tarix", "08:00", "08:45", "Valiyev", "8"],
            ["7-A", "Dushanba", 1, "Matematika", "09:00", "09:45", "Aliyev", "12"],  # dublikat
        ]
    )
    preview = imports.parse_excel(data, "jadval.xlsx")
    assert not preview.errors, preview.errors
    assert len(preview.rows) == 4, preview.rows
    assert len(preview.warnings) == 1
    assert preview.classes == ["7-A", "7-B", "8-A"]
    assert preview.stats["rows"] == 4

    stats = await imports.commit_import(session, preview, admin_id=1, file_name="jadval.xlsx")
    assert stats["added"] == 4
    slots = await session.scalars(select(ScheduleSlot))
    assert len(slots.all()) == 4

    monday = date(2026, 11, 23)  # Dushanba
    day = await ScheduleService.day(session, "7-A", monday)
    assert len(day.lessons) == 2
    assert day.lessons[0].subject == "Matematika"
    assert day.lessons[0].start_time == time(9, 0)  # oxirgi dublikat qabul qilindi

    week = await ScheduleService.week(session, "7-A")
    assert len(week.days) == 6
    assert sum(len(item.lessons) for item in week.days) == 2

    other = await ScheduleService.day(session, "7-B", date(2026, 11, 24))
    assert [item.subject for item in other.lessons] == ["Fizika"]


async def test_text_import_and_export(session) -> None:
    preview = imports.parse_text(
        """Sinf: 9-A

Dushanba:
1. Matematika — 08:00 (Karimova, 12)
2. Ingliz tili — 08:55

Seshanba:
1. Biologiya — 08:00
"""
    )
    assert not preview.errors, preview.errors
    assert len(preview.rows) == 3
    assert preview.rows[0]["teacher"] == "Karimova"
    assert preview.rows[0]["room"] == "12"
    await imports.commit_import(session, preview, admin_id=1)

    bells = {bell.period: ("08:00", "08:45") for bell in (await ScheduleService.bells(session)).values()}
    data = await exports.export_class(session, "9-A", bells)
    workbook = load_workbook(io.BytesIO(data))
    sheet = workbook.active
    assert [cell.value for cell in sheet[1]] == list(exports.HEADERS)
    assert sheet.max_row == 4


async def test_formula_injection_escaped() -> None:
    data = exports.build_workbook(
        [
            {
                "class_name": "7-A",
                "day_name": "Dushanba",
                "period": 1,
                "subject": "=CMD('cmd')",
                "start_time": "08:00",
                "end_time": "08:45",
                "teacher": "",
                "room": "",
            }
        ]
    )
    workbook = load_workbook(io.BytesIO(data))
    assert workbook.active.cell(row=2, column=4).value.startswith("'")


async def test_announcements_class_filter(session) -> None:
    await AnnouncementService.create(session, text="Umumiy", author_id=1)
    target = await session.scalar(select(SchoolClass).where(SchoolClass.name == "7-A"))
    await AnnouncementService.create(session, text="Faqat 7-A", author_id=1, target_class_name="7-A")
    general = await AnnouncementService.for_user(session, class_id=target.id)
    assert len(general) == 2
    other = await session.scalar(select(SchoolClass).where(SchoolClass.name == "8-A"))
    other_items = await AnnouncementService.for_user(session, class_id=other.id)
    assert len(other_items) == 1
