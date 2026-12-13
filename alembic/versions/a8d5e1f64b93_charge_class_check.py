"""enforce the closed set of charge_class values

Revision ID: a8d5e1f64b93
Revises: f7c4d0e53a82
Create Date: 2026-12-12 23:30:00.000000

"""
from typing import Sequence, Union

from alembic import op


revision: str = 'a8d5e1f64b93'
down_revision: Union[str, Sequence[str], None] = 'f7c4d0e53a82'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        UPDATE public.charges SET charge_class = CASE lower(charge_class)
            WHEN 'felonies' THEN 'felony' WHEN 'misdemeanors' THEN 'misdemeanor'
            WHEN 'violations' THEN 'violation' ELSE 'uncategorized' END
        WHERE charge_class IS NOT NULL
          AND charge_class NOT IN ('felony', 'misdemeanor', 'violation', 'traffic_infraction', 'uncategorized')
    """)
    op.create_check_constraint(
        'ck_charges_charge_class', 'charges',
        "charge_class IS NULL OR charge_class IN "
        "('felony', 'misdemeanor', 'violation', 'traffic_infraction', 'uncategorized')",
        schema='public')


def downgrade() -> None:
    op.drop_constraint('ck_charges_charge_class', 'charges', schema='public', type_='check')
