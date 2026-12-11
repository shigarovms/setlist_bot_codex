"""Revocable application links, applicant results and editable admin notifications."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "a9270bca195a"
down_revision = "f674ef62bc3f"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("groups", sa.Column("join_token", sa.Uuid(), nullable=True))
    op.create_unique_constraint("uq_groups_join_token", "groups", ["join_token"])
    op.add_column("memberships", sa.Column("join_outcome", sa.Boolean(), nullable=True))
    op.add_column(
        "memberships",
        sa.Column(
            "review_messages", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")
        ),
    )


def downgrade() -> None:
    op.drop_column("memberships", "review_messages")
    op.drop_column("memberships", "join_outcome")
    op.drop_constraint("uq_groups_join_token", "groups", type_="unique")
    op.drop_column("groups", "join_token")
