"""Administrator FSM holatlari."""

from aiogram.fsm.state import State, StatesGroup


class AIChat(StatesGroup):
    """«🤖 AI tekshiruv» bosilgandan keyingi suhbat holati."""

    waiting = State()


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


class GradeImport(StatesGroup):
    class_name = State()
    subject = State()
    value = State()
    grade_date = State()


class HomeworkImport(StatesGroup):
    class_name = State()
    subject = State()
    title = State()
    due_date = State()
    description = State()


class ClassEdit(StatesGroup):
    new_name = State()
    find = State()
