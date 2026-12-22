from copy import deepcopy

import pytest

from setlist_bot.application.catalog import Catalog
from setlist_bot.application.exports import LAYOUT_VERSION, Exports, export_filename
from setlist_bot.application.setlists import Setlists
from setlist_bot.domain.entities import ExportFile
from setlist_bot.domain.rules import AppError
from setlist_bot.infrastructure.database import PostgresUnitOfWork


class Renderer:
    def __init__(self):
        self.payloads = []
        self.modes = []

    def render(self, payload, audience, language, transliterate):
        self.payloads.append(deepcopy(payload))
        self.modes.append((language, transliterate))
        return b"%PDF-" + audience.encode()


async def approved_export(uow, world):
    lists = Setlists(uow.store, world.admin)
    await lists.edit_songs(world.group.id, world.concert.id, 0, ["Комета", "2 мин", "Комета"])
    await lists.approve(world.group.id, world.concert.id, 1)
    snapshot, version, approved = await lists.read(world.group.id, world.concert.id)
    exports = Exports(uow.store, world.admin, -100)
    return exports, await exports.create(
        world.group.id,
        world.concert.id,
        snapshot,
        version,
        approved=approved,
        private=False,
        back="setlist",
    )


async def test_lighting_refresh_keeps_approved_timing_and_cached_files(engine, world):
    async with PostgresUnitOfWork(engine) as uow:
        exports, source = await approved_export(uow, world)
        renderer = Renderer()
        await exports.files(source.id, "all", "en", False, renderer)
        cached = await uow.store.find(ExportFile, export_id=source.id)
        original = deepcopy(source.payload)
        await Catalog(uow.store, world.admin).save(
            world.group.id,
            {
                "title": "Новое название",
                "duration_seconds": 500,
                "bpm": 130,
                "lights": "синий",
                "comment": "Новый комментарий",
            },
            world.song.id,
            1,
        )
        renderer = Renderer()
        await exports.files(source.id, "all", "en", False, renderer)
        musicians, lighting = renderer.payloads
        for payload in (musicians, lighting):
            items = payload["snapshot"]["blocks"][0]["items"]
            assert items[0]["title"] == "Комета" and items[0]["duration_seconds"] == 218
            assert items[1]["kind"] == "pause" and items[1]["duration_seconds"] == 120
            assert items[2]["song_id"] == items[0]["song_id"]
        assert lighting["snapshot"]["blocks"][0]["items"][0]["bpm"] == 130
        assert lighting["snapshot"]["blocks"][0]["items"][0]["lights"] == "синий"
        assert musicians["snapshot"]["blocks"][0]["items"][0]["bpm"] == 110
        assert source.payload == original
        assert await uow.store.find(ExportFile, export_id=source.id) == cached


async def test_export_rejects_draft_and_foreign_chat_owner_and_membership(engine, world):
    async with PostgresUnitOfWork(engine) as uow:
        exports, source = await approved_export(uow, world)
        for service in (
            Exports(uow.store, world.stranger, -100),
            Exports(uow.store, world.member, -200),
        ):
            with pytest.raises(AppError):
                await service.load(source.id)
        with pytest.raises(AppError, match="export_approved_only"):
            await exports.create(
                world.group.id,
                world.concert.id,
                source.payload["snapshot"],
                2,
                approved=False,
                private=True,
                back="setlist",
            )


async def test_repeated_export_reuses_existing_bytes(engine, world):
    async with PostgresUnitOfWork(engine) as uow:
        exports, source = await approved_export(uow, world)
        renderer = Renderer()
        first = await exports.files(source.id, "lights", "ru", False, renderer)
        second = await exports.files(source.id, "lights", "ru", False, renderer)
        assert first == second and len(renderer.payloads) == 1


async def test_pdf_language_controls_transliteration_and_normalizes_old_buttons(engine, world):
    async with PostgresUnitOfWork(engine) as uow:
        exports, source = await approved_export(uow, world)
        renderer = Renderer()
        english = await exports.files(source.id, "all", "en", False, renderer)
        assert renderer.modes == [("en", True), ("en", True)]
        assert [name for name, _ in english] == [
            "31-12-2026 Коллектив А — Новый год — for musicians — v2.pdf",
            "31-12-2026 Коллектив А — Новый год — for lighting — v2.pdf",
        ]
        # The old explicit flag resolves to the same cache entry for each language.
        assert await exports.files(source.id, "all", "en", True, renderer) == english
        russian = await exports.files(source.id, "all", "ru", True, renderer)
        assert renderer.modes[-2:] == [("ru", False), ("ru", False)]
        assert [name for name, _ in russian] == [
            "31-12-2026 Коллектив А — Новый год — для музыкантов — v2.pdf",
            "31-12-2026 Коллектив А — Новый год — для световика — v2.pdf",
        ]
        assert await exports.files(source.id, "all", "ru", False, renderer) == russian
        assert len(renderer.payloads) == 4


def test_export_filename_omits_empty_title_and_sanitizes_path_characters():
    payload = {
        "group_name": 'Север/Юг "\u0000.."',
        "concert_title": "",
        "concert_date": "2026-07-24",
        "version": 4,
    }
    assert export_filename(payload, "musicians", "ru") == (
        "24-07-2026 Север Юг — для музыкантов — v4.pdf"
    )
    long = export_filename(
        {**payload, "group_name": "А" * 130, "concert_title": "B" * 120}, "lights", "ru"
    )
    assert len(long) <= 180 and len(long.encode()) <= 255
    assert long.startswith("24-07-2026 А") and long.endswith("для световика — v4.pdf")


async def test_export_menu_has_only_language_toggle(engine, world):
    from setlist_bot.transport.controller import Controller

    async with PostgresUnitOfWork(engine) as uow:
        _, source = await approved_export(uow, world)
        controller = Controller(uow.store, world.admin, -100, private=False)
        russian = await controller.execute(f"export_menu {source.id.hex}")
        assert not any("Транслитерация" in label for label, _ in russian.buttons)
        english_action = next(
            action for label, action in russian.buttons if label.startswith("Язык PDF:")
        )
        english = await controller.execute(english_action)
        assert any(label == "Язык PDF: EN" for label, _ in english.buttons)
        assert all(
            action.endswith(" en 1")
            for _, action in english.buttons
            if action.startswith("export_file ")
        )
        russian_action = next(
            action for label, action in english.buttons if label.startswith("Язык PDF:")
        )
        russian = await controller.execute(russian_action)
        assert all(
            action.endswith(" ru 0")
            for _, action in russian.buttons
            if action.startswith("export_file ")
        )


async def test_new_layout_regenerates_export_without_overwriting_old_pdf(engine, world):
    async with PostgresUnitOfWork(engine) as uow:
        exports, source = await approved_export(uow, world)
        source.payload = {**source.payload, "layout_version": LAYOUT_VERSION - 1}
        await uow.store.flush()
        original = ExportFile(
            export_id=source.id,
            audience="musicians",
            language="ru",
            transliterate=False,
            filename="old.pdf",
            content=b"%PDF-old",
        )
        uow.store.add(original)
        renderer = Renderer()
        files = await exports.files(source.id, "musicians", "ru", False, renderer)
        assert files[0][1] != original.content
        assert renderer.payloads[0]["layout_version"] == LAYOUT_VERSION
        assert source.payload["layout_version"] == LAYOUT_VERSION - 1
        assert original.content == b"%PDF-old"
