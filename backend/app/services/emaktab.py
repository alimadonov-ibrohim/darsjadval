"""eMaktab integratsiyasi uchun xavfsiz bo'sh joy (disabled provider).

Hozircha rasmiy API hujjatlari tasdiqlanmagan. Shu sabab:
  * hech qanday tashqi API chaqiruvi yo'q;
  * soxta/demo bahalar qaytarilmaydi;
  * faqat bo'sh empty-state va ulanish holati ko'rsatiladi.
Kelajakda integrations/emaktab/official.py yaratilib, shu interfeys amalga oshiriladi.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.errors import AppError
from ..db.models import EmaktabConnection, Student


class EmaktabService:
    @staticmethod
    async def _student_id(session: AsyncSession, user_id: int) -> int | None:
        return await session.scalar(select(Student.id).where(Student.user_id == user_id))

    @staticmethod
    async def is_connected(session: AsyncSession, user_id: int) -> bool:
        student_id = await EmaktabService._student_id(session, user_id)
        if student_id is None:
            return False
        status = await session.scalar(
            select(EmaktabConnection.status).where(EmaktabConnection.student_id == student_id)
        )
        return status == "connected"

    @staticmethod
    async def status(session: AsyncSession, user_id: int) -> dict:
        connected = await EmaktabService.is_connected(session, user_id)
        return {
            "connected": connected,
            "enabled": False,
            "message": "Rasmiy eMaktab API ulanishi hozircha mavjud emas",
        }

    @staticmethod
    async def grades(session: AsyncSession, user_id: int) -> dict:
        return {
            **await EmaktabService.status(session, user_id),
            "items": [],
            "average": None,
        }

    @staticmethod
    async def homework(session: AsyncSession, user_id: int) -> dict:
        return {**await EmaktabService.status(session, user_id), "items": []}

    @staticmethod
    async def attendance(session: AsyncSession, user_id: int) -> dict:
        return {**await EmaktabService.status(session, user_id), "items": [], "stats": None}

    @staticmethod
    async def connect(*args, **kwargs) -> None:
        raise AppError(
            "eMaktab rasmiy API hujjatlari tasdiqlanmaguncha hisob ulash o'chirilgan",
            code="EMAKTAB_NOT_CONFIGURED",
            status_code=501,
        )
