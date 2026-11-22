"""4-bosqich: bot skeleti va klaviaturalar."""

from __future__ import annotations

from aiogram.types import WebAppInfo

from bot.core.constants import BTN_HELP, BTN_MAIN, MAIN_BUTTONS
from bot.keyboards.callbacks import AdminCb, ConfirmCb, NavCb, RegCb
from bot.keyboards.inline import confirm_keyboard, grades_keyboard, letters_keyboard
from bot.keyboards.reply import admin_menu, main_menu


def test_main_menu_layout() -> None:
    markup = main_menu()
    rows = [[button.text for button in row] for row in markup.keyboard]
    assert [len(row) for row in rows] == [2, 2, 2, 1, 1]
    assert rows[-1] == [BTN_HELP]
    flat = [text for row in rows for text in row]
    assert flat == list(MAIN_BUTTONS) + [BTN_HELP]


def test_admin_menu_layout() -> None:
    markup = admin_menu()
    rows = [[button.text for button in row] for row in markup.keyboard]
    assert [len(row) for row in rows] == [2, 2, 2, 2, 1]
    assert rows[-1] == [BTN_MAIN]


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


def test_callback_roundtrip() -> None:
    nav = NavCb(action="main", value="x")
    assert NavCb.unpack(nav.pack()).value == "x"
    admin = AdminCb(section="users", action="block", value="123")
    assert AdminCb.unpack(admin.pack()).value == "123"


def test_webapp_button_type() -> None:
    button = WebAppInfo(url="https://example.com/app/")
    assert button.url.endswith("/app/")


def test_dispatcher_builds() -> None:
    from bot.main import build_dispatcher

    dp = build_dispatcher()
    names = [router.name for router in dp.sub_routers]
    assert "user-start" in names
    assert "admin-panel" in names
    assert names[-1] == "user-common"
