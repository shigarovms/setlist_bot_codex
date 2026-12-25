"""Small Telegram adapter; staffing permissions and transitions live in the application."""

import asyncio
import json
import re
from datetime import timedelta
from typing import Any
from uuid import UUID

from setlist_bot.application.staffing import OPEN, Staffing
from setlist_bot.application.user_lookup import known_user
from setlist_bot.domain.concerts import button_date, parse_concert, today
from setlist_bot.domain.entities import (
    BusyPeriod,
    ChatBinding,
    Concert,
    Confirmation,
    GigInvitation,
    GigSlot,
    Group,
    LineupTemplate,
    Membership,
    Outbox,
    StaffContact,
    StaffReplacement,
    StaffRole,
    User,
    now,
)
from setlist_bot.domain.export_settings import workspace_settings
from setlist_bot.domain.rules import AppError, normalize, require
from setlist_bot.domain.staff_input import role_person
from setlist_bot.domain.staff_roles import role_display
from setlist_bot.domain.telegram_identity import fallback_profile, person_caption
from setlist_bot.transport.controller import Controller, Response
from setlist_bot.transport.render import render_setlist
from setlist_bot.transport.response_context import staffing_context


def action(c: Controller, operation: str, **data: Any) -> str:
    row = Confirmation(
        user_id=c.user.id,
        chat_id=c.chat_id,
        expires_at=now() + timedelta(days=1),
        command=json.dumps(
            {
                "kind": "staff_action",
                "operation": operation,
                "owner": str(c.user.id) if c.private else None,
                **data,
            }
        ),
    )
    c.store.add(row)
    return f"sf_go {row.id.hex}"


async def context(c: Controller) -> Any:
    result = await c.groups.context(c.chat_id, c.private)
    require(result.group_id is not None, "select_group")
    return result


@staffing_context
async def prompt(
    c: Controller,
    operation: str,
    *,
    group_id: UUID | None = None,
    event_id: UUID | None = None,
    **extra: Any,
) -> Response:
    if operation == "template":
        operation = "template_name"
    if group_id:
        await c.groups.access(group_id, admin=True)
    row = Confirmation(
        user_id=c.user.id,
        chat_id=c.chat_id,
        expires_at=now() + timedelta(minutes=10),
        command=json.dumps(
            {
                "kind": "staff_input",
                "operation": operation,
                "group_id": str(group_id) if group_id else None,
                "event_id": str(event_id) if event_id else None,
                **extra,
            }
        ),
    )
    c.store.add(row)
    return Response(
        c.t("staff_" + operation + "_prompt", name=extra.get("name", "")),
        force_reply=True,
        workflow_id=row.id,
    )


@staffing_context
async def input_reply(c: Controller, row: Confirmation, value: str) -> Response:
    try:
        return await _input_reply(c, row, value)
    except AppError as exc:
        if exc.code != "admin_user_unknown":
            raise
        data = json.loads(row.command)
        group = await c.groups.access(UUID(data["group_id"]), admin=True)
        # RU: Сохраняем исходный ввод для повтора после /start исполнителя.
        # EN: Keep the workflow and input; a failed lookup must not partially save roles.
        response = Response(
            c.t("staff_unknown_person"),
            [
                (
                    c.t("staff_retry"),
                    action(
                        c,
                        "retry_input",
                        input_id=str(row.id),
                        value=value,
                        group_id=str(group.id),
                        owner=str(c.user.id),
                    ),
                ),
            ],
        )
        response.deliveries.append(
            (
                c.chat_id,
                Response(
                    c.t(
                        "staff_forward_invite",
                        name=group.name,
                        link=f"https://t.me/{c.bot_username}",
                    )
                ),
            )
        )
        return response


