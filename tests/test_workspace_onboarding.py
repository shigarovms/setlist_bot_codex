import json
from uuid import UUID, uuid4

import pytest
from aiogram import Bot
from aiogram.methods import GetChatMember
from aiogram.types import ChatMemberLeft, ChatMemberMember
from aiogram.types import User as TelegramUser
from aiohttp.test_utils import TestClient, TestServer
from test_miniapp import settings, signed
from test_repertoire_workspace_actions import get, post
from test_telegram import FakeTelegram

from setlist_bot.application.team import Team
from setlist_bot.domain.entities import (
    ChatBinding,
    Confirmation,
    DeploymentIdentity,
    Membership,
    Outbox,
    User,
)
from setlist_bot.domain.rules import AppError
from setlist_bot.infrastructure.database import PostgresUnitOfWork
from setlist_bot.main import deliver_one_outbox
from setlist_bot.miniapp.app import create_app
from setlist_bot.transport.commands import menu_commands
from setlist_bot.transport.controller import Controller
from setlist_bot.transport.telegram import Processor, send_response

BOT = "123456:TEST"
BASE = "https://example.org"
BOT_NAME = "example_bot"


class OnboardingTelegram(FakeTelegram):
    async def make_request(self, bot, method, timeout=None):
        if isinstance(method, GetChatMember):
            user = TelegramUser(id=method.user_id, first_name="Имя", is_bot=False)
            cls = ChatMemberLeft if method.user_id == 99 else ChatMemberMember
            return cls(user=user)
        return await super().make_request(bot, method, timeout)


async def deployment(engine):
    async with PostgresUnitOfWork(engine) as uow:
        uow.store.add(DeploymentIdentity(bot_id=1110437563, environment="sandbox"))


def test_workspace_slash_menu_keeps_help_and_private_support():
    for language in ("ru", "en"):
        assert [x.command for x in menu_commands("private", language, workspace=True)] == [
            "help",
            "support",
        ]
        for scope in ("group", "admin"):
            assert [x.command for x in menu_commands(scope, language, workspace=True)] == ["help"]


async def test_connect_from_group_welcome_and_require_owner_confirmation(engine, world):
    await deployment(engine)
    telegram = OnboardingTelegram()
    async with (
        Bot(BOT, session=telegram) as bot,
        TestClient(TestServer(create_app(settings(engine), engine))) as client,
    ):
        async with PostgresUnitOfWork(engine) as uow:
            c = Controller(
                uow.store,
                world.member,
                -333,
                private=False,
                bot_username=BOT_NAME,
                miniapp_public_base_url=BASE,
            )
            c.chat_title = "Репетиции"
            welcome = await c.execute("on_added")
            token = welcome.group_creation_id
            assert welcome.buttons == [
                ("＋ Создать коллектив", f"https://t.me/{BOT_NAME}?startapp=ws_setup_{token.hex}")
            ]
        messages = await send_response(bot, -333, welcome)
        await Processor(engine).remember_response(-333, welcome, messages)
        async with PostgresUnitOfWork(engine) as uow:
            c = Controller(
                uow.store,
                world.member,
                -333,
                private=False,
                bot_username=BOT_NAME,
                miniapp_public_base_url=BASE,
            )
            assert (await c.execute("on_added")).deferred
        setup = await get(client, 2, "onboarding", entry=str(token))
        assert setup["state"] == "setup" and setup["title"] == "Репетиции"
        request = {
            "entry": str(token),
            "request": str(uuid4()),
            "action": "setup",
            "name": "Новая группа",
        }
        queued = await post(client, 2, "onboarding_action", request)
        assert await post(client, 2, "onboarding_action", request) == queued
        await get(client, 3, "onboarding_status", 403, request=request["request"])
        assert await deliver_one_outbox(bot, engine)
        assert len(telegram.sent) == 2 and len(telegram.edits) == 1
        assert telegram.sent[-1].chat_id == 1
        assert telegram.edits[0].message_id == messages[0].message_id
        assert "Новая группа" in telegram.edits[0].text
        async with PostgresUnitOfWork(engine) as uow:
            assert not await uow.store.find(ChatBinding, chat_id=-333)
        assert (await get(client, 2, "onboarding_status", request=request["request"]))[
            "status"
        ] == "review"
        approve = f"group_create_yes {UUID(request['request']).hex}"
        async with PostgresUnitOfWork(engine) as uow:
            outsider = Controller(
                uow.store,
                world.member,
                -333,
                private=False,
                bot_username=BOT_NAME,
                miniapp_public_base_url=BASE,
            )
            outsider.chat_owner_id = 1
            with pytest.raises(AppError, match="chat_owner_only"):
                await outsider.execute(approve)
        async with PostgresUnitOfWork(engine) as uow:
            owner = Controller(
                uow.store,
                world.admin,
                -333,
                private=False,
                bot_username=BOT_NAME,
                miniapp_public_base_url=BASE,
            )
            owner.chat_owner_id = 1
            owner.source_message_id = messages[0].message_id
            card = await owner.execute(approve)
            assert card.edit_message_ids == [messages[0].message_id]
            assert [label for label, _ in card.buttons] == [
                "Открыть коллектив",
            ]
        receipt = await get(client, 2, "onboarding_status", request=request["request"])
        assert receipt["status"] == "completed"
        band = receipt["band"]
        async with PostgresUnitOfWork(engine) as uow:
            assert "prompt_id" not in json.loads((await uow.store.get(Confirmation, token)).command)
            members = await uow.store.find(Membership, group_id=UUID(band))
            assert {row.user_id: row.role for row in members} == {
                world.admin.id: "admin",
                world.member.id: "admin",
            }
        empty = await get(client, 2, "performances", band=band)
        assert empty["onboarding"] == {"add_songs": True, "invite": True}


