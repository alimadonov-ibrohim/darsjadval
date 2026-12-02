"""Foydalanuvchi ma'lumotlarini tahrirlash holatlari."""

from __future__ import annotations

from aiogram.fsm.state import State, StatesGroup


class ProfileEdit(StatesGroup):
    value = State()
    grade = State()
    letter = State()
