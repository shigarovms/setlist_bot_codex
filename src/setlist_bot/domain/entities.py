from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID, uuid4


def now() -> datetime:
    return datetime.now(UTC)


@dataclass(kw_only=True)
class Entity:
    id: UUID = field(default_factory=uuid4)


@dataclass(kw_only=True)
class User(Entity):
    profile: dict[str, Any] = field(default_factory=dict)
    profile_version: int = 0
    username: str = ""
    username_seen_at: datetime | None = None
    last_seen_at: datetime | None = None
    telegram_id: int
    language: str = "ru"
    display_name: str = ""
    export_settings: dict[str, Any] = field(default_factory=dict)


@dataclass(kw_only=True)
class Group(Entity):
    join_token: UUID | None = None
    setlist_style: str = "article"
    admins_only_suggestions: bool = False
    owner_id: UUID | None = None
    reminders_enabled: bool = True
    timing_coordinator_id: UUID | None = None
    performance_visibility: str | None = "own"
    name: str
    language: str = "ru"
    default_pause_seconds: int = 5
    deleted_at: datetime | None = None
    deleted_chat_id: int | None = None
    lifecycle_version: int = 0


@dataclass(kw_only=True)
class Membership(Entity):
    join_outcome: bool | None = None
    review_messages: dict[str, int] = field(default_factory=dict)
    invitation: dict[str, Any] | None = None
    requested_roles: list[str] | None = None
    version: int = 0
    group_id: UUID
    user_id: UUID
    role: str = "member"
    musical_role: str = ""
    status: str = "pending"


@dataclass(kw_only=True)
class ChatBinding(Entity):
    group_id: UUID
    chat_id: int


@dataclass(kw_only=True)
class PersonalInvitation(Entity):
    group_id: UUID
    issuer_id: UUID
    reference: str
    expires_at: datetime
    group_epoch: int
    recipient_id: UUID | None = None
    concert_id: UUID | None = None
    slot_id: UUID | None = None
    event_date: date | None = None
    event_epoch: int | None = None
    slot_version: int | None = None
    roles: list[str] = field(default_factory=list)
    membership_id: UUID | None = None
    membership_version: int | None = None
    booking_id: UUID | None = None
    state: str = "open"


@dataclass(kw_only=True)
class CalendarSubscription(Entity):
    scope: str = "groups"
    token_ciphertext: str = ""
    owner_id: UUID
    group_id: UUID | None
    token_hash: str
    language: str = "ru"
    enabled: bool = True
    version: int = 1
    created_at: datetime = field(default_factory=now)


@dataclass(kw_only=True)
class Context(Entity):
    user_id: UUID
    chat_id: int
    group_id: UUID | None = None
    concert_id: UUID | None = None
    observed_version: int | None = None
    selected_song_id: UUID | None = None


@dataclass(kw_only=True)
class Song(Entity):
    created_at: datetime = field(default_factory=now)
    group_id: UUID
    title: str
    duration_seconds: int
    bpm: int | None = None
    lights: str = ""
    comment: str = ""
    archived: bool = False
    version: int = 1


@dataclass(kw_only=True)
class SongAlias(Entity):
    group_id: UUID
    song_id: UUID
    title: str


@dataclass(kw_only=True)
class CatalogProposal(Entity):
    group_id: UUID
    author_id: UUID
    payload: dict[str, Any]
    song_id: UUID | None = None
    expected_version: int | None = None
    status: str = "pending"


@dataclass(kw_only=True)
class Concert(Entity):
    group_id: UUID
    date: date
    title: str = ""
    performance_duration_seconds: int | None = None
    performance_type: str = ""
    city: str = ""
    extra_info: str = ""
    timing: dict[str, Any] = field(default_factory=dict)
    template_source_id: UUID | None = None
    lineup_name: str = ""
    lineup_optional: bool = False
    lineup_version: int = 0
    metadata_version: int = 0
    deleted_at: datetime | None = None
    lifecycle_version: int = 0


@dataclass(kw_only=True)
class Setlist(Entity):
    group_id: UUID
    concert_id: UUID
    default_pause_seconds: int = 5
    version: int = 0
    approved_revision_id: UUID | None = None
    approved: bool = False


