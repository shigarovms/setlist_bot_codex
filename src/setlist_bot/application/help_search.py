"""Search hand-written instructions without persisting the question."""

import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from difflib import SequenceMatcher
from functools import cache
from pathlib import Path

from setlist_bot.domain.rules import require

QUESTION_LIMIT = 500
STOP_WORDS = frozenset(
    """
    как где можно ли мне у меня не я в из на о об по что почему для и или с к со
    хочу нужно надо мне это его её их есть было уже ещё теперь если после чтобы
    только одно один одна котором сейчас вообще пожалуйста помогите сделать бот новое новый
    how can could would should do does did i me my the a an to from in on at for
    is it and or with what where why please need want app bot
""".split()
)
SYNONYMS = (
    (r"\b(?:сет[\s-]*листы?\w*|set[\s-]*lists?)\b", "setlist"),
    (r"\b(?:mini[\s-]*app|мини[\s-]*апп\w*|мини[\s-]*приложени\w*)\b", "miniapp"),
    (r"\b(?:пдф|pdf)\b", "pdf"),
    (r"\b(?:звукар\w*|звукорежиссер\w*|sound\s+engineers?)\b", "soundengineer"),
    (r"\b(?:групп\w*|коллектив\w*|bands?)\b", "band"),
    (r"\b(?:выступлен\w*|концерт\w*|мероприяти\w*|gigs?|performances?|shows?|concerts?)\b", "gig"),
    (r"\b(?:приглас\w*|позва\w*|звать|invites?|inviting)\b", "invite"),
    (r"\b(?:команд\w*|teams?)\b", "team"),
)


def tokens(source: str) -> frozenset[str]:
    source = source.casefold().replace("ё", "е")
    for pattern, normalized in SYNONYMS:
        source = re.sub(pattern, normalized, source)
    return frozenset(token for token in re.findall(r"[^\W_]+", source) if token not in STOP_WORDS)


@dataclass(frozen=True)
class Article:
    key: str
    question: str
    answer: str
    aliases: tuple[str, ...]

    def view(self) -> dict[str, str]:
        return {"key": self.key, "question": self.question, "answer": self.answer}


@cache
def sections(language: str) -> dict[str, tuple[Article, ...]]:
    file = Path(__file__).with_name("help_content") / ("en.json" if language == "en" else "ru.json")
    data = json.loads(file.read_text(encoding="utf-8"))
    return {
        title: tuple(
            Article(key, question, answer, tuple(aliases.split("; ")))
            for key, question, answer, aliases in rows
        )
        for title, rows in data.items()
    }


@cache
def articles(language: str) -> dict[str, Article]:
    return {row.key: row for rows in sections(language).values() for row in rows}


@cache
def index(language: str) -> tuple[dict[str, tuple[frozenset[str], ...]], dict[str, int]]:
    phrases = {
        key: tuple(tokens(phrase) for phrase in (row.question, *row.aliases))
        for key, row in articles(language).items()
    }
    frequencies = Counter(word for group in phrases.values() for word in frozenset().union(*group))
    return phrases, dict(frequencies)


def literal(source: str) -> tuple[str, ...]:
    words = tuple(re.findall(r"[^\W_]+", source.casefold().replace("ё", "е")))
    if words[:1] == ("как",):
        return words[1:]
    if words[:3] in (("how", "do", "i"), ("how", "can", "i")):
        return words[3:]
    return words


@cache
def literal_matches(language: str) -> dict[tuple[str, ...], list[str]]:
    result: dict[tuple[str, ...], list[str]] = defaultdict(list)
    for row in articles(language).values():
        for phrase in {literal(value) for value in (row.question, *row.aliases)}:
            result[phrase].append(row.key)
    return dict(result)


def strength(term: str, word: str) -> float:
    if term == word:
        return 1.0
    if min(len(term), len(word)) < 5 or term[0] != word[0]:
        return 0.0
    if term[:5] == word[:5] and abs(len(term) - len(word)) <= 4:
        return 0.8
    if abs(len(term) - len(word)) <= 2 and SequenceMatcher(None, term, word).ratio() >= 0.84:
        return 0.6
    return 0.0


def search(language: str, question: object) -> tuple[str, list[str]]:
    """Return an exact answer, choices, or a fallback without guessing a procedure."""
    require(isinstance(question, str) and 0 < len(question.strip()) <= QUESTION_LIMIT, "input")
    assert isinstance(question, str)
    terms = tokens(question)
    if len(terms) > 35:
        return "unknown", []
    # A person's job alone does not tell us which membership scope the user means.
    if "invite" in terms and terms <= {
        "invite",
        "soundengineer",
        "световика",
        "гитариста",
        "музыканта",
        "человека",
        "участника",
        "исполнителя",
        "кого",
        "someone",
        "musician",
        "member",
        "performer",
    }:
        return "invite", ["invite-team", "invite-gig"]

    known = literal_matches(language)
    if keys := known.get(literal(question)):
        return ("answer" if len(keys) == 1 else "choices"), keys[:3]
    # Keep both results when a message contains multiple known questions.
    if "?" in question:
        choices = list(
            dict.fromkeys(
                key for clause in question.split("?") for key in known.get(literal(clause), ())
            )
        )
        if len(choices) > 1:
            return "choices", choices[:3]
    if not terms:
        return "unknown", []

    phrases, frequencies = index(language)
    exact = [key for key, forms in phrases.items() if terms == forms[0]]
    if len(exact) == 1:
        return "answer", exact
    vocabulary = set(frequencies)
    matches: dict[str, dict[str, float]] = defaultdict(dict)
    weights = {}
    for term in terms:
        for word in vocabulary:
            if ratio := strength(term, word):
                matches[term][word] = ratio
        # Common app vocabulary contributes less to the match.
        weights[term] = 1.0 / (max((frequencies[w] for w in matches[term]), default=1) ** 0.35)

    scores: list[tuple[float, str]] = []
    for key, alternatives in phrases.items():
        best = 0.0
        for phrase in alternatives:
            fit = {
                term: max((matches[term].get(w, 0.0) for w in phrase), default=0) for term in terms
            }
            covered = [term for term, ratio in fit.items() if ratio]
            if not covered or len(covered) * 2 < len(terms):
                continue
            if len(covered) == 1:
                term = covered[0]
                if len(terms) > 1 or frequencies.get(term, 0) > 3:
                    continue
                if len(term) < 4 and term not in {"pdf", "bpm", "ics", "csv"}:
                    continue
                if len(phrase) > 2 and term not in phrase:
                    continue
            weighted = sum(fit[term] * weights[term] for term in covered)
            best = max(
                best,
                weighted / (len(terms) ** 0.5) * (1 + 0.35 * min(len(covered) / len(phrase), 1)),
            )
        if best >= 0.32:
            scores.append((best, key))
    scores.sort(key=lambda row: (-row[0], row[1]))
    if not scores:
        return "unknown", []
    top = scores[0][0]
    candidates = [key for score, key in scores if score >= top * 0.86][:3]
    return ("answer" if len(candidates) == 1 else "choices"), candidates


def search_view(language: str, question: object) -> dict[str, object]:
    kind, keys = search(language, question)
    return {"kind": kind, "articles": [articles(language)[key].view() for key in keys]}
