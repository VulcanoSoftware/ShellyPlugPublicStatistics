"use strict";
const TEXT = {
  en: {
    locale: "en-GB", table: "Show as table", online: "Online", offline: "Plug offline",
    noServer: "No connection to the server", link: "Private version",
    noUsage: "Usage will appear here from tomorrow.", noUsageYet: "Usage will appear here soon.",
    collecting: "Collecting the first measurements.", time: "Time", now: "now",
    soFar: "until now", yesterday: "up to and including yesterday",
    lastDays: (n) => `last ${n} days`, lastHours: (n) => `last ${n} hours`,
    groups: { live: "Now", usage: "Usage", costs: "Costs and CO₂", plug: "The plug" },
    voltage: "Mains voltage", frequency: "Mains frequency", live_power: "Power", live_current: "Current",
    apparent_power: "Apparent power", power_factor: "Power factor", voltage_range: "Lowest and highest voltage",
    peak_power: "Highest power", last_reading: "Last measurement",
    this_month: "This month", usage_today: "Today", usage_yesterday: "Yesterday", usage_last_7_days: "Last 7 days",
    usage_last_month: "Last month", usage_year: "This year", usage_total: "Total", average_day: "Average per day",
    highest_day: "Highest day", month_forecast: "Forecast for this month", month_comparison: "Compared with last month",
    cost_today: "Costs today", cost_month: "Costs this month", cost_year: "Costs this year", cost_total: "Costs in total",
    co2_month: "CO₂ this month", co2_year: "CO₂ this year",
    uptime: "Running for", wifi_signal: "Wi-Fi signal", cloud_connected: "Shelly Cloud", free_memory: "Free memory",
    measuring_since: "Measuring since", meter_total: "Meter of the plug", firmware: "Firmware", update_available: "Firmware update",
    monthly_usage: "Usage per month", yearly_usage: "Usage per year", daily_usage: "Usage per day",
    hourly_usage: "Usage per hour", weekday_usage: "Average per weekday", power_history: "Power",
    current_history: "Current", voltage_history: "Mains voltage", frequency_history: "Mains frequency",
    sameDays: "the same days", estimate: "estimate", sinceStart: "since measuring began", sinceRestart: "since the last restart",
    sinceReset: "since the last reset", weeks: "kWh, last 12 weeks", connected: "Connected", notConnected: "Not connected",
    upToDate: "Up to date", strong: "strong", fair: "fair", weak: "weak", d: "d", h: "h", min: "min", kilo: "kg",
  },
  nl: {
    locale: "nl-BE", table: "Als tabel", online: "Online", offline: "Plug offline",
    noServer: "Geen verbinding met de server", link: "Privéversie",
    noUsage: "Vanaf morgen verschijnt hier het verbruik.", noUsageYet: "Hier verschijnt binnenkort het verbruik.",
    collecting: "De eerste metingen worden verzameld.", time: "Tijd", now: "nu",
    soFar: "tot nu toe", yesterday: "tot en met gisteren",
    lastDays: (n) => `laatste ${n} dagen`, lastHours: (n) => `laatste ${n} uur`,
    groups: { live: "Nu", usage: "Verbruik", costs: "Kosten en CO₂", plug: "De plug" },
    voltage: "Netspanning", frequency: "Netfrequentie", live_power: "Vermogen", live_current: "Stroom",
    apparent_power: "Schijnbaar vermogen", power_factor: "Arbeidsfactor", voltage_range: "Laagste en hoogste spanning",
    peak_power: "Hoogste vermogen", last_reading: "Laatste meting",
    this_month: "Deze maand", usage_today: "Vandaag", usage_yesterday: "Gisteren", usage_last_7_days: "Laatste 7 dagen",
    usage_last_month: "Vorige maand", usage_year: "Dit jaar", usage_total: "Totaal", average_day: "Gemiddeld per dag",
    highest_day: "Hoogste dag", month_forecast: "Verwachting deze maand", month_comparison: "Vergeleken met vorige maand",
    cost_today: "Kosten vandaag", cost_month: "Kosten deze maand", cost_year: "Kosten dit jaar", cost_total: "Kosten in totaal",
    co2_month: "CO₂ deze maand", co2_year: "CO₂ dit jaar",
    uptime: "Draait al", wifi_signal: "Wifi-signaal", cloud_connected: "Shelly Cloud", free_memory: "Vrij geheugen",
    measuring_since: "Meet sinds", meter_total: "Teller van de plug", firmware: "Firmware", update_available: "Firmware-update",
    monthly_usage: "Verbruik per maand", yearly_usage: "Verbruik per jaar", daily_usage: "Verbruik per dag",
    hourly_usage: "Verbruik per uur", weekday_usage: "Gemiddeld per weekdag", power_history: "Vermogen",
    current_history: "Stroom", voltage_history: "Netspanning", frequency_history: "Netfrequentie",
    sameDays: "dezelfde dagen", estimate: "schatting", sinceStart: "sinds het begin van de metingen", sinceRestart: "sinds de laatste herstart",
    sinceReset: "sinds de laatste reset", weeks: "kWh, laatste 12 weken", connected: "Verbonden", notConnected: "Niet verbonden",
    upToDate: "Bijgewerkt", strong: "sterk", fair: "redelijk", weak: "zwak", d: "d", h: "u", min: "min", kilo: "kg",
  },
};
const $ = (id) => document.getElementById(id);
const tip = $("tip");
let last = null, set = null, t = TEXT.en;

