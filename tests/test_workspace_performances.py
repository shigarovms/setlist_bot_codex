from datetime import timedelta
from uuid import UUID, uuid4

from aiohttp.test_utils import TestClient, TestServer
from conftest import invite_fixture_member
from test_miniapp import settings
from test_repertoire_workspace_actions import get, post
from test_repertoire_workspace_music import deliver_request
from test_workspace_shared_setlist import setup_workspace

from setlist_bot.application.concert_details import ConcertDetails
from setlist_bot.application.setlists import Setlists
from setlist_bot.application.staffing import Staffing
from setlist_bot.application.trash import RETENTION
from setlist_bot.domain.concerts import today
from setlist_bot.domain.entities import Concert, GigInvitation, GigSlot, Membership, now
from setlist_bot.infrastructure.database import PostgresUnitOfWork
from setlist_bot.miniapp.app import create_app


async def step(client, engine, session, action, *, succeeds=True, **fields):
    payload = {**session, "action": action, "request_id": str(uuid4()), **fields}
    sent = await post(client, 1, "performance_action", payload)
    assert sent["status"] == "pending"
    assert await deliver_request(engine, sent["request"]) is succeeds
    receipt = await get(client, 1, "catalog_status", **session, request=sent["request"])
    assert await post(client, 1, "performance_action", payload) == receipt
    return receipt


def form(**changes):
    return {
        "date": "2027-02-05",
        "title": "Зимний концерт",
        "city": "Москва",
        "performance_type": "Сольник",
        "duration": "45",
        "info": "Площадка",
        **changes,
    }


def observed(row):
    return {"performance": row["id"], "version": row["version"], "epoch": row["epoch"]}


async def test_creation_options_fill_short_history_without_duplicate_cities(engine, world):
    await setup_workspace(engine, world)
    band = str(world.group.id)
    async with TestClient(TestServer(create_app(settings(engine), engine))) as client:
        options = await get(client, 1, "performance_options", band=band)
        assert options["cities"] == ["Москва", "Санкт-Петербург"]
        async with PostgresUnitOfWork(engine) as uow:
            lists = Setlists(uow.store, world.admin)
            await lists.create(world.group.id, today() - timedelta(days=1), city="мск")
            await lists.create(world.group.id, today() - timedelta(days=2), city="Тула")
        options = await get(client, 1, "performance_options", band=band)
        assert options["cities"] == ["Москва", "Тула", "Санкт-Петербург"]


async def test_creation_options_only_count_past_active_performances(engine, world):
    await setup_workspace(engine, world)
    group = world.group.id
    async with PostgresUnitOfWork(engine) as uow:
        dates = today()
        lists = Setlists(uow.store, world.admin)
        for index, city in enumerate(("Тула", "Казань", "Казань", "Москва", "москва", "Москва")):
            await lists.create(group, dates - timedelta(days=index + 1), city=city)
        await lists.create(group, dates - timedelta(days=8), city="Пермь")
        deleted = await lists.create(group, dates - timedelta(days=9), city="Омск")
        deleted.deleted_at = now()
        await lists.create(group, dates + timedelta(days=8), city="Омск")
        await lists.create(world.other.id, dates - timedelta(days=1), city="Омск")
        staffing = Staffing(uow.store, world.admin)
        role = await staffing.role(group, "Вокал")
        lineup = await staffing.template(group, "Основной", [{"role_id": str(role.id)}])
    async with TestClient(TestServer(create_app(settings(engine), engine))) as client:
        await get(client, 2, "performance_options", 403, band=str(group))
        options = await get(client, 1, "performance_options", band=str(group))
        assert options == {
            "types": {"solo": "Сольник", "corporate": "Корпорат", "festival": "Фест"},
            "cities": ["Москва", "Казань", "Тула"],
            "lineups": [{"id": str(lineup.id), "name": "Основной"}],
            "default_lineup": str(lineup.id),
        }
        admin = await post(client, 1, "open_repertoire", {"band": str(group)})
        preview = await step(client, engine, admin, "create", lineup="none", **form())
        assert not preview["lineup"]


