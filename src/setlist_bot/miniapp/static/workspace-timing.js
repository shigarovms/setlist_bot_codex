import { withBotLabels } from "./bot-labels.js";
import { pollRequest } from "./workspace-request-dialog.js";
import { performanceCard } from "./performance-card.js";

const words = withBotLabels("workspace-timing", {
  ru: {
    history: "История", template: "Взять за шаблон", frequent: "Часто выбираемые",
    past: "Прошедшие выступления", noHistory: "Подходящих выступлений пока нет.",
    previous: "Назад", next: "Дальше", close: "Закрыть", loading: "Загрузка…",
    start: "Начало", end: "Конец", event: "Событие", swipeHint: "(чтобы удалить, смахните влево)",
    typical: ["Сбор", "Саундчек", "Открытие дверей", "Выступление", "Окончание"],
    heading: "Тайминг", ready: "Тайминг готов для просмотра", notify: "Оповестить",
    addedToHistory: "(взять прошлое как шаблон)", remove: "Удалить строку", save: "Сохранить",
    zone: "Часовой пояс", automatic: "Автоматически", hour: "Часы", minute: "Минуты",
    setTime: "Готово", clearTime: "Убрать время окончания",
    saved: "Тайминг сохранён.", wait: "Выполняем запрос…", check: "Проверить результат",
    notifyTitle: "Разослать тайминг?", notifyGroup: "В чат коллектива",
    notifyDirect: "В личку участникам выступления", send: "Отправить", skip: "Без рассылки",
    hidden: "Тайминг скрыт от участников.",
    queued: count => `Уведомления в очереди: ${count}.`,
    noRecipients: "Нет доступных получателей.",
    replace: "Подставить строки выбранного тайминга в таблицу?",
  },
  en: {
    history: "History", template: "Use as template", frequent: "Frequently used",
    past: "Past performances", noHistory: "No matching past performances yet.",
    previous: "Previous", next: "Next", close: "Close", loading: "Loading…",
    start: "Start", end: "End", event: "Event", swipeHint: "(swipe left to remove)",
    typical: ["Call time", "Soundcheck", "Doors open", "Performance", "End"],
    heading: "Schedule", ready: "Schedule ready to view", notify: "Notify",
    addedToHistory: "(use a past performance as a template)", remove: "Remove row", save: "Save",
    zone: "Time zone", automatic: "Automatic", hour: "Hours", minute: "Minutes",
    setTime: "Done", clearTime: "Remove end time",
    saved: "Schedule saved.", wait: "Processing…", check: "Check result",
    notifyTitle: "Send the schedule?", notifyGroup: "To the band chat",
    notifyDirect: "Private messages to performers", send: "Send", skip: "Skip sending",
    hidden: "The schedule is hidden from participants.",
    queued: count => `Notifications queued: ${count}.`,
    noRecipients: "No eligible recipients.",
    replace: "Fill the table with the selected schedule?",
  },
});

export function timingLabel(language) { return words[language].title; }
export function timingHeading(data) {
  return [words[data.language].heading, data.date_label, data.title].filter(Boolean).join(" ");
}

function element(tag, text = "", attrs = {}) {
  const node = document.createElement(tag);
  node.textContent = text;
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  return node;
}
function button(label, action, primary = false) {
  const node = element("button", label, { type: "button", class: primary ? "primary" : "" });
  node.addEventListener("click", action);
  return node;
}