async def test_join_from_signed_new_account_and_check_chat_membership(engine, world):
    await deployment(engine)
    telegram = OnboardingTelegram()
    band = str(world.group.id)
    headers = {
        "Authorization": "tma "
        + signed(user=json.dumps({"id": 101, "first_name": "Алекс", "last_name": "Ривер"}))
    }
    async with (
        Bot(BOT, session=telegram) as bot,
        TestClient(TestServer(create_app(settings(engine), engine))) as client,
    ):
        form = await client.get("/miniapp/api/onboarding", params={"band": band}, headers=headers)
        data = await form.json()
        assert form.status == 200 and data["state"] == "join" and data["name"] == "Алекс Ривер"
        request = {
            "band": band,
            "request": str(uuid4()),
            "action": "join",
            "name": "Алекс на сцене",
            "roles": "Звук\nСвет",
        }
        await post(client, 99, "onboarding_action", request)
        assert not await deliver_one_outbox(bot, engine)
        fail = await get(client, 99, "onboarding_status", request=request["request"])
        assert fail["status"] == "failed" and "/register" in fail["message"]
        request["request"] = str(uuid4())
        await post(client, 101, "onboarding_action", request)
        assert await deliver_one_outbox(bot, engine)
        assert not telegram.sent
        assert (await get(client, 101, "onboarding", band=band))["state"] == "requested"
        await get(client, 101, "performances", 403, band=band)
        inbox = await get(client, 1, "inbox")
        applications = [row for row in inbox["admin"] if row["kind"] == "join"]
        assert [row["subject"] for row in applications] == ["Алекс на сцене"]
        async with PostgresUnitOfWork(engine) as uow:
            row = await uow.store.get(Membership, UUID(applications[0]["id"]))
            assert row.requested_roles == ["Звук", "Свет"]
            user = await uow.store.get(User, row.user_id)
            assert user.telegram_id == 101
            assert len(await uow.store.find(Outbox, support_kind="onboarding")) == 2
            invited = await Team(uow.store, world.admin).invite(
                world.group.id,
                world.stranger.id,
                ["Гитара"],
            )
        invitation = await get(client, 3, "onboarding", band=band)
        assert invitation["state"] == "invited" and invitation["membership"] == str(invited.id)
        assert (await get(client, 2, "onboarding", band=band))["state"] == "member"
