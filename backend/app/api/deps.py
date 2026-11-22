"""FastAPI dependency'lari."""

from __future__ import annotations

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ..core.config import Settings, get_settings
from ..core.errors import ForbiddenAppError, SecurityAppError
from ..core.security import decode_access_token
from ..db.models import User
from ..db.session import get_db
from ..repositories import users as user_repo

_bearer = HTTPBearer(auto_error=False)


def current_settings() -> Settings:
    return get_settings()


def bearer_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> str:
    if credentials is None or not credentials.credentials:
        raise SecurityAppError(" Authorization talab qilinadi", code="UNAUTHORIZED", status_code=401)
    return credentials.credentials


def current_telegram_id(
    token: str = Depends(bearer_token),
    settings: Settings = Depends(current_settings),
) -> int:
    return decode_access_token(token, settings.secret_key)


async def current_user(
    request: Request,
    db=Depends(get_db),
    telegram_id: int = Depends(current_telegram_id),
    settings: Settings = Depends(current_settings),
) -> User:
    user = await user_repo.get_by_telegram_id(db, telegram_id)
    if user is None:
        raise SecurityAppError("Foydalanuvchi topilmadi", code="USER_NOT_FOUND", status_code=401)
    if user.is_blocked:
        raise ForbiddenAppError("Foydalanuvchi bloklangan")
    request.state.telegram_id = telegram_id
    return user


async def require_admin(
    user: User = Depends(current_user),
    settings: Settings = Depends(current_settings),
) -> User:
    if user.telegram_id not in settings.admin_ids and not user.is_admin:
        raise ForbiddenAppError("Faqat administratorlar uchun")
    return user
