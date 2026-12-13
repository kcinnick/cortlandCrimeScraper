"""unique indexes preventing duplicate incidents and charges

Revision ID: f7c4d0e53a82
Revises: e6b3c9d42f71
Create Date: 2026-12-12 22:50:00.000000

Run scripts/dedupe_records.py --apply first; the index creation fails if duplicates remain.
"""
from typing import Sequence, Union

from alembic import op


revision: str = 'f7c4d0e53a82'
down_revision: Union[str, Sequence[str], None] = 'e6b3c9d42f71'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        CREATE UNIQUE INDEX uq_incident_person_report_charges_details ON public.incident (
            (COALESCE(accused_name, '')), incident_reported_date,
            md5(COALESCE(charges, '')), md5(COALESCE(details, '')))
        WHERE accused_name IS NOT NULL
    """)
    op.execute("""
        CREATE UNIQUE INDEX uq_charges_incident_description_name_counts ON public.charges (
            incident_id, md5(COALESCE(charge_description, '')), (COALESCE(charged_name, '')), (COALESCE(counts, 0)))
    """)


def downgrade() -> None:
    op.execute('DROP INDEX IF EXISTS public.uq_charges_incident_description_name_counts')
    op.execute('DROP INDEX IF EXISTS public.uq_incident_person_report_charges_details')
