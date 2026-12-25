import { withBotLabels } from "./bot-labels.js";
const words = withBotLabels("workspace-export", {
  ru: {
    language: "Язык", audience: "Для кого",
    font: "Шрифт", size: "Размер шрифта",
    mode: "Подбор оформления", fixed: "Вручную", fit: "Автоформат",
    automatic: "Авто", pages: "Страниц", reset: "Подобрать для сцены",
    fewer: "На страницу меньше", more: "На страницу больше",
    readable: "Подходит для чтения со сцены.",
    invalidPages: "Укажите целое число страниц.", counting: "Считаем страницы…",
    pageCount: count => `Страниц: ${count}`,
    minimumPages: count => `При минимальном кегле получится ${count} стр.`,
    small: "Текст может быть мелковат для чтения с пола.", very_small: "Текст может быть слишком мелким для чтения с пола.",
    recommended: (size, count) => `Для сцены попробуйте ${size} pt на ${count} стр.`,
    download: "Скачать PDF", send: "Отправить в личный чат",
    downloadMusicians: "Скачать PDF для музыкантов", downloadLights: "Скачать PDF для световика",
    waiting: "Запрос обрабатывается…", ready: "PDF готовы к скачиванию.",
    sent: "Файл отправлен в личный чат с ботом.",
    sentBoth: "Файлы отправлены в личный чат с ботом.",
    retry: "Проверить результат",
    preview: "Предпросмотр", back: "Назад к экспорту", close: "Закрыть экспорт",
    background: "Фон страницы", savedBackground: "Сохранённый фон", chooseBackground: "Выберите фон",
    hideHeader: "Убрать шапку", removeBackground: "Удалить фон",
    confirmRemoveBackground: name => `Фон «${name}» исчезнет из списка коллектива.`,
    remove: "Удалить", cancel: "Отмена", backgroundRemoved: "Фон удалён.",
    backgroundScope: "Только для музыкантов", textColor: "Цвет текста",
    backgroundColors: { black: "Чёрный", white: "Белый", navy: "Тёмно-синий", burgundy: "Бордовый", gold: "Золотистый" },
    textBacking: "Белая подложка под текстом", whiteText: "Для белого текста подложка отключена.",
    uploadBackground: "Загрузить новый фон", backgroundFile: "Изображение или PDF",
    backgroundName: "Название фона", saveBackground: "Сохранить для коллектива", pdfPage: "Страница PDF",
    scanHelp: "Как загрузить скан с iPhone",
    scanSteps: "В приложении «Файлы» откройте «Обзор», нажмите ⋯ и выберите «Отсканировать документы». Сохраните PDF и выберите его здесь.",
    readingBackground: "Проверяем файл…", savingBackground: "Сохраняем фон…",
    backgroundUnreadable: "Не удалось прочитать файл на устройстве. Сохраните его в «Файлы» и выберите снова.",
    backgroundResizeFailed: "Не удалось уменьшить изображение. Уменьшите его размер или сохраните в JPEG и выберите снова.",
    backgroundFailed: "Не удалось загрузить файл. Проверьте соединение и попробуйте ещё раз.",
    backgroundTooLarge: "Выберите файл размером до 12 МБ.",
    loadingPage: "Готовим страницу…", previousPage: "Предыдущая страница", nextPage: "Следующая страница",
    pageOf: (page, count) => `Страница ${page} из ${count}`,
  },
  en: {
    language: "Language", audience: "Audience",
    font: "Font", size: "Font size",
    mode: "Sizing", fixed: "Manual", fit: "Auto fit",
    automatic: "Auto", pages: "Pages", reset: "Fit for stage",
    fewer: "One fewer page", more: "One more page",
    readable: "Suitable for reading on stage.",
    invalidPages: "Enter a whole number of pages.", counting: "Counting pages…",
    pageCount: count => `Pages: ${count}`,
    minimumPages: count => `The smallest font still needs ${count} pages.`,
    small: "Text on the floor may be hard to read while standing.", very_small: "Text on the floor may be very hard to read while standing.",
    recommended: (size, count) => `For the stage, try ${size} pt on ${count} ${count === 1 ? "page" : "pages"}.`,
    download: "Download PDF", send: "Send to private chat",
    downloadMusicians: "Download musician PDF", downloadLights: "Download lighting PDF",
    waiting: "Processing your request…", ready: "The PDFs are ready to download.",
    sent: "The file was sent to your private chat with the bot.",
    sentBoth: "The files were sent to your private chat with the bot.",
    retry: "Check result",
    preview: "Preview", back: "Back to export", close: "Close export",
    background: "Page background", savedBackground: "Saved background", chooseBackground: "Choose a background",
    hideHeader: "Hide header", removeBackground: "Remove background",
    confirmRemoveBackground: name => `“${name}” will be removed from the band’s list.`,
    remove: "Remove", cancel: "Cancel", backgroundRemoved: "Background removed.",
    backgroundScope: "Musician PDF only", textColor: "Text color",
    backgroundColors: { black: "Black", white: "White", navy: "Navy", burgundy: "Burgundy", gold: "Gold" },
    textBacking: "White backing behind text", whiteText: "White text is printed without backing.",
    uploadBackground: "Upload a new background", backgroundFile: "Image or PDF",
    backgroundName: "Background name", saveBackground: "Save for the band", pdfPage: "PDF page",
    scanHelp: "How to upload an iPhone scan",
    scanSteps: "In Files, open Browse, tap ⋯ and select Scan Documents. Save the PDF and select it here.",
    readingBackground: "Checking file…", savingBackground: "Saving background…",
    backgroundUnreadable: "Your device could not read this file. Save it to Files and select it again.",
    backgroundResizeFailed: "Could not resize the image. Reduce its size or save it as JPEG and select it again.",
    backgroundFailed: "Could not upload the file. Check your connection and try again.",
    backgroundTooLarge: "Choose a file up to 12 MB.",
    loadingPage: "Preparing page…", previousPage: "Previous page", nextPage: "Next page",
    pageOf: (page, count) => `Page ${page} of ${count}`,
  },
});

