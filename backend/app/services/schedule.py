"""Dars jadvali servisi — bot va Mini App uchun yagona manba."""

from __future__ import annotations

import logging
import unicodedata
from collections.abc import Sequence
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from ..core.config import get_settings
from ..core.errors import NotFoundAppError
from ..core.text import esc
from ..core.timeutils import day_name, day_of_week, local_today, next_school_day
from ..repositories import classes as class_repo
from ..repositories import schedules as repo
from ..schemas.schedule import BellDTO, DayScheduleDTO, LessonDTO, NextLessonDTO, WeekScheduleDTO

log = logging.getLogger(__name__)


def _display_width(value: str) -> int:
    """Monospace qator uzunligi (keng belgilar 2 ustun egallaydi)."""
    return sum(2 if unicodedata.east_asian_width(char) in {"W", "F"} else 1 for char in value)


def _shorten(value: object, width: int) -> str:
    text = "" if value is None else str(value)
    limit = max(1, width)
    if _display_width(text) <= limit:
        return text
    result = ""
    for char in text:
        if _display_width(result + char) > limit - 1:
            break
        result += char
    return result + "…"


def _cell(value: object, width: int) -> str:
    text = _shorten(value, width)
    return esc(text) + " " * max(0, width - _display_width(text))


def _table(headers: Sequence[str], rows: Sequence[Sequence[object]]) -> list[str]:
    """Telegramning <pre> bloki uchun tekislangan jadval chizadi."""
    widths = [
        max([_display_width(header)] + [_display_width(str(row[index] or "")) for row in rows])
        for index, header in enumerate(headers)
    ]
    top = "┌" + "┬".join("─" * (width + 2) for width in widths) + "┐"
    middle = "├" + "┼".join("─" * (width + 2) for width in widths) + "┤"
    bottom = "└" + "┴".join("─" * (width + 2) for width in widths) + "┘"

    def render(cells: Sequence[object]) -> str:
        return "│ " + " │ ".join(_cell(value, width) for value, width in zip(cells, widths)) + " │"

    return [top, render(headers), middle, *(render(row) for row in rows), bottom]


