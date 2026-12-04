"""Strukturaviy boshlang'ich ma'lumotlar (demo bahalar yo'q)."""

from __future__ import annotations

import logging
from datetime import time

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.constants import GRADES, letters_for_grade, normalize_class_name
from .models import BellSchedule, School, SchoolClass

log = logging.getLogger(__name__)

DEFAULT_BELLS: tuple[tuple[int, time, time, int], ...] = (
    (1, time(8, 0), time(8, 45), 10),
    (2, time(8, 55), time(9, 40), 10),
    (3, time(9, 50), time(10, 35), 15),
    (4, time(10, 50), time(11, 35), 10),
    (5, time(11, 45), time(12, 30), 10),
    (6, time(12, 40), time(13, 25), 0),
)


async def ensure_default_school(session: AsyncSession) -> School:
    school = (await session.scalars(select(School).where(School.name == "20-maktab").limit(1))).first()
    if school is not None:
        return school
    school = School(name="20-maktab", is_active=True)
    session.add(school)
    await session.flush()
    return school


async def ensure_all_numbered_schools(session: AsyncSession, count: int = 25) -> None:
    existing = set((await session.scalars(select(School.name))).all())
    for i in range(1, count + 1):
        name = f"{i}-maktab"
        if name in existing:
            continue
        session.add(School(name=name, is_active=True))
    await session.flush()


async def seed_classes(session: AsyncSession, school: School | None = None) -> int:
    if school is None:
        school = await ensure_default_school(session)
    existing = set((await session.scalars(select(SchoolClass.name).where(SchoolClass.school_id == school.id))).all())
    created = 0
    for grade in GRADES:
        for letter in letters_for_grade(grade):
            name = normalize_class_name(grade, letter)
            if name in existing:
                continue
            session.add(SchoolClass(school_id=school.id, grade=grade, letter=letter, name=name, is_active=True))
            created += 1
    if created:
        await session.flush()
        log.info("Yaratilgan sinflar: %d", created)
    return created


async def seed_bells(session: AsyncSession) -> int:
    existing = set((await session.scalars(select(BellSchedule.period))).all())
    created = 0
    for period, start, end, pause in DEFAULT_BELLS:
        if period in existing:
            continue
        session.add(
            BellSchedule(
                period=period,
                start_time=start,
                end_time=end,
                break_after_minutes=pause,
                is_active=True,
            )
        )
        created += 1
    if created:
        await session.flush()
        log.info("Yaratilgan qo'ng'iroqlar: %d", created)
    return created


async def seed_all(session: AsyncSession) -> None:
    await ensure_all_numbered_schools(session, 25)
    school = await ensure_default_school(session)
    await seed_classes(session, school)
    await seed_bells(session)
    await session.commit()
