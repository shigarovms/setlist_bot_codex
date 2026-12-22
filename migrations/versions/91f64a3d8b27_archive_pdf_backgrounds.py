"""Hide removed PDF backgrounds while preserving earlier exports."""

import sqlalchemy as sa
from alembic import op

revision = "91f64a3d8b27"
down_revision = "35f7b910ab2c"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "pdf_backgrounds", sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'setlist_miniapp') THEN
                GRANT UPDATE(deleted_at) ON pdf_backgrounds TO setlist_miniapp;
            END IF;
        END $$
        """)


def downgrade() -> None:
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pdf_backgrounds WHERE deleted_at IS NOT NULL) THEN
                RAISE EXCEPTION 'Downgrade would restore deleted PDF backgrounds';
            END IF;
        END $$
        """)
    op.drop_column("pdf_backgrounds", "deleted_at")
