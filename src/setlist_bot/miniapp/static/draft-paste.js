import { clock } from "./model.js";

const copy = {
  ru: {
    paste: "Вставить текстом", backDraft: "К черновику", backText: "К тексту",
    instruction: "Вставьте сет-лист. Укажите песни через запятую или каждую с новой строки.",
    hint: "Если в названии есть запятая, напишите его на отдельной строке или возьмите в кавычки.",
    check: "Проверить сет-лист", checking: "Проверяем песни…",
    review: "Проверка сет-листа", picked: "Песен подобрано", clarify: "Уточнить", skipped: "Пропущено",
    similar: "Есть похожие песни", missing: "Песня не найдена",
    lookup: "Найти в репертуаре", search: "Поиск по репертуару",
    noResults: "Совпадений нет.", searchError: "Не удалось выполнить поиск.", retry: "Повторить",
    skip: "Пропустить", restore: "Вернуть строку", change: "Поменять",
    preview: "Посмотреть весь список", mode: "В черновике уже есть позиции",
    append: "Добавить в конец", replace: "Заменить черновик",
    apply: "Перенести в черновик", applied: "Песни сохранятся в личном черновике.",
    unresolved: "Уточните или пропустите отмеченные строки.",
    empty: "Оставьте хотя бы одну песню.", limit: "В черновике может быть не больше 200 позиций.",
    unavailable: "Черновик сейчас недоступен для правки. Вернитесь к нему, чтобы проверить состояние.",
  },
  en: {
    paste: "Paste as text", backDraft: "Back to draft", backText: "Back to text",
    instruction: "Paste a setlist. Separate songs with commas or put each song on a new line.",
    hint: "If a title contains a comma, put it on its own line or enclose it in quotation marks.",
    check: "Check setlist", checking: "Checking songs…",
    review: "Review setlist", picked: "Songs matched", clarify: "To review", skipped: "Skipped",
    similar: "Similar songs found", missing: "Song not found",
    lookup: "Find in repertoire", search: "Search the repertoire",
    noResults: "No matches.", searchError: "Search failed.", retry: "Retry",
    skip: "Skip", restore: "Restore entry", change: "Change",
    preview: "View full list", mode: "Your draft already has entries",
    append: "Add to the end", replace: "Replace draft",
    apply: "Add to draft", applied: "The songs will be saved in your private draft.",
    unresolved: "Resolve or skip the highlighted entries.",
    empty: "Keep at least one song.", limit: "Your draft can contain up to 200 entries.",
    unavailable: "The draft is temporarily unavailable for editing. Go back to check its status.",
  },
};

function el(tag, label, attributes = {}) {
  const node = document.createElement(tag);
  if (label !== undefined) node.textContent = label;
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  return node;
}

export function draftPasteLabel(language) { return copy[language].paste; }

