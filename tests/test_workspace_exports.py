from io import BytesIO
from types import SimpleNamespace
from unittest.mock import AsyncMock
from urllib.parse import unquote
from uuid import UUID, uuid4

from aiogram.exceptions import TelegramForbiddenError
from aiogram.methods import SendDocument
from aiohttp.test_utils import TestClient, TestServer
from PIL import Image
from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas
from test_miniapp import settings
from test_repertoire_workspace_actions import get, headers, post
from test_repertoire_workspace_music import deliver_request
from test_workspace_shared_setlist import scope, setup_workspace

from setlist_bot.application.catalog import Catalog
from setlist_bot.application.setlists import Setlists
from setlist_bot.application.workspace_profile import WorkspaceProfile
from setlist_bot.domain.entities import ExportFile, ExportSnapshot, Membership, PdfBackground, User
from setlist_bot.infrastructure.database import PostgresUnitOfWork
from setlist_bot.infrastructure.pdf_pages import pdf_page_image
from setlist_bot.miniapp.app import create_app


def pdf_text(data):
    assert data.startswith(b"%PDF-")
    return "\n".join(page.extract_text() for page in PdfReader(BytesIO(data)).pages)


async def execute(client, engine, actor, session, data, *, ok=True):
    queued = await post(
        client, actor, "export_action", {**session, "request_id": str(uuid4()), **data}
    )
    assert await deliver_request(engine, queued["request"]) is ok
    return await get(client, actor, "catalog_status", **session, request=queued["request"])


async def test_workspace_exports_use_approved_snapshots_and_shared_settings(engine, world):
    await setup_workspace(engine, world)
    group_id, concert_id = world.group.id, world.concert.id
    async with PostgresUnitOfWork(engine) as uow:
        lists = Setlists(uow.store, world.admin)
        await lists.edit_songs(group_id, concert_id, 0, ["Комета", "2 мин", "Комета"])
        await lists.approve(group_id, concert_id, 1)
    query = scope(world)
    async with TestClient(TestServer(create_app(settings(engine), engine))) as client:
        actor = 2
        session = await post(client, actor, "open_shared", query)
        config = {"font": "serif", "size": 29, "align": "center"}
        await execute(client, engine, actor, session, {"action": "settings", "settings": config})
        assert (await get(client, actor, "export_options", **query))["settings"] == config
        async with PostgresUnitOfWork(engine) as uow:
            assert (await uow.store.get(User, world.member.id)).export_settings == config
        generate = {"action": "generate", "version": 2, "language": "ru", "audience": "musicians"}
        first = await execute(client, engine, actor, session, generate)
        params = {**session, "request": first["request"]}
        endpoint = "/miniapp/api/export_download"
        assert (await client.get(endpoint, params=params, headers=headers(1))).status == 401
        other = await post(client, 1, "open_shared", query)
        assert (
            await client.get(endpoint, params={**params, **other}, headers=headers(1))
        ).status == 403
        file = await client.get(endpoint, params=params, headers=headers(actor))
        assert file.status == 200 and file.content_type == "application/pdf"
        assert file.headers["Cache-Control"] == "no-store"
        disposition = file.headers["Content-Disposition"]
        assert unquote(disposition.split("filename*=UTF-8''")[1]) == (
            "31-12-2026 Коллектив А — Новый год — для музыкантов — v2.pdf"
        )
        original = await file.read()
        assert "Комета" in pdf_text(original)
        again = await execute(client, engine, actor, session, generate)
        assert again["export"] == first["export"]
        async with PostgresUnitOfWork(engine) as uow:
            snapshots = await uow.store.find(ExportSnapshot, owner_id=world.member.id)
            assert (
                len(snapshots) == 1
                and len(await uow.store.find(ExportFile, export_id=snapshots[0].id)) == 1
            )
            await Setlists(uow.store, world.admin).reopen(group_id, concert_id, 2)
            await Catalog(uow.store, world.admin).save(
                group_id,
                {"title": "Другой заголовок", "duration_seconds": 310, "bpm": 147, "lights": "red"},
                world.song.id,
                1,
            )
        denied = await execute(client, engine, actor, session, {**generate, "version": 3}, ok=False)
        assert denied["error"] == "export_approved_only"
        history = (await get(client, actor, "shared_history", **query))["variants"]
        revision = next(row for row in history if row["action"] == "approved")
        historical = await execute(
            client,
            engine,
            actor,
            session,
            {**generate, "revision": revision["id"], "audience": "all", "language": "en"},
        )
        contents = {}
        for target in ("musicians", "lights"):
            pdf = await client.get(
                endpoint,
                params={**session, "request": historical["request"], "audience": target},
                headers=headers(actor),
            )
            assert pdf.status == 200 and pdf.content_type == "application/pdf"
            suffix = "for musicians" if target == "musicians" else "for lighting"
            assert unquote(pdf.headers["Content-Disposition"]).endswith(f"— {suffix} — v2.pdf")
            contents[target] = pdf_text(await pdf.read())
        assert "Kometa" in contents["musicians"]
        assert "147" in contents["lights"] and "03:38" in contents["lights"]
        denied_file = await client.get(
            endpoint, params={**params, "audience": "lights"}, headers=headers(actor)
        )
        assert denied_file.status == 403
        still_published = await client.get(endpoint, params=params, headers=headers(actor))
        assert await still_published.read() == original
        async with PostgresUnitOfWork(engine) as uow:
            member = (await uow.store.find(Membership, group_id=group_id, user_id=world.member.id))[
                0
            ]
            member.status = "left"
        assert (await client.get(endpoint, params=params, headers=headers(actor))).status == 403


