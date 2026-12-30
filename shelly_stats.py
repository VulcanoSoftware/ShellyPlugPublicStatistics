#!/usr/bin/env python3
"""Shelly Plug Public Statistics: a small public web page for a Shelly Plug PM Gen3.

This one file is the whole program. It needs Python 3.9 or newer, and a config.yml:
https://vulcanosoftware.github.io/ShellyPlugPublicStatistics/
"""
import argparse
import copy
import hashlib
import http.client
import json
import os
import re
import secrets
import signal
import sys
import threading
import time
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, available_timezones

__version__ = "1.1.0"


# ---------- config.yml ----------

# Settings that are left out of config.yml keep these values.
DEFAULTS = {
    "title": "Power usage",
    "language": "en",
    "language_switch": True,
    "timezone": "Europe/Brussels",
    "plug": {"host": "", "password": "", "poll_seconds": 10},
    "server": {"address": "0.0.0.0", "port": 8080},
    "public": {
        "status": True,
        "voltage": True,
        "frequency": True,
        "voltage_history": True,
        "monthly_usage": True,
        "daily_usage": False,
        "live_power": False,
        "live_current": False,
        "include_today": False,
    },
    "private_link": {"enabled": True, "url": "https://control.shelly.cloud", "text": ""},
    "appearance": {"theme": "auto", "accent_color": "#257de0"},
    "history": {"months": 12, "days": 30, "voltage_hours": 24},
    "storage": {"file": "data.json", "save_minutes": 5, "retention_days": 0},
}

RANGES = {
    ("plug", "poll_seconds"): (2, 3600),
    ("server", "port"): (1, 65535),
    ("history", "months"): (1, 120),
    ("history", "days"): (1, 366),
    ("history", "voltage_hours"): (1, 168),
    ("storage", "save_minutes"): (1, 1440),
    ("storage", "retention_days"): (0, 36500),
}

TYPE_NAMES = {str: "text (put it in quotes)", bool: "true or false", int: "a whole number"}


class ConfigError(Exception):
    pass


