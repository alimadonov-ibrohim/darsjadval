"""Autentifikatsiya sxemalari."""

from __future__ import annotations

from pydantic import BaseModel, Field

from .user import UserDTO


class TelegramAuthRequest(BaseModel):
    init_data: str = Field(alias="initData", min_length=10)

    model_config = {"populate_by_name": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_hours: int = 12
    user: UserDTO