class ScheduleService:
    @staticmethod
    async def bells(session: AsyncSession) -> dict[int, BellDTO]:
        return {
            item.period: BellDTO(
                period=item.period,
                start_time=item.start_time,
                end_time=item.end_time,
                break_after_minutes=item.break_after_minutes,
            )
            for item in await repo.list_bells(session)
            if item.is_active
        }

    @staticmethod
    async def day(session: AsyncSession, class_name: str, target: date) -> DayScheduleDTO:
        school_class = await class_repo.get_by_name(session, class_name)
        if school_class is None:
            raise NotFoundAppError(f"{class_name} sinfi topilmadi")
        bells = await ScheduleService.bells(session)
        slots = await repo.list_slots(
            session, class_id=school_class.id, day_of_week=day_of_week(target)
        )
        lessons: list[LessonDTO] = []
        for slot in slots:
            bell = bells.get(slot.period)
            start = slot.start_time or (bell.start_time if bell else time(0, 0))
            end = slot.end_time or (bell.end_time if bell else time(0, 0))
            lessons.append(
                LessonDTO(
                    period=slot.period,
                    subject=slot.subject_name,
                    teacher=slot.teacher_name,
                    room=slot.room,
                    start_time=start,
                    end_time=end,
                )
            )
        lessons.sort(key=lambda item: item.period)
        return DayScheduleDTO(
            class_name=school_class.name,
            date=target,
            day_name=day_name(target),
            lessons=lessons,
        )

    @staticmethod
    async def today(session: AsyncSession, class_name: str, tz_name: str = "Asia/Tashkent") -> DayScheduleDTO:
        return await ScheduleService.day(session, class_name, local_today(tz_name))

    @staticmethod
    async def tomorrow(session: AsyncSession, class_name: str, tz_name: str = "Asia/Tashkent") -> DayScheduleDTO:
        return await ScheduleService.day(session, class_name, next_school_day(local_today(tz_name)))

    @staticmethod
    async def week(session: AsyncSession, class_name: str, tz_name: str = "Asia/Tashkent") -> WeekScheduleDTO:
        today = local_today(tz_name)
        monday = today - timedelta(days=today.weekday())
        days = [await ScheduleService.day(session, class_name, monday + timedelta(days=i)) for i in range(6)]
        return WeekScheduleDTO(class_name=class_name.upper(), days=days)

    @staticmethod
    async def next_lesson(
        session: AsyncSession, class_name: str, tz_name: str = "Asia/Tashkent"
    ) -> NextLessonDTO:
        zone = ZoneInfo(tz_name)
        now = datetime.now(zone)
        current = now.date()
        for _ in range(21):
            if day_of_week(current) > 6:
                current = next_school_day(current)
                continue
            schedule = await ScheduleService.day(session, class_name, current)
            candidates = schedule.lessons
            if current == now.date():
                candidates = [item for item in candidates if datetime.combine(current, item.start_time, zone) > now]
            if candidates:
                lesson = candidates[0]
                starts = datetime.combine(current, lesson.start_time, zone)
                return NextLessonDTO(
                    class_name=schedule.class_name,
                    date=current,
                    lesson=lesson,
                    seconds_until=max(0, int((starts - now).total_seconds())),
                )
            current = next_school_day(current)
        raise NotFoundAppError("Bu sinf uchun jadvalda dars topilmadi")

    @staticmethod
    def format_day(schedule: DayScheduleDTO, *, title: str = "BUGUNGI DARSLAR", show_details: bool = True) -> str:
        school = (get_settings().school_name or "Maktab").strip()
        lessons = schedule.lessons
        subject_width = min(20, max([6, *(_display_width(item.subject) for item in lessons)]))
        teacher_width = min(18, max([6, *(_display_width(item.teacher) for item in lessons if item.teacher)]))
        room_width = min(8, max([4, *(_display_width(item.room) for item in lessons if item.room)]))

        headers = ["№", "Vaqt", "Fan"]
        rows: list[list[object]] = []
        for index, item in enumerate(lessons, start=1):
            row: list[object] = [
                index,
                item.start_time.strftime("%H:%M"),
                _shorten(item.subject, subject_width),
            ]
            if show_details:
                row.append(_shorten(item.teacher or "—", teacher_width))
            row.append(_shorten(item.room or "—", room_width))
            rows.append(row)

        if not rows:
            empty_row: list[object] = ["—", "—", "Darslar kiritilmagan"]
            if show_details:
                empty_row.append("—")
            empty_row.append("—")
            rows.append(empty_row)

        if show_details:
            headers.append("O'qituvchi")
        headers.append("Xona")

        table = _table(headers, rows)
        return "\n".join(
            [
                f"📅 <b>{esc(title)} — {esc(schedule.class_name)}</b>",
                f"🏫 {esc(school)} · {schedule.date.strftime('%d.%m.%Y')} · {esc(schedule.day_name)}",
                "",
                "<pre>",
                *table,
                "</pre>",
            ]
        )

    @staticmethod
    def format_week(schedule: WeekScheduleDTO) -> str:
        school = (get_settings().school_name or "Maktab").strip()
        rows: list[list[object]] = []
        for day in schedule.days:
            first = day.lessons[0] if day.lessons else None
            preview = (
                f"{first.start_time.strftime('%H:%M')} {first.subject}" if first else "—"
            )
            rows.append([day.day_name, len(day.lessons), _shorten(preview, 22)])

        table = _table(("Kun", "Dars", "Birinchi dars"), rows)
        return "\n".join(
            [
                f"🗓 <b>HAFTALIK JADVAL — {esc(schedule.class_name)}</b>",
                f"🏫 {esc(school)}",
                "",
                "<pre>",
                *table,
                "</pre>",
                "",
                "Kunni tanlang 👇",
            ]
        )

    @staticmethod
    def format_next(item: NextLessonDTO) -> str:
        lesson = item.lesson
        minutes = max(1, item.seconds_until // 60)
        text = (
            f"⏰ <b>KEYINGI DARS — {esc(item.class_name)}</b>\n"
            f"🏫 {esc((get_settings().school_name or 'Maktab').strip())}\n\n"
            f"📚 {esc(lesson.subject)}\n"
            f"🕐 {lesson.start_time.strftime('%H:%M')} – {lesson.end_time.strftime('%H:%M')}\n"
            f"📆 {item.date.strftime('%d.%m.%Y')} · {esc(day_name(item.date))}\n"
            f"⏳ {minutes} daqiqa qoldi"
        )
        if lesson.teacher:
            text += f"\n👤 {esc(lesson.teacher)}"
        if lesson.room:
            text += f"\n🚪 {esc(lesson.room)}"
        return text
