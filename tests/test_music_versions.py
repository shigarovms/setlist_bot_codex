"""RU/EN: Import defaults are reversible; cleaning must never silently merge versions."""

from copy import deepcopy
from datetime import timedelta

from test_music_search import ready
from test_setlist_menus import sender

from setlist_bot.application.music_search import MusicSearches
from setlist_bot.domain.entities import MusicCache, MusicSearch, Song, SongAlias, now
from setlist_bot.domain.music_discovery import (
    catalog_title,
    default_exclusions,
    merged_tracks,
    preferred_tracks,
    without_featured,
)
from setlist_bot.infrastructure.database import PostgresUnitOfWork
from setlist_bot.infrastructure.music_worker import search_one


def track(title, seconds=180):
    return {"title": title, "seconds": seconds, "bpm": None, "bpms": []}


def test_catalog_titles_remove_all_annotations_and_keep_original_rows():
    rows = [
        track("Комета (feat. Друг)"),
        track("Снег (Live) (feat Друг)"),
        track("Ветер (DJ Remix) [feat. Друг]"),
    ]
    before = deepcopy(rows)
    assert [row["title"] for _, row in preferred_tracks(enumerate(rows))] == [
        "Комета",
        "Снег",
        "Ветер",
    ]
    assert rows == before
    assert without_featured("Feat of courage (Remix)") == "Feat of courage (Remix)"
    # An artist named Live or Remix in a credit is not a recording-version marker.
    assert default_exclusions([track("Свет (feat. Remix)"), track("Ночь (feat. Live)")]) == []


def test_defaults_prefer_longest_plain_title_and_leave_bracket_only_duplicates_unchecked():
    rows = [
        track("Снег (feat. Друг)"),
        track("Снег (LIVE)"),
        track("Снег (DJ Remix)"),
        track("Ночь"),
        track("Live forever"),
        track("Ночь [Remix]"),
        track("Ночь", 210),
        track("Север (Live)"),
        track("Север (Remix)"),
        track("Рассвет (Edit)"),
    ]
    assert default_exclusions(rows) == [0, 1, 2, 3, 5, 7, 8]


def test_manually_selected_duplicates_keep_one_and_nested_annotations_are_removed():
    rows = [track("Снег (Live [Remaster])", 210), track("Снег [Remix]", 300)]
    assert preferred_tracks(enumerate(rows)) == [(1, track("Снег", 300))]
    assert catalog_title("Снег (Live [Remaster]) [feat. Гость]") == "Снег"
    assert catalog_title("Снег — (Radio Edit)") == "Снег"
    assert catalog_title("(Intro)") == "Intro"


def test_merge_keeps_plain_title_without_duration_suffixes():
    rows = merged_tracks(
        [
            {**track("Ночь"), "source": "Apple Music"},
            {**track("Ночь (feat. Гость)"), "source": "SongBPM"},
            {**track("Ночь", 220), "source": "MusicBrainz"},
        ]
    )
    assert [(row["title"], row["seconds"]) for row in rows] == [("Ночь", 180), ("Ночь", 220)]


async def test_fresh_and_cached_searches_get_same_defaults_without_resetting_clicks(engine, world):
    async with PostgresUnitOfWork(engine) as uow:
        service = MusicSearches(uow.store, world.admin, 1)
        job = await service.create(world.group.id, "Artist")
        identifier = job.id
        job.data = {**job.data, "phase": "songs", "artist": {"id": "versions", "name": "Artist"}}
        job.next_attempt_at = now() - timedelta(seconds=1)

    class Source:
        async def step(self, data, query):
            data["raw"] = [track("Снег"), track("Снег (Live)"), track("Снег (Remix)")]
            data["phase"] = "finish"
            return data, "choosing"

    await search_one(engine, Source())
    async with PostgresUnitOfWork(engine) as uow:
        service = MusicSearches(uow.store, world.admin, 1)
        job = await service.load(identifier)
        expected = default_exclusions(job.data["tracks"])
        assert job.data["excluded"] == expected and len(expected) == 2
        service.toggle(job, expected[0])
        assert job.data["excluded"] == expected[1:]
        job.status = "cancelled"
        cache = (await uow.store.find(MusicCache))[0]
        assert "excluded" not in cache.payload
        cached = await service.create(world.group.id, "Artist")
        cached.status = "artists"
        cached.data = {**cached.data, "artists": [{"id": "versions", "name": "Artist"}]}
        await service.choose_artist(cached, 0)
        assert cached.status == "choosing" and cached.data["excluded"] == expected
        assert [
            row["title"] for index, row in enumerate(cached.data["tracks"]) if index not in expected
        ] == ["Снег"]


