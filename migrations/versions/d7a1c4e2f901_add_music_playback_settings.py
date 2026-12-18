"""add music playback settings

Revision ID: d7a1c4e2f901
Revises: cf49e560c785
Create Date: 2026-12-14
"""
from alembic import op
import sqlalchemy as sa

revision = 'd7a1c4e2f901'
down_revision = 'cf49e560c785'
branch_labels = None
dependencies = None


def upgrade():
    op.add_column('appearance_settings', sa.Column('crossfade_seconds', sa.Integer(), nullable=False, server_default='0'))
    op.add_column('appearance_settings', sa.Column('now_playing_seconds', sa.Integer(), nullable=False, server_default='6'))


def downgrade():
    op.drop_column('appearance_settings', 'now_playing_seconds')
    op.drop_column('appearance_settings', 'crossfade_seconds')
