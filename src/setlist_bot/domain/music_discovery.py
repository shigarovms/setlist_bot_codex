"""RU: Нормализация внешнего каталога. EN: Pure, conservative metadata merging."""

import re
import unicodedata
from collections.abc import Iterable
from typing import Any
from urllib.parse import urlparse
from uuid import UUID

from setlist_bot.domain.rules import AppError, normalize

MAX_TRACKS = 500
PAGE_SIZE = 20
MUSIC_CACHE_PREFIX = "public-v2:"
FEATURED = re.compile(r"\(\s*feat\b[^)]*\)|\[\s*feat\b[^\]]*\]", re.IGNORECASE)
QUALIFIER = re.compile(r"\([^()]*\)|\[[^\[\]]*\]")
BRACKETS = str.maketrans("", "", "()[]")


def query_target(value: str) -> tuple[str, str]:
    """Validate URLs before scheduling. Never let user input become an HTTP host."""
    if not re.match(r"https?://", value, re.I):
        if "://" in value:
            raise AppError("music_bad_link")
        return "name", value
    try:
        parsed = urlparse(value)
        host, port = parsed.hostname, parsed.port
    except ValueError:
        raise AppError("music_bad_link") from None
    if parsed.scheme != "https" or parsed.username or parsed.password or port is not None:
        raise AppError("music_bad_link")
    path = parsed.path.rstrip("/")
    if host == "music.apple.com" and re.search(r"/artist/(?:[^/]+/)?\d+$", path):
        return "apple", path.rsplit("/", 1)[-1]
    if host == "musicbrainz.org" and re.fullmatch(r"/artist/[a-fA-F0-9-]{36}", path):
        try:
            return "mb", str(UUID(path.rsplit("/", 1)[-1]))
        except ValueError:
            raise AppError("music_bad_link") from None
    if host == "open.spotify.com" and re.fullmatch(
        r"/(?:intl-[a-z]+/)?artist/[A-Za-z0-9]{22}", path
    ):
        return "web", "https://open.spotify.com/artist/" + path.rsplit("/", 1)[-1]
    if host in ("music.yandex.ru", "music.yandex.com") and re.fullmatch(r"/artist/\d+", path):
        return "web", f"https://{host}{path}"
    raise AppError("music_bad_link")


def without_featured(title: str) -> str:
    """RU: Кредит остаётся в исходной таблице. EN: Clean only the catalog title."""
    return " ".join(FEATURED.sub("", title).split()) or title.strip()


def catalog_title(title: str) -> str:
    clean = title
    while (shorter := QUALIFIER.sub("", clean)) != clean:
        clean = shorter
    if clean != title:
        clean = re.sub(r"^\s*[-–—]\s+|\s+[-–—]\s*$", "", clean)
    return " ".join((clean.strip() or title).translate(BRACKETS).split())


def default_exclusions(rows: list[dict[str, Any]]) -> list[int]:
    kept = {index for index, _ in preferred_tracks(enumerate(rows), defaults=True)}
    return [index for index in range(len(rows)) if index not in kept]


def preferred_tracks(
    rows: Iterable[tuple[int, dict[str, Any]]], *, defaults: bool = False
) -> list[tuple[int, dict[str, Any]]]:
    groups: dict[str, list[tuple[int, dict[str, Any], bool]]] = {}
    for index, row in rows:
        title = catalog_title(row["title"])
        if title:
            plain = row["title"].translate(BRACKETS) == row["title"]
            groups.setdefault(normalize(title), []).append((index, {**row, "title": title}, plain))
    result = []
    for variants in groups.values():
        index, row, plain = max(
            variants, key=lambda variant: (variant[2], variant[1]["seconds"] or 0)
        )
        if plain or len(variants) == 1 or not defaults:
            result.append((index, row))
    return sorted(result, key=lambda variant: variant[0])


def title_key(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).casefold().replace("ё", "е")
    # RU: Имена приглашённых музыкантов бывают в названии или в исполнителях.
    # Пометки remix/live НЕ удаляем: это самостоятельные версии.
    # EN: Normalize featured credits, but retain actual version qualifiers.
    value = without_featured(value)
    return " ".join(re.sub(r"[^\w]+", " ", value).split())


def same_recording(left: dict[str, Any], right: dict[str, Any]) -> bool:
    return (
        title_key(left["title"]) == title_key(right["title"])
        and left.get("seconds") is not None
        and right.get("seconds") is not None
        and abs(left["seconds"] - right["seconds"]) <= 2
    )


def recording_index(rows: list[dict[str, Any]]) -> dict[str, set[int]]:
    index: dict[str, set[int]] = {}
    for row in rows:
        if row.get("seconds") is not None:
            index.setdefault(title_key(row["title"]), set()).add(row["seconds"])
    return index


def recording_known(row: dict[str, Any], index: dict[str, set[int]]) -> bool:
    seconds = row.get("seconds")
    return seconds is not None and any(
        abs(seconds - known) <= 2 for known in index.get(title_key(row["title"]), set())
    )


def merged_tracks(raw: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Never invent a missing duration/BPM or average contradictory BPM estimates."""
    groups: list[dict[str, Any]] = []
    by_title: dict[str, list[dict[str, Any]]] = {}
    for track in raw[:4000]:
        title = str(track.get("title", "")).strip()
        if not title or len(title) > 200:
            continue
        track = {**track, "title": title}
        key = title_key(title)
        candidates = by_title.get(key, [])
        matches = [
            row
            for row in candidates
            if row.get("seconds") is not None
            and track.get("seconds") is not None
            and abs(row["seconds"] - track["seconds"]) <= 2
        ]
        if not matches and track.get("source") == "MusicBrainz":
            matches = [
                row for row in candidates if row["seconds"] is None or track.get("seconds") is None
            ]
        if matches:
            row = matches[0]
            if (
                title.translate(BRACKETS) == title
                and row["title"].translate(BRACKETS) != row["title"]
            ):
                row["title"] = title
        elif len(groups) < MAX_TRACKS:
            row = {"title": title, "seconds": track.get("seconds"), "sources": [], "bpms": []}
            groups.append(row)
            by_title.setdefault(key, []).append(row)
        else:
            continue
        if track.get("seconds"):
            row["seconds"] = max(track["seconds"], row["seconds"] or 0)
        source = {"name": track.get("source", ""), "url": track.get("url", "")}
        if source not in row["sources"]:
            row["sources"].append(source)
        bpm = track.get("bpm")
        if isinstance(bpm, (float, int)) and 0 < bpm <= 1000 and same_recording(row, track):
            value = int(bpm + 0.5)
            if value not in row["bpms"]:
                row["bpms"].append(value)
    for row in groups:
        row["bpms"].sort()
        row["bpm"] = row["bpms"][0] if len(row["bpms"]) == 1 else None
    return sorted(groups, key=lambda row: title_key(row["title"]))
