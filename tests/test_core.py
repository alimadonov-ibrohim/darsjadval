"""1-bosqich: yadro, modellar, xavfsizlik, health."""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from urllib.parse import urlencode

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select

from backend.app.core.constants import GRADES, LETTERS
from backend.app.core.errors import SecurityAppError
from backend.app.core.security import (
    create_access_token,
    decode_access_token,
    decrypt_secret,
    encrypt_secret,
    validate_init_data,
)
from backend.app.db.models import BellSchedule, SchoolClass
from backend.app.main import app


def build_init_data(bot_token: str, user_id: int = 12345, auth_date: int | None = None) -> str:
    data = {
        "auth_date": str(auth_date or int(time.time())),
        "query_id": "AAExample",
        "user": json.dumps(
            {"id": user_id, "first_name": "Ali", "last_name": "Valiyev", "username": "ali_test"},
            separators=(",", ":"),
        ),
    }
    check = "\n".join(f"{k}={v}" for k, v in sorted(data.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    data["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(data)


def test_init_data_ok() -> None:
    token = "123456789:AAfake-token-for-tests"
    payload = build_init_data(token)
    result = validate_init_data(payload, token)
    assert result.user.id == 12345
    assert result.user.first_name == "Ali"


def test_init_data_bad_hash() -> None:
    with pytest.raises(SecurityAppError):
        validate_init_data("auth_date=1&user=%7B%7D&hash=deadbeef", "token")


def test_init_data_expired() -> None:
    token = "test-token"
    payload = build_init_data(token, auth_date=int(time.time()) - 100_000)
    with pytest.raises(SecurityAppError, match="eskirgan"):
        validate_init_data(payload, token)


def test_session_token_roundtrip() -> None:
    token = create_access_token(555, "super-secret")
    assert decode_access_token(token, "super-secret") == 555
    with pytest.raises(SecurityAppError):
        decode_access_token(token, "another-secret")


def test_secret_encryption() -> None:
    encrypted = encrypt_secret("official-token", "super-secret")
    assert "official-token" not in encrypted
    assert decrypt_secret(encrypted, "super-secret") == "official-token"


async def test_seed_and_models(session) -> None:
    count = await session.scalar(select(func.count()).select_from(SchoolClass))
    assert count == len(GRADES) * len(LETTERS)
    names = set((await session.scalars(select(SchoolClass.name))).all())
    assert "7-A" in names and "11-C" in names
    bells = await session.scalar(select(func.count()).select_from(BellSchedule))
    assert bells == 6


async def test_health() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