export function historyButton({ language, read, select, timing = false }) {
  const t = words[language];
  const control = button(t.history, () => {
    const dialog = element("dialog", "", { class: "shared-tools", "aria-label": t.history });
    const list = element("div");
    const status = element("p", "", { role: "status" });
    const nav = element("div", "", { class: "toolbar" });
    dialog.append(element("h2", t.history), status, list, nav, button(t.close, () => dialog.close()));
    document.body.append(dialog);
    dialog.addEventListener("close", () => dialog.remove(), { once: true });
    dialog.showModal();
    function section(heading, rows) {
      if (!rows.length) return;
      list.append(element("h3", heading));
      const items = element("ul", "", { class: "workspace-list" });
      for (const row of rows) {
        const item = performanceCard({
          date: row.date, title: row.fields.title || row.fields.city || row.label,
          caption: row.fields.title && row.fields.city, language,
        });
        if (timing) {
          const schedule = element("div", "", { class: "performance-card-content" });
          schedule.append(summary(row.rows, row.date, language));
          item.append(schedule);
        }
        const use = button(t.template, () => {
          if (select(row) !== false) dialog.close();
        });
        use.classList.add("performance-setlist");
        item.append(use);
        items.append(item);
      }
      list.append(items);
    }
    async function load(page) {
      list.replaceChildren();
      nav.replaceChildren();
      status.textContent = t.loading;
      try {
        const data = await read(page);
        if (!dialog.open) return;
        status.textContent = data.performances.length ? "" : t.noHistory;
        section(t.frequent, data.recommended);
        section(t.past, data.performances);
        if (page) nav.append(button(t.previous, () => void load(page - 1)));
        if (data.has_next) nav.append(button(t.next, () => void load(page + 1)));
      } catch (error) { status.textContent = error.message; }
    }
    void load(0);
  });
  control.replaceChildren(element("strong", t.history), " ", element("em", t.addedToHistory));
  if (timing) control.classList.add("timing-history");
  return control;
}
function dateAt(date, offset, language) {
  const current = new Date(`${date}T00:00:00Z`);
  current.setUTCDate(current.getUTCDate() + offset);
  return new Intl.DateTimeFormat(language, { dateStyle: "long", timeZone: "UTC" }).format(current);
}

function timingTable(t, editable = false) {
  const table = element("table", "", { class: editable ? "timing-table timing-edit-table" : "timing-table" });
  const headings = table.createTHead().insertRow();
  for (const key of ["start", "end", "event"]) headings.append(element("th", t[key], { scope: "col" }));
  if (editable) {
    const caption = element("span", "", { class: "timing-event-heading" });
    caption.append(element("span", t.event), element("em", t.swipeHint, { class: "timing-swipe-hint" }));
    headings.lastElementChild.replaceChildren(caption);
  }
  return table;
}

function dateDivider(date, day, language) {
  const row = element("tr", "", { class: "timing-date" });
  row.append(element("td", dateAt(date, day, language), { colspan: "3" }));
  return row;
}

function summary(rows, date, language) {
  const table = timingTable(words[language] || words.ru);
  const body = table.createTBody();
  const multiDay = rows.some(row => row.day || row.next_day);
  let lastDay;
  for (const row of rows) {
    const day = row.day ?? Number(!!row.next_day);
    if (date && multiDay && day !== lastDay) {
      body.append(dateDivider(date, day, language));
    }
    lastDay = day;
    const tr = body.insertRow();
    tr.className = "timing-event-row";
    tr.insertCell().textContent = row.start;
    tr.insertCell().textContent = row.end || "";
    tr.insertCell().textContent = row.label;
  }
  return table;
}