function el(tag, value, attributes = {}) {
  const node = document.createElement(tag);
  node.textContent = value;
  for (const [key, attr] of Object.entries(attributes)) node.setAttribute(key, attr);
  return node;
}

export function pdfTitle(language) { return words[language].pdf; }
export function pdfCloseLabel(language) { return words[language].close; }

function select(container, id, label, choices, selected) {
  const node = el("select", "", { id });
  for (const [value, name] of choices) node.append(el("option", name, { value }));
  node.value = selected;
  const row = el("div", "", { class: "pdf-field" });
  row.append(el("label", label, { for: id }), node);
  container.append(row);
  return node;
}

export function pdfAppearanceFields(container, options, language, prefix = "workspace-pdf", afterFont = null) {
  const t = words[language];
  const font = select(container, `${prefix}-font`, t.font,
    Object.entries(options.fonts), options.settings.font);
  if (afterFont) container.append(afterFont);
  const mode = el("div", "", { class: "pdf-mode", id: prefix + "-mode", role: "group", "aria-label": t.mode });
  const manual = el("div", "", { class: "pdf-manual" });
  const fitted = el("div", "", { class: "pdf-field" });
  const sizes = Array.from({ length: 31 }, (_, index) => [String(index + 12), (index + 12) + " pt"]);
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
    const appearance = { font: font.value, size: Number(size.value), align: "center" };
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

const MAX_BACKGROUND_BYTES = 12 * 1024 * 1024;
const MAX_BACKGROUND_PIXELS = 32_000_000;
const MAX_SOURCE_PIXELS = 64_000_000;
const BACKGROUND_EDGE = 2200;

async function resizeBackground(file, t) {
  const url = URL.createObjectURL(file);
  try {
    const image = new Image();
    image.src = url;
    await image.decode();
    const scale = Math.min(1, BACKGROUND_EDGE / Math.max(image.naturalWidth, image.naturalHeight));
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.round(image.naturalWidth * scale));
    canvas.height = Math.max(1, Math.round(image.naturalHeight * scale));
    const context = canvas.getContext("2d", { alpha: false });
    context.fillStyle = "white";
    context.fillRect(0, 0, canvas.width, canvas.height);
    context.drawImage(image, 0, 0, canvas.width, canvas.height);
    const result = await new Promise(resolve => canvas.toBlob(resolve, "image/jpeg", 0.94));
    if (!result || result.size > MAX_BACKGROUND_BYTES) throw new Error(t.backgroundResizeFailed);
    return result;
  } catch {
    throw new Error(t.backgroundResizeFailed);
  } finally {
    URL.revokeObjectURL(url);
  }
}

