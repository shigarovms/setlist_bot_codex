import { timingLabel } from "./workspace-timing.js";
import { withBotLabels } from "./bot-labels.js";
import { clock } from "./model.js";
import { mountPdfExport, pdfCloseLabel, pdfTitle } from "./workspace-export.js";
import { requestDialog } from "./workspace-request-dialog.js";
import { performanceCard } from "./performance-card.js";

const words = withBotLabels("workspace-gigs", {
  ru: {
    proposeCandidate: "Предложить кандидата", findSomeone: "Попросить подобрать",
    schedule: "Предстоящие",
    invitation: "Приглашение на выступление", back: "К приглашению",
    empty: "В этом разделе пока нет выступлений.", pending: "Ожидает ответа",
    reconfirm: "Нужно подтвердить новую дату", conditional: "Участие под вопросом",
    accepted: "Подмена принята, ожидает утверждения", cancelled: "Отменено", declined: "Отклонено",
    replaced: "Передано другому исполнителю", inactive: "Приглашение закрыто",
    confirmedStatus: "Участие подтверждено",
    respond: "Ответить на приглашение", confirmDate: "Подтвердить новую дату",
    approvedAction: "Сет-лист утверждён",
    working: "Рабочий сет-лист", approved: "Утверждённый сет-лист",
    version: "Версия", noSongs: "Сет-лист пока пуст.", pause: "Пауза",
    close: "Закрыть", check: "Проверить результат",
    busy: "Запрос обрабатывается…", done: "Ответ сохранён.",
    awaitingReplacement: "Запрос на подмену отправлен.", replacementSources: "Где нужна подмена",
    requested: "Запрос сохранён.", withdrawn: "Запрос на подмену отменён.",
  },
  en: {
    proposeCandidate: "Suggest a candidate", findSomeone: "Ask the admin to find someone",
    schedule: "Upcoming",
    invitation: "Performance invitation", back: "Back to invitation",
    empty: "There are no performances here yet.", pending: "Awaiting your response",
    reconfirm: "Confirm the new date", conditional: "Tentative booking",
    accepted: "Substitute accepted, awaiting approval", cancelled: "Cancelled", declined: "Declined",
    replaced: "Assigned to another performer", inactive: "Invitation closed",
    confirmedStatus: "Booking confirmed",
    respond: "Respond to invitation", confirmDate: "Confirm the new date",
    approvedAction: "Setlist approved",
    working: "Working setlist", approved: "Approved setlist",
    version: "Version", noSongs: "The setlist is empty.", pause: "Pause",
    close: "Close", check: "Check result",
    busy: "Processing your request…", done: "Response saved.",
    awaitingReplacement: "Substitution requested.", replacementSources: "Bookings that may need a substitute",
    requested: "Request saved.", withdrawn: "Substitution request cancelled.",
  },
});

export function gigLabel(language, key) { return words[language][key]; }

function el(tag, label = "", attrs = {}) {
  const node = document.createElement(tag);
  node.textContent = label;
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  return node;
}

function button(label, click, primary = false, attrs = {}) {
  const node = el("button", label, { type: "button", ...(primary ? { class: "primary" } : {}), ...attrs });
  node.addEventListener("click", click);
  return node;
}

