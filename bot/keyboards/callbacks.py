"""CallbackData sxemalari."""

from __future__ import annotations

from aiogram.filters.callback_data import CallbackData


class RegCb(CallbackData, prefix="reg"):
    action: str
    value: str = ""


class NavCb(CallbackData, prefix="nav"):
    action: str
    value: str = ""


class ClassCb(CallbackData, prefix="cls"):
    action: str
    value: str = ""
    page: int = 0


class AdminCb(CallbackData, prefix="adm"):
    section: str
    action: str = ""
    value: str = ""


class ConfirmCb(CallbackData, prefix="cfm"):
    action: str
    value: str = ""


class QuizCb(CallbackData, prefix="quiz"):
    action: str
    quiz_id: int = 0
    value: str = ""
