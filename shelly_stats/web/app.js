"use strict";
const TEXT = {
  en: {
    locale: "en-GB", months: "Usage per month", days: "Usage per day", voltage: "Mains voltage", table: "Show as table",
    thisMonth: "This month", frequency: "Mains frequency", power: "Power", current: "Current",
    now: "now", soFar: "until now", yesterday: "up to and including yesterday",
    daysNote: (n) => `kWh, last ${n} days`, gridNote: (n) => `volts, last ${n} hours`,
    online: "Online", offline: "Plug offline", noServer: "No connection to the server", link: "Private version",
    noUsage: "Usage will appear here from tomorrow.", noUsageYet: "Usage will appear here soon.",
    collecting: "Collecting the first measurements.", month: "Month", day: "Day", time: "Time",
  },
  nl: {
    locale: "nl-BE", months: "Verbruik per maand", days: "Verbruik per dag", voltage: "Netspanning", table: "Als tabel",
    thisMonth: "Deze maand", frequency: "Netfrequentie", power: "Vermogen", current: "Stroom",
    now: "nu", soFar: "tot nu toe", yesterday: "tot en met gisteren",
    daysNote: (n) => `kWh, laatste ${n} dagen`, gridNote: (n) => `volt, laatste ${n} uur`,
    online: "Online", offline: "Plug offline", noServer: "Geen verbinding met de server", link: "Privéversie",
    noUsage: "Vanaf morgen verschijnt hier het verbruik.", noUsageYet: "Hier verschijnt binnenkort het verbruik.",
    collecting: "De eerste metingen worden verzameld.", month: "Maand", day: "Dag", time: "Tijd",
  },
};
const $ = (id) => document.getElementById(id);
const tip = $("tip");
let last = null, set = null, t = TEXT.en;

const num = (v, d) => v == null ? "–" :
  v.toLocaleString(t.locale, { minimumFractionDigits: d, maximumFractionDigits: d });
const kwh = (v) => num(v, v < 10 ? 2 : 1);
const utc = (s) => new Date((s.length === 7 ? s + "-01" : s) + "T12:00:00Z");
const month = (s, style) => utc(s).toLocaleDateString(t.locale,
  { month: style, year: style === "long" ? "numeric" : undefined, timeZone: "UTC" });
const day = (s) => utc(s).toLocaleDateString(t.locale, { day: "numeric", month: "short", timeZone: "UTC" });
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

function bars(id, label, rows, short, long) {
  const box = $(id);
  if (!rows.length) return empty(box, set.show.today ? t.noUsageYet : t.noUsage);
  const f = frame(box, label, 0, Math.max(0.1, ...rows.map((r) => r.kwh)));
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

function line(rows) {
  const box = $("grid");
  if (rows.length < 2) return empty(box, t.collecting);
  const vs = rows.map((r) => r.v);
  let lo = Math.min(...vs), hi = Math.max(...vs);
  if (hi - lo < 4) { const mid = (hi + lo) / 2; lo = mid - 2; hi = mid + 2; }
  const f = frame(box, `${t.voltage}, ${t.gridNote(set.voltage_hours)}`, lo, hi);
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
    showTip(`${clock(r.ts)}: ${num(r.v, 1)} V`, b.left + cx * b.width / f.W, b.top + cy);
  };
  hit.addEventListener("pointermove", move);
  hit.addEventListener("pointerdown", move);
  hit.addEventListener("pointerleave", () => {
    cross.setAttribute("visibility", "hidden"); dot.setAttribute("visibility", "hidden"); hideTip();
  });
}

function charts(d) {
  hideTip();
  const rows = (list) => (list || []).map((r) => ({ key: r.period, kwh: r.kwh }));
  if (set.show.months) {
    const m = rows(d.months);
    bars("months", `${t.months}, kWh`, m, (s) => month(s, "short"), (s) => month(s, "long"));
    table("months-table", [t.month, "kWh"], m.map((r) => [month(r.key, "long"), kwh(r.kwh)]).reverse());
  }
  if (set.show.days) {
    const m = rows(d.days);
    bars("days", `${t.days}, kWh`, m, day, day);
    table("days-table", [t.day, "kWh"], m.map((r) => [day(r.key), kwh(r.kwh)]).reverse());
  }
  if (set.show.voltage_history) {
    const g = d.voltage_history || [];
    line(g);
    table("grid-table", [t.time, "V"], g.map((r) => [clock(r.ts), num(r.v, 1)]).reverse());
  }
}

function tiles(d) {
  const list = [
    ["months", t.thisMonth, kwh(d.month_kwh), "kWh", set.show.today ? t.soFar : t.yesterday],
    ["power", t.power, num(d.power, 1), "W", t.now],
    ["current", t.current, num(d.current, 2), "A", t.now],
    ["voltage", t.voltage, num(d.voltage, 1), "V", t.now],
    ["frequency", t.frequency, num(d.frequency, 2), "Hz", t.now],
  ].filter(([key]) => set.show[key]);
  $("tiles").hidden = !list.length;
  $("tiles").replaceChildren(...list.map(([, name, value, unit, note]) => {
    const add = (tag, text, parent) => {
      const n = document.createElement(tag);
      n.textContent = text;
      if (parent) parent.append(n);
      return n;
    };
    const tile = add("div", "");
    tile.className = "tile";
    add("h2", name, tile);
    const p = add("p", "", tile);
    add("b", value, p);
    p.append(" " + unit);
    add("small", note, tile);
    return tile;
  }));
}

function status(d) {
  const s = $("status");
  s.hidden = !set.show.status;
  s.className = d.online ? "on" : "off";
  s.textContent = d.online ? t.online : t.offline;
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
  document.querySelectorAll("[data-t]").forEach((n) => { n.textContent = t[n.dataset.t]; });
  $("days-note").textContent = t.daysNote(set.days);
  $("grid-note").textContent = t.gridNote(set.voltage_hours);
  $("months-card").hidden = !set.show.months;
  $("days-card").hidden = !set.show.days;
  $("grid-card").hidden = !set.show.voltage_history;
  document.querySelector("main").hidden = false;
}

async function refresh() {
  try {
    const r = await fetch("api/public");
    if (!r.ok) throw new Error(r.status);
    const { settings, data } = await r.json();
    const newSettings = JSON.stringify(settings) !== JSON.stringify(set);
    const key = (x) => x && JSON.stringify([x.months, x.days, x.voltage_history]);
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
