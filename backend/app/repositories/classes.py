"""Sinf jadvallari bilan ishlash."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.constants import normalize_class_name
from ..db.models import SchoolClass


async def list_all(session: AsyncSession) -> list[SchoolClass]:
    result = await session.scalars(select(SchoolClass).order_by(SchoolClass.grade, SchoolClass.letter))
    return list(result.all())


async def list_active(session: AsyncSession) -> list[SchoolClass]:
    result = await session.scalars(
        select(SchoolClass)
        .where(SchoolClass.is_active.is_(True))
        .order_by(SchoolClass.grade, SchoolClass.letter)
    )
    return list(result.all())


async def get_by_name(session: AsyncSession, name: str) -> SchoolClass | None:
    normalized = "".join(str(name).upper().split())
    return await session.scalar(select(SchoolClass).where(SchoolClass.name == normalized))


async def get_by_id(session: AsyncSession, class_id: int) -> SchoolClass | None:
    return await session.get(SchoolClass, class_id)


async def create(session: AsyncSession, grade: int, letter: str, *, is_active: bool = True) -> SchoolClass:
    name = normalize_class_name(grade, letter)
    existing = await get_by_name(session, name)
    if existing:
        return existing
    item = SchoolClass(grade=int(grade), letter=letter.upper(), name=name, is_active=is_active)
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
