"""4-bosqich: bot skeleti va klaviaturalar."""

from __future__ import annotations

from aiogram.types import WebAppInfo

from bot.core.constants import (
    BTN_ADMIN_AI_CHECK,
    BTN_ADMIN_CLASS_EDIT,
    BTN_ADMIN_GRADE,
    BTN_ADMIN_HOMEWORK,
    BTN_ADMIN_QUIZ,
    BTN_CREATOR,
    BTN_EMAKTAB,
    BTN_HELP,
    BTN_MAIN,
    BTN_QUIZ,
    ADMIN_BUTTONS,
    MAIN_BUTTONS,
)
from bot.keyboards.callbacks import AdminCb, ConfirmCb, NavCb, RegCb
from bot.keyboards.inline import class_picker, confirm_keyboard, grades_keyboard, letters_keyboard
from bot.keyboards.reply import admin_menu, main_menu


def test_main_menu_layout() -> None:
    markup = main_menu()
    rows = [[button.text for button in row] for row in markup.keyboard]
    assert [len(row) for row in rows] == [2, 2, 2, 2, 2, 2, 2, 1]
    assert rows[-1] == [BTN_HELP]
    assert BTN_CREATOR in [text for row in rows for text in row]
    assert BTN_EMAKTAB in [text for row in rows for text in row]
    assert BTN_QUIZ in [text for row in rows for text in row]
    flat = [text for row in rows for text in row]
    assert flat == list(MAIN_BUTTONS) + [BTN_HELP]


def test_admin_menu_layout() -> None:
    markup = admin_menu()
    rows = [[button.text for button in row] for row in markup.keyboard]
    assert [len(row) for row in rows] == [2, 2, 2, 2, 2, 2, 1, 1]
    assert BTN_ADMIN_CLASS_EDIT in rows[4]
    assert BTN_ADMIN_HOMEWORK in rows[4]
    assert BTN_ADMIN_GRADE in rows[5]
    assert BTN_ADMIN_QUIZ in rows[5]
    assert BTN_ADMIN_AI_CHECK in rows[6]
    assert rows[-1] == [BTN_MAIN]
    assert [text for row in rows for text in row] == list(ADMIN_BUTTONS) + [BTN_MAIN]


def test_inline_keyboards() -> None:
    grades = grades_keyboard()
    texts = [button.text for button in grades.inline_keyboard[0]]
    assert texts == ["5-sinf", "6-sinf", "7-sinf"]
    cb = RegCb.unpack(grades.inline_keyboard[0][0].callback_data)
    assert cb.action == "register" and cb.value == "5"

    letters = letters_keyboard(7, ["A", "B"])
    assert [button.text for button in letters.inline_keyboard[0]] == ["7-A", "7-B"]
    confirm = confirm_keyboard()
    actions = [ConfirmCb.unpack(button.callback_data).action for button in confirm.inline_keyboard[0]]
    assert actions == ["yes", "no"]


def test_class_picker_shows_every_class() -> None:
    classes = [{"name": name} for name in ("7-A", "7-B", "7-C", "9-D", "11-C")]
    markup = class_picker(classes, action="class_edit", per_page=len(classes))
    texts = [button.text for row in markup.inline_keyboard for button in row]
    assert all(item["name"] in texts for item in classes)


def test_callback_roundtrip() -> None:
    nav = NavCb(action="main", value="x")
    assert NavCb.unpack(nav.pack()).value == "x"
    admin = AdminCb(section="users", action="block", value="123")
    assert AdminCb.unpack(admin.pack()).value == "123"


def test_webapp_button_type() -> None:
    button = WebAppInfo(url="https://example.com/app/")
    assert button.url.endswith("/app/")


async def test_help_shows_creator_section_at_bottom() -> None:
    from bot.utils.helpers import show_help

    class _Message:
        def __init__(self) -> None:
            self.text = ""

        async def answer(self, text: str, reply_markup=None) -> None:
            self.text = text

    message = _Message()
    await show_help(message)
    assert "<b>Yaratuvchi</b>" in message.text
    assert 'href="https://t.me/ibrohim_alimardonov"' in message.text
    assert 'href="https://alimardonovi.uz"' in message.text
    assert 'href="https://englify.alimardonovi.uz"' in message.text
    assert message.text.rstrip().endswith(
        '• projects: <a href="https://englify.alimardonovi.uz">englify.alimardonovi.uz</a>'
    )

    admin_message = _Message()
    await show_help(admin_message, is_admin=True)
    assert "/admin" in admin_message.text
    assert "<b>Yaratuvchi</b>" in admin_message.text


async def test_emaktab_button_opens_mini_app() -> None:
    from bot.handlers.user.menu import emaktab_app

    class _Message:
        def __init__(self) -> None:
            self.text = ""
            self.markup = None

        async def answer(self, text: str, reply_markup=None) -> None:
            self.text = text
            self.markup = reply_markup

    message = _Message()
    await emaktab_app(message)
    assert "eMaktab kirish" in message.text
    button = message.markup.inline_keyboard[0][0]
    assert button.web_app.url == "https://emaktab.uz"


async def test_emaktab_menu_button_is_synced() -> None:
    from types import SimpleNamespace

    from bot.utils.helpers import sync_emaktab_menu_button

    class _Bot:
        def __init__(self) -> None:
            self.chat_id = None
            self.menu_button = None

        async def set_chat_menu_button(self, *, chat_id: int, menu_button) -> None:
            self.chat_id = chat_id
            self.menu_button = menu_button

    bot = _Bot()
    target = SimpleNamespace(from_user=SimpleNamespace(id=123), bot=bot)
    await sync_emaktab_menu_button(target)
    assert bot.chat_id == 123
    assert bot.menu_button.text == "emaktab kirish"
    assert bot.menu_button.web_app.url == "https://emaktab.uz"


async def test_creator_button_shows_creator_section() -> None:
    from bot.handlers.user.creator import creator
    from bot.utils.helpers import creator_card

    class _Message:
        def __init__(self) -> None:
            self.text = ""
            self.markup = None

        async def answer(self, text: str, reply_markup=None) -> None:
            self.text = text
            self.markup = reply_markup

    message = _Message()
    await creator(message)
    assert "<b>Yaratuvchi</b>" in message.text
    assert "https://t.me/ibrohim_alimardonov" in message.text
    assert "https://alimardonovi.uz" in message.text
    assert "https://englify.alimardonovi.uz" in message.text
    assert message.markup is not None
    assert creator_card() in message.text


def test_dispatcher_builds() -> None:
    from bot.main import build_dispatcher

    dp = build_dispatcher()
    names = [router.name for router in dp.sub_routers]
    assert "user-start" in names
    assert "admin-panel" in names
    assert names[-1] == "user-common"
