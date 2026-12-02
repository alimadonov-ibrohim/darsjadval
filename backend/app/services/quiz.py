"""AI testlarining navbati, tayyorlanishi va natijalari."""

from __future__ import annotations

import time
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.config import get_settings
from ..db.models import Lesson, Quiz, QuizAttempt, ScheduleSlot, User
from . import quiz_ai


class QuizService:
    @staticmethod
    async def subjects_for_class(session: AsyncSession, class_id: int) -> list[str]:
        rows = await session.scalars(
            select(ScheduleSlot.subject_name)
            .where(ScheduleSlot.class_id == class_id)
            .distinct()
            .order_by(ScheduleSlot.subject_name)
        )
        subjects = [str(item).strip() for item in rows if str(item).strip()]
        if subjects:
            return subjects
        rows = await session.scalars(
            select(Lesson.subject_name)
            .where(Lesson.class_id == class_id)
            .distinct()
            .order_by(Lesson.subject_name)
        )
        return [str(item).strip() for item in rows if str(item).strip()]

    @staticmethod
    async def topics_for(session: AsyncSession, class_id: int, subject: str) -> list[str]:
        rows = await session.scalars(
            select(Lesson.topic)
            .where(
                Lesson.class_id == class_id,
                Lesson.subject_name == subject,
                Lesson.lesson_date <= date.today(),
                Lesson.topic.isnot(None),
                Lesson.topic != "",
            )
            .order_by(Lesson.lesson_date.desc())
            .limit(12)
        )
        return [" ".join(str(item).split())[:300] for item in rows if str(item).strip()]

    @staticmethod
    async def queue_for_class(
        session: AsyncSession,
        *,
        class_id: int,
        admin_id: int | None = None,
        subjects: list[str] | None = None,
    ) -> list[Quiz]:
        """Testlarni navbatga qo'yadi (mavjudlari qayta yaratilmaydi)."""
        targets = subjects or await QuizService.subjects_for_class(session, class_id)
        existing = list(
            await session.scalars(
                select(Quiz).where(
                    Quiz.class_id == class_id,
                    Quiz.subject_name.in_(targets) if targets else False,
                    Quiz.status.in_(("pending", "ready")),
                )
            )
        )
        busy = {item.subject_name for item in existing}
        created: list[Quiz] = []
        for subject in targets:
            if subject in busy or not subject:
                continue
            topics = await QuizService.topics_for(session, class_id, subject)
            source = " | ".join(topics) if topics else ""
            item = Quiz(
                class_id=class_id,
                subject_name=subject,
                title=f"{subject} — AI test",
                status="pending",
                questions=[],
                source=source[:4000],
                created_by=admin_id,
            )
            session.add(item)
            created.append(item)
            busy.add(subject)
        await session.flush()
        return created

    @staticmethod
    async def pending(
        session: AsyncSession, *, limit: int = 2, class_id: int | None = None
    ) -> list[Quiz]:
        query = select(Quiz).where(Quiz.status == "pending")
        if class_id is not None:
            query = query.where(Quiz.class_id == class_id)
        return list((await session.scalars(query.order_by(Quiz.created_at).limit(limit))).all())

    @staticmethod
    async def _prepare_item(session: AsyncSession, item: Quiz) -> bool:
        settings = get_settings()
        if not settings.quiz_enabled or not settings.gemini_api_key:
            # Keyinroq sozlansa yoki cron qayta ishlasa, test yana sinab ko'riladi.
            item.status = "pending"
            item.error = "Gemini API kaliti sozlanmagan"
            return False
        topics = [part.strip() for part in item.source.split(" | ") if part.strip()]
        questions = await quiz_ai.generate(item.subject_name, topics, settings.quiz_questions)
        if not questions:
            item.status = "pending"
            item.error = "Gemini javob bermadi; qayta urinib ko'ring"
            return False
        item.questions = questions
        item.status = "ready"
        item.error = None
        return True

    @staticmethod
    async def generate_pending(
        session: AsyncSession,
        *,
        limit: int = 2,
        class_id: int | None = None,
        max_seconds: float | None = None,
    ) -> dict[str, int]:
        """Navbatdagi testlarni vaqt byudjeti ichida tayyorlaydi.

        Serverless'da bitta chaqiruv 30 s bilan cheklangan, shu sabab navbat
        bir necha chaqiruvga bo'lib bajariladi (``pending`` qolgan soni).
        """
        settings = get_settings()
        budget = max_seconds if max_seconds is not None else getattr(
            settings, "quiz_batch_seconds", 24.0
        )
        deadline = time.monotonic() + max(0.01, float(budget))
        per_quiz = float(getattr(settings, "quiz_total_seconds", 14.0))
        items = await QuizService.pending(session, limit=limit, class_id=class_id)
        processed = 0
        ready = 0
        for item in items:
            if processed and time.monotonic() + per_quiz * 0.6 > deadline:
                break
            processed += 1
            if await QuizService._prepare_item(session, item):
                ready += 1
        await session.flush()
        return {
            "processed": processed,
            "ready": ready,
            "failed": processed - ready,
            "pending": len(items) - processed,
        }

    @staticmethod
    async def ensure_ready(session: AsyncSession, quiz: Quiz) -> bool:
        """Test hali tayyor bo'lmasa, birinchi kirishda tayyorlab beradi."""
        if quiz.status == "ready" and quiz.questions:
            return True
        if quiz.status == "ready":
            return False
        settings = get_settings()
        if not settings.quiz_enabled or not settings.gemini_api_key:
            quiz.error = "Gemini API kaliti sozlanmagan"
            await session.flush()
            return False
        ok = await QuizService._prepare_item(session, quiz)
        await session.flush()
        return ok and bool(quiz.questions)

    @staticmethod
    async def list_for_class(session: AsyncSession, class_id: int) -> list[Quiz]:
        return list(
            (
                await session.scalars(
                    select(Quiz)
                    .where(Quiz.class_id == class_id, Quiz.status.in_(("pending", "ready")))
                    .order_by(Quiz.subject_name)
                )
            ).all()
        )

    @staticmethod
    async def ready_for_class(session: AsyncSession, class_id: int) -> list[Quiz]:
        return list(
            (
                await session.scalars(
                    select(Quiz)
                    .where(Quiz.class_id == class_id, Quiz.status == "ready")
                    .order_by(Quiz.subject_name)
                )
            ).all()
        )

    @staticmethod
    async def attempts_for_user(session: AsyncSession, user_id: int) -> dict[int, QuizAttempt]:
        rows = await session.scalars(
            select(QuizAttempt)
            .where(QuizAttempt.user_id == user_id)
            .order_by(QuizAttempt.updated_at.desc())
        )
        result: dict[int, QuizAttempt] = {}
        for item in rows:
            result.setdefault(item.quiz_id, item)
        return result

    @staticmethod
    def _score(questions: list[dict[str, Any]], answers: dict[str, Any]) -> tuple[int, dict[str, int]]:
        clean: dict[str, int] = {}
        score = 0
        for index, question in enumerate(questions):
            raw = answers.get(str(index), answers.get(index))
            try:
                value = int(raw)
            except (TypeError, ValueError):
                continue
            if 0 <= value <= 3:
                clean[str(index)] = value
                if value == int(question.get("answer", -1)):
                    score += 1
        return score, clean

    @staticmethod
    async def submit(
        session: AsyncSession, *, quiz: Quiz, user: User, answers: dict[str, Any]
    ) -> QuizAttempt:
        questions = quiz.questions or []
        score, clean = QuizService._score(questions, answers)
        total = len(questions)
        attempt = await session.scalar(
            select(QuizAttempt).where(QuizAttempt.quiz_id == quiz.id, QuizAttempt.user_id == user.id)
        )
        if attempt is None:
            attempt = QuizAttempt(
                quiz_id=quiz.id,
                user_id=user.id,
                score=score,
                total=total,
                answers=clean,
            )
            session.add(attempt)
        else:
            attempt.score = score
            attempt.total = total
            attempt.answers = clean
        await session.flush()
        return attempt
