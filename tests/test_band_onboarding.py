from uuid import UUID, uuid4

import pytest
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.methods import PinChatMessage, SendMessage
from aiohttp.test_utils import TestClient, TestServer
from test_miniapp import settings
from test_repertoire_workspace_actions import get, post
from test_workspace_onboarding import BASE, BOT, BOT_NAME, OnboardingTelegram, deployment
from test_workspace_team import act

from setlist_bot.application.groups import Groups
from setlist_bot.application.onboarding import entry
from setlist_bot.application.team import Team
from setlist_bot.domain.entities import (
    ChatBinding,
    Group,
    Membership,
    Outbox,
    RuntimeStatus,
    User,
    now,
)
from setlist_bot.domain.rules import AppError
from setlist_bot.infrastructure.database import PostgresUnitOfWork
from setlist_bot.main import deliver_one_outbox
from setlist_bot.miniapp.app import create_app
from setlist_bot.transport.controller import Controller


class Chat(OnboardingTelegram):
    def __init__(self):
        super().__init__()
        self.pins = []

    async def make_request(self, bot, method, timeout=None):
        if isinstance(method, PinChatMessage):
            self.pins.append(method)
            raise TelegramBadRequest(method=method, message="not enough rights")
        return await super().make_request(bot, method, timeout)


async def ready(engine, monkeypatch):
    await deployment(engine)
    monkeypatch.setenv("MINIAPP_PUBLIC_BASE_URL", BASE)
    async with PostgresUnitOfWork(engine) as uow:
        uow.store.add(
            RuntimeStatus(
                component="bot",
                state="running",
                updated_at=now(),
                details={"bot_username": BOT_NAME},
            )
        )


async def drain(engine, bot):
    for _ in range(25):
        async with PostgresUnitOfWork(engine) as uow:
            if not await uow.store.find(Outbox, sent=False):
                return
        await deliver_one_outbox(bot, engine)
    pytest.fail("outbox did not drain")


@pytest.mark.parametrize("changed", [False, True])
async def test_live_owner_check_and_optional_creator_roles(engine, world, monkeypatch, changed):
    await ready(engine, monkeypatch)
    chat = Chat()
    async with PostgresUnitOfWork(engine) as uow:
        person = await uow.store.get(User, world.admin.id)
        person.profile = {"roles": ["Тур-менеджер"]}
        ticket = await entry(uow.store, person, -554, "Чат", owner=1)
    async with (
        Bot(BOT, session=chat) as bot,
        TestClient(TestServer(create_app(settings(engine), engine))) as client,
    ):
        scope = {"entry": str(ticket.id)}
        view = await get(client, 1, "onboarding", **scope)
        assert view["owner"] and view["preferred"] == ["Тур-менеджер"]
        assert view["roles"][0] == "Тур-менеджер"
        if changed:
            chat.admin_ids = [2]
        request = {
            **scope,
            "name": "Север",
            "action": "setup",
            "roles": "Тур-менеджер\nЗвук",
            "request": str(uuid4()),
        }
        await post(client, 1, "onboarding_action", request)
        await drain(engine, bot)
        result = await get(client, 1, "onboarding_status", request=request["request"])
        if changed:
            assert result["status"] == "review" and "Тур-менеджер, Звук" in chat.sent[0].text
            async with PostgresUnitOfWork(engine) as uow:
                assert not await uow.store.find(ChatBinding, chat_id=-554)
                c = Controller(
                    uow.store,
                    world.member,
                    -554,
                    private=False,
                    bot_username=BOT_NAME,
                    miniapp_public_base_url=BASE,
                )
                c.chat_owner_id = 2
                c.source_message_id = 1
                await c.execute(chat.sent[0].reply_markup.inline_keyboard[0][0].callback_data)
            await drain(engine, bot)
            result = await get(client, 1, "onboarding_status", request=request["request"])
        assert result["status"] == "completed"
        group_id = UUID(result["band"])
        async with PostgresUnitOfWork(engine) as uow:
            members = await uow.store.find(Membership, group_id=group_id)
            assert len(members) == (2 if changed else 1)
            assert all(m.role == "admin" for m in members)
            assert set(
                await Groups(uow.store, world.admin).permanent_roles(group_id, world.admin.id)
            ) == {"Тур-менеджер", "Звук"}
            assert (await uow.store.get(Group, group_id)).owner_id == (
                world.member.id if changed else world.admin.id
            )
        assert len(chat.pins) == 1 and chat.pins[0].disable_notification
        msg = (chat.edits or chat.sent)[-1]
        assert len(msg.reply_markup.inline_keyboard) == 1
        assert msg.reply_markup.inline_keyboard[0][0].url.endswith("ws_join_" + group_id.hex)


