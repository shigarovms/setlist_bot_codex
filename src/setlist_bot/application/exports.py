import asyncio
import re
from copy import deepcopy
from datetime import date, timedelta
from typing import Any, Literal, Protocol
from uuid import UUID

from setlist_bot.application.groups import Groups
from setlist_bot.application.ports import Store
from setlist_bot.application.setlists import Setlists
from setlist_bot.application.workspace_gigs import WorkspaceGigs
from setlist_bot.domain.concerts import date_label
from setlist_bot.domain.entities import (
    ChatBinding,
    Concert,
    ExportFile,
    ExportSnapshot,
    Group,
    PdfBackground,
    Song,
    User,
    now,
)
from setlist_bot.domain.export_settings import (
    BackgroundStyle,
    group_export,
    settings,
    workspace_settings,
)
from setlist_bot.domain.rules import flat_content, is_pause, require

Audience = Literal["musicians", "lights"]
LAYOUT_VERSION = 12
FILENAME_AUDIENCE = {
    "ru": {"musicians": "для музыкантов", "lights": "для световика"},
    "en": {"musicians": "for musicians", "lights": "for lighting"},
}


def export_filename(payload: dict[str, Any], audience: Audience, language: str) -> str:
    def safe_part(value: str) -> str:
        clean = " ".join(re.sub(r'[<>:"/\\|?*\x00-\x1f\x7f]', " ", value).split())
        return clean[:64].encode()[:84].decode("utf-8", errors="ignore").strip(" .")

    band = safe_part(payload["group_name"]) or ("Коллектив" if language == "ru" else "Band")
    title = safe_part(payload["concert_title"])
    day = date.fromisoformat(payload["concert_date"]).strftime("%d-%m-%Y")
    details = " — ".join(
        part
        for part in (title, FILENAME_AUDIENCE[language][audience], f"v{payload['version']}")
        if part
    )
    return f"{day} {band} — {details}.pdf"


def export_audiences(audience: str) -> tuple[Audience, ...]:
    require(audience in ("musicians", "lights", "all"), "input")
    if audience == "all":
        return ("musicians", "lights")
    return ("musicians",) if audience == "musicians" else ("lights",)


class PdfRenderer(Protocol):
    def render(
        self, payload: dict[str, Any], audience: Audience, language: str, transliterate: bool
    ) -> bytes: ...


class PdfPreviewer(Protocol):
    def preview(
        self, payload: dict[str, Any], audiences: tuple[Audience, ...], language: str
    ) -> dict[str, Any]: ...


