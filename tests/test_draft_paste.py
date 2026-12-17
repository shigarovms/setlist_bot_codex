from uuid import uuid4

import pytest
from aiohttp.test_utils import TestClient, TestServer
from test_miniapp import session, settings
from test_repertoire_workspace_actions import get, post
from test_repertoire_workspace_music import deliver_request

from setlist_bot.application.catalog import Catalog
from setlist_bot.application.setlists import Setlists
from setlist_bot.domain.entities import CatalogProposal, DeploymentIdentity, SongAlias, Submission
from setlist_bot.domain.rules import AppError
from setlist_bot.domain.setlist_input import pasted_titles
from setlist_bot.infrastructure.database import PostgresUnitOfWork
from setlist_bot.miniapp.app import create_app


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("  Комета, , VIBY, Комета, ", ["Комета", "VIBY", "Комета"]),
        (
            'Комета, "Hello, Goodbye" , «Песня, часть 2»',
            ["Комета", "Hello, Goodbye", "Песня, часть 2"],
        ),
        ('"She said ""yes"", again", Обычная', ['She said "yes", again', "Обычная"]),
        ("1. Комета\r\n\r\n• Hello, Goodbye\r\n2) Комета", ["Комета", "Hello, Goodbye", "Комета"]),
        ("1.Комета\n2)VIBY\n•Комета", ["Комета", "VIBY", "Комета"]),
        ("7.62, 99 воздушных шаров, Песня «Луна»", ["7.62", "99 воздушных шаров", "Песня «Луна»"]),
    ],
)
def test_pasted_titles_support_delimiters_and_preserve_order(source, expected):
    assert pasted_titles(source) == expected


@pytest.mark.parametrize(
    ("source", "error"),
    [
        (" , , ", "draft_paste_input"),
        ("\x00текст", "draft_paste_input"),
        ("строка\n" * 201, "draft_paste_input"),
        ("x" * 201, "draft_paste_input"),
        ('Комета, "с запятой', "draft_paste_quotes"),
        ('"Песня" без запятой', "draft_paste_quotes"),
    ],
)
def test_pasted_titles_report_invalid_input(source, error):
    with pytest.raises(AppError, match=error):
        pasted_titles(source)


async def test_preview_scopes_repertoire_and_confirmed_input_saves_only_private_draft(
    engine, world
):
    async with PostgresUnitOfWork(engine) as uow:
        uow.store.add(DeploymentIdentity(bot_id=1110437563, environment="sandbox"))
        catalog = Catalog(uow.store, world.admin)
        await catalog.alias(world.group.id, world.song.id, "Хвост кометы")
        for title in ("Северный ветер", "Ветер перемен", "Hello, Goodbye"):
            await catalog.save(world.group.id, {"title": title, "duration_seconds": 200})
        original_shared = await Setlists(uow.store, world.admin).read(
            world.group.id, world.concert.id
        )
    identifier, original = await session(engine, world)
    scope = {"session": str(identifier)}
    async with TestClient(TestServer(create_app(settings(engine), engine))) as client:
        payload = scope | {
            "text": "1. Хвост кометы\n2. Ветер\n3. Hello, Goodbye\n4. Комета\n5. Чужая песня"
        }
        await post(client, 2, "draft_paste_preview", payload, 401)
        await get(client, 2, "draft_paste_search", 401, **scope, query="Ветер")
        review = (await post(client, 1, "draft_paste_preview", payload))["rows"]
        assert [row["song"]["title"] if row["song"] else None for row in review] == [
            "Комета",
            None,
            "Hello, Goodbye",
            "Комета",
            None,
        ]
        assert {candidate["title"] for candidate in review[1]["candidates"]} == {
            "Северный ветер",
            "Ветер перемен",
        }
        assert not review[4]["candidates"]
        typo = (await post(client, 1, "draft_paste_preview", scope | {"text": "Комта"}))["rows"][0]
        assert typo["song"] is None and typo["candidates"][0]["id"] == str(world.song.id)
        match = await get(client, 1, "draft_paste_search", **scope, query="Ветер перемен")
        assert [song["title"] for song in match["songs"]] == ["Ветер перемен"]
        unchanged = await get(client, 1, "state", **scope)
        assert (
            unchanged["entries"] == original["entries"]
            and unchanged["version"] == original["version"]
        )
        chosen = [review[0]["song"], match["songs"][0], review[2]["song"], review[3]["song"]]
        saved = await post(
            client,
            1,
            "save",
            scope
            | {
                "version": original["version"],
                "request_id": str(uuid4()),
                "entries": [
                    {"kind": "song", "song_id": song["id"], "version": song["version"]}
                    for song in chosen
                ],
            },
        )
        assert [item["title"] for item in saved["entries"]] == [
            "Комета",
            "Ветер перемен",
            "Hello, Goodbye",
            "Комета",
        ]
    async with PostgresUnitOfWork(engine) as uow:
        assert (
            await Setlists(uow.store, world.admin).read(world.group.id, world.concert.id)
            == original_shared
        )
        assert not await uow.store.find(Submission)


