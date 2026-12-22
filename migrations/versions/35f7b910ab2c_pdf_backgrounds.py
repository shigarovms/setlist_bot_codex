"""Store normalized PDF backgrounds in the owning band's library."""

import sqlalchemy as sa
from alembic import op

revision = "35f7b910ab2c"
down_revision = "6fb1d78ca29e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "pdf_backgrounds",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "group_id", sa.Uuid(), sa.ForeignKey("groups.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("content", sa.LargeBinary(), nullable=False),
    )
    op.create_index("ix_pdf_backgrounds_group_id", "pdf_backgrounds", ["group_id"])
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'setlist_miniapp') THEN
                GRANT SELECT, INSERT ON pdf_backgrounds TO setlist_miniapp;
            END IF;
        END $$
        """)


def downgrade() -> None:
    op.drop_table("pdf_backgrounds")
