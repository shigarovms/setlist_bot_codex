"""Rename the built-in RF role and preserve its earlier spellings."""

from alembic import op

revision = "d4c0f7a92b61"
down_revision = "91f64a3d8b27"
branch_labels = None
depends_on = None

OLD_ALIASES = '["техник радиосистем", "rf technician", "rf engineer", "радиоинженер"]'
NEW_ALIASES = (
    '["радиотехник", "техник радиосистем", "RF manager", '
    '"rf technician", "rf engineer", "радиоинженер"]'
)


def upgrade() -> None:
    # Preserve customized role definitions and existing local assignments.
    op.execute(f"""
        UPDATE professional_roles
        SET title = 'РЧ менеджер', aliases = '{NEW_ALIASES}'::jsonb, version = 2
        WHERE key = 'rf' AND title = 'Радиотехник' AND version = 1
          AND aliases = '{OLD_ALIASES}'::jsonb AND retired_aliases = '[]'::jsonb
          AND NOT EXISTS (
            SELECT 1 FROM professional_roles AS other
            CROSS JOIN LATERAL jsonb_array_elements_text(
                other.aliases || other.retired_aliases || jsonb_build_array(other.title)
            ) AS names(name)
            WHERE other.key <> 'rf' AND lower(names.name) IN ('рч менеджер', 'rf manager')
          )
        """)


def downgrade() -> None:
    op.execute(f"""
        UPDATE professional_roles
        SET title = 'Радиотехник', aliases = '{OLD_ALIASES}'::jsonb, version = 1
        WHERE key = 'rf' AND title = 'РЧ менеджер' AND version = 2
          AND aliases = '{NEW_ALIASES}'::jsonb AND retired_aliases = '[]'::jsonb
        """)
