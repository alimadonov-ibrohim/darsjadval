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

# Sovuq ishga tushirishda jadvallarni qayta-qayta tekshirib o'tirmaslik uchun.
SCHEMA_VERSION = "2026-12-04.1-multischool"
_schema_ready = False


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
        # pool_pre_ping har so'rovda qo'shimcha SELECT 1 yuboradi — serverless'da
        # bu sekinlik qo'shadi. O'rniga eskirgan ulanishlar vaqt bo'yicha yangilanadi.
        engine = create_async_engine(url, echo=echo, pool_pre_ping=False, pool_recycle=240)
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
    """Faqat lokal dev/test va serverless uchun. VPS'da Alembic ishlatiladi."""
    from . import models  # noqa: F401  — model'larni metadata'ga ro'yxatdan o'tkazish

    async with get_engine().begin() as connection:
        await connection.run_sync(Base.metadata.create_all)


# Telegram ID lari int32 dan oshadi (7.9 mlrd). Eski jadvallarda INTEGER bo'lib
# qolgan bo'lsa, sovuq ishga tushirishda BIGINT ga tuzatib qo'yamiz.
_TG_ID_COLUMNS = (
    ("users", "telegram_id"),
    ("announcements", "author_id"),
    ("admins", "telegram_id"),
    ("admins", "created_by"),
    ("import_history", "admin_id"),
    ("class_change_requests", "reviewed_by"),
    ("delivery_logs", "telegram_id"),
)


async def _ensure_bigint_columns() -> None:
    """Mavjud PostgreSQL jadvallaridagi Telegram ID ustunlarini BIGINT ga o'tkazish."""
    from sqlalchemy import text

    engine = get_engine()
    if engine.dialect.name != "postgresql":
        return
    async with engine.begin() as connection:
        for table, column in _TG_ID_COLUMNS:
            current = await connection.scalar(
                text(
                    "select data_type from information_schema.columns "
                    "where table_name = :t and column_name = :c"
                ),
                {"t": table, "c": column},
            )
            if current == "integer":
                await connection.execute(
                    text(f"ALTER TABLE {table} ALTER COLUMN {column} TYPE BIGINT")
                )


async def _sync_admin_flags() -> None:
    """ADMIN_IDS ro'yxatidagi foydalanuvchilarning is_admin bayrog'ini tiklash.

    Allaqachon ro'yxatdan o'tgan foydalanuvchi keyinroq admin qilinganda ham
    Mini App va API uning admin ekanligini ko'rishi uchun kerak.
    """
    from sqlalchemy import text

    admin_ids = sorted(get_settings().admin_ids)
    if not admin_ids:
        return
    params = {f"id_{index}": value for index, value in enumerate(admin_ids)}
    placeholders = ", ".join(f":{key}" for key in params)
    async with get_engine().begin() as connection:
        await connection.execute(
            text(f"UPDATE users SET is_admin = true WHERE telegram_id IN ({placeholders})"),
            params,
        )


async def _schema_version_ok() -> bool:
    """Bazada joriy schema belgisi bormi? (bitta tezkor so'rov)."""
    from .models import Setting

    try:
        async with session_scope() as session:
            item = await session.get(Setting, "schema_version")
            return bool(item and isinstance(item.value, dict) and item.value.get("version") == SCHEMA_VERSION)
    except Exception:
        return False


async def _mark_schema_version() -> None:
    from .models import Setting

    async with session_scope() as session:
        item = await session.get(Setting, "schema_version")
        if item is None:
            session.add(Setting(key="schema_version", value={"version": SCHEMA_VERSION}))
        else:
            item.value = {"version": SCHEMA_VERSION}


async def _migrate_class_names() -> None:
    """Eski 9-D nomini 9-C ga almashtirish (mavjud ma'lumotlar saqlanadi)."""
    from sqlalchemy import text

    async with get_engine().begin() as connection:
        try:
            old_id = await connection.scalar(text("select id from classes where name = '9-D' limit 1"))
        except Exception:
            return
        if old_id is None:
            return
        try:
            new_id = await connection.scalar(text("select id from classes where name = '9-C' limit 1"))
        except Exception:
            return
        if new_id is not None and int(new_id) != int(old_id):
            await connection.execute(
                text("update users set class_name = '9-C' where class_name = '9-D'")
            )
            return
        await connection.execute(
            text("update classes set name = '9-C', letter = 'C' where id = :old"), {"old": old_id}
        )
        await connection.execute(
            text("update users set class_name = '9-C' where class_name = '9-D'")
        )


