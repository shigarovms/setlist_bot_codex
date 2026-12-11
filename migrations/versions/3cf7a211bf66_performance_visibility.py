"""Keep existing access until a band chooses its performance visibility."""

import sqlalchemy as sa
from alembic import op

revision = "3cf7a211bf66"
down_revision = "a9270bca195a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("groups", sa.Column("performance_visibility", sa.String(10), nullable=True))
    op.alter_column("groups", "performance_visibility", server_default="own")
    op.create_check_constraint(
        "performance_visibility", "groups", "performance_visibility IN ('all', 'own')"
    )
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'setlist_calendar_reader') THEN
                GRANT SELECT(performance_visibility) ON groups TO setlist_calendar_reader;
            END IF;
        END
        $$
        """
    )


def downgrade() -> None:
    if op.get_bind().scalar(
        sa.text("SELECT EXISTS (SELECT 1 FROM groups WHERE performance_visibility IS NOT NULL)")
    ):
        raise RuntimeError("Downgrade would lose explicitly configured performance visibility")
    op.drop_constraint("performance_visibility", "groups", type_="check")
    op.drop_column("groups", "performance_visibility")
