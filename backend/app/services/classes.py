"""Sinf va harflarni boshqarish."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from ..core.constants import GRADES, LETTERS, normalize_class_name
from ..core.errors import ValidationAppError
from ..repositories import classes as repo


class ClassService:
    @staticmethod
    async def registration_map(session: AsyncSession) -> dict[int, list[str]]:
        """Faqat faol sinflar: {7: ['A','B'], 8: ['A']}."""
        result: dict[int, list[str]] = {}
        for item in await repo.list_active(session):
            result.setdefault(item.grade, []).append(item.letter)
        for grade in result:
            result[grade].sort()
        return result

    @staticmethod
    async def active_names(session: AsyncSession) -> list[str]:
        return [item.name for item in await repo.list_active(session)]

    @staticmethod
    async def all_view(session: AsyncSession) -> list[dict]:
        return [
            {
                "id": item.id,
                "name": item.name,
                "grade": item.grade,
                "letter": item.letter,
                "is_active": item.is_active,
            }
            for item in await repo.list_all(session)
        ]

    @staticmethod
    def validate(grade: int, letters: list[str]) -> None:
        if grade not in GRADES:
            raise ValidationAppError(f"Sinf raqami 5..11 oralig'ida bo'lishi kerak: {grade}")
        if not letters:
            raise ValidationAppError("Kamida bitta sinf harfi tanlanishi kerak")
        for letter in letters:
            if letter.upper() not in LETTERS:
                raise ValidationAppError(f"Noto'g'ri sinf harfi: {letter}")

    @staticmethod
    async def ensure_letters(
        session: AsyncSession, grade: int, letters: list[str], *, is_active: bool = True
    ) -> list[str]:
        ClassService.validate(grade, letters)
        names: list[str] = []
        for letter in letters:
            item = await repo.create(session, grade, letter.upper(), is_active=is_active)
            names.append(normalize_class_name(grade, item.letter))
        return names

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
