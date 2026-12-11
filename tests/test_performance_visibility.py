from datetime import timedelta
from uuid import uuid4

import pytest
from aiohttp.test_utils import TestClient, TestServer
from conftest import invite_fixture_member
from test_calendars import client_for, issue
from test_miniapp import settings
from test_repertoire_workspace_actions import get, post
from test_repertoire_workspace_music import deliver_request
from test_setlist_menus import sender
from test_workspace_shared_setlist import setup_workspace

from setlist_bot.application.groups import Groups
from setlist_bot.application.miniapp import MiniDrafts
from setlist_bot.application.setlists import Setlists
from setlist_bot.domain.concerts import today
from setlist_bot.domain.entities import Concert, GigInvitation, Group, Membership, StaffReplacement
from setlist_bot.domain.rules import AppError
from setlist_bot.infrastructure.database import PostgresUnitOfWork
from setlist_bot.miniapp.app import create_app


async def test_band_setting_preserves_old_access_and_applies_to_event_links_and_timing(
    engine, world
):
    await setup_workspace(engine, world)
    async with PostgresUnitOfWork(engine) as uow:
        fresh = await Groups(uow.store, world.admin).create("Новый коллектив", -300)
        lists = Setlists(uow.store, world.admin)
        event = await lists.create(world.group.id, today() + timedelta(days=8), "Закрытая дата")
        # A previous date is retained in history for members while the band allows it.
        past = await lists.create(world.group.id, today() - timedelta(days=3), "Прошлая дата")
        invited = await invite_fixture_member(
            uow.store, world.concert2, world.member, status="pending"
        )
    band = str(world.group.id)
    hidden = {"band": band, "performance": str(event.id)}
    invited_scope = {"band": band, "performance": str(world.concert2.id)}
    _, calendar_token, _ = await issue(engine, world.member, world.group.id)
    calendar_path = f"/calendar/{calendar_token}.ics"
    async with (
        TestClient(TestServer(create_app(settings(engine), engine))) as client,
        client_for(engine) as calendar,
    ):
        legacy = await get(client, 1, "band_settings", band=band)
        new = await get(client, 1, "band_settings", band=str(fresh.id))
        assert legacy["settings"]["performance_visibility"] is None
        assert new["settings"]["performance_visibility"] == "own"
        assert (
            "performance_visibility"
            not in (await get(client, 2, "band_settings", band=band))["settings"]
        )
        await get(client, 2, "performance", 403, **hidden)
        assert (await get(client, 2, "performance", **invited_scope))["performance"]
        session = await post(client, 1, "open_repertoire", {"band": band})

        async def change(expected, visibility, **extras):
            return await post(
                client,
                1,
                "band_settings_save",
                {
                    **session,
                    "request_id": str(uuid4()),
                    "expected": {"performance_visibility": expected, **dict.fromkeys(extras, "")},
                    "changes": {"performance_visibility": visibility, **extras},
                },
            )

        queued = await change(None, "all")
        assert await deliver_request(engine, queued["request"])
        for status in ("all", "own"):
            listing = await get(client, 2, "performances", band=band)
            by_id = {row["id"]: row for row in listing["performances"]}
            assert (str(event.id) in by_id) == (status == "all")
            pending = by_id[str(world.concert2.id)]
            assert pending["invitation"] == str(invited.id)
            assert pending["invitation_status"] == "pending" and pending["answer"]
            assert not pending["approved"] and not pending["setlist_access"]
            assert by_id[str(world.concert.id)]["setlist_access"]
            history = await get(client, 2, "performances", band=band, past="1")
            assert (str(past.id) in {row["id"] for row in history["performances"]}) == (
                status == "all"
            )
            feed = await (await calendar.get(calendar_path)).text()
            assert ("Закрытая дата" in feed) == (status == "all")
            if status == "all":
                assert (await get(client, 2, "performance", **hidden))["performance"]
                queue = await change("all", "own", timing_coordinator_id=str(world.member.id))
                assert await deliver_request(engine, queue["request"])

        await get(client, 3, "performances", 403, band=band)
        await get(client, 2, "performance", 403, **hidden)
        await get(client, 2, "performance", 403, **invited_scope)
        await post(client, 2, "open_draft", hidden, 403)
        assert (await get(client, 2, "gig_card", invitation=str(invited.id)))["invitation"][
            "answers"
        ]
        assert (await get(client, 1, "performance", **hidden))["admin"]
        assert (await get(client, 2, "timing", **hidden))["editor"]
        assert any(row["id"] == str(event.id) for row in listing["timing_assignments"])
        await get(client, 3, "timing", 403, **hidden)
        stale = await change(None, "all")
        assert not await deliver_request(engine, stale["request"])
        assert (await get(client, 1, "band_settings", band=band))["settings"][
            "performance_visibility"
        ] == "own"


