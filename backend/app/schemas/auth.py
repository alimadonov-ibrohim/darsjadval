"""Autentifikatsiya sxemalari."""

from __future__ import annotations

from pydantic import BaseModel, Field

from .user import UserDTO


class TelegramAuthRequest(BaseModel):
    # Bo'sh qiymat ham sxemadan o'tadi; xavfsizlik xizmati uni 422 emas,
    # tushunarli 401 xato sifatida qaytaradi.
    init_data: str = Field(default="", alias="initData")

    model_config = {"populate_by_name": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_hours: int = 12
    user: UserDTO
