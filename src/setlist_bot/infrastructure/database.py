from collections.abc import Collection
from datetime import date, datetime
from types import TracebackType
from typing import Any, cast
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    ColumnElement,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    LargeBinary,
    MetaData,
    Select,
    String,
    Table,
    Text,
    UniqueConstraint,
    Uuid,
    exists,
    or_,
    select,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import registry

from setlist_bot.domain import entities as e
from setlist_bot.domain.participation import OPEN_INVITATIONS
from setlist_bot.domain.rules import AppError

metadata = MetaData(
    naming_convention={
        "ix": "ix_%(column_0_label)s",
        "uq": "uq_%(table_name)s_%(column_0_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        "pk": "pk_%(table_name)s",
    }
)


def current_invitation(
    concerts: Table, user_id: UUID, *, open_statuses: Collection[str] = OPEN_INVITATIONS
) -> Select[tuple[UUID]]:
    invites = metadata.tables["gig_invitations"]
    status = invites.c.status == "confirmed"
    if open_statuses:
        status = or_(status, invites.c.status.in_(open_statuses) & (invites.c.expires_at > e.now()))
    return (
        select(invites.c.id)
        .where(
            invites.c.user_id == user_id,
            invites.c.group_id == concerts.c.group_id,
            invites.c.concert_id == concerts.c.id,
            invites.c.date == concerts.c.date,
            invites.c.concert_epoch == concerts.c.lifecycle_version,
            status,
        )
        .correlate(concerts)
    )


def performance_access(
    concerts: Table, user_id: UUID, *, admin_only: bool = False, directory: bool = False
) -> ColumnElement[bool]:
    members, groups = (metadata.tables[name] for name in ("memberships", "groups"))
    active = (
        select(members.c.user_id)
        .where(
            members.c.group_id == concerts.c.group_id,
            members.c.user_id == user_id,
            members.c.status == "active",
        )
        .correlate(concerts)
    )
    admin = exists(active.where(members.c.role == "admin"))
    if admin_only:
        return admin
    visibility = (
        select(groups.c.performance_visibility)
        .where(groups.c.id == concerts.c.group_id)
        .correlate(concerts)
        .scalar_subquery()
    )
    active_member = exists(active)
    all_events = active_member & (visibility == "all")
    invitations = exists(current_invitation(concerts, user_id))
    if directory:
        return or_(admin, all_events, invitations)
    legacy_or_guest = or_(visibility.is_(None), ~active_member)
    return or_(
        admin,
        all_events,
        exists(current_invitation(concerts, user_id, open_statuses=("conditional",))),
        legacy_or_guest & invitations,
    )


mapper_registry = registry(metadata=metadata)

Table(
    "ux_events",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("created_at", DateTime(timezone=True), nullable=False, index=True),
    Column("action", String(80), nullable=False),
    Column("outcome", String(80), nullable=False),
    Column("area", String(20), nullable=False),
    Column("actor_key", String(64), nullable=False),
    Column("group_key", String(64), nullable=False),
    Column("resource_key", String(64), nullable=False),
    Column("elapsed_ms", Integer, nullable=False),
    Column("revision", String(80), nullable=False),
    Index("ix_ux_events_resource", "resource_key", "created_at"),
)
Table(
    "ux_daily",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("day", Date, nullable=False, index=True),
    Column("action", String(80), nullable=False),
    Column("outcome", String(80), nullable=False),
    Column("area", String(20), nullable=False),
    Column("events", BigInteger, nullable=False),
    Column("elapsed_ms", BigInteger, nullable=False),
    UniqueConstraint("day", "action", "outcome", "area"),
)


def col(name: str, kind: Any, *args: Any, **kwargs: Any) -> Column[Any]:
    return Column(name, kind, *args, nullable=kwargs.pop("nullable", False), **kwargs)


def tenant() -> Column[Any]:
    return col("group_id", Uuid, ForeignKey("groups.id"), index=True)


def table(entity: type[e.Entity], name: str, *columns: Any) -> None:
    mapper_registry.map_imperatively(
        entity,
        Table(
            name,
            metadata,
            col("id", Uuid, primary_key=True),
            *columns,
        ),
    )


