"""Bot Excel importining preview → history → commit oqimi."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import select

from backend.app.db.models import ImportHistory, ScheduleSlot
from backend.app.repositories.misc import create_import_history, get_import_history
from backend.app.services.imports import (
    ImportIssue,
    ImportPreview,
    commit_import,
    parse_excel,
)

SAMPLE = Path(__file__).resolve().parents[1] / "imports" / "namuna.xlsx"


async def test_bot_excel_preview_history_commit(session) -> None:
    """Bot handleridagi bilan bir xil ketma-ketlik ishlashi shart."""
    preview = parse_excel(SAMPLE.read_bytes(), "namuna.xlsx", mode="all")
    assert not preview.errors

    history = await create_import_history(
        session,
        admin_id=7205040556,
        mode=preview.mode,
        file_name="namuna.xlsx",
        stats=preview.stats,
        payload=preview.as_dict(),
    )
    await session.flush()

    saved = await get_import_history(session, history.id)
    assert saved is not None
    payload = dict(saved.payload or {})
    rebuilt = ImportPreview(
        mode=str(payload.get("mode") or saved.mode or "all"),
        rows=list(payload.get("rows") or []),
        classes=list(payload.get("classes") or []),
    )
    for item in payload.get("errors") or []:
        if isinstance(item, dict):
            rebuilt.errors.append(ImportIssue(**item))
    for item in payload.get("warnings") or []:
        if isinstance(item, dict):
            rebuilt.warnings.append(ImportIssue(**item))

    stats = await commit_import(
        session,
        rebuilt,
        admin_id=7205040556,
        file_name=saved.file_name or "namuna.xlsx",
        history_id=saved.id,
    )
    await session.flush()

    assert stats["added"] == 2
    slots = (await session.scalars(select(ScheduleSlot))).all()
    assert len(slots) == 2
    record = await session.get(ImportHistory, saved.id)
    assert record is not None and record.status == "committed"