const num = (v, d) => v == null ? "–" :
  v.toLocaleString(t.locale, { minimumFractionDigits: d, maximumFractionDigits: d });
const kwh = (v) => num(v, v < 10 ? 2 : 1);
const utc = (s) => new Date((s.length === 7 ? s + "-01" : s) + "T12:00:00Z");
const money = (v) => v == null ? "–" : v.toLocaleString(t.locale, { style: "currency", currency: set.currency });
const month = (s, style) => utc(s).toLocaleDateString(t.locale,
  { month: style, year: style === "long" ? "numeric" : undefined, timeZone: "UTC" });
const day = (s, year) => utc(s).toLocaleDateString(t.locale,
  { day: "numeric", month: "short", ...(year && { year: "numeric" }), timeZone: "UTC" });
const weekday = (i, style) => new Date(Date.UTC(2024, 0, 1 + i)).toLocaleDateString(t.locale, { weekday: style, timeZone: "UTC" });
const moment = (ts) => new Date(ts * 1000).toLocaleString(t.locale,
  { weekday: "short", hour: "2-digit", minute: "2-digit", timeZone: set.timezone });
const clock = (ts) => new Date(ts * 1000).toLocaleTimeString(t.locale,
  { hour: "2-digit", minute: "2-digit", timeZone: set.timezone, ...(set.voltage_hours > 24 && { weekday: "short" }) });

function el(name, attrs, parent, text) {
  const n = document.createElementNS("http://www.w3.org/2000/svg", name);
  for (const k in attrs) n.setAttribute(k, attrs[k]);
  if (text != null) n.textContent = text;
  if (parent) parent.append(n);
  return n;
}
function showTip(text, x, y) {
  tip.textContent = text;
  tip.hidden = false;
  const w = tip.offsetWidth;
  tip.style.left = Math.max(4, Math.min(innerWidth - w - 4, x - w / 2)) + "px";
  tip.style.top = Math.max(4, y - 42) + "px";
}
const hideTip = () => { tip.hidden = true; };

function ticks(min, max, count) {
  const raw = (max - min) / count, p = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 5, 10].map((m) => m * p).find((s) => s >= raw);
  const out = [];
  for (let i = Math.floor(min / step + 1e-9); i <= Math.ceil(max / step - 1e-9); i++) out.push(i * step);
  return { values: out, digits: Math.max(0, -Math.floor(Math.log10(step) + 1e-9)) };
}
function frame(box, label, min, max) {
  const W = Math.max(260, box.clientWidth), H = 220, L = 44, R = 8, T = 20, B = 26;
  const scale = ticks(min, max, 4), lo = scale.values[0], hi = scale.values.at(-1);
  const y = (v) => H - B - (v - lo) / (hi - lo) * (H - T - B);
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, height: H, role: "group", "aria-label": label });
  for (const v of scale.values) {
    el("line", { class: "gridline", x1: L, x2: W - R, y1: y(v), y2: y(v) }, svg);
    el("text", { x: L - 8, y: y(v) + 4, "text-anchor": "end" }, svg, num(v, scale.digits));
  }
  box.replaceChildren(svg);
  return { svg, y, W, H, L, R, T, B };
}
function empty(box, text) {
  const p = document.createElement("p");
  p.textContent = text;
  box.replaceChildren(p);
}
function table(id, head, rows) {
  const body = $(id);
  body.replaceChildren();
  [head, ...rows].forEach((r, i) => {
    const tr = body.insertRow();
    r.forEach((c) => {
      const cell = document.createElement(i ? "td" : "th");
      cell.textContent = c;
      tr.append(cell);
    });
  });
}