async def _input_reply(c: Controller, row: Confirmation, value: str) -> Response:
    data = json.loads(row.command)
    require(
        row.user_id == c.user.id and row.chat_id == c.chat_id and row.expires_at > now(),
        "input_expired",
    )
    service = Staffing(c.store, c.user)
    person: User | None
    group_id = UUID(data["group_id"]) if data.get("group_id") else None
    operation = data["operation"]
    if operation == "busy":
        require(c.private, "private_only")
        response = await busy_input(c, value)
    else:
        assert group_id is not None
        await c.groups.access(group_id, admin=True)
        if not c.private:
            require(
                bool(await c.store.find(ChatBinding, group_id=group_id, chat_id=c.chat_id)),
                "input_expired",
            )
        from setlist_bot.transport.permanent_team import input_value
        from setlist_bot.transport.staffing_lineups import lineup_input
        from setlist_bot.transport.staffing_preparation import preparation_input

        special = await input_value(c, data, value)
        if special is None:
            special = await preparation_input(c, data, value)
        if special is None:
            special = await lineup_input(c, data, value)
        if special is not None:
            response = special
        elif operation == "template_name":
            require(
                0 < len(value.strip()) <= 100 and not any(ord(ch) < 32 for ch in value), "input"
            )
            require(
                not await c.store.find(
                    LineupTemplate, group_id=group_id, name_key=normalize(value)
                ),
                "input",
            )
            response = await prompt(
                c,
                "template_members",
                group_id=group_id,
                **{
                    k: v
                    for k, v in data.items()
                    if k not in ("kind", "operation", "group_id", "event_id", "message_ids")
                },
                name=value.strip(),
            )
        elif operation == "role":
            role = await service.role(group_id, value)
            if data.get("event_id"):
                await service.add_slot(UUID(data["event_id"]), role.id)
                response = await lineup_view(c, UUID(data["event_id"]))
            else:
                response = await team_view(c, group_id)
        elif operation == "contact":
            role_name, reference = role_person(value, required=True)
            person = await known_user(c.store, reference)
            role = await service.role(group_id, role_name)
            await service.contact(group_id, role.id, person.id)
            response = await contacts_view(c, group_id)
        else:
            require(operation in ("template", "template_members"), "input")
            lines = [s.strip() for s in value.strip().splitlines() if s.strip()]
            if operation == "template_members":
                lines.insert(0, data["name"])
            elif data.get("main"):
                lines.insert(0, c.t("staff_main_name"))
            require(2 <= len(lines) <= 41, "input")
            parsed = [role_person(line) for line in lines[1:]]
            resolved = [
                (name, await known_user(c.store, ref) if ref else None) for name, ref in parsed
            ]
            require(
                not await c.store.find(
                    LineupTemplate, group_id=group_id, name_key=normalize(lines[0])
                ),
                "input",
            )
            slots = []
            for name, person in resolved:
                role = await service.role(group_id, name)
                slots.append(
                    {"role_id": str(role.id), "user_id": str(person.id) if person else None}
                )
            await service.template(group_id, lines[0], slots)
            response = await team_view(c, group_id)
    await c.store.delete(row)
    if data.get("resume_creation") and operation != "template_name":
        from setlist_bot.transport.staffing_creation import prepare

        assert group_id is not None
        return await prepare(c, group_id, data["resume_creation"])
    return response


async def team_view(c: Controller, group_id: UUID) -> Response:
    group = await c.groups.access(group_id, admin=True)
    return Response(
        group.name + "\n\n" + c.t("staff_team"),
        [
            (c.t("permanent_title"), action(c, "permanent", group_id=str(group_id))),
            (c.t("staff_contacts"), action(c, "contacts", group_id=str(group_id))),
            (c.t("staff_templates"), action(c, "templates", group_id=str(group_id))),
            (
                c.t("menu_back"),
                f"use_group {group_id}"
                if c.private
                else action(c, "band_menu", group_id=str(group_id)),
            ),
        ],
    )


async def contacts_view(c: Controller, group_id: UUID, page: int = 0) -> Response:
    group = await c.groups.access(group_id, admin=True)
    rows = [r for r in await c.store.find(StaffContact, group_id=group_id) if not r.permanent]
    require(page >= 0, "input")
    rows.sort(key=lambda r: (r.role_id, r.user_id))
    buttons = []
    for contact in rows[page * 15 : (page + 1) * 15]:
        person = await c.store.get(User, contact.user_id)
        role = await c.store.get(StaffRole, contact.role_id)
        label = (
            "staff_hidden_label"
            if contact.preference == "hidden"
            else "staff_preferred"
            if contact.preference == "preferred"
            else "staff_normal"
        )
        caption = person_caption(person, registered=True, fallback="—")
        buttons.append(
            (
                f"{role_display(role.name, c.language)} · {caption} · {c.t(label)}",
                action(c, "contact", contact_id=str(contact.id)),
            )
        )
        if profile := fallback_profile(person):
            buttons.append((str(person.telegram_id), profile))
    if page:
        buttons.append(("◀", action(c, "contacts", group_id=str(group_id), page=page - 1)))
    if (page + 1) * 15 < len(rows):
        buttons.append(("▶", action(c, "contacts", group_id=str(group_id), page=page + 1)))
    buttons += [
        (c.t("staff_add_contact"), action(c, "prompt", field="contact", group_id=str(group_id))),
        (c.t("menu_back"), action(c, "team", group_id=str(group_id))),
    ]
    return Response(group.name + "\n\n" + c.t("staff_contacts"), buttons)


async def lineup_view(c: Controller, event_id: UUID, page: int = 0) -> Response:
    from setlist_bot.transport.staffing_lineups import event_lineup

    return await event_lineup(c, event_id, page)


