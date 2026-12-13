"""make incident_location.location_text_normalized unique (merging duplicates)

Revision ID: e6b3c9d42f71
Revises: d5a2b8c31e60
Create Date: 2026-12-12 19:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'e6b3c9d42f71'
down_revision: Union[str, Sequence[str], None] = 'd5a2b8c31e60'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Keep one row per normalized text: prefer a geocoded row, then the lowest id.
    op.execute(sa.text("""
        CREATE TEMP TABLE location_keep ON COMMIT DROP AS
        SELECT DISTINCT ON (location_text_normalized) location_text_normalized, id AS keep_id
        FROM public.incident_location
        ORDER BY location_text_normalized, (latitude IS NULL), id
    """))
    op.execute(sa.text("""
        UPDATE public.incident i SET incident_location_id = k.keep_id
        FROM public.incident_location l
        JOIN location_keep k ON k.location_text_normalized = l.location_text_normalized
        WHERE i.incident_location_id = l.id AND l.id <> k.keep_id
    """))
    op.execute(sa.text("""
        DELETE FROM public.incident_location l USING location_keep k
        WHERE l.location_text_normalized = k.location_text_normalized AND l.id <> k.keep_id
    """))
    op.drop_index('ix_incident_location_location_text_normalized',
                  table_name='incident_location', schema='public')
    op.create_index('ix_incident_location_location_text_normalized', 'incident_location',
                    ['location_text_normalized'], unique=True, schema='public')


def downgrade() -> None:
    op.drop_index('ix_incident_location_location_text_normalized',
                  table_name='incident_location', schema='public')
    op.create_index('ix_incident_location_location_text_normalized', 'incident_location',
                    ['location_text_normalized'], unique=False, schema='public')
