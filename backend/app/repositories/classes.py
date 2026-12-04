"""Sinf jadvallari bilan ishlash."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.constants import normalize_class_name
from ..db.models import SchoolClass


async def list_all(session: AsyncSession, school_id: int | None = None) -> list[SchoolClass]:
    q = select(SchoolClass).order_by(SchoolClass.grade, SchoolClass.letter)
    if school_id is not None:
        q = q.where(SchoolClass.school_id == school_id)
    result = await session.scalars(q)
    return list(result.all())


async def list_active(session: AsyncSession, school_id: int | None = None) -> list[SchoolClass]:
    q = (
        select(SchoolClass)
        .where(SchoolClass.is_active.is_(True))
        .order_by(SchoolClass.grade, SchoolClass.letter)
    )
    if school_id is not None:
        q = q.where(SchoolClass.school_id == school_id)
    result = await session.scalars(q)
    return list(result.all())


async def get_by_name(session: AsyncSession, name: str, school_id: int | None = None) -> SchoolClass | None:
    normalized = "".join(str(name).upper().split())
    q = select(SchoolClass).where(SchoolClass.name == normalized)
    if school_id is not None:
        q = q.where(SchoolClass.school_id == school_id)
    return await session.scalar(q)


async def get_by_id(session: AsyncSession, class_id: int) -> SchoolClass | None:
    return await session.get(SchoolClass, class_id)


async def create(
    session: AsyncSession, grade: int, letter: str, *, is_active: bool = True, school_id: int | None = None
) -> SchoolClass:
    name = normalize_class_name(grade, letter)
    existing = await get_by_name(session, name, school_id=school_id)
    if existing:
        return existing
    if school_id is None:
        from .misc import get_or_create_default_school  # local import to avoid cycle

        school_id = (await get_or_create_default_school(session)).id
    item = SchoolClass(
        school_id=school_id, grade=int(grade), letter=letter.upper(), name=name, is_active=is_active
    )
    session.add(item)
    await session.flush()
    return item


async def set_active(session: AsyncSession, class_id: int, active: bool) -> SchoolClass | None:
    item = await get_by_id(session, class_id)
    if item is None:
        return None
    item.is_active = active
    await session.flush()
    return item