async function inspectBackground(file, t, request) {
  let header;
  try {
    header = new DataView(await file.slice(0, 24).arrayBuffer());
  } catch {
    throw new Error(t.backgroundUnreadable);
  }
  const png = header.byteLength >= 24
    && header.getUint32(0) === 0x89504e47 && header.getUint32(4) === 0x0d0a1a0a
    && header.getUint32(12) === 0x49484452;
  const jpeg = header.byteLength >= 2 && header.getUint16(0) === 0xffd8;
  const pixels = png ? header.getUint32(16) * header.getUint32(20) : 0;
  if (pixels > MAX_SOURCE_PIXELS) throw new Error(t.backgroundResizeFailed);
  const largePng = pixels > MAX_BACKGROUND_PIXELS;
  if (file.size > MAX_BACKGROUND_BYTES && !png && !jpeg) throw new Error(t.backgroundTooLarge);
  let upload = largePng || file.size > MAX_BACKGROUND_BYTES ? await resizeBackground(file, t) : file;
  let result;
  try {
    result = await request("export_background_inspect", { file: upload }, "POST");
  } catch (error) {
    if (!jpeg || upload !== file || error.data?.error !== "pdf_background_dimensions") throw error;
    upload = await resizeBackground(file, t);
    result = await request("export_background_inspect", { file: upload }, "POST");
  }
  return { pages: result.pages, upload };
}

function pdfSwitch(id, title, attributes = {}) {
  const input = el("input", "", { type: "checkbox", role: "switch", id, ...attributes });
  const row = el("label", "", { class: "pdf-background-toggle", for: id });
  row.append(el("span", title), input, el("span", "", { class: "pdf-switch-track", "aria-hidden": "true" }));
  return { input, row };
}

function backgroundStyleFields(container, options, t, changed) {
  let color = options.background_style?.color ?? "black";
  let backing = options.background_style?.backing ?? true;
  const colors = el("fieldset", "", { class: "pdf-ink" });
  const name = el("output", "", { class: "pdf-ink-name" });
  const legend = el("legend", t.textColor);
  legend.append(name);
  const palette = el("div", "", { class: "pdf-palette" });
  const note = el("p", t.whiteText, { id: "workspace-pdf-white-text", class: "pdf-background-note" });
  const toggle = pdfSwitch("workspace-pdf-backing", t.textBacking, { "aria-describedby": note.id });
  for (const [key, hex] of Object.entries(options.background_colors ?? {})) {
    const swatch = el("span", "", { "aria-hidden": "true" });
    swatch.style.setProperty("--pdf-ink", hex);
    const button = el("button", "", { type: "button", value: key, "aria-label": t.backgroundColors[key] });
    button.append(swatch);
    button.addEventListener("click", () => {
      color = key;
      update();
      changed();
    });
    palette.append(button);
  }
  function update() {
    const white = color === "white";
    toggle.input.disabled = white;
    toggle.input.checked = backing && !white;
    note.hidden = !white;
    name.textContent = t.backgroundColors[color];
    for (const button of palette.children)
      button.setAttribute("aria-pressed", String(button.value === color));
  }
  toggle.input.addEventListener("change", () => {
    backing = toggle.input.checked;
    changed();
  });
  colors.append(legend, palette);
  container.append(colors, toggle.row, note);
  update();
  return () => ({ color, backing });
}

