"""Test yechish holati (serverless’da DB storage ishlatiladi)."""

from __future__ import annotations

from aiogram.fsm.state import State, StatesGroup


class QuizTaking(StatesGroup):
    active = State()
