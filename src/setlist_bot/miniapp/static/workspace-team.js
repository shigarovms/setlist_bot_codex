import { withBotLabels } from "./bot-labels.js";
import { rolePicker } from "./workspace-onboarding.js";
import { requestDialog, pollRequest, confirmAction } from "./workspace-request-dialog.js";
import { performerCaption } from "./workspace-staffing.js";
import { personalLabel, personalLinkTools, personalUsername } from "./workspace-personal-link.js";

const copy = withBotLabels("workspace-team", {
  ru: {
    byChat: "Пригласить через общий чат", byLink: "Пригласить по ссылке", byName: "Пригласить по @username",
    chatHelp: "Участники сами укажут роли. Вам останется подтвердить заявки.",
    linkHelp: "Отправьте ссылку нужным людям в любом мессенджере.",
    nameHelp: "Предложите конкретному человеку одну или несколько ролей.",
    sendInvite: "Отправить приглашение", sent: "Приглашение отправлено на доставку.",
    from: "Приглашает", choose: "Выберите или укажите хотя бы одну роль.", propose: "Предложите роли",
    unknown: "Бот пока не знает этот аккаунт. Проверьте @username или создайте персональную ссылку.",
    copy: "Скопировать ссылку", copied: "Ссылка скопирована.", share: "Поделиться ссылкой", renew: "Обновить ссылку",
    linkNote: "По ссылке можно подать заявку. Доступ появится только после одобрения администратором.",
    rotate: "Создать новую ссылку? Старая перестанет действовать для всех.",
    accept: "Принять", declineShort: "Отклонить", ask: "Отклонить заявку", inviteQuestion: "Отклонить приглашение",
    applied: "Решение сохранено.", accepted: "Вы вступили в коллектив.", joined: "Открыть коллектив",
    already: "Действующие роли сохранены. Новое приглашение не требуется.",
    inbox: "Приглашения в команду", back: "К коллективу",
    roles: "Роли", myRoles: "Мои роли", noRoles: "Роли не назначены", empty: "Приглашений в команду пока нет.",
    owner: "Владелец", admin: "Администратор", member: "Участник", active: "В команде",
    pending: "Заявка на вступление", invited: "Ожидает ответа", left: "Покинул команду",
    waiting: "Предложенные роли", requested: "Запрошенные роли",
    inviteIntro: "Приглашение даёт доступ к коллективу после принятия.",
    addIntro: "Коллектив предлагает вам дополнительные роли.",
    reference: "@username", roleInput: "Роли, по одной на строку",
    request_roles: "Запросить новые роли",
    removeHelp: "Подтверждённое участие в будущих выступлениях сохранится.",
    gigs: "Подтверждённые будущие выступления", noGigs: "Подтверждённых будущих выступлений нет.",
    transfer: "Передать владение",
    transferHelp: "Введите название коллектива для подтверждения передачи владения.",
    hidden: "Скрыт из подбора", priority: "Приоритет",
    roleHelp: "Участник сохранит доступ к коллективу и своим выступлениям.",
    preview: "Предпросмотр", close: "Закрыть", check: "Проверить результат",
    busy: "Запрос обрабатывается…", done: "Изменения сохранены.", reload: "Обновить список",
  },
  en: {
    byChat: "Invite in the group chat", byLink: "Invite by link", byName: "Invite by @username",
    chatHelp: "Members choose their roles. You review applications.",
    linkHelp: "Share a link in any messenger.", nameHelp: "Offer roles to a specific person.",
    sendInvite: "Send invitation", sent: "Invitation queued for delivery.", propose: "Offer roles",
    from: "Invited by", choose: "Select or enter at least one role.", unknown: "Account not found. Check the username or create a personal link.",
    copy: "Copy link", copied: "Link copied.", share: "Share link", renew: "Refresh link",
    linkNote: "Anyone with the link can apply. An administrator must approve each application.",
    rotate: "Generate a new link? The old one will stop working for everyone.",
    accept: "Accept", declineShort: "Decline", ask: "Decline application", inviteQuestion: "Decline invitation",
    applied: "Decision saved.", accepted: "You joined the band.", joined: "Open band",
    already: "Existing roles retained. No new invitation needed.",
    inbox: "Team invitations", back: "Back to band",
    roles: "Roles", myRoles: "My roles", noRoles: "No roles assigned", empty: "No team invitations yet.",
    owner: "Owner", admin: "Administrator", member: "Member", active: "On the team",
    pending: "Membership application", invited: "Awaiting response", left: "Left the team",
    waiting: "Proposed roles", requested: "Requested roles",
    inviteIntro: "Accepting the invitation gives you access to the band.",
    addIntro: "The band has offered you additional roles.",
    reference: "@username", roleInput: "Roles, one per line",
    request_roles: "Request new roles",
    removeHelp: "Confirmed bookings for upcoming performances will be kept.",
    gigs: "Confirmed upcoming performances", noGigs: "There are no confirmed upcoming performances.",
    transfer: "Transfer ownership",
    transferHelp: "Enter the band name to confirm the ownership transfer.",
    hidden: "Hidden from suggestions", priority: "Priority",
    roleHelp: "The member will keep access to the band and their performances.",
    preview: "Preview", close: "Close", check: "Check result",
    busy: "Processing your request…", done: "Changes saved.", reload: "Refresh list",
  },
});

