"""add waiting messages

Revision ID: b2c9f8a1d301
Revises: d7a1c4e2f901
Create Date: 2026-12-15
"""
from alembic import op
import sqlalchemy as sa

revision = 'b2c9f8a1d301'
down_revision = 'd7a1c4e2f901'
branch_labels = None
dependencies = None


def upgrade():
    op.create_table(
        'waiting_messages',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('message', sa.String(length=300), nullable=False),
        sa.Column('enabled', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('display_order', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
    )


def downgrade():
    op.drop_table('waiting_messages')
