"""Parse song titles pasted into the draft editor."""

import re

from setlist_bot.domain.rules import AppError, require

MAX_PASTED_TEXT = 50_000
LIST_MARK = re.compile(r"^(?:\d+[.)](?:\s+|(?=[^\d\s]))|•\s*|[*–—-]\s+)")
COMMA_FIELD = re.compile(r'\s*+(?:"((?:[^"]|"")*)"|«([^»]*)»|((?!["«])[^,]*))\s*+(?:,|$)')


def pasted_titles(value: object) -> list[str]:
    if not isinstance(value, str) or len(value) > MAX_PASTED_TEXT or "\x00" in value:
        raise AppError("draft_paste_input")
    text = value.strip()
    lines = text.splitlines()
    parts = lines if len(lines) > 1 else comma_fields(text)
    titles = []
    for part in parts:
        title = LIST_MARK.sub("", part.strip()).strip()
        if len(lines) > 1 and (title[:1], title[-1:]) in {('"', '"'), ("«", "»")}:
            title = title[1:-1].strip()
        if title:
            titles.append(title)
    require(
        1 <= len(titles) <= 200 and all(len(title) <= 200 for title in titles),
        "draft_paste_input",
    )
    return titles


def comma_fields(text: str) -> list[str]:
    fields = []
    index = 0
    while index < len(text):
        match = COMMA_FIELD.match(text, index)
        if match is None:
            raise AppError("draft_paste_quotes")
        quoted, guillemets, plain = match.groups()
        fields.append(
            quoted.replace('""', '"') if quoted is not None else (guillemets or plain or "")
        )
        index = match.end()
    return fields
