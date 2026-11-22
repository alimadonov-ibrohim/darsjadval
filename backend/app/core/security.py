"""Telegram Mini App xavfsizligi: initData, session token, shifrlash.

Telegram spec:
  secret_key = HMAC_SHA256(key=b'WebAppData', msg=bot_token)
  hash       = HMAC_SHA256(key=secret_key, msg=data_check_string)
data_check_string — `key=value` juftliklari `\n` bilan, `hash` undan chiqariladi,
kalitlar bo'yicha alfavit tartibida.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from urllib.parse import parse_qsl

from cryptography.fernet import Fernet, InvalidToken

from .errors import SecurityAppError

MAX_INIT_DATA_AGE = 24 * 60 * 60


@dataclass(frozen=True, slots=True)
class TelegramUser:
    id: int
    first_name: str
    last_name: str = ""
    username: str = ""
    language_code: str = ""
    is_premium: bool = False


@dataclass(frozen=True, slots=True)
class ValidatedInitData:
    user: TelegramUser
    auth_date: int
    raw: dict[str, str]


def _hmac_sha256(key: bytes, message: str) -> str:
    return hmac.new(key, message.encode("utf-8"), hashlib.sha256).hexdigest()


def validate_init_data(
    init_data: str,
    bot_token: str,
    *,
    max_age_seconds: int = MAX_INIT_DATA_AGE,
    now: float | None = None,
) -> ValidatedInitData:
    if not init_data or not bot_token:
        raise SecurityAppError("initData yoki bot tokeni mavjud emas")
    try:
        pairs = parse_qsl(init_data, keep_blank_values=True)
    except Exception as exc:  # pragma: no cover - parse_qsl kamdan-kam xato beradi
        raise SecurityAppError("initData noto'g'ri formatda") from exc

    data = dict(pairs)
    received_hash = data.pop("hash", "")
    if not received_hash:
        raise SecurityAppError("initData tarkibida hash yo'q")
    if len({key for key, _ in pairs}) != len(pairs):
        raise SecurityAppError("initData takroriy kalitlarni o'z ichiga oladi")

    check_string = "\n".join(f"{k}={v}" for k, v in sorted(data.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
    expected = _hmac_sha256(secret, check_string)
    if not hmac.compare_digest(expected, received_hash):
        raise SecurityAppError("initData imzosi noto'g'ri")

    try:
        auth_date = int(data.get("auth_date", "0"))
    except ValueError as exc:
        raise SecurityAppError("auth_date noto'g'ri") from exc
    current = time.time() if now is None else now
    if auth_date <= 0 or current - auth_date > max_age_seconds:
        raise SecurityAppError("initData eskirgan")
    if current - auth_date < -60:
        raise SecurityAppError("auth_date kelajakka tegishli")

    raw_user = data.get("user")
    if not raw_user:
        raise SecurityAppError("initData tarkibida user yo'q")
    try:
        user_dict = json.loads(raw_user)
        user = TelegramUser(
            id=int(user_dict["id"]),
            first_name=str(user_dict.get("first_name", "")),
            last_name=str(user_dict.get("last_name", "")),
            username=str(user_dict.get("username", "")),
            language_code=str(user_dict.get("language_code", "")),
            is_premium=bool(user_dict.get("is_premium", False)),
        )
    except (ValueError, KeyError, TypeError) as exc:
        raise SecurityAppError("initData user ma'lumotlari noto'g'ri") from exc

    return ValidatedInitData(user=user, auth_date=auth_date, raw=data)


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def create_access_token(telegram_id: int, secret_key: str, *, ttl_hours: int = 12) -> str:
    now = int(time.time())
    header = _b64url_encode(b'{"alg":"HS256","typ":"JWT"}')
    payload = _b64url_encode(
        json.dumps(
            {"sub": str(telegram_id), "iat": now, "exp": now + int(ttl_hours * 3600)},
            separators=(",", ":"),
        ).encode("utf-8")
    )
    signature = _b64url_encode(
        hmac.new(secret_key.encode("utf-8"), f"{header}.{payload}".encode("ascii"), hashlib.sha256).digest()
    )
    return f"{header}.{payload}.{signature}"


def decode_access_token(token: str, secret_key: str) -> int:
    parts = token.split(".")
    if len(parts) != 3:
        raise SecurityAppError("Noto'g'ri session token")
    header, payload, signature = parts
    expected = _b64url_encode(
        hmac.new(secret_key.encode("utf-8"), f"{header}.{payload}".encode("ascii"), hashlib.sha256).digest()
    )
    if not hmac.compare_digest(expected, signature):
        raise SecurityAppError("Session token imzosi noto'g'ri")
    try:
        claims = json.loads(_b64url_decode(payload))
        subject = int(claims["sub"])
        expiry = int(claims["exp"])
    except (ValueError, KeyError, TypeError) as exc:
        raise SecurityAppError("Session token ma'lumotlari noto'g'ri") from exc
    if expiry < int(time.time()):
        raise SecurityAppError("Session token eskirgan")
    return subject


def fernet_for(secret_key: str) -> Fernet:
    key = base64.urlsafe_b64encode(hashlib.sha256(secret_key.encode("utf-8")).digest())
    return Fernet(key)


def encrypt_secret(value: str, secret_key: str) -> str:
    return fernet_for(secret_key).encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_secret(value: str, secret_key: str) -> str:
    try:
        return fernet_for(secret_key).decrypt(value.encode("ascii")).decode("utf-8")
    except InvalidToken as exc:
        raise SecurityAppError("Shifrlangan ma'lumot ochilmadi") from exc
