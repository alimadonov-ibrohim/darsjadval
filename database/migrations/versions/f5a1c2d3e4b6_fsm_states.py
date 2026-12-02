"""fsm states

Revision ID: f5a1c2d3e4b6
Revises: 0ce2b0c699a9
Create Date: 2026-11-22 18:00:00.000000
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = 'f5a1c2d3e4b6'
down_revision = '0ce2b0c699a9'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'fsm_states',
        sa.Column('key', sa.String(length=255), nullable=False),
        sa.Column('state', sa.String(length=128), nullable=True),
        sa.Column('data', sa.JSON(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('key'),
    )


def downgrade() -> None:
    op.drop_table('fsm_states')