def load_config(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return parse_config(f.read())
    except (OSError, UnicodeDecodeError) as e:
        raise ConfigError(f"cannot read {path}: {e}") from e


def read_yaml(text):
    """Reads the simple YAML that config.yml uses: 'name: value' lines, in sections or not."""
    result, section = {}, None
    for number, line in enumerate(text.split("\n"), 1):
        line = line.rstrip()
        if not line or line.lstrip().startswith("#"):
            continue
        m = re.fullmatch(r"( *)([A-Za-z_]+):(?: +(.*))?", line)
        if not m or (m[1] and section is None):
            raise ConfigError(f"line {number} of config.yml is not a 'name: value' line")
        indented, name = bool(m[1]), m[2]
        try:
            value = _yaml_value(m[3] or "")
        except ValueError as e:
            raise ConfigError(f"line {number} of config.yml: put the value of {name} in quotes") from e
        if not indented:
            section = value = {} if value is None else value
            if not isinstance(value, dict):
                section = None
        target = section if indented else result
        if name in target:
            raise ConfigError(f"line {number} of config.yml: {name} is there twice")
        target[name] = value
    return result


def _yaml_value(text):
    if text.startswith('"'):
        value, end = json.JSONDecoder().raw_decode(text)
        rest = text[end:]
    elif text.startswith("'"):
        m = re.match(r"'((?:[^']|'')*)'", text)
        if not m:
            raise ValueError
        value, rest = m[1].replace("''", "'"), text[m.end():]
    else:
        text = re.split(r"(?:^|\s)#", text)[0].strip()
        if text in ("", "null", "~"):
            return None
        if text in ("true", "false"):
            return text == "true"
        if re.fullmatch(r"-?[0-9]+", text):
            return int(text)
        if text[0] in "[]{}&*!|>%@`," or ": " in text:
            raise ValueError
        return text
    if rest and not re.match(r"\s+#", rest):
        raise ValueError
    return value


def parse_config(text):
    given = read_yaml(text)
    errors = []
    config = copy.deepcopy(DEFAULTS)
    _merge(config, given, "", errors)
    if not errors:
        _validate(config, errors)
    if errors:
        raise ConfigError("\n  - ".join(["please fix config.yml:", *errors]))
    return config


def _merge(target, given, prefix, errors):
    if not isinstance(given, dict):
        errors.append(f"{prefix.rstrip('.')} must contain settings like 'name: value'")
        return
    for key, value in given.items():
        name = f"{prefix}{key}"
        if key not in target:
            errors.append(f"{name} is not a known setting")
        elif isinstance(target[key], dict):
            _merge(target[key], value, f"{name}.", errors)
        elif value is None and isinstance(target[key], str):
            target[key] = ""
        elif type(value) is not type(target[key]):
            errors.append(f"{name} must be {TYPE_NAMES[type(target[key])]}")
        else:
            target[key] = value


def _validate(c, errors):
    if not re.fullmatch(r"[A-Za-z0-9.-]+(:[0-9]+)?", c["plug"]["host"]):
        errors.append("plug.host must be the IP address of your plug, for example 192.168.1.50")
    if c["language"] not in ("en", "nl"):
        errors.append("language must be en or nl")
    try:
        ZoneInfo(c["timezone"])
    except Exception:  # zoneinfo raises several types for bad names
        if available_timezones():
            errors.append("timezone is unknown; use a name such as Europe/Brussels")
        else:
            errors.append("this computer has no list of time zones; install it with "
                          "'py -m pip install tzdata' (Windows) or 'sudo apt install tzdata' (Linux)")
    if c["appearance"]["theme"] not in ("auto", "light", "dark"):
        errors.append("appearance.theme must be auto, light or dark")
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", c["appearance"]["accent_color"]):
        errors.append('appearance.accent_color must look like "#257de0"')
    if c["private_link"]["enabled"]:
        try:
            url = urlsplit(c["private_link"]["url"])
            ok = url.scheme in ("http", "https") and url.hostname
        except ValueError:
            ok = False
        if not ok:
            errors.append("private_link.url must start with https:// or http://")
    if not c["storage"]["file"].strip():
        errors.append("storage.file cannot be empty")
    for (section, key), (low, high) in RANGES.items():
        if not low <= c[section][key] <= high:
            errors.append(f"{section}.{key} must be between {low} and {high}")


# ---------- Reading the plug ----------

PATH = "/rpc/PM1.GetStatus?id=0"


class PlugError(Exception):
    pass


def read_plug(host, password):
    status, challenge, body = _get(host)
    if status == 401:
        if not password:
            raise PlugError("the plug asks for a password; set plug.password in config.yml")
        status, _, body = _get(host, _digest(challenge, password))
        if status == 401:
            raise PlugError("the plug refused the password")
    if status == 404:
        raise PlugError("this device has no PM1 power meter; is it a Shelly Plug PM Gen3?")
    if status != 200:
        raise PlugError(f"the plug answered with HTTP {status}")
    try:
        reading = json.loads(body)
    except ValueError as e:
        raise PlugError("unexpected answer from the plug") from e
    if not isinstance(reading, dict):
        raise PlugError("unexpected answer from the plug")
    return reading


def _get(host, authorization=None):
    connection = http.client.HTTPConnection(host, timeout=5)
    try:
        headers = {"Authorization": authorization} if authorization else {}
        connection.request("GET", PATH, headers=headers)
        r = connection.getresponse()
        return r.status, r.getheader("WWW-Authenticate", ""), r.read(65536)
    except (OSError, http.client.HTTPException) as e:
        raise PlugError(f"no connection to {host}: {e}") from e
    finally:
        connection.close()


def _digest(challenge, password):
    """Answers the SHA-256 challenge that Gen2+ devices use (RFC 7616)."""
    realm = re.search(r'realm="([^"]*)"', challenge)
    nonce = re.search(r'\bnonce="?([^",\s]+)', challenge)
    if not realm or not nonce:
        raise PlugError("the plug sent an unknown login challenge")
    realm, nonce, cnonce = realm[1], nonce[1], secrets.token_hex(16)

    def sha(text):
        return hashlib.sha256(text.encode()).hexdigest()

    response = sha(":".join((sha(f"admin:{realm}:{password}"), nonce, "00000001", cnonce,
                             "auth", sha(f"GET:{PATH}"))))
    return (f'Digest username="admin", realm="{realm}", nonce="{nonce}", uri="{PATH}", '
            f'algorithm=SHA-256, qop=auth, nc=00000001, cnonce="{cnonce}", response="{response}"')


# ---------- Measurements, and what is public ----------

BUCKET = 600  # voltage is averaged per 10 minutes


class Store:
    def __init__(self, path, config):
        self.path = path
        self.config = config
        self.tz = ZoneInfo(config["timezone"])
        self.lock = threading.Lock()
        self.live = {}  # the latest reading, kept in memory only
        self.live_at = 0
        self.last_total = None  # latest meter reading in Wh
        self.days = {}  # "2026-12-31": Wh
        self.voltage = []  # [start of the 10 minutes, sum, number of readings]
        # A damaged file raises an error here. Starting empty would overwrite the history.
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            self.last_total = data["last_total_wh"]
            self.days = data["days_wh"]
            self.voltage = data["voltage"]

    def _date(self, now):
        return datetime.fromtimestamp(now, self.tz).date()

    def add(self, reading, now=None):
        """Processes one reading. Usage is the difference with the previous meter reading."""
        now = time.time() if now is None else now
        total = (reading.get("aenergy") or {}).get("total")
        volts = reading.get("voltage")
        with self.lock:
            self.live, self.live_at = reading, now
            if total is not None:
                if self.last_total is None:
                    used = 0  # the first reading is only the starting point
                elif total < self.last_total:
                    used = total  # the meter was reset
                else:
                    used = total - self.last_total
                day = self._date(now).isoformat()
                self.days[day] = self.days.get(day, 0) + used
                self.last_total = total
            if volts is not None:
                start = int(now // BUCKET * BUCKET)
                if not self.voltage or self.voltage[-1][0] < start:
                    self.voltage.append([start, 0, 0])
                self.voltage[-1][1] += volts
                self.voltage[-1][2] += 1

            oldest = now - self.config["history"]["voltage_hours"] * 3600
            while self.voltage and self.voltage[0][0] < oldest:
                self.voltage.pop(0)
            keep = self.config["storage"]["retention_days"]
            if keep:
                limit = (self._date(now) - timedelta(days=keep)).isoformat()
                self.days = {d: wh for d, wh in self.days.items() if d >= limit}

    def save(self):
        """Replaces the file in one step, so a power cut cannot leave half a file."""
        with self.lock:
            text = json.dumps({"last_total_wh": self.last_total, "days_wh": self.days,
                               "voltage": self.voltage}, separators=(",", ":"))
        temporary = self.path + ".tmp"
        with open(temporary, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temporary, self.path)

    def public(self, now=None):
        """ALL measured data that visitors can get. Only add fields on purpose.

        A field that is switched off in config.yml is left out completely.
        """
        now = time.time() if now is None else now
        show, history = self.config["public"], self.config["history"]
        today = self._date(now).isoformat()
        out = {}
        with self.lock:
            online = now - self.live_at < max(60, 3 * self.config["plug"]["poll_seconds"])
            live = self.live if online else {}
            if show["status"]:
                out["online"] = online
            for setting, name, source in (("voltage", "voltage", "voltage"),
                                          ("frequency", "frequency", "freq"),
                                          ("live_power", "power", "apower"),
                                          ("live_current", "current", "current")):
                if show[setting]:
                    out[name] = live.get(source)

            # Without today, live usage cannot be worked out from the totals.
            days = {d: wh for d, wh in self.days.items()
                    if d < today or (show["include_today"] and d == today)}
            if show["monthly_usage"]:
                months = {}
                for d, wh in days.items():
                    months[d[:7]] = months.get(d[:7], 0) + wh
                out["months"] = _newest(months, history["months"])
                current = months.get(today[:7])
                out["month_kwh"] = None if current is None else round(current / 1000, 2)
            if show["daily_usage"]:
                out["days"] = _newest(days, history["days"])
            if show["voltage_history"]:
                out["voltage_history"] = [{"ts": t, "v": round(total / n, 1)}
                                          for t, total, n in self.voltage]
        return out


def _newest(usage, count):
    return [{"period": p, "kwh": round(wh / 1000, 2)} for p, wh in sorted(usage.items())[-count:]]


# ---------- The public page ----------

PAGE_HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Power usage</title>
<link rel="icon" href="icon.svg">
<link rel="stylesheet" href="style.css">
</head>
<body>
<main hidden>
  <header>
    <h1 id="title"></h1>
    <div class="actions">
      <p id="status" role="status"></p>
      <select id="language" aria-label="Language / Taal">
        <option value="en">English</option>
        <option value="nl">Nederlands</option>
      </select>
      <a class="button" id="link" target="_blank" rel="noopener noreferrer"></a>
    </div>
  </header>
  <section class="tiles" id="tiles"></section>
  <section class="card" id="months-card">
    <h2><span data-t="months"></span> <small>kWh</small></h2>
    <div class="chart" id="months"></div>
    <details><summary data-t="table"></summary><table id="months-table"></table></details>
  </section>
  <section class="card" id="days-card">
    <h2><span data-t="days"></span> <small id="days-note"></small></h2>
    <div class="chart" id="days"></div>
    <details><summary data-t="table"></summary><table id="days-table"></table></details>
  </section>
  <section class="card" id="grid-card">
    <h2><span data-t="voltage"></span> <small id="grid-note"></small></h2>
    <div class="chart" id="grid"></div>
    <details><summary data-t="table"></summary><table id="grid-table"></table></details>
  </section>
</main>
<p id="error" hidden></p>
<div id="tip" hidden></div>
<script src="app.js"></script>
</body>
</html>
"""

PAGE_CSS = r""":root {
  color-scheme: light;
  --page: #f4f5f7; --surface: #fff; --ink: #191919; --muted: #666;
  --grid: #e4e4e4; --accent: #257de0; --series: var(--accent); --good: #0aac23; --button: #1b64be; --bad: #dc3c3d;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    color-scheme: dark; --page: #101010; --surface: #191919; --ink: #efefef; --muted: #9c9c9c;
    --grid: #303030; --series: color-mix(in oklab, var(--accent) 88%, white);
  }
}
:root[data-theme="dark"] {
  color-scheme: dark; --page: #101010; --surface: #191919; --ink: #efefef; --muted: #9c9c9c;
  --grid: #303030; --series: color-mix(in oklab, var(--accent) 88%, white);
}
* { box-sizing: border-box; }
[hidden] { display: none !important; }
body { margin: 0; background: var(--page); color: var(--ink); font: 16px/1.5 system-ui, sans-serif; }
main { max-width: 60rem; margin: 0 auto; padding: 2rem 1rem 3rem; }
header { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: .5rem 1rem; margin-bottom: 1.25rem; }
h1 { font-size: 1.6rem; line-height: 1.2; margin: 0; }
h2 { font-size: .95rem; font-weight: 600; margin: 0; }
small { color: var(--muted); font-weight: 400; font-size: .85rem; }
.actions { display: flex; flex-wrap: wrap; align-items: center; gap: 1rem; }
.button { background: var(--button); color: #fff; padding: .45rem .9rem; border-radius: 8px; font-size: .9rem; font-weight: 600; text-decoration: none; }
select { font: inherit; font-size: .9rem; color: var(--ink); background: var(--surface); border: 1px solid var(--grid); border-radius: 8px; padding: .4rem .5rem; }
.button:hover { filter: brightness(1.12); }
.button:focus-visible { outline: 2px solid var(--series); outline-offset: 2px; }
#status { margin: 0; color: var(--muted); }
#status::before { content: "●"; margin-right: .4rem; }
#status.on::before { color: var(--good); }
#status.off::before { content: "✕"; color: var(--bad); }
.tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(10rem, 1fr)); gap: 1rem; margin-bottom: 1rem; }
.tile, .card { background: var(--surface); border-radius: 12px; padding: 1rem 1.25rem; }
.tile h2 { color: var(--muted); font-weight: 500; }
.tile p { margin: .1rem 0 0; }
.tile b { font-size: 1.9rem; font-weight: 600; line-height: 1.3; }
.card { margin-bottom: 1rem; }
.chart { min-height: 220px; margin-top: .75rem; }
.chart p { color: var(--muted); margin: 0; padding: 5rem 1rem; text-align: center; }
svg { display: block; width: 100%; }
svg text { fill: var(--muted); font-size: 12px; }
svg .value { fill: var(--ink); }
.gridline { stroke: var(--grid); }
.bar { fill: var(--series); }
.line { fill: none; stroke: var(--series); stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; }
.dot { fill: var(--series); stroke: var(--surface); stroke-width: 2; }
.cross { stroke: var(--muted); }
.hit { fill: transparent; }
.hit:hover + .bar, .hit:focus + .bar { opacity: .75; }
.hit:focus { outline: none; }
details { margin-top: .5rem; color: var(--muted); font-size: .9rem; }
details[open] { max-height: 20rem; overflow: auto; }
summary { cursor: pointer; }
table { border-collapse: collapse; margin-top: .5rem; color: var(--ink); font-variant-numeric: tabular-nums; }
th, td { text-align: left; padding: .2rem 1.5rem .2rem 0; border-bottom: 1px solid var(--grid); }
td:last-child, th:last-child { text-align: right; padding-right: 0; }
#tip { position: fixed; pointer-events: none; background: var(--ink); color: var(--surface); padding: .3rem .6rem; border-radius: 6px; font-size: .85rem; white-space: nowrap; }
#error { text-align: center; padding: 3rem 1rem; }
"""

PAGE_JS = r""""use strict";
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
"""

PAGE_ICON = r"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="8" fill="#257de0"/><path d="M18 4 8 18h7l-1 10 10-14h-7z" fill="#fff"/></svg>
"""


