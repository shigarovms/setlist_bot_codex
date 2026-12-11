"""Help topics in the same languages as the command menus."""

HELP_TOPICS = ("start", "events", "catalog", "setlists", "team", "calendar")

HELP_TEXTS = {
    "ru": {
        "help_intro": (
            "Справка по setListBot. Выберите тему.\n\nПоддержка — /support. Отмена текущего "
            "ввода — /cancel."
        ),
        "help_back": "◀️ К темам помощи",
        "help_title_start": "Начать работу",
        "help_title_events": "Выступления",
        "help_title_catalog": "Репертуар",
        "help_title_setlists": "Сет-листы и PDF",
        "help_title_team": "Команда и приглашения",
        "help_title_calendar": "Календарь",
        "help_start": (
            "Начать работу\n\nДобавьте бота в общий чат и отправьте /new_band Название. "
            "Начать может любой участник. Владелец Telegram-чата подтверждает подключение.\n"
            "Для вступления отправьте /register и укажите роли. Заявку одобрит администратор "
            "коллектива. Принятие приглашения в постоянную команду даёт то же членство "
            "с указанными ролями. Участнику /register показывает назначенные роли и даёт "
            "кнопку «Мои роли» для запроса новых.\n"
            "В личке /groups открывает ваши коллективы, /profile — профиль.\n"
            "Язык интерфейса — /language ru, язык коллектива — /group_language ru.\n"
            "Владелец может перенести коллектив в другой чат из /groups.\n\n"
            "Бот собирает обезличенную статистику действий без содержания переписки и хранит "
            "подробные события 90 дней."
        ),
        "help_events": (
            "Выступления\n\n/concerts открывает выступления коллектива. ✅ означает, что сет-лист "
            "утверждён.\n"
            "Создание администратором — /concert 23.04 Клуб Космос. 45мин. Сольник. Москва. "
            "Дату и другие данные можно изменить в опциях выступления.\n"
            "В личке /my_gigs открывает расписание, /all_my_concerts — сводку выступлений.\n"
            "Напоминания — /reminders. Удаление — /delete_concert и /delete_group. "
            "Удалённые записи можно восстановить через /trash в течение 30 дней. ZIP общих данных "
            "— /backup."
        ),
        "help_catalog": (
            "Репертуар\n\n/catalog открывает каталог, /catalog Комета ищет песню.\n"
            "Добавление — /add_new_songs Комета  03:38  свет  110  комментарий. "
            "Между полями два пробела или табуляция. Последние три поля необязательны, - оставляет "
            "поле пустым. "
            "Можно отправить таблицу ответом на запрос команды. Поиск в интернете доступен "
            "администратору из каталога.\n"
            "Правка — /edit Комета  Новое название  03:38  110  свет  комментарий.\n"
            "Копия — /copy Комета  Комета Live  05:00. Алиас — /alias Комета  Comet.\n"
            "Архив — /archived, /archive Комета, /unarchive Комета. "
            "Предложения участников администратор рассматривает через /proposals."
        ),
        "help_setlists": (
            "Сет-листы и PDF\n\n/setlist открывает список, /shared — общий вариант. "
            "В редакторе перетаскивайте песни, добавляйте паузы и открывайте историю.\n"
            "В личке правки сохраняются в вашем черновике. «Предложить группе» или /publish "
            "публикует вариант в общем чате для согласования.\n"
            "Предложение участника также попадёт во «Входящие запросы» Mini App. "
            "Применить предложение может администратор коллектива.\n"
            "Совместимые команды — /add Комета, /suggestion, /remove 2, /move 2  3, /pause 30. "
            "Для /add и /suggestion вводите по одной песне или паузе на строку.\n"
            "Средняя пауза для новых списков — /group_pause 5 (администратор). "
            "Оформление Telegram-списков и ограничения предложений относятся ко всему коллективу.\n"
            "История и версии — /history, /versions. Утверждение и возврат в работу — /approve, "
            "/reopen. "
            "Участник может запросить утверждение у администратора. "
            "PDF утверждённой версии — /export, для музыкантов и световика."
        ),
        "help_team": (
            "Команда и приглашения\n\nАдминистратор управляет командой и составами через /team, "
            "участниками и правами через /members. /lineup открывает состав выбранного "
            "выступления.\n"
            "Приглашение в команду оформляет членство, приглашение на выступление — "
            "только участие в нём. Новые роли требуют согласия; снятие роли сохраняет членство. "
            "Выход из /groups сохраняет подтверждённые выступления. "
            "При назначении администратором себя подмена сразу завершается; "
            "другого согласившегося кандидата администратор утверждает отдельно. "
            "Приглашения и запросы подмены приходят в личку. "
            "Через /my_gigs можно открыть свои приглашения и участия, "
            "через /set_no_concert_days — отметить недоступные даты. Совпадение дат — возможное "
            "пересечение."
        ),
        "help_calendar": (
            "Календарь\n\nВ «Моём расписании» нажмите «Подключить календарь» или введите "
            "/calendar вручную. Бот выдаёт ссылку для Google Calendar или Apple Calendar. "
            "Есть отдельная подписка на подтверждённые участия. "
            "Храните ссылку как пароль. Бот публикует расписание по ссылке и не читает внешние "
            "календари."
        ),
    },
    "en": {
        "help_intro": (
            "Help with setListBot. Choose a topic.\n\nContact /support for help. Use /cancel "
            "to cancel the current input."
        ),
        "help_back": "◀️ Help topics",
        "help_title_start": "Getting started",
        "help_title_events": "Performances",
        "help_title_catalog": "Repertoire",
        "help_title_setlists": "Setlists and PDFs",
        "help_title_team": "Team and invitations",
        "help_title_calendar": "Calendar",
        "help_start": (
            "Getting started\n\nAdd the bot to the group chat and send /new_band Name. "
            "Any member can start registration. The Telegram chat owner confirms it.\n"
            "Send /register and enter your roles to join. A band administrator approves the "
            "request. Accepting a permanent team invitation grants the same membership "
            "with the listed roles. For existing members, /register shows assigned roles "
            "and opens My roles to request more.\n"
            "In private chat, /groups opens your bands and /profile opens your profile.\n"
            "Set your language with /language en or the band language with /group_language en.\n"
            "The band owner can move to another chat from /groups.\n\n"
            "The bot collects pseudonymous usage statistics without message content and retains "
            "detailed events for 90 days."
        ),
        "help_events": (
            "Performances\n\n/concerts opens the band's performances. ✅ marks approved setlists.\n"
            "An administrator can create a performance with /concert 23.04 Cosmos Club. 45min. "
            "Solo. Moscow. "
            "Change the date and other details in performance options.\n"
            "In private chat, /my_gigs opens your schedule and /all_my_concerts opens a "
            "performance overview.\n"
            "Use /reminders for reminders, /delete_concert and /delete_group to delete, "
            "/trash to restore within 30 days, and /backup for a ZIP of shared data."
        ),
        "help_catalog": (
            "Repertoire\n\nUse /catalog to open the catalog or /catalog Comet to search.\n"
            "Add songs with /add_new_songs Comet  03:38  lights  110  comment. "
            "Separate fields with two spaces or a tab. The last three fields are optional and - "
            "leaves a field empty. "
            "You can reply to the command prompt with a table. Administrators can also import "
            "songs online from the catalog.\n"
            "Edit with /edit Comet  New title  03:38  110  lights  comment.\n"
            "Copy with /copy Comet  Comet Live  05:00, or add an alias with /alias Comet  "
            "Alternative title.\n"
            "Archive commands are /archived, /archive Comet, and /unarchive Comet. "
            "Administrators review member suggestions with /proposals."
        ),
        "help_setlists": (
            "Setlists and PDFs\n\n/setlist opens the setlist and /shared opens the shared version. "
            "Drag songs, add pauses and browse history in the editor.\n"
            "Private edits stay in your draft. Suggest to the band or use /publish to post your "
            "variant for discussion.\n"
            "Member proposals also appear in Incoming requests in the Mini App. "
            "Only a band administrator can apply a proposal.\n"
            "Compatible commands include /add Comet, /suggestion, /remove 2, /move 2  3 and /pause "
            "30. "
            "For /add and /suggestion, enter one song or pause per line.\n"
            "Administrators set the average pause for new setlists with /group_pause 5. "
            "Telegram formatting and proposal rules apply to the whole band.\n"
            "Browse /history and /versions. Use /approve to approve and /reopen to return to "
            "editing. "
            "Members can request approval from an administrator. "
            "Use /export to get approved PDFs for performers and lighting."
        ),
        "help_team": (
            "Team and invitations\n\nAdministrators use /team for team and lineups and "
            "/members for membership and permissions. /lineup opens the selected performance "
            "lineup.\n"
            "A team invitation grants membership; a performance invitation grants only that "
            "assignment. New roles require consent; removing a role keeps membership. Leaving "
            "via /groups preserves confirmed performances. Administrators assigning themselves "
            "as substitutes complete the swap immediately; other candidates need approval. "
            "Invitations and substitutions arrive in private chat. Use /my_gigs for invitations "
            "and "
            "assignments and /set_no_concert_days to mark unavailable dates. Same-day bookings can "
            "overlap."
        ),
        "help_calendar": (
            "Calendar\n\nIn My schedule, choose Connect a calendar, or type /calendar. "
            "The bot provides a subscription link for Google Calendar or Apple Calendar. "
            "You can subscribe to confirmed assignments separately. "
            "Keep the link private. The bot publishes the schedule and does not read external "
            "calendars."
        ),
    },
}

