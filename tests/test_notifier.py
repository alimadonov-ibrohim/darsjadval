"""Bot eslatma yuboruvchi fon xizmati (real Telegram'siz)."""

from __future__ import annotations

import asyncio

import pytest

from bot.services.notifier import Notifier


class FakeBot:
    def __init__(self) -> None:
        self.sent: list[tuple[int, str]] = []

    async def send_message(self, *, chat_id: int, text: str) -> None:
        self.sent.append((chat_id, text))


async def test_notifier_sends_planned_items(monkeypatch) -> None:
    bot = FakeBot()
    notifier = Notifier(bot)  # type: ignore[arg-type]

    async def fake_plan(session, **kwargs):
        return [{"telegram_id": 5001, "text": "🔔 Matematika", "notification_id": 1}]

    class FakeScope:
        async def __aenter__(self):
            return object()

        async def __aexit__(self, *args):
            return False

    monkeypatch.setattr("bot.services.notifier.ReminderService.plan", fake_plan)
    monkeypatch.setattr("bot.services.notifier.session_scope", lambda: FakeScope())
    monkeypatch.setattr("bot.services.notifier.settings.reminder_check_seconds", 1)

    notifier.start()
    for _ in range(30):
        if bot.sent:
            break
        await asyncio.sleep(0.02)
    await notifier.stop()

    assert bot.sent == [(5001, "🔔 Matematika")]


async def test_notifier_sends_daily_digest(monkeypatch) -> None:
    bot = FakeBot()
    notifier = Notifier(bot)  # type: ignore[arg-type]

    async def empty_plan(session, **kwargs):
        return []

    async def digest_plan(session, **kwargs):
        return [{"telegram_id": 7001, "text": "☀️ BUGUNGI DARSLAR", "notification_id": 7}]

    class FakeScope:
        async def __aenter__(self):
            return object()

        async def __aexit__(self, *args):
            return False

    monkeypatch.setattr("bot.services.notifier.ReminderService.plan", empty_plan)
    monkeypatch.setattr("bot.services.notifier.DailyDigestService.plan", digest_plan)
    monkeypatch.setattr("bot.services.notifier.session_scope", lambda: FakeScope())
    monkeypatch.setattr("bot.services.notifier.settings.reminder_check_seconds", 1)

    notifier.start()
    for _ in range(30):
        if bot.sent:
            break
        await asyncio.sleep(0.02)
    await notifier.stop()

    assert bot.sent == [(7001, "☀️ BUGUNGI DARSLAR")]


async def test_notifier_survives_send_errors(monkeypatch) -> None:
    bot = FakeBot()
    notifier = Notifier(bot)  # type: ignore[arg-type]
    ticks = 0

    async def fake_plan(session, **kwargs):
        nonlocal ticks
        ticks += 1
        return [{"telegram_id": 5002, "text": "x", "notification_id": ticks}]

    async def boom(*args, **kwargs):
        raise RuntimeError("network down")

    class FakeScope:
        async def __aenter__(self):
            return object()

        async def __aexit__(self, *args):
            return False

    bot.send_message = boom  # type: ignore[assignment]
    monkeypatch.setattr("bot.services.notifier.ReminderService.plan", fake_plan)
    monkeypatch.setattr("bot.services.notifier.session_scope", lambda: FakeScope())
    monkeypatch.setattr("bot.services.notifier.settings.reminder_check_seconds", 1)

    notifier.start()
    # interval kamida 1 s (max(1, ...)), shuning uchun 2 ta sikl uchun yetarli kutamiz
    for _ in range(100):
        if ticks >= 2:
            break
        await asyncio.sleep(0.02)
    await notifier.stop()

    assert ticks >= 2  # xatolikka qaramay sikl davom etadi
