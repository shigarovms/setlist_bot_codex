"""Verify chat access and deliver owner reviews from the bot worker."""

import json
from uuid import UUID

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.types import ChatMemberRestricted

from setlist_bot.application.groups import Groups
from setlist_bot.application.member_boards import queue_member_board
from setlist_bot.application.onboarding import REQUEST, Onboarding
from setlist_bot.domain.entities import Confirmation, Outbox, User, now
from setlist_bot.domain.rules import AppError, require
from setlist_bot.infrastructure.database import PostgresUnitOfWork
from setlist_bot.transport.controller import Controller
from setlist_bot.transport.onboarding import owner_review
from setlist_bot.transport.telegram import send_response


async def deliver_onboarding(bot: Bot, uow: PostgresUnitOfWork, event: Outbox) -> bool:
    store = uow.store
    identifier = UUID(event.payload["request"])
    if not await store.find(Confirmation, id=identifier):
        event.sent, event.discarded_at, event.last_error = True, now(), "input_expired"
        return False
    row = await store.get(Confirmation, identifier, lock=True)
    data = json.loads(row.command)
    chat_error = (
        "onboarding_setup_chat" if data.get("action") == "setup" else "onboarding_join_chat"
    )
    try:
        require(
            data.get("kind") == REQUEST
            and data.get("status") == "queued"
            and row.chat_id == event.chat_id
            and row.expires_at > now(),
            "input_expired",
        )
        user = await store.get(User, row.user_id)
        if data["action"] == "setup":
            await store.lock_chat(row.chat_id)
        token = UUID(data["entry"]) if data.get("entry") else None
        chat_id, group, proof = await Onboarding(store, user).target(
            token=token,
            band=event.group_id if not token else None,
        )
        require(chat_id == event.chat_id, "input_expired")
        if not proof.get("personal"):
            chat_member = await bot.get_chat_member(chat_id, user.telegram_id)
            require(
                chat_member.status in ("creator", "administrator", "member")
                or isinstance(chat_member, ChatMemberRestricted)
                and chat_member.is_member,
                chat_error,
            )
        if data["action"] == "setup":
            require(group is None, "already_bound")
            for other in await store.find(Confirmation, chat_id=chat_id):
                state = json.loads(other.command)
                require(
                    state.get("kind") != "create_group"
                    or state.get("stage") != "review"
                    or other.expires_at <= now(),
                    "onboarding_setup_pending",
                )
            controller = Controller(store, user, chat_id, private=False)
            response = owner_review(controller, row, data["name"])
            if prompt_id := proof.get("prompt_id"):
                response.edit_message_ids = [prompt_id]
            messages = await send_response(bot, chat_id, response)
            require(bool(messages), "onboarding_chat_member")
            data.update(kind="create_group", stage="review", status="review")
        else:
            if group is None or group.id != event.group_id or str(group.id) != data["band"]:
                raise AppError("input_expired")
            state = await Onboarding(store, user).view(
                token=token,
                band=group.id if not token else None,
            )
            if state["state"] == "join":
                member = await Groups(store, user).request_roles(group.id, [data["roles"]])
                member.musical_role = data["name"]
                await queue_member_board(store, group.id, ensure=True)
                data["status"] = "requested"
            else:
                data["status"] = state["state"]
        event.sent, event.delivered_at = True, now()
    except AppError as error:
        data.update(status="failed", error=error.code)
        event.sent, event.discarded_at, event.last_error = True, now(), error.code
    except (TelegramBadRequest, TelegramForbiddenError):
        data.update(status="failed", error=chat_error)
        event.sent, event.discarded_at, event.last_error = True, now(), chat_error
    row.command = json.dumps(data)
    event.attempts += 1
    return event.delivered_at is not None
