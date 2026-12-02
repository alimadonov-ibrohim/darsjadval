"""Vercel serverless kirish nuqtasi.

Telegram update'lari ``POST /api/telegram/webhook`` ga keladi; fon jarayoni
o'rniga Vercel Cron (yoki tashqi cron) ``/api/cron/*`` endpointlarini chaqiradi.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.cron import attach_cron  # noqa: E402
from backend.app.main import app  # noqa: E402
from backend.app.webhook import attach_webhook  # noqa: E402

attach_webhook(app)
attach_cron(app)
