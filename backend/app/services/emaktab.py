"""eMaktab ma'lumotlari (baholar, uy vazifa, davomat).

Rasmiy ochiq API mavjud emas. Shuning uchun servis bazadagi kesh jadvallaridan
o'qiydi: ular admin importi yoki kelajakdagi rasmiy integratsiya tomonidan
to'ldiriladi. Hech qanday demo/soxta ma'lumot qaytarilmaydi.
"""

from __future__ import annotations

from datetime import date

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.errors import AppError, NotFoundAppError, ValidationAppError
from ..db.models import (
    AttendanceCache,
    EmaktabConnection,
    GradeCache,
    HomeworkCache,
    Student,
)
from ..repositories import classes as class_repo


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
            "enabled": True,
            "message": "Ma'lumotlar maktab tomonidan yuklangan keshdan o'qiladi",
        }

    @staticmethod
    async def grades(session: AsyncSession, user_id: int) -> dict:
        student_id = await EmaktabService._student_id(session, user_id)
        items: list[dict] = []
        if student_id is not None:
            rows = (
                await session.scalars(
                    select(GradeCache)
                    .where(GradeCache.student_id == student_id)
                    .order_by(GradeCache.grade_date.desc(), GradeCache.id.desc())
                    .limit(30)
                )
            ).all()
            items = [
                {
                    "subject": row.subject_name,
                    "value": row.value,
                    "date": row.grade_date.isoformat() if row.grade_date else None,
                    "quarter": row.quarter,
                    "kind": row.kind,
                }
                for row in rows
            ]
        average = round(sum(item["value"] for item in items) / len(items), 2) if items else None
        return {**await EmaktabService.status(session, user_id), "items": items, "average": average}

    @staticmethod
    async def homework(session: AsyncSession, user_id: int) -> dict:
        student_id = await EmaktabService._student_id(session, user_id)
        items: list[dict] = []
        if student_id is not None:
            rows = (
                await session.scalars(
                    select(HomeworkCache)
                    .where(HomeworkCache.student_id == student_id)
                    .order_by(HomeworkCache.due_date.asc(), HomeworkCache.id.desc())
                    .limit(30)
                )
            ).all()
            items = [
                {
                    "subject": row.subject_name,
                    "title": row.title,
                    "description": row.description or "",
                    "due_date": row.due_date.isoformat() if row.due_date else None,
                    "status": row.status,
                }
                for row in rows
            ]
        return {**await EmaktabService.status(session, user_id), "items": items}

    @staticmethod
    async def attendance(session: AsyncSession, user_id: int) -> dict:
        student_id = await EmaktabService._student_id(session, user_id)
        items: list[dict] = []
        if student_id is not None:
            rows = (
                await session.scalars(
                    select(AttendanceCache)
                    .where(AttendanceCache.student_id == student_id)
                    .order_by(AttendanceCache.attendance_date.desc())
                    .limit(30)
                )
            ).all()
            items = [
                {
                    "subject": row.subject_name,
                    "date": row.attendance_date.isoformat(),
                    "status": row.status,
                }
                for row in rows
            ]
        present = sum(
            1 for item in items if item["status"].lower() in {"present", "keldi", "bor", "attended"}
        )
        stats = {
            "total": len(items),
            "present": present,
            "percent": round(present * 100 / len(items)) if items else None,
        }
        return {**await EmaktabService.status(session, user_id), "items": items, "stats": stats}

    @staticmethod
    async def import_homework(
        session: AsyncSession,
        *,
        class_name: str,
        subject: str,
        title: str,
        description: str = "",
        due_date: date | None = None,
    ) -> int:
        """Admin kiritgan uy vazifani sinfdagi barcha o'quvchilarga tarqatadi."""
        school_class = await class_repo.get_by_name(session, class_name)
        if school_class is None:
            raise NotFoundAppError("Sinf topilmadi")
        student_ids = [
            row[0]
            for row in (
                await session.execute(
                    select(Student.id).where(Student.class_id == school_class.id)
                )
            ).all()
        ]
        if not student_ids:
            return 0
        # Qayta yuklashda takroriy satrlar paydo bo'lmasin.
        await session.execute(
            delete(HomeworkCache).where(
                HomeworkCache.student_id.in_(student_ids),
                HomeworkCache.subject_name == subject,
                HomeworkCache.title == title,
                HomeworkCache.due_date.is_(None)
                if due_date is None
                else HomeworkCache.due_date == due_date,
            )
        )
        session.add_all(
            [
                HomeworkCache(
                    student_id=student_id,
                    subject_name=subject,
                    title=title,
                    description=description or None,
                    due_date=due_date,
                    status="pending",
                )
                for student_id in student_ids
            ]
        )
        await session.flush()
        return len(student_ids)

    @staticmethod
    async def import_grade(
        session: AsyncSession,
        *,
        class_name: str,
        subject: str,
        value: int,
        grade_date: date | None = None,
        quarter: int | None = None,
        kind: str = "current",
    ) -> int:
        """Bitta bahoni sinfdagi barcha o'quvchilarga qo'yadi (maktab jurnali asosida)."""
        if not 1 <= int(value) <= 5:
            raise ValidationAppError("Baho 1..5 oralig'ida bo'lishi kerak")
        if quarter is not None and quarter not in (1, 2, 3, 4):
            raise ValidationAppError("Chorak 1..4 bo'lishi kerak")
        school_class = await class_repo.get_by_name(session, class_name)
        if school_class is None:
            raise NotFoundAppError("Sinf topilmadi")
        student_ids = [
            row[0]
            for row in (
                await session.execute(
                    select(Student.id).where(Student.class_id == school_class.id)
                )
            ).all()
        ]
        if not student_ids:
            return 0
        await session.execute(
            delete(GradeCache).where(
                GradeCache.student_id.in_(student_ids),
                GradeCache.subject_name == subject,
                GradeCache.grade_date.is_(None)
                if grade_date is None
                else GradeCache.grade_date == grade_date,
                GradeCache.kind == kind,
            )
        )
        session.add_all(
            [
                GradeCache(
                    student_id=student_id,
                    subject_name=subject,
                    value=int(value),
                    grade_date=grade_date,
                    quarter=quarter,
                    kind=kind,
                )
                for student_id in student_ids
            ]
        )
        await session.flush()
        return len(student_ids)

    @staticmethod
    async def connect(*args, **kwargs) -> None:
        raise AppError(
            "eMaktab rasmiy API hujjatlari tasdiqlanmaguncha hisob ulash o'chirilgan",
            code="EMAKTAB_NOT_CONFIGURED",
            status_code=501,
        )
