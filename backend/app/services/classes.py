"""Sinf va harflarni boshqarish."""

from __future__ import annotations

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.constants import GRADES, KNOWN_LETTERS, normalize_class_name, parse_class_name
from ..core.errors import ConflictAppError, NotFoundAppError, ValidationAppError
from ..db.models import (
    Announcement,
    ClassChangeRequest,
    Lesson,
    Notification,
    ScheduleSlot,
    Student,
    User,
)
from ..repositories import classes as repo


class ClassService:
    @staticmethod
    async def registration_map(session: AsyncSession, school_id: int | None = None) -> dict[int, list[str]]:
        """Faqat faol sinflar: {7: ['A','B'], 8: ['A']}."""
        if school_id is None:
            from ..repositories import misc as misc_repo

            school_id = (await misc_repo.get_or_create_default_school(session)).id
        result: dict[int, list[str]] = {}
        for item in await repo.list_active(session, school_id=school_id):
            result.setdefault(item.grade, []).append(item.letter)
        for grade in result:
            result[grade].sort()
        return result

    @staticmethod
    async def active_names(session: AsyncSession, school_id: int | None = None) -> list[str]:
        if school_id is None:
            from ..repositories import misc as misc_repo

            school_id = (await misc_repo.get_or_create_default_school(session)).id
        return [item.name for item in await repo.list_active(session, school_id=school_id)]

    @staticmethod
    async def all_view(session: AsyncSession, school_id: int | None = None) -> list[dict]:
        if school_id is None:
            from ..repositories import misc as misc_repo

            school_id = (await misc_repo.get_or_create_default_school(session)).id
        return [
            {
                "id": item.id,
                "name": item.name,
                "grade": item.grade,
                "letter": item.letter,
                "is_active": item.is_active,
            }
            for item in await repo.list_all(session, school_id=school_id)
        ]

    @staticmethod
    def validate(grade: int, letters: list[str]) -> None:
        if grade not in GRADES:
            raise ValidationAppError(f"Sinf raqami 5..11 oralig'ida bo'lishi kerak: {grade}")
        if not letters:
            raise ValidationAppError("Kamida bitta sinf harfi tanlanishi kerak")
        for letter in letters:
            if letter.upper() not in KNOWN_LETTERS:
                raise ValidationAppError(f"Noto'g'ri sinf harfi: {letter}")

    @staticmethod
    async def ensure_letters(
        session: AsyncSession, grade: int, letters: list[str], *, is_active: bool = True, school_id: int | None = None
    ) -> list[str]:
        ClassService.validate(grade, letters)
        names: list[str] = []
        for letter in letters:
            item = await repo.create(session, grade, letter.upper(), is_active=is_active, school_id=school_id)
            names.append(normalize_class_name(grade, item.letter))
        return names

    @staticmethod
    async def rename(session: AsyncSession, class_id: int, new_name: str) -> dict:
        """Sinf nomini/rafini o'zgartirib, foydalanuvchilarni ham yangilaydi."""
        parsed = parse_class_name(new_name)
        if parsed is None or parsed[0] not in GRADES:
            raise ValidationAppError("Sinf nomi noto'g'ri (masalan: 7-B)")
        grade, letter = parsed
        existing = await repo.get_by_name(session, normalize_class_name(grade, letter))
        if existing is not None and existing.id != class_id:
            raise ConflictAppError("Bunday sinf allaqachon mavjud")
        item = await repo.get_by_id(session, class_id)
        if item is None:
            raise NotFoundAppError("Sinf topilmadi")
        old_name = item.name
        item.grade = grade
        item.letter = letter
        item.name = normalize_class_name(grade, letter)
        await session.execute(
            update(User).where(User.class_id == class_id).values(class_name=item.name)
        )
        await session.flush()
        return {
            "id": item.id,
            "old_name": old_name,
            "name": item.name,
            "grade": item.grade,
            "letter": item.letter,
            "is_active": item.is_active,
        }

    @staticmethod
    async def delete_summary(session: AsyncSession, class_id: int) -> dict | None:
        """O'chirish oldidan bog'liq ma'lumotlar sonini ko'rsatadi."""
        item = await repo.get_by_id(session, class_id)
        if item is None:
            return None

        async def count(model, column) -> int:
            value = await session.scalar(
                select(func.count()).select_from(model).where(column == class_id)
            )
            return int(value or 0)

        return {
            "id": item.id,
            "name": item.name,
            "users": await count(User, User.class_id),
            "schedules": await count(ScheduleSlot, ScheduleSlot.class_id),
            "lessons": await count(Lesson, Lesson.class_id),
        }

    @staticmethod
    async def delete(session: AsyncSession, class_id: int) -> dict:
        """Sinfni o'chirib, barcha bog'lanishlarni xavfsiz tozalaydi."""
        summary = await ClassService.delete_summary(session, class_id)
        item = await repo.get_by_id(session, class_id)
        if summary is None or item is None:
            raise NotFoundAppError("Sinf topilmadi")

        # Foydalanuvchilar sinfsiz qoladi: eski nom ham o'chiriladi.
        await session.execute(
            update(User)
            .where(User.class_id == class_id)
            .values(class_id=None, class_name=None, class_grade=None, class_letter=None)
        )
        await session.execute(
            update(Student).where(Student.class_id == class_id).values(class_id=None)
        )
        await session.execute(
            update(Announcement)
            .where(Announcement.target_class_id == class_id)
            .values(target_class_id=None)
        )
        await session.execute(
            delete(ClassChangeRequest).where(
                or_(
                    ClassChangeRequest.from_class_id == class_id,
                    ClassChangeRequest.to_class_id == class_id,
                )
            )
        )
        lesson_ids = select(Lesson.id).where(Lesson.class_id == class_id)
        await session.execute(
            update(Notification).where(Notification.lesson_id.in_(lesson_ids)).values(lesson_id=None)
        )
        await session.execute(delete(Lesson).where(Lesson.class_id == class_id))
        await session.execute(delete(ScheduleSlot).where(ScheduleSlot.class_id == class_id))
        await session.delete(item)
        await session.flush()
        return summary

    @staticmethod
    async def toggle(session: AsyncSession, class_id: int, active: bool) -> dict | None:
        item = await repo.set_active(session, class_id, active)
        if item is None:
            return None
        return {
            "id": item.id,
            "name": item.name,
            "grade": item.grade,
            "letter": item.letter,
            "is_active": item.is_active,
        }
