import json
from datetime import timedelta
from uuid import UUID

from setlist_bot.application.activity import record_activity
from setlist_bot.application.member_boards import queue_member_board
from setlist_bot.application.message_refresh import queue_card_refreshes
from setlist_bot.application.ports import Store
from setlist_bot.application.support import Support
from setlist_bot.domain.entities import (
    ChatBinding,
    Confirmation,
    Context,
    Group,
    Membership,
    StaffContact,
    StaffRole,
    User,
    now,
)
from setlist_bot.domain.rules import SuggestionRestricted, pause_seconds, require


class Groups:
    def __init__(self, store: Store, user: User) -> None:
        self.store, self.user = store, user

    async def can_suggest(self, group_id: UUID) -> None:
        """RU: Проверка и для команд, и для старых кнопок. EN: Enforce below the UI."""
        group = await self.access(group_id)
        if group.admins_only_suggestions:
            member = (await self.store.find(Membership, group_id=group_id, user_id=self.user.id))[0]
            if member.role != "admin":
                raise SuggestionRestricted(group_id)

    async def access(self, group_id: UUID, *, admin: bool = False, deleted: bool = False) -> Group:
        memberships = await self.store.find(Membership, group_id=group_id, user_id=self.user.id)
        require(bool(memberships) and memberships[0].status == "active", "forbidden")
        require(not admin or memberships[0].role == "admin", "admin_only")
        # RU: Блокировка коллектива сериализует правки из разных чатов. Права проверены выше.
        # EN: The tenant row lock serializes mutations across group and private chats.
        group = await self.store.get(Group, group_id, lock=True)
        # RU: Пока ожидали блокировку, администратор мог отозвать права участника.
        # EN: Re-read permission under the tenant lock; never authorize from a stale role.
        membership = await self.store.get(Membership, memberships[0].id, lock=True)
        require(membership.status == "active", "forbidden")
        require(not admin or membership.role == "admin", "admin_only")
        require(deleted or group.deleted_at is None, "in_trash")
        return group

    async def performance_access(self, group_id: UUID, concert_id: UUID) -> None:
        await self.access(group_id)
        await self.check_performance_visibility(group_id, concert_id)

    async def check_performance_visibility(self, group_id: UUID, concert_id: UUID) -> None:
        require(
            concert_id in await self.store.visible_concert_ids(self.user.id, group_id),
            "performance_forbidden",
        )

    async def check_creation_chat(self, chat_id: int) -> None:
        await self.store.lock_chat(chat_id)
        require(not await self.store.find(ChatBinding, chat_id=chat_id), "already_bound")

    async def create(self, name: str, chat_id: int) -> Group:
        await self.check_creation_chat(chat_id)
        require(0 < len(name.strip()) <= 200, "group_name")
        group = Group(name=name.strip(), language=self.user.language, owner_id=self.user.id)
        self.store.add(group)
        await self.store.flush()
        self.store.add(
            Membership(group_id=group.id, user_id=self.user.id, role="admin", status="active")
        )
        self.store.add(ChatBinding(group_id=group.id, chat_id=chat_id))
        await self.store.flush()
        support = Support(self.store, self.user)
        await support.notify(
            f"Создан коллектив: {group.name}\nАвтор: {support.actor}\nЧат: {chat_id}"
        )
        record_activity(self.store, self.user, "group_created", group.id)
        return group

    async def clear_creation(self, chat_id: int) -> None:
        for session in await self.store.find(Confirmation, user_id=self.user.id, chat_id=chat_id):
            if json.loads(session.command).get("kind") == "create_group":
                await self.store.delete(session)

    async def begin_creation(self, chat_id: int, name: str | None = None) -> Confirmation:
        await self.check_creation_chat(chat_id)
        if name is not None:
            require(0 < len(name.strip()) <= 200, "group_name")
        await self.clear_creation(chat_id)
        session = Confirmation(
            user_id=self.user.id,
            chat_id=chat_id,
            command=json.dumps(
                {
                    "kind": "create_group",
                    "stage": "name" if name is None else "review",
                    "name": name.strip() if name is not None else None,
                    "prompt_id": None,
                },
                ensure_ascii=False,
            ),
            expires_at=now() + timedelta(minutes=10),
        )
        self.store.add(session)
        return session

    async def creation_session(self, chat_id: int, identifier: UUID) -> Confirmation:
        sessions = await self.store.find(
            Confirmation, id=identifier, user_id=self.user.id, chat_id=chat_id
        )
        require(bool(sessions), "group_creation_expired")
        session = sessions[0]
        require(
            session.expires_at > now()
            and json.loads(session.command).get("kind") == "create_group",
            "group_creation_expired",
        )
        return session

    async def creation_reply(self, chat_id: int, prompt_id: int) -> Confirmation | None:
        for session in await self.store.find(Confirmation, user_id=self.user.id, chat_id=chat_id):
            data = json.loads(session.command)
            if (
                data.get("kind") == "create_group"
                and data.get("stage") == "name"
                and data.get("prompt_id") == prompt_id
                and session.expires_at > now()
            ):
                return session
        return None

    async def set_default_pause(self, group_id: UUID, value: str) -> Group:
        group = await self.access(group_id, admin=True)
        group.default_pause_seconds = pause_seconds(value)
        return group

    async def set_language(self, group_id: UUID, language: str) -> Group:
        group = await self.access(group_id, admin=True)
        require(language in ("ru", "en"), "input")
        if group.language != language:
            group.language = language
            record_activity(self.store, self.user, "group_language", group_id, language=language)
        return group

    async def setlist_settings(
        self, group_id: UUID, *, style: str | None = None, admins_only: bool | None = None
    ) -> Group:
        group = await self.access(group_id, admin=True)
        if style is not None:
            require(style in ("mono", "article"), "input")
            group.setlist_style = style
        if admins_only is not None:
            group.admins_only_suggestions = admins_only
        record_activity(
            self.store,
            self.user,
            "group_setlist_settings",
            group_id,
            style=group.setlist_style,
            restricted=group.admins_only_suggestions,
        )
        return group

    async def permanent_roles(self, group_id: UUID, user_id: UUID) -> list[str]:
        contacts = await self.store.find(
            StaffContact, group_id=group_id, user_id=user_id, permanent=True
        )
        roles = await self.store.get_many(StaffRole, {contact.role_id for contact in contacts})
        return sorted({role.name for role in roles if role.group_id == group_id}, key=str.casefold)

    async def register(self, group_id: UUID, musical_role: str) -> Membership:
        require(0 < len(musical_role.strip()) <= 200, "musical_role")
        group = await self.store.get(Group, group_id, lock=True)
        require(group.deleted_at is None, "in_trash")
        existing = await self.store.find(Membership, group_id=group_id, user_id=self.user.id)
        if existing:
            if existing[0].status == "left":
                existing[0].status = "pending"
                existing[0].version += 1
            existing[0].musical_role = musical_role.strip()
            await queue_member_board(self.store, group_id)
            return existing[0]
        membership = Membership(
            group_id=group_id, user_id=self.user.id, musical_role=musical_role.strip()
        )
        self.store.add(membership)
        return membership

    async def request_roles(self, group_id: UUID, roles: list[str]) -> Membership:
        group = await self.store.get(Group, group_id, lock=True)
        require(group.deleted_at is None, "in_trash")
        from setlist_bot.application.role_dictionary import RoleDictionary

        require(isinstance(roles, list) and all(isinstance(role, str) for role in roles), "input")
        roles = (await RoleDictionary(self.store).index()).local_names("\n".join(roles))
        existing = await self.store.find(Membership, group_id=group_id, user_id=self.user.id)
        member = (
            existing[0]
            if existing
            else await self.register(
                group_id,
                self.user.profile.get("name")
                or self.user.display_name
                or (f"@{self.user.username}" if self.user.username else "—"),
            )
        )
        if member.invitation and set(member.invitation["roles"]) == set(roles):
            from setlist_bot.application.team import Team
            from setlist_bot.domain.rules import AppError

            try:
                await Team(self.store, self.user).validate(member)
            except AppError:
                pass
            else:
                return await Team(self.store, self.user).respond(member.id, member.version, True)
        if member.requested_roles != roles:
            member.join_outcome = None
            member.invitation = None
            if member.status in ("left", "invited"):
                member.status = "pending"
            member.requested_roles = list(roles)
            member.version += 1
        return member

    async def decide_member(
        self, group_id: UUID, membership_id: UUID, approve: bool, expected: int | None = None
    ) -> None:
        await self.access(group_id, admin=True)
        membership = await self.store.get(Membership, membership_id, lock=True)
        require(membership.group_id == group_id, "not_found")
        joining = membership.status == "pending" and membership.requested_roles is not None
        require(
            membership.status == "pending" or membership.requested_roles is not None, "already_done"
        )
        if membership.requested_roles is not None or expected is not None:
            require(expected == membership.version, "input_expired")
        if approve:
            membership.status = "active"
            membership.invitation = None
            if membership.requested_roles:
                from setlist_bot.application.staffing import Staffing

                service = Staffing(self.store, self.user)
                for name in membership.requested_roles:
                    role = await service.role(group_id, name)
                    await service.set_permanent(group_id, role.id, membership.user_id)
            membership.requested_roles = None
            membership.version += 1
        elif membership.status == "active":
            membership.requested_roles = None
            membership.version += 1
        else:
            membership.requested_roles = None
            membership.status = "invited" if membership.invitation else "left"
            membership.version += 1
        if joining:
            from setlist_bot.application.join_requests import applicant_result, queue_review

            await queue_review(
                self.store, membership, "approved" if approve else "rejected", self.user.id
            )
            await applicant_result(self.store, membership, approve)
        await self.store.flush()
        await queue_member_board(self.store, group_id)

    async def context(self, chat_id: int, private: bool) -> Context:
        matches = await self.store.find(Context, user_id=self.user.id, chat_id=chat_id)
        context = matches[0] if matches else Context(user_id=self.user.id, chat_id=chat_id)
        if not matches:
            self.store.add(context)
        if not private:
            bindings = await self.store.find(ChatBinding, chat_id=chat_id)
            require(bool(bindings), "bind_first")
            if context.group_id != bindings[0].group_id:
                context.group_id = bindings[0].group_id
                context.concert_id = None
                context.observed_version = None
                context.selected_song_id = None
        return context

    async def name(self, group_id: UUID, user_id: UUID | None = None) -> str:
        target = user_id or self.user.id
        rows = await self.store.find(Membership, group_id=group_id, user_id=target)
        user = await self.store.get(User, target)
        return (
            user.profile.get("name")
            or (rows[0].musical_role if rows else "")
            or user.display_name
            or (f"@{user.username}" if user.username else "—")
        )

    async def administrator(self, group_id: UUID, member_id: UUID, grant: bool) -> None:
        # RU: Владелец — отдельное право, оно не передаётся вместе с ролью admin.
        # EN: Ownership is independent of the administrative role and cannot be granted here.
        group = await self.access(group_id, admin=True)
        require(group.owner_id == self.user.id, "owner_only")
        member = await self.store.get(Membership, member_id, lock=True)
        require(member.group_id == group_id and member.status == "active", "not_found")
        require(member.user_id != group.owner_id, "owner_only")
        require(member.role != ("admin" if grant else "member"), "already_done")
        member.role = "admin" if grant else "member"
        record_activity(
            self.store,
            self.user,
            "member_role",
            member.id,
            group_id=str(group_id),
            role=member.role,
        )

    async def set_reminders(self, group_id: UUID, enabled: bool) -> Group:
        group = await self.access(group_id, admin=True)
        if group.reminders_enabled != enabled:
            group.reminders_enabled = enabled
            record_activity(self.store, self.user, "group_reminders", group_id, enabled=enabled)
            await queue_card_refreshes(self.store, group_id)
        return group

    async def transfer_ownership(
        self, group_id: UUID, member_id: UUID, expected_owner: str, confirmation: str
    ) -> Group:
        """Same lifecycle, role and conflict rules for either authenticated transport."""
        group = await self.access(group_id, admin=True)
        require(group.owner_id == self.user.id, "owner_only")
        require(confirmation.strip() == group.name, "confirmation")
        require(expected_owner == str(group.owner_id), "conflict")
        member = await self.store.get(Membership, member_id, lock=True)
        require(member.group_id == group_id and member.status == "active", "forbidden")
        require(member.user_id != group.owner_id, "already_done")
        previous = group.owner_id
        member.role, group.owner_id = "admin", member.user_id
        record_activity(
            self.store,
            self.user,
            "group_owner",
            group_id,
            old_owner=str(previous),
            new_owner=str(member.user_id),
        )
        await queue_card_refreshes(self.store, group_id)
        return group
