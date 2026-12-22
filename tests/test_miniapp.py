import asyncio
import base64
import hashlib
import hmac
import importlib.util
import json
import secrets
import time
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlencode
from uuid import uuid4

import pytest
from aiohttp.test_utils import TestClient, TestServer
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from setlist_bot.application.miniapp import MiniDrafts
from setlist_bot.application.setlists import Setlists
from setlist_bot.application.staffing import Staffing
from setlist_bot.application.team import Team
from setlist_bot.domain.entities import (
    Concert,
    Confirmation,
    DeploymentIdentity,
    GigInvitation,
    Group,
    Membership,
    PdfBackground,
    PersonalDraft,
    PersonalInvitation,
    Revision,
    Submission,
    now,
)
from setlist_bot.domain.miniapp_auth import verify_init_data
from setlist_bot.domain.rules import AppError, totals
from setlist_bot.infrastructure.database import PostgresUnitOfWork
from setlist_bot.miniapp.app import ENGINE, create_app
from setlist_bot.miniapp.settings import MiniAppSettings
from setlist_bot.transport.i18n import tr
from setlist_bot.transport.telegram import Processor, keyboards

KEY = hmac.new(b"WebAppData", b"test-token-not-a-real-bot", hashlib.sha256).digest()


def signed(actor=1, **fields):
    data = {"auth_date": str(int(time.time())), "user": json.dumps({"id": actor}), **fields}
    check = "\n".join(f"{name}={value}" for name, value in sorted(data.items()))
    data["hash"] = hmac.new(KEY, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(data)


def settings(engine):
    return MiniAppSettings(
        database_url=engine.url.render_as_string(hide_password=False),
        expected_bot_id=1110437563,
        environment="sandbox",
        bot_username="botToPract696_bot",
        auth_key=base64.urlsafe_b64encode(KEY).decode(),
        public_base_url="https://example.org",
    )


async def session(engine, world, member=False):
    async with PostgresUnitOfWork(engine) as uow:
        service = MiniDrafts(uow.store, world.member if member else world.admin)
        row = await service.create(world.group.id, world.concert.id)
        state = await service.state(row.id)
    return row.id, state


def song(world, **fields):
    return {
        "kind": "song",
        "song_id": str(world.song.id),
        "version": world.song.version,
        "pause_before": None,
        **fields,
    }


def test_signed_telegram_identity_rejects_forgery_age_duplicate_and_group():
    assert verify_init_data(signed(), KEY) == 1
    for raw in (
        signed().replace("hash=", "hash=f"),
        signed(auth_date="1"),
        signed(auth_date=str(int(time.time()) + 60)),
        signed() + "&user=x",
        signed(user='{"id":true}'),
        signed(user='{"id":1,"is_bot":true}'),
        signed(chat_type="supergroup"),
        "",
        "user=broken",
        signed(user="[]"),
    ):
        with pytest.raises(AppError):
            verify_init_data(raw, KEY)
    with pytest.raises(AppError):
        verify_init_data(signed(), b"wrong bot")


async def test_save_uses_existing_private_draft_duplicates_pauses_and_idempotency(engine, world):
    identifier, initial = await session(engine, world)
    async with PostgresUnitOfWork(engine) as uow:
        revisions = await uow.store.find(Revision)
        before = await Setlists(uow.store, world.admin).read(world.group.id, world.concert.id)
        service = MiniDrafts(uow.store, world.admin)
        values = [
            song(world, pause_before=7),
            {"kind": "pause", "duration_seconds": 180},
            song(world),
            song(world, pause_before=0),
        ]
        request = str(uuid4())
        saved = await service.save(identifier, initial["version"], values, request)
        again = await service.save(identifier, initial["version"], values, request)
        assert saved == again and saved["version"] == initial["version"] + 1
        # Legacy lead-ins become explicit pauses through the existing normalizer.
        assert [entry["kind"] for entry in saved["entries"]] == [
            "pause",
            "song",
            "pause",
            "song",
            "song",
        ]
        private = await Setlists(uow.store, world.admin).read(
            world.group.id, world.concert.id, private=True
        )
        assert totals(private[0])[2] == 3 * 218 + 7 + 180
        assert (
            await Setlists(uow.store, world.admin).read(world.group.id, world.concert.id) == before
        )
        assert len(await uow.store.find(Revision)) == len(revisions)
        assert not await uow.store.find(Submission)
        assert len(await uow.store.find(PersonalDraft)) == 1
        assert await service.pause(identifier, "3") == 180
        assert await service.pause(identifier, "00:00:03") == 3
        with pytest.raises(AppError, match="conflict"):
            await service.save(identifier, initial["version"], values, str(uuid4()))
    async with PostgresUnitOfWork(engine) as uow:
        service = MiniDrafts(uow.store, world.admin)
        empty = await service.save(identifier, saved["version"], [], str(uuid4()))
        assert empty["entries"] == []


@pytest.mark.parametrize("same_request", [True, False])
async def test_simultaneous_saves_are_serialized_and_do_not_overwrite(engine, world, same_request):
    identifier, initial = await session(engine, world)
    request = str(uuid4())

    async def save(request_id):
        try:
            async with PostgresUnitOfWork(engine) as uow:
                return await MiniDrafts(uow.store, world.admin).save(
                    identifier, initial["version"], [song(world)], request_id
                )
        except AppError as exc:
            return exc.code

    results = await asyncio.gather(save(request), save(request if same_request else str(uuid4())))
    if same_request:
        assert results[0] == results[1]
    else:
        assert results.count("conflict") == 1
    async with PostgresUnitOfWork(engine) as uow:
        current = await MiniDrafts(uow.store, world.admin).state(identifier)
        assert current["version"] == initial["version"] + 1


@pytest.mark.usefixtures("invited_member")
@pytest.mark.parametrize("failure", ["owner", "role", "restricted", "epoch", "expired"])
async def test_every_operation_rechecks_owner_roles_lifecycle_and_expiry(engine, world, failure):
    identifier, _ = await session(engine, world, member=True)
    async with PostgresUnitOfWork(engine) as uow:
        if failure == "role":
            row = (await uow.store.find(Membership, user_id=world.member.id))[0]
            row.status = "pending"
        elif failure == "restricted":
            (await uow.store.get(Group, world.group.id)).admins_only_suggestions = True
        elif failure == "epoch":
            (await uow.store.get(Concert, world.concert.id)).lifecycle_version += 1
        elif failure == "expired":
            (await uow.store.get(Confirmation, identifier)).expires_at = now() - timedelta(
                seconds=1
            )
    async with PostgresUnitOfWork(engine) as uow:
        actor = world.admin if failure == "owner" else world.member
        with pytest.raises(AppError):
            await MiniDrafts(uow.store, actor).state(identifier)


@pytest.mark.parametrize("value", ["foreign", "version", "archived", "pause", "lead", "shape"])
async def test_catalog_and_input_validation_is_atomic(engine, world, value):
    from setlist_bot.domain.entities import Song

    identifier, initial = await session(engine, world)
    values = [song(world)]
    if value == "foreign":
        values[0]["song_id"] = str(world.other_song.id)
    elif value == "version":
        values[0]["version"] += 1
    elif value == "pause":
        values = [{"kind": "pause", "duration_seconds": True}]
    elif value == "lead":
        values[0]["pause_before"] = -1
    elif value == "shape":
        values = [None]
    elif value == "archived":
        async with PostgresUnitOfWork(engine) as uow:
            (await uow.store.get(Song, world.song.id)).archived = True
    async with PostgresUnitOfWork(engine) as uow:
        service = MiniDrafts(uow.store, world.admin)
        with pytest.raises(AppError):
            await service.save(identifier, initial["version"], values, str(uuid4()))
    async with PostgresUnitOfWork(engine) as uow:
        assert (await MiniDrafts(uow.store, world.admin).state(identifier))["entries"] == []


async def test_history_uses_latest_approval_per_past_performance_and_never_mutates(engine, world):
    async with PostgresUnitOfWork(engine) as uow:
        lists = Setlists(uow.store, world.admin)
        for when, titles in [
            (date(2026, 1, 1), ["Комета"]),
            (date(2026, 2, 1), ["Комета", "Комета"]),
        ]:
            event = await lists.create(world.group.id, when)
            _, version, _ = await lists.read(world.group.id, event.id)
            await lists.edit_songs(world.group.id, event.id, version, titles)
            _, version, _ = await lists.read(world.group.id, event.id)
            await lists.approve(world.group.id, event.id, version)
        # A later unapproved concert must not hide the two approved history entries.
        await lists.create(world.group.id, date(2026, 3, 1))
    identifier, initial = await session(engine, world)
    async with PostgresUnitOfWork(engine) as uow:
        service = MiniDrafts(uow.store, world.admin)
        recent, older = await service.history(identifier, 0), await service.history(identifier, 1)
        assert recent["count"] == 2 and len(recent["entries"]) == 2
        assert len(older["entries"]) == 1
        assert await service.state(identifier) == initial
        with pytest.raises(AppError, match="miniapp_no_history"):
            await service.history(identifier, 2)


@pytest.mark.usefixtures("invited_member")
async def test_http_origin_identity_conflict_headers_and_real_restricted_database_role(
    engine, world
):
    identifier, initial = await session(engine, world)
    async with PostgresUnitOfWork(engine) as uow:
        uow.store.add(DeploymentIdentity(bot_id=1110437563, environment="sandbox"))
        background = PdfBackground(group_id=world.group.id, name="Афиша", content=b"test")
        uow.store.add(background)
        await Team(uow.store, world.admin).invite(world.group.id, world.stranger.id, ["Световик"])
        link = PersonalInvitation(
            group_id=world.group.id,
            issuer_id=world.admin.id,
            recipient_id=world.stranger.id,
            reference="@light_guest",
            expires_at=now() + timedelta(days=7),
            group_epoch=0,
            roles=["Световик"],
        )
        uow.store.add(link)
        staffing = Staffing(uow.store, world.admin)
        guitar = await staffing.role(world.group.id, "Гитара")
        lineup = await staffing.template(
            world.group.id, "Дуэт", [{"role_id": str(guitar.id), "user_id": str(world.stranger.id)}]
        )
        booking = (
            await uow.store.find(
                GigInvitation,
                concert_id=world.concert.id,
                user_id=world.member.id,
                status="confirmed",
            )
        )[0]
        replacement = await Staffing(uow.store, world.member).request_replacement(booking.id)
    spec = importlib.util.spec_from_file_location(
        "miniapp_setup", Path(__file__).parents[1] / "scripts/setup-sandbox-miniapp.py"
    )
    setup = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(setup)
    role, password = "mini_test_" + uuid4().hex[:12], secrets.token_hex(32)
    setup.ROLE = role
    assert engine.url.database.endswith("_test")
    grants = setup.grants().replace(
        "ON DATABASE setlist_sandbox", f"ON DATABASE {engine.url.database}"
    )
    async with engine.begin() as connection:
        await connection.execute(text(f"CREATE ROLE {role} LOGIN PASSWORD '{password}'"))
        for statement in grants.split(";"):
            if statement.strip():
                await connection.execute(text(statement))
    config = settings(engine).model_copy(
        update={
            "database_url": engine.url.set(username=role, password=password).render_as_string(
                hide_password=False
            )
        }
    )
    app = create_app(config)
    headers = {"Authorization": "tma " + signed(), "Origin": config.public_base_url}
    try:
        async with TestClient(TestServer(app)) as client:
            invite = await client.get(
                "/miniapp/api/personal_invitation",
                params={"link": str(link.id)},
                headers={"Authorization": "tma " + signed(actor=3)},
            )
            assert invite.status == 200 and (await invite.json())["state"] == "claim"
            team_view = await client.get(
                "/miniapp/api/team",
                params={"band": str(world.group.id)},
                headers=headers,
            )
            assert team_view.status == 200
            assert (await team_view.json())["personal_links"][0]["link"] == str(link.id)
            response = await client.get("/miniapp/")
            html = await response.text()
            assert response.status == 200 and "telegram-web-app.js" in html
            _, early_script = html.split('<script id="initial-theme">', maxsplit=1)
            early_script, remaining = early_script.split("</script>", maxsplit=1)
            assert 'href="./style.css"' in remaining and "telegram-web-app.js" in remaining
            digest = base64.b64encode(hashlib.sha256(early_script.encode()).digest()).decode()
            assert response.headers["Cache-Control"] == "no-store"
            policy = response.headers["Content-Security-Policy"]
            assert "frame-ancestors" in policy and f"'sha256-{digest}'" in policy
            labels = await client.get("/miniapp/bot-labels-data.js")
            assert labels.status == 200 and labels.content_type == "text/javascript"
            words = json.loads(
                (await labels.text()).removeprefix("export const labels = ").rstrip(";")
            )
            for language in ("ru", "en"):
                assert words[language]["workspace-schedule"]["busyTitle"] == tr(
                    language, "staff_busy_menu"
                )
                assert words[language]["workspace-gigs"]["title"] == tr(language, "staff_my")
                assert words[language]["workspace-export"]["pdf"] == tr(language, "export_button")
            assert (await client.get("/miniapp/.env")).status == 404
            assert (await client.get("/healthz")).status == 200
            first_visit = {
                **headers,
                "Authorization": "tma "
                + signed(
                    start_param="ws_join_" + world.group.id.hex,
                    chat_type="supergroup",
                    user=json.dumps({"id": 101, "first_name": "Алекс"}),
                ),
            }
            band_scope = {"band": str(world.group.id)}
            form = await client.get(
                "/miniapp/api/onboarding", params=band_scope, headers=first_visit
            )
            assert form.status == 200, await form.text()
            assert (await form.json())["name"] == "Алекс"
            application = await client.post(
                "/miniapp/api/onboarding_action",
                json={
                    **band_scope,
                    "request": str(uuid4()),
                    "action": "join",
                    "name": "Алекс",
                    "roles": "Гитара",
                },
                headers=first_visit,
            )
            assert application.status == 200, await application.text()
            assert (await application.json())["status"] == "queued"
            queue = await client.get(
                "/miniapp/api/repertoire_proposals",
                params={"band": str(world.group.id)},
                headers=headers,
            )
            assert queue.status == 200 and (await queue.json())["proposals"] == []
            music = await client.get(
                "/miniapp/api/music_search", params={"band": str(world.group.id)}, headers=headers
            )
            assert music.status == 200 and (await music.json())["search"] is None
            query = {"session": str(identifier)}
            assert (await client.get("/miniapp/api/state", params=query)).status == 401
            assert (
                await client.get(
                    "/miniapp/api/state",
                    params=query,
                    headers={"Authorization": "tma " + signed(actor=2)},
                )
            ).status == 401
            response = await client.get("/miniapp/api/state", params=query, headers=headers)
            assert response.status == 200
            assert (await response.json())["version"] == initial["version"]
            shared = await client.get("/miniapp/api/draft_shared", params=query, headers=headers)
            assert shared.status == 200, await shared.text()
            base = await shared.json()
            shared_save = await client.post(
                "/miniapp/api/shared_action",
                json={
                    **query,
                    "action": "edit",
                    "version": base["version"],
                    "token": base["token"],
                    "entries": [song(world)],
                    "default_pause_seconds": 5,
                    "request_id": str(uuid4()),
                },
                headers=headers,
            )
            assert shared_save.status == 200 and (await shared_save.json())["status"] == "pending"
            payload = {
                **query,
                "version": initial["version"],
                "entries": [
                    song(world),
                    {"kind": "pause", "duration_seconds": 60, "pause_label": "Крабы"},
                ],
                "request_id": str(uuid4()),
                "default_pause_seconds": 30,
            }
            assert (
                await client.post(
                    "/miniapp/api/save",
                    json=payload,
                    headers={**headers, "Origin": "https://evil.example"},
                )
            ).status == 401
            response = await client.post("/miniapp/api/save", json=payload, headers=headers)
            assert response.status == 200, await response.text()
            saved = await response.json()
            assert saved["default_pause_seconds"] == 30
            assert saved["entries"][1]["pause_label"] == "Крабы"
            assert (
                await client.post("/miniapp/api/save", json=payload, headers=headers)
            ).status == 200
            payload["request_id"] = str(uuid4())
            response = await client.post("/miniapp/api/save", json=payload, headers=headers)
            assert response.status == 409 and "latest" in await response.json()
            payload["version"] = (await response.json())["latest"]["version"]
            payload["request_id"] = str(uuid4())
            published = await client.post("/miniapp/api/publish", json=payload, headers=headers)
            assert published.status == 200, await published.text()
            assert (await published.json())["status"] == "pending"
            status = await client.get("/miniapp/api/publication", params=query, headers=headers)
            assert status.status == 200 and (await status.json())["status"] == "pending"
            from test_miniapp_group import template

            launch_id = await template(engine, world)
            launched = await client.get(
                "/miniapp/api/launch",
                headers={
                    **headers,
                    "Authorization": "tma "
                    + signed(actor=2, chat_type="supergroup", start_param="sl_" + launch_id.hex),
                },
            )
            assert launched.status == 200, await launched.text()
            from test_miniapp_catalog import payload as catalog_payload

            read_song = await client.get(
                "/miniapp/api/song",
                params={**query, "song_id": str(world.song.id)},
                headers=headers,
            )
            assert read_song.status == 200 and (await read_song.json())["aliases"] == []
            queued_song = await client.post(
                "/miniapp/api/catalog_save",
                json={**query, **catalog_payload(world, create=True)},
                headers=headers,
            )
            assert queued_song.status == 200, await queued_song.text()
            song_status = await client.get(
                "/miniapp/api/catalog_status",
                params={**query, "request": (await queued_song.json())["request"]},
                headers=headers,
            )
            assert song_status.status == 200 and (await song_status.json())["status"] == "pending"
            band = {"band": str(world.group.id)}
            roster = await client.get(
                "/miniapp/api/performance_roster",
                params={**band, "performance": str(world.concert.id)},
                headers=headers,
            )
            assert roster.status == 200, await roster.text()
            slots = (await roster.json())["slots"]
            assert slots[0]["invitations"][0]["status"] == "confirmed"
            assert slots[0]["invitations"][0]["request"]["id"] == str(replacement.id)
            invite_id = slots[0]["invitations"][0]["id"]
            performer = {**headers, "Authorization": "tma " + signed(actor=2)}
            personal_card = await client.get(
                "/miniapp/api/gig_card", params={"invitation": invite_id}, headers=performer
            )
            assert personal_card.status == 200, await personal_card.text()
            assert (await personal_card.json())["invitation"]["status"] == "confirmed"
            personal_list = await client.get(
                "/miniapp/api/my_gigs", params={"section": "confirmed"}, headers=performer
            )
            assert personal_list.status == 200, await personal_list.text()
            assert (await personal_list.json())["invitations"][0]["id"] == invite_id
            schedule = await client.post("/miniapp/api/open_schedule", json={}, headers=performer)
            assert schedule.status == 200, await schedule.text()
            pending_busy = await client.post(
                "/miniapp/api/schedule_action",
                json={
                    **(await schedule.json()),
                    "action": "busy_list",
                    "request_id": str(uuid4()),
                },
                headers=performer,
            )
            assert pending_busy.status == 200 and (await pending_busy.json())["status"] == "pending"
            profile = await client.get("/miniapp/api/profile", headers=performer)
            assert profile.status == 200 and (await profile.json())["version"] == 0
            roles = await client.post(
                "/miniapp/api/profile_roles",
                json={"version": 0, "source": "звук"},
                headers=performer,
            )
            assert roles.status == 200 and (await roles.json())["roles"][0]["sound"]
            account = await client.post("/miniapp/api/open_account", json={}, headers=performer)
            assert account.status == 200, await account.text()
            account_data = await account.json()
            queued_profile = await client.post(
                "/miniapp/api/profile_action",
                json={
                    **account_data,
                    "action": "profile_save",
                    "version": 0,
                    "patch": {"name": "Сценическое имя"},
                    "request_id": str(uuid4()),
                },
                headers=performer,
            )
            assert queued_profile.status == 200, await queued_profile.text()
            assert (await queued_profile.json())["status"] == "pending"
            help_page = await client.get("/miniapp/api/help", headers=performer)
            assert help_page.status == 200 and len((await help_page.json())["topics"]) == 6
            for _ in range(2):
                unknown = await client.post(
                    "/miniapp/api/help_search",
                    json={"question": "Кто первым полетел на Марс?"},
                    headers=performer,
                )
                assert unknown.status == 200, await unknown.text()
                assert (await unknown.json())["kind"] == "unknown"
            support = await client.post(
                "/miniapp/api/support_submit",
                json={**account_data, "text": "Нужна помощь", "request_id": str(uuid4())},
                headers=performer,
            )
            assert support.status == 200 and (await support.json())["status"] == "pending"
            band_trash = await client.get("/miniapp/api/band_trash", headers=headers)
            assert band_trash.status == 200 and not (await band_trash.json())["bands"]
            shared = await client.post(
                "/miniapp/api/open_shared",
                json={**band, "performance": str(world.concert.id)},
                headers=headers,
            )
            assert shared.status == 200, await shared.text()
            removed = await client.post(
                "/miniapp/api/export_background_remove",
                json={**(await shared.json()), "background": str(background.id), "confirm": True},
                headers=headers,
            )
            assert removed.status == 200, await removed.text()
            team = await client.get("/miniapp/api/team", params=band, headers=headers)
            assert team.status == 200 and (await team.json())["admin"]
            template_card = await client.get(
                "/miniapp/api/staff_directory",
                params={**band, "section": "lineups", "record": str(lineup.id)},
                headers=headers,
            )
            assert template_card.status == 200, await template_card.text()
            assert (await template_card.json())["lineup"]["rows"][0]["suggested"] == "3"
            guest_headers = {**headers, "Authorization": "tma " + signed(actor=3)}
            inbox = await client.get("/miniapp/api/team_inbox", headers=guest_headers)
            assert inbox.status == 200
            invitation = (await inbox.json())["invitations"][0]
            personal = await client.post(
                "/miniapp/api/open_team_membership",
                json={"membership": invitation["id"]},
                headers=guest_headers,
            )
            assert personal.status == 200
            response = await client.post(
                "/miniapp/api/team_action",
                json={
                    **(await personal.json()),
                    "action": "respond",
                    "accept": True,
                    "version": invitation["version"],
                    "request_id": str(uuid4()),
                },
                headers=guest_headers,
            )
            assert response.status == 200 and (await response.json())["status"] == "pending"
            trash = await client.get("/miniapp/api/performance_trash", params=band, headers=headers)
            assert trash.status == 200 and (await trash.json())["performances"] == []
            scoped = await client.post("/miniapp/api/open_repertoire", json=band, headers=headers)
            assert scoped.status == 200
            band_settings = await client.get(
                "/miniapp/api/band_settings", params=band, headers=headers
            )
            assert band_settings.status == 200 and (await band_settings.json())["admin"]
            scoped_data = await scoped.json()
            saved_settings = await client.post(
                "/miniapp/api/band_settings_save",
                json={
                    **scoped_data,
                    "expected": {"setlist_style": "mono", "reminders_enabled": True},
                    "changes": {"setlist_style": "article", "reminders_enabled": False},
                    "request_id": str(uuid4()),
                },
                headers=headers,
            )
            assert (
                saved_settings.status == 200
                and (await saved_settings.json())["status"] == "pending"
            )
            queued_creation = await client.post(
                "/miniapp/api/performance_action",
                json={
                    **scoped_data,
                    "action": "create",
                    "quick": "05.06.2099  Летний концерт",
                    "request_id": str(uuid4()),
                },
                headers=headers,
            )
            assert (
                queued_creation.status == 200
                and (await queued_creation.json())["status"] == "pending"
            )
            for statement in (
                "SELECT text FROM outbox",
                "SELECT payload FROM outbox",
                "SELECT * FROM support_messages",
                "SELECT * FROM support_settings",
                "SELECT * FROM admin_sessions",
                "SELECT token_ciphertext FROM calendar_subscriptions",
                "SELECT token_hash FROM calendar_subscriptions",
                "SELECT * FROM busy_periods",
                "UPDATE setlists SET approved=true",
                "UPDATE submissions SET declined=true",
                "UPDATE concerts SET deleted_at=now()",
                "UPDATE lineup_templates SET slots='[]'",
                "UPDATE gig_slots SET required=false",
                "UPDATE staff_replacements SET status='approved'",
                "SELECT last_reminded_at FROM gig_invitations",
                "UPDATE songs SET title='bad'",
                "INSERT INTO song_aliases(id,group_id,song_id,title) "
                "SELECT id,group_id,id,'bad' FROM songs",
                "DELETE FROM song_aliases",
                "UPDATE catalog_proposals SET status='approved'",
                "UPDATE music_searches SET status='cancelled'",
                "UPDATE export_files SET filename='forbidden.pdf'",
                "UPDATE pdf_backgrounds SET name='forbidden'",
                "DELETE FROM pdf_backgrounds",
                "UPDATE memberships SET role='admin'",
                "UPDATE staff_contacts SET permanent=true",
                "UPDATE staff_roles SET name='forbidden'",
                "UPDATE groups SET name='forbidden'",
                "UPDATE groups SET owner_id=NULL",
                "UPDATE groups SET setlist_style='article'",
                "UPDATE groups SET admins_only_suggestions=true",
                "UPDATE groups SET language='en'",
                "UPDATE groups SET reminders_enabled=false",
                "UPDATE users SET profile='{}'",
                "UPDATE users SET export_settings='{}'",
                "UPDATE users SET language='en'",
                "DELETE FROM personal_drafts",
            ):
                async with app[ENGINE].connect() as connection:
                    with pytest.raises(DBAPIError):
                        await connection.execute(text(statement))
    finally:
        async with engine.begin() as connection:
            await connection.execute(text(f"DROP OWNED BY {role}"))
            await connection.execute(text(f"DROP ROLE {role}"))


async def test_third_input_method_is_a_real_private_webapp_button(engine, world):
    processor = Processor(engine, miniapp_public_base_url="https://example.org")
    await processor.process(0, 1, 1, f"/use_group {world.group.id}", private=True)
    await processor.process(1, 1, 1, f"/use_concert {world.concert.id}", private=True)
    response = await processor.process(2, 1, 1, "/suggestion", private=True)
    assert len(response.web_apps) == 1
    markup = [value async for value in keyboards(response.buttons, web_apps=response.web_apps)][0]
    web_buttons = [b for row in markup.inline_keyboard for b in row if b.web_app]
    assert len(web_buttons) == 1 and "/miniapp/#session=" in web_buttons[0].web_app.url
    await processor.process(3, 1, -100, f"/use_concert {world.concert.id}", private=False)
    public = await processor.process(4, 1, -100, "/suggestion", private=False)
    assert not public.web_apps
