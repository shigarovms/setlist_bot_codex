"""Allow one explicit default lineup per band."""

import sqlalchemy as sa
from alembic import op

revision = "71e39c4da820"
down_revision = "2a95b10e7d63"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "lineup_templates",
        sa.Column("is_default", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.create_index(
        "uq_lineup_templates_default",
        "lineup_templates",
        ["group_id"],
        unique=True,
        postgresql_where=sa.text("is_default IS TRUE"),
    )


def downgrade() -> None:
    op.drop_index("uq_lineup_templates_default", table_name="lineup_templates")
    op.drop_column("lineup_templates", "is_default")
