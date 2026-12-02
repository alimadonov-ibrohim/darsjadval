"""PostgreSQL/SQLite asosidagi Aiogram FSM storage.

Serverless muhitda (Vercel) har bir so'rov boshqa jarayonda ishlashi mumkin,
shuning uchun ``MemoryStorage`` ko'p bosqichli admin oqimlarini buzadi.
Bu storage holatni ``fsm_states`` jadvalida saqlaydi.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Mapping
from typing import Any

from aiogram.fsm.state import State
from aiogram.fsm.storage.base import BaseStorage, DefaultKeyBuilder, StateType, StorageKey

from backend.app.core.timeutils import utcnow
from backend.app.db.models import FsmState
from backend.app.db.session import session_scope

log = logging.getLogger(__name__)


def _state_value(state: StateType) -> str | None:
    if state is None:
        return None
    if isinstance(state, str):
        return state
    return state.state


def _dumps(data: Mapping[str, Any]) -> str:
    """JSON'ga yozib bo'lmaydigan qiymatlarni matnga aylantirib saqlaydi."""
    return json.dumps(dict(data), ensure_ascii=False, default=str)


def _loads(raw: str | dict | None) -> dict[str, Any]:
    if raw is None:
        return {}
    if isinstance(raw, dict):
        return raw
    try:
        value = json.loads(raw)
    except (TypeError, ValueError):
        log.warning("FSM ma'lumotlari o'qilmadi, bo'sh deb qabul qilindi")
        return {}
    return value if isinstance(value, dict) else {}


class DbStorage(BaseStorage):
    """FSM holatlarini bazada saqlovchi storage (Redis talab qilmaydi)."""

    def __init__(self) -> None:
        self.key_builder = DefaultKeyBuilder(with_bot_id=True, with_destiny=True)

    def _key(self, key: StorageKey) -> str:
        return self.key_builder.build(key)

    async def set_state(self, key: StorageKey, state: StateType = None) -> None:
        value = _state_value(state)
        async with session_scope() as session:
            row = await session.get(FsmState, self._key(key))
            if row is None:
                session.add(
                    FsmState(key=self._key(key), state=value, data={}, updated_at=utcnow())
                )
            else:
                row.state = value
                row.updated_at = utcnow()

    async def get_state(self, key: StorageKey) -> str | None:
        async with session_scope() as session:
            row = await session.get(FsmState, self._key(key))
            return row.state if row else None

    async def set_data(self, key: StorageKey, data: Mapping[str, Any]) -> None:
        async with session_scope() as session:
            row = await session.get(FsmState, self._key(key))
            if row is None:
                session.add(
                    FsmState(
                        key=self._key(key), state=None, data=_loads(_dumps(data)), updated_at=utcnow()
                    )
                )
            else:
                row.data = _loads(_dumps(data))
                row.updated_at = utcnow()

    async def get_data(self, key: StorageKey) -> dict[str, Any]:
        async with session_scope() as session:
            row = await session.get(FsmState, self._key(key))
            return _loads(row.data) if row else {}

    async def clear(self, key: StorageKey) -> None:
        async with session_scope() as session:
            row = await session.get(FsmState, self._key(key))
            if row:
                await session.delete(row)

    async def close(self) -> None:
        """Ulanish umumiy db_session tomonidan boshqariladi."""
        return None