export function teamLabel(language, key) { return copy[language][key]; }

function el(tag, text = "", attributes = {}) {
  const node = document.createElement(tag);
  node.textContent = text;
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  return node;
}

function button(text, handler, primary = false) {
  const node = el("button", text, { type: "button", ...(primary ? { class: "primary" } : {}) });
  node.addEventListener("click", handler);
  return node;
}

export function quickDecision({ row, language, api, refresh, status }) {
  const t = copy[language];
  const root = el("div", "", { class: "toolbar" });
  const joining = row.kind === "join";
  let running = false, attempt;
  const run = async accept => {
    if (running) return;
    if (!attempt && !accept) {
      const question = [joining ? t.ask : t.inviteQuestion, row.band, row.subject].filter(Boolean).join(" · ") + "?";
      if (!await confirmAction(question, t.declineShort, language)) return;
    }
    running = true;
    yes.disabled = no.disabled = true;
    status(t.busy);
    const action = joining ? (accept ? "approve" : "reject") : "respond";
    attempt ??= { api, payload: { action, target: row.id, version: row.version, request_id: crypto.randomUUID(),
      ...(!joining ? { accept } : {}) } };
    try {
      const result = await pollRequest(attempt, "team_action", () => root.isConnected);
      if (!result) return;
      if (result.status === "pending") {
        yes.hidden = no.hidden = true;
        retry.hidden = retry.disabled = false;
        return;
      }
      await refresh();
      status(result.status === "failed" ? result.message : accept && !joining && row.kind !== "roles" ? t.accepted : t.applied);
    } catch (error) {
      status(error.message);
      if (error.data && !["busy", "unavailable"].includes(error.data.error)) {
        await refresh();
        status(error.message);
      } else {
        yes.hidden = no.hidden = true;
        retry.hidden = false;
      }
    } finally { running = false; }
  };
  const yes = button(t.accept, () => run(true), true);
  const no = button(t.declineShort, () => run(false));
  const retry = button(t.check, () => run(attempt.payload.accept));
  retry.hidden = true;
  root.append(yes, no, retry);
  return root;
}

