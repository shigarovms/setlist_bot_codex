"""Create and read owner-bound copies of the bot's approved PDF exports."""

import asyncio
from typing import Any
from uuid import UUID

from setlist_bot.application.exports import Exports, PdfPreviewer, PdfRenderer, export_audiences
from setlist_bot.application.ports import Store
from setlist_bot.application.setlists import Setlists
from setlist_bot.application.workspace_gigs import WorkspaceGigs
from setlist_bot.domain.entities import ExportFile, Membership, PdfBackground, Revision, User
from setlist_bot.domain.export_settings import (
    BACKGROUND_COLORS,
    FONTS,
    MAX_TARGET_PAGES,
    background_style,
    group_export,
    profile_settings,
    remember_export,
    validated_settings,
    workspace_settings,
)
from setlist_bot.domain.rules import AppError, require


class WorkspaceExports:
    def __init__(
        self,
        store: Store,
        user: User,
        bot_username: str = "",
        *,
        invitation_id: UUID | None = None,
    ) -> None:
        self.store, self.user = store, user
        self.lists = Setlists(store, user)
        self.gigs = WorkspaceGigs(store, user)
        self.invitation_id = invitation_id
        self.exports = Exports(
            store, user, user.telegram_id, bot_username=bot_username, invitation_id=invitation_id
        )

    @staticmethod
    def command(payload: dict[str, Any]) -> dict[str, Any]:
        action = payload.get("action")
        require(action in ("generate", "settings"), "input")
        if action == "settings":
            return {"action": action, "settings": validated_settings(payload.get("settings"))}
        language, audience, version = (
            payload.get(key) for key in ("language", "audience", "version")
        )
        require(language in ("ru", "en") and audience in ("lights", "musicians", "all"), "input")
        delivery = payload.get("delivery", "download")
        require(delivery in ("download", "telegram", "preview"), "input")
        require(type(version) is int and version > 0, "input")
        revision = payload.get("revision")
        require(revision is None or isinstance(revision, str), "input")
        background = payload.get("background") if audience != "lights" else None
        require(background is None or isinstance(background, str), "input")
        require("hide_header" not in payload or type(payload["hide_header"]) is bool, "input")
        return {
            "action": action,
            "language": language,
            "audience": audience,
            "delivery": delivery,
            "version": version,
            "revision": str(UUID(revision)) if revision is not None else None,
            "background": str(UUID(background)) if background is not None else None,
            **({"hide_header": payload["hide_header"]} if "hide_header" in payload else {}),
            **(
                {"background_style": background_style(payload.get("background_style"))}
                if background is not None
                else {}
            ),
            **(
                {"settings": validated_settings(payload["settings"])}
                if "settings" in payload
                else {}
            ),
        }

    async def options(self, group_id: UUID, concert_id: UUID) -> dict[str, Any]:
        group, _ = await self.exports.event(group_id, concert_id)
        saved = group_export(self.user.export_settings, group_id)
        backgrounds = await self.store.pdf_backgrounds(group_id)
        background = saved.get("background")
        can_upload = self.invitation_id is None and await self.store.exists(
            Membership, group_id=group_id, user_id=self.user.id, status="active", role="admin"
        )
        return {
            "settings": workspace_settings(self.user.export_settings, group_id),
            "fonts": FONTS,
            "language": saved.get("language", group.language),
            "audience": saved.get("audience", "musicians"),
            "max_pages": MAX_TARGET_PAGES,
            "backgrounds": [
                {"id": str(identifier), "name": name} for identifier, name in backgrounds
            ],
            "background_colors": BACKGROUND_COLORS,
            "background_style": background_style(saved.get("background_style")),
            "hide_header": self.exports.hide_header(group_id),
            "background": background
            if any(str(identifier) == background for identifier, _ in backgrounds)
            else None,
            "can_upload_background": can_upload,
        }

    async def background(self, group_id: UUID, data: dict[str, Any]) -> UUID | None:
        if data["audience"] == "lights" or not data.get("background"):
            return None
        identifier = UUID(data["background"])
        if not await self.store.exists(
            PdfBackground, id=identifier, group_id=group_id, deleted_at=None
        ):
            require(
                not await self.store.exists(PdfBackground, id=identifier, group_id=group_id),
                "pdf_background_removed",
            )
            raise AppError("not_found")
        return identifier

    async def _approved(
        self, group_id: UUID, concert_id: UUID, data: dict[str, Any]
    ) -> tuple[dict[str, Any], int]:
        current = None
        guest = None
        if self.invitation_id is not None:
            guest = await self.gigs.confirmed(self.invitation_id)
            require(
                guest.group.id == group_id
                and guest.event.id == concert_id
                and not data.get("revision"),
                "forbidden",
            )
        else:
            current = await self.lists.load(group_id, concert_id)
        if guest:
            snapshot, version, approved = await self.gigs.shared(guest)
            require(approved, "export_approved_only")
        elif data["revision"]:
            assert current is not None
            revision = await self.store.get(Revision, UUID(data["revision"]))
            require(
                revision.group_id == group_id and revision.setlist_id == current.id, "not_found"
            )
            require(revision.action == "approved", "export_approved_only")
            snapshot, version = revision.snapshot, revision.number
        else:
            snapshot, version, approved = await self.lists.read(group_id, concert_id)
            require(approved, "export_approved_only")
        require(version == data["version"], "conflict")
        require(any(block["items"] for block in snapshot["blocks"]), "export_empty")
        return snapshot, version

    async def preview(
        self, group_id: UUID, concert_id: UUID, data: dict[str, Any], renderer: PdfPreviewer
    ) -> dict[str, Any]:
        snapshot, _ = await self._approved(group_id, concert_id, data)
        await self.background(group_id, data)
        audiences = export_audiences(data["audience"])
        payload = {
            "snapshot": snapshot,
            "hide_header": data.get("hide_header", self.exports.hide_header(group_id)),
            "settings": data.get(
                "settings", workspace_settings(self.user.export_settings, group_id)
            ),
        }
        if "lights" in audiences:
            payload["lighting_snapshot"] = await self.exports.lighting_snapshot(group_id, snapshot)
        return await asyncio.to_thread(renderer.preview, payload, audiences, data["language"])

    async def apply(
        self, group_id: UUID, concert_id: UUID, data: dict[str, Any], renderer: PdfRenderer | None
    ) -> dict[str, Any]:
        if data["action"] == "settings":
            await self.exports.event(group_id, concert_id)
            # Older clients can still explicitly save the profile default.
            user = await self.store.get(User, self.user.id, lock=True)
            defaults = profile_settings(user.export_settings, data["settings"])
            if group_export(defaults, group_id):
                defaults = remember_export(defaults, group_id, settings=data["settings"])
            user.export_settings = defaults
            return {"settings": data["settings"]}
        snapshot, version = await self._approved(group_id, concert_id, data)
        background = await self.background(group_id, data)
        style = background_style(data.get("background_style")) if background is not None else None
        export = await self.exports.create(
            group_id,
            concert_id,
            snapshot,
            version,
            approved=True,
            private=True,
            back="workspace",
            reuse=True,
            appearance=data.get(
                "settings", workspace_settings(self.user.export_settings, group_id)
            ),
            background=background,
            background_style=style,
            hide_header=data.get("hide_header"),
        )
        await self.store.flush()
        assert renderer is not None
        await self.exports.files(
            export.id,
            data["audience"],
            data["language"],
            data["language"] == "en",
            renderer,
            refresh_appearance=False,
        )
        if data["delivery"] != "preview":
            # Delivery runs in the same savepoint. Failed sends roll back preferences too.
            user = await self.store.get(User, self.user.id, lock=True)
            changes = {
                "audience": data["audience"],
                "language": data["language"],
                "hide_header": export.payload["hide_header"],
            }
            if data["audience"] != "lights":
                changes["settings"] = export.payload["settings"]
                changes["background"] = str(background) if background is not None else None
                if style is not None:
                    changes["background_style"] = style
            user.export_settings = remember_export(user.export_settings, group_id, **changes)
        return {
            "export": str(export.id),
            "language": data["language"],
            "audience": data["audience"],
            "delivery": data.get("delivery", "download"),
        }

    async def downloads(
        self, group_id: UUID, concert_id: UUID, result: dict[str, Any], audience: str | None
    ) -> list[ExportFile]:
        require(result.get("status") == "saved" and bool(result.get("export")), "not_found")
        export = await self.exports.load(UUID(result["export"]))
        require(
            export.owner_id == self.user.id
            and export.group_id == group_id
            and export.concert_id == concert_id,
            "not_found",
        )
        if self.invitation_id is not None:
            guest = await self.gigs.confirmed(self.invitation_id)
            _, version, approved = await self.gigs.shared(guest)
            require(approved and version == export.payload["version"], "export_expired")
        language = result["language"]
        targets = export_audiences(result["audience"])
        if audience is not None:
            require(audience in targets, "not_found")
            targets = export_audiences(audience)
        files: list[ExportFile] = []
        for target in targets:
            matches = await self.store.find(
                ExportFile,
                export_id=export.id,
                audience=target,
                language=language,
                transliterate=language == "en",
            )
            require(bool(matches), "not_found")
            files.append(matches[0])
        return files
