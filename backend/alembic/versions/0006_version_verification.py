"""Add revision-level verification tracking on resource_versions

Revision ID: 0006_version_verification
Revises: 0005_tokens_and_attempts
Create Date: 2026-12-10 12:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic (max 32 chars).
revision: str = "0006_version_verification"
down_revision: str | None = "0005_tokens_and_attempts"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("resource_versions") as batch_op:
        batch_op.add_column(
            sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.text("false"))
        )
        batch_op.add_column(sa.Column("verified_by", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.create_foreign_key(
            "fk_resource_versions_verified_by",
            "users",
            ["verified_by"],
            ["id"],
            ondelete="SET NULL",
        )

    # Backfill existing verified resources so their active version is marked verified
    op.execute(
        """
        UPDATE resource_versions
        SET is_verified = true
        WHERE id IN (
            SELECT current_version_id
            FROM resources
            WHERE is_verified = true AND current_version_id IS NOT NULL
        )
        """
    )

    op.create_table(
        "engagement_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("key", sa.String(length=255), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_engagement_events_id", "engagement_events", ["id"], unique=False)
    op.create_index("ix_engagement_events_key", "engagement_events", ["key"], unique=False)
    op.create_index(
        "ix_engagement_events_recorded_at", "engagement_events", ["recorded_at"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_engagement_events_recorded_at", table_name="engagement_events")
    op.drop_index("ix_engagement_events_key", table_name="engagement_events")
    op.drop_index("ix_engagement_events_id", table_name="engagement_events")
    op.drop_table("engagement_events")

    with op.batch_alter_table("resource_versions") as batch_op:
        batch_op.drop_constraint("fk_resource_versions_verified_by", type_="foreignkey")
        batch_op.drop_column("verified_at")
        batch_op.drop_column("verified_by")
        batch_op.drop_column("is_verified")