async def _migrate_multi_school() -> None:
    """Bir maktabli tuzilmadan ko'p maktabga o'tkazish (sovuq migratsiya)."""
    from sqlalchemy import text

    engine = get_engine()
    async with engine.begin() as connection:
        # Ensure schools table exists (for very old DBs)
        try:
            await connection.scalar(text("select 1 from schools limit 1"))
        except Exception:
            if engine.dialect.name == "postgresql":
                await connection.execute(
                    text(
                        "create table if not exists schools ("
                        "id serial primary key, "
                        "name varchar(120) not null unique, "
                        "is_active boolean not null default true, "
                        "created_at timestamptz not null default now())"
                    )
                )
            else:
                await connection.execute(
                    text(
                        "create table if not exists schools ("
                        "id integer primary key autoincrement, "
                        "name varchar(120) not null unique, "
                        "is_active boolean not null default 1, "
                        "created_at datetime not null)"
                    )
                )
        sid = await connection.scalar(text("select id from schools where name = '20-maktab' limit 1"))
        if sid is None:
            if engine.dialect.name == "postgresql":
                await connection.execute(
                    text("insert into schools (name, is_active, created_at) values ('20-maktab', true, now())")
                )
            else:
                await connection.execute(
                    text("insert into schools (name, is_active, created_at) values ('20-maktab', 1, datetime('now'))")
                )
            sid = await connection.scalar(text("select id from schools where name = '20-maktab' limit 1"))
        sid = int(sid)
        if engine.dialect.name != "postgresql":
            cols = await connection.execute(text("PRAGMA table_info(classes)"))
            names = {r[1] for r in cols.fetchall()}
            if "school_id" not in names:
                await connection.execute(text("alter table classes add column school_id integer"))
            await connection.execute(text("update classes set school_id = :sid where school_id is null"), {"sid": sid})
            cols2 = await connection.execute(text("PRAGMA table_info(users)"))
            names2 = {r[1] for r in cols2.fetchall()}
            if "school_id" not in names2:
                await connection.execute(text("alter table users add column school_id integer"))
            await connection.execute(text("update users set school_id = :sid where school_id is null"), {"sid": sid})
            cols3 = await connection.execute(text("PRAGMA table_info(admins)"))
            names3 = {r[1] for r in cols3.fetchall()}
            if "school_id" not in names3:
                await connection.execute(text("alter table admins add column school_id integer"))
            return
        cols = await connection.execute(
            text("select column_name from information_schema.columns where table_name='classes'")
        )
        names = {r[0] for r in cols.fetchall()}
        if "school_id" not in names:
            await connection.execute(text("alter table classes add column school_id integer"))
        await connection.execute(text("update classes set school_id = :sid where school_id is null"), {"sid": sid})
        cols = await connection.execute(
            text("select column_name from information_schema.columns where table_name='users'")
        )
        names = {r[0] for r in cols.fetchall()}
        if "school_id" not in names:
            await connection.execute(text("alter table users add column school_id integer"))
        await connection.execute(text("update users set school_id = :sid where school_id is null"), {"sid": sid})
        cols = await connection.execute(
            text("select column_name from information_schema.columns where table_name='admins'")
        )
        names = {r[0] for r in cols.fetchall()}
        if "school_id" not in names:
            await connection.execute(text("alter table admins add column school_id integer"))


async def ensure_schema(*, seed: bool = True) -> None:
    """Vercel kabi muhitlarda birinchi so'rovda jadvallar va standart ma'lumotlar.

    Keyingi sovuq ishga tushirishlarda faqat bitta belgi so'rovi qilinadi.
    """
    global _schema_ready
    if _schema_ready:
        return
    if await _schema_version_ok():
        _schema_ready = True
        return

    await create_all()
    await _ensure_bigint_columns()
    await _sync_admin_flags()
    await _migrate_class_names()
    await _migrate_multi_school()
    if seed:
        from .seed import seed_all

        async with session_scope() as session:
            await seed_all(session)
    await _mark_schema_version()
    _schema_ready = True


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
