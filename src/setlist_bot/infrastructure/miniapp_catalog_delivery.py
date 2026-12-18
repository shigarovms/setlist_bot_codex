"""No Telegram send: acknowledge an authorized Mini App catalog operation atomically."""

import json
from uuid import UUID

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.types import BufferedInputFile, InputMediaDocument

from setlist_bot.application.miniapp import MiniDrafts
from setlist_bot.application.miniapp_catalog import MiniCatalog
from setlist_bot.application.personal_invitations import PERSONAL_LINK_KIND
from setlist_bot.application.ports import Store
from setlist_bot.application.support import WORKSPACE_SUPPORT_KIND
from setlist_bot.application.workspace_exports import WorkspaceExports
from setlist_bot.application.workspace_gigs import GIG_REPLACEMENT, GIG_REPLY
from setlist_bot.application.workspace_profile import PROFILE_KIND
from setlist_bot.application.workspace_roster import ROSTER_KIND, WorkspaceRoster
from setlist_bot.application.workspace_schedule import SCHEDULE_KIND, CalendarRuntime
from setlist_bot.domain.entities import Confirmation, Outbox, User, now
from setlist_bot.domain.rules import AppError, require
from setlist_bot.infrastructure.database import PostgresUnitOfWork


async def lock_catalog_people(store: Store, event: Outbox) -> AppError | None:
    """Acquire staffing locks before the outbox dispatcher locks the band."""
    rows = await store.find(Confirmation, id=UUID(event.payload["request_id"]))
    if not rows:
        return None
    row = rows[0]
    data = json.loads(row.command)
    if data.get("status") != "pending":
        return None
    if data.get("kind") in (GIG_REPLY, GIG_REPLACEMENT):
        await store.lock_people({row.user_id})
    if data.get("kind") == PERSONAL_LINK_KIND:
        command = data["personal_link"]
        if command["action"] == "claim":
            await store.lock_people({row.user_id})
        elif command.get("slot") and command.get("recipient"):
            await store.lock_people({UUID(command["recipient"])})
    if data.get("kind") == SCHEDULE_KIND and data["schedule"]["action"] in (
        "busy_add",
        "busy_remove",
    ):
        await store.lock_people({row.user_id})
    if data.get("kind") == ROSTER_KIND:
        user = await store.get(User, row.user_id)
        try:
            people = await WorkspaceRoster(store, user).delivery_people(data)
        except AppError as exc:
            return exc
        if people:
            await store.lock_people(people)
    return None


async def deliver_catalog(
    uow: PostgresUnitOfWork,
    event: Outbox,
    *,
    people_locked: bool = False,
    preflight: AppError | None = None,
    calendar: CalendarRuntime | None = None,
    bot: Bot | None = None,
) -> bool:
    identifier = UUID(event.payload["request_id"])
    rows = await uow.store.find(Confirmation, id=identifier)
    if not rows:
        event.sent, event.discarded_at = True, now()
        return False
    row = rows[0]
    data = json.loads(row.command)
    if not people_locked:
        preflight = await lock_catalog_people(uow.store, event)
    try:
        # RU: Ошибка не должна оставить частично записанную песню/алиасы.
        # EN: The savepoint rolls back all catalog writes before recording a terminal error.
        async with uow.session.begin_nested():
            if preflight is not None:
                raise preflight
            user = await uow.store.get(User, row.user_id)
            session = UUID(data["session"])
            service = MiniCatalog(MiniDrafts(uow.store, user))
            target = await service.target(session)
            require(
                target.group_id == event.group_id
                and (target.concert.id if target.concert else None) == event.concert_id
                and user.telegram_id == event.chat_id,
                "miniapp_expired",
            )
            renderer = None
            if data.get("kind") == "miniapp_export" and data["export"]["action"] == "generate":
                from setlist_bot.infrastructure.pdf import PdfDocuments

                renderer = PdfDocuments()
            result = await service.execute(target, identifier, pdf=renderer, calendar=calendar)
            if (
                data.get("kind") == "miniapp_export"
                and data.get("status") == "pending"
                and result.get("delivery") == "telegram"
            ):
                require(bot is not None, "export_chat_unavailable")
                assert (
                    bot is not None and target.group_id is not None and target.concert is not None
                )
                files = await WorkspaceExports(
                    uow.store, user, invitation_id=target.invitation_id
                ).downloads(target.group_id, target.concert.id, {**result, "status": "saved"}, None)
                uploads = [
                    BufferedInputFile(file.content, filename=file.filename) for file in files
                ]
                try:
                    if len(uploads) == 1:
                        await bot.send_document(user.telegram_id, uploads[0])
                    else:
                        await bot.send_media_group(
                            user.telegram_id, [InputMediaDocument(media=file) for file in uploads]
                        )
                except (TelegramForbiddenError, TelegramBadRequest) as exc:
                    raise AppError("export_chat_unavailable") from exc
            if notice := result.get("notify"):
                from setlist_bot.transport.shared_requests import queue_admin_request

                await uow.store.flush()
                await queue_admin_request(
                    uow.store, user, await uow.store.get(Confirmation, UUID(notice))
                )
            if resolved := result.get("resolved"):
                from setlist_bot.transport.shared_requests import queue_decision_result

                await queue_decision_result(
                    uow.store, await uow.store.get(Confirmation, UUID(resolved))
                )
    except AppError as exc:
        row = await uow.store.get(Confirmation, identifier, lock=True)
        if data.get("kind") == "miniapp_catalog_import":
            data.pop("source", None)
        if data.get("kind") == PROFILE_KIND:
            data.pop("profile", None)
        if data.get("kind") == WORKSPACE_SUPPORT_KIND:
            data.pop("support", None)
        row.command = json.dumps({**data, "status": "failed", "result": {"error": exc.code}})
        event.sent, event.discarded_at, event.last_error = True, now(), exc.code
        return False
    event.sent, event.delivered_at = True, now()
    return True