async def test_default_lineup_is_automatic_and_history_copy_takes_priority(engine, world):
    from test_workspace_staffing import action

    await setup_workspace(engine, world)
    group_id = world.group.id
    async with PostgresUnitOfWork(engine) as uow:
        staff = Staffing(uow.store, world.admin)
        role = await staff.role(group_id, "Вокал")
        main = await staff.template(group_id, "Основной", [{"role_id": str(role.id)}])
        past = await Setlists(uow.store, world.admin).create(
            group_id, today() - timedelta(days=1), "Из истории"
        )
        earlier = await invite_fixture_member(uow.store, past, world.member)
        earlier_slot = await uow.store.get(GigSlot, earlier.slot_id)
    band = {"band": str(group_id)}
    async with TestClient(TestServer(create_app(settings(engine), engine))) as client:
        session = await post(client, 1, "open_repertoire", band)
        assert (await step(client, engine, session, "create", **form()))["lineup"] == "Основной"
        async with PostgresUnitOfWork(engine) as uow:
            staff = Staffing(uow.store, world.admin)
            other_role = await staff.role(group_id, "Световик")
            rare = await staff.template(group_id, "Особый", [{"role_id": str(other_role.id)}])
        assert (await step(client, engine, session, "create", **form()))["choose_lineup"]
        await action(
            client,
            engine,
            session,
            "lineup_default",
            target=str(main.id),
            version=main.version,
            enabled=True,
        )
        assert (await get(client, 1, "performance_options", **band))["default_lineup"] == str(
            main.id
        )
        preview = await step(
            client,
            engine,
            session,
            "create",
            **form(title="Копия выступления"),
            source=str(past.id),
            copy_lineup=True,
            copy_setlist=False,
            copy_timing=False,
        )
        assert preview["copied"] == ["copy_lineup"] and not preview["lineup"]
        created = await step(client, engine, session, "confirm", preview=preview["request"])
        async with PostgresUnitOfWork(engine) as uow:
            slots = await uow.store.find(GigSlot, concert_id=UUID(created["performance"]))
            assert [slot.role_id for slot in slots] == [earlier_slot.role_id]
            assert not await uow.store.find(GigInvitation, concert_id=UUID(created["performance"]))
        preview = await step(
            client,
            engine,
            session,
            "create",
            **form(),
            source=str(past.id),
            copy_lineup=False,
            copy_setlist=False,
            copy_timing=False,
        )
        assert preview["lineup"] == "Основной" and not preview["copied"]
        single_use = await step(client, engine, session, "create", **form(lineup=str(rare.id)))
        assert single_use["lineup"] == "Особый"
        assert (await step(client, engine, session, "create", **form()))["lineup"] == "Основной"
        await action(
            client,
            engine,
            session,
            "lineup_default",
            target=str(rare.id),
            version=rare.version,
            enabled=True,
        )
        assert (await get(client, 1, "performance_options", **band))["default_lineup"] == str(
            rare.id
        )
        async with PostgresUnitOfWork(engine) as uow:
            await Staffing(uow.store, world.admin).edit_template(rare.id, rare.version, values=[])
        assert (await get(client, 1, "performance_options", **band))["default_lineup"] == str(
            main.id
        )


async def test_copy_from_history_preserves_choices_and_creates_no_invitations(engine, world):
    await setup_workspace(engine, world)
    band = {"band": str(world.group.id)}
    current = today()
    async with PostgresUnitOfWork(engine) as uow:
        lists = Setlists(uow.store, world.admin)
        source = await lists.create(world.group.id, current - timedelta(days=1), "Исходное")
        booking = await invite_fixture_member(uow.store, source, world.member)
        origin = await uow.store.get(GigSlot, booking.slot_id)
        await lists.edit_songs(world.group.id, source.id, 0, ["Комета", "2 мин", "Комета"])
        await lists.approve(world.group.id, source.id, 1)
        staffing = Staffing(uow.store, world.admin)
        role = await staffing.role(world.group.id, "Световик")
        saved = await staffing.template(world.group.id, "Свет", [{"role_id": str(role.id)}])
        empty = await lists.create(world.group.id, current - timedelta(days=2), "Без состава")
    async with TestClient(TestServer(create_app(settings(engine), engine))) as client:
        history = (await get(client, 1, "performance_history", **band))["performances"]
        templates = {row["id"]: row["has_lineup"] for row in history}
        assert templates[str(source.id)] and not templates[str(empty.id)]
        admin = await post(client, 1, "open_repertoire", band)
        cases = [
            (True, True, "none", ["copy_lineup", "copy_setlist"], origin.role_id),
            (True, False, "none", ["copy_lineup"], origin.role_id),
            (False, True, "none", ["copy_setlist"], None),
            (False, False, "none", [], None),
            (True, True, str(saved.id), ["copy_setlist"], role.id),
        ]
        for offset, (copy_lineup, copy_setlist, lineup, copied, expected_role) in enumerate(cases):
            fields = form(date=(current + timedelta(days=offset + 1)).isoformat())
            review = await step(
                client,
                engine,
                admin,
                "create",
                **fields,
                lineup=lineup,
                source=str(source.id),
                copy_timing=False,
                copy_lineup=copy_lineup,
                copy_setlist=copy_setlist,
            )
            assert review["copied"] == copied
            result = await step(client, engine, admin, "confirm", preview=review["request"])
            query = {**band, "performance": result["performance"]}
            card = await get(client, 1, "performance", **query)
            assert not card["setlist"]["approved"]
            titles = [(row["kind"], row.get("title")) for row in card["setlist"]["entries"]]
            assert titles == (
                [("song", "Комета"), ("pause", None), ("song", "Комета")] if copy_setlist else []
            )
            async with PostgresUnitOfWork(engine) as uow:
                concert_id = UUID(result["performance"])
                slots = await uow.store.find(GigSlot, concert_id=concert_id)
                assert [slot.role_id for slot in slots] == (
                    [expected_role] if expected_role else []
                )
                if "copy_lineup" in copied:
                    assert slots[0].preferred_user_id == world.member.id
                assert not await uow.store.find(GigInvitation, concert_id=concert_id)