export function showGigs({ root, data, language, dateText, invitationUrl, setlistUrl, setlistFor, openEditor, editorLabel, timingUrl, historyUrl, returnUrl, request, requestFor, options, refresh, status }) {
  const t = words[language];
  const statusLabel = value => t[value === "confirmed" ? "confirmedStatus" : value] || t.inactive;

  function reply(row, answer) {
    const label = t[answer === "conditional" ? "tentative" : answer];
    const panel = requestDialog({ title: label, labels: t, operation: "gig_reply", request, refresh, status });
    const context = [data.band, dateText(row.date), row.role].join(" · ");
    panel.body.append(el("p", context));
    const payload = { answer, version: row.version };
    function complete(result) {
      panel.dialog.close();
      if (returnUrl || result.invitation_status === "declined") location.assign(returnUrl || historyUrl);
      else return refresh().then(() => status(t.done));
    }
    function failed(result) {
      if (result.error !== "staff_busy") return;
      panel.body.replaceChildren(el("p", context), button(t.force, event => panel.send(
        event.currentTarget, { ...payload, busy_receipt: result.request }, request, complete,
      ), true));
    }
    panel.body.append(button(t.confirm, event => panel.send(event.currentTarget, payload, request, complete, failed), true));
  }

  function replacement(source, target = null) {
    const existing = source.replacement;
    const label = t[existing ? "cancelReplacement" : "requestReplacement"];
    const scopedRequest = requestFor(source.id);
    const panel = requestDialog({
      title: label, labels: t, operation: "gig_replacement", request: scopedRequest, refresh, status,
    });
    const command = { action: existing ? "cancel" : "request", version: source.version };
    if (existing) Object.assign(command, { replacement: existing.id, expected: existing.version });
    else if (target) command.target = target;
    panel.body.append(el("p", [source.band || data.band, source.title].filter(Boolean).join(" · ")));
    const submit = (trigger, data) => panel.send(trigger, data, scopedRequest, async result => {
      panel.dialog.close();
      await refresh();
      status(t[result.replacement_status === "cancelled" ? "withdrawn" : "requested"]);
    });
    panel.body.append(button(existing ? t.confirm : t.findSomeone, event =>
      submit(event.currentTarget, command), true));
    if (!existing) {
      const form = el("form", "", { class: "workspace-search" });
      const input = el("input", "", { id: "replacement-candidate", type: "text", maxlength: 33,
        placeholder: "@username", required: "", autocomplete: "off", autocapitalize: "none",
        pattern: "@[A-Za-z0-9_]{1,32}" });
      const propose = el("button", t.proposeCandidate, { type: "submit" });
      form.append(el("label", t.proposeCandidate, { for: input.id }), input, propose);
      form.addEventListener("submit", event => {
        event.preventDefault();
        submit(propose, { ...command, candidate: input.value });
      });
      panel.body.append(form);
    }
  }

  async function pdf() {
    const dialog = el("dialog", "", { class: "shared-tools", "aria-label": pdfTitle(language) });
    const body = el("div");
    const message = el("p", t.busy, { role: "status" });
    dialog.append(el("h2", pdfTitle(language)), body, message,
      button(pdfCloseLabel(language), () => dialog.close()));
    document.body.append(dialog);
    dialog.addEventListener("close", () => dialog.remove(), { once: true });
    dialog.showModal();
    try {
      const config = await options();
      if (!dialog.open) return;
      message.textContent = "";
      mountPdfExport({
        root: body, dialog, message, options: config, language, version: data.version,
        revision: null, request,
      });
    } catch (error) {
      message.textContent = error.message;
    }
  }

  if (data.invitation) {
    const row = data.invitation;
    root.append(el("h2", row.title || t.invitation),
      el("p", [dateText(row.date), row.city, row.type].filter(Boolean).join(" · ")),
      el("p", [row.role, statusLabel(row.status)].join(" · ")));
    if (row.info) root.append(el("p", row.info, { class: "performance-info" }));
    if (row.setlist) root.append(el("a", t.setlist, { href: setlistUrl }));
    if (row.status === "confirmed") root.append(el("a", timingLabel(language), { href: timingUrl(row) }));
    const actions = el("div", "", { class: "toolbar" });
    for (const answer of row.answers)
      actions.append(button(t[answer === "conditional" ? "tentative" : answer], () => reply(row, answer), answer === "yes"));
    if (row.can_request_replacement)
      actions.append(button(t.requestReplacement, () => replacement(row)));
    if (row.replacement)
      actions.append(button(t.cancelReplacement, () => replacement(row)));
    root.append(actions);
    if (row.replacement) root.append(el("p", t.awaitingReplacement));
    if (row.replacement_sources.length) {
      root.append(el("h3", t.replacementSources));
      const choices = el("ul", "", { class: "workspace-list" });
      for (const source of row.replacement_sources) {
        const choice = performanceCard({
          date: source.date, title: source.title || source.city || source.band, language,
          caption: [source.title && source.city, (source.title || source.city) && source.band].filter(Boolean).join(" · "),
        });
        if (source.can_request || source.replacement) {
          const label = t[source.replacement ? "cancelReplacement" : "requestReplacement"];
          choice.append(button(label, () => replacement(source, row.id), false, { class: "performance-setlist" }));
        } else choice.append(el("p", t.awaitingReplacement, { class: "performance-card-content" }));
        choices.append(choice);
      }
      root.append(choices);
    }
    return;
  }

  if (data.entries) {
    root.append(el("h2", data.title || dateText(data.date)), el("p", [
      t[data.approved ? "approved" : "working"], `${t.version} ${data.version}`, clock(data.seconds),
    ].join(" · ")));
    if (data.approved && data.entries.length) root.append(button(pdfTitle(language), pdf, true));
    if (!data.entries.length) root.append(el("p", t.noSongs));
    const list = el("ol", "", { class: "workspace-list shared-setlist" });
    let track = 0;
    for (const item of data.entries) {
      const row = el("li", "", { class: item.pause ? "shared-pause" : "" });
      row.append(el("span", item.pause ? "" : String(++track)),
        el("span", item.title ?? t.pause), el("span", clock(item.seconds)));
      list.append(row);
    }
    root.append(list);
    return;
  }

  if (!data.invitations.length) root.append(el("p", t.empty));
  const list = el("ul", "", { class: "workspace-list" });
  for (const row of data.invitations) {
    const href = invitationUrl(row.id, row.status);
    const roles = [row.role, ...row.other_roles.map(role => role.role)].filter(Boolean);
    const item = performanceCard({
      date: row.date, title: row.title || row.city || row.band, href, language,
      currentYear: data.current_year,
      caption: [row.title && row.city, (row.title || row.city) && row.band,
        roles.join(", "), statusLabel(row.status)].filter(Boolean).join(" · "),
    });
    if (href && ["pending", "reconfirm"].includes(row.status)) {
      item.append(el("a", t[row.status === "pending" ? "respond" : "confirmDate"], {
        href, class: "performance-setlist needs-answer",
      }));
    } else if (href && row.status === "confirmed") {
      if (row.approved) {
        const approved = el("a", "", { href: setlistFor(row), class: "performance-setlist approved-setlist status-ready" });
        approved.append(el("span", "✓", { "aria-hidden": "true" }), t.approvedAction);
        item.append(approved);
      } else if (row.can_edit) {
        item.append(button(editorLabel, event => openEditor(row, event.currentTarget), false, { class: "performance-setlist" }));
      } else {
        item.append(el("a", t.working, { href: setlistFor(row), class: "performance-setlist" }));
      }
    }
    if (href && row.other_roles.length) {
      const actions = el("div", "", { class: "toolbar performance-card-content" });
      for (const role of row.other_roles) actions.append(el("a", role.role, { href: invitationUrl(role.id, row.status) }));
      item.append(actions);
    }
    list.append(item);
  }
  root.append(list);
}
