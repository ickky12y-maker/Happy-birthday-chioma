"""add sharing and encrypted access fields

Revision ID: e21d7a4c9f30
Revises: b2c9f8a1d301
Create Date: 2026-12-16
"""
from datetime import datetime, timezone
import uuid

from alembic import op
import sqlalchemy as sa


revision = 'e21d7a4c9f30'
down_revision = 'b2c9f8a1d301'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('birthday_settings', sa.Column('access_code_encrypted', sa.Text(), nullable=True))
    op.add_column('photos', sa.Column('share_ref', sa.String(length=32), nullable=True))

    connection = op.get_bind()
    for (photo_id,) in connection.execute(sa.text('SELECT id FROM photos WHERE share_ref IS NULL')):
        connection.execute(
            sa.text('UPDATE photos SET share_ref = :share_ref WHERE id = :photo_id'),
            {'share_ref': uuid.uuid4().hex, 'photo_id': photo_id},
        )

    op.alter_column('photos', 'share_ref', existing_type=sa.String(length=32), nullable=False)
    op.create_unique_constraint('uq_photos_share_ref', 'photos', ['share_ref'])
    op.create_table(
        'experience_shares',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('kind', sa.String(length=20), nullable=False),
        sa.Column('enabled', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('token_hash', sa.String(length=64), nullable=True),
        sa.Column('token_encrypted', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('kind', name='uq_experience_shares_kind'),
        sa.UniqueConstraint('token_hash', name='uq_experience_shares_token_hash'),
    )

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    shares = sa.table(
        'experience_shares',
        sa.column('kind', sa.String(length=20)),
        sa.column('enabled', sa.Boolean()),
        sa.column('created_at', sa.DateTime()),
        sa.column('updated_at', sa.DateTime()),
    )
    op.bulk_insert(shares, [
        {'kind': 'private', 'enabled': False, 'created_at': now, 'updated_at': now},
        {'kind': 'public', 'enabled': True, 'created_at': now, 'updated_at': now},
        {'kind': 'waiting', 'enabled': False, 'created_at': now, 'updated_at': now},
        {'kind': 'family', 'enabled': False, 'created_at': now, 'updated_at': now},
    ])


def downgrade():
    op.drop_table('experience_shares')
    op.drop_constraint('uq_photos_share_ref', 'photos', type_='unique')
    op.drop_column('photos', 'share_ref')
    op.drop_column('birthday_settings', 'access_code_encrypted')
