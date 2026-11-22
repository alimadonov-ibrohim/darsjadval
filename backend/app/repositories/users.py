"""Foydalanuvchi va o'quvchi ma'lumotlari."""

from __future__ import annotations

from sqlalchemy import String, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db.models import SchoolClass, Student, User


async def get_by_telegram_id(session: AsyncSession, telegram_id: int) -> User | None:
    return await session.scalar(select(User).where(User.telegram_id == telegram_id))


async def get_by_id(session: AsyncSession, user_id: int) -> User | None:
    return await session.get(User, user_id)


async def create(
    session: AsyncSession,
    *,
    telegram_id: int,
    first_name: str,
    last_name: str,
    school_class: SchoolClass,
    username: str | None = None,
    is_admin: bool = False,
) -> User:
    user = User(
        telegram_id=telegram_id,
        first_name=first_name,
        last_name=last_name,
        username=username,
        class_id=school_class.id,
        class_grade=school_class.grade,
        class_letter=school_class.letter,
        class_name=school_class.name,
        is_admin=is_admin,
    )
    session.add(user)
    await session.flush()
    session.add(Student(user_id=user.id, class_id=school_class.id))
    await session.flush()
    return user


async def touch(session: AsyncSession, user: User, *, username: str | None = None) -> None:
    from ..core.timeutils import utcnow

    user.last_active_at = utcnow()
    if username is not None:
        user.username = username
    await session.flush()


async def set_class(session: AsyncSession, user: User, school_class: SchoolClass) -> User:
    user.class_id = school_class.id
    user.class_grade = school_class.grade
    user.class_letter = school_class.letter
    user.class_name = school_class.name
    student = await get_student(session, user.id)
    if student is None:
        session.add(Student(user_id=user.id, class_id=school_class.id))
    else:
        student.class_id = school_class.id
    await session.flush()
    return user


async def get_student(session: AsyncSession, user_id: int) -> Student | None:
    return await session.scalar(select(Student).where(Student.user_id == user_id))


async def list_users(
    session: AsyncSession,
    *,
    class_name: str | None = None,
    search: str | None = None,
    skip: int = 0,
    limit: int = 50,
) -> list[User]:
    query = select(User)
    if class_name:
        query = query.where(User.class_name == class_name.upper())
    if search:
        term = f"%{search.strip()}%"
        query = query.where(
            or_(
                User.first_name.ilike(term),
                User.last_name.ilike(term),
                User.username.ilike(term),
                func.cast(User.telegram_id, String).ilike(term),
            )
        )
    query = query.order_by(User.class_name, User.last_name, User.first_name).offset(skip).limit(limit)
    return list((await session.scalars(query)).all())


async def count_users(session: AsyncSession, *, class_name: str | None = None) -> int:
    query = select(func.count()).select_from(User)
    if class_name:
        query = query.where(User.class_name == class_name.upper())
    return int(await session.scalar(query) or 0)