async def test_table_shows_every_duration_and_full_credit_but_preview_and_save_are_clean(
    engine, world
):
    identifier = await ready(engine, world, 1)
    async with PostgresUnitOfWork(engine) as uow:
        job = await uow.store.get(MusicSearch, identifier)
        job.data = {
            **job.data,
            "tracks": [
                track("Комета (feat. Друг)", 218),
                track("Новая (Live) (feat. Друг)", 241),
                track("Ремикс (Remix)", 205),
                track("Без времени", None),
            ],
            "excluded": [2, 3],
        }
    send = sender(engine)
    selection = await send(f"mi_view {identifier.hex}", private=True)
    cells = selection.articles[0].blocks[1]["cells"]
    assert cells[1][0]["text"] == "Комета (feat. Друг) · 03:38"
    assert cells[2][0]["text"] == "Новая (Live) (feat. Друг) · 04:01"
    assert cells[3][0]["text"] == {"type": "strikethrough", "text": "Ремикс (Remix) · 03:25"}
    assert "нужно указать время" in cells[4][0]["text"]["text"]
    preview = await send(f"mi_preview {identifier.hex}", private=True)
    assert "Уже есть в каталоге: 1" in preview.text
    assert preview.articles[0].blocks[1]["cells"][1][0]["text"] == "Новая"
    commit = next(action for _, action in preview.buttons if action.startswith("mi_commit"))
    await send(commit, private=True)
    await send(commit, private=True)
    async with PostgresUnitOfWork(engine) as uow:
        songs = await uow.store.find(Song, group_id=world.group.id)
        assert {song.title for song in songs} == {"Комета", "Новая"}
        job = await uow.store.get(MusicSearch, identifier)
        assert job.data["tracks"][1]["title"] == "Новая (Live) (feat. Друг)"


async def test_cleaned_live_title_matches_existing_alias(engine, world):
    identifier = await ready(engine, world, 1)
    async with PostgresUnitOfWork(engine) as uow:
        uow.store.add(SongAlias(group_id=world.group.id, song_id=world.song.id, title="Хвост"))
        job = await uow.store.get(MusicSearch, identifier)
        job.data = {**job.data, "tracks": [track("Хвост (Live) (feat. Гость)")]}
    response = await sender(engine)(f"mi_preview {identifier.hex}", private=True)
    assert "Уже есть в каталоге: 1" in response.text


async def test_manual_selection_of_multiple_versions_previews_and_saves_one_clean_title(
    engine, world
):
    identifier = await ready(engine, world, 1)
    async with PostgresUnitOfWork(engine) as uow:
        job = await uow.store.get(MusicSearch, identifier)
        job.data = {
            **job.data,
            "tracks": [track("Заря", 190), track("Заря [Live]", None), track("Заря", 240)],
        }
    send = sender(engine)
    preview = await send(f"mi_preview {identifier.hex}", private=True)
    assert "Повторные версии пропущены: 2" in preview.text
    await send(
        next(action for _, action in preview.buttons if action.startswith("mi_commit")),
        private=True,
    )
    async with PostgresUnitOfWork(engine) as uow:
        (song,) = await uow.store.find(Song, group_id=world.group.id, title="Заря")
        assert song.duration_seconds == 240
