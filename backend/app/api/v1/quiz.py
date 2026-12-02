"""AI testlari: o'quvchi ro'yxati, yechish va natija."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from ...api.deps import current_user
from ...core.errors import NotFoundAppError, ValidationAppError
from ...db.models import Quiz, User
from ...db.session import get_db
from ...schemas.quiz import QuizSubmitRequest
from ...services.quiz import QuizService

router = APIRouter(tags=["quiz"])


def _strip_answers(questions: list[dict]) -> list[dict]:
    return [
        {"question": item.get("question", ""), "options": item.get("options", [])}
        for item in questions
    ]


@router.get("/quiz/list")
async def list_quizzes(db: AsyncSession = Depends(get_db), user: User = Depends(current_user)) -> dict:
    if not user.class_id:
        return {"items": [], "attempts": {}}
    quizzes = await QuizService.list_for_class(db, user.class_id)
    attempts = await QuizService.attempts_for_user(db, user.id)
    items = []
    for quiz in quizzes:
        attempt = attempts.get(quiz.id)
        items.append(
            {
                "id": quiz.id,
                "subject": quiz.subject_name,
                "title": quiz.title,
                "status": quiz.status,
                "questions": len(quiz.questions or []),
                "score": attempt.score if attempt else None,
                "total": attempt.total if attempt else len(quiz.questions or []),
            }
        )
    return {
        "items": items,
        "attempts": {
            str(quiz_id): {"score": item.score, "total": item.total}
            for quiz_id, item in attempts.items()
        },
    }


@router.get("/quiz/{quiz_id}")
async def get_quiz(
    quiz_id: int, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)
) -> dict:
    quiz = await db.get(Quiz, quiz_id)
    if quiz is None:
        raise NotFoundAppError("Test topilmadi")
    if user.class_id is None or quiz.class_id != user.class_id:
        raise NotFoundAppError("Test topilmadi")
    if quiz.status != "ready" or not quiz.questions:
        if not await QuizService.ensure_ready(db, quiz):
            raise ValidationAppError("Test hali tayyorlanmagan")
    return {
        "id": quiz.id,
        "subject": quiz.subject_name,
        "title": quiz.title,
        "questions": _strip_answers(quiz.questions or []),
    }


@router.post("/quiz/{quiz_id}/submit")
async def submit_quiz(
    quiz_id: int,
    body: QuizSubmitRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
) -> dict:
    quiz = await db.get(Quiz, quiz_id)
    if quiz is None:
        raise NotFoundAppError("Test topilmadi")
    if user.class_id is None or quiz.class_id != user.class_id:
        raise NotFoundAppError("Test topilmadi")
    if quiz.status != "ready" or not quiz.questions:
        if not await QuizService.ensure_ready(db, quiz):
            raise ValidationAppError("Test hali tayyorlanmagan")

    attempt = await QuizService.submit(db, quiz=quiz, user=user, answers=body.answers)
    details = []
    for index, question in enumerate(quiz.questions):
        correct = int(question.get("answer", -1))
        selected = attempt.answers.get(str(index))
        details.append(
            {
                "question": question.get("question", ""),
                "selected": selected,
                "correct": correct,
                "is_correct": selected == correct,
                "explanation": question.get("explanation", ""),
            }
        )
    return {"score": attempt.score, "total": attempt.total, "details": details}
