import { withBotLabels } from "./bot-labels.js";
const words = withBotLabels("workspace-export", {
  ru: {
    language: "Язык", audience: "Для кого",
    font: "Шрифт", size: "Размер шрифта", align: "Выравнивание",
    mode: "Подбор оформления", fixed: "Вручную", fit: "Автоформат",
    automatic: "Авто", pages: "Страниц", reset: "Подобрать для сцены",
    fewer: "На страницу меньше", more: "На страницу больше",
    readable: "Подходит для чтения со сцены.",
    invalidPages: "Укажите целое число страниц.", counting: "Считаем страницы…",
    pageCount: count => `Страниц: ${count}`,
    minimumPages: count => `При минимальном кегле получится ${count} стр.`,
    small: "Текст может быть мелковат для чтения с пола.", very_small: "Текст может быть слишком мелким для чтения с пола.",
    recommended: (size, count) => `Для сцены попробуйте ${size} pt на ${count} стр.`,
    left: "Слева", center: "По центру",
    download: "Скачать PDF", send: "Отправить в личный чат",
    downloadMusicians: "Скачать PDF для музыкантов", downloadLights: "Скачать PDF для световика",
    waiting: "Запрос обрабатывается…", ready: "PDF готовы к скачиванию.",
    sent: "PDF отправлены в личный чат с ботом.",
    retry: "Проверить результат",
  },
  en: {
    language: "Language", audience: "Audience",
    font: "Font", size: "Font size", align: "Alignment",
    mode: "Sizing", fixed: "Manual", fit: "Auto fit",
    automatic: "Auto", pages: "Pages", reset: "Fit for stage",
    fewer: "One fewer page", more: "One more page",
    readable: "Suitable for reading on stage.",
    invalidPages: "Enter a whole number of pages.", counting: "Counting pages…",
    pageCount: count => `Pages: ${count}`,
    minimumPages: count => `The smallest font still needs ${count} pages.`,
    small: "Text on the floor may be hard to read while standing.", very_small: "Text on the floor may be very hard to read while standing.",
    recommended: (size, count) => `For the stage, try ${size} pt on ${count} ${count === 1 ? "page" : "pages"}.`,
    left: "Left", center: "Center",
    download: "Download PDF", send: "Send to private chat",
    downloadMusicians: "Download musician PDF", downloadLights: "Download lighting PDF",
    waiting: "Processing your request…", ready: "The PDFs are ready to download.",
    sent: "The bot sent the PDFs to your private chat.",
    retry: "Check result",
  },
});

function el(tag, value, attributes = {}) {
  const node = document.createElement(tag);
  node.textContent = value;
  for (const [key, attr] of Object.entries(attributes)) node.setAttribute(key, attr);
  return node;
}

export function pdfTitle(language) { return words[language].pdf; }

function select(container, id, label, choices, selected) {
  const node = el("select", "", { id });
  for (const [value, name] of choices) node.append(el("option", name, { value }));
  node.value = selected;
  const row = el("div", "", { class: "pdf-field" });
  row.append(el("label", label, { for: id }), node);
  container.append(row);
  return node;
}

