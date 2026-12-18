"""Allow the console to reset exactly one account without broad table privileges."""

from alembic import op

revision = "91dc2b8a670f"
down_revision = "3cf7a211bf66"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "CREATE SEQUENCE public.deleted_author_number AS bigint "
        "INCREMENT BY -1 START WITH -9000000000000000000"
    )
    op.execute(
        """
        SELECT setval(
            'public.deleted_author_number', COALESCE(min(telegram_id), -9000000000000000000),
            count(*) > 0
        ) FROM public.users WHERE telegram_id <= -9000000000000000000
        """
    )
    op.execute(
        """
        CREATE FUNCTION public.reset_bot_user(account_id uuid, confirmed_id bigint)
        RETURNS text
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        AS $$
        DECLARE
            archived_author uuid;
            actual_id bigint;
            account_username text;
            tickets uuid[];
        BEGIN
            SELECT telegram_id INTO actual_id FROM public.users
                WHERE id = account_id AND telegram_id > 0;
            IF NOT FOUND THEN
                RETURN 'not_found';
            END IF;
            IF actual_id IS DISTINCT FROM confirmed_id THEN
                RETURN 'confirmation';
            END IF;
            -- Same order as Telegram/Mini App and staffing mutations.
            PERFORM pg_advisory_xact_lock(confirmed_id);
            PERFORM pg_advisory_xact_lock(hashtextextended('setlist-staff:' || account_id, 0));
            SELECT username INTO account_username
                FROM public.users WHERE id = account_id AND telegram_id = confirmed_id;
            IF NOT FOUND THEN
                RETURN 'not_found';
            END IF;
            PERFORM id FROM public.groups WHERE owner_id = account_id
                OR timing_coordinator_id = account_id
                OR id IN (SELECT group_id FROM public.memberships WHERE user_id = account_id)
                OR id IN (SELECT group_id FROM public.gig_invitations WHERE user_id = account_id)
                OR id IN (
                    SELECT group_id FROM public.gig_slots WHERE preferred_user_id = account_id
                )
                OR id IN (SELECT group_id FROM public.staff_contacts WHERE user_id = account_id)
                ORDER BY id FOR UPDATE;
            IF EXISTS (SELECT 1 FROM public.groups WHERE owner_id = account_id) THEN
                RETURN 'account_owns_groups';
            END IF;

            -- Preserve collective history and per-author version numbering. The historical
            -- author has a newly generated ID and no Telegram account or personal settings.
            IF EXISTS (SELECT 1 FROM public.revisions WHERE author_id = account_id
                        OR proposer_id = account_id)
                OR EXISTS (SELECT 1 FROM public.submissions WHERE author_id = account_id)
                OR EXISTS (SELECT 1 FROM public.catalog_proposals WHERE author_id = account_id)
            THEN
                archived_author := gen_random_uuid();
                INSERT INTO public.users (id, telegram_id, language, display_name)
                    VALUES (archived_author, nextval('public.deleted_author_number'), 'ru',
                            'Удалённый пользователь');
                UPDATE public.revisions SET author_id = archived_author
                    WHERE author_id = account_id;
                UPDATE public.revisions SET proposer_id = archived_author
                    WHERE proposer_id = account_id;
                UPDATE public.submissions SET author_id = archived_author
                    WHERE author_id = account_id;
                UPDATE public.catalog_proposals SET author_id = archived_author
                    WHERE author_id = account_id;
            END IF;

            UPDATE public.concerts SET lineup_version = lineup_version + 1,
                metadata_version = metadata_version + 1
                WHERE id IN (
                    SELECT concert_id FROM public.gig_invitations WHERE user_id = account_id
                ) OR id IN (
                    SELECT concert_id FROM public.gig_slots WHERE preferred_user_id = account_id
                );
            UPDATE public.gig_slots SET version = version + 1, preferred_user_id = NULL
                WHERE preferred_user_id = account_id;
            UPDATE public.lineup_templates t SET slots = (
                SELECT jsonb_agg(
                    CASE WHEN slot->>'user_id' = account_id::text THEN slot - 'user_id'
                         ELSE slot END ORDER BY position
                ) FROM jsonb_array_elements(t.slots) WITH ORDINALITY AS s(slot, position)
            ), version = version + 1
                WHERE t.slots @> jsonb_build_array(jsonb_build_object('user_id', account_id));
            UPDATE public.staff_replacements SET candidate_link_token = NULL,
                candidate_link_by = NULL, candidate_ref = '', version = version + 1
                WHERE candidate_link_by = account_id
                   OR (account_username <> '' AND candidate_ref = account_username);
            -- The source invitation and its replacement request will be cascade-deleted.
            -- Release any waiting candidates, while keeping confirmed replacements booked.
            UPDATE public.gig_invitations candidate
                SET status = 'cancelled', version = candidate.version + 1
                FROM public.staff_replacements replacement
                JOIN public.gig_invitations source ON source.id = replacement.source_id
                WHERE candidate.replacement_id = replacement.id AND source.user_id = account_id
                  AND candidate.status IN ('pending', 'conditional', 'reconfirm', 'accepted');

            tickets := ARRAY(
                SELECT DISTINCT outbox_id FROM public.support_messages WHERE user_id = account_id
            );
            DELETE FROM public.support_messages WHERE user_id = account_id;
            DELETE FROM public.support_cases WHERE request_id = ANY(tickets);
            DELETE FROM public.outbox WHERE id = ANY(tickets) OR support_request_id = ANY(tickets);
            -- Keep delivery bookkeeping for shared records referencing these outbox rows.
            UPDATE public.outbox SET chat_id = 0, text = '', buttons = '[]', payload = '{}',
                actor = '', sent = true, discarded_at = COALESCE(discarded_at, now()),
                next_attempt_at = NULL
                WHERE chat_id = confirmed_id
                   OR (support_kind = 'event' AND actor = 'telegram:' || confirmed_id);

            DELETE FROM public.confirmations WHERE user_id = account_id;
            DELETE FROM public.contexts WHERE user_id = account_id;
            DELETE FROM public.personal_drafts WHERE owner_id = account_id;
            DELETE FROM public.song_list_templates WHERE owner_id = account_id;
            DELETE FROM public.export_snapshots WHERE owner_id = account_id;
            DELETE FROM public.catalog_imports WHERE owner_id = account_id;
            DELETE FROM public.music_searches WHERE owner_id = account_id;
            DELETE FROM public.memberships WHERE user_id = account_id;
            -- FK actions also unlink timing coordinators and delete all personal calendar
            -- links, unavailable dates, roster contacts and performance invitations.
            DELETE FROM public.users WHERE id = account_id;
            RETURN 'deleted';
        END
        $$
        """
    )
    op.execute("REVOKE ALL ON FUNCTION public.reset_bot_user(uuid, bigint) FROM PUBLIC")


def downgrade() -> None:
    op.execute("DROP FUNCTION public.reset_bot_user(uuid, bigint)")
    op.execute("DROP SEQUENCE public.deleted_author_number")
