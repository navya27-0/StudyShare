"""Enforce unique engagement_events.key for atomic cross-worker deduplication.

Revision ID: 0007_unique_engagement_key
Revises: 0006_version_verification
Create Date: 2026-12-10
"""

from alembic import op

revision = "0007_unique_engagement_key"
down_revision = "0006_version_verification"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "DELETE FROM engagement_events WHERE id NOT IN ("
        "SELECT MIN(id) FROM engagement_events GROUP BY key)"
    )
    with op.batch_alter_table("engagement_events", schema=None) as batch_op:
        batch_op.drop_index("ix_engagement_events_key")
        batch_op.create_unique_constraint("uq_engagement_events_key", ["key"])


def downgrade() -> None:
    with op.batch_alter_table("engagement_events", schema=None) as batch_op:
        batch_op.drop_constraint("uq_engagement_events_key", type_="unique")
        batch_op.create_index("ix_engagement_events_key", ["key"], unique=False)