export function pdfAppearanceFields(container, options, language, prefix = "workspace-pdf") {
  const t = words[language];
  const font = select(container, `${prefix}-font`, t.font,
    Object.entries(options.fonts), options.settings.font);
  const mode = el("div", "", { class: "pdf-mode", id: prefix + "-mode", role: "group", "aria-label": t.mode });
  const manual = el("div", "", { class: "pdf-manual" });
  const fitted = el("div", "", { class: "pdf-field" });
  const sizes = Array.from({ length: 29 }, (_, index) => [String(index + 12), (index + 12) + " pt"]);
  const size = select(manual, prefix + "-size", t.size, sizes, String(options.settings.size));
  const pages = el("input", "", { id: prefix + "-pages", type: "number", inputmode: "numeric",
    min: "1", max: String(options.max_pages ?? 200), step: "1", placeholder: t.automatic });
  let automatic = typeof options.settings.pages !== "number";
  let suggestedPages = null;
  let suggestedSize = null;
  let manualChosen = !options.settings.pages;
  if (!automatic) pages.value = options.settings.pages;
  const stepper = el("div", "", { class: "pdf-stepper" });
  const reset = el("button", t.reset, { class: "pdf-reset", type: "button" });
  const decrease = stepButton(-1, "−", t.fewer);
  const increase = stepButton(1, "+", t.more);
  stepper.append(decrease, pages, increase);
  fitted.append(el("label", t.pages, { for: pages.id }), stepper);
  for (const [value, title] of [["pages", t.fit], ["size", t.fixed]]) {
    const button = el("button", title, { type: "button", value });
    button.addEventListener("click", () => {
      if (mode.dataset.mode === value) return;
      setMode(value);
      mode.dispatchEvent(new Event("change", { bubbles: true }));
    });
    mode.append(button);
  }
  container.append(mode, manual, fitted, reset);
  const align = select(container, prefix + "-align", t.align,
    [["left", t.left], ["center", t.center]], options.settings.align);
  pages.addEventListener("input", () => {
    automatic = !pages.value && !pages.validity.badInput;
    updateSteps();
  });
  pages.addEventListener("blur", () => {
    if (automatic && suggestedPages) pages.value = suggestedPages;
    updateSteps();
  });
  reset.addEventListener("click", () => {
    pages.value = "";
    pages.dispatchEvent(new Event("input", { bubbles: true }));
  });
  setMode(options.settings.pages ? "pages" : "size");

  function stepButton(delta, text, label) {
    const button = el("button", text, { type: "button", "aria-label": label });
    button.addEventListener("click", () => {
      const current = pages.valueAsNumber || suggestedPages || 1;
      pages.value = Math.min(Number(pages.max), Math.max(1, Math.round(current) + delta));
      pages.dispatchEvent(new Event("input", { bubbles: true }));
    });
    return button;
  }
  function updateSteps() {
    decrease.disabled = (pages.valueAsNumber || suggestedPages || 1) <= 1;
    increase.disabled = pages.valueAsNumber >= Number(pages.max);
    reset.hidden = fitted.hidden || automatic;
  }
  function setMode(value) {
    mode.dataset.mode = value;
    for (const button of mode.children)
      button.setAttribute("aria-pressed", String(button.value === value));
    manual.hidden = value === "pages";
    if (!manual.hidden && !manualChosen) {
      if (suggestedSize) size.value = String(suggestedSize);
      manualChosen = true;
    }
    fitted.hidden = pages.disabled = !manual.hidden;
    updateSteps();
  }
  function read() {
    const appearance = { font: font.value, size: Number(size.value), align: align.value };
    if (mode.dataset.mode === "size") return appearance;
    if (automatic) return { ...appearance, pages: "auto" };
    if (!pages.checkValidity()) return null;
    return { ...appearance, pages: pages.valueAsNumber };
  }
  function showPages(count, fontSize) {
    if (count && fontSize) suggestedSize = fontSize;
    if (!automatic || !count) return;
    suggestedPages = count;
    if (document.activeElement !== pages) pages.value = count;
    updateSteps();
  }
  return { read, showPages };
}

