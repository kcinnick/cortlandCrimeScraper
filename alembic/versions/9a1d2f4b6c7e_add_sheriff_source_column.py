"""add sheriff source attribution column

Revision ID: 9a1d2f4b6c7e
Revises: f3c912bf06cd
Create Date: 2026-11-28 14:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '9a1d2f4b6c7e'
down_revision: Union[str, None] = 'f3c912bf06cd'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('incident', sa.Column('cortlandCountySheriffSource', sa.VARCHAR(), nullable=True), schema='public')


def downgrade() -> None:
    op.drop_column('incident', 'cortlandCountySheriffSource', schema='public')

