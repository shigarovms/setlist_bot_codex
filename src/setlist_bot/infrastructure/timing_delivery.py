"""Recheck the audience of timetable notices before delivery."""

from uuid import UUID

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError

from setlist_bot.application.workspace_timing import (
    participants,
    responsible,
    timing_ready,
    version,
    zone,
)
from setlist_bot.domain.entities import (
    ChatBinding,
    Concert,
    Group,
    Outbox,
    RuntimeStatus,
    User,
    now,
)
from setlist_bot.infrastructure.database import PostgresUnitOfWork
from setlist_bot.transport.performance_timing import timing_response
from setlist_bot.transport.telegram import send_response


async def deliver_timing(
    bot: Bot, uow: PostgresUnitOfWork, message: Outbox, group: Group | None, base_url: str
) -> bool:
    rows = await uow.store.find(Concert, id=message.concert_id, deleted_at=None)
    payload = message.payload
    if not group or group.deleted_at or not rows:
        message.sent, message.discarded_at = True, now()
        return False
    event = rows[0]
    warning = payload["kind"] == "warning"
    if (
        event.group_id != group.id
        or event.date.isoformat() != payload["date"]
        or event.lifecycle_version != payload["epoch"]
        or not warning
        and (not timing_ready(event) or payload.get("version") != version(event))
    ):
        message.sent, message.discarded_at = True, now()
        return False
    username = ""
    if payload.get("group_chat"):
        bindings = await uow.store.find(ChatBinding, group_id=group.id, chat_id=message.chat_id)
        if warning or message.chat_id >= 0 or not bindings:
            message.sent, message.discarded_at = True, now()
            return False
        language = group.language
        if base_url:
            runtime = await uow.store.find(RuntimeStatus, component="bot")
            username = runtime[0].details.get("bot_username", "") if runtime else ""
    else:
        person_id = UUID(payload["user"])
        eligible = (
            await responsible(uow.store, group) == person_id
            if warning
            else person_id in await participants(uow.store, group, event)
        )
        users = (
            await uow.store.find(User, id=person_id, telegram_id=message.chat_id)
            if eligible
            else []
        )
        if not users:
            message.sent, message.discarded_at = True, now()
            return False
        language = users[0].language
    if warning:
        message.payload = {
            **payload,
            "rows": event.timing.get("rows", []),
            "zone": zone(event),
            "ready": timing_ready(event),
            "version": version(event),
        }
    response = timing_response(group, event, message, language, base_url, bot_username=username)
    message.attempts += 1
    try:
        await send_response(bot, message.chat_id, response)
    except (TelegramForbiddenError, TelegramBadRequest) as exc:
        message.sent, message.discarded_at = True, now()
        message.last_error = type(exc).__name__
        return False
    message.sent, message.delivered_at = True, now()
    return True
