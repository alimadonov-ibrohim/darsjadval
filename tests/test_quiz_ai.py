"""AI test yaratish va navbat mexanizmining to'liq tekshiruvi."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from backend.app.db.models import Quiz, SchoolClass
from backend.app.services import quiz_ai
from backend.app.services.quiz import QuizService


def _settings(**overrides):
    values = {
        "quiz_enabled": True,
        "quiz_questions": 3,
        "quiz_timeout_seconds": 12.0,
        "quiz_total_seconds": 14.0,
        "quiz_batch_seconds": 24.0,
        "gemini_api_key": "test-key",
        "gemini_model": "gemini-3.5-flash-lite",
        "gemini_fallback_models": "gemini-flash-lite-latest",
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def _questions(count: int = 3) -> list[dict]:
    return [
        {
            "question": f"Savol {index + 1}?",
            "options": ["A", "B", "C", "D"],
            "answer": index % 4,
            "explanation": "Izoh",
        }
        for index in range(count)
    ]


class _Response:
    def __init__(self, text: str) -> None:
        self.text = text

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return {"candidates": [{"content": {"parts": [{"text": self.text}]}}]}


def _client_factory(text: str, urls: list[str], calls: list[dict]):
    class _Client:
        def __init__(self, *args, **kwargs) -> None:
            calls.append(kwargs)

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args) -> None:
            return None

        async def post(self, url, **kwargs):
            urls.append(url)
            return _Response(text)

    return _Client


async def test_quiz_disabled_without_key(monkeypatch) -> None:
    monkeypatch.setattr(quiz_ai, "get_settings", lambda: _settings(gemini_api_key=""))

    class _NeverCalled:
        def __init__(self, *args, **kwargs) -> None:
            raise AssertionError("Kalit bo'lmaganda HTTP so'rov yuborilmasligi kerak")

    monkeypatch.setattr(quiz_ai.httpx, "AsyncClient", _NeverCalled)
    assert await quiz_ai.generate("Matematika", [], 3) is None


async def test_quiz_normalizes_fenced_and_alternate_keys(monkeypatch) -> None:
    monkeypatch.setattr(quiz_ai, "get_settings", lambda: _settings())
    urls: list[str] = []
    calls: list[dict] = []
    payload = {
        "questions": [
            {
                "q": "  2 + 2 = ?  ",
                "answers": ["3", "4", "5", "6"],
                "correct": "B",
                "explain": "To'rt",
            },
            {"question": "Yaroqsiz", "options": ["faqat bitta"], "answer": 0},
        ]
    }
    monkeypatch.setattr(
        quiz_ai.httpx,
        "AsyncClient",
        _client_factory("```json\n" + json.dumps(payload) + "\n```", urls, calls),
    )

    result = await quiz_ai.generate("Matematika", ["Qo'shish"], 3)

    assert result == [
        {
            "question": "2 + 2 = ?",
            "options": ["3", "4", "5", "6"],
            "answer": 1,
            "explanation": "To'rt",
        }
    ]
    assert calls[0]["timeout"] == 12.0
    assert "gemini-3.5-flash-lite" in urls[0]


async def test_quiz_uses_fallback_model(monkeypatch) -> None:
    monkeypatch.setattr(quiz_ai, "get_settings", lambda: _settings())
    urls: list[str] = []
    calls: list[dict] = []
    valid = _client_factory(json.dumps({"questions": _questions(2)}), urls, calls)

    attempts: list[str] = []

    class _FallbackClient(valid):
        async def post(self, url, **kwargs):
            attempts.append(url)
            if "gemini-3.5-flash-lite" in url:
                raise RuntimeError("Overloaded")
            return await super().post(url, **kwargs)

    monkeypatch.setattr(quiz_ai.httpx, "AsyncClient", _FallbackClient)
    result = await quiz_ai.generate("Fizika", [], 2)

    assert len(result or []) == 2
    assert len(attempts) == 2
    assert "gemini-3.5-flash-lite" in attempts[0]
    assert "gemini-flash-lite-latest" in attempts[-1]


async def test_quiz_fails_cleanly_when_all_models_fail(monkeypatch) -> None:
    monkeypatch.setattr(quiz_ai, "get_settings", lambda: _settings())

    class _BrokenClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args) -> None:
            return None

        async def post(self, url, **kwargs):
            raise RuntimeError("API down")

    monkeypatch.setattr(quiz_ai.httpx, "AsyncClient", _BrokenClient)
    assert await quiz_ai.generate("Kimyo", [], 3) is None


async def _pending_quiz(session, name: str) -> Quiz:
    school_class = await session.scalar(select(SchoolClass).where(SchoolClass.name == "7-B"))
    assert school_class is not None
    item = Quiz(
        class_id=school_class.id,
        subject_name=name,
        title=f"{name} — AI test",
        status="pending",
        questions=[],
        source="Mavzu",
    )
    session.add(item)
    await session.flush()
    return item


async def test_quiz_retries_after_gemini_error(session, monkeypatch) -> None:
    import backend.app.services.quiz as quiz_service

    monkeypatch.setattr(quiz_service, "get_settings", lambda: _settings(quiz_questions=1))
    item = await _pending_quiz(session, "Matematika")

    async def _broken(subject, topics, count):
        return None

    monkeypatch.setattr(quiz_ai, "generate", _broken)
    failed = await QuizService.generate_pending(session, limit=1)
    assert failed == {"processed": 1, "ready": 0, "failed": 1, "pending": 0}
    assert item.status == "pending" and item.error

    async def _working(subject, topics, count):
        return _questions(1)

    monkeypatch.setattr(quiz_ai, "generate", _working)
    retried = await QuizService.generate_pending(session, limit=1)
    assert retried["ready"] == 1
    assert item.status == "ready" and item.questions and item.error is None


async def test_quiz_batch_respects_time_budget(session, monkeypatch) -> None:
    import backend.app.services.quiz as quiz_service

    monkeypatch.setattr(
        quiz_service,
        "get_settings",
        lambda: _settings(
            quiz_questions=1, quiz_batch_seconds=0.05, quiz_total_seconds=1.0
        ),
    )
    first = await _pending_quiz(session, "Matematika")
    second = await _pending_quiz(session, "Fizika")

    async def _slow(subject, topics, count):
        await asyncio.sleep(0.03)
        return _questions(1)

    monkeypatch.setattr(quiz_ai, "generate", _slow)
    result = await QuizService.generate_pending(session, limit=3)

    assert result["processed"] == 1
    assert result["pending"] == 1
    assert first.status == "ready"
    assert second.status == "pending"


async def test_ensure_ready_without_key_keeps_quiz_pending(session, monkeypatch) -> None:
    import backend.app.services.quiz as quiz_service

    monkeypatch.setattr(quiz_service, "get_settings", lambda: _settings(gemini_api_key=""))
    item = await _pending_quiz(session, "Biologiya")

    assert await QuizService.ensure_ready(session, item) is False
    assert item.status == "pending"
    assert "kaliti" in (item.error or "")


def test_score_ignores_invalid_answers() -> None:
    questions = _questions(4)
    score, clean = QuizService._score(questions, {"0": "0", "1": 9, "2": None, "3": "bad"})
    assert score == 1
    assert clean == {"0": 0}
