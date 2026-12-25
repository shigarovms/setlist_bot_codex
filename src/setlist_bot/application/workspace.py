"""Navigation for the member-facing workspace, independent of the client."""

from typing import Any
from uuid import UUID

from setlist_bot.application.catalog import SONG_FIELDS, Catalog, song_data
from setlist_bot.application.groups import Groups
from setlist_bot.application.ports import Store
from setlist_bot.application.setlists import Setlists
from setlist_bot.application.staffing import Staffing
from setlist_bot.application.workspace_replacements import active_replacements
from setlist_bot.application.workspace_roster import WorkspaceRoster
from setlist_bot.application.workspace_setlists import revision_token
from setlist_bot.application.workspace_timing import timing_ready
from setlist_bot.domain.concerts import concert_label, today
from setlist_bot.domain.entities import (
    CatalogProposal,
    Concert,
    GigInvitation,
    Group,
    Membership,
    Setlist,
    Song,
    SongAlias,
    StaffReplacement,
    User,
    now,
)
from setlist_bot.domain.participation import OPEN_INVITATIONS
from setlist_bot.domain.rules import AppError, clock, flat_content, is_pause, normalize, totals

PAGE_SIZE = 20
REPERTOIRE_PAGE_SIZE = 120
INVITATION_PRIORITIES = {
    "reconfirm": 0,
    "pending": 1,
    "accepted": 2,
    "conditional": 3,
    "confirmed": 4,
}


async def can_open_draft(groups: Groups, group_id: UUID) -> bool:
    try:
        await groups.can_suggest(group_id)
    except AppError as exc:
        if exc.code != "admin_suggestions_only":
            raise
        return False
    return True