export function mountPdfExport({ root, dialog, message, options, language, version, revision, request }) {
  const t = words[language];
  const fields = el("fieldset", "", { class: "pdf-form" });
  const controls = el("div", "", { class: "toolbar pdf-actions" });
  const appearance = el("div", "", { class: "pdf-appearance" });
  const downloads = el("div", "", { class: "toolbar workspace-pdf-downloads" });
  const check = el("button", t.retry, { hidden: "", type: "button" });
  const urls = [];
  let pending = null, working = false;

  const audience = select(fields, "workspace-pdf-audience", t.audience,
    [["musicians", t.musicians], ["lights", t.lights], ["all", t.all]], options.audience ?? "musicians");
  fields.append(appearance);
  const pdfLanguage = select(fields, "workspace-pdf-language", t.language,
    [["ru", "Русский"], ["en", "English"]], options.language);
  const { read: readAppearance, showPages } = pdfAppearanceFields(appearance, options, language);
  const pagePreview = el("div", "", { class: "pdf-page-preview", role: "status" });
  let previewTimer, previewSerial = 0;
  function selection() {
    const settings = audience.value === "lights" ? options.settings : readAppearance();
    return settings && { audience: audience.value, language: pdfLanguage.value, version, revision, settings };
  }
  const methods = window.Telegram?.WebApp?.initData ? ["telegram", "download"] : ["download", "telegram"];
  for (const [index, delivery] of methods.entries()) {
    const button = el("button", t[delivery === "telegram" ? "send" : "download"],
      { type: "button", ...(index === 0 ? { class: "primary" } : {}) });
    button.addEventListener("click", () => {
      const current = selection();
      if (current) begin({ ...current, action: "generate", delivery });
      else message.textContent = t.invalidPages;
    });
    controls.append(button);
  }
  fields.append(pagePreview, controls);
  root.append(fields, check, downloads);

  function clearFiles() {
    for (const url of urls.splice(0)) URL.revokeObjectURL(url);
    downloads.replaceChildren();
  }
  dialog.addEventListener("close", () => {
    clearTimeout(previewTimer);
    previewSerial++;
    clearFiles();
  }, { once: true });
  function selectionChanged() {
    clearFiles();
    message.textContent = "";
    schedulePreview();
  }
  for (const node of [pdfLanguage, audience, appearance]) node.addEventListener("change", selectionChanged);
  appearance.addEventListener("input", event => {
    if (event.target.type === "number") selectionChanged();
  });
  check.addEventListener("click", process);
  schedulePreview();

  function schedulePreview() {
    clearTimeout(previewTimer);
    const serial = ++previewSerial;
    appearance.hidden = audience.value === "lights";
    const current = selection();
    pagePreview.textContent = current ? t.counting : t.invalidPages;
    for (const button of controls.children) button.disabled = !current;
    if (!current) return;
    previewTimer = setTimeout(async () => {
      if (!dialog.open || !pagePreview.isConnected) return;
      try {
        const result = await request("export_preview", current, "POST");
        if (serial !== previewSerial || !dialog.open || !pagePreview.isConnected) return;
        showPages(result.target_pages, result.font_size);
        pagePreview.replaceChildren();
        for (const [target, count] of Object.entries(result.page_counts)) {
          const label = current.audience === "all" ? `${t[target]} · ` : "";
          const size = target === "musicians" ? " · " + result.font_size + " pt" : "";
          pagePreview.append(el("p", label + t.pageCount(count) + size, { class: "pdf-count" }));
        }
        if (result.target_pages && result.page_counts.musicians > result.target_pages)
          pagePreview.append(el("p", t.minimumPages(result.page_counts.musicians)));
        if (result.legibility) pagePreview.append(
          el("p", t[result.legibility], { class: "pdf-stage-warning" }),
          el("p", t.recommended(result.recommended_size, result.recommended_pages)),
        );
        else if (result.font_size) pagePreview.append(el("p", t.readable));
      } catch (error) {
        if (serial === previewSerial && dialog.open && pagePreview.isConnected)
          pagePreview.textContent = error.message;
      }
    }, 180);
  }

  function begin(body) {
    if (pending) return;
    clearFiles();
    pending = { payload: { ...body, request_id: crypto.randomUUID() } };
    void process();
  }
  async function process() {
    if (!pending || working) return;
    working = fields.disabled = true;
    check.hidden = true;
    message.textContent = t.waiting;
    try {
      let result = pending.receipt ? await request("catalog_status", { request: pending.receipt })
        : await request("export_action", pending.payload, "POST");
      pending.receipt = result.request;
      for (let i = 0; result.status === "pending" && i < 8; i++) {
        await new Promise(resolve => setTimeout(resolve, 1000));
        if (!downloads.isConnected || !dialog.open) return;
        result = await request("catalog_status", { request: pending.receipt });
      }
      if (result.status === "pending") return;
      if (result.status === "failed") { pending = null; message.textContent = result.message; return; }
      if (result.delivery === "telegram") message.textContent = t.sent;
      else if (result.export) {
        const targets = result.audience === "all" ? ["musicians", "lights"] : [result.audience];
        const files = await Promise.all(targets.map(audience => request("export_download", {
          request: result.request, audience,
        })));
        if (!downloads.isConnected || !dialog.open) return;
        for (const [index, file] of files.entries()) {
          const url = URL.createObjectURL(file.blob);
          urls.push(url);
          downloads.append(el("a", targets[index] === "musicians" ? t.downloadMusicians : t.downloadLights, {
            href: url, download: file.name,
          }));
        }
        message.textContent = t.ready;
        if (files.length === 1) downloads.firstElementChild.click();
      }
      pending = null;
    } catch (error) {
      if (!pending?.receipt && error.data && !["busy", "unavailable"].includes(error.data.error)) pending = null;
      message.textContent = error.message;
    } finally {
      working = false;
      fields.disabled = !!pending;
      check.hidden = !pending;
    }
  }
}