function bars(box, label, rows, short, long) {
  if (!rows.length) return empty(box, set.show.include_today ? t.noUsageYet : t.noUsage);
  const f = frame(box, label, 0, Math.max(0.01, ...rows.map((r) => r.kwh)));
  const slot = (f.W - f.L - f.R) / rows.length;
  const w = Math.min(24, slot * .75), every = Math.ceil(44 / slot), base = f.y(0);
  rows.forEach((r, i) => {
    const cx = f.L + slot * (i + .5), top = f.y(r.kwh), h = base - top, q = Math.min(4, h, w / 2);
    const text = `${long(r.key)}: ${kwh(r.kwh)} kWh`;
    const hit = el("rect", { class: "hit", x: cx - slot / 2, y: f.T, width: slot, height: base - f.T,
      tabindex: 0, role: "img", "aria-label": text }, f.svg);
    const show = () => {
      const b = hit.getBoundingClientRect();
      showTip(text, b.left + b.width / 2, b.top + top - f.T);
    };
    hit.addEventListener("pointerenter", show);
    hit.addEventListener("pointerdown", show);
    hit.addEventListener("focus", show);
    hit.addEventListener("pointerleave", hideTip);
    hit.addEventListener("blur", hideTip);
    el("path", { class: "bar", "pointer-events": "none",
      d: `M${cx - w / 2} ${base}v${-(h - q)}q0 ${-q} ${q} ${-q}h${w - 2 * q}q${q} 0 ${q} ${q}v${h - q}z` }, f.svg);
    if ((rows.length - 1 - i) % every === 0)
      el("text", cx + 22 > f.W ? { x: f.W, y: f.H - 6, "text-anchor": "end" } : { x: cx, y: f.H - 6, "text-anchor": "middle" },
        f.svg, short(r.key));
    if (i === rows.length - 1 && slot > 40)
      el("text", { class: "value", x: cx, y: top - 6, "text-anchor": "middle", "pointer-events": "none" }, f.svg, kwh(r.kwh));
  });
}

function line(box, label, rows, unit, digits, span) {
  if (rows.length < 2) return empty(box, t.collecting);
  const vs = rows.map((r) => r.v);
  let lo = Math.min(...vs), hi = Math.max(...vs);
  if (!span) { // power and current start at zero
    lo = Math.min(0, lo);
    hi = Math.max(hi, 0.01);
  } else if (hi - lo < span) {
    const mid = (hi + lo) / 2;
    lo = mid - span / 2;
    hi = mid + span / 2;
  }
  const f = frame(box, label, lo, hi);
  const t0 = rows[0].ts, t1 = rows.at(-1).ts;
  const x = (ts) => f.L + (ts - t0) / (t1 - t0) * (f.W - f.L - f.R);
  // A gap in the measurements stays a gap in the line.
  const d = rows.map((r, i) =>
    `${i && r.ts - rows[i - 1].ts <= 1200 ? "L" : "M"}${x(r.ts)} ${f.y(r.v)}`).join("");
  el("path", { class: "line", d }, f.svg);
  const n = Math.min(rows.length, f.W < 480 ? 4 : 7);
  for (let i = 0; i < n; i++) {
    const ts = t0 + (t1 - t0) * i / (n - 1);
    el("text", { x: x(ts), y: f.H - 6, "text-anchor": i === 0 ? "start" : i === n - 1 ? "end" : "middle" },
      f.svg, clock(ts));
  }
  const cross = el("line", { class: "cross", y1: f.T, y2: f.H - f.B, visibility: "hidden" }, f.svg);
  const dot = el("circle", { class: "dot", r: 5, visibility: "hidden" }, f.svg);
  const hit = el("rect", { class: "hit", x: f.L, y: f.T, width: f.W - f.L - f.R, height: f.H - f.T - f.B }, f.svg);
  const move = (e) => {
    const b = f.svg.getBoundingClientRect(), px = (e.clientX - b.left) * f.W / b.width;
    const r = rows.reduce((a, c) => Math.abs(x(c.ts) - px) < Math.abs(x(a.ts) - px) ? c : a);
    const cx = x(r.ts), cy = f.y(r.v);
    cross.setAttribute("x1", cx); cross.setAttribute("x2", cx);
    dot.setAttribute("cx", cx); dot.setAttribute("cy", cy);
    cross.setAttribute("visibility", "visible"); dot.setAttribute("visibility", "visible");
    showTip(`${clock(r.ts)}: ${num(r.v, digits)} ${unit}`, b.left + cx * b.width / f.W, b.top + cy);
  };
  hit.addEventListener("pointermove", move);
  hit.addEventListener("pointerdown", move);
  hit.addEventListener("pointerleave", () => {
    cross.setAttribute("visibility", "hidden"); dot.setAttribute("visibility", "hidden"); hideTip();
  });
}

