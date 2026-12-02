"""Test fixture'lari: izolyatsiya qilingan SQLite in-memory baza."""

from __future__ import annotations

from collections.abc import AsyncGenerator

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from backend.app.db import session as db_session
from backend.app.db.base import Base
from backend.app.db.seed import seed_all
import backend.app.db.models  # noqa: F401 — barcha modellarni ro'yxatga olish


@pytest.fixture
async def session() -> AsyncGenerator:
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    db_session.set_engine(engine)
    db_session._schema_ready = False
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    async with factory() as db:
        await seed_all(db)
        yield db
    await engine.dispose()
    await db_session.dispose_engine()