function timeWheel(title, value, initial, optional, t, apply) {
  const dialog = element("dialog", "", { class: "shared-tools timing-wheel-dialog", "aria-label": title });
  const wheels = element("div", "", { class: "timing-wheels" });
  const format = number => String(number).padStart(2, "0");
  const [hours, minutes] = (value || initial).split(":").map(Number);
  const hour = wheel(t.hour, Array.from({ length: 24 }, (_, index) => index), hours);
  const steps = Array.from({ length: 12 }, (_, index) => index * 5);
  if (!steps.includes(minutes)) steps.push(minutes);
  steps.sort((a, b) => a - b);
  const minute = wheel(t.minute, steps, minutes);
  const actions = element("div", "", { class: "toolbar" });
  const done = button(t.setTime, () => {
    apply(`${format(hour.value())}:${format(minute.value())}`);
    dialog.close();
  }, true);
  // Keep the dialog's autofocus from scrolling the first wheel option into view.
  done.autofocus = true;
  actions.append(button(t.close, () => dialog.close()), done);
  if (optional && value) actions.append(button(t.clearTime, () => { apply(""); dialog.close(); }));
  dialog.append(element("h2", title), wheels, actions);
  document.body.append(dialog);
  dialog.addEventListener("close", () => dialog.remove(), { once: true });
  dialog.showModal();
  done.focus({ preventScroll: true });
  hour.setInitial();
  minute.setInitial();

  function wheel(label, values, initial) {
    const column = element("div");
    const options = element("div", "", { class: "timing-wheel positioning", role: "group", "aria-label": label });
    let active = values.indexOf(initial);
    const choices = values.map((number, index) => button(format(number), () => {
      select(index);
      options.scrollTop = offset(index);
    }));
    const offset = index => choices[index].offsetTop - (options.clientHeight - choices[index].offsetHeight) / 2;
    function select(index) {
      active = index;
      for (const [position, choice] of choices.entries())
        choice.setAttribute("aria-pressed", String(position === active));
    }
    options.addEventListener("scroll", () => {
      if (options.classList.contains("positioning")) return;
      const position = Math.round((options.scrollTop - offset(0)) / choices[0].offsetHeight);
      select(Math.max(0, Math.min(values.length - 1, position)));
    }, { passive: true });
    options.append(...choices);
    column.append(element("p", label), options);
    wheels.append(column);
    select(active);
    return {
      value: () => values[active],
      setInitial: () => {
        options.scrollTop = offset(active);
        // WebKit can defer the opening layout and autofocus scroll until the first frame.
        requestAnimationFrame(() => {
          if (!dialog.open) return;
          options.scrollTop = offset(active);
          options.classList.remove("positioning");
        });
      },
    };
  }
}

