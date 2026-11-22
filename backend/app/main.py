"""FastAPI kirish nuqtasi.

Ishga tushirish:
    uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .api.v1.router import router as v1_router
from .core.config import get_settings
from .core.errors import AppError
from .core.logging import setup_logging
from .db import session as db_session

log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    setup_logging(settings.log_level)
    db_session.init_engine(settings.database_url)
    if settings.is_sqlite:
        # Lokal dev/test uchun avtomatik jadvallar; production'da Alembic.
        from .db.seed import seed_all

        await db_session.create_all()
        async with db_session.session_scope() as session:
            await seed_all(session)
    log.info("FastAPI tayyor: %s", settings.database_url.split("@")[-1])
    yield
    await db_session.dispose_engine()
    log.info("FastAPI to'xtatildi")


app = FastAPI(
    title="DARSJADVAL API",
    version="1.0.0",
    description="Maktab dars jadvali, e'lonlar va Mini App API",
    lifespan=lifespan,
)

settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(v1_router)


@app.exception_handler(AppError)
async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": exc.code, "message": exc.message}},
    )


@app.exception_handler(Exception)
async def unexpected_error_handler(_: Request, exc: Exception) -> JSONResponse:
    log.exception("Kutilmagan xatolik: %s", exc)
    return JSONResponse(
        status_code=500,
        content={"error": {"code": "INTERNAL_ERROR", "message": "Serverda kutilmagan xatolik yuz berdi"}},
    )


@app.get("/health", tags=["system"])
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "darsjadval-api"}