function backgroundField(options, t, request, changed, audience) {
  const root = el("div", "", { class: "pdf-background" });
  if (!options.can_upload_background && !options.backgrounds?.length)
    return { root: null, read: () => ({}), ready: () => true };
  const { input: enabled, row: toggle } = pdfSwitch("workspace-pdf-background-enabled", t.background,
    { "aria-controls": "workspace-pdf-background-options" });
  const choices = el("div", "", { class: "pdf-background-options", id: "workspace-pdf-background-options" });
  const scope = el("p", t.backgroundScope, { class: "pdf-background-note" });
  const updateScope = () => { scope.hidden = audience.value !== "all"; };
  audience.addEventListener("change", updateScope);
  updateScope();
  const saved = el("select", "", { id: "workspace-pdf-background", "aria-label": t.savedBackground });
  const empty = el("option", t.chooseBackground, { value: "", disabled: "" });
  saved.append(empty);
  for (const background of options.backgrounds ?? [])
    saved.append(el("option", background.name, { value: background.id }));
  enabled.checked = !!options.background;
  saved.value = options.background || "";
  choices.hidden = !enabled.checked;
  choices.append(scope, saved);
  root.append(toggle, choices);
  function update() {
    choices.hidden = !enabled.checked;
    changed();
  }
  enabled.addEventListener("change", update);
  saved.addEventListener("change", changed);
  if (options.can_upload_background) {
    const upload = el("button", t.uploadBackground, { type: "button", "aria-expanded": "false",
      "aria-controls": "workspace-pdf-new-background" });
    const remove = el("button", t.removeBackground, { type: "button", class: "pdf-background-remove",
      "aria-controls": "workspace-pdf-remove-background", "aria-expanded": "false" });
    const actions = el("div", "", { class: "pdf-background-actions" });
    actions.append(upload, remove);
    const confirm = el("div", "", { class: "pdf-background-confirm", id: "workspace-pdf-remove-background",
      role: "group", "aria-label": t.removeBackground, hidden: "" });
    const description = el("p", "", { class: "pdf-background-note" });
    const confirmActions = el("div", "", { class: "pdf-background-actions" });
    const cancel = el("button", t.cancel, { type: "button" });
    const accept = el("button", t.remove, { type: "button", class: "pdf-background-remove" });
    const removalStatus = el("p", "", { class: "pdf-background-note", role: "status" });
    confirmActions.append(cancel, accept);
    confirm.append(description, confirmActions);
    const panel = el("div", "", { class: "pdf-background-options", id: "workspace-pdf-new-background", hidden: "" });
    const file = el("input", "", { type: "file", id: "workspace-pdf-background-file",
      accept: "image/png,image/jpeg,application/pdf,.png,.jpg,.jpeg,.pdf" });
    const name = el("input", "", { type: "text", id: "workspace-pdf-background-name", maxlength: "80" });
    const pageRow = el("div", "", { hidden: "", class: "pdf-background-options" });
    const page = el("select", "", { id: "workspace-pdf-background-page" });
    const save = el("button", t.saveBackground, { type: "button", disabled: "" });
    const status = el("p", "", { role: "status" });
    const help = el("details", "");
    help.append(el("summary", t.scanHelp), el("p", t.scanSteps));
    let activeFile = null, saving = false, attempt = null, selection = 0, removing = false;
    pageRow.append(el("label", t.pdfPage, { for: page.id }), page);
    panel.append(el("label", t.backgroundFile, { for: file.id }), file, help, pageRow,
      el("label", t.backgroundName, { for: name.id }), name, save, status);
    choices.append(actions, confirm, removalStatus, panel);
    function closeRemove() {
      confirm.hidden = true;
      remove.setAttribute("aria-expanded", "false");
    }
    function updateActions() {
      saved.disabled = upload.disabled = saving || removing;
      remove.disabled = !saved.value || saving || removing;
      save.disabled = !activeFile || !name.value.trim() || saving || removing;
    }
    saved.addEventListener("change", () => {
      closeRemove();
      removalStatus.textContent = "";
      updateActions();
    });
    remove.addEventListener("click", () => {
      const selected = saved.selectedOptions[0];
      if (!selected?.value) return;
      removalStatus.textContent = "";
      description.textContent = t.confirmRemoveBackground(selected.textContent);
      confirm.hidden = false;
      remove.setAttribute("aria-expanded", "true");
      cancel.focus();
    });
    cancel.addEventListener("click", () => {
      closeRemove();
      remove.focus();
    });
    accept.addEventListener("click", async () => {
      const selected = saved.selectedOptions[0];
      if (!selected?.value || saving || removing) return;
      removing = cancel.disabled = accept.disabled = true;
      removalStatus.textContent = t.waiting;
      updateActions();
      try {
        await request("export_background_remove", { background: selected.value, confirm: true }, "POST");
        selected.remove();
        saved.value = "";
        closeRemove();
        removalStatus.textContent = t.backgroundRemoved;
        changed();
      } catch (error) {
        removalStatus.textContent = error.message || t.backgroundFailed;
      } finally {
        removing = cancel.disabled = accept.disabled = false;
        updateActions();
        if (enabled.checked && confirm.hidden) saved.focus();
      }
    });
    upload.addEventListener("click", () => {
      closeRemove();
      panel.hidden = !panel.hidden;
      upload.setAttribute("aria-expanded", String(!panel.hidden));
      if (!panel.hidden) file.focus();
    });
    updateActions();
    name.addEventListener("input", updateActions);
    file.addEventListener("change", async () => {
      const current = ++selection;
      const selected = file.files[0];
      activeFile = attempt = null;
      pageRow.hidden = true;
      status.textContent = "";
      updateActions();
      if (!selected) return;
      status.textContent = t.readingBackground;
      try {
        const { pages, upload } = await inspectBackground(selected, t, request);
        if (selection !== current) return;
        page.replaceChildren(...Array.from({ length: pages }, (_, index) =>
          el("option", String(index + 1), { value: String(index + 1) })));
        pageRow.hidden = pages === 1;
        name.value = selected.name.replace(/\.[^.]+$/, "").slice(0, 80);
        activeFile = upload;
        status.textContent = "";
      } catch (error) {
        if (selection === current) status.textContent = error.message || t.backgroundFailed;
      } finally { updateActions(); }
    });
    save.addEventListener("click", async () => {
      if (!activeFile || saving || removing || !name.value.trim()) return;
      saving = file.disabled = name.disabled = page.disabled = true;
      updateActions();
      const title = name.value.trim(), selectedPage = page.value;
      status.textContent = t.savingBackground;
      try {
        if (!attempt || attempt.name !== title || attempt.page !== selectedPage)
          attempt = { name: title, page: selectedPage, request_id: crypto.randomUUID(), file: activeFile };
        const result = await request("export_background_save", attempt, "POST");
        saved.append(el("option", result.name, { value: result.id }));
        saved.value = result.id;
        file.value = name.value = status.textContent = "";
        activeFile = attempt = null;
        panel.hidden = true;
        upload.setAttribute("aria-expanded", "false");
        closeRemove();
        removalStatus.textContent = "";
        changed();
      } catch (error) {
        status.textContent = error.message || t.backgroundFailed;
      } finally {
        saving = file.disabled = name.disabled = page.disabled = false;
        updateActions();
        if (enabled.checked && panel.hidden) saved.focus();
      }
    });
  }
  const readStyle = backgroundStyleFields(choices, options, t, changed);
  return {
    root, read: () => enabled.checked && saved.value
      ? { background: saved.value, background_style: readStyle() } : {},
    ready: () => !enabled.checked || !!saved.value,
  };
}

