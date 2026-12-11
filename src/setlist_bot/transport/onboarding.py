"""Short Telegram entry points for the workspace."""

import json
from uuid import UUID

from setlist_bot.application.onboarding import entry
from setlist_bot.domain.entities import Confirmation, Group
from setlist_bot.transport.controller import Controller, Response
from setlist_bot.transport.i18n import tr
from setlist_bot.transport.miniapp_links import workspace_button

ROUTES = {
    "groups": "home",
    "my_gigs": "gigs",
    "all_my_concerts": "gigs",
    "busy": "busy",
    "set_no_concert_days": "busy",
    "calendar": "calendar",
    "profile": "profile",
    "language": "profile",
    "export_settings": "profile",
    "concerts": "band",
    "concert": "create",
    **dict.fromkeys(
        (
            "add_new_songs",
            "song",
            "import",
            "edit",
            "copy",
            "alias",
            "edit_bpm",
            "edit_lights",
            "edit_comment",
            "archive",
            "unarchive",
        ),
        "addsongs",
    ),
    **dict.fromkeys(("members", "administrator", "team", "lineup"), "team"),
    **dict.fromkeys(
        (
            "add",
            "move",
            "remove",
            "pause",
            "approve",
            "reopen",
            "publish",
            "history",
            "new_setlist",
            "edit_list",
        ),
        "event",
    ),
}
PERSONAL = {"home", "profile", "gigs", "calendar", "busy", "help"}


async def redirect(c: Controller, section: str, *, message: str = "onboarding_in_app") -> Response:
    identifiers: tuple[UUID, ...] = ()
    if section not in PERSONAL:
        context = await c.groups.context(c.chat_id, c.private)
        if context.group_id is not None:
            identifiers = (context.group_id,)
            if section == "event":
                if context.concert_id is None:
                    section = "band"
                else:
                    identifiers += (context.concert_id,)
        else:
            section = "home"
    return Response(
        c.t(message),
        workspace_button(
            c.miniapp_public_base_url, c.bot_username, c.language, section, *identifiers
        ),
    )


BAND_SHORTCUTS = {
    "tm_list": "team",
    "sf_team": "team",
    "group_catalog": "catalog",
    "group_manage": "join",
    "group_concerts": "join",
}


async def legacy_shortcut(c: Controller, command: str, args: str) -> Response | None:
    """Keep earlier navigation buttons usable without starting the old text menus."""
    if command in ("groups", "members", "team", "profile"):
        return await redirect(c, ROUTES[command])
    section = BAND_SHORTCUTS.get(command)
    if not section or not args:
        return None
    return Response(
        c.t("onboarding_in_app"),
        workspace_button(
            c.miniapp_public_base_url, c.bot_username, c.language, section, UUID(args.split()[0])
        ),
    )


async def setup(c: Controller, *, personal: bool, refresh: bool = False) -> Response:
    ticket = await entry(
        c.store, c.user, c.chat_id, c.chat_title, personal=personal, owner=c.chat_owner_id
    )
    if not personal and not refresh and json.loads(ticket.command).get("prompt_id"):
        return Response("", deferred=True)
    return Response(
        c.t("onboarding_group_welcome"),
        workspace_button(c.miniapp_public_base_url, c.bot_username, c.language, "setup", ticket.id),
        group_creation_id=ticket.id,
    )


async def join(c: Controller, group: Group) -> Response:
    ticket = await entry(c.store, c.user, c.chat_id, group.name, group_id=group.id, personal=True)
    return Response(
        c.t("onboarding_join_link", name=group.name),
        workspace_button(
            c.miniapp_public_base_url, c.bot_username, c.language, "joinchat", ticket.id
        ),
    )


def band_card(group: Group, base_url: str, username: str, *, created: bool = False) -> Response:
    return Response(
        tr(
            group.language,
            "onboarding_created" if created else "onboarding_connected",
            name=group.name,
        ),
        workspace_button(base_url, username, group.language, "join", group.id),
    )


def owner_review(c: Controller, request: Confirmation, name: str, owner: str = "") -> Response:
    roles = json.loads(request.command).get("roles", "")
    return Response(
        c.t(
            "onboarding_owner_review",
            name=name,
            initiator=c.user.display_name or c.user.username or "—",
        )
        + ("\n\n" + c.t("onboarding_roles", roles=", ".join(roles.splitlines())) if roles else "")
        + "\n\n"
        + (owner + ", " if owner else "")
        + c.t("onboarding_confirm"),
        [
            (c.t("onboarding_confirm_yes"), f"group_create_yes {request.id.hex}"),
            (c.t("onboarding_confirm_no"), f"group_create_cancel {request.id.hex}"),
        ],
    )
