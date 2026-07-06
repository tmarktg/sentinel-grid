"""Convert readings to a TimescaleDB hypertable and add dedup support

The v1 writer only ever INSERTs (columns: sensor_id, sensor_type,
reading_time, value, unit) and never references the `id` column directly,
so changing the primary key and adding a uniqueness constraint on
(sensor_id, reading_time) does not change anything it depends on.
See docs/adr/0001 and docs/adr/0003.

Revision ID: 0002
Revises: 0001
Create Date: 2026-07-06

"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS timescaledb")

    # Hypertables require the partitioning column in any unique/primary key,
    # so the existing id-only PK has to be dropped and widened.
    op.drop_constraint("readings_pkey", "readings", type_="primary")
    op.execute("SELECT create_hypertable('readings', 'reading_time', migrate_data => true)")
    op.create_primary_key("readings_pkey", "readings", ["id", "reading_time"])

    # Idempotency key the ingestion service upserts against (ON CONFLICT).
    op.create_unique_constraint(
        "uq_readings_sensor_reading_time", "readings", ["sensor_id", "reading_time"]
    )


def downgrade() -> None:
    op.drop_constraint("uq_readings_sensor_reading_time", "readings", type_="unique")
    op.drop_constraint("readings_pkey", "readings", type_="primary")
    op.create_primary_key("readings_pkey", "readings", ["id"])
    # TimescaleDB does not support converting a hypertable back to a plain
    # table in-place; a true downgrade would require recreating the table.
    # Left as a manual step if ever needed -- not expected in practice.