async def test_create_previews_lineups_and_is_idempotent(engine, world):
    await setup_workspace(engine, world)
    group = world.group.id
    async with PostgresUnitOfWork(engine) as uow:
        staff = Staffing(uow.store, world.admin)
        role = await staff.role(group, "Вокал")
        slots = [{"role_id": str(role.id), "user_id": str(world.member.id)}]
        main = await staff.template(group, "Основной", slots)
        await staff.template(group, "Малый", [{"role_id": str(role.id)}])
    async with TestClient(TestServer(create_app(settings(engine), engine))) as client:
        admin = await post(client, 1, "open_repertoire", {"band": str(group)})
        member = await post(client, 2, "open_repertoire", {"band": str(group)})
        await post(
            client,
            2,
            "performance_action",
            {**member, "action": "create", "request_id": str(uuid4()), **form()},
            403,
        )
        choices = await step(client, engine, admin, "create", **form())
        assert choices["choose_lineup"] and [row["name"] for row in choices["lineups"]] == [
            "Основной",
            "Малый",
        ]
        quick = "05.02.2027  Название: Зимний концерт  Москва  45 мин  Состав: Основной"
        preview = await step(client, engine, admin, "create", quick=quick)
        assert preview["lineup"] == "Основной"
        assert preview["fields"]["date"] == "2027-02-05"
        assert preview["fields"]["duration"] == 2700
        assert preview["fields"]["city"] == "Москва"
        async with PostgresUnitOfWork(engine) as uow:
            assert not await uow.store.find(Concert, group_id=group, title="Зимний концерт")
            await Staffing(uow.store, world.admin).template(group, "Основной", slots)
        stale = await step(
            client, engine, admin, "confirm", succeeds=False, preview=preview["request"]
        )
        assert stale["error"] == "input_expired"
        preview = await step(client, engine, admin, "create", lineup=str(main.id), **form())
        other_session = await post(client, 1, "open_repertoire", {"band": str(group)})
        cross = await step(
            client, engine, other_session, "confirm", succeeds=False, preview=preview["request"]
        )
        assert cross["error"] == "input_expired"
        created = await step(client, engine, admin, "confirm", preview=preview["request"])
        second = await step(
            client, engine, admin, "confirm", succeeds=False, preview=preview["request"]
        )
        assert second["error"] == "input_expired"
        info = await get(
            client, 1, "performance", band=str(group), performance=created["performance"]
        )
        assert info["performance"]["planned_seconds"] == 2700
        async with PostgresUnitOfWork(engine) as uow:
            assert len(await uow.store.find(Concert, group_id=group, title="Зимний концерт")) == 1
            concert = UUID(created["performance"])
            slots_saved = await uow.store.find(GigSlot, concert_id=concert)
            assert len(slots_saved) == 1 and slots_saved[0].preferred_user_id == world.member.id
            assert not await uow.store.find(GigInvitation, concert_id=concert)