async def test_shared_link_rotation_and_chat_application_boundaries(engine, world, monkeypatch):
    await ready(engine, monkeypatch)
    band = {"band": str(world.group.id)}
    chat = Chat()
    async with (
        Bot(BOT, session=chat) as bot,
        TestClient(TestServer(create_app(settings(engine), engine))) as client,
    ):
        admin = await post(client, 1, "open_repertoire", band)
        member = await post(client, 2, "open_repertoire", band)
        await post(
            client,
            2,
            "team_action",
            {**member, "action": "join_link", "request_id": str(uuid4())},
            403,
        )
        token = (await act(client, engine, 1, admin, "join_link"))["token"]
        assert token == (await act(client, engine, 1, admin, "join_link"))["token"]
        assert (await get(client, 99, "onboarding", entry=token))["state"] == "join"
        new = (await act(client, engine, 1, admin, "rotate_link", previous=token))["token"]
        assert new != token
        await get(client, 99, "onboarding", 403, entry=token)
        await act(client, engine, 1, admin, "rotate_link", succeeds=False, previous=token)
        await act(client, engine, 1, admin, "invite_chat")
        await drain(engine, bot)
        assert chat.sent[-1].chat_id == -100 and "Присоединяйтесь" in chat.sent[-1].text
        data = {
            "action": "join",
            "name": "Кандидат",
            "roles": "Звук",
            "request": str(uuid4()),
            "entry": new,
        }
        await post(client, 99, "onboarding_action", data)
        await drain(engine, bot)
        await get(client, 99, "performances", 403, **band)
        assert (await get(client, 99, "bands"))["applications"][0]["status"] == "pending"
        assert not (await get(client, 3, "bands"))["applications"]
        assert (await get(client, 1, "inbox"))["admin"][0]["roles"] == ["Звук"]
        view = await get(client, 99, "onboarding", **band)
        edit = {
            **band,
            "action": "edit",
            "version": view["version"],
            "roles": "Гитара",
            "request": str(uuid4()),
        }
        await post(client, 3, "onboarding_action", edit, 403)
        await post(client, 99, "onboarding_action", edit)
        await drain(engine, bot)
        assert "Гитара" in chat.edits[-1].text
        await post(client, 99, "onboarding_action", {**edit, "request": str(uuid4())}, 403)
        view = await get(client, 99, "onboarding", **band)
        assert view["preferred"] == ["Гитара"]
        await post(
            client,
            99,
            "onboarding_action",
            {**band, "action": "withdraw", "version": view["version"], "request": str(uuid4())},
        )
        await drain(engine, bot)
        assert not (await get(client, 99, "bands"))["applications"]
        assert not (await get(client, 1, "inbox"))["admin"]
        assert "отзывает" in chat.edits[-1].text


