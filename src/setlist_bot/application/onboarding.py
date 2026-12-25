"""Telegram-bound setup and membership requests from the workspace."""

import json
from datetime import timedelta
from typing import Any
from uuid import UUID

from setlist_bot.application.ports import Store
from setlist_bot.application.team import Team
from setlist_bot.domain.entities import (
    ChatBinding,
    Confirmation,
    Group,
    Membership,
    Outbox,
    StaffRole,
    User,
    now,
)
from setlist_bot.domain.rules import AppError, require
from setlist_bot.domain.staff_roles import role_display

ENTRY = "onboard_entry"
REQUEST = "onboard_request"


async def entry(
    store: Store,
    user: User,
    chat_id: int,
    title: str,
    *,
    group_id: UUID | None = None,
    personal: bool = False,
    owner: int | None = None,
) -> Confirmation:
    require(chat_id < 0, "group_only")
    candidates = await store.find(Confirmation, chat_id=chat_id)
    if not personal:
        for row in candidates:
            data = json.loads(row.command)
            if data.get("kind") == ENTRY and not data["personal"] and row.expires_at > now():
                if owner is not None and data.get("owner") != owner:
                    row.command = json.dumps({**data, "owner": owner})
                return row
    row = Confirmation(
        user_id=user.id,
        chat_id=chat_id,
        expires_at=now() + (timedelta(minutes=30) if personal else timedelta(days=30)),
        command=json.dumps(
            {
                "kind": ENTRY,
                "title": title[:200],
                "owner": owner,
                "personal": personal,
                "band": str(group_id) if group_id else None,
            }
        ),
    )
    store.add(row)
    return row


async def role_choices(store: Store, user: User, group_id: UUID | None = None) -> list[str]:
    common = (
        "Вокал",
        "Гитара",
        "Бас-гитара",
        "Клавишные",
        "Ударные",
        "Звук",
        "Свет",
        "Тур-менеджер",
        "Технический директор",
    )
    if user.language == "en":
        common = (
            "Vocals",
            "Guitar",
            "Bass",
            "Keys",
            "Drums",
            "Sound",
            "Lighting",
            "Tour manager",
            "Technical director",
        )
    roles = await store.find(StaffRole, group_id=group_id) if group_id else []
    choices = [*user.profile.get("roles", []), *common, *(role.name for role in roles)]
    return list(dict.fromkeys(role_display(name, user.language) for name in choices))[:24]