async def test_update_cancels_stale_preview_and_requests_date_reconfirmation(engine, world):
    await setup_workspace(engine, world)
    query = {"band": str(world.group.id), "performance": str(world.concert.id)}
    async with TestClient(TestServer(create_app(settings(engine), engine))) as client:
        admin = await post(client, 1, "open_repertoire", {"band": query["band"]})
        info = (await get(client, 1, "performance", **query))["performance"]
        preview = await step(client, engine, admin, "update", **observed(info), **form())
        assert preview["date_changed"]
        async with PostgresUnitOfWork(engine) as uow:
            await ConcertDetails(uow.store, world.admin).update(
                world.group.id, world.concert.id, "concert_city", "Тула"
            )
        failed = await step(
            client, engine, admin, "confirm", succeeds=False, preview=preview["request"]
        )
        assert failed["error"] == "conflict"
        info = (await get(client, 1, "performance", **query))["performance"]
        assert info["city"] == "Тула" and info["date"] != "2027-02-05"
        preview = await step(client, engine, admin, "update", **observed(info), **form(duration=""))
        await step(client, engine, admin, "confirm", preview=preview["request"])
        changed = (await get(client, 1, "performance", **query))["performance"]
        assert changed["date"] == "2027-02-05" and changed["planned_seconds"] is None
        assert (changed["title"], changed["city"], changed["info"]) == (
            "Зимний концерт",
            "Москва",
            "Площадка",
        )
        async with PostgresUnitOfWork(engine) as uow:
            rows = await uow.store.find(
                GigInvitation, concert_id=world.concert.id, user_id=world.member.id
            )
            assert rows[0].status == "reconfirm"
            assert rows[0].date.isoformat() == changed["date"]


async def test_trash_revalidates_changes_permissions_and_retention(engine, world):
    await setup_workspace(engine, world)
    query = {"band": str(world.group.id), "performance": str(world.concert.id)}
    async with TestClient(TestServer(create_app(settings(engine), engine))) as client:
        admin = await post(client, 1, "open_repertoire", {"band": query["band"]})
        await get(client, 2, "performance_trash", 403, band=query["band"])
        info = (await get(client, 1, "performance", **query))["performance"]
        wrong = await step(
            client,
            engine,
            admin,
            "delete",
            succeeds=False,
            **{**observed(info), "performance": str(world.other_concert.id)},
        )
        assert wrong["error"] == "not_found"
        preview = await step(client, engine, admin, "delete", **observed(info))
        async with PostgresUnitOfWork(engine) as uow:
            await Setlists(uow.store, world.admin).edit_songs(
                world.group.id, world.concert.id, 0, ["Комета"]
            )
        stale = await step(
            client, engine, admin, "confirm", succeeds=False, preview=preview["request"]
        )
        assert stale["error"] == "delete_changed"
        preview = await step(client, engine, admin, "delete", **observed(info))
        await step(client, engine, admin, "confirm", preview=preview["request"])
        await get(client, 1, "performance", 403, **query)
        trash = (await get(client, 1, "performance_trash", band=query["band"]))["performances"]
        assert [row["id"] for row in trash] == [query["performance"]]
        restore = await step(
            client, engine, admin, "restore", performance=trash[0]["id"], epoch=trash[0]["epoch"]
        )
        await step(client, engine, admin, "confirm", preview=restore["request"])
        visible = await get(client, 1, "performance", **query)
        assert visible["setlist"]["entries"][0]["title"] == "Комета"
        assert not (await get(client, 1, "performance_trash", band=query["band"]))["performances"]

        preview = await step(client, engine, admin, "delete", **observed(visible["performance"]))
        queued = await post(
            client,
            1,
            "performance_action",
            {
                **admin,
                "action": "confirm",
                "preview": preview["request"],
                "request_id": str(uuid4()),
            },
        )
        async with PostgresUnitOfWork(engine) as uow:
            rows = await uow.store.find(Membership, group_id=world.group.id, user_id=world.admin.id)
            rows[0].role = "member"
        assert not await deliver_request(engine, queued["request"])
        async with PostgresUnitOfWork(engine) as uow:
            rows = await uow.store.find(Membership, group_id=world.group.id, user_id=world.admin.id)
            rows[0].role = "admin"
        await step(client, engine, admin, "confirm", preview=preview["request"])
        async with PostgresUnitOfWork(engine) as uow:
            concert = await uow.store.get(Concert, world.concert.id)
            concert.deleted_at = now() - RETENTION - timedelta(seconds=1)
            epoch = concert.lifecycle_version
        expired = await step(
            client,
            engine,
            admin,
            "restore",
            succeeds=False,
            performance=query["performance"],
            epoch=epoch,
        )
        assert expired["error"] == "trash_expired"
        assert not (await get(client, 1, "performance_trash", band=query["band"]))["performances"]