class Exports:
    def __init__(
        self,
        store: Store,
        user: User,
        chat_id: int,
        *,
        bot_username: str = "",
        invitation_id: UUID | None = None,
    ) -> None:
        self.store, self.user, self.chat_id = store, user, chat_id
        self.bot_username = bot_username
        self.invitation_id = invitation_id

    def hide_header(self, group_id: UUID) -> bool:
        return group_export(self.user.export_settings, group_id).get("hide_header") is True

    async def event(self, group_id: UUID, concert_id: UUID) -> tuple[Group, Concert]:
        if self.invitation_id is not None:
            scope = await WorkspaceGigs(self.store, self.user).confirmed(self.invitation_id)
            require(scope.group.id == group_id and scope.event.id == concert_id, "forbidden")
            return scope.group, scope.event
        group = await Groups(self.store, self.user).access(group_id)
        await Setlists(self.store, self.user).load(group_id, concert_id)
        return group, await self.store.get(Concert, concert_id)

    async def lighting_snapshot(self, group_id: UUID, snapshot: dict[str, Any]) -> dict[str, Any]:
        result = flat_content(snapshot)
        identifiers = {
            UUID(item["song_id"])
            for block in result["blocks"]
            for item in block["items"]
            if not is_pause(item)
        }
        songs = {
            str(song.id): song
            for song in await self.store.get_many(Song, identifiers)
            if song.group_id == group_id
        }
        # RU: Меняем лишь служебные поля света, сохраняя утверждённые названия и время.
        # EN: Overlay lighting metadata only; approved names, timing and order remain frozen.
        for block in result["blocks"]:
            for item in block["items"]:
                if is_pause(item):
                    continue
                song = songs.get(item["song_id"])
                require(song is not None, "not_found")
                assert song is not None
                for field in ("bpm", "lights", "comment"):
                    item[field] = getattr(song, field)
        return result

    async def create(
        self,
        group_id: UUID,
        concert_id: UUID,
        snapshot: dict[str, Any],
        version: int,
        *,
        approved: bool,
        private: bool,
        back: str,
        reuse: bool = False,
        appearance: dict[str, Any] | None = None,
        background: UUID | None = None,
        background_style: BackgroundStyle | None = None,
        hide_header: bool | None = None,
    ) -> ExportSnapshot:
        require(approved, "export_approved_only")
        require(self.invitation_id is None or private, "forbidden")
        group, concert = await self.event(group_id, concert_id)
        require(any(block["items"] for block in snapshot["blocks"]), "export_empty")
        export = ExportSnapshot(
            group_id=group_id,
            concert_id=concert_id,
            chat_id=self.chat_id,
            owner_id=self.user.id if private else None,
            group_epoch=group.lifecycle_version,
            concert_epoch=concert.lifecycle_version,
            expires_at=now() + timedelta(days=30),
            payload={
                "group_name": group.name,
                "concert_date": concert.date.isoformat(),
                "concert_label": date_label(concert.date, group.language),
                "city": concert.city,
                "extra_info": concert.extra_info,
                "performance_duration_seconds": concert.performance_duration_seconds,
                "settings": workspace_settings(self.user.export_settings, group_id)
                if appearance is None
                else settings(appearance),
                "layout_version": LAYOUT_VERSION,
                "hide_header": self.hide_header(group_id) if hide_header is None else hide_header,
                "bot_username": self.bot_username,
                "concert_title": concert.title,
                "version": version,
                "approved": approved,
                "snapshot": deepcopy(snapshot),
                "lighting_snapshot": await self.lighting_snapshot(group_id, snapshot),
                "back": back,
                "language": group.language,
                **({"invitation_id": str(self.invitation_id)} if self.invitation_id else {}),
                **(
                    {"background": str(background), "background_style": background_style}
                    if background is not None
                    else {}
                ),
            },
        )
        if reuse:
            matches = await self.store.find(
                ExportSnapshot,
                group_id=group_id,
                concert_id=concert_id,
                chat_id=self.chat_id,
                owner_id=export.owner_id,
                group_epoch=export.group_epoch,
                concert_epoch=export.concert_epoch,
                payload=export.payload,
            )
            for match in matches:
                if match.expires_at > now():
                    return match
        self.store.add(export)
        return export

    async def configured(self, source: ExportSnapshot) -> ExportSnapshot:
        """RU: Получить снимок для текущего оформления и световых полей.

        Старые PDF могли уже распечатать. Поэтому нельзя менять их байты на месте:
        при изменении входных данных создаём или повторно используем другой снимок.
        Его ID входит в уникальный ключ кеша файлов вместе с видом PDF и языком.
        EN: Resolve typography and lighting changes to another immutable snapshot.
        Reuse an equivalent snapshot when possible; never mutate printed PDF bytes.
        """
        config = workspace_settings(self.user.export_settings, source.group_id)
        hide_header = self.hide_header(source.group_id)
        lighting = await self.lighting_snapshot(source.group_id, source.payload["snapshot"])
        current_concert = await self.store.get(Concert, source.concert_id)
        if (
            source.payload.get("settings") == config
            and source.payload.get("layout_version") == LAYOUT_VERSION
            and source.payload.get("hide_header") == hide_header
            and source.payload.get("bot_username") == self.bot_username
            and source.payload.get("lighting_snapshot") == lighting
            and source.payload.get("concert_date") == current_concert.date.isoformat()
            and source.payload.get("performance_duration_seconds")
            == current_concert.performance_duration_seconds
        ):
            return source
        # RU: Старое меню может многократно запросить те же обновлённые поля.
        # Ищем уже созданный неизменяемый снимок: PDF не пересобирается на каждый клик.
        # EN: Reuse an equivalent immutable snapshot requested from a stale menu.
        # Never overwrite old PDF bytes: they may already have been printed.
        payload = {
            **deepcopy(source.payload),
            "settings": config,
            "layout_version": LAYOUT_VERSION,
            "hide_header": hide_header,
            "bot_username": self.bot_username,
            "lighting_snapshot": lighting,
            "concert_date": current_concert.date.isoformat(),
            "concert_label": date_label(current_concert.date, source.payload.get("language", "ru")),
            "performance_duration_seconds": current_concert.performance_duration_seconds,
        }
        candidates = await self.store.find(
            ExportSnapshot,
            group_id=source.group_id,
            concert_id=source.concert_id,
            chat_id=source.chat_id,
            owner_id=source.owner_id,
            payload=payload,
        )
        for candidate in candidates:
            if candidate.expires_at > now():
                return candidate
        result = ExportSnapshot(
            group_id=source.group_id,
            concert_id=source.concert_id,
            chat_id=source.chat_id,
            owner_id=source.owner_id,
            group_epoch=source.group_epoch,
            concert_epoch=source.concert_epoch,
            expires_at=source.expires_at,
            payload=payload,
        )
        self.store.add(result)
        return result

    async def load(self, export_id: UUID) -> ExportSnapshot:
        export = await self.store.get(ExportSnapshot, export_id)
        require(export.chat_id == self.chat_id, "not_found")
        require(export.owner_id is None or export.owner_id == self.user.id, "not_found")
        require(export.expires_at > now(), "export_expired")
        require(export.payload.get("approved") is True, "export_approved_only")
        require(
            export.payload.get("invitation_id")
            == (str(self.invitation_id) if self.invitation_id else None),
            "not_found",
        )
        group, concert = await self.event(export.group_id, export.concert_id)
        require(
            export.group_epoch == group.lifecycle_version
            and export.concert_epoch == concert.lifecycle_version,
            "export_expired",
        )
        if export.owner_id is None:
            bindings = await self.store.find(ChatBinding, chat_id=self.chat_id)
            require(bool(bindings) and bindings[0].group_id == export.group_id, "not_found")
        return export

    async def files(
        self,
        export_id: UUID,
        audience: str,
        language: str,
        transliterate: bool,
        renderer: PdfRenderer,
        *,
        refresh_appearance: bool = True,
    ) -> list[tuple[str, bytes]]:
        require(audience in ("musicians", "lights", "all") and language in ("ru", "en"), "input")
        # RU: Один выбор языка управляет также алфавитом, включая старые кнопки.
        # EN: Normalize before cache lookup; preserve immutable previously generated files.
        transliterate = language == "en"
        export = await self.load(export_id)
        if refresh_appearance:
            export = await self.configured(export)
        from setlist_bot.application.ux import milestone

        milestone("pdf_requested", export.concert_id, {"group_id": str(export.group_id)})
        result = []
        for target in export_audiences(audience):
            existing = await self.store.find(
                ExportFile,
                export_id=export.id,
                audience=target,
                language=language,
                transliterate=transliterate,
            )
            if existing:
                result.append((existing[0].filename, existing[0].content))
                continue
            payload = deepcopy(export.payload)
            if target == "musicians" and payload.get("background"):
                background = await self.store.get(PdfBackground, UUID(payload["background"]))
                require(background.group_id == export.group_id, "not_found")
                payload["background_image"] = background.content
            if target == "lights":
                payload["snapshot"] = payload["lighting_snapshot"]
            content = await asyncio.to_thread(
                renderer.render, payload, target, language, transliterate
            )
            name = export_filename(export.payload, target, language)
            self.store.add(
                ExportFile(
                    export_id=export.id,
                    audience=target,
                    language=language,
                    transliterate=transliterate,
                    filename=name,
                    content=content,
                )
            )
            result.append((name, content))
        return result
