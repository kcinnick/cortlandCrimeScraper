"""add incident.article_id foreign key and backfill from source URLs

Revision ID: d5a2b8c31e60
Revises: c4f1a9e07d52
Create Date: 2026-12-12 18:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'd5a2b8c31e60'
down_revision: Union[str, Sequence[str], None] = 'c4f1a9e07d52'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('incident', sa.Column('article_id', sa.Integer(), nullable=True), schema='public')
    op.create_foreign_key('fk_incident_article_id', 'incident', 'article', ['article_id'], ['id'],
                          source_schema='public', referent_schema='public')
    op.create_index('ix_incident_article_id', 'incident', ['article_id'], schema='public')
    # Primary article preference: Standard, then Voice, then Sheriff. Incidents
    # whose source is a legacy PDF path stay NULL.
    for column in ('cortlandStandardSource', 'cortlandVoiceSource', 'cortlandCountySheriffSource'):
        op.execute(sa.text(
            f'UPDATE public.incident i SET article_id = a.id FROM public.article a '
            f'WHERE i.article_id IS NULL AND i."{column}" = a.url'))


def downgrade() -> None:
    op.drop_index('ix_incident_article_id', table_name='incident', schema='public')
    op.drop_constraint('fk_incident_article_id', 'incident', schema='public', type_='foreignkey')
    op.drop_column('incident', 'article_id', schema='public')
