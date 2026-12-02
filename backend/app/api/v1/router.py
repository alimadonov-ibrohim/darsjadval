"""v1 routerlar agregatori."""

from __future__ import annotations

from fastapi import APIRouter

from . import admin, announcements, auth, emaktab, me, quiz, schedule

router = APIRouter(prefix="/api/v1")
router.include_router(auth.router)
router.include_router(me.router)
router.include_router(schedule.router)
router.include_router(emaktab.router)
router.include_router(announcements.router)
router.include_router(quiz.router)
router.include_router(admin.router)
