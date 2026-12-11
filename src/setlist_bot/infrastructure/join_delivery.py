"""Outbox delivery for chat invitations and private application decisions."""

import os
from uuid import UUID

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError

from setlist_bot.domain.entities import (
    ChatBinding,
    Group,
    Membership,
    Outbox,
    RuntimeStatus,
    User,
    now,
)
from setlist_bot.domain.rules import AppError, require
from setlist_bot.infrastructure.database import PostgresUnitOfWork
from setlist_bot.transport.controller import Controller, Response
from setlist_bot.transport.join_reviews import outcome, review, shortcut
from setlist_bot.transport.telegram import send_response


async def deliver_join(bot: Bot, uow: PostgresUnitOfWork, event: Outbox) -> bool:
    store = uow.store
    data = event.payload
    event.attempts += 1
    try:
        assert event.group_id
        group = await store.get(Group, event.group_id, lock=True)
        require(
            group.deleted_at is None and data["epoch"] == group.lifecycle_version, "input_expired"
        )
        chat = event.text == "invite_chat"
        person = await store.get(User, UUID(data["actor" if chat else "recipient"]))
        runtime = await store.find(RuntimeStatus, component="bot")
        username = runtime[0].details.get("bot_username", "") if runtime else ""
        c = Controller(
            store,
            person,
            event.chat_id,
            private=not chat,
            bot_username=username,
            miniapp_public_base_url=os.environ.get("MINIAPP_PUBLIC_BASE_URL", ""),
        )
        if chat:
            await c.groups.access(group.id, admin=True)
            require(
                await store.exists(ChatBinding, group_id=group.id, chat_id=event.chat_id),
                "input_expired",
            )
            buttons = [
                (c.t("onboarding_join_button"), url) for _, url in shortcut(c, "join", group.id)
            ]
            require(bool(buttons), "input_expired")
            await send_response(
                bot, event.chat_id, Response(c.t("onboarding_share", name=group.name), buttons)
            )
        else:
            require(event.chat_id == person.telegram_id, "forbidden")
            member = await store.get(Membership, UUID(data["member"]), lock=True)
            require(member.group_id == group.id, "forbidden")
            if event.text in ("joined", "declined"):
                accepted = event.text == "joined"
                require(
                    member.user_id == person.id
                    and member.join_outcome is accepted
                    and member.status == ("active" if accepted else "left"),
                    "input_expired",
                )
                await send_response(bot, event.chat_id, await outcome(c, member, accepted))
            elif event.text == "review":
                require(
                    member.status == "pending" and member.version == data["version"],
                    "input_expired",
                )
                response = await review(c, member)
                if data.get("message"):
                    response.edit_message_ids = [data["message"]]
                sent = await send_response(bot, event.chat_id, response)
                if sent:
                    member.review_messages = {
                        **member.review_messages,
                        str(person.id): sent[0].message_id,
                    }
            else:
                await c.groups.access(group.id, admin=True)
                actor = (
                    await c.groups.name(group.id, UUID(data["actor"])) if data.get("actor") else ""
                )
                roles = await c.groups.permanent_roles(group.id, member.user_id)
                body = c.t(
                    "onboarding_" + event.text,
                    name=group.name,
                    actor=actor,
                    person=await c.groups.name(group.id, member.user_id),
                    roles=", ".join(roles) or c.t("join_no_roles"),
                )
                await bot.edit_message_text(body, chat_id=event.chat_id, message_id=data["message"])
        event.sent, event.delivered_at = True, now()
    except (AppError, TelegramBadRequest, TelegramForbiddenError) as error:
        event.sent, event.discarded_at, event.last_error = True, now(), type(error).__name__
    return event.delivered_at is not None
