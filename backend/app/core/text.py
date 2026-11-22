"""Matn xavfsizligi va formatlash."""

from __future__ import annotations

import html
import re


def esc(value: object) -> str:
    """Telegram HTML parse_mode uchun xavsiz matn."""
    return html.escape(str(value), quote=False)


def clean(value: object, *, limit: int = 500) -> str:
    """Excel/model matnini tozalash: boshqaruv belgilari va uzunlik."""
    text = str(value or "").replace("\x00", "")
    text = re.sub(r"[\x01-\x08\x0b\x0c\x0e-\x1f]", "", text)
    return text.strip()[:limit]


def prevent_formula(value: str) -> str:
    """Excel eksportida formula sifatida talqin qilinishining oldini olish."""
    if value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


def shorten(value: str, limit: int = 60) -> str:
    return value if len(value) <= limit else value[: limit - 1] + "…"