# ---------- The web server ----------

HEADERS = {
    "Content-Security-Policy":
        "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


def display_settings(c):
    """The settings that the page needs. No secrets here."""
    show, link = c["public"], c["private_link"]
    return {
        "title": c["title"],
        "language": c["language"],
        "language_switch": c["language_switch"],
        "timezone": c["timezone"],
        "theme": c["appearance"]["theme"],
        "accent_color": c["appearance"]["accent_color"],
        "link_url": link["url"] if link["enabled"] else None,
        "link_text": link["text"],
        "days": c["history"]["days"],
        "voltage_hours": c["history"]["voltage_hours"],
        "show": {
            "status": show["status"], "voltage": show["voltage"], "frequency": show["frequency"],
            "power": show["live_power"], "current": show["live_current"],
            "months": show["monthly_usage"], "days": show["daily_usage"],
            "voltage_history": show["voltage_history"], "today": show["include_today"],
        },
    }


def create_server(config, store):
    pages = {
        "/": (PAGE_HTML.encode(), "text/html; charset=utf-8"),
        "/style.css": (PAGE_CSS.encode(), "text/css; charset=utf-8"),
        "/app.js": (PAGE_JS.encode(), "text/javascript; charset=utf-8"),
        "/icon.svg": (PAGE_ICON.encode(), "image/svg+xml"),
    }
    settings = display_settings(config)

    class Handler(BaseHTTPRequestHandler):
        timeout = 10  # seconds; a slow or silent visitor is disconnected
        server_version = "shelly-stats"
        sys_version = ""

        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/api/public":
                body = json.dumps({"settings": settings, "data": store.public()}).encode()
                self.reply(200, body, "application/json", "public, max-age=5")
            elif path in pages:
                self.reply(200, *pages[path], "no-cache")
            else:
                self.reply(404, b"Not found", "text/plain", "no-cache")

        do_HEAD = do_GET

        def reply(self, status, body, kind, cache):
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", cache)
            for name, value in HEADERS.items():
                self.send_header(name, value)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def log_message(self, *args):
            pass  # visitors are not logged

    class Server(ThreadingHTTPServer):
        def handle_error(self, request, client_address):
            pass  # a visitor that disconnects early is not a problem

    return Server((config["server"]["address"], config["server"]["port"]), Handler)


# ---------- Start ----------

def log(message):
    print(message, flush=True)


def collect(config, store, stop):
    plug, save_every = config["plug"], config["storage"]["save_minutes"] * 60
    failing, saved = False, time.monotonic()
    while not stop.is_set():
        try:
            store.add(read_plug(plug["host"], plug["password"]))
            if failing:
                log("The plug is reachable again")
            failing = False
        except Exception as e:  # keep running, whatever the plug answers
            if not failing:
                log(f"Cannot read the plug: {e}")
            failing = True
        if time.monotonic() - saved >= save_every:
            saved = time.monotonic()
            try:
                store.save()
            except OSError as e:
                log(f"Cannot save the data: {e}")
        stop.wait(plug["poll_seconds"])


def main():
    parser = argparse.ArgumentParser(description="Shelly Plug Public Statistics")
    parser.add_argument("--config", default="config.yml", help="path to config.yml")
    parser.add_argument("--check", action="store_true", help="check config.yml and the plug, then exit")
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args()

    try:
        config = load_config(args.config)
    except ConfigError as e:
        sys.exit(f"Configuration error: {e}")

    if args.check:
        log("config.yml is OK")
        try:
            reading = read_plug(config["plug"]["host"], config["plug"]["password"])
        except PlugError as e:
            sys.exit(f"Cannot read the plug: {e}")
        log(f"The plug is OK: {reading.get('voltage')} V, {reading.get('apower')} W")
        return

    # A relative path is relative to config.yml, not to the current directory.
    path = os.path.join(os.path.dirname(os.path.abspath(args.config)), config["storage"]["file"])
    try:
        store = Store(path, config)
        store.save()  # shows a permission problem now instead of hours later
    except (OSError, ValueError, KeyError, TypeError) as e:
        sys.exit(f"Cannot use the data file {path}: {e!r}")
    try:
        server = create_server(config, store)
    except OSError as e:
        sys.exit(f"Cannot start on port {config['server']['port']}: {e}")

    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    threading.Thread(target=server.serve_forever, daemon=True).start()
    log(f"Shelly Plug Public Statistics {__version__} is running on port {config['server']['port']}")
    collect(config, store, stop)
    store.save()
    log("Stopped; all data is saved")


if __name__ == "__main__":
    main()