@pytest.mark.usefixtures("invited_member")
@pytest.mark.parametrize("member", [False, True])
async def test_remember_pasted_names_reuses_catalog_permissions_and_resolves_next_paste(
    engine, world, member
):
    async with PostgresUnitOfWork(engine) as uow:
        uow.store.add(DeploymentIdentity(bot_id=1110437563, environment="sandbox"))
        await Catalog(uow.store, world.admin).alias(world.group.id, world.song.id, "Хвост кометы")
    identifier, _ = await session(engine, world, member=member)
    actor = 2 if member else 1
    scope = {"session": str(identifier)}
    payload = {
        **scope,
        "request_id": str(uuid4()),
        "aliases": [
            {"title": title, "song_id": str(world.song.id)}
            for title in ("Полёт", "  ПОЛЁТ  ", "Ночная")
        ],
    }
    async with TestClient(TestServer(create_app(settings(engine), engine))) as client:
        await post(client, 3, "draft_paste_aliases", payload, 401)
        queued = await post(client, actor, "draft_paste_aliases", payload)
        assert await post(client, actor, "draft_paste_aliases", payload) == queued
        assert await deliver_request(engine, queued["request"])
        result = await get(client, actor, "catalog_status", **scope, request=queued["request"])
        assert result["status"] == "saved" and result["proposed"] is member
        assert result["songs"][0]["id"] == str(world.song.id)
        match = {**scope, "text": "Полёт, Ночная, Хвост кометы"}
        before_approval = (await post(client, actor, "draft_paste_preview", match))["rows"]
        assert bool(before_approval[0]["song"]) is not member
        async with PostgresUnitOfWork(engine) as uow:
            if member:
                (proposal,) = await uow.store.find(CatalogProposal, group_id=world.group.id)
                assert set(proposal.payload["aliases"]) == {"Хвост кометы", "Полёт", "Ночная"}
                await Catalog(uow.store, world.admin).decide(world.group.id, proposal.id, True)
            else:
                assert not await uow.store.find(CatalogProposal, group_id=world.group.id)
        recognized = (await post(client, actor, "draft_paste_preview", match))["rows"]
        assert all(row["song"]["id"] == str(world.song.id) for row in recognized)
        assert recognized[0]["song"]["version"] == result["songs"][0]["version"] + int(member)
        bad = {
            **payload,
            "request_id": str(uuid4()),
            "aliases": [
                {"title": "Сначала допустимый алиас", "song_id": str(world.song.id)},
                {"title": "Из другого коллектива", "song_id": str(world.other_song.id)},
            ],
        }
        foreign = await post(client, actor, "draft_paste_aliases", bad)
        assert not await deliver_request(engine, foreign["request"])
        failure = await get(client, actor, "catalog_status", **scope, request=foreign["request"])
        assert failure["status"] == "failed" and failure["error"] == "not_found"
    async with PostgresUnitOfWork(engine) as uow:
        aliases = await uow.store.find(SongAlias, group_id=world.group.id, song_id=world.song.id)
        assert {alias.title for alias in aliases} == {"Полёт", "Ночная", "Хвост кометы"}
