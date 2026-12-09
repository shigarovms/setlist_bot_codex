from uuid import uuid4

import pytest
from aiohttp.test_utils import TestClient, TestServer
from test_miniapp import session, settings
from test_repertoire_workspace_actions import get, post

from setlist_bot.application.catalog import Catalog
from setlist_bot.application.setlists import Setlists
from setlist_bot.domain.entities import DeploymentIdentity, Submission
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
