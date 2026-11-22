"""Kelajakdagi rasmiy eMaktab provayderi uchun interfeys.

Bu faqat shartnoma. Hech qanday ruxsatsiz API chaqiruvi, login/parol saqlash
yoki soxta ma'lumot qaytarish yo'q. Rasmiy hujjatlar tasdiqlangach,
`OfficialProvider` shu protokolni amalga oshiradi.
"""

from __future__ import annotations

from typing import Protocol


class EmaktabProvider(Protocol):
    name: str

    async def connect(self, *, external_id: str, encrypted_token: str) -> None: ...

    async def grades(self, *, external_student_id: str) -> list[dict]: ...

    async def homework(self, *, external_student_id: str) -> list[dict]: ...

    async def attendance(self, *, external_student_id: str) -> list[dict]: ...