export function teamView({ root, language, requests, refresh, status, dateText, profileLink, contactUrl, exit }) {
  const t = copy[language];

  const modal = title => requestDialog({
    title, labels: t, operation: "team_action", request: requests.group, refresh, status,
  });

  function confirm({ key, label, detail, payload, api, done }) {
    const panel = modal(t[key]);
    if (label) panel.body.append(el("p", label));
    if (detail) panel.body.append(el("p", detail));
    panel.body.append(button(t.confirm, event => panel.send(event.currentTarget, payload, api, done), true));
  }

  function membershipAction(key, row) {
    return button(t[key], () => confirm({
      key, label: row.name, payload: { action: key, target: row.id, version: row.version },
    }));
  }

  function remove(row) {
    const key = row.self ? "leave" : "remove";
    const panel = modal(t[key]);
    const api = row.self ? requests.personal(row.id) : requests.group;
    const payload = { target: row.id, version: row.version };
    const loading = button(t.reload, event => load(event.currentTarget));
    panel.body.append(el("p", row.name), loading);
    function load(trigger) {
      panel.send(trigger, { ...payload, action: `${key}_preview` }, api, result => {
        loading.remove();
        panel.body.append(el("p", t.removeHelp));
        if (result.bookings.length) {
          const list = el("ul");
          for (const gig of result.bookings) list.append(el("li", [dateText(gig.date), gig.title].filter(Boolean).join(" · ")));
          panel.body.append(el("h3", t.gigs), list);
        } else panel.body.append(el("p", t.noGigs));
        panel.body.append(button(t.confirm, event => panel.send(
          event.currentTarget, { ...payload, action: key }, api,
          row.self ? () => { panel.dialog.close(); exit(); } : undefined,
        ), true));
      });
    }
    load(loading);
  }

  function transfer(row) {
    const panel = modal(t.transfer);
    panel.body.append(el("p", row.name));
    const form = el("form", "", { class: "import-fields" });
    const input = el("input", "", { id: "team-owner-name", required: "", maxlength: "200" });
    const save = el("button", t.confirm, { type: "submit", class: "primary" });
    form.append(el("label", t.transferHelp, { for: input.id }), input, save);
    form.addEventListener("submit", event => {
      event.preventDefault();
      panel.send(save, { action: "transfer", target: row.id, version: row.version, confirmation: input.value });
    });
    panel.body.append(form);
    input.focus();
  }

  let teamData;
  function inviteMenu() {
    const panel = modal(t.invite);
    const items = el("div", "", { class: "invite-options" });
    const chat = button(t.byChat, () => panel.send(chat, { action: "invite_chat" }, requests.group,
      async () => { panel.dialog.close(); await refresh(); status(t.sent); }), true);
    items.append(chat, el("small", t.chatHelp),
      button(t.byLink, event => linkView(panel, event.currentTarget)), el("small", t.linkHelp),
      button(t.byName, () => { panel.dialog.close(); roleForm(true); }), el("small", t.nameHelp));
    panel.body.append(items);
  }

  async function linkView(panel, trigger, previous = null) {
    if (previous && !await confirmAction(t.rotate, t.renew, language)) return;
    panel.send(trigger, { action: previous ? "rotate_link" : "join_link", previous }, requests.group, result => {
      const url = "https://t.me/" + teamData.bot_username + "?startapp=ws_joinchat_" + result.token.replaceAll("-", "");
      const address = el("input", "", { type: "text", readonly: "", value: url, "aria-label": t.byLink });
      address.onclick = () => address.select();
      const actions = el("div", "", { class: "invite-options" });
      const share = button(t.share, async () => {
        const tg = window.Telegram?.WebApp;
        const link = "https://t.me/share/url?url=" + encodeURIComponent(url) + "&text=" + encodeURIComponent(teamData.band);
        try {
          if (tg?.initData && tg.openTelegramLink) tg.openTelegramLink(link);
          else if (navigator.share) await navigator.share({ title: teamData.band, url });
          else window.open(link, "_blank", "noopener,noreferrer");
        } catch (error) { if (error.name !== "AbortError") address.select(); }
      }, true);
      const copyLink = button(t.copy, async () => {
        try { await navigator.clipboard.writeText(url); panel.message.textContent = t.copied; }
        catch { address.select(); }
      });
      actions.append(el("h3", teamData.band), el("p", t.linkNote), address, share, copyLink,
        button(t.renew, event => linkView(panel, event.currentTarget, result.token)));
      panel.body.replaceChildren(actions);
    });
  }

  function links() {
    return personalLinkTools({ language, username: teamData.bot_username, request: requests.link, refresh, status });
  }

  function roleForm(inviting = false, previous = null) {
    const action = inviting ? "invite" : "request_roles";
    const panel = modal(inviting ? t.byName : t[action]);
    const form = el("form", "", { class: "import-fields" });
    const picker = rolePicker(language, teamData.role_choices, previous?.roles || [], "team-roles-input");
    let reference, person, timer, lookup = 0;
    const submit = el("button", inviting ? t.sendInvite : t.confirm, { type: "submit", class: "primary" });
    if (inviting) {
      picker.root.querySelector("legend").textContent = t.propose;
      reference = el("input", "", { id: "team-recipient", maxlength: "64", required: "", autocomplete: "off",
        autocapitalize: "none", spellcheck: "false", placeholder: "@username" });
      const preview = el("div", "", { role: "status", class: "recipient-preview" });
      const create = button(personalLabel(language, "create"), () => {
        const roles = picker.value();
        if (!roles) { panel.message.textContent = t.choose; return; }
        links().create(panel, create, {
          band: requests.band, reference: reference.value, roles, ...(previous ? { replace: previous.link } : {}),
        },
          record => roleForm(true, record));
      });
      create.disabled = true;
      form.append(el("label", t.reference, { for: reference.id }), reference, preview);
      submit.disabled = true;
      reference.oninput = () => {
        const current = ++lookup, value = reference.value.trim();
        person = null;
        preview.replaceChildren();
        clearTimeout(timer);
        submit.disabled = true;
        create.disabled = !personalUsername(value);
        if (!value || value === "@") return;
        timer = setTimeout(async () => {
          preview.textContent = t.busy;
          try {
            const match = await requests.recipient(value);
            if (lookup !== current || !panel.dialog.open) return;
            person = match;
            preview.replaceChildren("✓ ", performerCaption(match));
            submit.disabled = false;
            create.disabled = false;
          } catch (error) {
            if (lookup !== current || !panel.dialog.open) return;
            preview.textContent = error.data?.error === "admin_user_unknown" ? t.unknown : error.message;
            if (error.data?.error !== "admin_user_unknown") create.disabled = true;
          }
        }, 350);
      };
      form.append(picker.root, submit, create);
      if (previous) { reference.value = previous.reference; reference.readOnly = true; reference.oninput(); }
    } else {
      form.append(picker.root, submit);
    }
    panel.body.append(form);
    form.onsubmit = event => {
      event.preventDefault();
      if (submit.disabled || (inviting && !person)) return;
      const roles = picker.value();
      if (!roles) { panel.message.textContent = t.choose; return; }
      if (!inviting) { panel.send(submit, { action, roles }); return; }
      reference.disabled = true;
      panel.send(submit, { action, target: person.id, reference: reference.value, roles }, requests.group, async result => {
        panel.dialog.close();
        await refresh();
        status(result.invited ? t.sent : t.already);
      }, () => { reference.disabled = false; });
    };
  }

  function renderTeam(data, ownOnly) {
    teamData = data;
    root.append(el("h2", t[ownOnly ? "myRoles" : "title"]));
    const menu = el("div", "", { class: "toolbar" });
    if (data.admin) menu.append(button(t.invite, inviteMenu, true));
    menu.append(button(t.request_roles, () => roleForm()));
    root.append(menu);
    if (data.admin) {
      const personal = links().listing(data.personal_links, link => roleForm(true, link));
      if (personal) root.append(personal);
    }
    const list = el("ul", "", { class: "workspace-list" });
    for (const row of data.members) {
      const item = el("li", "", { id: `team-${row.id}` });
      const heading = el("h3");
      if (row.username) {
        const handle = "@" + row.username;
        const link = profileLink(handle, "https://t.me/" + encodeURIComponent(row.username));
        link.classList.add("team-handle");
        if (row.name !== handle) heading.append(row.name + " — ");
        heading.append(link);
      } else {
        heading.append(performerCaption(row));
      }
      item.append(heading, el("p", `${t[row.right]} · ${t[row.status]}`));
      const roles = el("div", "", { class: "toolbar" });
      for (const role of row.roles) {
        roles.append(data.admin ? el("a", role.name, { href: contactUrl(role.id) }) : el("span", role.name));
      }
      if (roles.childElementCount) item.append(roles);
      else item.append(el("p", t.noRoles));
      const ops = el("div", "", { class: "toolbar" });
      if (row.invitation) {
        item.append(el("p", `${t.waiting} · ${row.invitation.join(", ")}`));
        ops.append(membershipAction("retry", row), membershipAction("withdraw", row));
      }
      if (row.requested?.length) item.append(el("p", `${t.requested} · ${row.requested.join(", ")}`));
      if (data.admin && row.status === "pending") {
        item.append(quickDecision({ row: { ...row, kind: "join", band: data.band, subject: row.name },
          language, api: requests.group, refresh, status }));
      } else if (data.admin && row.requested) {
        ops.append(membershipAction("approve", row), membershipAction("reject", row));
      }
      if (data.owner && !row.self && row.status === "active") {
        ops.append(membershipAction(row.right === "admin" ? "revoke" : "grant", row),
          button(t.transfer, () => transfer(row)));
      }
      if (row.removable || (row.self && !data.owner))
        ops.append(button(t[row.self ? "leave" : "remove"], () => remove(row)));
      if (ops.childElementCount) item.append(ops);
      list.append(item);
    }
    root.append(list);
  }

  function renderContact(row) {
    root.append(el("h2", row.name), el("p", `${row.performer} · ${t.priority} ${row.priority}`));
    const list = el("ol");
    for (const person of row.order)
      list.append(el("li", person.hidden ? `${person.name} · ${t.hidden}` : person.name));
    root.append(list);
    const target = { target: row.id, version: row.version };
    const actions = el("div", "", { class: "toolbar" });
    for (const [key, step] of [["up", -1], ["down", 1]]) {
      if (row[key]) actions.append(button(t[key], () => confirm({
        key, label: row.performer, payload: { action: "role_move", ...target, step },
      })));
    }
    actions.append(button(t[row.hidden ? "show" : "hide"], () => confirm({
      key: row.hidden ? "show" : "hide", label: row.performer, payload: { action: "role_visibility", ...target },
    })), button(t.prioritySave, () => {
      const panel = modal(t.prioritySave);
      const form = el("form", "", { class: "import-fields" });
      const input = el("input", "", { id: "team-role-priority", type: "number", min: "0", max: "9999", required: "" });
      const save = el("button", t.confirm, { type: "submit", class: "primary" });
      input.value = row.priority;
      form.append(el("label", t.priority, { for: input.id }), input, save);
      form.addEventListener("submit", event => {
        event.preventDefault();
        panel.send(save, { action: "role_priority", ...target, priority: Number(input.value) });
      });
      panel.body.append(form);
      input.focus();
    }), button(t.role_remove, () => confirm({
      key: "role_remove", label: row.performer, detail: t.roleHelp,
      payload: { action: "role_remove", ...target }, done: exit,
    })));
    root.append(actions);
  }

  function renderInbox(rows) {
    const list = el("ul", "", { class: "workspace-list" });
    if (!rows.length) root.append(el("p", t.empty));
    for (const row of rows) {
      const item = el("li", "", { id: `team-${row.id}` });
      item.append(el("h3", row.band), el("small", t.from + " · " + row.sender),
        el("p", t[row.already_member ? "addIntro" : "inviteIntro"]),
        el("p", `${t.roles} · ${row.roles.join(", ")}`));
      item.append(quickDecision({ row: { ...row, kind: row.already_member ? "roles" : "team_invite" },
        language, api: requests.personal(row.id), refresh, status }));
      list.append(item);
    }
    root.append(list);
  }

  return { renderTeam, renderContact, renderInbox, openInvite: inviteMenu };
}