async def test_event_cards_use_current_invitations_and_neutral_replacement_status(engine, world):
    await setup_workspace(engine, world)
    async with PostgresUnitOfWork(engine) as uow:
        group = await uow.store.get(Group, world.group.id)
        group.performance_visibility = "own"
        current = await uow.store.get(Concert, world.concert.id)
        source = (await uow.store.personal_invitations(world.member.id))[0]
        candidate = await invite_fixture_member(
            uow.store, current, world.stranger, status="accepted"
        )
        replacement = StaffReplacement(
            group_id=group.id,
            concert_id=current.id,
            source_id=source.id,
            expires_at=candidate.expires_at,
        )
        uow.store.add(replacement)
        await uow.store.flush()
        candidate.slot_id, candidate.replacement_id = source.slot_id, replacement.id
        second = await uow.store.get(Concert, world.concert2.id)
        conditional = await invite_fixture_member(
            uow.store, second, world.member, status="conditional"
        )
        obsolete = await invite_fixture_member(uow.store, second, world.member, status="pending")
        obsolete.concert_epoch += 1
        reconfirm = await invite_fixture_member(uow.store, second, world.member, status="reconfirm")
    async with TestClient(TestServer(create_app(settings(engine), engine))) as client:
        scope = {"band": str(world.group.id)}
        listing = await get(client, 2, "performances", **scope)
        first, second = listing["performances"]
        assert first["invitation_status"] == "accepted" and not first["answer"]
        assert first["invitation"] == str(source.id) and first["setlist_access"]
        assert second["invitation_status"] == "reconfirm" and second["answer"]
        assert second["invitation"] == str(reconfirm.id) and not second["setlist_access"]
        async with PostgresUnitOfWork(engine) as uow:
            row = await uow.store.get(GigInvitation, reconfirm.id)
            row.status = "cancelled"
        _, second = (await get(client, 2, "performances", **scope))["performances"]
        assert second["invitation_status"] == "conditional" and not second["answer"]
        assert second["invitation"] == str(conditional.id) and second["setlist_access"]


async def test_member_and_admin_in_different_bands_old_buttons_and_invitation_history(
    engine, world
):
    send = sender(engine)
    async with PostgresUnitOfWork(engine) as uow:
        uow.store.add(
            Membership(
                group_id=world.other.id, user_id=world.member.id, role="admin", status="active"
            )
        )
    schedule = await send("/my_gigs", actor=2, private=True)
    assert ("🎸 Выступления моих коллективов", "all_my_concerts admin") in schedule.buttons
    first = await send("/all_my_concerts", actor=2, private=True)
    assert [action for _, action in first.buttons] == [f"my_concert {world.other_concert.id.hex}"]
    group = await send(f"group_concerts {world.group.id.hex}", actor=2, private=True)
    assert not any(
        action == "concert" or str(world.concert.id) in action for _, action in group.buttons
    )
    async with PostgresUnitOfWork(engine) as uow:
        invitation = await invite_fixture_member(
            uow.store, world.concert, world.member, status="pending"
        )
    old = f"my_concert {world.concert.id.hex}"
    opened = await send(old, actor=2, private=True)
    assert opened.menu_card_id
    menu = await send("/all_my_concerts admin", actor=2, private=True)
    assert old not in [action for _, action in menu.buttons]
    async with PostgresUnitOfWork(engine) as uow:
        row = await uow.store.get(GigInvitation, invitation.id)
        row.status = "cancelled"
    denied = await send(old, actor=2, private=True)
    assert not denied.buttons and "Новый год" not in denied.text
    stale = await send(f"slmenu {opened.menu_card_id.hex} options", actor=2, private=True)
    assert stale.callback_notice and not stale.buttons
    history = await send("my_gigs history", actor=2, private=True)
    assert "отменено" in history.text
    assert not any("sf_view" in action for _, action in history.buttons)


async def test_session_performer_access_and_existing_calendar_link_follow_date_and_epoch(
    engine, world
):
    _, token, _ = await issue(engine, world.stranger)
    path = f"/calendar/{token}.ics"
    async with client_for(engine) as client:
        assert "BEGIN:VEVENT" not in await (await client.get(path)).text()
        async with PostgresUnitOfWork(engine) as uow:
            invitation = await invite_fixture_member(uow.store, world.concert, world.stranger)
        updated = await (await client.get(path)).text()
        assert "Новый год" in updated and "Второй концерт" not in updated
        send = sender(engine)
        session_view = await send(
            f"/start performance_{world.concert.id.hex}", actor=3, private=True
        )
        assert "Новый год" in session_view.text and not session_view.menu_card_id
        async with PostgresUnitOfWork(engine) as uow:
            event = await uow.store.get(Concert, world.concert.id)
            event.lifecycle_version += 1
        denied = await send(f"sf_guest {invitation.id.hex}", actor=3, private=True)
        assert not denied.buttons and "Новый год" not in denied.text
        assert "BEGIN:VEVENT" not in await (await client.get(path)).text()


async def test_history_menu_and_old_history_index_recheck_access(engine, world):
    async with PostgresUnitOfWork(engine) as uow:
        lists = Setlists(uow.store, world.admin)
        first = await lists.create(world.group.id, today() - timedelta(days=3), "Первое")
        hidden = await lists.create(world.group.id, today() - timedelta(days=1), "Недоступное")
        for event in (first, hidden):
            await lists.edit_songs(world.group.id, event.id, 0, ["Комета"])
            await lists.approve(world.group.id, event.id, 1)
        invite = await invite_fixture_member(uow.store, first, world.member)
        await invite_fixture_member(uow.store, world.concert, world.member)
        mini = MiniDrafts(uow.store, world.member)
        session = await mini.create(world.group.id, world.concert.id)
        await uow.store.flush()
        menu = await mini.history_menu(session.id)
        assert len(menu) == 1 and "Первое" in menu[0]["label"]
        assert (await mini.history(session.id, menu[0]["index"]))["kind"] == "recommendation"
        (await uow.store.get(GigInvitation, invite.id)).status = "cancelled"
        await uow.store.flush()
        assert not await mini.history_menu(session.id)
        with pytest.raises(AppError, match="miniapp_no_history"):
            await mini.history(session.id, menu[0]["index"])
