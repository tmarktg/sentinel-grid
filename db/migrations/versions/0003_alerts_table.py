"""Alerts table

Alerts raised by the analytics engine on threshold/anomaly breach. The
partial unique index enforces dedup: only one open alert per
(sensor_id, alert_type) at a time. Acknowledging is terminal -- a fresh
breach after an ack opens a new alert rather than reopening the old one.

Revision ID: 0003
Revises: 0002
Create Date: 2026-07-13

"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "alerts",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("sensor_id", sa.String(), nullable=False),
        sa.Column("alert_type", sa.String(), nullable=False),
        sa.Column("severity", sa.String(), nullable=False),
        sa.Column("message", sa.String(), nullable=False),
        sa.Column("metric_value", sa.Float(), nullable=False),
        sa.Column("threshold_value", sa.Float(), nullable=True),
        sa.Column("status", sa.String(), nullable=False, server_default="open"),
        sa.Column("opened_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="alerts_pkey"),
    )
    op.create_index("ix_alerts_sensor_id", "alerts", ["sensor_id"])
    op.create_index("ix_alerts_status", "alerts", ["status"])
    op.execute(
        "CREATE UNIQUE INDEX ux_alerts_open_sensor_type "
        "ON alerts (sensor_id, alert_type) WHERE status = 'open'"
    )


def downgrade() -> None:
    op.execute("DROP INDEX ux_alerts_open_sensor_type")
    op.drop_index("ix_alerts_status", table_name="alerts")
    op.drop_index("ix_alerts_sensor_id", table_name="alerts")
    op.drop_table("alerts")