export function mountPdfExport({ root, dialog, message, options, language, version, revision, request }) {
  const t = words[language];
  const fields = el("fieldset", "", { class: "pdf-form" });
  const controls = el("div", "", { class: "toolbar pdf-actions" });
  const appearance = el("div", "", { class: "pdf-appearance" });
  const downloads = el("div", "", { class: "toolbar workspace-pdf-downloads" });
  const check = el("button", t.retry, { hidden: "", type: "button" });
  const urls = [];
  let pending = null, working = false, viewerSend;

  const audience = select(fields, "workspace-pdf-audience", t.audience,
    [["musicians", t.musicians], ["lights", t.lights], ["all", t.all]], options.audience ?? "musicians");
  fields.append(appearance);
  const pdfLanguage = select(fields, "workspace-pdf-language", t.language,
    [["ru", "Русский"], ["en", "English"]], options.language);
  const hideHeader = el("input", "", { type: "checkbox", id: "workspace-pdf-hide-header" });
  hideHeader.checked = options.hide_header === true;
  const headerRow = el("label", "", { class: "pdf-header-choice", for: hideHeader.id });
  headerRow.append(hideHeader, el("span", t.hideHeader));
  fields.append(headerRow);
  const background = backgroundField(options, t, request, selectionChanged, audience);
  const { read: readAppearance, showPages } = pdfAppearanceFields(
    appearance, options, language, "workspace-pdf", background.root,
  );
  const pagePreview = el("div", "", { class: "pdf-page-preview", role: "status" });
  let previewTimer, previewSerial = 0;
  function selection() {
    const lightsOnly = audience.value === "lights";
    const settings = lightsOnly ? options.settings : readAppearance();
    return settings && (lightsOnly || background.ready()) && {
      audience: audience.value, language: pdfLanguage.value, version, revision,
      settings, hide_header: hideHeader.checked, ...(lightsOnly ? {} : background.read()),
    };
  }
  const methods = [["telegram", t.send], ["preview", t.preview]];
  if (!window.Telegram?.WebApp?.initData) methods.push(["download", t.download]);
  let previewButton;
  for (const [delivery, label] of methods) {
    const button = el("button", label,
      { type: "button", ...(delivery === "telegram" ? { class: "primary" } : {}) });
    if (delivery === "preview") previewButton = button;
    button.addEventListener("click", () => {
      const current = selection();
      if (current) begin({ ...current, action: "generate", delivery });
      else message.textContent = background.ready() ? t.invalidPages : t.chooseBackground;
    });
    controls.append(button);
  }
  fields.append(pagePreview, controls);
  const viewer = el("section", "", { class: "pdf-viewer", hidden: "" });
  const dialogTitle = dialog.querySelector(":scope > h2");
  root.append(fields, check, downloads, viewer);
  let imageUrl = "", imageRequest = 0;
  const cancelPreview = event => {
    if (viewer.hidden) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    viewer.querySelector(".pdf-viewer-back")?.click();
  };
  dialog.addEventListener("cancel", cancelPreview, true);

  function clearImage() {
    imageRequest++;
    if (imageUrl) URL.revokeObjectURL(imageUrl);
    imageUrl = "";
  }

  function clearFiles() {
    for (const url of urls.splice(0)) URL.revokeObjectURL(url);
    downloads.replaceChildren();
  }
  dialog.addEventListener("close", () => {
    clearTimeout(previewTimer);
    previewSerial++;
    clearFiles();
    clearImage();
    if (dialogTitle) dialogTitle.hidden = false;
    dialog.removeEventListener("cancel", cancelPreview, true);
  }, { once: true });
  function selectionChanged() {
    clearFiles();
    message.textContent = "";
    schedulePreview();
  }
  for (const node of [pdfLanguage, audience, hideHeader])
    node.addEventListener("change", selectionChanged);
  appearance.addEventListener("change", event => {
    if (!background.root?.contains(event.target)) selectionChanged();
  });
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
    pagePreview.textContent = current ? t.counting : background.ready() ? t.invalidPages : t.chooseBackground;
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

  function openViewer(result, appearance) {
    fields.hidden = true;
    viewer.hidden = false;
    if (dialogTitle) dialogTitle.hidden = true;
    const actions = el("div", "", { class: "pdf-viewer-actions" });
    const back = el("button", "← " + t.back, { type: "button", class: "pdf-viewer-back" });
    viewerSend = el("button", t.send, { type: "button", class: "primary pdf-viewer-send" });
    viewerSend.addEventListener("click", () => begin({ ...appearance, delivery: "telegram" }));
    actions.append(back, viewerSend);
    const stage = el("div", "", { class: "pdf-viewer-stage" });
    const image = el("img", "", { alt: t.preview, hidden: "" });
    const status = el("p", "", { role: "status" });
    const pager = el("div", "", { class: "pdf-viewer-pager", hidden: "" });
    const previous = el("button", "←", { type: "button", "aria-label": t.previousPage, disabled: "" });
    const position = el("span", "", { "aria-live": "polite" });
    const next = el("button", "→", { type: "button", "aria-label": t.nextPage, disabled: "" });
    const retry = el("button", t.retry, { type: "button", hidden: "" });
    const versions = el("div", "", { class: "pdf-mode" });
    let target = result.audience === "lights" ? "lights" : "musicians";
    let page = 1;
    back.addEventListener("click", () => {
      clearImage();
      viewer.replaceChildren();
      viewerSend = null;
      viewer.hidden = true;
      fields.hidden = false;
      if (dialogTitle) dialogTitle.hidden = false;
      previewButton?.focus();
    });
    if (result.audience === "all")
      for (const key of ["musicians", "lights"]) {
        const choice = el("button", t[key], { type: "button", value: key });
        choice.addEventListener("click", () => {
          if (target === key) return;
          target = key;
          page = 1;
          void show();
        });
        versions.append(choice);
      }
    previous.addEventListener("click", () => { page--; void show(); });
    next.addEventListener("click", () => { page++; void show(); });
    retry.addEventListener("click", show);
    pager.append(previous, position, next);
    stage.append(image, status, retry);
    viewer.replaceChildren(actions, el("h2", t.preview), versions, stage, pager);
    versions.hidden = result.audience !== "all";
    back.focus();
    void show();

    async function show() {
      const serial = ++imageRequest;
      for (const choice of versions.children)
        choice.setAttribute("aria-pressed", String(choice.value === target));
      previous.disabled = next.disabled = true;
      image.hidden = true;
      retry.hidden = true;
      status.textContent = t.loadingPage;
      try {
        const file = await request("export_preview_page", { request: result.request, audience: target, page });
        if (serial !== imageRequest || !dialog.open) return;
        if (imageUrl) URL.revokeObjectURL(imageUrl);
        imageUrl = URL.createObjectURL(file.blob);
        image.src = imageUrl;
        image.hidden = false;
        status.textContent = "";
        pager.hidden = file.pages <= 1;
        position.textContent = t.pageOf(page, file.pages);
        previous.disabled = page <= 1;
        next.disabled = page >= file.pages;
      } catch (error) {
        if (serial !== imageRequest || !dialog.open) return;
        status.textContent = error.message;
        retry.hidden = false;
      }
    }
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
    if (viewerSend) viewerSend.disabled = true;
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
      if (result.delivery === "telegram") {
        message.textContent = result.audience === "all" ? t.sentBoth : t.sent;
        const telegram = window.Telegram?.WebApp;
        if (dialog.open && telegram?.initData && options.bot_url && telegram.openTelegramLink) {
          try {
            telegram.openTelegramLink(options.bot_url);
            telegram.close?.();
          } catch {
            // Keep the delivery confirmation if Telegram cannot complete the handoff.
          }
        }
      } else if (result.delivery === "preview") {
        message.textContent = "";
        openViewer(result, pending.payload);
      }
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
      if (viewerSend) viewerSend.disabled = !!pending;
      check.hidden = !pending;
    }
  }
}