// key: [value, unit, note]. The order here is the order on the page.
const use = (v, note) => [kwh(v), "kWh", note];
const until = () => set.show.include_today ? t.soFar : t.yesterday;
const TILES = {
  live: {
    live_power: (v) => [num(v, 1), "W", t.now],
    live_current: (v) => [num(v, 2), "A", t.now],
    voltage: (v) => [num(v, 1), "V", t.now],
    frequency: (v) => [num(v, 2), "Hz", t.now],
    apparent_power: (v) => [num(v, 1), "VA", t.now],
    power_factor: (v) => [num(v, 2), "", t.now],
    peak_power: (v) => [num(v, 1), "W", t.lastHours(set.voltage_hours)],
    voltage_range: (v) => [v ? `${num(v.low, 0)}–${num(v.high, 0)}` : "–", "V", t.lastHours(set.voltage_hours)],
    last_reading: (v) => [v ? clock(v) : "–", "", v ? day(new Date(v * 1000).toLocaleDateString("sv", { timeZone: set.timezone })) : ""],
  },
  usage: {
    usage_today: (v) => use(v, t.soFar),
    usage_yesterday: (v) => use(v),
    usage_last_7_days: (v) => use(v, t.yesterday),
    monthly_usage: (v) => use(v.this_month, until()),
    month_forecast: (v) => use(v, t.estimate),
    month_comparison: (v) => [v == null ? "–" : `${v > 0 ? "+" : ""}${num(v, 0)}`, "%", t.sameDays],
    usage_last_month: (v) => use(v),
    usage_year: (v) => use(v, until()),
    usage_total: (v) => use(v, t.sinceStart),
    average_day: (v) => use(v),
    highest_day: (v) => use(v?.kwh, v ? day(v.period, true) : ""),
  },
  costs: {
    cost_today: (v) => [money(v), "", t.soFar],
    cost_month: (v) => [money(v), "", until()],
    cost_year: (v) => [money(v), "", until()],
    cost_total: (v) => [money(v), "", t.sinceStart],
    co2_month: (v) => [num(v, 1), t.kilo, until()],
    co2_year: (v) => [num(v, 1), t.kilo, until()],
  },
  plug: {
    uptime: (v) => [v == null ? "–" : v >= 86400 ? `${Math.floor(v / 86400)} ${t.d} ${Math.floor(v % 86400 / 3600)} ${t.h}`
      : `${Math.floor(v / 3600)} ${t.h} ${Math.floor(v % 3600 / 60)} ${t.min}`, "", t.sinceRestart],
    wifi_signal: (v) => [num(v, 0), "dBm", v == null ? "" : v >= -60 ? t.strong : v >= -75 ? t.fair : t.weak],
    cloud_connected: (v) => [v == null ? "–" : v ? t.connected : t.notConnected, "", ""],
    free_memory: (v) => [num(v, 0), "%", t.now],
    measuring_since: (v) => [v ? day(v, true) : "–", "", ""],
    meter_total: (v) => use(v, t.sinceReset),
    firmware: (v) => [v || "–", "", ""],
    update_available: (v) => [v == null ? "–" : v || t.upToDate, "", ""],
  },
};

const barChart = (note, rows, short, long) => ({ note, draw(box, d, key, tableRows) {
  const list = rows(d).map((r) => ({ key: r.period, kwh: r.kwh }));
  bars(box, `${t[key]}, ${note()}`, list, short, long);
  tableRows([t.time, "kWh"], list.map((r) => [long(r.key), kwh(r.kwh)]));
} });
const lineChart = (unit, digits, span) => ({ note: () => `${unit}, ${t.lastHours(set.voltage_hours)}`, draw(box, d, key, tableRows) {
  line(box, `${t[key]}, ${unit}`, d, unit, digits, span);
  tableRows([t.time, unit], d.map((r) => [clock(r.ts), num(r.v, digits)]).reverse());
} });
const CHARTS = {
  power_history: lineChart("W", 1),
  current_history: lineChart("A", 2),
  hourly_usage: barChart(() => `kWh, ${t.lastHours(set.hours)}`, (d) => d, clock, moment),
  daily_usage: barChart(() => `kWh, ${t.lastDays(set.days)}`, (d) => d, (s) => day(s), (s) => day(s)),
  weekday_usage: barChart(() => t.weeks, (d) => d, (i) => weekday(i, "short"), (i) => weekday(i, "long")),
  monthly_usage: barChart(() => "kWh", (d) => d.months, (s) => month(s, "short"), (s) => month(s, "long")),
  yearly_usage: barChart(() => "kWh", (d) => d, String, String),
  voltage_history: lineChart("V", 1, 4),
  frequency_history: lineChart("Hz", 2, 0.1),
};

