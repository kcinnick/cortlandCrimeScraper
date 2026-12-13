"""add incident_disposition table

Revision ID: c1f7a3b58d26
Revises: b9e6f2a07c14
Create Date: 2026-12-13 00:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c1f7a3b58d26'
down_revision: Union[str, Sequence[str], None] = 'b9e6f2a07c14'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'incident_disposition',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('incident_id', sa.Integer(), sa.ForeignKey('public.incident.id', ondelete='CASCADE'),
                  nullable=False),
        sa.Column('disposition', sa.String(), nullable=False),
        sa.Column('disposition_date', sa.Date()),
        sa.Column('court', sa.String()),
        sa.Column('sentence', sa.String()),
        sa.Column('notes', sa.Text()),
        sa.Column('source', sa.String(), nullable=False),
        sa.Column('source_url', sa.String(), nullable=False, server_default=''),
        sa.Column('evidence', sa.Text()),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.UniqueConstraint('incident_id', 'disposition', 'disposition_date', 'source_url',
                            name='uq_incident_disposition_event'),
        schema='public',
    )
    op.create_index('ix_incident_disposition_incident_id', 'incident_disposition', ['incident_id'], schema='public')


def downgrade() -> None:
    op.drop_index('ix_incident_disposition_incident_id', table_name='incident_disposition', schema='public')
    op.drop_table('incident_disposition', schema='public')
