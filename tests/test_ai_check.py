"""Gemini AI admin tekshiruvi: ixtiyoriy, xavfsiz va fail-open."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from backend.app.services import ai_check


def _settings(**overrides):
    values = {
        "gemini_api_key": "test-key",
        "gemini_model": "gemini-3.5-flash-lite",
        "gemini_fallback_models": "gemini-3.8-flash",
        "gemini_check_enabled": True,
        "gemini_timeout_seconds": 3.0,
        "gemini_total_seconds": 5.0,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


class _FakeResponse:
    def __init__(self, payload: dict) -> None:
        self._payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self._payload


class _FakeClient:
    payload = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {
                            "text": '{"issues":[{"level":"warning","message":"<Xona> bo\\u2018sh"}]}'
                        }
                    ]
                }
            }
        ]
    }

    def __init__(self, *args, **kwargs) -> None:
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args) -> None:
        return None

    async def post(self, url, **kwargs):
        return _FakeResponse(self.payload)


async def test_ai_check_disabled_without_key(monkeypatch) -> None:
    monkeypatch.setattr(ai_check, "get_settings", lambda: _settings(gemini_api_key=""))
    result = await ai_check.check("import", {"rows": []})
    assert result.available is False
    assert result.note() == ""


async def test_ai_check_parses_and_escapes_issues(monkeypatch) -> None:
    monkeypatch.setattr(ai_check, "get_settings", lambda: _settings())
    monkeypatch.setattr(ai_check.httpx, "AsyncClient", _FakeClient)

    result = await ai_check.check("import", {"rows": [{"subject": "Matematika"}]})

    assert result.available is True
    assert len(result.issues) == 1
    assert "<b>" not in result.note().splitlines()[-1]
    assert "&lt;Xona&gt;" in result.note()


async def test_ai_check_uses_fallback_model(monkeypatch) -> None:
    monkeypatch.setattr(ai_check, "get_settings", lambda: _settings())
    calls: list[str] = []

    class _FallbackClient(_FakeClient):
        async def post(self, url, **kwargs):
            calls.append(url)
            if "/gemini-3.5-flash-lite:" in url:
                raise RuntimeError("Overloaded")
            return await super().post(url, **kwargs)

    monkeypatch.setattr(ai_check.httpx, "AsyncClient", _FallbackClient)

    result = await ai_check.check("bell", {"period": 1})

    assert result.available is True
    assert len(calls) == 2
    assert "/gemini-3.8-flash:" in calls[-1]


async def test_ai_check_fails_open_on_api_error(monkeypatch) -> None:
    monkeypatch.setattr(ai_check, "get_settings", lambda: _settings())

    class _BrokenClient(_FakeClient):
        async def post(self, url, **kwargs):
            raise RuntimeError("API down")

    monkeypatch.setattr(ai_check.httpx, "AsyncClient", _BrokenClient)

    result = await ai_check.check("broadcast", {"text": "Assalomu alaykum"})
    assert result.available is False
    assert result.issues == []
    assert result.reason == "unavailable"


async def test_ai_check_reports_why_it_is_unavailable(monkeypatch) -> None:
    monkeypatch.setattr(ai_check, "get_settings", lambda: _settings(gemini_api_key=""))
    no_key = await ai_check.check("import", {})
    assert no_key.reason == "no_key"
    assert no_key.note() == ""

    monkeypatch.setattr(ai_check, "get_settings", lambda: _settings(gemini_check_enabled=False))
    disabled = await ai_check.check("import", {})
    assert disabled.reason == "disabled"


async def test_ai_check_uses_configured_timeout_and_header(monkeypatch) -> None:
    monkeypatch.setattr(
        ai_check,
        "get_settings",
        lambda: _settings(gemini_timeout_seconds=7.5, gemini_total_seconds=9.0),
    )
    created: list[dict] = []
    requests: list[tuple[str, dict]] = []

    class _TrackedClient(_FakeClient):
        def __init__(self, *args, **kwargs) -> None:
            created.append(kwargs)

        async def post(self, url, **kwargs):
            requests.append((url, kwargs))
            return await super().post(url, **kwargs)

    monkeypatch.setattr(ai_check.httpx, "AsyncClient", _TrackedClient)
    result = await ai_check.check("bell", {"period": 1})

    assert result.available is True
    assert created == [{"timeout": 7.5}]
    assert requests[0][1]["headers"]["x-goog-api-key"] == "test-key"
    assert "test-key" not in requests[0][0]
