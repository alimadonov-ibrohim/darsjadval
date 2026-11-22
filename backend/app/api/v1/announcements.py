"""Foydalanuvchi e'lonlari."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from ...api.deps import current_user
from ...db.models import User
from ...db.session import get_db
from ...services.announcements import AnnouncementService

router = APIRouter(prefix="/announcements", tags=["announcements"])


@router.get("")
async def list_announcements(
    db: AsyncSession = Depends(get_db), user: User = Depends(current_user)
) -> list[dict]:
    return await AnnouncementService.for_user(db, user.class_id)
