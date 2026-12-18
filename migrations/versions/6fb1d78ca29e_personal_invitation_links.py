"""Persist personal team and gig links independently of Telegram delivery."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "6fb1d78ca29e"
down_revision = "91dc2b8a670f"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "personal_invitations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "group_id", sa.Uuid(), sa.ForeignKey("groups.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "issuer_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("recipient_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE")),
        sa.Column("reference", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("group_epoch", sa.Integer(), nullable=False),
        sa.Column("concert_id", sa.Uuid()),
        sa.Column("slot_id", sa.Uuid()),
        sa.Column("event_date", sa.Date()),
        sa.Column("event_epoch", sa.Integer()),
        sa.Column("slot_version", sa.Integer()),
        sa.Column("roles", JSONB, nullable=False),
        sa.Column("membership_id", sa.Uuid(), sa.ForeignKey("memberships.id", ondelete="CASCADE")),
        sa.Column("membership_version", sa.Integer()),
        sa.Column("booking_id", sa.Uuid(), sa.ForeignKey("gig_invitations.id", ondelete="CASCADE")),
        sa.Column("state", sa.String(10), nullable=False),
        sa.ForeignKeyConstraint(
            ["group_id", "concert_id", "slot_id"],
            ["gig_slots.group_id", "gig_slots.concert_id", "gig_slots.id"],
            ondelete="CASCADE",
        ),
    )
    op.create_index("ix_personal_invitations_group_id", "personal_invitations", ["group_id"])
    op.create_index(
        "ix_personal_invitations_membership_id", "personal_invitations", ["membership_id"]
    )
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'setlist_miniapp') THEN
                GRANT SELECT ON personal_invitations TO setlist_miniapp;
            END IF;
        END $$
        """)


def downgrade() -> None:
    op.drop_table("personal_invitations")
