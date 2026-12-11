import pytest

from setlist_bot.application.help_search import articles, search
from setlist_bot.domain.rules import AppError


def test_help_has_all_79_questions_in_both_languages():
    ru, en = articles("ru"), articles("en")
    assert list(ru) == list(en) and len(ru) == 79
    for language in ("ru", "en"):
        for key, row in articles(language).items():
            assert search(language, row.question) == ("answer", [key])
            for alias in row.aliases:
                assert key in search(language, alias)[1], alias


@pytest.mark.parametrize(
    "language,question,result",
    [
        ("ru", "Как пригласить звукаря?", ("invite", ["invite-team", "invite-gig"])),
        ("ru", "Как пригласить звукорежиссёра на концерт?", ("answer", ["invite-gig"])),
        ("ru", "Позвать музыканта в постоянную команду", ("answer", ["invite-team"])),
        ("ru", "Мне нужно скачать пдф для световика", ("answer", ["pdf"])),
        ("ru", "Как подать заявку на встулпение", ("answer", ["apply-band"])),
        ("ru", "Почему я не вижу группу после приглашения?", ("answer", ["missing-band"])),
        ("ru", "Куда написать про ошибку?", ("answer", ["support"])),
        ("ru", "как изменить владельца?", ("answer", ["transfer-owner"])),
        ("ru", "как назначить администратора?", ("answer", ["grant-admin"])),
        (
            "ru",
            "как изменить владельца? как назначить администратора?",
            ("choices", ["transfer-owner", "grant-admin"]),
        ),
        ("ru", "Как сделать нашего звукаря админом?", ("answer", ["grant-admin"])),
        ("ru", "Как снять права админа?", ("answer", ["revoke-admin"])),
        ("en", "How do I change the band owner?", ("answer", ["transfer-owner"])),
        ("en", "How do I grant admin rights?", ("answer", ["grant-admin"])),
        ("ru", "Почему не скачивается PDF?", ("unknown", [])),
        ("ru", "Как называется гора на Марсе", ("unknown", [])),
        ("en", "How do I invite a sound engineer?", ("invite", ["invite-team", "invite-gig"])),
        ("en", "Where can I mark busy?", ("answer", ["busy"])),
        ("en", "Print the setlist", ("answer", ["pdf"])),
        ("en", "Who planted trees on Mars?", ("unknown", [])),
        ("ru", "Наш владелец потерял доступ к Telegram", ("answer", ["lost-account"])),
        ("ru", "Кто видит мой черновик?", ("answer", ["who-sees-data"])),
        ("ru", "Зачем нужна кнопка готовность выступления", ("answer", ["readiness-purpose"])),
        ("ru", "Не пришло приглашение", ("answer", ["missing-invite"])),
        ("ru", "Где хранятся данные?", ("answer", ["data-storage"])),
        ("en", "Band owner lost access", ("answer", ["lost-account"])),
        ("en", "What are the two times in the editor?", ("answer", ["planned-duration-purpose"])),
    ],
)
def test_help_search_matches_synonyms_and_leaves_unanswered_questions_open(
    language, question, result
):
    assert search(language, question) == result


@pytest.mark.parametrize("question", [None, "", "x" * 501])
def test_help_search_validates_input(question):
    with pytest.raises(AppError, match="input"):
        search("ru", question)