WORKSPACE_HELP = {
    "ru": {
        "start": (
            "В «Моих коллективах» примите личное приглашение, если оно уже есть. "
            "Чтобы подать заявку, нажмите «Открыть коллектив» в общем чате или перейдите "
            "по ссылке администратора и выберите роли. Чтобы создать свой коллектив, "
            "нажмите «＋ Создать коллектив» и выберите чат в Telegram. Если вы владелец "
            "чата, достаточно отправить форму. Иначе владелец подтвердит создание в чате."
        ),
        "events": (
            "Выберите коллектив и откройте предстоящие или прошедшие выступления. "
            "Администратор может создать выступление, изменить его параметры и настроить "
            "напоминания в «Настройках коллектива»."
        ),
        "catalog": (
            "Откройте «Репертуар» в коллективе. Ищите песни по названию и алиасам, нажмите "
            "название, чтобы открыть карточку. Администратор может импортировать таблицу, "
            "архивировать песни и рассматривать предложения участников."
        ),
        "setlists": (
            "Откройте карточку выступления, чтобы увидеть общий сет-лист и его историю. "
            "Личный черновик открывается отдельно. Его можно предложить коллективу. "
            "PDF доступен из утверждённого сет-листа."
        ),
        "team": (
            "В «Постоянной команде» администратор может пригласить через чат, по ссылке "
            "или по @username. Свою заявку можно изменить или отозвать в «Моих коллективах». "
            "Приглашения в команду "
            "и приглашения на выступления находятся в отдельных разделах. В «Моём расписании» "
            "можно ответить на приглашение и запросить подмену."
        ),
        "calendar": (
            "В «Моём расписании» нажмите «Подключить календарь». Выберите расписание "
            "и добавьте выданную ссылку в Apple Calendar или Google Calendar. "
            "Ссылку можно заменить или отключить."
        ),
    },
    "en": {
        "start": (
            "Accept an invitation in My bands if you have one. To apply, choose Open band "
            "in the group chat or follow the administrator’s link and select your roles. "
            "To create a band, choose ＋ Create a band and select a Telegram chat. "
            "If you own the chat, submit the form to create the band. Otherwise the owner "
            "confirms the request in the chat."
        ),
        "events": (
            "Choose a band and view upcoming or past performances. Admins can create a "
            "performance, edit its details and configure reminders in Band settings."
        ),
        "catalog": (
            "Open Repertoire for your band. Search by title or alias and select a song "
            "to open its details. Admins can import a table, archive songs and review suggestions."
        ),
        "setlists": (
            "Open a performance to see the shared setlist and its history. You can open "
            "your private draft separately and suggest it to the band. Download PDFs "
            "from an approved setlist."
        ),
        "team": (
            "Admins can invite people by chat, link or @username in Permanent team. "
            "Edit or withdraw your application in My bands. Team and performance "
            "invitations appear in separate sections. In My schedule you can "
            "respond to invitations and request a substitute."
        ),
        "calendar": (
            "In My schedule, choose Connect a calendar. Choose a schedule and add "
            "its link to Apple Calendar or Google Calendar. You can replace or disable the link."
        ),
    },
}


def workspace_help(language: str) -> list[dict[str, str]]:
    commands = {
        "ru": {
            "start": (
                "/help — справка, /support — задать вопрос или связаться с поддержкой "
                "в личном чате."
            ),
            "catalog": "/catalog — таблица песен в чате коллектива.",
        },
        "en": {
            "start": "/help — help, /support — ask a question or contact support in private.",
            "catalog": "/catalog — song table in the band chat.",
        },
    }[language]
    return [
        {
            "title": HELP_TEXTS[language]["help_title_" + topic],
            "text": WORKSPACE_HELP[language][topic],
            "commands": commands.get(topic, ""),
        }
        for topic in HELP_TOPICS
    ]
