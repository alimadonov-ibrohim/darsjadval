"""AI suhbat rejimi: Gemini javobi, kontekst va bot handleri."""

from __future__ import annotations

from types import SimpleNamespace

from backend.app.services import ai_chat
from backend.app.services.ai_chat import AIChatResult
from backend.app.services.ai_check import AICheckResult


def _settings(**overrides):
    values = {
        "gemini_api_key": "test-key",
        "gemini_model": "gemini-3.5-flash-lite",
        "gemini_fallback_models": "gemini-flash-lite-latest",
        "gemini_check_enabled": True,
        "gemini_timeout_seconds": 12.0,
        "gemini_total_seconds": 18.0,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


class _Response:
    def __init__(self, text: str) -> None:
        self.text = text

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return {"candidates": [{"content": {"parts": [{"text": self.text}]}}]}


class _FakeClient:
    calls: list[dict] = []
    urls: list[str] = []
    bodies: list[dict] = []
    answer = "7-A sinfida dushanba kuni 5 ta dars bor."

    def __init__(self, *args, **kwargs) -> None:
        self.calls.append(kwargs)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args) -> None:
        return None

    async def post(self, url, **kwargs):
        self.urls.append(url)
        self.bodies.append(kwargs["json"])
        return _Response(self.answer)


def _client(monkeypatch) -> _FakeClient:
    _FakeClient.calls = []
    _FakeClient.urls = []
    _FakeClient.bodies = []
    monkeypatch.setattr(ai_chat.httpx, "AsyncClient", _FakeClient)
    return _FakeClient


async def test_chat_requires_key_and_enabled(monkeypatch) -> None:
    monkeypatch.setattr(ai_chat, "get_settings", lambda: _settings(gemini_api_key=""))

    class _NeverCalled(_FakeClient):
        def __init__(self, *args, **kwargs) -> None:
            raise AssertionError("Kalit bo'lmaganda HTTP chaqiruvi bo'lmasligi kerak")

    monkeypatch.setattr(ai_chat.httpx, "AsyncClient", _NeverCalled)
    result = await ai_chat.ask("Assalomu alaykum")
    assert result.reason == "no_key" and result.available is False

    monkeypatch.setattr(
        ai_chat, "get_settings", lambda: _settings(gemini_check_enabled=False)
    )
    result = await ai_chat.ask("Savol")
    assert result.reason == "disabled"

    monkeypatch.setattr(ai_chat, "get_settings", lambda: _settings())
    assert (await ai_chat.ask("   ")).reason == "empty"


async def test_chat_sends_context_and_history(monkeypatch) -> None:
    monkeypatch.setattr(ai_chat, "get_settings", lambda: _settings())
    client = _client(monkeypatch)
    result = await ai_chat.ask(
        "U holda chorshanba kuni-chi?",
        context={"school": "20-maktab", "classes": [{"name": "7-A"}]},
        history=[
            {"role": "user", "text": "7-A dushanbada nima bor?"},
            {"role": "model", "text": "Matematika va fizika."},
        ],
    )

    assert result.available is True
    assert result.text == client.answer
    assert client.calls[0] == {"timeout": 12.0}
    assert "gemini-3.5-flash-lite" in client.urls[0]
    assert "test-key" not in client.urls[0]
    body = client.bodies[0]
    system = body["systemInstruction"]["parts"][0]["text"]
    assert "20-maktab" in system and "7-A" in system
    assert [item["role"] for item in body["contents"]] == ["user", "model", "user"]
    assert body["contents"][-1]["parts"][0]["text"] == "U holda chorshanba kuni-chi?"


async def test_chat_uses_fallback_model(monkeypatch) -> None:
    monkeypatch.setattr(ai_chat, "get_settings", lambda: _settings())
    client = _client(monkeypatch)
    attempts: list[str] = []

    class _FallbackClient(_FakeClient):
        async def post(self, url, **kwargs):
            attempts.append(url)
            if "gemini-3.5-flash-lite" in url:
                raise RuntimeError("Overloaded")
            return await super().post(url, **kwargs)

    monkeypatch.setattr(ai_chat.httpx, "AsyncClient", _FallbackClient)
    result = await ai_chat.ask("Savol")

    assert result.available is True
    assert len(attempts) == 2
    assert "gemini-flash-lite-latest" in attempts[-1]


