"""Baholar / vazifalar / davomat — rasmiy eMaktab ulanishi yo'q bo'lganda bo'sh javob."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from ...api.deps import current_user
from ...db.models import User
from ...db.session import get_db
from ...services.emaktab import EmaktabService

router = APIRouter(tags=["emaktab"])


@router.get("/grades")
async def grades(db: AsyncSession = Depends(get_db), user: User = Depends(current_user)) -> dict:
    return await EmaktabService.grades(db, user.id)


@router.get("/homework")
async def homework(db: AsyncSession = Depends(get_db), user: User = Depends(current_user)) -> dict:
    return await EmaktabService.homework(db, user.id)


@router.get("/attendance")
async def attendance(db: AsyncSession = Depends(get_db), user: User = Depends(current_user)) -> dict:
    return await EmaktabService.attendance(db, user.id)


@router.post("/emaktab/connect")
async def connect(db: AsyncSession = Depends(get_db), user: User = Depends(current_user)) -> dict:
    await EmaktabService.connect(db, user.id)
    return {"ok": True}
