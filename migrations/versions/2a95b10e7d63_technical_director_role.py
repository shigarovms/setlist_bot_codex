"""Seed the technical director role without replacing local dictionary entries."""

from uuid import NAMESPACE_URL, uuid5

from alembic import op

revision = "2a95b10e7d63"
down_revision = "d4c0f7a92b61"
branch_labels = None
depends_on = None

ROLE_ID = uuid5(NAMESPACE_URL, "setlist-role:technical_director")
ALIASES = '["тех. директор", "тех директор", "техдир", "technical director"]'


def upgrade() -> None:
    op.execute(f"""
        INSERT INTO professional_roles (id, key, title, aliases, retired_aliases, version)
        SELECT '{ROLE_ID}', 'technical_director', 'Технический директор',
               '{ALIASES}'::jsonb, '[]'::jsonb, 1
        WHERE NOT EXISTS (
            SELECT 1 FROM professional_roles AS role
            CROSS JOIN LATERAL jsonb_array_elements_text(
                role.aliases || role.retired_aliases || jsonb_build_array(role.title)
            ) AS names(name)
            WHERE names.name = 'Технический директор'
               OR lower(regexp_replace(trim(names.name), '\\s+', ' ', 'g')) IN (
                'технический директор', 'тех. директор', 'тех директор',
                'техдир', 'technical director'
            )
        )
        ON CONFLICT (key) DO NOTHING
        """)


def downgrade() -> None:
    op.execute(f"""
        DELETE FROM professional_roles
        WHERE id = '{ROLE_ID}' AND key = 'technical_director' AND version = 1
          AND title = 'Технический директор' AND aliases = '{ALIASES}'::jsonb
          AND retired_aliases = '[]'::jsonb
        """)
