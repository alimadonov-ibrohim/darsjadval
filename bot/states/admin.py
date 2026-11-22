"""Administrator FSM holatlari."""

from aiogram.fsm.state import State, StatesGroup


class AddSchedule(StatesGroup):
    subject = State()
    teacher = State()
    room = State()
    start_time = State()
    end_time = State()
    confirm = State()


class BellEdit(StatesGroup):
    period = State()
    start_time = State()
    end_time = State()
    break_after = State()


class TextImport(StatesGroup):
    text = State()


class Broadcast(StatesGroup):
    text = State()
    target = State()


class SettingsEdit(StatesGroup):
    value = State()


class ChangeReview(StatesGroup):
    note = State()