@pytest.mark.parametrize("accept", [True, False])
async def test_admin_private_buttons_single_decision_and_app_result(
    engine, world, monkeypatch, accept
):
    await ready(engine, monkeypatch)
    async with PostgresUnitOfWork(engine) as uow:
        (member,) = await uow.store.find(
            Membership, group_id=world.group.id, user_id=world.member.id
        )
        member.role = "admin"
        applicant = await uow.store.get(User, world.stranger.id)
        applicant.profile = {"name": "Имя в общем профиле"}
    band = {"band": str(world.group.id)}
    chat = Chat()
    async with (
        Bot(BOT, session=chat) as bot,
        TestClient(TestServer(create_app(settings(engine), engine))) as client,
    ):
        await post(
            client,
            3,
            "onboarding_action",
            {**band, "action": "join", "name": "Максим", "roles": "Звук", "request": str(uuid4())},
        )
        await drain(engine, bot)
        notices = {m.chat_id: (i, m) for i, m in enumerate(chat.sent, 1) if m.chat_id > 0}
        assert set(notices) == {1, 2}
        i, notice = notices[1]
        buttons = notice.reply_markup.inline_keyboard
        assert len(buttons) == 3 and "Максим" in notice.text
        assert (await get(client, 1, "inbox"))["admin"][0]["subject"] == "Максим"
        yes = buttons[0][0].callback_data
        async with PostgresUnitOfWork(engine) as uow:
            c = Controller(
                uow.store,
                world.admin,
                1,
                private=True,
                bot_username=BOT_NAME,
                miniapp_public_base_url=BASE,
            )
            c.source_message_id = i
            if accept:
                await c.execute(yes)
            else:
                confirm = await c.execute(buttons[1][0].callback_data)
                assert "Отклонить заявку?" in confirm.text
                await c.execute(confirm.buttons[0][1])
        async with PostgresUnitOfWork(engine) as uow:
            c = Controller(uow.store, world.member, 2, private=True)
            c.source_message_id = notices[2][0]
            with pytest.raises(AppError, match="input_expired"):
                await c.execute(yes)
        await drain(engine, bot)
        assert {m.chat_id for m in chat.edits if m.chat_id > 0} == {1, 2}
        [outcome] = [m for m in chat.sent if m.chat_id == 3]
        assert ("Вы в коллективе" if accept else "отклонена") in outcome.text
        dashboard = await get(client, 3, "bands")
        assert bool(dashboard["bands"]) == accept
        row = dashboard["applications"][0]
        assert row["status"] == ("approved" if accept else "rejected")
        await post(
            client,
            3,
            "onboarding_action",
            {**band, "action": "dismiss", "request": str(uuid4()), "version": row["version"]},
        )
        await drain(engine, bot)
        assert not (await get(client, 3, "bands"))["applications"]


async def test_start_replays_only_current_personal_invites(engine, world):
    async with PostgresUnitOfWork(engine) as uow:
        await Team(uow.store, world.admin).invite(world.group.id, world.stranger.id, ["Звук"])
        c = Controller(
            uow.store,
            world.stranger,
            3,
            private=True,
            bot_username=BOT_NAME,
            miniapp_public_base_url=BASE,
        )
        start = await c.execute("/start")
        assert len(start.buttons) == 1 and "Добро пожаловать" in start.text
        [(recipient, card)] = start.deliveries
        assert recipient == 3 and "постоянную команду" in card.text
        assert card.buttons[0][0] == "✅ Вступить"
        result = await c.execute(card.buttons[0][1])
        assert [x[0] for x in result.buttons] == ["Открыть коллектив", "Моё расписание"]
        assert not (await c.execute("/start")).deliveries
        assert (await c.execute("groups")).buttons[0][1].endswith("ws_home")
        band = world.group.id.hex
        for command, route in [
            ("use_group", "join"),
            ("group_catalog", "catalog"),
            ("group_concerts", "join"),
            ("tm_list", "team"),
        ]:
            response = await c.execute(f"{command} {band}")
            assert response.buttons[0][1].endswith(f"ws_{route}_{band}")


async def test_application_decision_in_workspace_when_both_private_chats_blocked(
    engine, world, monkeypatch
):
    class Blocked(Chat):
        async def make_request(self, bot, method, timeout=None):
            if isinstance(method, SendMessage) and method.chat_id in (1, 3):
                raise TelegramForbiddenError(method=method, message="bot was blocked by the user")
            return await super().make_request(bot, method, timeout)

    await ready(engine, monkeypatch)
    band = {"band": str(world.group.id)}
    async with (
        Bot(BOT, session=Blocked()) as bot,
        TestClient(TestServer(create_app(settings(engine), engine))) as client,
    ):
        await post(
            client,
            3,
            "onboarding_action",
            {**band, "action": "join", "name": "Алла", "roles": "Звук", "request": str(uuid4())},
        )
        await drain(engine, bot)
        [row] = (await get(client, 1, "inbox"))["admin"]
        assert row["kind"] == "join"
        session = await post(client, 1, "open_repertoire", band)
        await act(client, engine, 1, session, "approve", target=row["id"], version=row["version"])
        await drain(engine, bot)
        assert not (await get(client, 1, "inbox"))["admin"]
        dashboard = await get(client, 3, "bands")
        assert dashboard["bands"][0]["id"] == band["band"]
        assert dashboard["applications"][0]["status"] == "approved"
        async with PostgresUnitOfWork(engine) as uow:
            deliveries = await uow.store.find(Outbox, support_kind="join_dm")
            assert len(deliveries) == 2 and all(row.discarded_at for row in deliveries)
