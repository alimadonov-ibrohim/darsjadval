"""Jadval slotlari, qo'ng'iroqlar, fan va o'qituvchilar."""

from __future__ import annotations

from datetime import time

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db.models import BellSchedule, ScheduleSlot, Subject, Teacher


async def list_bells(session: AsyncSession) -> list[BellSchedule]:
    return list((await session.scalars(select(BellSchedule).order_by(BellSchedule.period))).all())


async def replace_bells(session: AsyncSession, values: list[dict]) -> int:
    await session.execute(delete(BellSchedule))
    for item in values:
        session.add(
            BellSchedule(
                period=int(item["period"]),
                start_time=item["start_time"],
                end_time=item["end_time"],
                break_after_minutes=int(item.get("break_after_minutes", 0)),
                is_active=bool(item.get("is_active", True)),
            )
        )
    await session.flush()
    return len(values)


async def get_or_create_subject(session: AsyncSession, name: str) -> Subject:
    name = name.strip()
    item = await session.scalar(select(Subject).where(Subject.name == name))
    if item is None:
        item = Subject(name=name)
        session.add(item)
        await session.flush()
    return item


async def get_or_create_teacher(session: AsyncSession, name: str) -> Teacher | None:
    name = name.strip()
    if not name:
        return None
    item = await session.scalar(select(Teacher).where(Teacher.full_name == name))
    if item is None:
        item = Teacher(full_name=name)
        session.add(item)
        await session.flush()
    return item


async def list_slots(
    session: AsyncSession, *, class_id: int, day_of_week: int | None = None
) -> list[ScheduleSlot]:
    query = select(ScheduleSlot).where(ScheduleSlot.class_id == class_id)
    if day_of_week is not None:
        query = query.where(ScheduleSlot.day_of_week == day_of_week)
    query = query.order_by(ScheduleSlot.day_of_week, ScheduleSlot.period)
    return list((await session.scalars(query)).all())


async def delete_slots(
    session: AsyncSession, *, class_ids: set[int] | None = None, days: set[int] | None = None
) -> int:
    query = delete(ScheduleSlot)
    if class_ids:
        query = query.where(ScheduleSlot.class_id.in_(class_ids))
    if days:
        query = query.where(ScheduleSlot.day_of_week.in_(days))
    result = await session.execute(query)
    await session.flush()
    return int(result.rowcount or 0)


async def add_slot(
    session: AsyncSession,
    *,
    class_id: int,
    day_of_week: int,
    period: int,
    subject_name: str,
    teacher_name: str = "",
    room: str = "",
    start_time: time | None = None,
    end_time: time | None = None,
) -> ScheduleSlot:
    subject = await get_or_create_subject(session, subject_name)
    teacher = await get_or_create_teacher(session, teacher_name)
    slot = ScheduleSlot(
        class_id=class_id,
        day_of_week=day_of_week,
        period=period,
        subject_id=subject.id,
        subject_name=subject.name,
        teacher_id=teacher.id if teacher else None,
        teacher_name=teacher.full_name if teacher else "",
        room=room,
        start_time=start_time,
        end_time=end_time,
    )
    session.add(slot)
    await session.flush()
    return slot


async def get_slot(session: AsyncSession, slot_id: int) -> ScheduleSlot | None:
    return await session.get(ScheduleSlot, slot_id)
