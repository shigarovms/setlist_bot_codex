"""Verify chat access and deliver owner reviews from the bot worker."""

import json
from uuid import UUID

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest, TelegramForbiddenError
from aiogram.types import ChatMemberRestricted

from setlist_bot.application.collectives import Collectives
from setlist_bot.application.groups import Groups
from setlist_bot.application.join_requests import queue_review
from setlist_bot.application.member_boards import queue_member_board
from setlist_bot.application.onboarding import REQUEST, Onboarding
from setlist_bot.domain.entities import Confirmation, MemberBoard, Membership, Outbox, User, now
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
        if data["action"] in ("join", "setup") and not (
            proof.get("personal") or proof.get("share")
        ):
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
            administrators = await bot.get_chat_administrators(chat_id)
            owner = next((m.user for m in administrators if m.status == "creator"), None)
            data.update(kind="create_group", stage="review", status="review")
            if owner and owner.id == user.telegram_id:
                async with uow.session.begin_nested():
                    row.command = json.dumps(data)
                    created = await Collectives(store, user, chat_id).create(row, owner.id)
                    await queue_member_board(store, created.id, ensure=True, created=True)
                    if prompt_id := proof.get("prompt_id"):
                        (board,) = await store.find(MemberBoard, group_id=created.id)
                        board.message_ids = [prompt_id]
                    data = json.loads(row.command)
            else:
                controller = Controller(store, user, chat_id, private=False)
                response = owner_review(
                    controller,
                    row,
                    data["name"],
                    "@" + owner.username if owner and owner.username else "",
                )
                if prompt_id := proof.get("prompt_id"):
                    response.edit_message_ids = [prompt_id]
                messages = await send_response(bot, chat_id, response)
                require(bool(messages), "onboarding_chat_member")
                if owner:
                    try:
                        buttons = []
                        if str(chat_id).startswith("-100"):
                            buttons = [
                                (
                                    controller.t("onboarding_open_chat"),
                                    f"https://t.me/c/{str(chat_id)[4:]}/{messages[0].message_id}",
                                )
                            ]
                        from setlist_bot.transport.controller import Response

                        await send_response(
                            bot,
                            owner.id,
                            Response(
                                controller.t(
                                    "onboarding_owner_dm", chat=proof["title"], name=data["name"]
                                ),
                                buttons,
                            ),
                        )
                    except TelegramAPIError:
                        pass
        else:
            if group is None or group.id != event.group_id or str(group.id) != data["band"]:
                raise AppError("input_expired")
            state = await Onboarding(store, user).view(
                token=token,
                band=group.id if not token else None,
            )
            if data["action"] in ("edit", "withdraw", "dismiss"):
                matches = await store.find(Membership, group_id=group.id, user_id=user.id)
                require(bool(matches), "input_expired")
                member = await store.get(Membership, matches[0].id, lock=True)
                require(member.version == data["version"], "input_expired")
                if data["action"] == "dismiss":
                    require(member.join_outcome is not None, "input_expired")
                    member.join_outcome = None
                    data["status"] = "home"
                else:
                    require(member.status == "pending", "input_expired")
                    if data["action"] == "withdraw":
                        member.status = "left"
                        member.requested_roles = None
                        member.version += 1
                        await queue_review(store, member, "withdrawn")
                        data["status"] = "home"
                    else:
                        member = await Groups(store, user).request_roles(group.id, [data["roles"]])
                        if member.version != data["version"]:
                            await queue_review(store, member)
                        data["status"] = "requested"
            elif data["action"] == "join" and state["state"] == "join":
                member = await Groups(store, user).request_roles(group.id, [data["roles"]])
                member.musical_role = data["name"]
                await queue_review(store, member)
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