async def test_workspace_can_send_one_or_two_pdfs_to_the_authenticated_private_chat(engine, world):
    await setup_workspace(engine, world)
    async with PostgresUnitOfWork(engine) as uow:
        lists = Setlists(uow.store, world.admin)
        await lists.edit_songs(world.group.id, world.concert.id, 0, ["Комета"])
        await lists.approve(world.group.id, world.concert.id, 1)
    bot = SimpleNamespace(send_document=AsyncMock(), send_media_group=AsyncMock())
    async with TestClient(TestServer(create_app(settings(engine), engine))) as client:
        session = await post(client, 2, "open_shared", scope(world))
        options = await get(client, 2, "export_options", **scope(world))
        assert options["bot_url"] == "https://t.me/botToPract696_bot"
        payload = {
            **session,
            "action": "generate",
            "version": 2,
            "language": "ru",
            "delivery": "telegram",
            "chat_id": -100,
        }
        for audience in ("lights", "all"):
            command = {**payload, "request_id": str(uuid4()), "audience": audience}
            queued = await post(client, 2, "export_action", command)
            assert queued["status"] == "pending"
            assert await deliver_request(engine, queued["request"], bot=bot)
            result = await post(client, 2, "export_action", command)
            assert result["status"] == "saved" and result["delivery"] == "telegram"
    bot.send_document.assert_awaited_once()
    chat, upload = bot.send_document.await_args.args
    assert chat == 2 and upload.data.startswith(b"%PDF-")
    assert upload.filename.endswith("для световика — v2.pdf")
    bot.send_media_group.assert_awaited_once()
    chat, media = bot.send_media_group.await_args.args
    assert chat == 2 and len(media) == 2
    assert [document.type for document in media] == ["document", "document"]
    assert media[0].media.filename.endswith("для музыкантов — v2.pdf")
    assert media[1].media.filename == upload.filename
    assert all(document.media.data.startswith(b"%PDF-") for document in media)


