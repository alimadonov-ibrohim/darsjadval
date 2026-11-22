"""Admin .xlsx ni to'g'ridan-to'g'ri yuborganda import boshlanishi."""

from __future__ import annotations

import io
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

from sqlalchemy import select

from backend.app.db.models import ImportHistory
from bot.handlers.admin import excel as excel_handler

SAMPLE = Path(__file__).resolve().parents[1] / "imports" / "namuna.xlsx"


def _message(file_name: str = "namuna.xlsx") -> MagicMock:
    message = MagicMock()
    document = MagicMock()
    document.file_name = file_name
    document.file_size = SAMPLE.stat().st_size
    message.document = document
    message.from_user.id = 7205040556
    return message


async def test_direct_upload_starts_import(session, monkeypatch) -> None:
    sent: list[str] = []

    async def fake_answer(target, text, **kwargs):
        sent.append(text)

    async def fake_require_admin(target, sess, cfg):
        return object()

    bot = MagicMock()

    async def fake_download(document):
        return io.BytesIO(SAMPLE.read_bytes())

    bot.download = fake_download

    state = MagicMock()
    state.set_state = AsyncMock()
    state.update_data = AsyncMock()
    state.get_data = AsyncMock(return_value={"import_mode": "all", "target_class": "", "target_day": 0})

    monkeypatch.setattr(excel_handler, "answer", fake_answer)
    monkeypatch.setattr(excel_handler, "require_admin", fake_require_admin)

    await excel_handler.direct_excel_document(_message(), state, session, bot)

    state.set_state.assert_awaited_once()
    assert any("Fayl qabul qilindi" in text for text in sent)
    assert any("Import ko'rib chiqish" in text for text in sent)
    assert any("Matematika" in text for text in sent)
    history = (await session.scalars(select(ImportHistory))).all()
    assert len(history) == 1
    assert history[0].status == "preview"


async def test_non_xlsx_ignored(session, monkeypatch) -> None:
    called = AsyncMock()

    async def fake_answer(target, text, **kwargs):
        called(text)

    monkeypatch.setattr(excel_handler, "answer", fake_answer)
    state = MagicMock()
    await excel_handler.direct_excel_document(_message("jadval.pdf"), state, session, MagicMock())
    called.assert_not_awaited()
