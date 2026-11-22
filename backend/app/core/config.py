"""Konfiguratsiya (faqat muhit o'zgaruvchilari / .env)."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]  # .../darsjadval


def _parse_ints(value: object) -> frozenset[int]:
    if isinstance(value, (set, frozenset, list, tuple)):
        return frozenset(int(v) for v in value if str(v).strip().lstrip("-").isdigit())
    return frozenset(
        int(chunk.strip())
        for chunk in str(value or "").replace(";", ",").split(",")
        if chunk.strip().lstrip("-").isdigit()
    )


def _parse_int_tuple(value: object) -> tuple[int, ...]:
    if isinstance(value, (list, tuple)):
        return tuple(int(v) for v in value)
    return tuple(int(p.strip()) for p in str(value or "").split(",") if p.strip().isdigit())


def _parse_str_tuple(value: object) -> tuple[str, ...]:
    if isinstance(value, (list, tuple)):
        return tuple(str(v).strip() for v in value if str(v).strip())
    return tuple(p.strip() for p in str(value or "").split(",") if p.strip())


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    bot_token: str = ""
    # NoDecode: ".env" dagi "1,2,3" kabi qiymatlar JSON emas, validatorga xom satr sifatida yetib kelsin
    admin_ids: Annotated[frozenset[int], NoDecode] = frozenset()
    mini_app_url: str = ""

    secret_key: str = "dev-only-secret-change-in-production"
    database_url: str = f"sqlite+aiosqlite:///{ROOT / 'data' / 'darsjadval.db'}"
    redis_url: str = "redis://localhost:6379/0"
    timezone: str = "Asia/Tashkent"
    cors_origins: Annotated[tuple[str, ...], NoDecode] = ("http://localhost:5173",)
    log_level: str = "INFO"
    session_ttl_hours: int = 12

    reminder_check_seconds: int = 30
    reminder_offsets: Annotated[tuple[int, ...], NoDecode] = (5, 10, 15)
    default_reminder_minutes: int = 10

    # Har kuni ertalab bugungi jadvalni avtomatik yuborish
    daily_digest_enabled: bool = True
    daily_digest_hour: int = 6
    daily_digest_minute: int = 0
    daily_digest_window_minutes: int = 60  # bot kech ishga tushsa ham 06:00–07:00 orasida yuboradi

    max_upload_mb: int = 20

    emaktab_enabled: bool = False
    emaktab_api_base: str = ""
    emaktab_client_id: str = ""

    school_name: str = "Maktab"

    @field_validator("admin_ids", mode="before")
    @classmethod
    def _admins(cls, value: object) -> frozenset[int]:
        return _parse_ints(value)

    @field_validator("reminder_offsets", mode="before")
    @classmethod
    def _offsets(cls, value: object) -> tuple[int, ...]:
        return _parse_int_tuple(value) or (5, 10, 15)

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _origins(cls, value: object) -> tuple[str, ...]:
        return _parse_str_tuple(value)

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def token_is_set(self) -> bool:
        return bool(self.bot_token) and not self.bot_token.startswith("123456789:")

    @property
    def is_production_safe(self) -> bool:
        return self.secret_key != "dev-only-secret-change-in-production"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def reload_settings() -> Settings:
    get_settings.cache_clear()
    return get_settings()
