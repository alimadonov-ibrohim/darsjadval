"""Foydalanuvchi profili."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from ...api.deps import current_user
from ...core.text import clean
from ...db.models import User
from ...db.session import get_db
from ...schemas.common import OkResponse
from ...schemas.user import ProfileUpdateRequest, UserDTO
from ...services.users import UserService

router = APIRouter(tags=["profile"])


@router.get("/me", response_model=UserDTO)
async def get_me(db: AsyncSession = Depends(get_db), user: User = Depends(current_user)) -> UserDTO:
    return await UserService.to_dto(db, user)


@router.patch("/me", response_model=UserDTO)
async def update_me(
    body: ProfileUpdateRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
) -> UserDTO:
    await UserService.update_profile(
        db,
        user,
        first_name=body.first_name,
        last_name=body.last_name,
    )
    return await UserService.to_dto(db, user)


@router.post("/profile/class-change", response_model=OkResponse)
async def request_class_change(
    body: dict,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
) -> OkResponse:
    from ...schemas.admin import ChangeClassRequest

    payload = ChangeClassRequest(**body)
    await UserService.request_class_change(db, user, clean(payload.class_name, limit=16))
    return OkResponse()
