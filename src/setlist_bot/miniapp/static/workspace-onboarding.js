const copy = {
  ru: {
    setup: "Подключить коллектив", join: "Вступить в коллектив",
    review: "Подтвердите подключение в чате коллектива. Это может сделать его владелец.",
    requested: "Заявка на рассмотрении. Администратор коллектива подтвердит вступление.",
    cancelled: "Подключение отменено.", expired: "Срок запроса истёк.",
    waiting: "Проверяем запрос…", check: "Проверить статус",
    name: "Имя в коллективе", title: "Название коллектива",
    roles: "Роли в коллективе", other: "Своя роль", apply: "Отправить заявку",
    rolesRequired: "Выберите или укажите хотя бы одну роль.",
    allow: "Получать личные уведомления", allowed: "Личные уведомления включены.",
  },
  en: {
    setup: "Connect a band", join: "Join the band",
    review: "The Telegram chat owner can confirm the connection in the band chat.",
    requested: "Application under review. A band administrator will confirm membership.",
    cancelled: "The connection was cancelled.", expired: "The request expired.",
    waiting: "Checking your request…", check: "Check status",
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

export function onboardingView({ root, data, api, scope, requestId, onRequest, refresh, goBand, goInvite }) {
  const t = copy[data.language];
  const status = el("p", "", { role: "status" });
  const check = el("button", t.check, { type: "button", hidden: "" });
  const form = el("form", "", { class: "import-fields" });
  let pending = requestId, busy = false, tries = 0;
  if (data.state === "member") { goBand(data.band_id); return; }
  if (data.state === "invited") { goInvite(data.membership); return; }
  root.append(status, check);
  if (data.state === "requested") {
    status.textContent = t.requested;
    const notifications = notificationButton(data.language);
    if (notifications) root.append(notifications);
    check.hidden = false;
    check.addEventListener("click", refresh);
    return;
  }
  const setup = data.state === "setup";
  const name = el("input", "", { id: "onboard-name", maxlength: "200", required: "" });
  name.value = setup ? data.title : data.name;
  form.append(el("label", setup ? t.title : t.name, { for: name.id }), name);
  const roles = [];
  const other = el("input", "", { id: "onboard-other", maxlength: "200" });
  if (!setup) {
    const choices = el("fieldset", "", { class: "onboarding-roles" });
    choices.append(el("legend", t.roles));
    for (const role of data.roles) {
      const option = el("input", "", { type: "checkbox", value: role });
      roles.push(option);
      const label = el("label");
      label.append(option, role);
      choices.append(label);
    }
    form.append(choices, el("label", t.other, { for: other.id }), other);
  }
  const submit = el("button", setup ? t.setup : t.apply, { type: "submit", class: "primary" });
  form.append(submit);
  root.insertBefore(form, status);
  check.addEventListener("click", poll);
  form.addEventListener("submit", async event => {
    event.preventDefault();
    if (busy) return;
    const selected = [...roles.filter(role => role.checked).map(role => role.value), other.value.trim()]
      .filter(Boolean).join("\n");
    if (!setup && !selected) { status.textContent = t.rolesRequired; return; }
    busy = submit.disabled = true;
    pending ??= crypto.randomUUID();
    status.textContent = t.waiting;
    try {
      const result = await api("onboarding_action", { ...scope, request: pending,
        action: setup ? "setup" : "join", name: name.value, roles: selected }, "POST");
      pending = result.request ?? pending;
      onRequest(pending);
      tries = 0;
      show(result);
    } catch (error) {
      if (error.data && !["busy", "unavailable"].includes(error.data.error)) pending = null;
      status.textContent = error.message;
      submit.disabled = false;
    } finally { busy = false; }
  });
  if (pending) void poll();

  async function poll() {
    if (busy || !pending || !form.isConnected) return;
    busy = true;
    try {
      show(await api("onboarding_status", { request: pending }));
    } catch (error) {
      status.textContent = error.message;
      check.hidden = false;
    } finally { busy = false; }
  }

  function show(result) {
    if (result.status === "completed") { goBand(result.band); return; }
    if (["requested", "invited", "member"].includes(result.status)) { void refresh(); return; }
    if (["failed", "expired", "cancelled"].includes(result.status)) {
      status.textContent = result.message || t[result.status];
      pending = null;
      onRequest(null);
      form.hidden = submit.disabled = false;
      check.hidden = true;
      return;
    }
    form.hidden = true;
    status.textContent = result.status === "review" ? t.review : t.waiting;
    check.hidden = false;
    if (++tries <= 20) setTimeout(poll, 1800);
  }
}
