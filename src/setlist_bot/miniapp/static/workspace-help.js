import { withBotLabels } from "./bot-labels.js";
import { requestDialog } from "./workspace-request-dialog.js";

const words = withBotLabels("workspace-help", {
  ru: {
    title: "Справка и поддержка", commands: "Команды Telegram",
    ask: "Задать вопрос", question: "Ваш вопрос", lookup: "Найти ответ",
    example: "Например, как скачать сет-лист для световика?",
    all: "Все вопросы", searching: "Ищем ответ в справке…",
    where: "Куда хотите пригласить человека?", invite: ["В постоянную команду", "На выступление"],
    choose: "Какой вопрос ближе к вашему?",
    unknown: "В справке пока нет ответа на этот вопрос. Попробуйте уточнить, что хотите сделать, или напишите в поддержку.",
    refine: "Уточнить вопрос", another: "Задать другой вопрос",
    helped: "Помогло", thanks: "Спасибо! Если понадобится, можно задать ещё вопрос.",
    prompt: "Что произошло? Если можете, укажите экран, кнопку и текст ошибки.",
    routing: "В поддержку уйдут текст обращения и ваш профиль Telegram. Ответ придёт в личный чат с ботом.",
    message: "Текст обращения", send: "Отправить обращение", empty: "Введите текст обращения.",
    preview: "Проверить обращение", previewTitle: "Обращение в поддержку",
    edit: "Изменить текст", cancel: "Отмена",
    check: "Проверить результат", close: "Закрыть",
    busy: "Сохраняем обращение…", done: "Обращение принято. Ответ придёт в личный чат с ботом.",
  },
  en: {
    title: "Help and support", commands: "Telegram commands",
    ask: "Ask a question", question: "Your question", lookup: "Find an answer",
    example: "For example, how do I download the lighting setlist?",
    all: "All questions", searching: "Searching help…",
    where: "Where would you like to invite them?", invite: ["To the permanent team", "To a performance"],
    choose: "Which question is closest to yours?",
    unknown: "The help library has no answer for this yet. Try a more specific question or contact support.",
    refine: "Refine question", another: "Ask another question",
    helped: "That helped", thanks: "Thanks! You can ask another question any time.",
    prompt: "What happened? If you can, mention the screen, button and error message.",
    routing: "Support receives your message and Telegram profile. The bot will reply in your private chat.",
    message: "Your message", send: "Send request", empty: "Enter a message.",
    preview: "Review request", previewTitle: "Support request",
    edit: "Edit message", cancel: "Cancel",
    check: "Check result", close: "Close", busy: "Submitting your request…",
    done: "Request accepted. The bot will reply in your private chat.",
  },
});

export function helpTitle(language) { return words[language].title; }

function el(tag, text = "", attributes = {}) {
  const node = document.createElement(tag);
  node.textContent = text;
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  return node;
}

function button(label, action, primary = false) {
  const control = el("button", label, { type: "button", ...(primary ? { class: "primary" } : {}) });
  control.addEventListener("click", action);
  return control;
}

