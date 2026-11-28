"""add normalized incident location table

Revision ID: b7e2c4d1f8aa
Revises: 9a1d2f4b6c7e
Create Date: 2026-11-28 15:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b7e2c4d1f8aa'
down_revision: Union[str, None] = '9a1d2f4b6c7e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'incident_location',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('location_text', sa.String(), nullable=False),
        sa.Column('location_text_normalized', sa.String(), nullable=False),
        sa.Column('latitude', sa.String(), nullable=True),
        sa.Column('longitude', sa.String(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        schema='public',
    )
    op.create_index(
        'ix_incident_location_location_text_normalized',
        'incident_location',
        ['location_text_normalized'],
        unique=False,
        schema='public',
    )

    op.add_column('incident', sa.Column('incident_location_id', sa.Integer(), nullable=True), schema='public')
    op.create_index('ix_incident_incident_location_id', 'incident', ['incident_location_id'], unique=False, schema='public')
    op.create_foreign_key(
        'fk_incident_incident_location_id',
        'incident',
        'incident_location',
        ['incident_location_id'],
        ['id'],
        source_schema='public',
        referent_schema='public',
    )


def downgrade() -> None:
    op.drop_constraint('fk_incident_incident_location_id', 'incident', schema='public', type_='foreignkey')
    op.drop_index('ix_incident_incident_location_id', table_name='incident', schema='public')
    op.drop_column('incident', 'incident_location_id', schema='public')

    op.drop_index('ix_incident_location_location_text_normalized', table_name='incident_location', schema='public')
    op.drop_table('incident_location', schema='public')