class Onboarding:
    def __init__(self, store: Store, user: User):
        self.store, self.user = store, user

    async def target(
        self, *, token: UUID | None, band: UUID | None
    ) -> tuple[int, Group | None, dict[str, Any]]:
        require(bool(token) != bool(band), "input")
        group: Group | None
        proof: dict[str, Any] = {}
        if token:
            links = await self.store.find(Group, join_token=token)
            if links:
                group = links[0]
                require(group.deleted_at is None, "input_expired")
                bindings = await self.store.find(ChatBinding, group_id=group.id)
                require(bool(bindings), "input_expired")
                return bindings[0].chat_id, group, {"share": True}
            require(await self.store.exists(Confirmation, id=token), "onboarding_expired")
            row = await self.store.get(Confirmation, token)
            proof = json.loads(row.command)
            require(
                proof.get("kind") == ENTRY
                and row.chat_id < 0
                and row.expires_at > now()
                and (not proof["personal"] or row.user_id == self.user.id),
                "group_creation_expired",
            )
            chat_id = row.chat_id
            bindings = await self.store.find(ChatBinding, chat_id=chat_id)
        else:
            bindings = await self.store.find(ChatBinding, group_id=band)
            require(bool(bindings) and bindings[0].chat_id < 0, "not_found")
            chat_id = bindings[0].chat_id
        group = await self.store.get(Group, bindings[0].group_id) if bindings else None
        if group:
            require(group.deleted_at is None, "in_trash")
        if proof.get("band"):
            require(group is not None and str(group.id) == proof["band"], "input_expired")
        return chat_id, group, proof

    async def view(self, *, token: UUID | None, band: UUID | None) -> dict[str, Any]:
        _, group, proof = await self.target(token=token, band=band)
        result: dict[str, Any] = {"language": self.user.language}
        preferred = self.user.profile.get("roles") or []
        if group is None:
            return {
                **result,
                "state": "setup",
                "title": proof["title"],
                "owner": proof.get("owner") == self.user.telegram_id,
                "roles": await role_choices(self.store, self.user),
                "preferred": preferred,
            }
        result.update(band=group.name, band_id=str(group.id))
        memberships = await self.store.find(Membership, group_id=group.id, user_id=self.user.id)
        if memberships:
            member = memberships[0]
            if member.status == "active":
                return {**result, "state": "member"}
            if member.invitation:
                try:
                    await Team(self.store, self.user).validate(member, lock=False)
                except AppError as error:
                    if error.code not in ("input_expired", "in_trash"):
                        raise
                else:
                    return {**result, "state": "invited", "membership": str(member.id)}
            if member.status == "pending":
                return {
                    **result,
                    "state": "requested",
                    "version": member.version,
                    "roles": await role_choices(self.store, self.user, group.id),
                    "preferred": member.requested_roles or [],
                    "name": member.musical_role or self.user.display_name,
                }
        return {
            **result,
            "state": "join",
            "name": self.user.profile.get("name") or self.user.display_name or self.user.username,
            "roles": await role_choices(self.store, self.user, group.id),
            "preferred": preferred,
        }

    async def status(self, identifier: UUID) -> dict[str, Any]:
        row = await self.store.get(Confirmation, identifier)
        data = json.loads(row.command)
        require(
            row.user_id == self.user.id
            and data.get("onboarding") is True
            and data.get("kind") in (REQUEST, "create_group"),
            "forbidden",
        )
        if row.expires_at <= now() and data["status"] in ("queued", "review"):
            return {"status": "expired"}
        return {key: data[key] for key in ("status", "error", "band") if data.get(key) is not None}

    async def request(self, body: dict[str, Any]) -> dict[str, Any]:
        identifier = UUID(body["request"])
        await self.store.lock_chat(self.user.telegram_id)
        prior = await self.store.find(Confirmation, id=identifier)
        if prior:
            return {**await self.status(identifier), "request": str(identifier)}
        token = UUID(body["entry"]) if body.get("entry") else None
        band = UUID(body["band"]) if body.get("band") else None
        chat_id, group, _ = await self.target(token=token, band=band)
        action, name, roles = body.get("action"), body.get("name"), body.get("roles", "")
        if action in ("edit", "withdraw", "dismiss"):
            require(group is not None and type(body.get("version")) is int, "input")
            assert group
            rows = await self.store.find(Membership, user_id=self.user.id, group_id=group.id)
            require(bool(rows) and rows[0].version == body["version"], "input_expired")
            if action == "dismiss":
                require(rows[0].join_outcome is not None, "input_expired")
            else:
                require(rows[0].status == "pending", "input_expired")
            name = rows[0].musical_role or self.user.display_name or "—"
        else:
            require(action == ("join" if group else "setup"), "input")
        if not isinstance(name, str) or not 0 < len(name.strip()) <= 200:
            raise AppError("group_name")
        if not isinstance(roles, str) or len(roles) > 4000:
            raise AppError("input")
        if action in ("join", "edit") or (action == "setup" and roles.strip()):
            from setlist_bot.application.role_dictionary import RoleDictionary

            roles = "\n".join((await RoleDictionary(self.store).index()).local_names(roles))
        previous = await self.store.find(Confirmation, user_id=self.user.id, chat_id=chat_id)
        for row in previous:
            data = json.loads(row.command)
            if (
                data.get("onboarding")
                and data.get("action") == action
                and data.get("status") in ("queued", "review")
                and row.expires_at > now()
            ):
                return {**await self.status(row.id), "request": str(row.id)}
        self.store.add(
            Confirmation(
                id=identifier,
                user_id=self.user.id,
                chat_id=chat_id,
                expires_at=now() + timedelta(days=1),
                command=json.dumps(
                    {
                        "kind": REQUEST,
                        "onboarding": True,
                        "status": "queued",
                        "action": action,
                        "version": body.get("version"),
                        "entry": str(token) if token else None,
                        "band": str(group.id) if group else None,
                        "name": name.strip(),
                        "roles": roles.strip(),
                    }
                ),
            )
        )
        self.store.add(
            Outbox(
                chat_id=chat_id,
                group_id=group.id if group else None,
                support_kind="onboarding",
                text="",
                payload={"request": str(identifier)},
            )
        )
        return {"status": "queued", "request": str(identifier)}
