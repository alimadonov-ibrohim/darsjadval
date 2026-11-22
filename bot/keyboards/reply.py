"""Reply-klaviaturalar: 2 ustun, oxirgi tugma to'liq kenglikda."""

from __future__ import annotations

from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

from ..core.constants import ADMIN_BUTTONS, BTN_BACK, BTN_CANCEL, BTN_HELP, BTN_MAIN, MAIN_BUTTONS


def _build(buttons: tuple[str, ...], last_full: str | None = None) -> ReplyKeyboardMarkup:
    rows: list[list[KeyboardButton]] = []
    for index in range(0, len(buttons), 2):
        rows.append([KeyboardButton(text=item) for item in buttons[index:index + 2]])
    if last_full:
        rows.append([KeyboardButton(text=last_full)])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def main_menu() -> ReplyKeyboardMarkup:
    return _build(MAIN_BUTTONS, last_full=BTN_HELP)


def admin_menu() -> ReplyKeyboardMarkup:
    return _build(ADMIN_BUTTONS, last_full=BTN_MAIN)


def back_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=BTN_BACK)], [KeyboardButton(text=BTN_CANCEL)]],
        resize_keyboard=True,
    )


def simple_keyboard(*texts: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=text)] for text in texts] or [[KeyboardButton(text=BTN_CANCEL)]],
        resize_keyboard=True,
    )
