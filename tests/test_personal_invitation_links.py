import json
from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from aiohttp.test_utils import TestClient, TestServer
from test_miniapp import settings, signed
from test_repertoire_workspace_actions import get, post
from test_repertoire_workspace_music import deliver_request
from test_workspace_shared_setlist import setup_workspace
from test_workspace_team import act as team_action

from setlist_bot.application.staffing import Staffing
from setlist_bot.domain.entities import (
    BusyPeriod,
    GigInvitation,
    Membership,
    Outbox,
    PersonalInvitation,
    User,
    now,
)
from setlist_bot.infrastructure.database import PostgresUnitOfWork
from setlist_bot.miniapp.app import create_app


def identity(actor, username, link):
    start = "ws_invite_" + UUID(link).hex
    user = json.dumps({"id": actor, "username": username, "first_name": "Алекс"})
    return {
        "Authorization": "tma " + signed(user=user, start_param=start),
        "Origin": "https://example.org",
    }


async def viewer(client, headers, link, status=200):
    result = await client.get(
        "/miniapp/api/personal_invitation", params={"link": link}, headers=headers
    )
    assert result.status == status, await result.text()
    return await result.json()


async def action(client, engine, actor, *, headers=None, succeeds=True, **fields):
    session = await post(client, actor, "open_account", {})
    body = {**session, **fields, "request_id": str(uuid4())}
    if headers is None:
        queued = await post(client, actor, "personal_link_action", body)
    else:
        result = await client.post("/miniapp/api/personal_link_action", json=body, headers=headers)
        assert result.status == 200, await result.text()
        queued = await result.json()
    assert queued["status"] == "pending"
    assert await deliver_request(engine, queued["request"]) is succeeds
    return await get(client, actor, "catalog_status", **session, request=queued["request"])


@pytest.mark.parametrize("accept", [True, False])
async def test_new_account_team_link_binds_signed_username_and_reuses_team_answer(
    engine, world, accept
):
    await setup_workspace(engine, world)
    band = {"band": str(world.group.id)}
    async with TestClient(TestServer(create_app(settings(engine), engine))) as client:
        made = await action(
            client,
            engine,
            1,
            action="issue",
            **band,
            reference="@new_performer",
            roles="Менеджер\nСветовик",
        )
        link = made["link"]
        async with PostgresUnitOfWork(engine) as uow:
            assert not await uow.store.find(User, telegram_id=101)
        headers = identity(101, "new_performer", link)
        wrong = identity(102, "other_person", link)
        assert (await viewer(client, wrong, link, 403))["error"] == "personal_invite_recipient"
        assert (await viewer(client, headers, link))["state"] == "claim"
        assert (await get(client, 101, "bands"))["bands"] == []
        assert (await action(client, engine, 101, headers=headers, action="claim", link=link))[
            "status"
        ] == "saved"
        assert (await action(client, engine, 101, headers=headers, action="claim", link=link))[
            "status"
        ] == "saved"
        view = await viewer(client, headers, link)
        assert view["state"] == "open"
        [invitation] = (await get(client, 101, "team_inbox"))["invitations"]
        assert invitation["id"] == view["membership"]
        assert invitation["roles"] == ["Менеджер", "Световик"]
        assert (await viewer(client, identity(102, "new_performer", link), link, 403))[
            "error"
        ] == "personal_invite_recipient"
        # Once claimed, even a changed username keeps the same invitation for this account.
        changed = identity(101, "renamed_performer", link)
        assert (await viewer(client, changed, link))["state"] == "open"
        session = await post(
            client, 101, "open_team_membership", {"membership": view["membership"]}
        )
        await team_action(
            client, engine, 101, session, "respond", version=invitation["version"], accept=accept
        )
        assert (await viewer(client, changed, link))["state"] == (
            "accepted" if accept else "declined"
        )
        assert bool((await get(client, 101, "bands"))["bands"]) is accept
        async with PostgresUnitOfWork(engine) as uow:
            assert not await uow.store.find(Outbox, support_kind="team", chat_id=101)