async def invitation_view(
    c: Controller, identifier: UUID, *, admin_notice: bool = False
) -> Response:
    require(c.private, "private_only")
    row = await c.store.get(GigInvitation, identifier)
    event = await c.store.get(Concert, row.concert_id)
    group = await c.store.get(Group, row.group_id)
    service = Staffing(c.store, c.user)
    require(service.valid(row, event, group), "input_expired")
    own = row.user_id == c.user.id
    if not own:
        await service.event(event.id)
    admin = bool(
        await c.store.find(
            Membership, group_id=group.id, user_id=c.user.id, role="admin", status="active"
        )
    )
    require(not admin_notice or admin, "forbidden")
    replacing = (
        row.replacement_id is not None
        and (await c.store.get(StaffReplacement, row.replacement_id)).status == "pending"
    )
    role = await c.store.get(StaffRole, (await c.store.get(GigSlot, row.slot_id)).role_id)
    person = await c.store.get(User, row.user_id)
    status_key = (
        "staff_conditional_status" if row.status == "conditional" else "staff_" + row.status
    )
    if admin and not own and row.status in ("pending", "reconfirm"):
        if row.notified_at is None:
            deliveries = await c.store.find(
                Outbox, support_kind="staffing", concert_id=event.id, chat_id=person.telegram_id
            )
            current = [
                item
                for item in deliveries
                if item.payload.get("invite_id") == str(row.id)
                and item.payload.get("kind") in ("invitation", "date_changed")
            ]
            if current:
                status_key = (
                    "staff_delivery_wait"
                    if any(not item.sent for item in current)
                    else "staff_delivery_unsent"
                )
    role_name = role_display(role.name, c.language)
    text = (
        f"{group.name} · {button_date(event.date)}\n{event.title} · {event.city}\n"
        f"{role_name} · {person_caption(person, registered=True, fallback='—')}\n{c.t(status_key)}"
    )
    if event.extra_info:
        text += "\n\n" + event.extra_info
    buttons = []
    if own and not admin_notice:
        if row.status == "accepted":
            buttons.append(
                (
                    c.t("staff_decline"),
                    action(
                        c, "respond", invitation_id=str(row.id), version=row.version, answer="no"
                    ),
                )
            )
        if row.status in ("pending", "reconfirm", "conditional"):
            for label, answer in (
                ("staff_confirm", "yes"),
                ("staff_decline", "no"),
                ("staff_conditional", "conditional"),
            ):
                if replacing and answer == "conditional":
                    continue
                buttons.append(
                    (
                        c.t(label),
                        action(
                            c,
                            "respond",
                            invitation_id=str(row.id),
                            version=row.version,
                            answer=answer,
                        ),
                    )
                )
        if row.status == "confirmed":
            buttons += [
                (c.t("staff_request"), action(c, "request", source_id=str(row.id))),
                (c.t("staff_guest_list"), f"sf_guest {row.id.hex}"),
            ]
            for request in await c.store.find(StaffReplacement, source_id=row.id, status="pending"):
                buttons.append(
                    (
                        c.t("staff_cancel_request"),
                        action(
                            c,
                            "cancel_request",
                            replacement_id=str(request.id),
                            version=request.version,
                        ),
                    )
                )
        if row.status == "conditional":
            text += "\n\n" + c.t("staff_waiting")
            for source in await c.store.find(
                GigInvitation, user_id=c.user.id, date=row.date, status="confirmed"
            ):
                if source.concert_id != row.concert_id:
                    buttons.append(
                        (
                            c.t("staff_request") + f" · {button_date(source.date)}",
                            action(c, "request", source_id=str(source.id), target_id=str(row.id)),
                        )
                    )
        buttons.append((c.t("menu_back"), "my_gigs"))
    if admin and not admin_notice:
        if row.status in OPEN | {"confirmed"}:
            buttons.append(
                (
                    c.t("staff_cancel_invite"),
                    action(c, "cancel_preview", invitation_id=str(row.id), version=row.version),
                )
            )
        if row.status == "pending":
            buttons.append(
                (
                    c.t("staff_retry"),
                    action(c, "retry", invitation_id=str(row.id), version=row.version),
                )
            )
        if row.status == "accepted" and row.replacement_id:
            buttons.append(
                (
                    c.t("staff_approve_swap"),
                    action(c, "swap", invitation_id=str(row.id), version=row.version),
                )
            )
        if event.date < today() and row.status == "confirmed" and not row.worked:
            buttons.append(
                (
                    c.t("staff_worked"),
                    action(c, "worked", invitation_id=str(row.id), version=row.version),
                )
            )
        for request in await c.store.find(StaffReplacement, source_id=row.id, status="pending"):
            buttons.append(
                (
                    c.t("staff_find"),
                    action(
                        c, "candidates", slot_id=str(row.slot_id), replacement_id=str(request.id)
                    ),
                )
            )
            buttons.append(
                (
                    c.t("staff_cancel_request"),
                    action(
                        c, "cancel_request", replacement_id=str(request.id), version=request.version
                    ),
                )
            )
        buttons.append((c.t("staff_open_lineup"), f"sf_lineup {event.id.hex}"))
    replacement_id = row.replacement_id
    if admin_notice:
        # RU: В служебных уведомлениях нет личных кнопок участника и экспорта.
        # EN: Keep notification actions contextual, even when actor and invitee coincide.
        buttons = [(c.t("staff_open_lineup"), f"sf_lineup {event.id.hex}")]
        for request in await c.store.find(StaffReplacement, source_id=row.id, status="pending"):
            replacement_id = request.id
            if request.candidate_ref:
                text += "\n" + c.t("staff_proposed_candidate", name=f"@{request.candidate_ref}")
            buttons.insert(
                0,
                (
                    c.t("staff_find"),
                    action(
                        c, "candidates", slot_id=str(row.slot_id), replacement_id=str(request.id)
                    ),
                ),
            )
        if row.status == "accepted" and row.replacement_id:
            buttons.insert(
                0,
                (
                    c.t("staff_approve_swap"),
                    action(c, "swap", invitation_id=str(row.id), version=row.version),
                ),
            )
    if not admin_notice and (profile := fallback_profile(person)):
        buttons.append((str(person.telegram_id), profile))
    response = Response(text, buttons)
    if admin_notice and c.private and c.miniapp_public_base_url:
        key = "miniapp_admin_roster"
        focus = f"replacement-{replacement_id}" if replacement_id else f"role-{row.slot_id}"
        label = "staff_swap_in_app" if replacement_id else "staff_roster_in_app"
        response.buttons.append((c.t(label), key))
        response.web_apps[key] = (
            c.miniapp_public_base_url.rstrip("/")
            + f"/miniapp/?workspace=1&band={group.id}&view=lineup&performance={event.id}"
            f"&focus={focus}&focus_slot={row.slot_id}"
        )
    if (
        own
        and not admin_notice
        and c.private
        and c.miniapp_public_base_url
        and row.status in OPEN | {"confirmed"}
    ):
        key = "miniapp_gig"
        response.buttons.append((c.t("staff_open_in_app"), key))
        response.web_apps[key] = (
            c.miniapp_public_base_url.rstrip("/")
            + f"/miniapp/?workspace=1&view=my-gigs&invitation={row.id}"
        )
    return response


