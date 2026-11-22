"""Dars jadvali servisi — bot va Mini App uchun yagona manba."""

from __future__ import annotations

import logging
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from ..core.errors import NotFoundAppError
from ..core.text import esc
from ..core.timeutils import day_name, day_of_week, local_today, next_school_day
from ..repositories import classes as class_repo
from ..repositories import schedules as repo
from ..schemas.schedule import BellDTO, DayScheduleDTO, LessonDTO, NextLessonDTO, WeekScheduleDTO

log = logging.getLogger(__name__)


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
        lines = [f"📅 <b>{esc(title)} — {esc(schedule.class_name)}</b>", ""]
        if not schedule.lessons:
            lines.append("Bu kunga darslar kiritilmagan.")
        for index, lesson in enumerate(schedule.lessons, start=1):
            lines.append(f"{index}. {esc(lesson.subject)} — {lesson.start_time.strftime('%H:%M')}")
            if show_details and (lesson.teacher or lesson.room):
                details = []
                if lesson.teacher:
                    details.append(f"👤 {esc(lesson.teacher)}")
                if lesson.room:
                    details.append(f"🚪 {esc(lesson.room)}")
                lines.append(f"   {'  '.join(details)}")
        lines.extend(["", f"📆 {schedule.date.strftime('%d.%m.%Y')} · {esc(schedule.day_name)}"])
        return "\n".join(lines)

    @staticmethod
    def format_next(item: NextLessonDTO) -> str:
        lesson = item.lesson
        minutes = max(1, item.seconds_until // 60)
        text = (
            f"⏰ <b>KEYINGI DARS — {esc(item.class_name)}</b>\n\n"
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