async def test_gig_link_uses_existing_conflict_and_guest_participation_without_membership(
    engine, world
):
    await setup_workspace(engine, world)
    async with PostgresUnitOfWork(engine) as uow:
        staffing = Staffing(uow.store, world.admin)
        role = await staffing.role(world.group.id, "Звукорежиссёр")
        slot = await staffing.add_slot(world.concert.id, role.id)
    band = str(world.group.id)
    async with TestClient(TestServer(create_app(settings(engine), engine))) as client:
        link = (
            await action(
                client,
                engine,
                1,
                action="issue",
                band=band,
                slot=str(slot.id),
                version=slot.version,
                reference="@sound_guest",
            )
        )["link"]
        headers = identity(103, "sound_guest", link)
        assert (await viewer(client, headers, link))["state"] == "claim"
        async with PostgresUnitOfWork(engine) as uow:
            [person] = await uow.store.find(User, telegram_id=103)
            uow.store.add(
                BusyPeriod(
                    user_id=person.id, starts_on=world.concert.date, ends_on=world.concert.date
                )
            )
        assert (await action(client, engine, 103, headers=headers, action="claim", link=link))[
            "status"
        ] == "saved"
        invitation = (await viewer(client, headers, link))["invitation"]
        card = (await get(client, 103, "gig_card", invitation=invitation))["invitation"]
        assert card["role"] == "Звукорежиссёр" and card["title"] == world.concert.title
        assert card["answers"] == ["yes", "no", "conditional"]
        session = await post(client, 103, "open_gig", {"invitation": invitation})
        body = {**session, "version": card["version"], "answer": "yes"}
        failure = await post(client, 103, "gig_reply", {**body, "request_id": str(uuid4())})
        assert not await deliver_request(engine, failure["request"])
        receipt = await get(client, 103, "catalog_status", **session, request=failure["request"])
        assert receipt["error"] == "staff_busy"
        accepted = await post(
            client,
            103,
            "gig_reply",
            {
                **body,
                "request_id": str(uuid4()),
                "busy_receipt": receipt["request"],
            },
        )
        assert await deliver_request(engine, accepted["request"])
        assert (await viewer(client, headers, link))["state"] == "accepted"
        assert not (await get(client, 103, "bands"))["bands"]
        [booking] = (await get(client, 103, "my_gigs", section="schedule"))["invitations"]
        assert booking["id"] == invitation and booking["status"] == "confirmed"
        async with PostgresUnitOfWork(engine) as uow:
            assert not await uow.store.find(Membership, user_id=person.id)
            assert (await uow.store.get(GigInvitation, UUID(invitation))).status == "confirmed"


async def test_known_account_uses_same_offer_and_link_reissue_revoke_and_expiry(engine, world):
    await setup_workspace(engine, world)
    band = {"band": str(world.group.id)}
    async with PostgresUnitOfWork(engine) as uow:
        other = await uow.store.get(User, world.stranger.id)
        other.username, other.username_seen_at = "known_performer", now() - timedelta(hours=1)
    async with TestClient(TestServer(create_app(settings(engine), engine))) as client:
        made = await action(
            client, engine, 1, action="issue", **band, reference="@known_performer", roles="Вокал"
        )
        first = made["link"]
        [original] = (await get(client, 3, "team_inbox"))["invitations"]
        assert (await viewer(client, identity(3, "changed_name", first), first))[
            "membership"
        ] == original["id"]
        session = await post(client, 1, "open_repertoire", band)
        await team_action(
            client,
            engine,
            1,
            session,
            "invite",
            target=str(world.stranger.id),
            reference="@known_performer",
            roles="Вокал",
        )
        assert (await get(client, 3, "team_inbox"))["invitations"] == [original]
        account = await post(client, 1, "open_account", {})
        await post(
            client,
            1,
            "personal_link_action",
            {
                **account,
                "action": "issue",
                "band": str(world.other.id),
                "replace": first,
                "reference": "@known_performer",
                "roles": "Гитара",
                "request_id": str(uuid4()),
            },
            403,
        )
        async with PostgresUnitOfWork(engine) as uow:
            person = await uow.store.get(User, world.stranger.id)
            person.username = "renamed_performer"
        second = (
            await action(
                client,
                engine,
                1,
                action="issue",
                **band,
                reference="@known_performer",
                roles="Гитара",
                replace=first,
            )
        )["link"]
        assert (await viewer(client, identity(3, "known_performer", first), first))[
            "state"
        ] == "revoked"
        assert (await get(client, 3, "team_inbox"))["invitations"][0]["roles"] == ["Гитара"]
        await action(client, engine, 1, action="revoke", link=second)
        assert not (await get(client, 3, "team_inbox"))["invitations"]
        assert (await viewer(client, identity(3, "known_performer", second), second))[
            "state"
        ] == "revoked"
        assert not (await get(client, 1, "team", **band))["personal_links"]
        third = (
            await action(
                client, engine, 1, action="issue", **band, reference="@new_guest", roles="Свет"
            )
        )["link"]
        async with PostgresUnitOfWork(engine) as uow:
            row = await uow.store.get(PersonalInvitation, UUID(third))
            row.expires_at = now() - timedelta(seconds=1)
        assert (await viewer(client, identity(104, "new_guest", third), third))[
            "state"
        ] == "expired"
