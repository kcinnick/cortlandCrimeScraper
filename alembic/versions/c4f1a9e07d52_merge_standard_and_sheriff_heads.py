"""merge standard-source and sheriff/location branches

Revision ID: c4f1a9e07d52
Revises: 2d63442efb4e, b7e2c4d1f8aa
Create Date: 2026-12-12 17:00:00.000000

"""
from typing import Sequence, Union


# revision identifiers, used by Alembic.
revision: str = 'c4f1a9e07d52'
down_revision: Union[str, Sequence[str], None] = ('2d63442efb4e', 'b7e2c4d1f8aa')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
