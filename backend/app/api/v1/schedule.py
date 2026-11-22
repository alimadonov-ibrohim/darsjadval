"""Jadval endpointlari."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from ...api.deps import current_user
from ...core.config import Settings, get_settings
from ...core.errors import AppError
from ...db.models import User
from ...db.session import get_db
from ...schemas.schedule import BellDTO, DayScheduleDTO, NextLessonDTO, WeekScheduleDTO
from ...services.schedule import ScheduleService

router = APIRouter(prefix="/schedule", tags=["schedule"])


def _class_name(user: User) -> str:
    if not user.class_name:
        raise AppError("Sinf tanlanmagan", code="NO_CLASS", status_code=400)
    return user.class_name


@router.get("/today", response_model=DayScheduleDTO)
async def today(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
    settings: Settings = Depends(get_settings),
) -> DayScheduleDTO:
    return await ScheduleService.today(db, _class_name(user), settings.timezone)


@router.get("/tomorrow", response_model=DayScheduleDTO)
async def tomorrow(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
    settings: Settings = Depends(get_settings),
) -> DayScheduleDTO:
    return await ScheduleService.tomorrow(db, _class_name(user), settings.timezone)


@router.get("/week", response_model=WeekScheduleDTO)
async def week(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
    settings: Settings = Depends(get_settings),
) -> WeekScheduleDTO:
    return await ScheduleService.week(db, _class_name(user), settings.timezone)


@router.get("/next", response_model=NextLessonDTO)
async def next_lesson(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
    settings: Settings = Depends(get_settings),
) -> NextLessonDTO:
    return await ScheduleService.next_lesson(db, _class_name(user), settings.timezone)


@router.get("/bells", response_model=list[BellDTO])
async def bells(db: AsyncSession = Depends(get_db), user: User = Depends(current_user)) -> list[BellDTO]:
    return list((await ScheduleService.bells(db)).values())
