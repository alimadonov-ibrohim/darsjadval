"""Telegram ID lari int32 ga sig'maganligi uchun BIGINT ga o'tkazish.

Revision ID: a1b2c3d4e5f6
Revises: f5a1c2d3e4b6
Create Date: 2026-11-22
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "a1b2c3d4e5f6"
down_revision = "f5a1c2d3e4b6"
branch_labels = None
depends_on = None

# (jadval, ustun) — Telegram foydalanuvchi/admin ID larini saqlaydiganlar.
TG_ID_COLUMNS = (
    ("users", "telegram_id"),
    ("announcements", "author_id"),
    ("admins", "telegram_id"),
    ("admins", "created_by"),
    ("import_history", "admin_id"),
    ("class_change_requests", "reviewed_by"),
    ("delivery_logs", "telegram_id"),
)


def upgrade() -> None:
    for table, column in TG_ID_COLUMNS:
        op.alter_column(
            table,
            column,
            existing_type=sa.Integer(),
            type_=sa.BigInteger(),
            existing_nullable=column in {"created_by", "reviewed_by"},
        )


def downgrade() -> None:
    for table, column in reversed(TG_ID_COLUMNS):
        op.alter_column(
            table,
            column,
            existing_type=sa.BigInteger(),
            type_=sa.Integer(),
            existing_nullable=column in {"created_by", "reviewed_by"},
        )
