"""Strukturaviy ma'lumotlarni bazaga kiritish (PostgreSQL uchun).

Ishga tushirish (darsjadval/ papkasidan):
    python -m backend.seed
"""

from __future__ import annotations

import asyncio

from backend.app.core.config import get_settings
from backend.app.core.logging import setup_logging
from backend.app.db import session as db_session
from backend.app.db.seed import seed_all


async def main() -> None:
    settings = get_settings()
    setup_logging(settings.log_level)
    db_session.init_engine(settings.database_url)
    async with db_session.session_scope() as session:
        await seed_all(session)
    await db_session.dispose_engine()
    print("Sinflar (5-A..11-C) va qo'ng'iroq jadvali tayyor.")


if __name__ == "__main__":
    asyncio.run(main())
