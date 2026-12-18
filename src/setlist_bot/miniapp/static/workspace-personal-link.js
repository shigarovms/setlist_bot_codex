import { confirmAction, requestDialog } from "./workspace-request-dialog.js";

const words = {
  ru: {
    invite: "Персональное приглашение", create: "Создать персональную ссылку", created: "Ссылка готова",
    list: "Персональные ссылки", share: "Поделиться", copy: "Скопировать ссылку", copied: "Ссылка скопирована.",
    revoke: "Отозвать ссылку", revokeQuestion: "Отозвать персональное приглашение?",
    revoked: "Приглашение отозвано.", edit: "Изменить роли и выпустить новую ссылку",
    expired: "Срок действия ссылки истёк.", accepted: "Приглашение принято.", declined: "Приглашение отклонено.",
    expires: "Действует до", opened: "Открыть ссылку", limited: "Ответить сможет только указанный аккаунт Telegram.",
    close: "Закрыть", check: "Проверить результат", busy: "Готовим приглашение…",
    done: "Изменения сохранены.", openBand: "Открыть коллектив", openSchedule: "Открыть расписание",
  },
  en: {
    invite: "Personal invitation", create: "Create personal link", created: "Link ready",
    list: "Personal links", share: "Share", copy: "Copy link", copied: "Link copied.",
    revoke: "Revoke link", revokeQuestion: "Revoke this personal invitation?",
    revoked: "Invitation revoked.", edit: "Change roles and issue a new link",
    expired: "This link has expired.", accepted: "Invitation accepted.", declined: "Invitation declined.",
    expires: "Expires", opened: "View link", limited: "Only the selected Telegram account can respond.",
    close: "Close", check: "Check result", busy: "Preparing the invitation…",
    done: "Changes saved.", openBand: "Open band", openSchedule: "Open schedule",
  },
};

export const personalLabel = (language, key) => words[language][key];
export const personalUrl = (username, token) =>
  `https://t.me/${username}?startapp=ws_invite_${token.replaceAll("-", "")}`;
export const personalUsername = value =>
  /^@[a-z0-9_]{1,32}$/i.test(value) || /^(?=.*[a-z_])[a-z0-9_]{1,32}$/i.test(value);

function el(tag, label = "") {
  const node = document.createElement(tag);
  node.textContent = label;
  return node;
}

function button(label, handler) {
  const node = el("button", label);
  node.type = "button";
  node.addEventListener("click", handler);
  return node;
}

export function personalLinkTools({ language, username, request, refresh, status }) {
  const t = words[language];
  const panelFor = title => requestDialog({ title, labels: t, operation: "personal_link_action", request, refresh, status });
  const linkApi = (operation, body, method) => request(
    operation === "catalog_status" ? operation : "personal_link_action", body, method,
  );

  function show(panel, record, edit) {
    const url = personalUrl(username, record.link);
    const field = el("input");
    field.type = "url";
    field.value = url;
    field.readOnly = true;
    field.setAttribute("aria-label", t.invite);
    field.onclick = () => field.select();
    const deadline = new Intl.DateTimeFormat(language, { dateStyle: "medium", timeStyle: "short" });
    const actions = el("div");
    actions.className = "toolbar";
    actions.append(button(t.copy, async () => {
      try { await navigator.clipboard.writeText(url); panel.message.textContent = t.copied; }
      catch { field.select(); }
    }), button(t.share, async () => {
      const shareUrl = `https://t.me/share/url?url=${encodeURIComponent(url)}`;
      try {
        const telegram = window.Telegram?.WebApp;
        if (telegram?.initData && telegram.openTelegramLink) telegram.openTelegramLink(shareUrl);
        else if (navigator.share) await navigator.share({ url });
        else window.open(shareUrl, "_blank", "noopener,noreferrer");
      } catch (error) { if (error.name !== "AbortError") field.select(); }
    }));
    const revoke = button(t.revoke, async () => {
      if (!await confirmAction(t.revokeQuestion, t.revoke, language)) return;
      panel.send(revoke, { action: "revoke", link: record.link }, linkApi, async () => {
        panel.dialog.close();
        await refresh();
        status(t.revoked);
      });
    });
    if (edit) actions.append(button(t.edit, () => { panel.dialog.close(); edit(record); }));
    actions.append(revoke);
    panel.body.replaceChildren(el("h3", t.created), el("p", [record.reference, ...record.roles].join(" · ")),
      el("p", `${t.expires} ${deadline.format(new Date(record.expires_at))}`),
      el("p", t.limited), field, actions);
  }

  return {
    create(panel, trigger, payload, edit = null) {
      panel.send(trigger, { ...payload, action: "issue" }, linkApi, async record => {
        show(panel, record, edit);
        await refresh();
      });
    },
    listing(records, edit = null) {
      if (!records?.length) return null;
      const list = el("details");
      list.append(el("summary", `${t.list} (${records.length})`));
      const rows = el("ul");
      rows.className = "workspace-list";
      for (const record of records) {
        const row = el("li", [record.reference, ...record.roles].join(" · "));
        row.append(button(t.opened, () => show(panelFor(t.invite), record, edit)));
        rows.append(row);
      }
      list.append(rows);
      return list;
    },
  };
}