@dataclass(kw_only=True)
class Block(Entity):
    group_id: UUID
    setlist_id: UUID
    position: int
    title: str = ""
    break_seconds: int = 0
    kind: str = "regular"


@dataclass(kw_only=True)
class Item(Entity):
    group_id: UUID
    block_id: UUID
    song_id: UUID | None
    position: int
    pause_before: int | None = None
    pause_duration_seconds: int | None = None
    pause_label: str | None = None


@dataclass(kw_only=True)
class Revision(Entity):
    group_id: UUID
    setlist_id: UUID
    author_id: UUID
    number: int
    action: str
    snapshot: dict[str, Any]
    suggestion_number: int | None = None
    proposer_id: UUID | None = None
    created_at: datetime = field(default_factory=now)


@dataclass(kw_only=True)
class PersonalDraft(Entity):
    group_id: UUID
    concert_id: UUID
    owner_id: UUID
    content: dict[str, Any]
    version: int = 0


@dataclass(kw_only=True)
class Submission(Entity):
    group_id: UUID
    concert_id: UUID
    author_id: UUID
    snapshot: dict[str, Any]
    applied: bool = False
    declined: bool = False
    published_at: datetime | None = field(default_factory=now)
    pending_delivery: bool = False


@dataclass(kw_only=True)
class Outbox(Entity):
    actor: str = ""
    source: str = "system"
    payload: dict[str, Any] = field(default_factory=dict)
    created_at: datetime | None = field(default_factory=now)
    delivered_at: datetime | None = None
    discarded_at: datetime | None = None
    attempts: int = 0
    last_error: str = ""
    next_attempt_at: datetime | None = None
    support_request_id: UUID | None = None
    support_kind: str = ""
    chat_id: int
    text: str
    sent: bool = False
    buttons: list[list[str]] = field(default_factory=list)
    group_id: UUID | None = None
    concert_id: UUID | None = None
    monospace: bool = False
    monospace_offset: int = 0


@dataclass(kw_only=True)
class SongListTemplate(Entity):
    group_id: UUID
    concert_id: UUID
    chat_id: int
    titles: list[str]
    expires_at: datetime
    owner_id: UUID | None = None
    version: int | None = None
    group_epoch: int = 0
    concert_epoch: int = 0


@dataclass(kw_only=True)
class SetlistMessage(Entity):
    template_id: UUID
    chat_id: int
    message_id: int


@dataclass(kw_only=True)
class PdfBackground(Entity):
    group_id: UUID
    name: str
    content: bytes
    deleted_at: datetime | None = None


@dataclass(kw_only=True)
class ExportSnapshot(Entity):
    group_id: UUID
    concert_id: UUID
    chat_id: int
    payload: dict[str, Any]
    expires_at: datetime
    owner_id: UUID | None = None
    group_epoch: int = 0
    concert_epoch: int = 0


@dataclass(kw_only=True)
class ExportFile(Entity):
    export_id: UUID
    audience: str
    language: str
    transliterate: bool
    filename: str
    content: bytes


@dataclass(kw_only=True)
class CatalogImport(Entity):
    group_id: UUID
    owner_id: UUID
    chat_id: int
    source: str
    expires_at: datetime
    mapping: dict[str, int] | None = None
    has_header: bool | None = None
    status: str = "pending"


@dataclass(kw_only=True)
class MusicSearch(Entity):
    """RU: Долгий поиск и личный отбор; EN: Durable, owner-bound discovery session."""

    group_id: UUID
    owner_id: UUID
    chat_id: int
    group_epoch: int
    query: str
    expires_at: datetime
    status: str = "searching"
    data: dict[str, Any] = field(default_factory=dict)
    version: int = 1
    next_attempt_at: datetime = field(default_factory=now)
    lease_until: datetime | None = None
    lease_token: str = ""
    failures: int = 0
    created_at: datetime = field(default_factory=now)


@dataclass(kw_only=True)
class MusicCache(Entity):
    """RU/EN: Public source metadata only; never cache a user's exclusions or edits."""

    key: str
    payload: dict[str, Any]
    expires_at: datetime


@dataclass(kw_only=True)
class ProcessedUpdate(Entity):
    created_at: datetime | None = field(default_factory=now)
    update_id: int


