"""Versioned private application actions. Group identity always comes from membership."""

from uuid import UUID

from setlist_bot.domain.entities import Group, Membership, User
from setlist_bot.domain.rules import require
from setlist_bot.transport.controller import Controller, Response
from setlist_bot.transport.miniapp_links import workspace_button


def shortcut(c: Controller, section: str, *ids: UUID) -> list[tuple[str, str]]:
    return workspace_button(c.miniapp_public_base_url, c.bot_username, c.language, section, *ids)


async def outcome(c: Controller, member: Membership, accepted: bool) -> Response:
    group = await c.store.get(Group, member.group_id)
    if not accepted:
        home = shortcut(c, "home")
        return Response(
            c.t("onboarding_declined", name=group.name),
            [(c.t("my_groups"), home[0][1] if home else "groups")],
        )
    roles = await c.groups.permanent_roles(group.id, member.user_id)
    return Response(
        c.t("onboarding_joined", name=group.name, roles=", ".join(roles) or c.t("join_no_roles")),
        shortcut(c, "join", group.id) + shortcut(c, "gigs") or [(c.t("my_groups"), "groups")],
    )


async def review(c: Controller, member: Membership, reject: bool = False) -> Response:
    group = await c.groups.access(member.group_id, admin=True)
    person = await c.store.get(User, member.user_id)
    name = member.musical_role or await c.groups.name(group.id, member.user_id)
    if person.username and name != "@" + person.username:
        name += f" (@{person.username})"
    suffix = f" {member.id.hex} {member.version}"
    body = c.t(
        "onboarding_review",
        name=group.name,
        person=name,
        roles="\n".join("• " + r for r in member.requested_roles or []) or c.t("join_no_roles"),
    )
    if reject:
        return Response(
            body + "\n\n" + c.t("onboarding_reject"),
            [
                (c.t("onboarding_no"), "ja_deny" + suffix),
                (c.t("cancel_button"), "ja_back" + suffix),
            ],
        )
    buttons = [(c.t("onboarding_yes"), "ja_yes" + suffix), (c.t("onboarding_no"), "ja_no" + suffix)]
    for _, url in shortcut(c, "team", group.id):
        buttons.append((c.t("onboarding_team_open"), url))
    return Response(body, buttons)


async def decide(c: Controller, command: str, args: str) -> Response:
    require(c.private and command in {"ja_yes", "ja_no", "ja_back", "ja_deny"}, "forbidden")
    raw, version = args.split()
    member = await c.store.get(Membership, UUID(raw))
    await c.groups.access(member.group_id, admin=True)
    member = await c.store.get(Membership, member.id, lock=True)
    require(member.status == "pending" and member.version == int(version), "input_expired")
    require(
        c.source_message_id is not None
        and member.review_messages.get(str(c.user.id)) == c.source_message_id,
        "input_expired",
    )
    if command in ("ja_no", "ja_back"):
        response = await review(c, member, command == "ja_no")
        response.edit_message_ids = [int(c.source_message_id or 0)]
        return response
    await c.groups.decide_member(member.group_id, member.id, command == "ja_yes", int(version))
    return Response("", callback_notice=c.t("ok"))
