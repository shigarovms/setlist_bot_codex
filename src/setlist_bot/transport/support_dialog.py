"""Private FAQ and support workflow with an explicit send step."""

import json
from datetime import timedelta
from uuid import UUID

from setlist_bot.application.chat_cleanup import message_ids
from setlist_bot.application.help_search import articles, search
from setlist_bot.application.support import Support, workspace_support_text
from setlist_bot.domain.entities import Confirmation, SupportSettings, now
from setlist_bot.domain.rules import require
from setlist_bot.transport.controller import Controller, Response


async def open_menu(c: Controller) -> Response:
    return Response(
        c.t("faq_menu"),
        [(c.t("faq_ask"), "faq_ask"), (c.t("faq_contact"), "faq_contact")],
        delete_message_ids=await clear(c),
    )


async def clear(c: Controller) -> list[int]:
    deleted: list[int] = []
    for row in await c.store.find(Confirmation, user_id=c.user.id, chat_id=c.chat_id):
        data = json.loads(row.command)
        if data.get("kind") != "support":
            continue
        deleted.extend(message_ids(data))
        await c.store.delete(row)
    return deleted


def session(c: Controller, step: str, **fields: str) -> Confirmation:
    row = Confirmation(
        user_id=c.user.id,
        chat_id=c.chat_id,
        command=json.dumps({"kind": "support", "step": step, **fields}),
        expires_at=now() + timedelta(minutes=30),
    )
    c.store.add(row)
    return row


def answer(c: Controller, key: str) -> Response:
    row = articles(c.language).get(key)
    require(row is not None, "input_expired")
    assert row
    return Response(
        row.answer,
        [
            (c.t("faq_helped"), "faq_helped"),
            (c.t("faq_another"), "faq_ask"),
            (c.t("faq_contact"), "faq_contact"),
        ],
    )


async def prompt(c: Controller, step: str, previous: str = "") -> Response:
    if step == "contact" and not await c.store.exists(SupportSettings, key="main"):
        return Response(c.t("support_unavailable"))
    deleted = await clear(c)
    row = session(c, step)
    text = c.t("faq_question" if step == "question" else "faq_contact_prompt")
    if previous:
        text += "\n\n" + c.t("faq_previous", text=previous)
    return Response(
        text,
        force_reply=True,
        support_prompt_id=row.id,
        cancel_action=f"support_cancel {row.id.hex}",
        cancel_label=c.t("cancel_button"),
        delete_message_ids=deleted,
    )


async def handle(c: Controller, command: str, args: str) -> Response:
    require(c.private, "private_only")
    if command == "faq_ask":
        return await prompt(c, "question")
    if command == "faq_contact":
        return await prompt(c, "contact")
    if command == "faq_helped":
        return Response(c.t("faq_closed"), [(c.t("faq_another"), "faq_ask")])
    if command == "faq_answer":
        return answer(c, args)
    require(command in ("faq_send", "faq_edit"), "input")
    rows = await c.store.find(Confirmation, id=UUID(args), user_id=c.user.id, chat_id=c.chat_id)
    require(bool(rows) and rows[0].expires_at > now(), "input_expired")
    row = rows[0]
    data = json.loads(row.command)
    require(data.get("kind") == "support" and data.get("step") == "preview", "input_expired")
    if command == "faq_edit":
        return await prompt(c, "contact", data["text"])
    sent = await Support(c.store, c.user).submit(data["text"])
    if sent:
        await c.store.delete(row)
    return Response(
        c.t("support_sent" if sent else "support_unavailable"),
        delete_message_ids=list(message_ids(data)) if sent else [],
    )


async def input_reply(c: Controller, row: Confirmation, text: str, reply_id: int) -> Response:
    data = json.loads(row.command)
    if row.expires_at <= now():
        await c.store.delete(row)
        return Response(c.t("input_expired"), delete_message_ids=[reply_id])
    step = data.get("step")
    if step == "question":
        kind, keys = search(c.language, text)
        if kind == "answer":
            response = answer(c, keys[0])
        elif kind == "invite":
            response = Response(
                c.t("faq_where_invite"),
                [
                    (c.t("faq_invite_team"), "faq_answer invite-team"),
                    (c.t("faq_invite_gig"), "faq_answer invite-gig"),
                    (c.t("faq_contact"), "faq_contact"),
                ],
            )
        elif kind == "choices":
            response = Response(
                c.t("faq_choose"),
                [(articles(c.language)[key].question, "faq_answer " + key) for key in keys]
                + [(c.t("faq_retry"), "faq_ask"), (c.t("faq_contact"), "faq_contact")],
            )
        else:
            response = Response(
                c.t("faq_unknown"),
                [(c.t("faq_retry"), "faq_ask"), (c.t("faq_contact"), "faq_contact")],
            )
    elif step == "contact":
        body = workspace_support_text(text)
        preview = session(c, "preview", text=body)
        response = Response(
            c.t("faq_preview", text=body),
            [
                (c.t("faq_send"), f"faq_send {preview.id.hex}"),
                (c.t("faq_edit"), f"faq_edit {preview.id.hex}"),
                (c.t("cancel_button"), f"support_cancel {preview.id.hex}"),
            ],
            support_prompt_id=preview.id,
        )
    else:
        # Keep working replies to prompts sent before the upgrade.
        delivered = await Support(c.store, c.user).submit(text)
        response = Response(c.t("support_sent" if delivered else "support_unavailable"))
    await c.store.delete(row)
    response.delete_message_ids = [reply_id]
    return response
