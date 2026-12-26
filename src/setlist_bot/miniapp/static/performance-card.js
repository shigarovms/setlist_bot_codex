function el(tag, text = "", attributes = {}) {
  const node = document.createElement(tag);
  node.textContent = text;
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  return node;
}

const moscowYear = Number(new Intl.DateTimeFormat("en", {
  year: "numeric", timeZone: "Europe/Moscow",
}).format(new Date()));
const dates = new Map();

export function performanceCard({ date, title, caption, href, activate, language, currentYear = moscowYear }) {
  if (!dates.has(language)) {
    dates.set(language, {
      short: new Intl.DateTimeFormat(language, { day: "numeric", month: "short", timeZone: "UTC" }),
      full: new Intl.DateTimeFormat(language, { dateStyle: "medium", timeZone: "UTC" }),
    });
  }
  const format = dates.get(language);
  const when = new Date(date);
  const { day, month } = Object.fromEntries(
    format.short.formatToParts(when).map(({ type, value }) => [type, value]),
  );
  const year = date.slice(0, 4);
  const calendar = el("time", "", { datetime: date, class: "performance-calendar", "aria-label": format.full.format(when) });
  calendar.append(el("span", day, { class: "performance-day", "aria-hidden": "true" }),
    el("span", month.replace(/\.$/, ""), { "aria-hidden": "true" }));
  if (Number(year) !== currentYear)
    calendar.append(el("span", year, { class: "performance-year", "aria-hidden": "true" }));
  const name = el(activate ? "span" : "div", "", { class: "performance-name" });
  name.append(el(activate ? "strong" : "h3", title));
  if (caption) name.append(el("span", caption, { class: "performance-caption" }));
  const row = href ? el("a", "", { href }) : activate ? el("button", "", { type: "button" }) : el("div");
  row.className = "performance-row";
  row.append(calendar, name);
  if (href || activate) row.append(el("span", "", { class: "performance-chevron", "aria-hidden": "true" }));
  if (activate) row.addEventListener("click", activate);
  const item = el("li", "", { class: "performance-card" });
  item.append(row);
  return item;
}