@dataclass(kw_only=True)
class Confirmation(Entity):
    user_id: UUID
    chat_id: int
    command: str
    expires_at: datetime


@dataclass(kw_only=True)
class SupportSettings(Entity):
    key: str = "main"
    owner_telegram_id: int
    chat_id: int


@dataclass(kw_only=True)
class SupportMessage(Entity):
    outbox_id: UUID
    user_id: UUID
    chat_id: int
    message_id: int | None = None


@dataclass(kw_only=True)
class Reminder(Entity):
    group_id: UUID
    concert_id: UUID
    day: date
    outbox_id: UUID


@dataclass(kw_only=True)
class AdminSession(Entity):
    token_hash: str
    actor: str
    created_at: datetime
    expires_at: datetime


@dataclass(kw_only=True)
class AdminLoginLimit(Entity):
    key: str
    window_start: datetime
    attempts: int = 0


@dataclass(kw_only=True)
class AdminAudit(Entity):
    source: str = "web"
    actor: str
    action: str
    target: str
    request_key: str
    created_at: datetime = field(default_factory=now)
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(kw_only=True)
class SupportCase(Entity):
    version: int = 0
    last_reply_by: str = ""
    last_reply_source: str = ""
    request_id: UUID
    status: str = "open"
    updated_at: datetime = field(default_factory=now)


@dataclass(kw_only=True)
class RuntimeStatus(Entity):
    last_success_at: datetime | None = None
    last_error_at: datetime | None = None
    details: dict[str, Any] = field(default_factory=dict)
    last_activity_at: datetime | None = None
    component: str
    updated_at: datetime
    state: str
    errors: int = 0
    last_error: str = ""
    next_run: datetime | None = None


@dataclass(kw_only=True)
class DeploymentIdentity(Entity):
    key: str = "main"
    bot_id: int
    environment: str


@dataclass(kw_only=True)
class StaffRole(Entity):
    group_id: UUID
    name: str
    name_key: str


@dataclass(kw_only=True)
class LineupTemplate(Entity):
    created_at: datetime = field(default_factory=now)
    group_id: UUID
    name: str
    name_key: str
    slots: list[dict[str, Any]] = field(default_factory=list)
    version: int = 1
    is_default: bool = False


@dataclass(kw_only=True)
class StaffContact(Entity):
    permanent: bool = False
    priority: int = 100
    version: int = 1
    group_id: UUID
    user_id: UUID
    role_id: UUID
    preference: str = "normal"
    worked_count: int = 0


@dataclass(kw_only=True)
class GigSlot(Entity):
    group_id: UUID
    concert_id: UUID
    role_id: UUID
    position: int
    preferred_user_id: UUID | None = None
    required: bool = True
    removed: bool = False
    version: int = 1


@dataclass(kw_only=True)
class GigInvitation(Entity):
    group_id: UUID
    concert_id: UUID
    slot_id: UUID
    user_id: UUID
    date: date
    concert_epoch: int
    expires_at: datetime
    status: str = "pending"
    version: int = 1
    replacement_id: UUID | None = None
    notified_at: datetime | None = None
    last_reminded_at: datetime | None = None
    worked: bool = False
    created_at: datetime = field(default_factory=now)


@dataclass(kw_only=True)
class StaffReplacement(Entity):
    candidate_ref: str = ""
    candidate_link_by: UUID | None = None
    candidate_link_token: UUID | None = None
    group_id: UUID
    concert_id: UUID
    source_id: UUID
    target_id: UUID | None = None
    status: str = "pending"
    version: int = 1
    expires_at: datetime


@dataclass(kw_only=True)
class BusyPeriod(Entity):
    user_id: UUID
    starts_on: date
    ends_on: date


@dataclass(kw_only=True)
class ProfessionalRole(Entity):
    key: str
    title: str
    aliases: list[str] = field(default_factory=list)
    retired_aliases: list[str] = field(default_factory=list)
    version: int = 1


@dataclass(kw_only=True)
class MemberBoard(Entity):
    group_id: UUID
    chat_id: int
    group_epoch: int
    message_ids: list[int] = field(default_factory=list)
