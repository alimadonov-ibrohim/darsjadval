"""Mini App autentifikatsiyasi."""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy.ext.asyncio import AsyncSession

from ..core.config import Settings
from ..core.errors import ForbiddenAppError, SecurityAppError
from ..core.security import create_access_token, validate_init_data
from ..schemas.user import UserDTO
from .users import UserService


class AuthService:
    @staticmethod
    async def authenticate(
        session: AsyncSession,
        *,
        init_data: str,
        settings: Settings,
        admin_ids: Iterable[int] | None = None,
    ) -> tuple[str, UserDTO]:
        if not init_data:
            raise SecurityAppError(
                "Mini app faqat Telegram ichida ishlaydi. Bot orqali oching.",
                code="TELEGRAM_REQUIRED",
            )
        validated = validate_init_data(init_data, settings.bot_token)
        user = await UserService.from_telegram(
            session,
            validated.user,
            admin_ids=admin_ids if admin_ids is not None else settings.admin_ids,
        )
        if user.is_blocked:
            raise ForbiddenAppError("Foydalanuvchi bloklangan")
        token = create_access_token(
            user.telegram_id, settings.secret_key, ttl_hours=settings.session_ttl_hours
        )
        return token, await UserService.to_dto(session, user)