table(
    e.User,
    "users",
    col("username", String(32), server_default="", index=True),
    col("username_seen_at", DateTime(timezone=True), nullable=True),
    col("last_seen_at", DateTime(timezone=True), nullable=True, index=True),
    col("telegram_id", BigInteger, unique=True),
    col("language", String(2)),
    col("display_name", String(200)),
    col("export_settings", JSONB, server_default=text("'{}'::jsonb")),
    col("profile", JSONB, server_default=text("'{}'::jsonb")),
    col("profile_version", Integer, server_default="0"),
    CheckConstraint("profile_version >= 0", name="profile_version"),
)
table(
    e.Group,
    "groups",
    col("join_token", Uuid, nullable=True, unique=True),
    col("setlist_style", String(10), server_default="article"),
    col("admins_only_suggestions", Boolean, server_default="false"),
    col("owner_id", Uuid, ForeignKey("users.id"), nullable=True),
    col("reminders_enabled", Boolean, server_default="true"),
    col("timing_coordinator_id", Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
    col("performance_visibility", String(10).evaluates_none(), nullable=True, server_default="own"),
    col("name", String(200)),
    col("language", String(2)),
    col("default_pause_seconds", Integer),
    col("deleted_at", DateTime(timezone=True), nullable=True, index=True),
    col("deleted_chat_id", BigInteger, nullable=True),
    col("lifecycle_version", Integer),
    CheckConstraint("default_pause_seconds BETWEEN 0 AND 86400", name="default_pause"),
    CheckConstraint("setlist_style IN ('mono', 'article')", name="setlist_style"),
    CheckConstraint("performance_visibility IN ('all', 'own')", name="performance_visibility"),
)
table(
    e.Membership,
    "memberships",
    col("invitation", JSONB(none_as_null=True), nullable=True),
    col("join_outcome", Boolean, nullable=True),
    col("review_messages", JSONB, server_default=text("'{}'::jsonb")),
    col("requested_roles", JSONB(none_as_null=True), nullable=True),
    col("version", Integer, server_default="0"),
    tenant(),
    col("user_id", Uuid, ForeignKey("users.id")),
    col("role", String(10)),
    col("musical_role", String(200)),
    col("status", String(10)),
    UniqueConstraint("group_id", "user_id"),
    CheckConstraint("role IN ('admin', 'member')", name="role"),
    CheckConstraint("status IN ('pending', 'active', 'invited', 'left')", name="status"),
)
table(
    e.ChatBinding,
    "chat_bindings",
    col("group_id", Uuid, ForeignKey("groups.id"), unique=True),
    col("chat_id", BigInteger, unique=True),
)
table(
    e.Context,
    "contexts",
    col("user_id", Uuid, ForeignKey("users.id")),
    col("chat_id", BigInteger),
    col("group_id", Uuid, ForeignKey("groups.id"), nullable=True),
    col("concert_id", Uuid, nullable=True),
    col("observed_version", Integer, nullable=True),
    col("selected_song_id", Uuid, nullable=True),
    UniqueConstraint("user_id", "chat_id"),
)
table(
    e.CalendarSubscription,
    "calendar_subscriptions",
    col("scope", String(10), server_default="groups"),
    col("token_ciphertext", Text, server_default=""),
    col("owner_id", Uuid, ForeignKey("users.id", ondelete="CASCADE")),
    col("group_id", Uuid, ForeignKey("groups.id", ondelete="CASCADE"), nullable=True),
    col("token_hash", String(64), unique=True),
    col("language", String(2)),
    col("enabled", Boolean),
    col("version", Integer),
    col("created_at", DateTime(timezone=True)),
    UniqueConstraint("owner_id", "group_id", "scope", postgresql_nulls_not_distinct=True),
    CheckConstraint(
        "scope IN ('groups','personal') AND (scope='groups' OR group_id IS NULL)", name="scope"
    ),
    CheckConstraint("language IN ('ru', 'en')", name="language"),
    CheckConstraint("version > 0", name="version"),
)
table(
    e.Song,
    "songs",
    tenant(),
    col("created_at", DateTime(timezone=True), server_default=text("now()")),
    col("title", String(200)),
    col("duration_seconds", Integer),
    col("bpm", Integer, nullable=True),
    col("lights", Text),
    col("comment", Text),
    col("archived", Boolean),
    col("version", Integer),
    UniqueConstraint("group_id", "id"),
    CheckConstraint("duration_seconds > 0", name="duration"),
    CheckConstraint("bpm IS NULL OR (bpm > 0 AND bpm <= 1000)", name="bpm"),
)
table(
    e.SongAlias,
    "song_aliases",
    tenant(),
    col("song_id", Uuid),
    col("title", String(200)),
    UniqueConstraint("song_id", "title"),
    ForeignKeyConstraint(["group_id", "song_id"], ["songs.group_id", "songs.id"]),
)
table(
    e.CatalogProposal,
    "catalog_proposals",
    tenant(),
    col("author_id", Uuid, ForeignKey("users.id")),
    col("payload", JSONB),
    col("song_id", Uuid, nullable=True),
    col("expected_version", Integer, nullable=True),
    col("status", String(12)),
    ForeignKeyConstraint(["group_id", "song_id"], ["songs.group_id", "songs.id"]),
)
table(
    e.Concert,
    "concerts",
    tenant(),
    col("date", Date),
    col("title", String(200)),
    col("performance_duration_seconds", Integer, nullable=True),
    col("performance_type", String(200), server_default=""),
    col("city", String(200), server_default=""),
    col("extra_info", Text, server_default=""),
    col("lineup_name", String(100), server_default=""),
    col("lineup_optional", Boolean, server_default=text("false")),
    col("timing", JSONB, server_default=text("'{}'::jsonb")),
    col("template_source_id", Uuid, nullable=True),
    col("lineup_version", Integer, server_default="0"),
    col("metadata_version", Integer, server_default="0"),
    CheckConstraint(
        "performance_duration_seconds > 0 AND performance_duration_seconds <= 86400",
        name="performance_duration",
    ),
    col("deleted_at", DateTime(timezone=True), nullable=True, index=True),
    col("lifecycle_version", Integer),
    UniqueConstraint("group_id", "id"),
)
table(
    e.Setlist,
    "setlists",
    tenant(),
    col("concert_id", Uuid, unique=True),
    col("default_pause_seconds", Integer),
    col("version", Integer),
    col("approved", Boolean),
    col("approved_revision_id", Uuid, nullable=True),
    UniqueConstraint("group_id", "id"),
    CheckConstraint("default_pause_seconds BETWEEN 0 AND 86400", name="default_pause"),
    ForeignKeyConstraint(["group_id", "concert_id"], ["concerts.group_id", "concerts.id"]),
    ForeignKeyConstraint(
        ["group_id", "approved_revision_id"],
        ["revisions.group_id", "revisions.id"],
        name="fk_approved_revision",
        use_alter=True,
    ),
)
table(
    e.Block,
    "blocks",
    tenant(),
    col("setlist_id", Uuid),
    col("position", Integer),
    col("title", String(200)),
    col("break_seconds", Integer),
    col("kind", String(10)),
    CheckConstraint("kind IN ('main', 'regular', 'encore')", name="kind"),
    UniqueConstraint("group_id", "id"),
    ForeignKeyConstraint(["group_id", "setlist_id"], ["setlists.group_id", "setlists.id"]),
    UniqueConstraint("setlist_id", "position", deferrable=True, initially="DEFERRED"),
    CheckConstraint("break_seconds >= 0", name="break"),
)
table(
    e.Item,
    "items",
    tenant(),
    col("block_id", Uuid),
    col("song_id", Uuid, nullable=True),
    col("position", Integer),
    col("pause_before", Integer, nullable=True),
    col("pause_duration_seconds", Integer, nullable=True),
    col("pause_label", Text, nullable=True),
    ForeignKeyConstraint(["group_id", "block_id"], ["blocks.group_id", "blocks.id"]),
    ForeignKeyConstraint(["group_id", "song_id"], ["songs.group_id", "songs.id"]),
    UniqueConstraint("block_id", "position", deferrable=True, initially="DEFERRED"),
    CheckConstraint("pause_before >= 0", name="pause"),
    CheckConstraint(
        "(song_id IS NOT NULL AND pause_duration_seconds IS NULL) OR "
        "(song_id IS NULL AND pause_duration_seconds IS NOT NULL AND "
        "pause_duration_seconds > 0 AND pause_duration_seconds <= 86400)",
        name="entry_kind",
    ),
    CheckConstraint(
        "pause_label IS NULL OR (song_id IS NULL AND char_length(pause_label) <= 1000)",
        name="pause_label",
    ),
)
table(
    e.Revision,
    "revisions",
    tenant(),
    col("setlist_id", Uuid),
    col("author_id", Uuid, ForeignKey("users.id")),
    col("number", Integer),
    col("action", String(100)),
    col("snapshot", JSONB),
    col("suggestion_number", Integer, nullable=True),
    col("proposer_id", Uuid, ForeignKey("users.id"), nullable=True),
    col("created_at", DateTime(timezone=True)),
    UniqueConstraint("setlist_id", "number"),
    UniqueConstraint(
        "setlist_id", "proposer_id", "suggestion_number", name="uq_revisions_proposer_variant"
    ),
    CheckConstraint(
        "(suggestion_number IS NULL AND proposer_id IS NULL) OR "
        "(suggestion_number IS NOT NULL AND suggestion_number > 0 AND proposer_id IS NOT NULL)",
        name="suggestion_number",
    ),
    UniqueConstraint("group_id", "id"),
    ForeignKeyConstraint(["group_id", "setlist_id"], ["setlists.group_id", "setlists.id"]),
)
table(
    e.PersonalDraft,
    "personal_drafts",
    tenant(),
    col("concert_id", Uuid),
    col("owner_id", Uuid, ForeignKey("users.id")),
    col("content", JSONB),
    col("version", Integer),
    UniqueConstraint("concert_id", "owner_id"),
    ForeignKeyConstraint(["group_id", "concert_id"], ["concerts.group_id", "concerts.id"]),
)
table(
    e.Submission,
    "submissions",
    tenant(),
    col("concert_id", Uuid),
    col("author_id", Uuid, ForeignKey("users.id")),
    col("snapshot", JSONB),
    col("applied", Boolean),
    col("declined", Boolean, server_default="false"),
    col("published_at", DateTime(timezone=True), nullable=True),
    col("pending_delivery", Boolean, server_default="false"),
    CheckConstraint("NOT (applied AND declined)", name="single_decision"),
    ForeignKeyConstraint(["group_id", "concert_id"], ["concerts.group_id", "concerts.id"]),
)
table(
    e.Outbox,
    "outbox",
    col("actor", String(100), server_default=""),
    col("source", String(20), server_default="system"),
    col("payload", JSONB, server_default=text("'{}'::jsonb")),
    col("support_request_id", Uuid, ForeignKey("outbox.id"), nullable=True, index=True),
    col("created_at", DateTime(timezone=True), nullable=True, index=True),
    col("delivered_at", DateTime(timezone=True), nullable=True),
    col("discarded_at", DateTime(timezone=True), nullable=True),
    col("attempts", Integer, server_default="0"),
    col("last_error", String(120), server_default=""),
    col("next_attempt_at", DateTime(timezone=True), nullable=True, index=True),
    col("support_kind", String(10), server_default=""),
    col("chat_id", BigInteger),
    col("text", Text),
    col("sent", Boolean),
    col("monospace", Boolean, server_default=text("false")),
    col("monospace_offset", Integer, server_default="0"),
    col("buttons", JSONB),
    col("group_id", Uuid, ForeignKey("groups.id"), nullable=True),
    col("concert_id", Uuid, nullable=True),
    ForeignKeyConstraint(["group_id", "concert_id"], ["concerts.group_id", "concerts.id"]),
)
table(
    e.SongListTemplate,
    "song_list_templates",
    tenant(),
    col("concert_id", Uuid),
    col("chat_id", BigInteger),
    col("titles", JSONB),
    col("expires_at", DateTime(timezone=True), index=True),
    col("owner_id", Uuid, ForeignKey("users.id"), nullable=True),
    col("version", Integer, nullable=True),
    col("group_epoch", Integer, server_default=text("0")),
    col("concert_epoch", Integer, server_default=text("0")),
    ForeignKeyConstraint(["group_id", "concert_id"], ["concerts.group_id", "concerts.id"]),
)
table(
    e.SetlistMessage,
    "setlist_messages",
    col("template_id", Uuid, ForeignKey("song_list_templates.id", ondelete="CASCADE"), index=True),
    col("chat_id", BigInteger),
    col("message_id", BigInteger),
    UniqueConstraint("chat_id", "message_id"),
)
table(
    e.PdfBackground,
    "pdf_backgrounds",
    col("group_id", Uuid, ForeignKey("groups.id", ondelete="CASCADE"), index=True),
    col("name", String(80)),
    col("content", LargeBinary),
    col("deleted_at", DateTime(timezone=True), nullable=True),
)
table(
    e.ExportSnapshot,
    "export_snapshots",
    tenant(),
    col("concert_id", Uuid),
    col("chat_id", BigInteger),
    col("payload", JSONB),
    col("expires_at", DateTime(timezone=True), index=True),
    col("owner_id", Uuid, ForeignKey("users.id"), nullable=True),
    col("group_epoch", Integer),
    col("concert_epoch", Integer),
    ForeignKeyConstraint(["group_id", "concert_id"], ["concerts.group_id", "concerts.id"]),
)
table(
    e.ExportFile,
    "export_files",
    col("export_id", Uuid, ForeignKey("export_snapshots.id", ondelete="CASCADE"), index=True),
    col("audience", String(12)),
    col("language", String(2)),
    col("transliterate", Boolean),
    col("filename", String(180)),
    col("content", LargeBinary),
    UniqueConstraint("export_id", "audience", "language", "transliterate"),
    CheckConstraint("audience IN ('musicians', 'lights')", name="audience"),
    CheckConstraint("language IN ('ru', 'en')", name="language"),
)
table(
    e.CatalogImport,
    "catalog_imports",
    tenant(),
    col("owner_id", Uuid, ForeignKey("users.id")),
    col("chat_id", BigInteger),
    col("source", Text),
    col("expires_at", DateTime(timezone=True)),
    col("mapping", JSONB, nullable=True),
    col("has_header", Boolean, nullable=True),
    col("status", String(12)),
)
table(
    e.ProcessedUpdate,
    "processed_updates",
    col("update_id", BigInteger, unique=True),
    col("created_at", DateTime(timezone=True), nullable=True, index=True),
)
table(
    e.MusicSearch,
    "music_searches",
    col("group_id", Uuid, ForeignKey("groups.id", ondelete="CASCADE"), index=True),
    col("owner_id", Uuid, ForeignKey("users.id")),
    col("chat_id", BigInteger),
    col("group_epoch", Integer),
    col("query", String(300)),
    col("expires_at", DateTime(timezone=True), index=True),
    col("status", String(20)),
    col("data", JSONB),
    col("version", Integer),
    col("next_attempt_at", DateTime(timezone=True)),
    col("lease_until", DateTime(timezone=True), nullable=True),
    col("lease_token", String(40)),
    col("failures", Integer),
    col("created_at", DateTime(timezone=True)),
)
Index(
    "ix_music_searches_due",
    metadata.tables["music_searches"].c.next_attempt_at,
    postgresql_where=metadata.tables["music_searches"].c.status == "searching",
)
table(
    e.MusicCache,
    "music_cache",
    col("key", String(120), unique=True),
    col("payload", JSONB),
    col("expires_at", DateTime(timezone=True), index=True),
)
table(
    e.Confirmation,
    "confirmations",
    col("user_id", Uuid, ForeignKey("users.id")),
    col("chat_id", BigInteger),
    col("command", Text),
    col("expires_at", DateTime(timezone=True)),
)
Index(
    "ix_confirmations_chat_id_expires_at",
    metadata.tables["confirmations"].c.chat_id,
    metadata.tables["confirmations"].c.expires_at,
)


# RU: Глобальная поддержка отделена от коллективов; личные черновики сюда не попадают.
# EN: Bot-wide support is independent of tenants and never copies private drafts.
table(
    e.SupportSettings,
    "support_settings",
    col("key", String(20), unique=True),
    col("owner_telegram_id", BigInteger),
    col("chat_id", BigInteger),
)
table(
    e.SupportMessage,
    "support_messages",
    col("outbox_id", Uuid, ForeignKey("outbox.id"), index=True),
    col("user_id", Uuid, ForeignKey("users.id")),
    col("chat_id", BigInteger),
    col("message_id", BigInteger, nullable=True),
    UniqueConstraint("chat_id", "message_id"),
)


table(
    e.Reminder,
    "reminders",
    tenant(),
    col("concert_id", Uuid, ForeignKey("concerts.id")),
    col("day", Date),
    col("outbox_id", Uuid, ForeignKey("outbox.id"), unique=True),
    UniqueConstraint("concert_id", "day"),
)


table(
    e.AdminSession,
    "admin_sessions",
    col("token_hash", String(64), unique=True),
    col("actor", String(100)),
    col("created_at", DateTime(timezone=True)),
    col("expires_at", DateTime(timezone=True), index=True),
)
table(
    e.AdminLoginLimit,
    "admin_login_limits",
    col("key", String(64), unique=True),
    col("window_start", DateTime(timezone=True)),
    col("attempts", Integer),
)
table(
    e.AdminAudit,
    "admin_audit",
    col("source", String(20), server_default="web"),
    col("actor", String(100)),
    col("action", String(60)),
    col("target", String(100)),
    col("request_key", String(64), unique=True),
    col("created_at", DateTime(timezone=True), index=True),
    col("details", JSONB),
)
table(
    e.SupportCase,
    "support_cases",
    col("version", Integer, server_default="0"),
    col("last_reply_by", String(100), server_default=""),
    col("last_reply_source", String(20), server_default=""),
    col("request_id", Uuid, ForeignKey("outbox.id"), unique=True),
    col("status", String(12)),
    col("updated_at", DateTime(timezone=True)),
    CheckConstraint("status IN ('open', 'closed')", name="status"),
)
table(
    e.RuntimeStatus,
    "runtime_status",
    col("last_success_at", DateTime(timezone=True), nullable=True),
    col("last_error_at", DateTime(timezone=True), nullable=True),
    col("details", JSONB, server_default=text("'{}'::jsonb")),
    col("component", String(40), unique=True),
    col("last_activity_at", DateTime(timezone=True), nullable=True),
    col("updated_at", DateTime(timezone=True)),
    col("state", String(40)),
    col("errors", Integer),
    col("last_error", String(120)),
    col("next_run", DateTime(timezone=True), nullable=True),
)
table(
    e.DeploymentIdentity,
    "deployment_identity",
    col("key", String(20), unique=True),
    col("bot_id", BigInteger),
    col("environment", String(20)),
)


table(
    e.StaffRole,
    "staff_roles",
    col("group_id", Uuid, ForeignKey("groups.id", ondelete="CASCADE"), index=True),
    col("name", String(100)),
    col("name_key", String(100)),
    UniqueConstraint("group_id", "name_key", name="uq_staff_roles_name"),
    UniqueConstraint("group_id", "id", name="uq_staff_roles_tenant"),
)
table(
    e.LineupTemplate,
    "lineup_templates",
    col("created_at", DateTime(timezone=True), server_default=text("now()")),
    col("group_id", Uuid, ForeignKey("groups.id", ondelete="CASCADE"), index=True),
    col("name", String(100)),
    col("name_key", String(100)),
    col("slots", JSONB),
    col("version", Integer),
    col("is_default", Boolean, server_default="false"),
    UniqueConstraint("group_id", "name_key"),
)
Index(
    "uq_lineup_templates_default",
    metadata.tables["lineup_templates"].c.group_id,
    unique=True,
    postgresql_where=metadata.tables["lineup_templates"].c.is_default.is_(True),
)
table(
    e.StaffContact,
    "staff_contacts",
    col("permanent", Boolean, server_default="false"),
    col("priority", Integer, server_default="100"),
    col("version", Integer, server_default="1"),
    col("group_id", Uuid, ForeignKey("groups.id", ondelete="CASCADE"), index=True),
    col("user_id", Uuid, ForeignKey("users.id", ondelete="CASCADE")),
    col("role_id", Uuid),
    col("preference", String(10)),
    col("worked_count", Integer),
    ForeignKeyConstraint(
        ["group_id", "role_id"], ["staff_roles.group_id", "staff_roles.id"], ondelete="CASCADE"
    ),
    UniqueConstraint("group_id", "user_id", "role_id"),
    CheckConstraint("preference IN ('normal','preferred','hidden')", name="preference"),
    CheckConstraint("worked_count >= 0", name="worked_count"),
    CheckConstraint("priority BETWEEN 0 AND 9999 AND version > 0", name="contact_version"),
)
table(
    e.GigSlot,
    "gig_slots",
    col("group_id", Uuid, ForeignKey("groups.id", ondelete="CASCADE"), index=True),
    col("concert_id", Uuid),
    col("role_id", Uuid),
    col("position", Integer),
    col("preferred_user_id", Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
    col("required", Boolean),
    col("removed", Boolean, server_default="false"),
    col("version", Integer),
    ForeignKeyConstraint(
        ["group_id", "concert_id"], ["concerts.group_id", "concerts.id"], ondelete="CASCADE"
    ),
    ForeignKeyConstraint(["group_id", "role_id"], ["staff_roles.group_id", "staff_roles.id"]),
    UniqueConstraint("group_id", "concert_id", "position", name="uq_gig_slots_position"),
    UniqueConstraint("group_id", "concert_id", "id", name="uq_gig_slots_tenant"),
)
table(
    e.GigInvitation,
    "gig_invitations",
    col("group_id", Uuid, ForeignKey("groups.id", ondelete="CASCADE"), index=True),
    col("concert_id", Uuid),
    col("slot_id", Uuid),
    col("user_id", Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True),
    col("date", Date, index=True),
    col("concert_epoch", Integer),
    col("expires_at", DateTime(timezone=True), index=True),
    col("status", String(20)),
    col("version", Integer),
    col(
        "replacement_id",
        Uuid,
        ForeignKey(
            "staff_replacements.id",
            ondelete="SET NULL",
            use_alter=True,
            name="fk_gig_invitation_replacement",
        ),
        nullable=True,
    ),
    col("notified_at", DateTime(timezone=True), nullable=True),
    col("last_reminded_at", DateTime(timezone=True), nullable=True),
    col("worked", Boolean),
    col("created_at", DateTime(timezone=True)),
    ForeignKeyConstraint(
        ["group_id", "concert_id", "slot_id"],
        ["gig_slots.group_id", "gig_slots.concert_id", "gig_slots.id"],
        ondelete="CASCADE",
    ),
    UniqueConstraint("group_id", "concert_id", "id"),
    CheckConstraint(
        "status IN ('pending','confirmed','conditional','accepted',"
        "'declined','cancelled','replaced','reconfirm')",
        name="status",
    ),
    Index(
        "uq_gig_slot_confirmed", "slot_id", unique=True, postgresql_where=text("status='confirmed'")
    ),
)
table(
    e.StaffReplacement,
    "staff_replacements",
    col("group_id", Uuid, ForeignKey("groups.id", ondelete="CASCADE"), index=True),
    col("concert_id", Uuid),
    col("source_id", Uuid),
    col("target_id", Uuid, ForeignKey("gig_invitations.id", ondelete="SET NULL"), nullable=True),
    col("candidate_ref", String(32), server_default=""),
    col("candidate_link_by", Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
    col("candidate_link_token", Uuid, nullable=True, unique=True),
    col("status", String(12)),
    col("version", Integer),
    col("expires_at", DateTime(timezone=True)),
    ForeignKeyConstraint(
        ["group_id", "concert_id", "source_id"],
        ["gig_invitations.group_id", "gig_invitations.concert_id", "gig_invitations.id"],
        ondelete="CASCADE",
    ),
    CheckConstraint("status IN ('pending','approved','cancelled','rejected')", name="status"),
    Index(
        "uq_staff_replacement_pending",
        "source_id",
        unique=True,
        postgresql_where=text("status='pending'"),
    ),
)
table(
    e.PersonalInvitation,
    "personal_invitations",
    col("group_id", Uuid, ForeignKey("groups.id", ondelete="CASCADE"), index=True),
    col("issuer_id", Uuid, ForeignKey("users.id", ondelete="CASCADE")),
    col("recipient_id", Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=True),
    col("reference", String(64)),
    col("expires_at", DateTime(timezone=True)),
    col("group_epoch", Integer),
    col("concert_id", Uuid, nullable=True),
    col("slot_id", Uuid, nullable=True),
    col("event_date", Date, nullable=True),
    col("event_epoch", Integer, nullable=True),
    col("slot_version", Integer, nullable=True),
    col("roles", JSONB),
    col(
        "membership_id",
        Uuid,
        ForeignKey("memberships.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    ),
    col("membership_version", Integer, nullable=True),
    col("booking_id", Uuid, ForeignKey("gig_invitations.id", ondelete="CASCADE"), nullable=True),
    col("state", String(10)),
    ForeignKeyConstraint(
        ["group_id", "concert_id", "slot_id"],
        ["gig_slots.group_id", "gig_slots.concert_id", "gig_slots.id"],
        ondelete="CASCADE",
    ),
)
table(
    e.BusyPeriod,
    "busy_periods",
    col("user_id", Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True),
    col("starts_on", Date),
    col("ends_on", Date),
    CheckConstraint("ends_on >= starts_on AND ends_on-starts_on <= 366", name="range"),
    UniqueConstraint("user_id", "starts_on", "ends_on"),
)


table(
    e.ProfessionalRole,
    "professional_roles",
    col("key", String(100), unique=True),
    col("title", String(100)),
    col("aliases", JSONB),
    col("retired_aliases", JSONB),
    col("version", Integer),
    CheckConstraint("version > 0", name="role_version"),
)
table(
    e.MemberBoard,
    "member_boards",
    col("group_id", Uuid, ForeignKey("groups.id", ondelete="CASCADE"), unique=True),
    col("chat_id", BigInteger),
    col("group_epoch", Integer),
    col("message_ids", JSONB),
)


class PostgresStore:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def pdf_backgrounds(self, group_id: UUID) -> list[tuple[UUID, str]]:
        backgrounds = metadata.tables["pdf_backgrounds"]
        rows = await self.session.execute(
            select(backgrounds.c.id, backgrounds.c.name)
            .where(backgrounds.c.group_id == group_id, backgrounds.c.deleted_at.is_(None))
            .order_by(backgrounds.c.name, backgrounds.c.id)
        )
        return [(cast(UUID, identifier), cast(str, name)) for identifier, name in rows]

    async def publication_delivery(
        self, identifier: UUID, group_id: UUID, concert_id: UUID, chat_id: int
    ) -> str:
        # RU: Публичной SQL-роли не нужен текст других сообщений очереди.
        # EN: Project delivery metadata only; do not grant SELECT on outbox bodies.
        queue = metadata.tables["outbox"]
        row = (
            await self.session.execute(
                select(queue.c.sent, queue.c.delivered_at, queue.c.discarded_at).where(
                    queue.c.id == identifier,
                    queue.c.group_id == group_id,
                    queue.c.concert_id == concert_id,
                    queue.c.chat_id == chat_id,
                )
            )
        ).one_or_none()
        if row is None:
            raise AppError("not_found")
        return (
            "delivered"
            if row.delivered_at
            else "failed"
            if row.sent or row.discarded_at
            else "pending"
        )

    async def get[T: e.Entity](self, kind: type[T], entity_id: UUID, *, lock: bool = False) -> T:
        identity: Any = kind.id
        query = select(kind).where(identity == entity_id)
        if lock:
            query = query.with_for_update().execution_options(populate_existing=True)
        result = (await self.session.scalars(query)).one_or_none()
        if result is None:
            raise AppError("not_found")
        return result

    async def get_many[T: e.Entity](self, kind: type[T], identifiers: set[UUID]) -> list[T]:
        # RU: Один SQL-запрос вместо запроса на каждую песню. Пустой набор не читает таблицу.
        # EN: Batch IDs in one SQL query; an empty set must never become a full-table scan.
        if not identifiers:
            return []
        identity: Any = kind.id
        return list(
            (await self.session.scalars(select(kind).where(identity.in_(identifiers)))).all()
        )

    async def find[T: e.Entity](self, kind: type[T], **filters: Any) -> list[T]:
        query = select(kind)
        for key, value in filters.items():
            query = query.where(getattr(kind, key) == value)
        return list((await self.session.scalars(query)).all())

    async def exists[T: e.Entity](self, kind: type[T], **filters: Any) -> bool:
        identifier: Any = kind.id
        query = select(identifier).where(
            *(getattr(kind, key) == value for key, value in filters.items())
        )
        return bool(await self.session.scalar(select(query.exists())))

    async def visible_concert_ids(self, user_id: UUID, group_id: UUID) -> set[UUID]:
        concerts = metadata.tables["concerts"]
        return set(
            (
                await self.session.scalars(
                    select(concerts.c.id).where(
                        concerts.c.group_id == group_id,
                        concerts.c.deleted_at.is_(None),
                        performance_access(concerts, user_id),
                    )
                )
            ).all()
        )

    async def approved_concert_ids(self, concert_ids: set[UUID]) -> set[UUID]:
        if not concert_ids:
            return set()
        setlists = metadata.tables["setlists"]
        query = select(setlists.c.concert_id).where(
            setlists.c.concert_id.in_(concert_ids), setlists.c.approved.is_(True)
        )
        return set((await self.session.scalars(query)).all())

    async def accepted_replacement_sources(self, source_ids: set[UUID]) -> set[UUID]:
        if not source_ids:
            return set()
        replacements, invites, concerts = (
            metadata.tables[name] for name in ("staff_replacements", "gig_invitations", "concerts")
        )
        current = e.now()
        query = (
            select(replacements.c.source_id)
            .join(concerts, concerts.c.id == replacements.c.concert_id)
            .join(invites, invites.c.replacement_id == replacements.c.id)
            .where(
                replacements.c.source_id.in_(source_ids),
                replacements.c.status == "pending",
                replacements.c.expires_at > current,
                invites.c.group_id == replacements.c.group_id,
                invites.c.concert_id == concerts.c.id,
                invites.c.status == "accepted",
                invites.c.expires_at > current,
                invites.c.date == concerts.c.date,
                invites.c.concert_epoch == concerts.c.lifecycle_version,
            )
        )
        return set((await self.session.scalars(query)).all())

    async def roster_invitations(self, group_id: UUID, concert_id: UUID) -> list[e.GigInvitation]:
        return await self._invitation_projection(group_id=group_id, concert_id=concert_id)

    async def personal_invitations(
        self,
        user_id: UUID,
        invitation_id: UUID | None = None,
        *,
        group_id: UUID | None = None,
        concert_ids: set[UUID] | None = None,
    ) -> list[e.GigInvitation]:
        filters = {"user_id": user_id}
        if invitation_id is not None:
            filters["id"] = invitation_id
        if group_id is not None:
            filters["group_id"] = group_id
        return await self._invitation_projection(concert_ids=concert_ids, **filters)

    async def _invitation_projection(
        self, *, concert_ids: set[UUID] | None = None, **filters: UUID
    ) -> list[e.GigInvitation]:
        invites = metadata.tables["gig_invitations"]
        columns = (
            "id",
            "group_id",
            "concert_id",
            "slot_id",
            "user_id",
            "date",
            "concert_epoch",
            "expires_at",
            "status",
            "version",
            "replacement_id",
            "created_at",
        )
        query = select(*(invites.c[column] for column in columns)).where(
            *(invites.c[key] == value for key, value in filters.items())
        )
        if concert_ids is not None:
            query = query.where(invites.c.concert_id.in_(concert_ids))
        rows = (await self.session.execute(query)).mappings()
        return [e.GigInvitation(**row) for row in rows]

    async def concerts_for_user(
        self,
        user_id: UUID,
        current: date,
        *,
        offset: int,
        limit: int,
        past: bool = False,
        admin_only: bool = False,
        group_id: UUID | None = None,
    ) -> list[tuple[e.Concert, e.Group]]:
        concerts, groups = (metadata.tables[name] for name in ("concerts", "groups"))
        upcoming = concerts.c.date >= current
        query = (
            select(e.Concert, e.Group)
            .select_from(concerts)
            .join(groups, concerts.c.group_id == groups.c.id)
            .where(
                performance_access(
                    concerts,
                    user_id,
                    admin_only=admin_only,
                    directory=group_id is not None and not past,
                ),
                groups.c.deleted_at.is_(None),
                concerts.c.deleted_at.is_(None),
                ~upcoming if past else upcoming,
            )
            .order_by(
                concerts.c.date.desc() if past else concerts.c.date.asc(),
                groups.c.name,
                concerts.c.id,
            )
            .offset(offset)
            .limit(limit)
        )
        if group_id is not None:
            query = query.where(concerts.c.group_id == group_id)
        return [(row[0], row[1]) for row in (await self.session.execute(query)).all()]

    async def concert_cards(self, group_id: UUID, concert_id: UUID) -> list[e.Confirmation]:
        # RU: Фильтруем на стороне БД без приведения старого Text к JSON.
        # EN: The caller still validates exact parsed IDs and recipient ownership.
        command = metadata.tables["confirmations"].c.command
        return list(
            (
                await self.session.scalars(
                    select(e.Confirmation).where(
                        command.contains(str(group_id)),
                        command.contains(str(concert_id)),
                        command.contains('"setlist_menu"'),
                    )
                )
            ).all()
        )

    def add(self, entity: e.Entity) -> None:
        self.session.add(entity)

    async def expired[T: e.Entity](self, kind: type[T], field: str, before: datetime) -> list[T]:
        return list(
            (await self.session.scalars(select(kind).where(getattr(kind, field) <= before))).all()
        )

    async def lock_role_dictionary(self) -> None:
        await self.session.execute(
            text(
                "SELECT pg_advisory_xact_lock(hashtextextended('professional-role-dictionary', 0))"
            )
        )

    async def lock_chat(self, chat_id: int) -> None:
        await self.session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": chat_id})

    async def reset_bot_user(self, identifier: UUID, telegram_id: int) -> str:
        result = await self.session.execute(
            text("SELECT public.reset_bot_user(:identifier, :telegram_id)"),
            {"identifier": identifier, "telegram_id": telegram_id},
        )
        return cast(str, result.scalar_one())

    async def lock_people(self, identifiers: set[UUID]) -> None:
        # RU: Блокировки людей берутся до коллективов, в одном порядке между группами.
        # EN: Cross-band reservations serialize per person; no unrelated bands are blocked.
        for identifier in sorted(identifiers):
            await self.session.execute(
                text("SELECT pg_advisory_xact_lock(hashtextextended(:key,0))"),
                {"key": "setlist-staff:" + str(identifier)},
            )

    async def staffing_conflicts(
        self, identifiers: set[UUID], when: date, exclude: UUID | None
    ) -> dict[UUID, tuple[int, int]]:
        """RU: Два запроса на список кандидатов.

        EN: Return counts, never other bands' details.
        """
        if not identifiers:
            return {}
        invites, concerts, groups, periods = (
            metadata.tables[name]
            for name in ("gig_invitations", "concerts", "groups", "busy_periods")
        )
        query = (
            select(invites.c.user_id, invites.c.status)
            .join(concerts, invites.c.concert_id == concerts.c.id)
            .join(groups, invites.c.group_id == groups.c.id)
            .where(
                invites.c.user_id.in_(identifiers),
                invites.c.date == when,
                concerts.c.date == invites.c.date,
                concerts.c.lifecycle_version == invites.c.concert_epoch,
                concerts.c.deleted_at.is_(None),
                groups.c.deleted_at.is_(None),
                or_(invites.c.status == "confirmed", invites.c.expires_at > e.now()),
            )
        )
        if exclude is not None:
            query = query.where(invites.c.concert_id != exclude)
        counts = {identifier: [0, 0] for identifier in identifiers}
        for user_id, status in (await self.session.execute(query)).all():
            if status == "confirmed":
                counts[cast(UUID, user_id)][0] += 1
            elif status in ("pending", "conditional", "reconfirm", "accepted"):
                counts[cast(UUID, user_id)][1] += 1
        busy = select(periods.c.user_id).where(
            periods.c.user_id.in_(identifiers),
            periods.c.starts_on <= when,
            periods.c.ends_on >= when,
        )
        for user_id in (await self.session.scalars(busy)).all():
            counts[cast(UUID, user_id)][0] += 1
        return {identifier: (value[0], value[1]) for identifier, value in counts.items()}

    async def delete(self, entity: e.Entity) -> None:
        await self.session.delete(entity)

    async def flush(self) -> None:
        await self.session.flush()


class PostgresUnitOfWork:
    def __init__(self, engine: AsyncEngine) -> None:
        self.session = async_sessionmaker(engine, expire_on_commit=False)()
        self.store = PostgresStore(self.session)

    async def __aenter__(self) -> "PostgresUnitOfWork":
        await self.session.begin()
        return self

    async def __aexit__(
        self,
        typ: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        # RU: Unit of Work — граница одной операции пользователя: без ошибки сохраняем
        # всё вместе; при любой ошибке откатываем. finally возвращает соединение в пул.
        # EN: The unit of work commits one complete use case, or rolls it all back.
        # Always close the session so failures cannot exhaust the connection pool.
        try:
            if typ is None:
                await self.session.commit()
            else:
                await self.session.rollback()
        finally:
            await self.session.close()
