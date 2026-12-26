import { withBotLabels } from "./bot-labels.js";
import { clock, numbered } from "./model.js";
import { repertoireImport } from "./repertoire-import.js";
import { repertoireMusic } from "./repertoire-music.js";
import { mountSharedSetlist } from "./shared-setlist.js";
import { inboxLabel, showInbox, showReadiness } from "./workspace-inbox.js";
import { showTiming, timingHeading, timingLabel } from "./workspace-timing.js";
import { performanceAction, performanceLabel } from "./workspace-performances.js";
import { bandSettingsTitle, showBandSettings } from "./workspace-band-settings.js";
import { bandDeleteButton, bandTrashTitle, showBandTrash } from "./workspace-band-trash.js";
import { teamLabel, teamView, quickDecision } from "./workspace-team.js";
import { showStaffDirectory, staffingLabel } from "./workspace-staffing.js";
import { rosterLabel, showRoster } from "./workspace-roster.js";
import { gigLabel, showGigs } from "./workspace-gigs.js";
import { scheduleLabel, showScheduleSettings } from "./workspace-schedule.js";
import { profileLabel, showProfile } from "./workspace-profile.js";
import { helpTitle, showHelp } from "./workspace-help.js";
import { workspaceLaunch } from "./workspace-launch.js";
import { onboardingView } from "./workspace-onboarding.js";
import { personalLabel } from "./workspace-personal-link.js";
import { pollRequest } from "./workspace-request-dialog.js";

const copy = withBotLabels("workspace", {
  ru: {
    menu: "Меню", pastPerformances: "Прошедшие выступления", performanceActions: "Действия", scheduleOptions: "Настройки", addInBulk: "Добавить списком", close: "Закрыть",
    participants: "Состав участников",
    noBands: "У вас пока нет коллективов.",
    noPerformances: "В этом разделе пока нет доступных выступлений.",
    restricted: "Черновики доступны администраторам коллектива.",
    previous: "Назад", next: "Дальше", retry: "Повторить", loading: "Загрузка…",
    auth: "Откройте приложение через бота в Telegram.",
    joinBand: "Присоединиться к коллективу", startHere: "С чего хотите начать?",
    connectHelp: "Для работы setListBot нужен общий Telegram-чат вашего коллектива. Выберите существующий чат или создайте новый в Telegram и добавьте туда бота. Владелец чата подтверждает создание коллектива, а вы получаете права администратора.",
    createBand: "＋ Создать коллектив", chooseChat: "Выбрать чат в Telegram", invited: "Вас приглашают в коллектив",
    pendingJoin: "Заявка на рассмотрении", approvedJoin: "Заявка одобрена", rejectedJoin: "Заявка отклонена. Свяжитесь с администратором коллектива.",
    started: "✓ Коллектив создан", gettingStarted: "Начало работы",
    joinBandHelp: "В общем чате нажмите «Открыть коллектив» или откройте ссылку от администратора и укажите свои роли. Если вас уже пригласили, откройте приглашение ниже.",
    openInvitation: "Открыть приглашение", addFirstSongs: "Добавить песни", inviteFirstMembers: "Пригласить участников",
    pasteTable: "Вставить таблицу", setup: "Создание коллектива",
    telegramChat: "Действия в Telegram",
    chatActionsHelp: "Уборку можно открыть и прямо в чате коллектива из «Опций» в карточке сет-листа.",
    login: "Войти через Telegram", logout: "Выйти", openBot: "Открыть бота",
    loginFailed: "Не удалось войти. Попробуйте ещё раз.",
    startBot: "Откройте бота и нажмите «Старт», затем повторите вход.",
    active: "Актуальные песни", archive: "🗑️ Архив песен",
    search: "Найти песню", noSongs: "В этом разделе пока нет песен.", noMatches: "Песни не найдены.",
    toSongs: "К списку песен", duration: "Длительность", lights: "Свет", comment: "Комментарий",
    aliases: "Альтернативные названия", archived: "В архиве",
    addSong: "Добавить песню",
    noProposals: "Предложений на рассмотрении нет.",
    proposedBy: "Автор", forSong: "Песня",
    approved: "Предложение одобрено.", rejected: "Предложение отклонено.",
    pending: "Запрос обрабатывается.", check: "Проверить результат",
    importSongs: "Импорт таблицы", adminOnly: "Импорт доступен администратору коллектива.",
    performance: "Выступление", shared: "Общий сет-лист", approvedVersion: "Утверждён", workingVersion: "В работе",
    approvedSetlist: "Сет-лист утверждён",
    pendingInvitation: "Ответить на приглашение", reconfirmInvitation: "Подтвердить новую дату",
    tentativeInvitation: "Участие под вопросом", replacementInvitation: "Подмена ждёт утверждения",
    published: "Ваш вариант отправлен в чат коллектива. Администратор увидит его в разделе «Запросы участников».",
    version: "Версия", total: "Итого", planned: "План", noEntries: "В общем сет-листе пока нет песен.", pause: "Пауза",
  },
  en: {
    approvedSetlist: "Setlist approved",
    pendingInvitation: "Respond to invitation", reconfirmInvitation: "Confirm the new date",
    tentativeInvitation: "Participation is tentative", replacementInvitation: "Replacement awaiting approval",
    menu: "Menu", pastPerformances: "Past performances", performanceActions: "Actions", scheduleOptions: "Settings", addInBulk: "Add in bulk", close: "Close",
    participants: "Participants",
    published: "Your version was sent to the band chat. An admin will see it in Participant Requests.",
    noBands: "You have no bands yet.",
    noPerformances: "There are no available performances here yet.",
    restricted: "Drafts are available to band admins.",
    previous: "Previous", next: "Next", retry: "Try again", loading: "Loading…",
    auth: "Open the app from the bot in Telegram.",
    joinBand: "Join a band", startHere: "What would you like to do?",
    connectHelp: "Choose an existing Telegram group or create one and add the bot. The chat owner confirms band creation and you get administrator access.",
    createBand: "＋ Create a band", chooseChat: "Choose a Telegram chat", invited: "Band invitation",
    pendingJoin: "Application under review", approvedJoin: "Application approved", rejectedJoin: "Application declined. Contact the band administrator.",
    started: "✓ Band created", gettingStarted: "Getting started",
    joinBandHelp: "Tap Open band in the group chat or follow the link from an administrator and choose your roles. Already invited? Open your invitations below.",
    openInvitation: "Open invitation", addFirstSongs: "Add songs", inviteFirstMembers: "Invite members",
    pasteTable: "Paste a table", setup: "Create a band",
    telegramChat: "Telegram chat actions",
    chatActionsHelp: "You can also open cleanup from Options on a setlist card in the band's chat.",
    login: "Sign in with Telegram", logout: "Sign out", openBot: "Open the bot",
    loginFailed: "Could not sign in. Try again.",
    startBot: "Open the bot and press Start, then sign in again.",
    active: "Active songs", archive: "🗑️ Archived songs",
    search: "Find a song", noSongs: "There are no songs here yet.", noMatches: "No matching songs.",
    toSongs: "Back to song list", duration: "Duration", lights: "Lights", comment: "Notes",
    aliases: "Alternate titles", archived: "Archived",
    addSong: "Add a song",
    noProposals: "There are no pending suggestions.",
    proposedBy: "Author", forSong: "Song",
    approved: "Suggestion approved.", rejected: "Suggestion rejected.",
    pending: "The request is being processed.", check: "Check result",
    importSongs: "Import a table", adminOnly: "Only band admins can import songs.",
    performance: "Performance", shared: "Shared setlist", approvedVersion: "Approved", workingVersion: "Working",
    version: "Version", total: "Total", planned: "Planned", noEntries: "The shared setlist is empty.", pause: "Pause",
  },
});

export const workspaceParams = new URLSearchParams(location.search);

if (!["band", "view", "home"].some(key => workspaceParams.has(key))) {
  const start = new URLSearchParams(window.Telegram?.WebApp?.initData ?? "").get("start_param");
  for (const [key, value] of Object.entries(workspaceLaunch(start ?? ""))) workspaceParams.set(key, value);
}

export function bandUrl(band, past = "0", page = 0) {
  const params = new URLSearchParams({ workspace: "1" });
  if (band) params.set("band", band);
  if (past === "1") params.set("past", past);
  if (page) params.set("page", page);
  return `./?${params}`;
}

export function performanceUrl(band, performance, past, page) {
  return `${bandUrl(band, past, page)}&view=performance&performance=${encodeURIComponent(performance)}`;
}

function repertoireUrl(band, { archived = "0", page = 0, query = "", song = "", proposals = false, importing = false, music = false } = {}) {
  const params = new URLSearchParams({ workspace: "1", band, view: "repertoire" });
  if (archived === "1") params.set("archived", archived);
  if (page) params.set("page", page);
  if (query) params.set("query", query);
  if (song) params.set("song", song);
  if (proposals) params.set("proposals", "1");
  if (importing) params.set("import", "1");
  if (music) params.set("music", "1");
  return `./?${params}`;
}

function element(tag, label, attributes = {}) {
  const node = document.createElement(tag);
  node.textContent = label;
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  return node;
}

function withCount(node, count) {
  if (count) node.append(element("span", ` ${count}`, { class: "shared-incoming-count" }));
  return node;
}

function actionsMenu(label, ...actions) {
  const details = element("details", "", { class: "action-menu" });
  const choices = element("div", "", { class: "action-menu-list" });
  choices.append(...actions);
  details.append(element("summary", label), choices);
  return details;
}

function loadBandFont() {
  if (!document.fonts) return Promise.resolve("fallback");
  let timeout;
  const font = document.fonts.load('650 22px "Unbounded"').then(
    faces => faces.length ? "ready" : "fallback",
    () => "fallback",
  );
  const limit = new Promise(resolve => { timeout = setTimeout(resolve, 2500, "fallback"); });
  return Promise.race([font, limit]).finally(() => clearTimeout(timeout));
}

function telegramLink(label, href) {
  const link = element("a", label, { href, target: "_blank", rel: "noopener noreferrer" });
  link.addEventListener("click", event => {
    const webApp = window.Telegram?.WebApp;
    if (!webApp?.initData || !webApp.openTelegramLink) return;
    event.preventDefault();
    webApp.openTelegramLink(href);
  });
  return link;
}

export function workspaceText(language, key) {
  return copy[language === "en" ? "en" : "ru"][key];
}

export function pageBackText(label) { return label.replace(/^◀️\s*/, ""); }

export async function showWorkspace({ api, openSong, authenticated, onBack }) {
  const main = document.getElementById("workspace-home");
  const title = document.getElementById("workspace-title");
  const header = document.getElementById("workspace-heading");
  const bandContext = document.getElementById("workspace-band-context");
  const back = document.getElementById("workspace-back");
  const content = document.getElementById("workspace-content");
  const status = document.getElementById("workspace-status");
  const footer = document.getElementById("workspace-home-footer");
  const band = workspaceParams.get("band");
  const past = workspaceParams.get("past") === "1" ? "1" : "0";
  const page = Number(workspaceParams.get("page")) || 0;
  const view = workspaceParams.get("view");
  const connecting = !band && view === "connect";
  const onboarding = !band && view === "onboarding";
  const personalLink = !band && view === "personal-invitation" && workspaceParams.get("link");
  let linkAttempt;
  const onboardingScope = workspaceParams.has("entry")
    ? { entry: workspaceParams.get("entry") } : { band: workspaceParams.get("join") };
  let onboardingRequest = workspaceParams.get("request");
  let openCreate = workspaceParams.has("create");
  let openInvite = workspaceParams.has("invite");
  let bandFont = !band && !view ? loadBandFont() : null;
  const profile = !band && view === "profile";
  const help = !band && view === "help";
  const bandSettings = band && view === "band-settings";
  const bandTrash = !band && view === "band-trash";
  const gigs = !band && view === "my-gigs";
  const gigInvitation = gigs && workspaceParams.get("invitation");
  const gigSetlist = gigInvitation && workspaceParams.get("setlist") === "1";
  const gigSections = ["schedule", "invitations", "confirmed", "history", "managed", "busy", "calendar"];
  const section = workspaceParams.get("section");
  const gigSection = section !== "confirmed" && gigSections.includes(section) ? section : "schedule";
  const scheduleSettings = gigs && !gigInvitation && ["busy", "calendar"].includes(gigSection);
  const managedPage = workspaceParams.get("from") === "managed" ? workspaceParams.get("managed_page") || "0" : null;
  const performance = band && ["performance", "lineup", "timing"].includes(view) && workspaceParams.get("performance");
  const roster = performance && view === "lineup";
  const timing = performance && view === "timing";
  const trash = band && workspaceParams.get("view") === "performance-trash";
  const repertoire = band && workspaceParams.get("view") === "repertoire";
  const team = band && workspaceParams.get("view") === "team";
  const ownRoles = team && workspaceParams.get("roles") === "1";
  const teamContact = team && workspaceParams.get("contact");
  const inbox = !band && view === "team-inbox";
  const allInbox = !band && view === "inbox";
  const fromInbox = workspaceParams.has("from_inbox");
  const focusId = workspaceParams.get("focus");
  let initialDecision = workspaceParams.get("decision");
  let linkedVariant = workspaceParams.has("revision") ? { id: workspaceParams.get("revision"), kind: "revision" }
    : workspaceParams.has("variant") ? { id: workspaceParams.get("variant"), kind: "submission" } : null;
  const staffing = band && (view === "staff-contacts" ? "contacts" : view === "staff-lineups" ? "lineups" : "");
  const staffRecord = staffing && workspaceParams.get("record");
  const song = workspaceParams.get("song") || "";
  let directSongOpened = false;
  const proposals = repertoire && workspaceParams.get("proposals") === "1";
  const importing = repertoire && workspaceParams.get("import") === "1";
  const music = repertoire && workspaceParams.get("music") === "1";
  const archived = workspaceParams.get("archived") === "1" ? "1" : "0";
  const query = workspaceParams.get("query") || "";
  const repertoireList = () => repertoireUrl(band, { archived, page, query });
  const homeUrl = () => `${bandUrl()}&home=1`;
  const teamUrl = (index = 0) => `${bandUrl(band, past, index)}&view=team`;
  const allInboxUrl = () => `${bandUrl()}&view=inbox`;
  const inboxUrl = () => `${bandUrl()}&view=team-inbox`;
  const profileUrl = () => `${bandUrl()}&view=profile`;
  const helpUrl = () => `${bandUrl()}&view=help`;
  const bandTrashUrl = (index = 0) => `${bandUrl(null, "0", index)}&view=band-trash`;
  const fromProfile = profile || workspaceParams.get("schedule_from") === "profile";
  const scheduleOrigin = fromProfile ? "&schedule_from=profile" : "";
  const scheduleParent = () => fromProfile ? profileUrl() : homeUrl();
  const invitationBand = workspaceParams.get("from_band");
  const invitationPast = workspaceParams.get("band_past") === "1" ? "1" : "0";
  const invitationPage = Number(workspaceParams.get("band_page")) || 0;
  const bandInvitationParent = invitationBand && bandUrl(invitationBand, invitationPast, invitationPage);
  const invitationOrigin = (id, pastPage, index) =>
    `&${new URLSearchParams({ from_band: id, band_past: pastPage, band_page: index })}`;
  function gigsUrl(section = "schedule", index = 0, invitation = null, setlist = false) {
    const target = new URLSearchParams({ view: "my-gigs", section });
    if (invitation) target.set("invitation", invitation);
    if (setlist) target.set("setlist", "1");
    const origin = invitation && invitationBand ? invitationOrigin(invitationBand, invitationPast, invitationPage) : "";
    return `${bandUrl(null, "0", index)}&${target}${scheduleOrigin}${origin}`;
  }
  const managedInvitationParent = gigInvitation && gigSection === "managed" ? gigsUrl("managed", page) : null;
  const timingBack = () => workspaceParams.get("invitation")
    ? gigsUrl(gigSection, page, workspaceParams.get("invitation"))
    : workspaceParams.get("from") === "notification" ? homeUrl()
      : workspaceParams.has("assigned") ? bandUrl(band, past, page)
      : withManagedOrigin(performanceUrl(band, performance, past, page));
  function performanceParent() {
    return managedPage === null ? bandUrl(band, past, page) : gigsUrl("managed", managedPage);
  }
  function withManagedOrigin(url, index = managedPage) {
    return index === null ? url : `${url}&from=managed&managed_page=${encodeURIComponent(index)}${scheduleOrigin}`;
  }
  function parentPage() {
    if (fromInbox) return [inboxLabel(language, "back"), allInboxUrl()];
    if (gigs) {
      if (gigSetlist) return [gigLabel(language, "back"), gigsUrl(gigSection, page, gigInvitation)];
      if (gigInvitation && bandInvitationParent) return [t("performances"), bandInvitationParent];
      if (managedInvitationParent) return [t("performances"), managedInvitationParent];
      if (gigInvitation) return [gigLabel(language, "title"), gigsUrl(gigSection, page)];
      if (scheduleSettings || ["managed", "invitations"].includes(gigSection))
        return [gigLabel(language, "title"), gigsUrl()];
      return [fromProfile ? profileLabel(language, "title") : t("bands"), scheduleParent()];
    }
    if (timing) return [t("back"), timingBack()];
    if (roster) return [rosterLabel(language, "back"), withManagedOrigin(performanceUrl(band, performance, past, page))];
    if (performance) return [t("performances"), performanceParent()];
    if (bandSettings || trash) return [t("performances"), bandUrl(band, past, bandSettings ? page : 0)];
    if (team) return [teamLabel(language, teamContact ? "title" : "back"), teamContact ? teamUrl(page) : bandUrl(band, past)];
    if (staffing) return [staffingLabel(language, staffRecord ? staffing : "team"),
      staffRecord ? staffingUrl(staffing, page, query) : teamUrl()];
    if (repertoire) return song || proposals || importing || music
      ? [t("toSongs"), repertoireList()] : [t("performances"), bandUrl(band)];
    if (band && past === "1") return [t("performances"), bandUrl(band)];
    if (band || inbox || allInbox || help || bandTrash || onboarding || connecting || personalLink) return [t("bands"), homeUrl()];
    return profile ? [t("back"), homeUrl()] : null;
  }
  function showBack() {
    const parent = parentPage();
    back.hidden = !parent;
    back.replaceChildren();
    if (!parent) return;
    const [label, href] = parent;
    const link = element("a", "", { href });
    link.append(element("span", "←", { class: "page-back-arrow", "aria-hidden": "true" }), pageBackText(label));
    back.append(link);
  }
  function staffingUrl(section, index = 0, search = "", record = null) {
    const target = new URLSearchParams({ view: `staff-${section}` });
    if (search) target.set("query", search);
    if (record) target.set("record", record);
    return `${bandUrl(band, past, index)}&${target}`;
  }
  let language = navigator.language.startsWith("ru") ? "ru" : "en";
  let login;
  let catalogSession;
  let sharedSession;
  const gigSessions = new Map();
  let accountSession;
  const t = (key) => workspaceText(language, key);
  main.hidden = false;
  title.textContent = t("bands");
  if (!authenticated) {
    try {
      const config = await fetch("./auth/config");
      if (config.ok) login = await config.json();
    } catch {
      status.textContent = t("loginFailed");
      const retry = element("a", t("retry"), { href: location.href });
      content.append(retry);
      return;
    }
    if (!login?.enabled) {
      status.textContent = t("auth");
      if (login?.bot_url) content.append(element("a", t("openBot"), { href: login.bot_url }));
      return;
    }
    if (workspaceParams.has("login")) {
      showLogin();
      return;
    }
  }
  function showLogin() {
    footer.hidden = true;
    const result = workspaceParams.get("login");
    status.textContent = result ? t(result === "start_bot" ? "startBot" : "loginFailed") : "";
    const destination = new URLSearchParams();
    if (gigInvitation) destination.set("invitation", gigInvitation);
    if (onboardingScope.entry) destination.set("entry", onboardingScope.entry);
    if (onboardingScope.band) destination.set("join", onboardingScope.band);
    if (personalLink) destination.set("link", personalLink);
    const href = destination.size ? `./auth/login?${destination}` : "./auth/login";
    content.replaceChildren(element("a", t("login"), { href }));
    if (result === "start_bot") content.append(element("a", t("openBot"), { href: login.bot_url }));
  }
  function signOutButton() {
    const button = element("button", t("logout"), { type: "button" });
    button.addEventListener("click", async () => {
      button.disabled = true;
      try {
        const result = await fetch("./auth/logout", { method: "POST" });
        if (!result.ok) throw new Error();
        location.assign(bandUrl());
      } catch {
        status.textContent = t("loginFailed");
        button.disabled = false;
      }
    });
    return button;
  }
  if (parentPage()) onBack?.(() => location.assign(parentPage()[1]));
  async function load() {
    content.replaceChildren();
    header.querySelector(".action-menu")?.remove();
    showBack();
    status.textContent = t("loading");
    try {
      let data;
      if (onboarding) data = await api("onboarding", onboardingScope);
      else if (personalLink) data = await api("personal_invitation", { link: personalLink });
      else if (profile) data = await api("profile");
      else if (help) data = await api("help");
      else if (bandTrash) data = await api("band_trash", { page });
      else if (scheduleSettings) data = await openAccount();
      else if (gigs) data = gigInvitation ? await api(gigSetlist ? "gig_setlist" : "gig_card", { invitation: gigInvitation })
        : await api("my_gigs", { section: gigSection, page });
      else if (timing) data = await api("timing", { band, performance });
      else if (roster) data = await api("performance_roster", { band, performance });
      else if (performance) data = await api("performance", { band, performance });
      else if (bandSettings) data = await api("band_settings", { band });
      else if (trash) data = await api("performance_trash", { band, page });
      else if (teamContact) data = await api("team_contact", { band, contact: teamContact });
      else if (team) data = await api("team", { band, page, ...(ownRoles ? { roles: "1" } : {}) });
      else if (staffing) data = await api("staff_directory", {
        section: staffing, band, page, query, ...(staffRecord ? { record: staffRecord } : {}),
      });
      else if (allInbox) data = await api("inbox");
      else if (inbox) data = await api("team_inbox");
      else if (music) data = await api("music_search", { band });
      else if (proposals) data = await api("repertoire_proposals", {
        band, page, ...(workspaceParams.has("proposal") ? { proposal: workspaceParams.get("proposal") } : {}),
      });
      else if (repertoire) data = await api("repertoire", { band, archived, page, query, song });
      else if (band) data = await api("performances", { band, past, page });
      else {
        bandFont ??= loadBandFont();
        data = await api("bands");
      }
      language = data.language === "en" ? "en" : "ru";
      document.documentElement.lang = language;
      title.textContent = personalLink ? data.band : connecting ? t("setup") : onboarding ? data.band || t("setup")
        : data.performance && view === "performance"
        ? data.performance.title || t("performance")
        : band || gigInvitation ? data.band : gigs ? gigLabel(language, "title")
        : allInbox ? inboxLabel(language) : inbox ? teamLabel(language, "inbox") : profile ? profileLabel(language, "title")
          : help ? helpTitle(language) : bandTrash ? bandTrashTitle(language) : t("bands");
      status.textContent = "";
      showBack();
      if (connecting) {
        const choices = element("div", "", { class: "workspace-nav workspace-options" });
        choices.append(element("p", t("connectHelp")), telegramLink(t("chooseChat"), data.connect_url));
        content.append(choices);
      } else if (personalLink) {
        await showPersonalInvitation(data);
      } else if (onboarding) {
        onboardingView({
          root: content, data, api, scope: onboardingScope, requestId: onboardingRequest, refresh: load,
          home: homeUrl(), goBand: (id, created) => location.replace(bandUrl(id) + (created ? "&created=1" : "")),
          goInvite: id => location.replace(`${inboxUrl()}&focus=team-${encodeURIComponent(id)}`),
          onRequest: id => {
            onboardingRequest = id;
            const params = new URLSearchParams({ workspace: "1", view: "onboarding" });
            if (onboardingScope.entry) params.set("entry", onboardingScope.entry);
            else params.set("join", onboardingScope.band);
            if (id) params.set("request", id);
            history.replaceState(history.state, "", `?${params}`);
          },
        });
      }
      else if (allInbox) {
        showInbox({ root: content, data, language, dateText, href: inboxDestination, decision });
      }
      else if (gigs) await showPersonalGigs(data);
      else if (profile) {
        showProfile({
          root: content, data, language, request: accountApi, refresh: load,
          preview: payload => api("profile_roles", payload, "POST"),
          status: message => { status.textContent = message; },
        });
      }
      else if (help) {
        showHelp({
          root: content, topics: data.topics, language, request: accountApi,
          search: question => api("help_search", { question }, "POST"),
          status: message => { status.textContent = message; },
        });
      }
      else if (bandTrash) {
        showBandTrash({
          root: content, data, language, dateText, request: accountApi, refresh: load,
          status: message => { status.textContent = message; },
        });
        showPages(data.has_next, bandTrashUrl);
      }
      else if (timing) {
        bandContext.textContent = data.band;
        bandContext.hidden = false;
        title.textContent = timingHeading(data);
        title.classList.add("performance-title");
        showTiming({ root: content, data, performance,
          request: catalogApi, readHistory: index => api("performance_history", { band, performance, page: index }),
          refresh: async message => { await load(); status.textContent = message; },
        });
      }
      else if (roster) showPerformanceRoster(data);
      else if (performance) showPerformance(data);
      else if (bandSettings) {
        content.append(element("h2", bandSettingsTitle(language)));
        showBandSettings({
          root: content, data, language, request: catalogApi, refresh: load,
          status: message => { status.textContent = message; },
        });
        const { transfer_url: transfer, cleanup_url: cleanup } = data.telegram;
        if (transfer || cleanup) {
          const actions = element("div", "", { class: "toolbar" });
          if (transfer) actions.append(telegramLink(t("transferChat"), transfer));
          if (cleanup) actions.append(telegramLink(t("cleanupChat"), cleanup));
          content.append(element("h3", t("telegramChat")), actions);
          if (cleanup) content.append(element("p", t("chatActionsHelp")));
        }
        if (data.admin) content.append(bandDeleteButton({
          data, band, language, request: accountApi, onDelete: () => location.assign(bandTrashUrl()),
        }));
      }
      else if (trash) showPerformanceTrash(data);
      else if (team || inbox) showTeam(data);
      else if (staffing) showStaffing(data);
      else if (music) showMusic(data);
      else if (proposals) showProposals(data);
      else if (importing) showImport(data);
      else if (repertoire) showRepertoire(data);
      else if (band) showPerformances(data);
      else showHome(data);
      if (focusId) {
        const slot = roster && workspaceParams.get("focus_slot");
        const target = document.getElementById(focusId) || (slot ? document.getElementById(`role-${slot}`) : null);
        target?.scrollIntoView({ block: "center" });
      }
      if (performance && location.hash === "#shared-list")
        document.getElementById("shared-list")?.scrollIntoView({ block: "start" });
      if (performance && workspaceParams.get("published") === "1") {
        status.textContent = t("published");
        workspaceParams.delete("published");
        const clean = new URL(location.href);
        clean.searchParams.delete("published");
        history.replaceState(history.state, "", clean);
      }
      if (login?.enabled) content.append(signOutButton());
      if (profile) {
        const nav = element("nav", "", { class: "workspace-nav profile-nav" });
        nav.append(element("a", gigLabel(language, "title"), { href: gigsUrl() }));
        content.append(nav);
      }
    } catch (error) {
      if (login?.enabled && error.data?.error === "miniapp_auth") {
        showLogin();
        return;
      }
      status.textContent = error.message;
      const retry = element("button", t("retry"), { type: "button" });
      retry.addEventListener("click", load);
      content.append(retry);
    }
  }
  function decision(row) {
    let opening;
    const request = async (operation, payload, method) => {
      opening ??= row.kind === "join" ? api("open_repertoire", { band: row.band_id }, "POST")
        : api("open_team_membership", { membership: row.id }, "POST");
      const { session } = await opening;
      return api(operation, { ...payload, session }, method);
    };
    return quickDecision({ row, language, api: request, refresh: load, status: text => { status.textContent = text; } });
  }
  function applicationCard(row) {
    const item = element("li", "", { class: "application-card" });
    if (row.status === "pending") {
      const link = element("a", "", { href: bandUrl() + "&view=onboarding&join=" + encodeURIComponent(row.id) });
      link.append(element("strong", row.name), element("small", "🟠 " + t("pendingJoin")));
      item.append(link);
    } else {
      const close = element("button", t("close"), { type: "button" });
      const request = crypto.randomUUID();
      close.onclick = async () => {
        close.disabled = true;
        try {
          let result = await api("onboarding_action", { request, action: "dismiss", band: row.id, version: row.version }, "POST");
          for (let i = 0; i < 12 && result.status === "queued"; i++) {
            await new Promise(resolve => setTimeout(resolve, 800));
            result = await api("onboarding_status", { request: result.request });
          }
          if (result.status === "home") item.remove();
          else status.textContent = result.message || t("pending");
        } catch (error) { status.textContent = error.message; }
        finally { close.disabled = false; }
      };
      item.append(element("p", row.name + " · " + (row.status === "approved" ? "✓ " + t("approvedJoin") : t("rejectedJoin"))), close);
    }
    return item;
  }
  function showHome(data) {
    const nav = element("nav", "", { class: "workspace-nav" });
    const incoming = element("a", inboxLabel(language), { href: allInboxUrl() });
    void api("inbox").then(result => {
      if (!incoming.isConnected) return;
      withCount(incoming, result.personal.length + result.admin.length);
      const highlights = element("div", "", { class: "home-invites" });
      for (const row of result.personal.filter(row => row.kind === "team_invite")) {
        const section = element("section", "", { class: "application-card" });
        section.append(element("small", t("invited") + " · " + row.sender), element("h2", row.band),
          element("p", row.roles.join(", ")), decision(row));
        highlights.append(section);
      }
      const gig = result.personal.find(row => row.kind === "gig");
      if (gig) {
        const section = element("section", "", { class: "workspace-nav workspace-options" });
        section.append(element("p", [gig.band, gig.title].filter(Boolean).join(" · ")),
          element("a", t("openInvitation"), { href: inboxDestination(gig), class: "primary" }));
        highlights.append(section);
      }
      if (highlights.childElementCount) content.prepend(highlights);
    }).catch(() => {});
    nav.append(element("a", gigLabel(language, "title"), { href: gigsUrl() }), incoming);
    const actions = [
      element("a", profileLabel(language, "title"), { href: profileUrl() }),
      element("a", bandTrashTitle(language), { href: bandTrashUrl() }),
    ];
    const joinInfo = element("dialog", "", { "aria-label": t("joinBand") });
    const join = element("button", t("joinBand"), { type: "button" });
    join.addEventListener("click", () => joinInfo.showModal());
    const close = element("button", t("close"), { type: "button" });
    close.addEventListener("click", () => joinInfo.close());
    joinInfo.append(element("h2", t("joinBand")), element("p", t("joinBandHelp")),
      element("a", teamLabel(language, "inbox"), { href: inboxUrl() }), close);
    const connect = element("a", t("createBand"), { href: bandUrl() + "&view=connect" });
    const states = element("ul", "", { class: "workspace-list application-list" });
    for (const row of data.applications ?? []) states.append(applicationCard(row));
    const list = element("ul", "", { class: "workspace-list band-list", "data-name-font": "loading" });
    for (const row of data.bands) {
      const item = element("li", "");
      const link = element("a", "", { href: bandUrl(row.id), "aria-label": row.name });
      link.append(element("span", row.name, { class: "band-name" }));
      item.append(link);
      list.append(item);
    }
    if (states.childElementCount) content.append(states);
    if (data.bands.length) {
      content.append(nav, list);
      actions.push(connect, join);
    }
    else {
      const onboarding = element("div", "", { class: "workspace-nav workspace-options first-steps" });
      connect.classList.add("new-band");
      nav.classList.add("workspace-options");
      onboarding.append(element("h2", t("startHere")), connect, join);
      content.append(onboarding, nav);
    }
    content.append(joinInfo);
    header.append(actionsMenu(t("menu"), ...actions));
    const helpLink = element("a", "", { href: helpUrl() });
    helpLink.append(
      element("span", "?", { class: "home-help-icon", "aria-hidden": "true" }),
      element("span", helpTitle(language)),
      element("span", "›", { class: "home-help-arrow", "aria-hidden": "true" }),
    );
    footer.replaceChildren(helpLink);
    footer.hidden = false;
    void bandFont.then(font => { list.dataset.nameFont = font; });
  }
  function inboxDestination(row) {
    const focus = prefix => `&focus=${prefix}-${encodeURIComponent(row.id)}`;
    const origin = "&from_inbox=1";
    if (["team_invite", "roles"].includes(row.kind)) return inboxUrl() + focus("team") + origin;
    if (["gig", "date_change"].includes(row.kind)) return gigsUrl("invitations", 0, row.id) + origin;
    if (["join", "role_request"].includes(row.kind))
      return `${bandUrl(row.band_id, "0", row.page)}&view=team${focus("team")}${origin}`;
    if (row.kind === "catalog")
      return repertoireUrl(row.band_id, { proposals: true, page: row.page }) + focus("catalog") + origin;
    const past = row.past ? "1" : "0";
    if (["replacement", "approve_replacement"].includes(row.kind))
      return `${bandUrl(row.band_id, past)}&view=lineup&performance=${row.performance}${focus("replacement")}${origin}`;
    return performanceUrl(row.band_id, row.performance, past) + `&decision=${row.id}${origin}`;
  }
  async function catalogApi(operation, payload, method) {
    if (operation === "song") {
      const data = await api("repertoire", { band, song: payload.song_id });
      return data.song;
    }
    catalogSession ??= api("open_repertoire", { band }, "POST");
    const opening = catalogSession;
    let session;
    try {
      ({ session } = await opening);
      return await api(operation, { ...payload, session }, method);
    } catch (error) {
      if (catalogSession === opening && (!session || error.data?.error === "miniapp_expired"))
        catalogSession = null;
      throw error;
    }
  }
  async function sharedApi(operation, payload, method) {
    sharedSession ??= api("open_shared", { band, performance }, "POST");
    const opening = sharedSession;
    let session;
    try {
      ({ session } = await opening);
      return await api(operation, { ...payload, session }, method);
    } catch (error) {
      if (sharedSession === opening && (!session || error.data?.error === "miniapp_expired")) sharedSession = null;
      throw error;
    }
  }
  async function gigApi(operation, payload, method, invitation = gigInvitation) {
    if (!gigSessions.has(invitation))
      gigSessions.set(invitation, api("open_gig", { invitation }, "POST"));
    const opening = gigSessions.get(invitation);
    let session;
    try {
      ({ session } = await opening);
      return await api(operation, { ...payload, session }, method);
    } catch (error) {
      if (gigSessions.get(invitation) === opening && (!session || error.data?.error === "miniapp_expired"))
        gigSessions.delete(invitation);
      throw error;
    }
  }
  function openAccount() {
    accountSession ??= api("open_account", {}, "POST").catch(error => {
      accountSession = null;
      throw error;
    });
    return accountSession;
  }
  async function accountApi(operation, payload, method) {
    const opening = openAccount();
    let session;
    try {
      ({ session } = await opening);
      return await api(operation, { ...payload, session }, method);
    } catch (error) {
      if (accountSession === opening && (!session || error.data?.error === "miniapp_expired"))
        accountSession = null;
      throw error;
    }
  }
  async function showPersonalGigs(data) {
    const label = key => gigLabel(language, key);
    if (scheduleSettings) {
      await showScheduleSettings({
        root: content, section: gigSection, language, dateText, request: accountApi,
        refresh: load, status: message => { status.textContent = message; },
      });
      return;
    }
    if (!gigInvitation) {
      const options = [
        element("a", scheduleLabel(language, "busyTitle"), { href: gigsUrl("busy") }),
        element("a", scheduleLabel(language, "calendar"), { href: gigsUrl("calendar") }),
      ];
      if (data.can_manage) options.push(element("a", label("managed"), { href: gigsUrl("managed") }));
      header.append(actionsMenu(t("scheduleOptions"), ...options));
      const tabs = element("nav", "", { class: "workspace-nav section-tabs", "aria-label": label("title") });
      for (const section of ["schedule", "history"])
        tabs.append(element("a", label(section), {
          href: gigsUrl(section), ...(section === gigSection ? { "aria-current": "page" } : {}),
        }));
      content.append(tabs);
      if (data.pending_invitations && gigSection !== "invitations") {
        const nav = element("nav", "", { class: "workspace-nav" });
        nav.append(withCount(element("a", label("invitations"), { href: gigsUrl("invitations") }),
          data.pending_invitations));
        content.append(nav);
      }
      if (gigSection === "managed" || gigSection === "invitations") content.append(element("h2", label(gigSection)));
    }
    if (data.managed) {
      if (!data.managed.length) content.append(element("p", label("empty")));
      showPerformanceCards(data.managed, data, true);
      showPages(data.has_next, index => gigsUrl("managed", index));
      return;
    }
    showGigs({
      root: content, data, language, dateText, refresh: load,
      invitationUrl: (id, status) => gigSection === "history" && status !== "confirmed"
        ? null : gigsUrl(gigSection, page, id),
      setlistUrl: gigsUrl(gigSection, page, gigInvitation, true),
      timingUrl: row => `${bandUrl(row.band_id, "0", page)}&view=timing&performance=${row.performance}&invitation=${row.id}&section=${gigSection}${scheduleOrigin}${invitationBand ? invitationOrigin(invitationBand, invitationPast, invitationPage) : ""}`,
      historyUrl: gigsUrl("history"),
      returnUrl: bandInvitationParent || managedInvitationParent,
      request: gigApi, options: () => api("export_options", { invitation: gigInvitation }),
      requestFor: invitation => (operation, payload, method) => gigApi(operation, payload, method, invitation),
      status: message => { status.textContent = message; },
    });
    if (!gigInvitation) showPages(data.has_next, index => gigsUrl(gigSection, index));
  }
  async function showPersonalInvitation(data) {
    const label = key => personalLabel(language, key);
    if (data.state === "claim") {
      status.textContent = label("busy");
      linkAttempt ??= { api: accountApi, payload: { action: "claim", link: personalLink, request_id: crypto.randomUUID() } };
      const result = await pollRequest(linkAttempt, "personal_link_action", () => content.isConnected);
      if (result?.status === "saved") { linkAttempt = null; await load(); return; }
      if (result?.status === "failed") {
        linkAttempt = null;
        status.textContent = result.message;
      } else {
        const check = element("button", label("check"), { type: "button" });
        check.addEventListener("click", load);
        content.append(check);
      }
      return;
    }
    if (data.kind === "gig" && ["open", "conditional"].includes(data.state)) {
      location.replace(gigsUrl("invitations", 0, data.invitation));
      return;
    }
    if (data.kind === "team" && data.state === "open") {
      const inboxData = await api("team_inbox");
      showTeam({ invitations: inboxData.invitations.filter(row => row.id === data.membership) });
      return;
    }
    content.append(element("p", label(data.state)));
    if (data.state === "accepted") {
      const team = data.kind === "team";
      content.append(element("a", label(team ? "openBand" : "openSchedule"), {
        href: team ? bandUrl(data.band_id) : gigsUrl(),
      }));
    }
  }
  function openRepertoireSong(admin, id, mode) {
    return openSong(id, {
      api: catalogApi,
      language,
      admin,
      archiveLabel: t("archiveSong"),
      refresh: load,
      status: message => { status.textContent = message; },
    }, mode);
  }
  function songButton(label, admin, id = null, mode = "edit") {
    const button = element("button", t(label), { type: "button" });
    button.addEventListener("click", () => openRepertoireSong(admin, id, mode));
    return button;
  }
  function showPerformances(data) {
    const pastPage = past === "1";
    header.append(actionsMenu(t("menu"),
      element("a", t("repertoire"), { href: repertoireUrl(band) }),
      element("a", teamLabel(language, "title"), { href: teamUrl() }),
      element("a", bandSettingsTitle(language), { href: `${bandUrl(band, past, page)}&view=band-settings` }),
      element("a", t("pastPerformances"), { href: bandUrl(band, "1"), ...(pastPage ? { "aria-current": "page" } : {}) }),
      ...(data.admin ? [element("a", performanceLabel(language, "trash"),
        { href: `${bandUrl(band, past)}&view=performance-trash` })] : []),
    ));
    const starting = data.admin && !pastPage && !data.performances.length && data.onboarding?.add_songs && data.onboarding?.invite;
    if (workspaceParams.get("created") === "1") {
      status.textContent = t("started");
      workspaceParams.delete("created");
      history.replaceState(history.state, "", "?" + workspaceParams);
    }
    content.append(element("h2", t(starting ? "gettingStarted" : pastPage ? "past" : "events")));
    if (!pastPage && data.admin) {
      const create = managePerformance("create");
      content.append(create);
      if (openCreate) {
        openCreate = false;
        create.click();
      }
      const actions = element("nav", "", { class: "workspace-nav workspace-options" });
      if (data.onboarding?.add_songs)
        actions.append(element("a", t("addFirstSongs"), { href: repertoireUrl(band) }));
      if (data.onboarding?.invite)
        actions.append(element("a", t("inviteFirstMembers"), { href: `${teamUrl()}&invite=1` }));
      if (actions.childElementCount) content.append(actions);
    }
    if (!pastPage && data.timing_assignments?.length) {
      content.append(element("h3", timingLabel(language)));
      const assigned = element("nav", "", { class: "workspace-nav" });
      for (const event of data.timing_assignments)
        assigned.append(element("a", event.label, { href: `${bandUrl(band)}&view=timing&performance=${event.id}&assigned=1` }));
      content.append(assigned);
    }
    if (!starting && !data.performances.length && !status.textContent) status.textContent = t("noPerformances");
    showPerformanceCards(data.performances, data);
    if (!data.can_edit_draft && data.performances.length)
      content.append(element("p", t("restricted")));
    showPages(data.has_next, (index) => bandUrl(band, past, index));
  }
  function showPerformanceCards(rows, data, managed = false) {
    const list = element("ul", "", { class: "workspace-list band-performances" });
    const invitationLabels = {
      pending: "pendingInvitation", reconfirm: "reconfirmInvitation",
      conditional: "tentativeInvitation", accepted: "replacementInvitation",
    };
    const shortDate = new Intl.DateTimeFormat(language, {
      day: "numeric", month: "short", timeZone: "UTC",
    });
    for (const row of rows) {
      const item = element("li", "");
      const dateLabel = dateText(row.date);
      const { day, month } = Object.fromEntries(
        shortDate.formatToParts(new Date(row.date)).map(({ type, value }) => [type, value]),
      );
      const year = row.date.slice(0, 4);
      const date = element("time", "", { datetime: row.date, class: "performance-calendar", "aria-label": dateLabel });
      date.append(element("span", day, { class: "performance-day", "aria-hidden": "true" }),
        element("span", month.replace(/\.$/, ""), { "aria-hidden": "true" }));
      if (Number(year) !== data.current_year)
        date.append(element("span", year, { class: "performance-year", "aria-hidden": "true" }));
      const eventUrl = managed ? withManagedOrigin(performanceUrl(row.band_id, row.id, "0", 0), page)
        : performanceUrl(band, row.id, past, page);
      const href = !row.invitation ? eventUrl : managed ? gigsUrl("managed", page, row.invitation)
        : gigsUrl("invitations", 0, row.invitation) + invitationOrigin(band, past, page);
      const card = element("a", "", { class: "performance-row", href });
      const label = invitationLabels[row.invitation_status];
      const name = element("div", "", { class: "performance-name" });
      name.append(element("h3", row.title || row.city || t("performance")));
      const details = [managed && row.band, row.title && row.city, label && !row.answer && t(label)].filter(Boolean);
      if (details.length)
        name.append(element("span", details.join(" · "), { class: "performance-caption" }));
      card.append(date, name, element("span", "", { class: "performance-chevron", "aria-hidden": "true" }));
      item.append(card);
      if (row.answer && label) {
        item.append(element("a", t(label), { href, class: "performance-setlist needs-answer" }));
      } else if (row.setlist_access && row.approved) {
        const link = element("a", "", {
          href: `${eventUrl}#shared-list`, class: "performance-setlist approved-setlist status-ready",
        });
        link.append(element("span", "✓", { "aria-hidden": "true" }), t("approvedSetlist"));
        item.append(link);
      } else if (row.setlist_access && data.can_edit_draft) {
        const button = element("button", t("draft"), { type: "button", class: "performance-setlist" });
        button.addEventListener("click", () => openDraft(row.id, button, managed ? row.band_id : band, managed));
        item.append(button);
      }
      list.append(item);
    }
    content.append(list);
  }
  function dateText(value) {
    return new Intl.DateTimeFormat(language, { dateStyle: "medium", timeZone: "UTC" }).format(new Date(value));
  }
  function showTeam(data) {
    const nav = element("nav", "", { class: "workspace-nav" });
    if (team && !teamContact && !ownRoles)
      nav.append(element("a", teamLabel(language, "inbox"), { href: inboxUrl() }));
    if (team && !teamContact && data.admin)
      for (const section of ["contacts", "lineups"])
        nav.append(element("a", staffingLabel(language, section), { href: staffingUrl(section) }));
    content.append(nav);
    const view = teamView({
      root: content, language, dateText, refresh: load, profileLink: telegramLink,
      status: message => { status.textContent = message; },
      contactUrl: id => `${teamUrl(page)}&contact=${encodeURIComponent(id)}`,
      exit: () => location.assign(teamContact ? teamUrl(page) : homeUrl()),
      requests: {
        band,
        link: accountApi,
        group: catalogApi,
        recipient: reference => api("team_recipient", { band, reference }, "POST"),
        personal: membership => {
          let opening;
          return async (operation, payload, method) => {
            opening ??= api("open_team_membership", { membership }, "POST");
            const current = opening;
            let session;
            try {
              ({ session } = await current);
              return await api(operation, { ...payload, session }, method);
            } catch (error) {
              if (opening === current && (!session || error.data?.error === "miniapp_expired"))
                opening = null;
              throw error;
            }
          };
        },
      },
    });
    if (inbox || personalLink) view.renderInbox(data.invitations);
    else if (teamContact) view.renderContact(data);
    else {
      view.renderTeam(data, ownRoles);
      if (openInvite && data.admin) {
        openInvite = false;
        view.openInvite();
      }
      showPages(data.has_next, teamUrl);
    }
  }
  function showStaffing(data) {
    const label = key => staffingLabel(language, key);
    const nav = element("nav", "", { class: "workspace-nav" });
    const listUrl = staffingUrl(staffing, page, query);
    if (!staffRecord) {
      const other = staffing === "contacts" ? "lineups" : "contacts";
      nav.append(element("a", label(other), { href: staffingUrl(other) }));
    }
    content.append(nav);
    if (!staffRecord) {
      const form = element("form", "", { method: "get", action: "./", class: "workspace-search" });
      for (const [name, value] of Object.entries({ workspace: "1", band, past, view: `staff-${staffing}` }))
        form.append(element("input", "", { type: "hidden", name, value }));
      form.append(element("label", label("search"), { for: "staff-query" }),
        element("input", "", { type: "search", name: "query", value: query, maxlength: "200", id: "staff-query" }),
        element("button", label("search"), { type: "submit" }));
      content.append(form);
    }
    showStaffDirectory({
      root: content, language, data, section: staffing, listUrl, query,
      recordUrl: id => staffingUrl(staffing, page, query, id),
      request: catalogApi, preview: body => api("staff_lineup_preview", { ...body, band }, "POST"),
      recipient: reference => api("team_recipient", { band, reference }, "POST"),
      refresh: load, status: message => { status.textContent = message; },
    });
    if (!staffRecord) showPages(data.has_next, index => staffingUrl(staffing, index, query));
  }
  function managePerformance(action, info) {
    return performanceAction({
      action, performance: info, language, dateText, request: catalogApi,
      readOptions: () => api("performance_options", { band }),
      readHistory: page => api("performance_history", { band, page }),
      onDone: result => {
        const tab = result.past ? "1" : "0";
        if (action === "delete") location.assign(managedPage === null ? bandUrl(band, past) : performanceParent());
        else if (action === "update" && tab === past) return load();
        else location.assign(withManagedOrigin(performanceUrl(band, result.performance, tab, 0)));
      },
    });
  }
  function showPerformanceTrash(data) {
    const tManage = key => performanceLabel(language, key);
    content.append(element("h2", tManage("trash")));
    if (!data.performances.length) status.textContent = tManage("empty");
    const list = element("ul", "", { class: "workspace-list" });
    for (const row of data.performances) {
      const item = element("li", "");
      item.append(element("h3", row.title || dateText(row.date)),
        element("p", [row.title ? dateText(row.date) : "", `${tManage("until")} ${dateText(row.until)}`].filter(Boolean).join(" · ")),
        managePerformance("restore", row));
      list.append(item);
    }
    content.append(list);
    showPages(data.has_next, index => `${bandUrl(band, past, index)}&view=performance-trash`);
  }
  function showPerformance(data) {
    const info = data.performance, list = data.setlist;
    const rosterUrl = withManagedOrigin(`${bandUrl(band, past, page)}&view=lineup&performance=${encodeURIComponent(performance)}`);
    const timingUrl = withManagedOrigin(`${bandUrl(band, past, page)}&view=timing&performance=${info.id}`);
    bandContext.textContent = data.band;
    bandContext.hidden = false;
    title.classList.add("performance-title");
    const details = [];
    if (data.admin) details.push(managePerformance("update", info));
    details.push(element("a", t("participants"), { href: rosterUrl }));
    if (data.can_view_timing) details.push(element("a", timingLabel(language), {
      href: timingUrl,
    }));
    if (data.admin) {
      const remove = managePerformance("delete", info);
      remove.classList.add("destructive");
      details.push(remove);
    }
    header.append(actionsMenu(t("performanceActions"), ...details));
    content.append(element("p", [dateText(info.date), info.city, info.type].filter(Boolean).join(" · "),
      { class: "performance-meta" }));
    if (info.info) content.append(element("p", info.info, { class: "performance-info" }));
    if (data.readiness) showReadiness({
      root: content, readiness: data.readiness, approved: list.approved, language, roster: rosterUrl, timing: timingUrl,
    });
    const sharedHeading = element("div", "", { id: "shared-list", class: "workspace-heading shared-setlist-heading" });
    sharedHeading.append(element("h2", t("shared")));
    content.append(sharedHeading,
      element("p", `${t(list.approved ? "approvedVersion" : "workingVersion")} · ${t("version")} ${list.version}`));
    const timing = [`${t("total")} ${clock(list.seconds)}`];
    if (info.planned_seconds) timing.push(`${t("planned")} ${clock(info.planned_seconds)}`);
    content.append(element("p", timing.join(" · "), { class: "performance-timing" }));
    let editorButton;
    if (data.can_edit_draft && !list.approved) {
      editorButton = element("button", t("draft"), { type: "button", class: "primary" });
      editorButton.addEventListener("click", () => openDraft(info.id, editorButton));
    }
    mountSharedSetlist({
      root: content, sharedHeading, data, language, editorButton, decision: initialDecision, linkedVariant,
      read: (operation, params = {}, method) => api(operation, { band, performance, ...params }, method),
      request: sharedApi, refresh: load, status: message => { status.textContent = message; },
    });
    initialDecision = null;
    linkedVariant = null;
    if (list.entries.length) {
      const rows = element("ol", "", { class: "workspace-list shared-setlist", "aria-label": t("shared") });
      const numbers = numbered(list.entries);
      for (const [index, row] of list.entries.entries()) {
        const item = element("li", "", { class: row.kind === "pause" ? "shared-pause" : "" });
        const name = row.kind === "pause" ? row.label ?? t("pause") : row.title;
        const details = [row.bpm ? `${row.bpm} BPM` : null, row.lights, row.comment].filter(Boolean).join(" · ");
        const title = element("span", name);
        if (details) title.append(element("small", details));
        item.append(element("span", numbers[index], { "aria-hidden": "true" }), title,
          element("span", clock(row.duration_seconds), { class: "workspace-duration" }));
        rows.append(item);
      }
      content.append(rows);
    } else content.append(element("p", t("noEntries")));
  }
  function showPerformanceRoster(data) {
    showRoster({
      root: content, data, band, language, dateText, request: sharedApi, personalRequest: accountApi,
      preview: body => api("staff_lineup_preview", { ...body, band }, "POST"),
      recipient: reference => api("team_recipient", { band, reference }, "POST"),
      refresh: load, status: message => { status.textContent = message; },
    });
  }
  function showRepertoire(data) {
    if (data.song) {
      content.append(element("h2", data.song.title));
      if (data.song.archived) content.append(element("p", t("archived")));
      const details = element("dl", "", { class: "song-details" });
      for (const [label, value] of [
        [t("duration"), data.song.duration], ["BPM", data.song.bpm],
        [t("lights"), data.song.lights], [t("comment"), data.song.comment],
        [t("aliases"), data.song.aliases.join(" · ")],
      ]) {
        if (value) details.append(element("dt", label), element("dd", value));
      }
      content.append(details);
      const actions = element("div", "", { class: "toolbar" });
      if (data.song.archived && data.admin)
        actions.append(songButton("restoreSong", true, data.song.id, "restore"));
      if (!data.song.archived) {
        actions.append(songButton("editSong", data.admin, data.song.id));
        if (!directSongOpened) {
          directSongOpened = true;
          void openRepertoireSong(data.admin, data.song.id, "edit");
        }
      }
      content.append(actions);
      return;
    }
    const empty = !query && !data.page && !data.songs.length;
    const heading = element("div", "", { class: "workspace-heading" });
    heading.append(element("h2", t("repertoire")));
    const bulk = data.admin && archived === "0" ? [
      element("a", t(empty ? "pasteTable" : "importSongs"), { href: repertoireUrl(band, { importing: true }) }),
      element("a", t("music"), { href: repertoireUrl(band, { music: true }) }),
    ] : [];
    if (bulk.length && !empty) heading.append(actionsMenu(t("addInBulk"), ...bulk));
    const tabs = element("nav", "", { class: "workspace-nav section-tabs", "aria-label": t("repertoire") });
    content.append(heading, tabs);
    for (const [tab, key] of [["0", "active"], ["1", "archive"]]) {
      tabs.append(element("a", t(key), {
        href: repertoireUrl(band, { archived: tab, query }),
        ...(archived === tab ? { "aria-current": "page" } : {}),
      }));
    }
    if (!empty) {
      const form = element("form", "", { action: "./", method: "get", class: "workspace-search" });
      for (const [name, value] of Object.entries({ workspace: "1", band, view: "repertoire", archived }))
        form.append(element("input", "", { type: "hidden", name, value }));
      form.append(
        element("label", t("search"), { for: "repertoire-query" }),
        element("input", "", { name: "query", type: "search", value: query, maxlength: "200", id: "repertoire-query" }),
        element("button", t("search"), { type: "submit" }),
      );
      content.append(form);
    }
    if (archived === "0") {
      const actions = element("div", "", { class: empty ? "workspace-nav workspace-options" : "toolbar" });
      const add = songButton("addSong", data.admin);
      add.classList.add("primary");
      actions.append(add);
      if (empty) actions.append(...bulk);
      content.append(actions);
    }
    if (!data.songs.length) status.textContent = t(query ? "noMatches" : "noSongs");
    const groups = new Map();
    for (const row of data.songs) {
      const first = Array.from(row.title.trim())[0] ?? "";
      const initial = /^\p{L}$/u.test(first) ? first.toLocaleUpperCase(language).replace("Ё", "Е") : "#";
      if (!groups.has(initial)) {
        const id = "repertoire-letter-" + groups.size;
        const section = element("section", "", { class: "repertoire-letter", "aria-labelledby": id });
        const list = element("ul", "", { class: "workspace-list repertoire-songs" });
        section.append(element("h3", initial, { id }), list);
        content.append(section);
        groups.set(initial, list);
      }
      const item = element("li", "");
      const link = element("a", "", { href: repertoireUrl(band, { archived, page: data.page, query, song: row.id }) });
      link.append(element("span", row.title, { class: "repertoire-song-title" }),
        element("span", row.duration, { class: "repertoire-song-duration" }),
        element("span", archived === "0" ? "✎" : "›", { class: "repertoire-song-icon", "aria-hidden": "true" }));
      if (archived === "0") link.addEventListener("click", event => {
        if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        void openRepertoireSong(data.admin, row.id, "edit");
      });
      item.append(link);
      groups.get(initial).append(item);
    }
    showPages(data.has_next, (index) => repertoireUrl(band, { archived, page: index, query }), data.page);
    if (data.admin && data.pending_proposals) {
      const nav = element("nav", "", { class: "workspace-nav" });
      nav.append(withCount(element("a", t("proposals"), { href: repertoireUrl(band, { proposals: true }) }),
        data.pending_proposals));
      content.append(nav);
    }
  }
  function showImport(data) {
    if (!data.admin) {
      status.textContent = t("adminOnly");
      return;
    }
    repertoireImport({
      root: content, language,
      preview: input => api("repertoire_import_preview", { ...input, band }, "POST"),
      request: catalogApi,
    });
  }
  function showMusic(data) {
    repertoireMusic({
      root: content, language, band: data.band, search: data.search,
      read: () => api("music_search", { band }), request: catalogApi,
    });
  }
  const decisions = new Map();
  function showProposals(data) {
    content.append(element("h2", t("proposals")));
    if (!data.proposals.length) status.textContent = t("noProposals");
    const list = element("ul", "", { class: "workspace-list" });
    for (const row of data.proposals) {
      const item = element("li", "", { id: `catalog-${row.id}` });
      const fields = row.fields;
      item.append(element("h3", fields.title || fields.alias), element("p", `${t("proposedBy")}: ${row.author}`));
      const details = element("dl", "", { class: "song-details" });
      for (const [label, value] of [
        [t("forSong"), row.original_title], [t("duration"), fields.duration_seconds && clock(fields.duration_seconds)],
        ["BPM", fields.bpm], [t("lights"), fields.lights], [t("comment"), fields.comment],
        [t("aliases"), fields.alias || (fields.aliases ? fields.aliases.join(" · ") || "—" : null)],
      ]) {
        if (value) details.append(element("dt", label), element("dd", value));
      }
      item.append(details);
      const actions = element("div", "", { class: "toolbar" });
      decisionButtons(row.id, actions);
      item.append(actions);
      list.append(item);
    }
    content.append(list);
    showPages(data.has_next, index => repertoireUrl(band, { proposals: true, page: index }), data.page);
  }
  function decisionButtons(proposalId, container) {
    const existing = decisions.get(proposalId);
    container.replaceChildren();
    for (const approve of existing ? [existing.payload.approve] : [true, false]) {
      const button = element("button", t(existing ? "check" : approve ? "approve" : "reject"), { type: "button" });
      button.addEventListener("click", () => decideProposal(proposalId, approve, container));
      container.append(button);
    }
  }
  async function decideProposal(proposalId, approve, container) {
    const attempt = decisions.get(proposalId) ?? {
      payload: { proposal_id: proposalId, approve, request_id: crypto.randomUUID() },
    };
    decisions.set(proposalId, attempt);
    for (const button of container.querySelectorAll("button")) button.disabled = true;
    status.textContent = t("pending");
    try {
      let result = attempt.receipt
        ? await catalogApi("catalog_status", { request: attempt.receipt })
        : await catalogApi("catalog_decide", attempt.payload, "POST");
      attempt.receipt = result.request;
      for (let i = 0; result.status === "pending" && i < 10; i++) {
        await new Promise(resolve => setTimeout(resolve, 1000));
        result = await catalogApi("catalog_status", { request: attempt.receipt });
      }
      if (result.status === "pending") return;
      decisions.delete(proposalId);
      await load();
      status.textContent = result.status === "failed" ? result.message : t(result.approved ? "approved" : "rejected");
    } catch (error) {
      if (error.data && !attempt.receipt) decisions.delete(proposalId);
      status.textContent = error.message;
    } finally {
      decisionButtons(proposalId, container);
    }
  }
  function showPages(hasNext, href, currentPage = page) {
    const pages = element("nav", "", { class: "workspace-nav" });
    if (currentPage > 0) pages.append(element("a", t("previous"), { href: href(currentPage - 1) }));
    if (hasNext) pages.append(element("a", t("next"), { href: href(currentPage + 1) }));
    if (pages.childElementCount) content.append(pages);
  }
  let opening = false;
  async function openDraft(performanceId, button, groupId = band, managed = false) {
    if (opening) return;
    opening = true;
    button.disabled = true;
    status.textContent = t("loading");
    try {
      const { session } = await api("open_draft", { band: groupId, performance: performanceId }, "POST");
      const parent = `&performance=${encodeURIComponent(performanceId)}${performance ? "" : "&draft_from=list"}`;
      const url = `${bandUrl(groupId, past, managed ? 0 : page)}&view=draft${parent}`;
      const destination = withManagedOrigin(url, managed ? page : managedPage);
      location.assign(`${destination}#session=${encodeURIComponent(session)}`);
    } catch (error) {
      status.textContent = error.message;
      button.disabled = false;
      opening = false;
    }
  }
  await load();
}