export function draftPaste({ root, language, request, draftSize, apply, close }) {
  const t = copy[language];
  const title = el("h1", t.paste, { tabindex: "-1" });
  const backLabel = el("span", t.backDraft);
  const backButton = el("button");
  backButton.type = "button";
  backButton.append(el("span", "←", { class: "page-back-arrow", "aria-hidden": "true" }), backLabel);
  const backRow = el("div", undefined, { class: "page-back" });
  backRow.append(backButton);
  const heading = el("header");
  const performance = el("p", undefined, { class: "performance-band" });
  heading.append(el("div", "setListBot", { class: "eyebrow" }), backRow, performance, title);
  const form = el("form", undefined, { class: "draft-paste-stack" });
  const text = el("textarea", undefined, {
    id: "draft-paste-text", rows: "7", maxlength: "50000", spellcheck: "false",
    "aria-describedby": "draft-paste-hint",
  });
  const error = el("p", "", { role: "alert", class: "error", hidden: "" });
  const checkButton = el("button", t.check, { type: "submit", class: "primary" });
  form.append(
    el("label", t.instruction, { for: text.id }), text,
    el("p", t.hint, { id: "draft-paste-hint", class: "draft-paste-muted" }), error, checkButton,
  );
  const review = el("div", undefined, { class: "draft-paste-stack", hidden: "" });
  const summary = el("p", "", { role: "status" });
  const issues = el("div", undefined, { class: "draft-paste-stack", id: "draft-paste-issues" });
  const preview = el("details");
  const list = el("ol", undefined, { class: "draft-paste-list" });
  preview.append(el("summary", t.preview), list);
  const mode = el("fieldset", undefined, { class: "draft-paste-card", hidden: "" });
  const append = el("input", undefined, { name: "draft-paste-mode", type: "radio", checked: "" });
  const replace = el("input", undefined, { name: "draft-paste-mode", type: "radio" });
  mode.append(el("legend", t.mode));
  for (const [input, label] of [[append, t.append], [replace, t.replace]]) {
    const option = el("label", undefined, { class: "draft-paste-option" });
    option.append(input, label);
    mode.append(option);
  }
  const help = el("p", "", { class: "draft-paste-muted", role: "status" });
  const applyButton = el("button", t.apply, { type: "button", class: "primary", id: "draft-paste-apply" });
  review.append(summary, issues, preview, mode, help, applyButton);
  root.append(heading, form, review);

  let page = "", rows = [], pending = null, searching = null;
  function navigate(next) {
    page = next;
    root.hidden = false;
    const checking = next === "review";
    form.hidden = checking;
    review.hidden = !checking;
    title.textContent = checking ? t.review : t.paste;
    backLabel.textContent = checking ? t.backText : t.backDraft;
    window.scrollTo(0, 0);
    title.focus({ preventScroll: true });
  }
  function back() {
    if (!page) return false;
    if (page === "review") navigate("text");
    else leave(false);
    return true;
  }
  backButton.addEventListener("click", back);

  function leave(applied) {
    page = "";
    root.hidden = true;
    cancelPreview();
    searching = null;
    if (applied) {
      rows = [];
      text.value = "";
      append.checked = true;
    }
    close(applied);
  }
  function cancelPreview() {
    pending = null;
    checkButton.disabled = false;
    checkButton.textContent = t.check;
    error.hidden = true;
  }
  text.addEventListener("input", cancelPreview);
  form.addEventListener("submit", async event => {
    event.preventDefault();
    if (pending) return;
    const attempt = {};
    pending = attempt;
    checkButton.disabled = true;
    checkButton.textContent = t.checking;
    error.hidden = true;
    try {
      const { rows: matched } = await request("draft_paste_preview", { text: text.value }, "POST");
      if (pending !== attempt) return;
      const previous = new Map();
      for (const row of rows) {
        if (!previous.has(row.key)) previous.set(row.key, []);
        previous.get(row.key).push(row);
      }
      rows = matched.map(row => {
        const prior = previous.get(row.key)?.shift();
        return prior?.choice !== undefined ? { ...row, choice: prior.choice } : row;
      });
      preview.open = false;
      searching = null;
      drawReview();
      navigate("review");
    } catch (failure) {
      if (pending !== attempt) return;
      error.textContent = failure.message;
      error.hidden = false;
    } finally {
      if (pending === attempt) {
        pending = null;
        checkButton.disabled = false;
        checkButton.textContent = t.check;
      }
    }
  });

  const selected = row => row.choice === undefined ? row.song : row.choice;
  const skipped = row => row.choice === null;
  const missing = row => !selected(row) && !skipped(row);
  const getSongs = () => rows.map(selected).filter(Boolean);
  const action = (label, handler, className = "") => {
    const button = el("button", label, { type: "button", class: className });
    button.addEventListener("click", handler);
    return button;
  };
  const choose = (row, value) => {
    row.choice = value;
    searching = null;
    drawReview();
  };
  const chooseButtons = (row, songs) => songs.map(song =>
    action(`${song.title} · ${clock(song.duration_seconds)}`, () => choose(row, song)));

  function drawSearch(card, row, index) {
    const field = el("input", undefined, {
      type: "search", id: `draft-paste-search-${index}`, maxlength: "200", autocomplete: "off",
    });
    const results = el("div", undefined, { class: "draft-paste-stack", "aria-live": "polite" });
    let timer, revision = 0;
    const search = async () => {
      const query = field.value.trim(), stamp = revision;
      if (!query || !field.isConnected) return;
      results.replaceChildren(el("p", t.checking, { class: "draft-paste-muted" }));
      try {
        const { songs } = await request("draft_paste_search", { query });
        if (!field.isConnected || stamp !== revision) return;
        results.replaceChildren(...(songs.length
          ? chooseButtons(row, songs) : [el("p", t.noResults, { class: "draft-paste-muted" })]));
      } catch {
        if (!field.isConnected || stamp !== revision) return;
        results.replaceChildren(el("p", t.searchError, { role: "alert" }), action(t.retry, search));
      }
    };
    field.addEventListener("input", () => {
      revision++;
      clearTimeout(timer);
      results.replaceChildren();
      timer = setTimeout(search, 250);
    });
    card.append(el("label", t.search, { for: field.id }), field, results);
  }

  function issueCard(row, index) {
    const card = el("section", undefined, { class: "draft-paste-card", id: `draft-paste-issue-${index}` });
    card.append(el("h2", `${index + 1}. ${row.title}`));
    if (skipped(row)) {
      card.append(el("p", t.skipped, { class: "draft-paste-muted" }),
        action(t.restore, () => choose(row, undefined), "draft-paste-link"));
      return card;
    }
    card.append(el("p", row.candidates.length ? t.similar : t.missing, { class: "draft-paste-warning" }));
    if (searching === index) drawSearch(card, row, index);
    else card.append(...chooseButtons(row, row.candidates));
    const actions = el("div", undefined, { class: "draft-paste-actions" });
    if (searching !== index) actions.append(action(t.lookup, () => {
      searching = index;
      drawReview();
      root.querySelector(`#draft-paste-search-${index}`).focus();
    }, "draft-paste-link"));
    actions.append(action(t.skip, () => choose(row, null), "draft-paste-link"));
    card.append(actions);
    return card;
  }
  function drawReview() {
    const count = getSongs().length;
    const unresolved = rows.filter(missing).length;
    const skippedCount = rows.filter(skipped).length;
    summary.textContent = [
      `${t.picked}: ${count} / ${rows.length}`,
      ...(unresolved ? [`${t.clarify}: ${unresolved}`] : []),
      ...(skippedCount ? [`${t.skipped}: ${skippedCount}`] : []),
    ].join(" · ");
    issues.replaceChildren(...rows.flatMap((row, index) => selected(row) ? [] : [issueCard(row, index)]));
    list.replaceChildren(...rows.map((row, index) => {
      const song = selected(row);
      const item = el("li");
      item.append(el("span", `${index + 1}. ${song?.title ?? row.title}`),
        el("span", song ? clock(song.duration_seconds) : skipped(row) ? t.skipped : t.clarify,
          { class: "draft-paste-muted" }));
      if (row.choice) item.append(action(t.change, () => {
        choose(row, undefined);
        root.querySelector(`#draft-paste-issue-${index}`)?.scrollIntoView({ block: "nearest" });
      }, "draft-paste-link"));
      return item;
    }));
    mode.hidden = !!unresolved || !count || !draftSize();
    updateApply();
  }
  function updateApply() {
    const count = getSongs().length;
    const issue = rows.some(missing) ? t.unresolved : !count ? t.empty
      : count + (append.checked ? draftSize() : 0) > 200 ? t.limit : "";
    applyButton.disabled = !!issue;
    help.textContent = issue || t.applied;
  }
  mode.addEventListener("change", updateApply);
  applyButton.addEventListener("click", () => {
    updateApply();
    if (applyButton.disabled) return;
    if (apply(getSongs(), append.checked)) leave(true);
    else help.textContent = t.unavailable;
  });
  return { open(context) { performance.textContent = context; navigate("text"); }, back };
}
