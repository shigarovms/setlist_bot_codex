"""Shareable invitations addressed to one Telegram account."""

from datetime import UTC, datetime, time, timedelta
from typing import Any
from uuid import UUID

from setlist_bot.application.activity import record_activity
from setlist_bot.application.groups import Groups
from setlist_bot.application.ports import Store
from setlist_bot.application.role_dictionary import RoleDictionary
from setlist_bot.application.staffing import Staffing
from setlist_bot.application.team import Team
from setlist_bot.application.user_lookup import checked_target, known_user
from setlist_bot.domain.concerts import today
from setlist_bot.domain.entities import (
    Concert,
    GigInvitation,
    GigSlot,
    Group,
    Membership,
    PersonalInvitation,
    User,
    now,
)
from setlist_bot.domain.participation import OPEN_INVITATIONS
from setlist_bot.domain.rules import AppError, require
from setlist_bot.domain.telegram_identity import normalized_username

PERSONAL_LINK_KIND = "miniapp_personal_link"


class PersonalInvitations:
    def __init__(self, store: Store, user: User) -> None:
        self.store, self.user = store, user

    @staticmethod
    def summary(link: PersonalInvitation) -> dict[str, Any]:
        return {
            "link": str(link.id),
            "reference": link.reference,
            "roles": link.roles,
            "slot": str(link.slot_id) if link.slot_id else None,
            "expires_at": link.expires_at.isoformat(),
        }

    async def command(self, body: dict[str, Any], signed_username: str | None) -> dict[str, Any]:
        action = body.get("action")
        if action in ("claim", "revoke"):
            identifier = UUID(body["link"])
            link = await self.store.get(PersonalInvitation, identifier)
            if action == "claim":
                self.authorize(link, signed_username)
            else:
                await Groups(self.store, self.user).access(link.group_id, admin=True)
            return {
                "action": action,
                "link": str(identifier),
                **({"username": signed_username} if action == "claim" else {}),
            }
        require(action == "issue", "input")
        group_id = UUID(body["band"])
        await Groups(self.store, self.user).access(group_id, admin=True)
        old = None
        if body.get("replace"):
            old = await self.store.get(PersonalInvitation, UUID(body["replace"]))
            require(
                old.group_id == group_id and old.slot_id is None and not body.get("slot"),
                "forbidden",
            )
        reference = body.get("reference")
        require(isinstance(reference, str) and 0 < len(reference.strip()) <= 64, "input")
        assert isinstance(reference, str)
        reference = reference.strip()
        if not (reference.isascii() and reference.isdecimal()):
            reference = "@" + normalized_username(reference)
        if old is not None:
            require(old.reference == reference, "conflict")
        if old is not None and old.recipient_id is not None:
            recipient = await self.store.get(User, old.recipient_id)
        else:
            try:
                recipient = await known_user(self.store, reference)
            except AppError as exc:
                if exc.code != "admin_user_unknown" or not reference.startswith("@"):
                    raise
                recipient = None
        command: dict[str, Any] = {
            "action": action,
            "group": str(group_id),
            "reference": reference,
            "recipient": str(recipient.id) if recipient else None,
        }
        if old is not None:
            command["replace"] = str(old.id)
        if body.get("slot") is not None:
            require(type(body.get("version")) is int, "input")
            command.update(slot=str(UUID(body["slot"])), version=body["version"])
        else:
            roles = body.get("roles")
            require(isinstance(roles, str) and 0 < len(roles.strip()) <= 4000, "input")
            command["roles"] = roles
        return command

    def authorize(self, link: PersonalInvitation, signed_username: str | None) -> None:
        require(
            link.recipient_id == self.user.id
            if link.recipient_id is not None
            else bool(signed_username) and link.reference == f"@{signed_username}",
            "personal_invite_recipient",
        )

    async def context(self, link: PersonalInvitation, group: Group) -> GigSlot | None:
        require(
            group.deleted_at is None and group.lifecycle_version == link.group_epoch,
            "input_expired",
        )
        if link.slot_id is None:
            return None
        slot = await self.store.get(GigSlot, link.slot_id)
        assert link.concert_id is not None
        event = await self.store.get(Concert, link.concert_id)
        require(
            slot.group_id == event.group_id == group.id
            and slot.concert_id == event.id
            and not slot.removed
            and slot.required
            and event.deleted_at is None
            and event.lifecycle_version == link.event_epoch
            and event.date == link.event_date
            and (link.booking_id is not None or slot.version == link.slot_version),
            "input_expired",
        )
        return slot

    async def status(self, link: PersonalInvitation) -> str:
        if link.state != "open":
            return link.state
        if link.membership_id is not None:
            member = await self.store.get(Membership, link.membership_id)
            if member.invitation is None or member.version != link.membership_version:
                return "revoked"
            await Team(self.store, self.user).validate(member, lock=False)
        if link.booking_id is not None:
            assert link.concert_id is not None
            rows = await self.store.roster_invitations(link.group_id, link.concert_id)
            booking = next((row for row in rows if row.id == link.booking_id), None)
            if booking is None or booking.status not in OPEN_INVITATIONS | {
                "confirmed",
                "declined",
            }:
                return "revoked"
            if booking.status == "confirmed":
                return "accepted"
            if booking.status == "declined":
                return "declined"
            if booking.status == "conditional" and link.expires_at > now():
                return "conditional"
        return "expired" if link.expires_at <= now() else "open"

    async def view(self, identifier: UUID, signed_username: str | None) -> dict[str, Any]:
        links = await self.store.find(PersonalInvitation, id=identifier)
        require(bool(links), "input_expired")
        link = links[0]
        self.authorize(link, signed_username)
        group = await self.store.get(Group, link.group_id)
        await self.context(link, group)
        state = await self.status(link)
        if state == "open" and link.membership_id is None and link.booking_id is None:
            state = "claim"
        return {
            "language": self.user.language,
            "state": state,
            "band": group.name,
            "band_id": str(group.id),
            "kind": "gig" if link.slot_id else "team",
            "membership": str(link.membership_id) if link.membership_id else None,
            "invitation": str(link.booking_id) if link.booking_id else None,
        }

    async def listing(self, group_id: UUID, concert_id: UUID | None = None) -> list[dict[str, Any]]:
        group = await self.store.get(Group, group_id)
        links = await self.store.find(
            PersonalInvitation, group_id=group_id, concert_id=concert_id, state="open"
        )
        visible = []
        for link in sorted(links, key=lambda row: row.expires_at):
            if link.expires_at <= now():
                continue
            try:
                await self.context(link, group)
                if await self.status(link) == "open":
                    visible.append(self.summary(link))
            except AppError as exc:
                if exc.code not in ("input_expired", "not_found"):
                    raise
        return visible

    async def materialize(
        self, link: PersonalInvitation, slot: GigSlot | None, person: User
    ) -> None:
        issuer = await self.store.get(User, link.issuer_id)
        if slot is None:
            current = await Groups(self.store, issuer).permanent_roles(link.group_id, person.id)
            require(bool(set(link.roles) - set(current)), "already_done")
            member = await Team(self.store, issuer).invite(
                link.group_id, person.id, link.roles, send=False
            )
            require(member.invitation is not None, "already_done")
            assert member.invitation is not None
            link.membership_id, link.membership_version = member.id, member.version
            link.roles = member.invitation["roles"]
            link.expires_at = min(
                link.expires_at, datetime.fromisoformat(member.invitation["expires_at"])
            )
        else:
            booking = await Staffing(self.store, issuer).invite(
                slot.id, person.id, slot.version, force=True, require_response=True
            )
            link.booking_id = booking.id
            link.expires_at = min(link.expires_at, booking.expires_at)
        link.recipient_id = person.id

    async def issue(self, command: dict[str, Any]) -> dict[str, Any]:
        group_id = UUID(command["group"])
        recipient = UUID(command["recipient"]) if command["recipient"] else None
        group = await Groups(self.store, self.user).access(group_id, admin=True)
        reference = command["reference"]
        if replaced := command.get("replace"):
            old_link = await self.store.get(PersonalInvitation, UUID(replaced), lock=True)
            require(
                old_link.group_id == group_id
                and old_link.slot_id is None
                and old_link.reference == reference
                and old_link.recipient_id in (None, recipient)
                and await self.status(old_link) == "open",
                "input_expired",
            )
            person = await self.store.get(User, recipient) if recipient else None
        else:
            person = await checked_target(self.store, recipient, reference) if recipient else None
        require(person is None or person.id != self.user.id, "input")
        link = PersonalInvitation(
            group_id=group_id,
            issuer_id=self.user.id,
            reference=reference,
            recipient_id=recipient,
            group_epoch=group.lifecycle_version,
            expires_at=now() + timedelta(days=7),
        )
        slot = None
        if slot_id := command.get("slot"):
            slot = await self.store.get(GigSlot, UUID(slot_id))
            event = await self.store.get(Concert, slot.concert_id)
            require(
                slot.group_id == event.group_id == group_id
                and slot.required
                and not slot.removed
                and slot.version == command["version"]
                and event.deleted_at is None
                and event.date >= today(),
                "input_expired",
            )
            require(
                not await self.store.find(GigInvitation, slot_id=slot.id, status="confirmed"),
                "staff_filled",
            )
            link.slot_id, link.concert_id = slot.id, event.id
            link.event_date, link.event_epoch, link.slot_version = (
                event.date,
                event.lifecycle_version,
                slot.version,
            )
            end = datetime.combine(event.date + timedelta(days=1), time(), UTC)
            link.expires_at = min(link.expires_at, end)
        else:
            link.roles = (await RoleDictionary(self.store).index()).local_names(command["roles"])
            require(bool(link.roles), "input")
        previous = await self.store.find(
            PersonalInvitation, group_id=group_id, slot_id=link.slot_id, state="open"
        )
        if person is not None:
            await self.materialize(link, slot, person)
        for old in previous:
            if (
                old.reference == reference
                and old.recipient_id in (None, recipient)
                or recipient is not None
                and old.recipient_id == recipient
            ) and old.expires_at > now():
                old.state = "revoked"
        self.store.add(link)
        record_activity(
            self.store, self.user, "personal_invite_issued", link.id, group_id=str(group_id)
        )
        return self.summary(link)

    async def apply(self, command: dict[str, Any]) -> dict[str, Any]:
        action = command["action"]
        if action == "issue":
            return await self.issue(command)
        link = await self.store.get(PersonalInvitation, UUID(command["link"]))
        if action == "revoke":
            group = await Groups(self.store, self.user).access(link.group_id, admin=True)
        else:
            self.authorize(link, command["username"])
            group = await self.store.get(Group, link.group_id, lock=True)
        link = await self.store.get(PersonalInvitation, link.id, lock=True)
        if action == "claim":
            self.authorize(link, command["username"])
        slot = await self.context(link, group)
        state = await self.status(link)
        if action == "revoke":
            require(state == "open", "input_expired")
            if link.membership_id is not None:
                assert link.membership_version is not None
                await Team(self.store, self.user).cancel(
                    link.membership_id, link.membership_version
                )
            if link.booking_id is not None:
                booking = await self.store.get(GigInvitation, link.booking_id)
                await Staffing(self.store, self.user).cancel_invitation(booking.id, booking.version)
            link.state = "revoked"
            record_activity(self.store, self.user, "personal_invite_revoked", link.id)
        elif state == "open" and link.membership_id is None and link.booking_id is None:
            issuer = await self.store.get(User, link.issuer_id)
            await Groups(self.store, issuer).access(group.id, admin=True)
            await self.materialize(link, slot, self.user)
        return {}