export function showHelp({ root, topics, faq, language, search, request, status }) {
  const t = words[language];
  const items = el("ul", "", { class: "workspace-list" });
  for (const { title, text, commands } of topics) {
    const item = el("li");
    const topic = el("details", "", { name: "workspace-help-topic" });
    topic.append(el("summary", title), el("p", text));
    if (commands) {
      const reference = el("details");
      reference.append(el("summary", t.commands), el("p", commands, { class: "workspace-help-commands" }));
      topic.append(reference);
    }
    item.append(topic);
    items.append(item);
  }
  const controls = el("div", "", { class: "workspace-nav workspace-options" });
  const panel = el("section", "", { id: "help-search", hidden: "" });
  const form = el("form", "", { class: "workspace-search" });
  const question = el("input", "", {
    id: "help-question", type: "search", required: "", maxlength: "500", placeholder: t.example,
  });
  const submit = el("button", t.lookup, { type: "submit", class: "primary" });
  const results = el("div", "", { "aria-live": "polite" });
  const progress = el("p", "", { role: "status" });
  form.append(el("label", t.question, { for: question.id }), question, submit);
  panel.append(form, progress, results);
  const ask = button(t.ask, () => openQuestion(), true);
  ask.setAttribute("aria-controls", panel.id);
  ask.setAttribute("aria-expanded", "false");
  controls.append(ask, button(t.contact, contactSupport));

  const library = el("details", "", { class: "help-library" });
  library.append(el("summary", t.all));
  for (const { title, articles } of faq) {
    const group = el("details");
    group.append(el("summary", title));
    for (const row of articles) {
      const entry = el("details");
      entry.append(el("summary", row.question), el("p", row.answer));
      group.append(entry);
    }
    library.append(group);
  }
  root.append(controls, panel, items, library);

  function openQuestion(reset = false) {
    panel.hidden = false;
    ask.setAttribute("aria-expanded", "true");
    if (reset) { question.value = ""; results.replaceChildren(); }
    question.focus();
  }

  function showAnswer(article) {
    const actions = el("div", "", { class: "toolbar" });
    actions.append(button(t.helped, () => {
      results.replaceChildren();
      progress.textContent = t.thanks;
    }), button(t.another, () => openQuestion(true)), button(t.contact, contactSupport));
    results.replaceChildren(el("h2", article.question), el("p", article.answer), actions);
  }

  form.addEventListener("submit", async event => {
    event.preventDefault();
    const value = question.value.trim();
    if (!value || submit.disabled) return;
    submit.disabled = question.readOnly = true;
    question.blur();
    results.replaceChildren();
    progress.textContent = t.searching;
    try {
      const found = await search(value);
      progress.textContent = "";
      if (found.kind === "answer") {
        showAnswer(found.articles[0]);
        return;
      }
      const actions = el("div", "", { class: "workspace-nav workspace-options" });
      const message = found.kind === "invite" ? t.where : found.kind === "choices" ? t.choose : t.unknown;
      found.articles.forEach((row, index) =>
        actions.append(button(found.kind === "invite" ? t.invite[index] : row.question, () => showAnswer(row))));
      if (found.kind !== "invite") actions.append(button(t.refine, () => openQuestion()));
      actions.append(button(t.contact, contactSupport));
      results.append(el("p", message), actions);
    } catch (error) {
      progress.textContent = error.message;
    } finally {
      submit.disabled = question.readOnly = false;
    }
  });

  function contactSupport() {
    const modal = requestDialog({
      title: t.contact, labels: { ...t, close: t.cancel }, operation: "support_submit", request, status,
    });
    const form = el("form", "", { class: "import-fields" });
    const text = el("textarea", "", {
      id: "support-message", maxlength: "4000", rows: "5", required: "", autofocus: "",
    });
    const next = el("button", t.preview, { type: "submit", class: "primary" });
    form.append(
      el("p", t.prompt), el("label", t.message, { for: text.id }), text, el("small", t.routing), next,
    );
    form.addEventListener("submit", event => {
      event.preventDefault();
      const value = text.value.trim();
      if (!value) { modal.message.textContent = t.empty; return; }
      modal.message.textContent = "";
      const actions = el("div", "", { class: "toolbar" });
      const edit = button(t.edit, () => {
        modal.message.textContent = "";
        modal.body.replaceChildren(form);
        text.focus();
      });
      const send = button(t.send, () => {
        edit.disabled = true;
        modal.closeButton.textContent = t.close;
        modal.send(send, { text: value }, request, undefined, () => { edit.disabled = false; });
      }, true);
      actions.append(send, edit);
      modal.body.replaceChildren(el("h3", t.previewTitle), el("p", value, { class: "help-request-text" }),
        el("p", t.routing), actions);
      send.focus();
    });
    modal.body.append(form);
    text.focus();
  }
}
