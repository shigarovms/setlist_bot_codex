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
) -> Confirmation:
    require(chat_id < 0, "group_only")
    candidates = await store.find(Confirmation, chat_id=chat_id)
    if not personal:
        for row in candidates:
            data = json.loads(row.command)
            if data.get("kind") == ENTRY and not data["personal"] and row.expires_at > now():
                return row
    row = Confirmation(
        user_id=user.id,
        chat_id=chat_id,
        expires_at=now() + (timedelta(minutes=30) if personal else timedelta(days=30)),
        command=json.dumps(
            {
                "kind": ENTRY,
                "title": title[:200],
                "personal": personal,
                "band": str(group_id) if group_id else None,
            }
        ),
    )
    store.add(row)
    return row


class Onboarding:
    def __init__(self, store: Store, user: User):
        self.store, self.user = store, user

    async def target(
        self, *, token: UUID | None, band: UUID | None
    ) -> tuple[int, Group | None, dict[str, Any]]:
        require(bool(token) != bool(band), "input")
        proof: dict[str, Any] = {}
        if token:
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
        if group is None:
            return {**result, "state": "setup", "title": proof["title"]}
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
                return {**result, "state": "requested"}
        common = ("Вокал", "Гитара", "Бас-гитара", "Клавишные", "Ударные", "Звук", "Свет")
        if self.user.language == "en":
            common = ("Vocals", "Guitar", "Bass", "Keys", "Drums", "Sound", "Lighting")
        roles = await self.store.find(StaffRole, group_id=group.id)
        return {
            **result,
            "state": "join",
            "name": self.user.profile.get("name") or self.user.display_name or self.user.username,
            "roles": list(dict.fromkeys([*(r.name for r in roles), *common]))[:20],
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
        require(action == ("join" if group else "setup"), "input")
        if not isinstance(name, str) or not 0 < len(name.strip()) <= 200:
            raise AppError("group_name")
        if not isinstance(roles, str) or len(roles) > 4000:
            raise AppError("input")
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