async def busy_input(c: Controller, value: str) -> Response:
    require(c.private, "private_only")
    parts = re.split(r"\s+[—–-]\s+", value.strip())
    require(1 <= len(parts) <= 2, "input")
    dates = []
    for part in parts:
        when, suffix = parse_concert(part)
        require(not suffix, "concert_input")
        dates.append(when)
    await Staffing(c.store, c.user).busy(dates[0], dates[-1])
    return await busy_view(c)


async def busy_view(c: Controller) -> Response:
    rows = sorted(await c.store.find(BusyPeriod, user_id=c.user.id), key=lambda r: r.starts_on)
    return Response(
        c.t("staff_busy_menu")
        + "\n\n"
        + "\n".join(f"{button_date(r.starts_on)} — {button_date(r.ends_on)}" for r in rows[-40:]),
        [(c.t("staff_busy_add"), action(c, "prompt", field="busy"))]
        + [
            (
                c.t("staff_busy_remove") + f" · {button_date(r.starts_on)}",
                action(c, "unbusy", period_id=str(r.id)),
            )
            for r in rows[-40:]
        ]
        + [(c.t("menu_back"), "my_gigs")],
    )


@staffing_context
async def handle(c: Controller, command: str, args: str) -> Response:
    row: Any
    rows: list[Any]
    service = Staffing(c.store, c.user)
    if (
        command in ("my_gigs", "busy", "sf_view", "sf_guest", "sf_pdf", "sf_pdf_m", "sf_pdf_l")
        and not c.private
    ):
        return Response(
            c.t("staff_private"),
            [
                (
                    c.t("staff_my"),
                    f"https://t.me/{c.bot_username}?start="
                    + ("gig_" + UUID(args).hex if command.startswith("sf_") else "my_gigs"),
                )
            ],
        )
    if command == "sf_team":
        if not c.private:
            require(
                bool(await c.store.find(ChatBinding, group_id=UUID(args), chat_id=c.chat_id)),
                "forbidden",
            )
        return await team_view(c, UUID(args))
    if command == "team":
        return await team_view(c, (await context(c)).group_id)
    if command in ("lineup", "sf_lineup"):
        fields = args.split()
        identifier = UUID(fields[0]) if fields else (await context(c)).concert_id
        require(identifier is not None, "select_concert")
        if not c.private:
            event = await c.store.get(Concert, identifier)
            require(
                bool(await c.store.find(ChatBinding, group_id=event.group_id, chat_id=c.chat_id)),
                "forbidden",
            )
        return await lineup_view(c, identifier, int(fields[1]) if len(fields) > 1 else 0)
    if command == "sf_view":
        return await invitation_view(c, UUID(args))
    if command == "busy":
        return await prompt(c, "busy") if not args else await busy_input(c, args)
    if command == "my_gigs" and not args:
        buttons = [
            (c.t("staff_invitations"), "my_gigs invitations"),
            (c.t("staff_assignments"), "my_gigs confirmed"),
        ]
        memberships = await c.store.find(
            Membership, user_id=c.user.id, role="admin", status="active"
        )
        if any(
            g.deleted_at is None
            for g in await c.store.get_many(Group, {m.group_id for m in memberships})
        ):
            buttons.append((c.t("staff_admin_events"), "all_my_concerts admin"))
        buttons.append((c.t("staff_busy_menu"), action(c, "busy")))
        if c.calendar_public_base_url:
            buttons.append((c.t("calendar_entry"), "calendar"))
        return Response(c.t("staff_my"), buttons)
    if command == "my_gigs":
        fields = args.split()
        # Numeric callbacks from old keyboards open the invitations page.
        scope = fields.pop(0) if not fields[0].isdigit() else "invitations"
        require(scope in ("invitations", "confirmed", "history") and len(fields) <= 1, "input")
        page = int(fields[0]) if fields else 0
        require(page >= 0, "input")
        rows = await c.store.find(GigInvitation, user_id=c.user.id)
        events = {e.id: e for e in await c.store.get_many(Concert, {r.concert_id for r in rows})}
        groups = {g.id: g for g in await c.store.get_many(Group, {r.group_id for r in rows})}
        active_ids = {
            r.id
            for r in rows
            if r.status in OPEN | {"confirmed"}
            and service.valid(r, events.get(r.concert_id), groups.get(r.group_id))
        }
        if scope == "history":
            rows = [r for r in rows if r.id not in active_ids]
        else:
            rows = [
                r
                for r in rows
                if r.id in active_ids and (r.status == "confirmed") == (scope == "confirmed")
            ]
        rows.sort(
            key=lambda r: (
                r.date < today(),
                r.date if r.date >= today() else -r.date.toordinal(),
                r.id,
            )
        )
        statuses = [
            c.t(
                "staff_history_inactive"
                if r.status in OPEN and r.id not in active_ids
                else "staff_conditional_status"
                if r.status == "conditional"
                else "staff_" + r.status
            )
            for r in rows[page * 15 : (page + 1) * 15]
        ]
        shown = rows[page * 15 : (page + 1) * 15]
        buttons = []
        if scope == "history":
            history_slots = {
                slot.id: slot
                for slot in await c.store.get_many(GigSlot, {row.slot_id for row in shown})
            }
            history_roles = {
                role.id: role_display(role.name, c.language)
                for role in await c.store.get_many(
                    StaffRole, {slot.role_id for slot in history_slots.values()}
                )
            }
            lines = [
                " · ".join(
                    part
                    for part in (
                        button_date(r.date),
                        groups[r.group_id].name,
                        history_roles.get(history_slots[r.slot_id].role_id)
                        if r.slot_id in history_slots
                        else None,
                        status,
                    )
                    if part
                )
                for r, status in zip(shown, statuses, strict=True)
            ]
        else:
            lines = []
            buttons = [
                (
                    f"{button_date(r.date)} · {groups[r.group_id].name} · {status}",
                    f"sf_view {r.id.hex}",
                )
                for r, status in zip(shown, statuses, strict=True)
            ]
        prefix = f"my_gigs {scope}"
        if page:
            buttons.append(("◀", f"{prefix} {page - 1}"))
        if (page + 1) * 15 < len(rows):
            buttons.append(("▶", f"{prefix} {page + 1}"))
        if scope == "invitations":
            buttons.append((c.t("staff_invitation_history"), "my_gigs history"))
        buttons.append((c.t("menu_back"), "my_gigs"))
        title = c.t(
            {
                "invitations": "staff_invitations",
                "confirmed": "staff_assignments",
                "history": "staff_invitation_history",
            }[scope]
        )
        return Response(
            "\n".join([title, *(lines or ([c.t("staff_schedule_empty")] if not shown else []))]),
            buttons,
        )
    if command in ("sf_guest", "sf_pdf", "sf_pdf_m", "sf_pdf_l"):
        row = await c.store.get(GigInvitation, UUID(args))
        event, group = (
            await c.store.get(Concert, row.concert_id),
            await c.store.get(Group, row.group_id),
        )
        require(
            row.user_id == c.user.id
            and row.status == "confirmed"
            and service.valid(row, event, group),
            "forbidden",
        )
        snapshot, version, approved = await service.guest_setlist(row.id)
        if command != "sf_guest":
            require(approved, "export_approved_only")
        text = (
            group.name
            + (f" ({event.performance_type})" if event.performance_type else "")
            + "\n"
            + render_setlist(snapshot, event, c.language, version, approved=approved)
        )
        buttons = [(c.t("menu_back"), f"sf_view {row.id.hex}")]
        if approved:
            buttons.insert(0, (c.t("export_button"), f"sf_pdf {row.id.hex}"))
        response = Response(text, buttons, monospace=True, monospace_body=text)
        if command == "sf_guest":
            return await c._style_setlist(response, snapshot, event, version, approved=approved)
        if command == "sf_pdf":
            return Response(
                c.t("export_choose"),
                [
                    (c.t("export_musicians"), f"sf_pdf_m {row.id.hex}"),
                    (c.t("export_lights"), f"sf_pdf_l {row.id.hex}"),
                    (c.t("menu_back"), f"sf_guest {row.id.hex}"),
                ],
            )
        if command in ("sf_pdf_m", "sf_pdf_l"):
            from setlist_bot.application.exports import Exports
            from setlist_bot.infrastructure.pdf import PdfDocuments

            if command == "sf_pdf_l":
                snapshot = await Exports(c.store, c.user, c.chat_id).lighting_snapshot(
                    group.id, snapshot
                )
            payload = {
                "group_name": group.name,
                "concert_date": event.date.isoformat(),
                "concert_title": event.title,
                "city": event.city,
                "version": version,
                "approved": True,
                "snapshot": snapshot,
                "settings": workspace_settings(c.user.export_settings, group.id),
                "bot_username": c.bot_username,
            }
            response.files = [
                (
                    "setlist.pdf",
                    await asyncio.to_thread(
                        PdfDocuments().render,
                        payload,
                        "lights" if command == "sf_pdf_l" else "musicians",
                        c.language,
                        c.language == "en",
                    ),
                )
            ]
        return response
    require(command == "sf_go", "input")
    session = await c.store.get(Confirmation, UUID(args))
    data = json.loads(session.command)
    require(
        session.chat_id == c.chat_id
        and session.expires_at > now()
        and data.get("kind") == "staff_action"
        and (data.get("owner") is None or data["owner"] == str(c.user.id)),
        "input_expired",
    )
    op = data["operation"]
    if not c.private:
        require(op not in ("respond", "request", "busy", "unbusy"), "private_only")
        # All public mutations are anchored to the originating band's chat.
        group_id = data.get("group_id")
        if data.get("slot_id"):
            group_id = str((await c.store.get(GigSlot, UUID(data["slot_id"]))).group_id)
        if data.get("invitation_id"):
            group_id = str((await c.store.get(GigInvitation, UUID(data["invitation_id"]))).group_id)
        if data.get("replacement_id"):
            group_id = str(
                (await c.store.get(StaffReplacement, UUID(data["replacement_id"]))).group_id
            )
        require(
            group_id is not None
            and bool(await c.store.find(ChatBinding, group_id=UUID(group_id), chat_id=c.chat_id)),
            "forbidden",
        )
    from setlist_bot.transport.permanent_team import handle as permanent_action
    from setlist_bot.transport.staffing_lineups import lineup_action
    from setlist_bot.transport.staffing_preparation import preparation_action

    special = await permanent_action(c, op, data)
    if special is None:
        special = await preparation_action(c, op, data)
    if special is None:
        special = await lineup_action(c, op, data)
    if special is not None:
        return special
    if op == "creation_page":
        from setlist_bot.transport.staffing_creation import choices

        return await choices(c, UUID(data["group_id"]), data["payload"], int(data["page"]))
    if op == "creation_lineup":
        from setlist_bot.transport.staffing_creation import choose

        response = await choose(c, data)
        await c.store.delete(session)
        return response
    if op == "retry_input":
        original = await c.store.get(Confirmation, UUID(data["input_id"]))
        return await input_reply(c, original, data["value"])
    if op == "prompt":
        return await prompt(
            c,
            data["field"],
            group_id=UUID(data["group_id"]) if data.get("group_id") else None,
            event_id=UUID(data["event_id"]) if data.get("event_id") else None,
            **{
                k: v
                for k, v in data.items()
                if k not in ("kind", "operation", "owner", "field", "group_id", "event_id")
            },
        )
    if op == "band_menu":
        group = await c.groups.access(UUID(data["group_id"]), admin=True)
        return Response(
            c.t("selected", name=group.name),
            [
                (c.t("group_events", name=group.name), "concerts"),
                (c.t("group_repertoire", name=group.name), f"group_catalog {group.id.hex}"),
                (c.t("staff_group_lineups", name=group.name), f"sf_team {group.id.hex}"),
            ],
        )
    if op == "team":
        return await team_view(c, UUID(data["group_id"]))
    if op == "roster":
        slot = await c.store.get(GigSlot, UUID(data["slot_id"]))
        event = await service.event(slot.concert_id)
        group = await c.store.get(Group, event.group_id)
        invites = sorted(
            (
                row
                for row in await c.store.find(GigInvitation, slot_id=slot.id)
                if row.status in OPEN | {"confirmed"} and service.valid(row, event, group)
            ),
            key=lambda row: (row.created_at, row.id),
        )
        page = data.get("page", 0)
        require(page >= 0, "input")
        buttons = []
        for row in invites[page * 15 : (page + 1) * 15]:
            person = await c.store.get(User, row.user_id)
            status = (
                "staff_conditional_status" if row.status == "conditional" else "staff_" + row.status
            )
            buttons.append(
                (
                    (person_caption(person, registered=True, fallback="—"))[:64]
                    + " · "
                    + c.t(status),
                    f"sf_view {row.id.hex}",
                )
            )
            if profile := fallback_profile(person):
                buttons.append((str(person.telegram_id), profile))
        for delta, symbol in ((-1, "◀"), (1, "▶")):
            if page + delta >= 0 and (delta < 0 or (page + 1) * 15 < len(invites)):
                buttons.append(
                    (symbol, action(c, "roster", slot_id=str(slot.id), page=page + delta))
                )
        buttons.append((c.t("menu_back"), f"sf_lineup {event.id.hex}"))
        return Response(c.t("staff_all_invites"), buttons)
    if op in ("defaults_preview", "defaults_send"):
        if op == "defaults_send":
            if data.get("preview_id"):
                # RU: Не отправляем по старой кнопке после возврата к редактированию.
                # EN: Lock the complete person set before validating the tenant-bound session.
                targets = await c.store.find(GigSlot, concert_id=UUID(data["event_id"]))
                await c.store.lock_people(
                    {
                        slot.preferred_user_id
                        for slot in targets
                        if str(slot.id) in data["versions"] and slot.preferred_user_id
                    }
                )
                from setlist_bot.transport.staffing_preparation import load as load_preparation

                _, preparation, _ = await load_preparation(c, data)
                require(preparation["stage"] == "review", "input_expired")
            queued = await service.invite_defaults(
                UUID(data["event_id"]), data["versions"], force=data.get("force", False)
            )
            response = await lineup_view(c, UUID(data["event_id"]))
            if queued:
                response.text = c.t("staff_invites_queued", count=queued) + "\n\n" + response.text
            return response
        event = await service.event(UUID(data["event_id"]))
        slots = await c.store.find(GigSlot, concert_id=event.id)
        group = await c.store.get(Group, event.group_id)
        active_invites = [
            row
            for row in await c.store.find(GigInvitation, concert_id=event.id)
            if row.status in OPEN | {"confirmed"} and service.valid(row, event, group)
        ]
        filled = {row.slot_id for row in active_invites if row.status == "confirmed"}
        waiting = {(row.slot_id, row.user_id) for row in active_invites}
        targets = [
            slot
            for slot in slots
            if not slot.removed
            and slot.required
            and slot.preferred_user_id
            and slot.id not in filled
            and (slot.id, slot.preferred_user_id) not in waiting
        ]
        people = {
            p.id: p
            for p in await c.store.get_many(
                User, {s.preferred_user_id for s in targets if s.preferred_user_id}
            )
        }
        roles = {r.id: r for r in await c.store.get_many(StaffRole, {s.role_id for s in targets})}
        conflicts = await c.store.staffing_conflicts(set(people), event.date, event.id)
        versions, lines, busy_any = {}, [], False
        for slot in targets:
            assert slot.preferred_user_id is not None
            person = people[slot.preferred_user_id]
            busy, tentative = conflicts[person.id]
            busy_any |= busy > 0
            role = role_display(roles[slot.role_id].name, c.language)
            caption = person_caption(person, registered=True, fallback="—")
            lines.append(
                f"{role[:32]} · {caption[:24]} · "
                + c.t(
                    "staff_conflicts"
                    if busy
                    else "staff_tentative"
                    if tentative
                    else "staff_unknown"
                )
            )
            versions[str(slot.id)] = slot.version
        require(bool(versions), "staff_filled")
        count = len(set(people) - {c.user.id})
        if count:
            label = "staff_invite_count_force" if busy_any else "staff_invite_count"
        else:
            label = "staff_force_yes" if busy_any else "staff_self_confirm"
        return Response(
            "\n".join(lines),
            [
                (
                    c.t(label, count=count),
                    action(
                        c,
                        "defaults_send",
                        event_id=str(event.id),
                        group_id=str(event.group_id),
                        versions=versions,
                        **{k: data[k] for k in ("preview_id", "preview_version") if k in data},
                        force=busy_any,
                    ),
                ),
                (c.t("cancel_button"), data.get("back") or f"sf_lineup {event.id.hex}"),
            ],
        )
    if op == "permissions":
        group_id = UUID(data["group_id"])
        await c.groups.access(group_id, admin=True)
        if c.private:
            current = await c.groups.context(c.chat_id, True)
            current.group_id, current.concert_id, current.observed_version = group_id, None, None
        return await c.execute("members")
    if op in ("contacts", "contact", "preference"):
        if op == "contacts":
            return await contacts_view(c, UUID(data["group_id"]), data.get("page", 0))
        row = await c.store.get(StaffContact, UUID(data["contact_id"]))
        await c.groups.access(row.group_id, admin=True)
        if op == "preference":
            await service.contact(row.group_id, row.role_id, row.user_id, data["value"])
            return await contacts_view(c, row.group_id)
        person = await c.store.get(User, row.user_id)
        from setlist_bot.transport.profiles import summary

        profile = "\n\n" + summary(c, person.profile) if person.profile else ""
        return Response(
            (person_caption(person, registered=True, fallback="—"))
            + "\n"
            + c.t("staff_experience", count=row.worked_count)
            + profile,
            [
                (
                    c.t(label),
                    action(
                        c,
                        "preference",
                        contact_id=str(row.id),
                        group_id=str(row.group_id),
                        value=value,
                    ),
                )
                for label, value in (
                    ("staff_preferred", "preferred"),
                    ("staff_normal", "normal"),
                    ("staff_hidden_label", "hidden"),
                )
            ],
        )
    if op == "needed":
        if not data["value"] and not data.get("confirmed"):
            slot = await c.store.get(GigSlot, UUID(data["slot_id"]))
            await service.event(slot.concert_id)
            active = [
                r
                for r in await c.store.find(GigInvitation, slot_id=slot.id)
                if r.status in OPEN | {"confirmed"}
            ]
            if active:
                return Response(
                    c.t("staff_cancel_check"),
                    [
                        (
                            c.t("confirm_button"),
                            action(
                                c,
                                "needed",
                                slot_id=str(slot.id),
                                version=data["version"],
                                value=False,
                                confirmed=True,
                            ),
                        ),
                        (c.t("cancel_button"), f"sf_lineup {slot.concert_id.hex}"),
                    ],
                )
        slot = await service.needed(UUID(data["slot_id"]), data["version"], data["value"])
        return await lineup_view(c, slot.concert_id)
    if op in ("candidates", "invite"):
        slot = await c.store.get(GigSlot, UUID(data["slot_id"]))
        if op == "invite":
            try:
                row = await service.invite(
                    slot.id,
                    UUID(data["user_id"]),
                    data["version"],
                    force=data.get("force", False),
                    replacement_id=UUID(data["replacement_id"])
                    if data.get("replacement_id")
                    else None,
                )
            except AppError as error:
                if error.code != "staff_busy":
                    raise
                return Response(
                    c.t("staff_busy"),
                    [
                        (
                            c.t("staff_force_invite"),
                            action(
                                c,
                                "invite",
                                **{
                                    k: v
                                    for k, v in data.items()
                                    if k not in ("kind", "operation", "owner", "force")
                                },
                                force=True,
                            ),
                        ),
                        (c.t("cancel_button"), f"sf_lineup {slot.concert_id.hex}"),
                    ],
                )
            return await lineup_view(c, row.concert_id)
        rows = await service.candidates(slot.id)
        page = data.get("page", 0)
        require(page >= 0, "input")
        buttons = []
        for _contact, person, busy, tentative in rows[page * 15 : (page + 1) * 15]:
            label = c.t(
                "staff_conflicts" if busy else "staff_tentative" if tentative else "staff_unknown"
            )
            buttons.append(
                (
                    f"{person_caption(person, registered=True, fallback='—')} · {label}",
                    action(
                        c,
                        "invite",
                        slot_id=str(slot.id),
                        user_id=str(person.id),
                        version=slot.version,
                        replacement_id=data.get("replacement_id"),
                    ),
                )
            )
            if profile := fallback_profile(person):
                buttons.append((str(person.telegram_id), profile))
        for delta, symbol in ((-1, "◀"), (1, "▶")):
            if page + delta >= 0 and (delta < 0 or (page + 1) * 15 < len(rows)):
                buttons.append(
                    (
                        symbol,
                        action(
                            c,
                            "candidates",
                            slot_id=str(slot.id),
                            page=page + delta,
                            replacement_id=data.get("replacement_id"),
                        ),
                    )
                )
        buttons += [
            (
                c.t("staff_add_contact"),
                action(
                    c,
                    "prompt",
                    field="invite_person",
                    group_id=str(slot.group_id),
                    slot_id=str(slot.id),
                    version=slot.version,
                    replacement_id=data.get("replacement_id"),
                ),
            ),
            (c.t("menu_back"), f"sf_lineup {slot.concert_id.hex}"),
        ]
        return Response(c.t("staff_candidates"), buttons)
    if op == "respond":
        try:
            row = await service.respond(
                UUID(data["invitation_id"]),
                data["version"],
                data["answer"],
                force=data.get("force", False),
            )
        except AppError as error:
            if error.code != "staff_busy":
                raise
            return Response(
                c.t("staff_busy"),
                [
                    (
                        c.t("staff_force_yes"),
                        action(
                            c,
                            "respond",
                            **{
                                k: v
                                for k, v in data.items()
                                if k not in ("kind", "operation", "owner", "force")
                            },
                            force=True,
                        ),
                    )
                ],
            )
        return await invitation_view(c, row.id)
    if op == "request":
        row = await service.request_replacement(
            UUID(data["source_id"]), UUID(data["target_id"]) if data.get("target_id") else None
        )
        return Response(
            c.t("staff_waiting"),
            [
                (
                    c.t("staff_cancel_request"),
                    action(c, "cancel_request", replacement_id=str(row.id), version=row.version),
                ),
                (c.t("menu_back"), "my_gigs"),
            ],
        )
    if op == "cancel_request":
        await service.cancel_request(UUID(data["replacement_id"]), data["version"])
        return Response(c.t("ok"), [(c.t("menu_back"), "my_gigs" if c.private else "concerts")])
    if op == "swap":
        row = await service.approve_replacement(UUID(data["invitation_id"]), data["version"])
        return await lineup_view(c, row.concert_id)
    if op == "worked":
        await service.mark_worked(UUID(data["invitation_id"]), data["version"])
        return Response(c.t("ok"))
    if op in ("cancel_preview", "cancel_invite", "retry"):
        row = await c.store.get(GigInvitation, UUID(data["invitation_id"]))
        await service.event(row.concert_id)
        row = await c.store.get(GigInvitation, row.id, lock=True)
        require(row.version == data["version"], "input_expired")
        if op == "cancel_preview":
            return Response(
                c.t("staff_cancel_check"),
                [
                    (
                        c.t("confirm_button"),
                        action(c, "cancel_invite", invitation_id=str(row.id), version=row.version),
                    ),
                    (c.t("cancel_button"), f"sf_lineup {row.concert_id.hex}"),
                ],
            )
        if op == "retry":
            require(
                row.status in ("pending", "reconfirm") and row.expires_at > now(), "input_expired"
            )
            await service.remind(row.id, row.version)
        else:
            await service.cancel_invitation(row.id, row.version)
        return await lineup_view(c, row.concert_id)
    if op in ("busy", "unbusy"):
        require(c.private, "private_only")
        if op == "unbusy":
            await service.unbusy(UUID(data["period_id"]))
        return await busy_view(c)
    raise AppError("input")
