from typing import Any, TypedDict
from uuid import UUID

from setlist_bot.domain.rules import require

FONTS = {
    "noto": "Noto Sans",
    "open": "Open Sans",
    "dejavu": "DejaVu Sans",
    "liberation": "Liberation Sans",
    "helvetica": "Helvetica Bold",
    "serif": "Noto Serif",
}
DEFAULTS: dict[str, Any] = {"font": "noto", "size": 42, "align": "center"}
MAX_TARGET_PAGES = 200
MIN_SIZE = 12
MAX_SIZE = 42
BACKGROUND_COLORS = {
    "black": "#111111",
    "white": "#FFFFFF",
    "navy": "#15325C",
    "burgundy": "#822B41",
    "gold": "#875200",
}


class BackgroundStyle(TypedDict):
    color: str
    backing: bool


def background_style(value: Any = None) -> BackgroundStyle:
    if value is None:
        return {"color": "black", "backing": True}
    require(
        isinstance(value, dict)
        and set(value) == {"color", "backing"}
        and isinstance(value["color"], str)
        and value["color"] in BACKGROUND_COLORS
        and type(value["backing"]) is bool,
        "input",
    )
    return {"color": value["color"], "backing": value["backing"]}


def settings(value: dict[str, Any]) -> dict[str, Any]:
    result = {**DEFAULTS, **{key: value[key] for key in (*DEFAULTS, "pages") if key in value}}
    require(
        result["font"] in FONTS
        and result["size"] in range(MIN_SIZE, MAX_SIZE + 1)
        and result["align"] in ("left", "center"),
        "input",
    )
    if "pages" in result:
        pages = result["pages"]
        require(pages == "auto" or type(pages) is int and 1 <= pages <= MAX_TARGET_PAGES, "input")
    return result


def group_export(value: dict[str, Any], group_id: UUID) -> dict[str, Any]:
    return dict(value.get("by_group", {}).get(str(group_id), {}))


def workspace_settings(value: dict[str, Any], group_id: UUID | None = None) -> dict[str, Any]:
    if group_id is not None:
        saved = group_export(value, group_id)
        if "settings" in saved:
            return settings(saved["settings"])
    # Existing profiles store their defaults at the top level.
    defaults = {key: item for key, item in value.items() if key != "by_group"}
    return settings(defaults or {"pages": "auto"})


def profile_settings(value: dict[str, Any], appearance: dict[str, Any]) -> dict[str, Any]:
    defaults = settings(appearance)
    if "by_group" in value:
        defaults["by_group"] = value["by_group"]
    return defaults


def remember_export(value: dict[str, Any], group_id: UUID, **changes: Any) -> dict[str, Any]:
    groups = dict(value.get("by_group", {}))
    groups[str(group_id)] = {**group_export(value, group_id), **changes}
    return {**value, "by_group": groups}


def validated_settings(value: Any) -> dict[str, Any]:
    require(
        isinstance(value, dict)
        and set(value) in ({"font", "size", "align"}, {"font", "size", "align", "pages"})
        and isinstance(value["font"], str)
        and type(value["size"]) is int,
        "input",
    )
    return settings(value)