async def test_pdf_background_page_is_shared_in_band_and_preview_matches_sent_pdf(engine, world):
    await setup_workspace(engine, world)
    async with PostgresUnitOfWork(engine) as uow:
        for group, concert in [(world.group, world.concert), (world.other, world.other_concert)]:
            lists = Setlists(uow.store, world.admin)
            await lists.edit_songs(
                group.id,
                concert.id,
                0,
                [(world.song if group.id == world.group.id else world.other_song).title],
            )
            await lists.approve(group.id, concert.id, 1)
    source = BytesIO()
    document = Canvas(source, pagesize=(210, 297))
    for color in ("red", "black"):
        document.setFillColor(color)
        document.rect(0, 0, 210, 297, fill=1)
        document.showPage()
    document.save()
    bot = SimpleNamespace(send_document=AsyncMock(), send_media_group=AsyncMock())
    query = scope(world)
    async with TestClient(TestServer(create_app(settings(engine), engine))) as client:
        admin = await post(client, 1, "open_shared", query)
        musician = await post(client, 2, "open_shared", query)
        inspect = "/miniapp/api/export_background_inspect"
        assert (
            await client.post(
                inspect,
                params=musician,
                data=source.getvalue(),
                headers=headers(2),
            )
        ).status == 403
        upload = await client.post(
            inspect, params=admin, data=source.getvalue(), headers=headers(1)
        )
        assert upload.status == 200 and await upload.json() == {"pages": 2}
        upload_id = str(uuid4())
        payload = {**admin, "name": "Чёрная афиша", "page": "2", "request_id": upload_id}
        endpoint = "/miniapp/api/export_background_save"
        invalid = await client.post(
            endpoint, params={**payload, "page": "3"}, data=source.getvalue(), headers=headers(1)
        )
        assert invalid.status == 400
        assert (await invalid.json())["error"] == "pdf_background_page"
        for _ in range(2):
            saved = await client.post(
                endpoint, params=payload, data=source.getvalue(), headers=headers(1)
            )
            assert saved.status == 200 and (await saved.json())["id"] == upload_id
        async with PostgresUnitOfWork(engine) as uow:
            [background] = await uow.store.find(PdfBackground, id=UUID(upload_id))
            assert Image.open(BytesIO(background.content)).getpixel((40, 40)) == (0, 0, 0)

        config = await get(client, 2, "export_options", **query)
        assert config["backgrounds"] == [{"id": upload_id, "name": "Чёрная афиша"}]
        assert not config["can_upload_background"] and config["background"] is None
        assert config["background_style"] == {"color": "black", "backing": True}
        generate = {
            "action": "generate",
            "version": 2,
            "language": "ru",
            "audience": "all",
            "background": upload_id,
            "background_style": {"color": "white", "backing": False},
            "hide_header": True,
        }
        await post(
            client,
            2,
            "export_preview",
            {**musician, **generate, "background_style": {"color": "red", "backing": False}},
            403,
        )
        other = await post(
            client,
            1,
            "open_shared",
            {"band": str(world.other.id), "performance": str(world.other_concert.id)},
        )
        foreign = await execute(
            client, engine, 1, other, {**generate, "delivery": "preview"}, ok=False
        )
        assert foreign["error"] == "not_found"
        preview = await execute(client, engine, 2, musician, {**generate, "delivery": "preview"})
        options = await get(client, 2, "export_options", **query)
        assert (
            options["background"] is None
            and options["background_style"] == config["background_style"]
            and not options["hide_header"]
        )
        params = {**musician, "request": preview["request"], "page": "1"}
        endpoint = "/miniapp/api/export_preview_page"
        assert (await client.get(endpoint, params=params, headers=headers(1))).status == 401
        pictures = {}
        for target in ("musicians", "lights"):
            result = await client.get(
                endpoint, params={**params, "audience": target}, headers=headers(2)
            )
            assert result.status == 200 and result.headers["X-PDF-Page-Count"] == "1"
            pictures[target] = await result.read()
            with Image.open(BytesIO(pictures[target])) as image:
                # The musician background is black all the way to the page edge.
                assert image.getpixel((1, 1))[0] == (0 if target == "musicians" else 255)

        sent = await post(
            client,
            2,
            "export_action",
            {**musician, **generate, "delivery": "telegram", "request_id": str(uuid4())},
        )
        assert await deliver_request(engine, sent["request"], bot=bot)
        options = await get(client, 2, "export_options", **query)
        assert options["background"] == upload_id
        assert options["background_style"] == generate["background_style"]
        assert options["hide_header"]
        recipient, uploads = bot.send_media_group.await_args.args
        assert recipient == 2
        assert all("Коллектив А" not in pdf_text(item.media.data) for item in uploads)
        assert {
            target: pdf_page_image(item.media.data, 1)
            for target, item in zip(("musicians", "lights"), uploads, strict=True)
        } == pictures

        lighting = await execute(
            client,
            engine,
            2,
            musician,
            {**generate, "audience": "lights", "background": str(uuid4())},
        )
        options = await get(client, 2, "export_options", **query)
        assert options["background"] == upload_id
        assert options["background_style"] == generate["background_style"]
        pdf = await client.get(
            "/miniapp/api/export_download",
            params={**musician, "request": lighting["request"]},
            headers=headers(2),
        )
        assert pdf_page_image(await pdf.read(), 1) == pictures["lights"]

        removal = {"background": upload_id, "confirm": True}
        await post(client, 2, "export_background_remove", {**musician, **removal}, 403)
        await post(client, 1, "export_background_remove", {**other, **removal}, 403)
        await post(
            client, 1, "export_background_remove", {**admin, **removal, "confirm": False}, 403
        )
        for _ in range(2):
            assert await post(client, 1, "export_background_remove", {**admin, **removal}) == {
                "id": upload_id
            }
        options = await get(client, 2, "export_options", **query)
        assert options["background"] is None and not options["backgrounds"]
        assert options["hide_header"]
        rejected = await execute(client, engine, 2, musician, generate, ok=False)
        assert rejected["error"] == "pdf_background_removed"
        previous = await client.get(
            endpoint, params={**params, "audience": "musicians"}, headers=headers(2)
        )
        assert previous.status == 200 and await previous.read() == pictures["musicians"]


