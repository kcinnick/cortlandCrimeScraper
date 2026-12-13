"""add incident_judgment table for LLM-judge results

Revision ID: b9e6f2a07c14
Revises: a8d5e1f64b93
Create Date: 2026-12-12 23:55:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'b9e6f2a07c14'
down_revision: Union[str, Sequence[str], None] = 'a8d5e1f64b93'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'incident_judgment',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('incident_id', sa.Integer(), sa.ForeignKey('public.incident.id', ondelete='CASCADE'),
                  nullable=False, unique=True),
        sa.Column('article_id', sa.Integer(), sa.ForeignKey('public.article.id'), nullable=True),
        sa.Column('verdict', sa.String(), nullable=False),
        sa.Column('confidence', sa.Float(), nullable=False),
        sa.Column('field_checks', sa.Text()),
        sa.Column('issues', sa.Text()),
        sa.Column('evidence', sa.Text()),
        sa.Column('model', sa.String()),
        sa.Column('judged_at', sa.DateTime(), nullable=False),
        schema='public',
    )
    op.create_index('ix_incident_judgment_article_id', 'incident_judgment', ['article_id'], schema='public')


def downgrade() -> None:
    op.drop_index('ix_incident_judgment_article_id', table_name='incident_judgment', schema='public')
    op.drop_table('incident_judgment', schema='public')
