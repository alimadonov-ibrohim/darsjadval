"""E'lonlar, bildirishnomalar, so'rovlar, tarix va sozlamalar."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.timeutils import utcnow
from ..db.models import (
    Announcement,
    ClassChangeRequest,
    DeliveryLog,
    ImportHistory,
    Notification,
    School,
    Setting,
)


async def get_or_create_default_school(session: AsyncSession) -> School:
    school = (await session.scalars(select(School).where(School.name == "20-maktab").limit(1))).first()
    if school is not None:
        return school
    school = School(name="20-maktab", is_active=True)
    session.add(school)
    await session.flush()
    return school


async def create_announcement(
    session: AsyncSession,
    *,
    text: str,
    author_id: int,
    author_name: str = "Administrator",
    target_class_id: int | None = None,
    photo_file_id: str | None = None,
    document_file_id: str | None = None,
    document_name: str | None = None,
) -> Announcement:
    item = Announcement(
        text=text,
        author_id=author_id,
        author_name=author_name,
        target_class_id=target_class_id,
        photo_file_id=photo_file_id,
        document_file_id=document_file_id,
        document_name=document_name,
    )
    session.add(item)
    await session.flush()
    return item


async def list_announcements(
    session: AsyncSession, *, class_id: int | None = None, limit: int = 20
) -> list[Announcement]:
    query = select(Announcement)
    if class_id is not None:
        query = query.where(
            (Announcement.target_class_id.is_(None)) | (Announcement.target_class_id == class_id)
        )
    else:
        query = query.where(Announcement.target_class_id.is_(None))
    query = query.order_by(Announcement.created_at.desc()).limit(limit)
    return list((await session.scalars(query)).all())


async def add_delivery_log(
    session: AsyncSession, announcement_id: int, telegram_id: int, status: str, error: str | None = None
) -> None:
    session.add(
        DeliveryLog(announcement_id=announcement_id, telegram_id=telegram_id, status=status, error=error)
    )
    await session.flush()


async def add_notification(
    session: AsyncSession,
    *,
    user_id: int,
    kind: str,
    title: str,
    body: str,
    dedupe_key: str | None = None,
    lesson_id: int | None = None,
    lesson_date=None,
    offset_minutes: int | None = None,
) -> Notification | None:
    if dedupe_key:
        exists = await session.scalar(
            select(Notification.id).where(Notification.dedupe_key == dedupe_key)
        )
        if exists:
            return None
    item = Notification(
        user_id=user_id,
        kind=kind,
        title=title,
        body=body,
        dedupe_key=dedupe_key,
        lesson_id=lesson_id,
        lesson_date=lesson_date,
        offset_minutes=offset_minutes,
    )
    session.add(item)
    await session.flush()
    return item


async def create_import_history(
    session: AsyncSession, *, admin_id: int, mode: str, file_name: str, stats: dict, payload: dict
) -> ImportHistory:
    item = ImportHistory(
        admin_id=admin_id,
        mode=mode,
        file_name=file_name,
        status="preview",
        stats=stats,
        payload=payload,
    )
    session.add(item)
    await session.flush()
    return item


async def get_import_history(session: AsyncSession, history_id: int) -> ImportHistory | None:
    return await session.get(ImportHistory, history_id)


async def create_class_change_request(
    session: AsyncSession, *, user_id: int, from_class_id: int | None, to_class_id: int
) -> ClassChangeRequest:
    item = ClassChangeRequest(
        user_id=user_id, from_class_id=from_class_id, to_class_id=to_class_id, status="pending"
    )
    session.add(item)
    await session.flush()
    return item


async def list_class_change_requests(
    session: AsyncSession, *, status: str = "pending"
) -> list[ClassChangeRequest]:
    return list(
        (
            await session.scalars(
                select(ClassChangeRequest)
                .where(ClassChangeRequest.status == status)
                .order_by(ClassChangeRequest.created_at)
            )
        ).all()
    )


async def get_setting(session: AsyncSession, key: str, default: dict | None = None) -> dict:
    item = await session.get(Setting, key)
    return dict(item.value) if item else dict(default or {})


async def set_setting(session: AsyncSession, key: str, value: dict) -> None:
    item = await session.get(Setting, key)
    if item is None:
        session.add(Setting(key=key, value=value))
    else:
        item.value = value
    await session.flush()