async def test_only_successful_exports_remember_appearance_for_the_current_band(engine, world):
    await setup_workspace(engine, world)
    async with PostgresUnitOfWork(engine) as uow:
        lists = Setlists(uow.store, world.admin)
        await lists.edit_songs(world.group.id, world.concert.id, 0, ["Комета"] * 28)
        await lists.approve(world.group.id, world.concert.id, 1)
    chat = SimpleNamespace(send_document=AsyncMock(), send_media_group=AsyncMock())
    async with TestClient(TestServer(create_app(settings(engine), engine))) as client:
        target = scope(world)
        session = await post(client, 2, "open_shared", target)
        stored = (await get(client, 2, "export_options", **target))["settings"]
        assert stored["pages"] == "auto"
        appearance = {"font": "serif", "size": 24, "align": "center", "pages": 1}
        selected = {
            "version": 2,
            "language": "ru",
            "audience": "all",
            "settings": appearance,
        }
        preview = await post(client, 2, "export_preview", {**session, **selected})
        assert preview["page_counts"]["musicians"] == 1
        assert preview["font_size"] < 24 and preview["recommended_pages"] > 1
        async with PostgresUnitOfWork(engine) as uow:
            assert not await uow.store.find(ExportSnapshot)
            assert not await uow.store.find(ExportFile)
        assert (await get(client, 2, "export_options", **target))["settings"] == stored
        download = await execute(client, engine, 2, session, {**selected, "action": "generate"})
        options = await get(client, 2, "export_options", **target)
        assert options["settings"] == appearance and options["audience"] == "all"
        for audience, pages in preview["page_counts"].items():
            file = await client.get(
                "/miniapp/api/export_download",
                params={**session, "request": download["request"], "audience": audience},
                headers=headers(2),
            )
            assert file.status == 200
            assert len(PdfReader(BytesIO(await file.read())).pages) == pages
        send = {
            **session,
            **selected,
            "action": "generate",
            "delivery": "telegram",
            "request_id": str(uuid4()),
            "audience": "musicians",
        }
        queued = await post(client, 2, "export_action", send)
        assert await deliver_request(engine, queued["request"], bot=chat)
        chat.send_document.assert_awaited_once()
        _, upload = chat.send_document.await_args.args
        pdf = PdfReader(BytesIO(upload.data))
        sizes = []
        pdf.pages[0].extract_text(visitor_text=lambda _v, _cm, _tm, _f, size: sizes.append(size))
        assert max(sizes) == preview["font_size"]
        assert (await get(client, 2, "export_options", **target))["audience"] == "musicians"
        assert (await get(client, 1, "export_options", **target))["settings"] == stored
        assert (await get(client, 2, "export_options", **target))["settings"] == appearance
        await post(client, 1, "export_preview", {**session, **selected}, 401)
        await post(client, 2, "export_preview", {**session, **selected, "version": 1}, 409)


