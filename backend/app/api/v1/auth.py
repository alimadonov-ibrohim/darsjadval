"""Mini App autentifikatsiyasi."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from ...api.deps import current_settings
from ...core.config import Settings
from ...db.session import get_db
from ...schemas.auth import TelegramAuthRequest, TokenResponse
from ...services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/telegram", response_model=TokenResponse, summary="Telegram initData orqali kirish")
async def telegram_auth(
    body: TelegramAuthRequest,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(current_settings),
) -> TokenResponse:
    token, user = await AuthService.authenticate(db, init_data=body.init_data, settings=settings)
    return TokenResponse(
        access_token=token,
        expires_in_hours=settings.session_ttl_hours,
        user=user,
    )
