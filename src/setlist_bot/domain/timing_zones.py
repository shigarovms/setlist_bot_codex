"""Fixed GMT choices for timing and date-specific labels for automatic zones."""

from datetime import date, datetime, time, timedelta, timezone, tzinfo
from zoneinfo import ZoneInfo

EXAMPLES = {
    "-12:00": ("остров Бейкер", "Baker Island"),
    "-11:00": ("Паго-Паго", "Pago Pago"),
    "-10:00": ("Гонолулу", "Honolulu"),
    "-09:30": ("Таиохаэ", "Taiohae"),
    "-09:00": ("Анкоридж зимой", "Anchorage in winter"),
    "-08:00": ("Лос-Анджелес зимой", "Los Angeles in winter"),
    "-07:00": ("Финикс", "Phoenix"),
    "-06:00": ("Мехико", "Mexico City"),
    "-05:00": ("Богота", "Bogotá"),
    "-04:00": ("Санто-Доминго", "Santo Domingo"),
    "-03:30": ("Сент-Джонс зимой", "St. John's in winter"),
    "-03:00": ("Буэнос-Айрес", "Buenos Aires"),
    "-02:00": ("Фернанду-ди-Норонья", "Fernando de Noronha"),
    "-01:00": ("Прая", "Praia"),
    "+00:00": ("Лиссабон зимой", "Lisbon in winter"),
    "+01:00": ("Париж зимой", "Paris in winter"),
    "+02:00": ("Калининград", "Kaliningrad"),
    "+03:00": ("Москва", "Moscow"),
    "+03:30": ("Тегеран", "Tehran"),
    "+04:00": ("Самара", "Samara"),
    "+04:30": ("Кабул", "Kabul"),
    "+05:00": ("Екатеринбург", "Yekaterinburg"),
    "+05:30": ("Дели", "Delhi"),
    "+05:45": ("Катманду", "Kathmandu"),
    "+06:00": ("Омск", "Omsk"),
    "+06:30": ("Янгон", "Yangon"),
    "+07:00": ("Красноярск", "Krasnoyarsk"),
    "+08:00": ("Иркутск", "Irkutsk"),
    "+08:45": ("Юкла", "Eucla"),
    "+09:00": ("Якутск", "Yakutsk"),
    "+09:30": ("Дарвин", "Darwin"),
    "+10:00": ("Владивосток", "Vladivostok"),
    "+10:30": ("Аделаида летом", "Adelaide in summer"),
    "+11:00": ("Магадан", "Magadan"),
    "+12:00": ("Петропавловск-Камчатский", "Petropavlovsk-Kamchatsky"),
    "+12:45": ("Уаитанги зимой", "Waitangi in winter"),
    "+13:00": ("Апиа", "Apia"),
    "+13:45": ("Уаитанги летом", "Waitangi in summer"),
    "+14:00": ("Лондон, Киритимати", "London, Kiritimati"),
}


def timezone_for(identifier: str) -> tzinfo:
    if identifier in EXAMPLES:
        hours, minutes = map(int, identifier[1:].split(":"))
        offset = timedelta(hours=hours, minutes=minutes)
        return timezone(-offset if identifier.startswith("-") else offset)
    return ZoneInfo(identifier)


def offset_label(identifier: str, when: date) -> str:
    tz = timezone_for(identifier)
    offset = datetime.combine(when, time(12), tz).utcoffset() or timedelta()
    minutes = int(abs(offset.total_seconds()) // 60)
    sign = "−" if offset < timedelta() else "+" if offset else "±"
    return f"GMT{sign}{minutes // 60:02d}:{minutes % 60:02d}"
