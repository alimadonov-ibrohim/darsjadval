"""E'lonlar va tarqatish statistikasi."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.text import esc
from ..db.models import Announcement, DeliveryLog, SchoolClass
from ..repositories import misc as repo


class AnnouncementService:
    @staticmethod
    async def create(
        session: AsyncSession,
        *,
        text: str,
        author_id: int,
        target_class_name: str | None = None,
        author_name: str = "Administrator",
        photo_file_id: str | None = None,
        document_file_id: str | None = None,
        document_name: str | None = None,
    ) -> Announcement:
        target_id = None
        if target_class_name:
            item = await session.scalar(select(SchoolClass).where(SchoolClass.name == target_class_name.upper()))
            if item is None:
                target_id = None
            else:
                target_id = item.id
        return await repo.create_announcement(
            session,
            text=text.strip(),
            author_id=author_id,
            author_name=author_name,
            target_class_id=target_id,
            photo_file_id=photo_file_id,
            document_file_id=document_file_id,
            document_name=document_name,
        )

    @staticmethod
    async def for_user(session: AsyncSession, class_id: int | None, limit: int = 10) -> list[dict]:
        items = await repo.list_announcements(session, class_id=class_id, limit=limit)
        return [
            {
                "id": item.id,
                "text": item.text,
                "author_name": item.author_name,
                "target_class": item.target_class.name if item.target_class else "Barcha sinflar",
                "created_at": item.created_at.isoformat() if item.created_at else "",
                "has_photo": bool(item.photo_file_id),
                "has_document": bool(item.document_file_id),
            }
            for item in items
        ]

    @staticmethod
    def format(item: dict) -> str:
        return (
            f"📢 <b>{esc(item['target_class'])}</b>\n\n"
            f"{esc(item['text'])}\n\n"
            f"<i>{esc(item['author_name'])} · {esc(item['created_at'][:10])}</i>"
        )

    @staticmethod
    async def stats(session: AsyncSession, announcement_id: int) -> dict:
        rows = await session.execute(
            select(DeliveryLog.status, func.count()).where(DeliveryLog.announcement_id == announcement_id).group_by(DeliveryLog.status)
        )
        result = {status: count for status, count in rows.all()}
        return {"sent": result.get("sent", 0), "failed": result.get("failed", 0)}