class Workspace:
    def __init__(self, store: Store, user: User) -> None:
        self.store, self.user = store, user

    async def bands(self) -> dict[str, Any]:
        memberships = await self.store.find(Membership, user_id=self.user.id)
        by_group = {row.group_id: row for row in memberships}
        groups = await self.store.get_many(Group, {member.group_id for member in memberships})
        return {
            "language": self.user.language,
            "applications": [
                {
                    "id": str(g.id),
                    "name": g.name,
                    "version": m.version,
                    "status": "pending"
                    if m.status == "pending"
                    else "approved"
                    if m.join_outcome
                    else "rejected",
                }
                for g in groups
                if not g.deleted_at
                and ((m := by_group[g.id]).status == "pending" or m.join_outcome is not None)
            ],
            "bands": [
                {"id": str(group.id), "name": group.name}
                for group in sorted(groups, key=lambda row: (row.name.casefold(), row.id))
                if group.deleted_at is None and by_group[group.id].status == "active"
            ],
        }

    async def performances(self, group_id: UUID, *, past: bool, page: int) -> dict[str, Any]:
        groups = Groups(self.store, self.user)
        group = await groups.access(group_id)
        can_edit = await can_open_draft(groups, group_id)
        current = today()
        rows = await self.store.concerts_for_user(
            self.user.id,
            current,
            offset=page * PAGE_SIZE,
            limit=PAGE_SIZE + 1,
            past=past,
            group_id=group_id,
        )
        member = (await self.store.find(Membership, group_id=group_id, user_id=self.user.id))[0]
        start = {}
        if member.role == "admin" and not past and page == 0:
            start = {
                "add_songs": not await self.store.exists(Song, group_id=group_id, archived=False),
                "invite": not any(
                    row.status == "active" and row.role != "admin" or row.invitation
                    for row in await self.store.find(Membership, group_id=group_id)
                ),
            }
        events = {event.id: event for event, _ in rows[:PAGE_SIZE]}
        marks = await self.invitation_marks(group, events) if events and not past else {}
        approved = {
            row.concert_id
            for row in await self.store.find(Setlist, group_id=group_id, approved=True)
            if row.concert_id in events
        }
        visible = await self.store.visible_concert_ids(self.user.id, group.id) if events else set()
        assigned = []
        if (
            member.role != "admin"
            and group.timing_coordinator_id == self.user.id
            and not past
            and page == 0
        ):
            if not events:
                visible = await self.store.visible_concert_ids(self.user.id, group.id)
            assigned = [
                event
                for event in await self.store.find(Concert, group_id=group.id, deleted_at=None)
                if event.date >= current and event.id not in visible
            ]
            assigned.sort(key=lambda event: (event.date, event.id))
        return {
            "language": self.user.language,
            "band": group.name,
            "can_edit_draft": can_edit,
            "admin": member.role == "admin",
            "current_year": current.year,
            "onboarding": start,
            "has_next": len(rows) > PAGE_SIZE,
            "timing_assignments": [
                {"id": str(event.id), "label": concert_label(event, self.user.language)}
                for event in assigned
            ],
            "performances": [
                {
                    "id": str(row.id),
                    "date": row.date.isoformat(),
                    "title": row.title,
                    "city": row.city,
                    "approved": row.id in approved and row.id in visible and not mark.get("answer"),
                    "setlist_access": row.id in visible and not mark.get("answer"),
                    **mark,
                }
                for row in events.values()
                for mark in (marks.get(row.id, {}),)
            ],
        }

    async def invitation_marks(
        self, group: Group, events: dict[UUID, Concert]
    ) -> dict[UUID, dict[str, Any]]:
        invitations: dict[UUID, GigInvitation] = {}
        marks: dict[UUID, dict[str, Any]] = {}
        personal = await self.store.personal_invitations(
            self.user.id, group_id=group.id, concert_ids=set(events)
        )
        personal.sort(key=lambda row: (INVITATION_PRIORITIES.get(row.status, 5), row.id))
        for invite in personal:
            event = events[invite.concert_id]
            if (
                event.id not in invitations
                and invite.status in OPEN_INVITATIONS | {"confirmed"}
                and Staffing.valid(invite, event, group)
            ):
                invitations[event.id] = invite
        if not invitations:
            return marks
        replacements = {
            row.source_id: row
            for row in await self.store.find(StaffReplacement, group_id=group.id, status="pending")
            if row.concert_id in events and row.expires_at > now()
        }
        for event_id, invite in invitations.items():
            state = invite.status
            if state == "confirmed":
                replacement = replacements.get(invite.id)
                if not replacement or not any(
                    candidate.replacement_id == replacement.id
                    and candidate.status == "accepted"
                    and Staffing.valid(candidate, events[event_id], group)
                    for candidate in await self.store.roster_invitations(group.id, event_id)
                ):
                    continue
                state = "accepted"
            marks[event_id] = {
                "invitation": str(invite.id),
                "invitation_status": state,
                "answer": state in ("reconfirm", "pending"),
            }
        return marks

    async def performance(self, group_id: UUID, performance_id: UUID) -> dict[str, Any]:
        groups = Groups(self.store, self.user)
        group = await groups.access(group_id)
        snapshot, version, approved = await Setlists(self.store, self.user).read(
            group_id, performance_id
        )
        concert = await self.store.get(Concert, performance_id)
        member = (
            await self.store.find(
                Membership, group_id=group_id, user_id=self.user.id, status="active"
            )
        )[0]
        items = flat_content(snapshot)["blocks"][0]["items"]
        readiness = None
        if member.role == "admin":
            roster = WorkspaceRoster(self.store, self.user)
            all_slots = await roster.slots(concert)
            slots = [slot for slot in all_slots if slot.required]
            confirmed = {
                invite.slot_id: invite.id
                for invite in await roster.active(concert, group)
                if invite.status == "confirmed"
            }
            pending = [
                row
                for row in await active_replacements(self.store, concert)
                if row.source_id in confirmed.values()
            ]
            filled = sum(slot.id in confirmed for slot in slots)
            ready_timing = timing_ready(concert)
            lineup_ready = concert.lineup_optional or (bool(all_slots) and filled == len(slots))
            readiness = {
                "ready": lineup_ready and not pending and approved and ready_timing,
                "slots": len(slots),
                "configured": bool(all_slots),
                "confirmed": filled,
                "optional": concert.lineup_optional,
                "missing_slot": next(
                    (str(slot.id) for slot in slots if slot.id not in confirmed), None
                ),
                "replacements": len(pending),
                "replacement": str(pending[0].id) if pending else None,
                "timing": "ready"
                if ready_timing
                else "draft"
                if concert.timing.get("rows")
                else "empty",
            }
        return {
            "language": self.user.language,
            "band": group.name,
            "performance": {
                "id": str(concert.id),
                "date": concert.date.isoformat(),
                "title": concert.title,
                "city": concert.city,
                "type": concert.performance_type,
                "info": concert.extra_info,
                "planned_seconds": concert.performance_duration_seconds,
                "version": concert.metadata_version,
                "epoch": concert.lifecycle_version,
            },
            "readiness": readiness,
            "can_view_timing": True,
            "can_edit_draft": await can_open_draft(groups, group_id),
            "admin": member.role == "admin",
            "setlist": {
                "approved": approved,
                "version": version,
                "token": revision_token(group, concert, snapshot),
                "seconds": totals(snapshot)[2],
                "entries": [
                    {
                        "kind": "pause",
                        "duration_seconds": item["duration_seconds"],
                        "label": item.get("pause_label"),
                    }
                    if is_pause(item)
                    else {
                        "kind": "song",
                        "duration_seconds": item["duration_seconds"],
                        "title": item["title"],
                        "bpm": item.get("bpm"),
                        "lights": item.get("lights"),
                        "comment": item.get("comment"),
                    }
                    for item in items
                ],
            },
        }

    async def repertoire(
        self, group_id: UUID, *, archived: bool, page: int, query: str, song_id: UUID | None
    ) -> dict[str, Any]:
        group = await Groups(self.store, self.user).access(group_id)
        catalog = Catalog(self.store, self.user)
        membership = (await self.store.find(Membership, group_id=group_id, user_id=self.user.id))[0]
        context = {
            "language": self.user.language,
            "band": group.name,
            "admin": membership.role == "admin",
        }
        if song_id is not None:
            song = await catalog.song(group_id, song_id)
            aliases = await self.store.find(SongAlias, group_id=group_id, song_id=song.id)
            return {**context, "song": {**song_data(song, aliases), "archived": song.archived}}
        songs = (
            await catalog.search(group_id, query, archived=archived)
            if query
            else await catalog.list_songs(group_id, archived=archived)
        )

        def alphabetical(song: Song) -> tuple[bool, str, UUID]:
            title = normalize(song.title)
            return not title[:1].isalpha(), title, song.id

        songs.sort(key=alphabetical)
        page = min(page, max(0, (len(songs) - 1) // REPERTOIRE_PAGE_SIZE))
        start = page * REPERTOIRE_PAGE_SIZE
        pending_proposals = (
            len(await self.store.find(CatalogProposal, group_id=group_id, status="pending"))
            if membership.role == "admin"
            else 0
        )
        return {
            **context,
            "pending_proposals": pending_proposals,
            "page": page,
            "has_next": start + REPERTOIRE_PAGE_SIZE < len(songs),
            "songs": [
                {"id": str(song.id), "title": song.title, "duration": clock(song.duration_seconds)}
                for song in songs[start : start + REPERTOIRE_PAGE_SIZE]
            ],
        }

    async def proposals(
        self, group_id: UUID, page: int, *, proposal_id: UUID | None = None
    ) -> dict[str, Any]:
        groups = Groups(self.store, self.user)
        group = await groups.access(group_id, admin=True)
        pending = await self.store.find(CatalogProposal, group_id=group_id, status="pending")
        pending.sort(key=lambda proposal: proposal.id)
        if proposal_id is not None:
            page = next(
                (i // PAGE_SIZE for i, row in enumerate(pending) if row.id == proposal_id), page
            )
        start = page * PAGE_SIZE
        rows = pending[start : start + PAGE_SIZE]
        songs = await self.store.get_many(Song, {row.song_id for row in rows if row.song_id})
        titles = {song.id: song.title for song in songs if song.group_id == group_id}
        authors = {
            user_id: await groups.name(group_id, user_id) for user_id in {r.author_id for r in rows}
        }
        return {
            "language": self.user.language,
            "band": group.name,
            "page": page,
            "has_next": start + PAGE_SIZE < len(pending),
            "proposals": [
                {
                    "id": str(row.id),
                    "author": authors[row.author_id],
                    "original_title": titles.get(row.song_id) if row.song_id else None,
                    "fields": {
                        key: row.payload[key]
                        for key in (*SONG_FIELDS, "alias", "aliases")
                        if key in row.payload
                    },
                }
                for row in rows
            ],
        }
