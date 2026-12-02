"""Admin buyruqlari va admin bayroqlari faqat ADMIN_IDS dagi foydalanuvchilarda."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

from aiogram.types import BotCommandScopeChat, BotCommandScopeDefault

from backend.app.db import session as db_session
from backend.app.db.models import User
from bot.utils.commands import ADMIN_COMMANDS, USER_COMMANDS, sync_bot_commands


async def test_admin_commands_only_in_admin_chat_scope() -> None:
    bot = MagicMock()
    bot.set_my_commands = AsyncMock()

    await sync_bot_commands(bot, [7916474913])

    calls = bot.set_my_commands.await_args_list
    assert len(calls) == 2
    default_call, admin_call = calls

    assert isinstance(default_call.kwargs["scope"], BotCommandScopeDefault)
    default_names = [command.command for command in default_call.args[0]]
    assert default_names == [command.command for command in USER_COMMANDS]
    assert "admin" not in default_names
    assert "excel" not in default_names

    assert isinstance(admin_call.kwargs["scope"], BotCommandScopeChat)
    assert admin_call.kwargs["scope"].chat_id == 7916474913
    assert [command.command for command in admin_call.args[0]] == [
        command.command for command in ADMIN_COMMANDS
    ]


async def test_existing_user_gets_admin_flag(session, monkeypatch) -> None:
    user = User(
        telegram_id=7916474913,
        first_name="Test",
        last_name="Admin",
        class_name="7-A",
        is_admin=False,
    )
    session.add(user)
    await session.commit()

    settings = MagicMock()
    settings.admin_ids = frozenset({7916474913})
    monkeypatch.setattr(db_session, "get_settings", lambda: settings)

    await db_session._sync_admin_flags()
    await session.refresh(user)

    assert user.is_admin is True