async def test_workspace_reports_unavailable_chat_and_can_retry_with_a_download(engine, world):
    await setup_workspace(engine, world)
    async with PostgresUnitOfWork(engine) as uow:
        lists = Setlists(uow.store, world.admin)
        await lists.edit_songs(world.group.id, world.concert.id, 0, ["Комета"])
        await lists.approve(world.group.id, world.concert.id, 1)
    blocked = TelegramForbiddenError(
        method=SendDocument(chat_id=2, document="unused"), message="Test blocked chat"
    )
    bot = SimpleNamespace(
        send_document=AsyncMock(side_effect=blocked), send_media_group=AsyncMock()
    )
    async with TestClient(TestServer(create_app(settings(engine), engine))) as client:
        session = await post(client, 2, "open_shared", scope(world))
        payload = {"action": "generate", "version": 2, "language": "ru", "audience": "musicians"}
        queued = await post(
            client,
            2,
            "export_action",
            {
                **session,
                **payload,
                "request_id": str(uuid4()),
                "delivery": "telegram",
                "settings": {"font": "open", "align": "center", "size": 28},
            },
        )
        assert not await deliver_request(engine, queued["request"], bot=bot)
        result = await get(client, 2, "catalog_status", **session, request=queued["request"])
        assert result["status"] == "failed" and result["error"] == "export_chat_unavailable"
        assert (await get(client, 2, "export_options", **scope(world)))["settings"][
            "pages"
        ] == "auto"
        saved = await execute(client, engine, 2, session, {**payload, "delivery": "download"})
        assert saved["status"] == "saved"
        pdf = await client.get(
            "/miniapp/api/export_download",
            params={**session, "request": saved["request"]},
            headers=headers(2),
        )
        assert pdf.status == 200 and pdf.content_type == "application/pdf"


async def test_last_pdf_choice_is_personal_per_band_and_lights_preserve_typography(engine, world):
    await setup_workspace(engine, world)
    targets = [
        scope(world),
        {"band": str(world.other.id), "performance": str(world.other_concert.id)},
    ]
    async with PostgresUnitOfWork(engine) as uow:
        lists = Setlists(uow.store, world.admin)
        for group, concert, title in (
            (world.group, world.concert, "Комета"),
            (world.other, world.other_concert, "Чужая песня"),
        ):
            await lists.edit_songs(group.id, concert.id, 0, [title])
            await lists.approve(group.id, concert.id, 1)
    async with TestClient(TestServer(create_app(settings(engine), engine))) as client:
        manual = {"font": "open", "size": 22, "align": "center"}
        fitted = {"font": "serif", "size": 40, "align": "left", "pages": 1}
        first, second = [await post(client, 1, "open_shared", target) for target in targets]
        generate = {"action": "generate", "version": 2, "language": "en", "audience": "musicians"}
        await execute(client, engine, 1, first, {**generate, "settings": manual})
        assert (await get(client, 1, "export_options", **targets[1]))["settings"]["pages"] == "auto"
        await execute(client, engine, 1, second, {**generate, "settings": fitted, "language": "ru"})
        await execute(
            client, engine, 1, first, {**generate, "audience": "lights", "settings": fitted}
        )
        one, two = [await get(client, 1, "export_options", **target) for target in targets]
        assert (one["settings"], one["language"], one["audience"]) == (manual, "en", "lights")
        assert (two["settings"], two["language"], two["audience"]) == (fitted, "ru", "musicians")
        other_date = {**targets[0], "performance": str(world.concert2.id)}
        assert (await get(client, 1, "export_options", **other_date))["settings"] == manual
        assert (await get(client, 2, "export_options", **targets[0]))["settings"]["pages"] == "auto"
        profile = (await get(client, 1, "profile"))["pdf"]["settings"]
        assert profile["pages"] == "auto" and "by_group" not in profile
        async with PostgresUnitOfWork(engine) as uow:
            user = await uow.store.get(User, world.admin.id)
            await WorkspaceProfile(uow.store, user).apply(
                {"action": "pdf_settings", "expected": profile, "settings": fitted}
            )
            for export in await uow.store.find(ExportSnapshot, owner_id=user.id):
                assert "by_group" not in export.payload["settings"]
        assert (await get(client, 1, "export_options", **targets[0]))["settings"] == manual
