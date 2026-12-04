"""Ro'yxatdan o'tish holatlari."""

from aiogram.fsm.state import State, StatesGroup


class Registration(StatesGroup):
    first_name = State()
    last_name = State()
    school = State()
    grade = State()
    letter = State()
    confirm = State()
