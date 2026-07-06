"""v1 legacy readings table (inherited)

Recreates the table shape as it existed before Sentinel-Grid touched it: a
flat table with an autoincrement PK, no time-series awareness, and no
dedup. This is the brownfield starting point -- 0002 converts it to a
TimescaleDB hypertable without changing what the legacy writer inserts.

Revision ID: 0001
Revises:
Create Date: 2026-07-06

"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "readings",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("sensor_id", sa.String(), nullable=False),
        sa.Column("sensor_type", sa.String(), nullable=False),
        sa.Column("reading_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("unit", sa.String(), nullable=True),
        sa.Column("raw_payload", sa.JSON(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="readings_pkey"),
    )
    op.create_index("ix_readings_sensor_id", "readings", ["sensor_id"])


def downgrade() -> None:
    op.drop_index("ix_readings_sensor_id", table_name="readings")
    op.drop_table("readings")
