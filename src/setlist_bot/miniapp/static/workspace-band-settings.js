import { withBotLabels } from "./bot-labels.js";
import { requestDialog } from "./workspace-request-dialog.js";

const words = withBotLabels("workspace-band-settings", {
  ru: {
    edit: "Изменить настройки", setlists: "Сет-листы",
    chat: "Чат коллектива", style: "Оформление сет-листов в Telegram",
    suggestions: "Кто может предлагать изменения и варианты",
    everyone: "Участники коллектива", admins: "Только администраторы",
    pause: "Пауза по умолчанию, сек.", pauseHint: "Применяется к новым выступлениям.",
    language: "Язык сообщений в чате", reminders: "Напоминания о неутверждённых сет-листах",
    timing: "Тайминг", coordinator: "Ответственный за тайминг", defaultCoordinator: "Владелец коллектива",
    performances: "Выступления", visibility: "Что видит постоянная команда",
    allPerformances: "Все выступления", ownPerformances: "Только свои участия",
    legacyVisibility: "Текущий доступ",
    allHint: "Команда видит все выступления коллектива, включая те, на которые участника не приглашали.",
    ownHint: "Команда видит свои участия и действующие приглашения.",
    legacyHint: "Действующие правила сохраняются до первого выбора.",
    reminderTime: "Бот напоминает накануне выступления с 14:00 до 15:00 по Москве.",
    enabled: "Включены", disabled: "Отключены", save: "Сохранить настройки",
    close: "Закрыть", check: "Проверить результат", busy: "Сохраняем настройки…",
    done: "Настройки коллектива сохранены.",
    conflict: "Настройки уже изменились. Закройте окно, чтобы увидеть актуальные значения.",
  },
  en: {
    edit: "Edit settings", setlists: "Setlists", chat: "Band chat",
    style: "Setlist appearance in Telegram",
    suggestions: "Who can suggest edits and variants", everyone: "Band members",
    admins: "Admins only", pause: "Default pause in seconds", pauseHint: "Applies to new performances.",
    language: "Chat message language", reminders: "Reminders about unapproved setlists",
    timing: "Schedule", coordinator: "Schedule coordinator", defaultCoordinator: "Band owner",
    performances: "Performances", visibility: "What the permanent team can see",
    allPerformances: "All performances", ownPerformances: "Only their own performances",
    legacyVisibility: "Current access",
    allHint: "The team can see all band performances, including those they were not invited to.",
    ownHint: "The team can see their own bookings and active invitations.",
    legacyHint: "Current access stays in effect until you choose a setting.",
    reminderTime: "The bot sends a reminder the day before the performance, from 14:00 to 15:00 Moscow time.",
    enabled: "Enabled", disabled: "Disabled", save: "Save settings", close: "Close",
    check: "Check result", busy: "Saving settings…", done: "Band settings saved.",
    conflict: "The settings have changed. Close this window to see the latest values.",
  },
});

export function bandSettingsTitle(language) { return words[language].title; }

function el(tag, text = "", attributes = {}) {
  const node = document.createElement(tag);
  node.textContent = text;
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  return node;
}

export function showBandSettings({ root, data, language, request, refresh, status }) {
  const t = words[language];
  const current = data.settings;
  const coordinators = { "": t.defaultCoordinator, ...data.timing_coordinators };
  if (current.timing_coordinator_id && !coordinators[current.timing_coordinator_id])
    coordinators[current.timing_coordinator_id] = t.defaultCoordinator;
  const timingFields = [["timing_coordinator_id", t.coordinator, coordinators]];
  const performanceFields = [["performance_visibility", t.visibility, {
    ...(current.performance_visibility === null ? { "": t.legacyVisibility } : {}),
    all: t.allPerformances,
    own: t.ownPerformances,
  }, value => ({ all: t.allHint, own: t.ownHint })[value] ?? t.legacyHint]];
  const styleChoices = { article: t.article, mono: t.mono };
  const contributorChoices = { false: t.everyone, true: t.admins };
  const languageChoices = { ru: "Русский", en: "English" };
  const reminderChoices = { true: t.enabled, false: t.disabled };
  const setlistFields = [
    ["setlist_style", t.style, styleChoices],
    ["admins_only_suggestions", t.suggestions, contributorChoices],
  ];
  const chatFields = [
    ["language", t.language, languageChoices],
    ["reminders_enabled", t.reminders, reminderChoices, t.reminderTime],
  ];
  if (data.admin) {
    const edit = el("button", t.edit, { type: "button" });
    edit.addEventListener("click", openEditor);
    root.append(edit);
    setlistFields.push(["default_pause_seconds", t.pause, null, t.pauseHint]);
  }
  appendSummary(t.setlists, setlistFields);
  if (data.admin) {
    appendSummary(t.performances, performanceFields);
    appendSummary(t.timing, timingFields);
    appendSummary(t.chat, chatFields);
  }

  function appendSummary(heading, fields) {
    const summary = el("dl", "", { class: "song-details" });
    for (const [key, label, choices, hint] of fields) {
      const value = choices ? choices[String(current[key] ?? "")] : current[key];
      const row = el("dd", value);
      if (hint) row.append(el("br"), el("small", typeof hint === "function" ? hint(current[key]) : hint));
      summary.append(el("dt", label), row);
    }
    root.append(el("h3", heading), summary);
  }

  function openEditor() {
    const modal = requestDialog({
      title: t.edit, labels: t, operation: "band_settings_save", request, refresh, status,
    });
    const form = el("form", "", { class: "import-fields" });
    const controls = new Map();
    for (const [section, fields] of [
      [t.setlists, setlistFields], [t.performances, performanceFields], [t.timing, timingFields], [t.chat, chatFields],
    ]) {
      const fieldset = el("fieldset", "", { class: "import-fields" });
      fieldset.append(el("legend", section));
      for (const [key, label, choices, hint] of fields) {
        const id = `band-setting-${key}`;
        const control = choices ? el("select", "", { id })
          : el("input", "", { id, type: "number", min: "0", max: "86400", step: "1", required: "" });
        for (const [value, title] of Object.entries(choices ?? {}))
          control.append(el("option", title, {
            value, ...(key === "performance_visibility" && !value ? { disabled: "" } : {}),
          }));
        control.value = String(current[key] ?? "");
        controls.set(key, control);
        fieldset.append(el("label", label, { for: id }), control);
        if (hint) {
          control.setAttribute("aria-describedby", `${id}-hint`);
          const note = el("small", typeof hint === "function" ? hint(control.value) : hint, { id: `${id}-hint` });
          fieldset.append(note);
          if (typeof hint === "function")
            control.addEventListener("change", () => { note.textContent = hint(control.value); });
        }
      }
      form.append(fieldset);
    }
    const save = el("button", t.save, { type: "submit", class: "primary" });
    form.append(save);
    form.addEventListener("submit", event => {
      event.preventDefault();
      if (save.disabled) return;
      const expected = {}, changes = {};
      for (const [key, control] of controls) {
        const previous = current[key];
        const value = typeof previous === "boolean" ? control.value === "true"
          : typeof previous === "number" ? control.valueAsNumber
          : previous === null && !control.value ? null : control.value;
        if (previous === value) continue;
        expected[key] = previous;
        changes[key] = value;
      }
      if (!Object.keys(changes).length) { modal.dialog.close(); return; }
      modal.send(save, { expected, changes }, request, undefined, result => {
        if (result.error !== "conflict") return;
        modal.message.textContent = t.conflict;
        modal.dialog.addEventListener("close", () => void refresh(), { once: true });
      });
    });
    modal.body.append(form);
  }
}