export function showTiming({ root, data, performance, request, readHistory, refresh }) {
  const t = words[data.language] || words.ru;
  if (!data.editor) {
    if (data.ready) root.append(element("p", data.zone_label), summary(data.rows, data.date, data.language));
    else root.append(element("p", t.empty));
    return;
  }
  const status = element("p", "", { role: "status" });
  const form = element("form", "", { class: "timing-form" });
  const fields = element("fieldset", "", { class: "timing-fields" });
  const table = timingTable(t, true);
  const body = table.createTBody();
  const eventRows = () => Array.from(body.querySelectorAll(".timing-event-row"));
  const zone = element("select", "", { id: "timing-zone" });
  zone.append(element("option", `${t.automatic} · ${data.auto_zone}`, { value: "" }));
  for (const choice of data.zones) zone.append(element("option", choice.label, { value: choice.id }));
  zone.value = data.manual_zone;
  const ready = element("input", "", { type: "checkbox", role: "switch" });
  ready.checked = data.ready;
  ready.addEventListener("change", () => {
    const publish = ready.checked;
    ready.checked = data.ready;
    if (publish) saveRows(true);
    else void start({ action: "hide" });
  });
  const flag = element("label", "", { class: "timing-readiness" });
  flag.append(element("span", t.ready), ready);
  const zoneField = element("div", "", { class: "timing-zone-field" });
  zoneField.append(element("label", t.zone, { for: zone.id }), zone);
  fields.append(flag, zoneField);
  const save = button(t.save, () => saveRows(), true);
  const notify = button(t.notify, chooseRecipients);
  notify.hidden = !data.ready;
  const retry = button(t.check, () => void deliver());
  retry.hidden = true;
  const history = historyButton({
    language: data.language, timing: true, read: readHistory,
    select: source => {
      if (eventRows().some(row => !row.classList.contains("timing-placeholder")) && !confirm(t.replace)) return false;
      body.replaceChildren();
      revealed = null;
      for (const item of source.rows) addRow(item);
      ensureBlank();
      updateDates();
    },
  });
  const events = element("datalist", "", { id: "timing-events" });
  for (const label of t.typical) events.append(element("option", "", { value: label }));
  fields.append(table, events, history, save, notify);
  form.append(fields, status, retry);
  root.append(form);
  let attempt, working = false, revealed = null;
  for (const row of data.rows) addRow(row);
  ensureBlank();
  updateDates();

  function rowValues(row) {
    return Object.fromEntries([...row.querySelectorAll("input")].map(field => [field.name, field.value]));
  }

  function initialTime(row, name) {
    if (name === "end") {
      const start = rowValues(row).start;
      if (start) return start;
    }
    const rows = eventRows();
    for (let index = rows.indexOf(row) - 1; index >= 0; index--) {
      const { start, end } = rowValues(rows[index]);
      if (end || start) return end || start;
    }
    return "07:00";
  }

  function blank(row) {
    const { start, end, label } = rowValues(row);
    return !start && !end && !label.trim();
  }

  function ensureBlank() {
    const rows = eventRows();
    const active = document.activeElement;
    for (const row of rows) {
      const empty = blank(row);
      row.classList.toggle("timing-placeholder", empty);
      row.querySelector('[name="label"]').required = !empty;
      if (empty && row !== rows.at(-1) && !row.contains(active)) row.remove();
    }
    let last = eventRows().at(-1);
    if (!last || !blank(last)) last = addRow({});
    last.classList.add("timing-placeholder");
    const disabled = eventRows().filter(row => !blank(row)).length >= 60;
    for (const element of last.querySelectorAll("button, input")) element.disabled = disabled;
  }

  function chooseRecipients() {
    const dialog = element("dialog", "", { class: "shared-tools timing-notify-dialog", "aria-label": t.notifyTitle });
    const groupChat = element("input", "", { type: "checkbox" });
    const direct = element("input", "", { type: "checkbox" });
    groupChat.disabled = !data.can_notify_group;
    const groupLabel = element("label"), directLabel = element("label");
    groupLabel.append(groupChat, t.notifyGroup);
    directLabel.append(direct, t.notifyDirect);
    const send = button(t.send, () => {
      dialog.close();
      void start({ action: "notify", group_chat: groupChat.checked, direct: direct.checked });
    }, true);
    send.disabled = true;
    dialog.addEventListener("change", () => { send.disabled = !groupChat.checked && !direct.checked; });
    dialog.append(element("h2", t.notifyTitle), groupLabel, directLabel, send,
      button(t.skip, () => dialog.close()));
    document.body.append(dialog);
    dialog.addEventListener("close", () => dialog.remove(), { once: true });
    dialog.showModal();
  }

  function updateDates() {
    body.querySelectorAll(".timing-date").forEach(row => row.remove());
    let previous = "", day = 0;
    const rows = eventRows();
    for (const row of rows) {
      const start = row.querySelector('[name="start"]').value;
      if (start && previous && start < previous) {
        day += 1;
        body.insertBefore(dateDivider(data.date, day, data.language), row);
      }
      if (start) previous = start;
    }
    if (day) body.insertBefore(dateDivider(data.date, 0, data.language), rows[0]);
  }

  function addRow(initial) {
    const row = body.insertRow();
    row.className = "timing-event-row";
    const title = element("input", "", { type: "text", name: "label", maxlength: "200", list: "timing-events", "aria-label": t.event, placeholder: t.event });
    title.value = initial.label || "";
    title.addEventListener("input", ensureBlank);
    title.addEventListener("blur", () => requestAnimationFrame(ensureBlank));
    const start = timeControl("start", false), end = timeControl("end", true);
    row.insertCell().append(start.input, start.trigger);
    row.insertCell().append(end.input, end.trigger);
    const remove = button("×", () => {
      if (revealed === row) revealed = null;
      row.remove();
      ensureBlank();
      updateDates();
    });
    remove.className = "timing-remove";
    remove.setAttribute("aria-label", t.remove);
    const eventFields = element("div", "", { class: "timing-event-fields" });
    eventFields.append(title, remove);
    row.insertCell().append(eventFields);
    let swipe = null, suppressClick = false;
    row.addEventListener("pointerdown", event => {
      suppressClick = false;
      if (event.pointerType !== "touch" || !event.isPrimary) return;
      if (revealed && revealed !== row) {
        revealed.classList.remove("timing-revealed");
        revealed = null;
      }
      swipe = { id: event.pointerId, x: event.clientX, y: event.clientY, time: event.timeStamp };
    });
    row.addEventListener("pointercancel", () => { swipe = null; });
    function revealSwipe(event) {
      if (event.pointerId !== swipe?.id) return;
      const dx = event.clientX - swipe.x, dy = event.clientY - swipe.y;
      const elapsed = Math.max(1, event.timeStamp - swipe.time);
      const fast = Math.abs(dx) >= 18 && Math.abs(dx) / elapsed >= .24;
      if ((!fast && Math.abs(dx) < 32) || Math.abs(dx) <= Math.abs(dy) * 1.35) return;
      swipe = null;
      suppressClick = true;
      revealed = dx < 0 ? row : null;
      row.classList.toggle("timing-revealed", revealed === row);
    }
    row.addEventListener("pointermove", revealSwipe);
    row.addEventListener("pointerup", event => {
      revealSwipe(event);
      swipe = null;
    });
    row.addEventListener("click", event => {
      if (!suppressClick || !event.detail) return;
      suppressClick = false;
      event.preventDefault();
      event.stopPropagation();
    }, true);
    return row;

    function timeControl(name, optional) {
      const input = element("input", "", { type: "hidden", name });
      const trigger = button("", () => timeWheel(t[name], input.value, initialTime(row, name), optional, t, value => {
        show(value);
        ensureBlank();
      }));
      trigger.className = "timing-time";
      trigger.setAttribute("aria-haspopup", "dialog");
      function show(value) {
        input.value = value;
        trigger.textContent = value || "–:–";
        trigger.setAttribute("aria-label", [t[name], value].filter(Boolean).join(" · "));
        if (row.cells.length) updateDates();
      }
      show(initial[name] || "");
      return { input, trigger };
    }
  }
  form.addEventListener("submit", event => event.preventDefault());
  function saveRows(publish = false) {
    const entered = eventRows().filter(row => !blank(row));
    if (publish && !entered.length) { status.textContent = t.empty; return; }
    const missing = entered.find(row => !row.querySelector('[name="start"]').value);
    if (missing) { missing.querySelector(".timing-time").click(); return; }
    if (!form.reportValidity()) return;
    const rows = entered.map(rowValues);
    void start({ action: "save", rows, zone: zone.value, ready: !!rows.length && (publish || data.ready) }, publish);
  }
  async function start(payload, publish = false) {
    if (attempt) return;
    attempt = { api: request, publish, payload: { ...payload, performance, version: data.version,
      epoch: data.epoch, request_id: crypto.randomUUID() } };
    await deliver();
  }
  async function deliver() {
    if (working || !attempt) return;
    fields.disabled = working = true;
    retry.hidden = true;
    status.textContent = t.wait;
    try {
      const result = await pollRequest(attempt, "timing_action", () => form.isConnected);
      if (!result || result.status === "pending") return;
      const { payload: { action }, publish } = attempt;
      attempt = null;
      if (result.status === "failed") { status.textContent = result.message; return; }
      if (action === "notify") {
        status.textContent = result.queued ? t.queued(result.queued) : t.noRecipients;
      } else {
        data.version = result.version;
        ready.checked = data.ready = result.ready;
        notify.hidden = !data.ready;
        if (publish) {
          status.textContent = "";
          chooseRecipients();
        } else if (action === "save") await refresh(t.saved);
        else status.textContent = t.hidden;
      }
    } catch (error) {
      if (!attempt?.receipt && error.data && !["busy", "unavailable"].includes(error.data.error)) attempt = null;
      status.textContent = error.message;
    } finally {
      working = false;
      fields.disabled = !!attempt;
      retry.hidden = !attempt;
    }
  }
}
