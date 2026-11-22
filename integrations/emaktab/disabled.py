"""Rasmiy API hujjatlari tasdiqlanmaguncha ishlatiladigan o'chirilgan provayder."""

from __future__ import annotations

from backend.app.core.errors import AppError


class DisabledProvider:
    name = "disabled"

    @staticmethod
    def _deny() -> None:
        raise AppError(
            "Rasmiy eMaktab API hujjatlari tasdiqlanmaguncha integratsiya o'chirilgan",
            code="EMAKTAB_NOT_CONFIGURED",
            status_code=501,
        )

    async def connect(self, **kwargs) -> None:
        self._deny()

    async def grades(self, **kwargs) -> list[dict]:
        self._deny()

    async def homework(self, **kwargs) -> list[dict]:
        self._deny()

    async def attendance(self, **kwargs) -> list[dict]:
        self._deny()