function make(tag, props, ...children) {
  const n = Object.assign(document.createElement(tag), props);
  n.append(...children);
  return n;
}

function tiles(d) {
  const groups = Object.entries(TILES).map(([name, list]) =>
    [name, Object.entries(list).filter(([key]) => set.show[key])]).filter(([, list]) => list.length);
  $("tiles").replaceChildren(...groups.flatMap(([name, list]) => [
    ...(groups.length > 1 ? [make("h2", { className: "group", textContent: t.groups[name] })] : []),
    make("section", { className: "tiles" }, ...list.map(([key, show]) => {
      const [value, unit, note] = show(d[key]);
      return make("div", { className: "tile" },
        make("h2", { textContent: t[key === "monthly_usage" ? "this_month" : key] }),
        make("p", {}, make("b", { textContent: value, className: value.length > 7 ? "long" : "" }), ` ${unit}`),
        make("small", { textContent: note || "" }));
    })),
  ]));
}

function charts(d) {
  hideTip();
  for (const [key, chart] of Object.entries(CHARTS))
    if (set.show[key]) chart.draw($(key), d[key], key, (head, rows) => table(`${key}-table`, head, rows));
}

function chartCards() {
  $("charts").replaceChildren(...Object.entries(CHARTS).filter(([key]) => set.show[key]).map(([key, chart]) =>
    make("section", { className: "card" },
      make("h2", {}, `${t[key]} `, make("small", { textContent: chart.note() })),
      make("div", { className: "chart", id: key }),
      make("details", {}, make("summary", { textContent: t.table }), make("table", { id: `${key}-table` })))));
}

function status(d) {
  const s = $("status");
  s.hidden = !set.show.status;
  s.className = d.status ? "on" : "off";
  s.textContent = d.status ? t.online : t.offline;
}

const saved = {
  get() { try { return localStorage.getItem("language"); } catch { return null; } },
  set(v) { try { localStorage.setItem("language", v); } catch { /* private mode */ } },
};

// Everything that depends on the settings or the language, not on new measurements.
function layout() {
  const lang = (set.language_switch && TEXT[saved.get()]) ? saved.get() : set.language;
  t = TEXT[lang];
  const root = document.documentElement;
  root.lang = lang;
  if (set.theme !== "auto") root.dataset.theme = set.theme;
  root.style.setProperty("--accent", set.accent_color);
  document.title = $("title").textContent = set.title;
  $("language").value = lang;
  $("language").hidden = !set.language_switch;
  $("link").hidden = !set.link_url;
  if (set.link_url) $("link").href = set.link_url;
  $("link").textContent = set.link_text || t.link;
  chartCards();
  document.querySelector("main").hidden = false;
}

async function refresh() {
  try {
    const r = await fetch("api/public");
    if (!r.ok) throw new Error(r.status);
    const { settings, data } = await r.json();
    const newSettings = JSON.stringify(settings) !== JSON.stringify(set);
    const key = (x) => x && JSON.stringify(Object.keys(CHARTS).map((k) => x[k]));
    const newCharts = newSettings || key(data) !== key(last);
    set = settings;
    last = data;
    if (newSettings) layout();
    $("error").hidden = true;
    status(data);
    tiles(data);
    if (newCharts) charts(data); // only redraw when something changed
  } catch (e) {
    console.error(e);
    if (set) {
      $("status").hidden = false;
      $("status").className = "off";
      $("status").textContent = t.noServer;
    } else {
      $("error").hidden = false;
      $("error").textContent = t.noServer;
    }
  }
}
$("language").addEventListener("change", (e) => {
  saved.set(e.target.value);
  layout();
  status(last);
  tiles(last);
  charts(last);
});
let timer;
addEventListener("resize", () => {
  clearTimeout(timer);
  timer = setTimeout(() => last && charts(last), 150);
});
refresh();
setInterval(() => { if (!document.hidden) refresh(); }, 10000);
document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });
