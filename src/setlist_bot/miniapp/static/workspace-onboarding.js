import { confirmAction } from "./workspace-request-dialog.js";

const copy = {
  ru: {
    setup: "Создание коллектива", join: "Вступить в коллектив",
    review: "Запрос отправлен в чат. Владелец чата должен подтвердить создание коллектива.",
    requested: "Заявка на рассмотрении. Администратор коллектива подтвердит вступление.",
    cancelled: "Подключение отменено.", expired: "Срок запроса истёк.",
    waiting: "Проверяем запрос…", check: "Проверить статус",
    sending: "Отправляем запрос…",
    delayed: "Запрос ещё обрабатывается. Нажмите «Проверить статус», чтобы обновить результат.",
    statusUnavailable: "Не удалось проверить статус. Нажмите «Проверить статус», чтобы повторить.",
    submitUnavailable: "Не удалось отправить запрос. Повторите попытку.",
    backToChat: "Вернуться в Telegram",
    name: "Имя в коллективе", title: "Название коллектива",
    roles: "Роли в коллективе", other: "Своя роль", apply: "Отправить заявку",
    rolesRequired: "Выберите или укажите хотя бы одну роль.",
    allow: "Получать уведомления в Telegram", allowed: "Личные уведомления включены.",
  },
  en: {
    setup: "Create a band", join: "Join the band",
    review: "The Telegram chat owner can confirm the connection in the band chat.",
    requested: "Application under review. A band administrator will confirm membership.",
    cancelled: "The connection was cancelled.", expired: "The request expired.",
    waiting: "Checking your request…", check: "Check status",
    sending: "Sending your request…",
    delayed: "Your request is still being processed. Tap Check status to see the latest result.",
    statusUnavailable: "Couldn't check the status. Tap Check status to try again.",
    submitUnavailable: "Couldn't send your request. Please try again.",
    backToChat: "Back to Telegram",
    name: "Name in the band", title: "Band name",
    roles: "Roles in the band", other: "Another role", apply: "Submit application",
    rolesRequired: "Select or enter at least one role.",
    allow: "Enable private notifications", allowed: "Private notifications are enabled.",
  },
};

function el(tag, text = "", attributes = {}) {
  const node = document.createElement(tag);
  node.textContent = text;
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  return node;
}

export function notificationButton(language) {
  const app = window.Telegram?.WebApp;
  if (!app?.initData || !app.requestWriteAccess || app.initDataUnsafe?.user?.allows_write_to_pm
    || app.isVersionAtLeast?.("6.9") === false
    || sessionStorage.getItem("notifications-granted")) return null;
  const t = copy[language];
  const button = el("button", t.allow, { type: "button" });
  button.addEventListener("click", () => app.requestWriteAccess(allowed => {
    if (!allowed) return;
    sessionStorage.setItem("notifications-granted", "1");
    button.replaceWith(el("p", t.allowed, { role: "status" }));
  }));
  return button;
}

export function rolePicker(language, choices, selected = [], id = "onboard-other", optional = false) {
  const ru = language === "ru";
  const root = el("fieldset", "", { class: "onboarding-roles" });
  root.append(el("legend", ru ? "Ваши роли в коллективе" : "Your roles in the band"),
    el("small", optional ? (ru ? "Необязательно. Можно выбрать несколько." : "Optional. Choose any that apply.")
      : (ru ? "Можно выбрать несколько." : "Choose any that apply.")));
  const chips = el("div", "", { class: "role-chips" });
  const toggles = [...new Set([...selected, ...choices])].map(role => {
    const item = el("button", role, { type: "button", "aria-pressed": String(selected.includes(role)) });
    item.addEventListener("click", () => item.setAttribute("aria-pressed", String(item.getAttribute("aria-pressed") !== "true")));
    chips.append(item);
    return item;
  });
  const other = el("textarea", "", { id, rows: "1", maxlength: "4000",
    placeholder: ru ? "Например, звукорежиссёр FOH" : "For example, FOH engineer" });
  root.append(chips, el("label", ru ? "Другая роль" : "Other role", { for: id }), other);
  return { root, value: () => [...toggles.filter(item => item.getAttribute("aria-pressed") === "true")
    .map(item => item.textContent), other.value.trim()].filter(Boolean).join("\n") };
}

export function onboardingView({ root, data, api, scope, requestId, onRequest, refresh, goBand, goInvite, home }) {
  const t = copy[data.language], ru = data.language === "ru";
  if (data.state === "member") { goBand(data.band_id); return; }
  if (data.state === "invited") { goInvite(data.membership); return; }
  const setup = data.state === "setup", requested = data.state === "requested";
  const status = el("p", "", { id: "onboarding-status", role: "status" });
  const check = el("button", t.check, { type: "button", hidden: "" });
  const backToChat = el("button", t.backToChat, { type: "button", hidden: "" });
  const form = el("form", "", { class: "import-fields" });
  const name = el("input", "", { id: "onboard-name", maxlength: "200", required: "" });
  name.value = (setup ? data.title : data.name) || "";
  const picker = rolePicker(data.language, data.roles, data.preferred, "onboard-other", setup);
  const submitLabel = requested ? (ru ? "Сохранить роли" : "Save roles") : !setup ? t.apply
    : data.owner ? (ru ? "Создать коллектив" : "Create band")
      : (ru ? "Отправить на подтверждение" : "Request approval");
  const submit = el("button", submitLabel, {
    type: "submit", class: "primary", "aria-describedby": status.id,
  });
  const summary = el("div", "", { class: "application-status" });
  let pending = requestId, busy = false, tries = 0, timer;
  if (requested) {
    summary.append(el("h2", ru ? "✓ Заявка отправлена" : "✓ Application submitted"),
      el("p", data.preferred.join(", ")), el("p", ru
        ? "Администратор рассмотрит вашу заявку. Решение появится в «Моих коллективах» и в личном чате, если уведомления доступны."
        : "An administrator will review your application. Check My bands or your Telegram messages for the decision."));
    const notifications = notificationButton(data.language);
    if (notifications) summary.append(notifications);
    const actions = el("div", "", { class: "workspace-nav" });
    const edit = el("button", ru ? "Изменить роли" : "Edit roles", { type: "button" });
    const cancel = el("button", ru ? "Отозвать заявку" : "Withdraw application", { type: "button", class: "destructive" });
    const back = el("button", ru ? "Отмена" : "Cancel", { type: "button" });
    edit.onclick = () => { summary.hidden = true; form.hidden = false; };
    back.onclick = refresh;
    cancel.onclick = async () => {
      const question = ru ? "Отозвать заявку в «" + data.band + "»?" : "Withdraw your application to " + data.band + "?";
      if (await confirmAction(question, ru ? "Отозвать" : "Withdraw", data.language)) send("withdraw");
    };
    actions.append(edit, cancel);
    summary.append(actions);
    form.append(picker.root, submit, back);
    form.hidden = true;
    check.hidden = false;
  } else {
    form.append(el("label", setup ? t.title : ru ? "Как вас представить коллективу?" : "Your name in the band", { for: name.id }), name, picker.root, submit);
  }
  root.append(summary, form, status, check, backToChat);
  backToChat.onclick = () => window.Telegram.WebApp.close();
  check.onclick = () => {
    if (busy) return;
    tries = 0;
    if (pending) void poll();
    else void refresh();
  };
  form.onsubmit = event => {
    event.preventDefault();
    void send(setup ? "setup" : requested ? "edit" : "join");
  };
  if (pending) {
    status.textContent = t.waiting;
    void poll();
  }

  function showStatus(message, reveal = false) {
    status.textContent = message;
    if (reveal) requestAnimationFrame(() => status.scrollIntoView({ block: "nearest" }));
  }

  function schedulePoll(exhaustedMessage) {
    if (++tries <= 20) timer = setTimeout(poll, 1800);
    else if (exhaustedMessage) showStatus(exhaustedMessage, true);
  }

  async function send(action) {
    if (busy) return;
    const roles = picker.value();
    if (!roles && ["edit", "join"].includes(action)) { showStatus(t.rolesRequired, true); return; }
    if (roles.split(/[,;\n]/).some(role => role.trim().length > 100)) {
      showStatus(ru ? "Укажите до 100 символов на роль." : "Use up to 100 characters per role.", true);
      return;
    }
    submit.disabled = busy = true;
    backToChat.hidden = true;
    showStatus(t.sending, true);
    try {
      pending ??= crypto.randomUUID();
      const result = await api("onboarding_action", { ...scope, request: pending, action, name: name.value, roles, version: data.version }, "POST");
      pending = result.request ?? pending;
      onRequest(pending);
      tries = 0;
      show(result);
    } catch (error) {
      if (error.data && !["busy", "unavailable"].includes(error.data.error)) pending = null;
      showStatus(error.data?.message || t.submitUnavailable, true);
      submit.disabled = false;
    } finally { busy = false; }
  }

  async function poll() {
    if (busy || !pending || !form.isConnected) return;
    clearTimeout(timer);
    busy = true;
    try { show(await api("onboarding_status", { request: pending })); }
    catch (error) {
      check.hidden = false;
      if (!error.data || ["busy", "unavailable"].includes(error.data.error)) {
        showStatus(t.waiting);
        schedulePoll(t.statusUnavailable);
      } else showStatus(error.data.message || t.statusUnavailable, true);
    }
    finally { busy = false; }
  }

  function show(result) {
    clearTimeout(timer);
    if (!form.isConnected) return;
    if (result.status === "completed") { goBand(result.band, true); return; }
    if (result.status === "home") { location.replace(home); return; }
    if (["requested", "invited", "member"].includes(result.status)) {
      onRequest(null); void refresh(); return;
    }
    if (["failed", "expired", "cancelled"].includes(result.status)) {
      pending = null;
      onRequest(null);
      summary.hidden = submit.disabled = false;
      form.hidden = requested;
      check.hidden = !requested;
      backToChat.hidden = result.error !== "onboarding_join_chat" || !window.Telegram?.WebApp?.close;
      showStatus(result.message || t[result.status], true);
      return;
    }
    form.hidden = summary.hidden = true;
    showStatus(result.status === "review" ? t.review : t.waiting, tries === 0);
    check.hidden = false;
    schedulePoll(result.status === "review" ? null : t.delayed);
  }
}
