"""Foydalanuvchi servislari."""

from __future__ import annotations

import re
from collections.abc import Iterable

from sqlalchemy.ext.asyncio import AsyncSession

from ..core.errors import (
    ConflictAppError,
    ForbiddenAppError,
    NotFoundAppError,
    RegistrationRequired,
    ValidationAppError,
)
from ..core.security import TelegramUser
from ..core.timeutils import utcnow
from ..db.models import User
from ..repositories import classes as class_repo
from ..repositories import misc as misc_repo
from ..repositories import users as repo
from ..schemas.user import UserDTO
from .emaktab import EmaktabService

_NAME_RE = re.compile(r"^[^\d<>@/\\]{2,100}$")


class UserService:
    @staticmethod
    def validate_name(value: str, field: str = "Ism") -> str:
        name = " ".join(str(value or "").split())
        if not _NAME_RE.match(name):
            raise ValidationAppError(f"{field} 2..100 belgidan iborat bo'lishi va raqam/smbollarsiz bo'lishi kerak")
        return name

    @staticmethod
    async def register(
        session: AsyncSession,
        *,
        telegram_id: int,
        first_name: str,
        last_name: str,
        class_name: str,
        username: str | None = None,
        admin_ids: Iterable[int] = (),
        school_id: int | None = None,
    ) -> User:
        if await repo.get_by_telegram_id(session, telegram_id):
            raise ConflictAppError("Bu Telegram ID allaqachon ro'yxatdan o'tgan")
        first = UserService.validate_name(first_name, "Ism")
        last = UserService.validate_name(last_name, "Familiya")
        school_class = await class_repo.get_by_name(session, class_name, school_id=school_id)
        if school_class is None:
            raise ValidationAppError(f"{class_name} sinfi mavjud emas")
        if not school_class.is_active:
            raise ValidationAppError(f"{school_class.name} sinfi hozir faol emas")
        user = await repo.create(
            session,
            telegram_id=telegram_id,
            first_name=first,
            last_name=last,
            school_class=school_class,
            username=username,
            is_admin=telegram_id in set(admin_ids),
        )
        if hasattr(user, "school_id") and user.school_id is None and school_class.school_id is not None:
            user.school_id = school_class.school_id
        return user

    @staticmethod
    async def from_telegram(
        session: AsyncSession,
        telegram_user: TelegramUser,
        *,
        admin_ids: Iterable[int] = (),
    ) -> User:
        user = await repo.get_by_telegram_id(session, telegram_user.id)
        if user is None:
            raise RegistrationRequired("Avval botda /start bilan ro'yxatdan o'ting")
        if user.is_blocked:
            raise ForbiddenAppError("Siz botdan foydalanish huquqidan mahrum qilingansiz")
        if telegram_user.id in set(admin_ids) and not user.is_admin:
            user.is_admin = True
        await repo.touch(session, user, username=telegram_user.username or None)
        return user

    @staticmethod
    async def to_dto(session: AsyncSession, user: User) -> UserDTO:
        connected = await EmaktabService.is_connected(session, user.id)
        return UserDTO.model_validate(user, from_attributes=True).model_copy(
            update={"emaktab_connected": connected}
        )

    @staticmethod
    async def list_for_admin(
        session: AsyncSession, *, class_name: str | None = None, search: str | None = None
    ) -> list[UserDTO]:
        users = await repo.list_users(session, class_name=class_name, search=search, limit=500)
        return [await UserService.to_dto(session, user) for user in users]

    @staticmethod
    async def set_blocked(session: AsyncSession, telegram_id: int, blocked: bool) -> UserDTO:
        user = await repo.get_by_telegram_id(session, telegram_id)
        if user is None:
            raise NotFoundAppError("Foydalanuvchi topilmadi")
        user.is_blocked = blocked
        user.last_active_at = utcnow()
        await session.flush()
        return await UserService.to_dto(session, user)

    @staticmethod
    async def update_profile(
        session: AsyncSession,
        user: User,
        *,
        first_name: str | None = None,
        last_name: str | None = None,
    ) -> User:
        """Foydalanuvchi o'z ismi/familiyasini tahrirlaganda."""
        if first_name is not None:
            user.first_name = UserService.validate_name(first_name, "Ism")
        if last_name is not None:
            user.last_name = UserService.validate_name(last_name, "Familiya")
        user.last_active_at = utcnow()
        await session.flush()
        return user

    @staticmethod
    async def set_reminders(session: AsyncSession, user: User, enabled: bool, minutes: int | None = None) -> None:
        if minutes is not None and minutes not in (5, 10, 15):
            raise ValidationAppError("Eslatma vaqti 5, 10 yoki 15 daqiqa bo'lishi kerak")
        user.reminders_enabled = enabled
        if minutes is not None:
            user.reminder_minutes = minutes
        await session.flush()

    @staticmethod
    async def request_class_change(session: AsyncSession, user: User, new_class_name: str) -> int:
        target = await class_repo.get_by_name(session, new_class_name)
        if target is None or not target.is_active:
            raise ValidationAppError("Tanlangan sinf mavjud emas yoki faol emas")
        if target.id == user.class_id:
            raise ValidationAppError("Siz allaqachon bu sinfdasiz")
        request = await misc_repo.create_class_change_request(
            session,
            user_id=user.id,
            from_class_id=user.class_id,
            to_class_id=target.id,
        )
        return request.id

    @staticmethod
    async def review_class_change(
        session: AsyncSession, request_id: int, approve: bool, reviewer_id: int, note: str = ""
    ) -> tuple[object, str]:
        from ..db.models import ClassChangeRequest

        item = await session.get(ClassChangeRequest, request_id)
        if item is None:
            raise NotFoundAppError("So'rov topilmadi")
        if item.status != "pending":
            raise ConflictAppError("Bu so'rov allaqachon ko'rib chiqilgan")
        if approve:
            target = await class_repo.get_by_id(session, item.to_class_id)
            if target is None:
                raise NotFoundAppError("Sinf topilmadi")
            user = await repo.get_by_id(session, item.user_id)
            if user is None:
                raise NotFoundAppError("Foydalanuvchi topilmadi")
            await repo.set_class(session, user, target)
        item.status = "approved" if approve else "rejected"
        item.review_note = note or None
        item.reviewed_by = reviewer_id
        item.reviewed_at = utcnow()
        await session.flush()
        return item, item.status