async def test_chat_fails_cleanly(monkeypatch) -> None:
    monkeypatch.setattr(ai_chat, "get_settings", lambda: _settings())

    class _BrokenClient(_FakeClient):
        async def post(self, url, **kwargs):
            raise RuntimeError("API down")

    monkeypatch.setattr(ai_chat.httpx, "AsyncClient", _BrokenClient)
    result = await ai_chat.ask("Savol")
    assert result.available is False
    assert result.reason == "unavailable"
    assert result.text == ""


class _Message:
    def __init__(self, text: str) -> None:
        self.text = text
        self.from_user = SimpleNamespace(id=100)
        self.sent: list[str] = []

    async def answer(self, text: str, reply_markup=None) -> None:
        self.sent.append(text)


class _State:
    def __init__(self, data: dict | None = None) -> None:
        self.data = dict(data or {})
        self.state = None

    async def set_state(self, value) -> None:
        self.state = value

    async def get_data(self) -> dict:
        return dict(self.data)

    async def update_data(self, **kwargs) -> None:
        self.data.update(kwargs)

    async def clear(self) -> None:
        self.data.clear()


async def test_bot_handler_answers_and_keeps_history(monkeypatch) -> None:
    from bot.handlers.admin import ai_chat as handler

    async def _admin(*args) -> object:
        return object()

    async def _ask(question, *, context, history) -> AIChatResult:
        assert question == "7-A dushanbada nima bor?"
        assert context == {"school": "20-maktab"}
        assert history == []
        return AIChatResult(text="**Matematika** <tekshirish> & fizika", available=True)

    monkeypatch.setattr(handler, "require_admin", _admin)
    monkeypatch.setattr(handler, "ask_gemini", _ask)

    message = _Message("7-A dushanbada nima bor?")
    state = _State({"ai_context": {"school": "20-maktab"}, "ai_history": []})
    await handler.ai_chat_message(message, session=None, state=state)

    assert len(message.sent) == 1
    assert "🤖 <b>Gemini AI</b>" in message.sent[0]
    assert "<b>Matematika</b> &lt;tekshirish&gt; &amp; fizika" in message.sent[0]
    assert [item["role"] for item in state.data["ai_history"]] == ["user", "model"]


async def test_bot_handler_explains_unavailable(monkeypatch) -> None:
    from bot.handlers.admin import ai_chat as handler

    async def _admin(*args) -> object:
        return object()

    async def _ask(*args, **kwargs) -> AIChatResult:
        return AIChatResult(reason="no_key")

    monkeypatch.setattr(handler, "require_admin", _admin)
    monkeypatch.setattr(handler, "ask_gemini", _ask)

    message = _Message("Savol")
    state = _State()
    await handler.ai_chat_message(message, session=None, state=state)

    assert "GEMINI_API_KEY" in message.sent[0]
    assert "ai_history" not in state.data


async def test_admin_button_starts_chat_with_real_context(session, monkeypatch) -> None:
    """«AI tekshiruv» tugmasi suhbatga haqiqiy ma'lumotlar kesmini uzatadi."""
    from bot.handlers.admin import panel

    async def _admin(*args) -> object:
        return object()

    async def _check(kind: str, payload: dict) -> AICheckResult:
        assert kind == "admin_full_check"
        assert payload["classes"] and payload["users"]
        return AICheckResult(issues=[], available=True)

    monkeypatch.setattr(panel, "require_admin", _admin)
    monkeypatch.setattr(panel, "ai_check", _check)

    message = _Message("🤖 AI tekshiruv")
    state = _State()
    await panel.admin_ai_check(message, session, state)

    assert len(message.sent) == 2
    assert state.state is not None
    assert state.data["ai_context"]["classes"]
    assert state.data["ai_history"] == []


def test_chat_router_and_state() -> None:
    import bot.main  # noqa: F401 — router import qilinishi va ulanishi tekshiriladi
    from bot.handlers.admin.ai_chat import router
    from bot.states.admin import AIChat

    assert router.name == "admin-ai-chat"
    assert AIChat.waiting.state == "AIChat:waiting"
