"""Engine va async sessiya boshqaruvi."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from ..core.config import get_settings
from .base import Base

_engine: AsyncEngine | None = None
_factory: async_sessionmaker[AsyncSession] | None = None


def _prepare_sqlite_path(url: str) -> str:
    prefix = "sqlite+aiosqlite:///"
    if not url.startswith(prefix):
        return url
    raw = url[len(prefix):]
    if raw in (":memory:", "") or raw.startswith("file:"):
        return url
    path = Path(raw)
    if not path.is_absolute():
        path = Path.cwd() / path
    path.parent.mkdir(parents=True, exist_ok=True)
    return f"{prefix}{path.as_posix()}"


def init_engine(url: str | None = None, *, echo: bool = False) -> AsyncEngine:
    """Engine yaratish. Bot va FastAPI ishga tushganda chaqiriladi."""
    global _engine, _factory
    url = url or get_settings().database_url
    url = _prepare_sqlite_path(url)
    if url.startswith("sqlite"):
        engine = create_async_engine(url, echo=echo, poolclass=NullPool)
    else:
        engine = create_async_engine(url, echo=echo, pool_pre_ping=True)
    _engine = engine
    _factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    return engine


def set_engine(engine: AsyncEngine) -> AsyncEngine:
    """Testlar uchun tayyor engine'ni o'rnatish."""
    global _engine, _factory
    _engine = engine
    _factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    return engine


def get_engine() -> AsyncEngine:
    if _engine is None:
        init_engine()
    assert _engine is not None
    return _engine


def session_factory() -> async_sessionmaker[AsyncSession]:
    if _factory is None:
        init_engine()
    assert _factory is not None
    return _factory


@asynccontextmanager
async def session_scope() -> AsyncGenerator[AsyncSession, None]:
    """Bot servislari uchun qisqa muddatli sessiya."""
    async with session_factory()() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency: muvaffaqiyatli so'rov oxirida commit qiladi."""
    async with session_factory()() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def create_all() -> None:
    """Faqat lokal dev/test uchun. Production'da Alembic ishlatiladi."""
    async with get_engine().begin() as connection:
        await connection.run_sync(Base.metadata.create_all)


async def drop_all() -> None:
    async with get_engine().begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)


async def dispose_engine() -> None:
    global _engine, _factory
    if _engine is not None:
        await _engine.dispose()
    _engine = None
    _factory = None


def new_session() -> AsyncSession:
    return session_factory()()
