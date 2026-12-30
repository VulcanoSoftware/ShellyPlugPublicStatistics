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
from datetime import date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, available_timezones


# ---------- config.yml ----------

# Settings that are left out of config.yml keep these values.
DEFAULTS = {
    "title": "Power usage",
    "language": "en",
    "language_switch": True,
    "timezone": "Europe/Brussels",
    "plug": {"host": "", "password": "", "poll_seconds": 10},
    "server": {"address": "0.0.0.0", "port": 8080},
    # Everything that visitors can see. New options are off, so an update never publishes more.
    "public": {
        "status": True,
        "voltage": True,
        "frequency": True,
        "live_power": False,
        "live_current": False,
        "apparent_power": False,
        "power_factor": False,
        "voltage_range": False,
        "peak_power": False,
        "last_reading": False,
        "monthly_usage": True,
        "usage_today": False,
        "usage_yesterday": False,
        "usage_last_7_days": False,
        "usage_last_month": False,
        "usage_year": False,
        "usage_total": False,
        "average_day": False,
        "highest_day": False,
        "month_forecast": False,
        "month_comparison": False,
        "include_today": False,
        "cost_today": False,
        "cost_month": False,
        "cost_year": False,
        "cost_total": False,
        "co2_month": False,
        "co2_year": False,
        "voltage_history": True,
        "frequency_history": False,
        "power_history": False,
        "current_history": False,
        "hourly_usage": False,
        "daily_usage": False,
        "weekday_usage": False,
        "yearly_usage": False,
        "uptime": False,
        "wifi_signal": False,
        "cloud_connected": False,
        "free_memory": False,
        "measuring_since": False,
        "meter_total": False,
        "firmware": False,
        "update_available": False,
    },
    "energy": {"price_per_kwh": 0.0, "currency": "EUR", "co2_per_kwh": 0.0},
    "private_link": {"enabled": True, "url": "https://control.shelly.cloud", "text": ""},
    "appearance": {"theme": "auto", "accent_color": "#257de0"},
    "history": {"months": 12, "days": 30, "hours": 48, "voltage_hours": 24},
    "storage": {"file": "data.json", "save_minutes": 5, "retention_days": 0},
}

RANGES = {
    ("plug", "poll_seconds"): (2, 3600),
    ("server", "port"): (1, 65535),
    ("history", "months"): (1, 120),
    ("history", "days"): (1, 366),
    ("history", "hours"): (1, 168),
    ("history", "voltage_hours"): (1, 168),
    ("energy", "price_per_kwh"): (0, 1000000),
    ("energy", "co2_per_kwh"): (0, 5000),
    ("storage", "save_minutes"): (1, 1440),
    ("storage", "retention_days"): (0, 36500),
}

TYPE_NAMES = {str: "text (put it in quotes)", bool: "true or false", int: "a whole number",
              float: "a number such as 0.30"}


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
        m = re.fullmatch(r"( *)([A-Za-z0-9_]+):(?: +(.*))?", line)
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
        if re.fullmatch(r"-?[0-9]+\.[0-9]+", text):
            return float(text)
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
        elif type(value) is int and isinstance(target[key], float):
            target[key] = float(value)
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
    if not re.fullmatch(r"[A-Z]{3}", c["energy"]["currency"]):
        errors.append("energy.currency must be a code such as EUR, USD or GBP")
    for prefix, setting in (("cost_", "price_per_kwh"), ("co2_", "co2_per_kwh")):
        if not c["energy"][setting] and any(on and k.startswith(prefix) for k, on in c["public"].items()):
            errors.append(f"energy.{setting} is needed, because a {prefix}... option is on")
    if not c["storage"]["file"].strip():
        errors.append("storage.file cannot be empty")
    for (section, key), (low, high) in RANGES.items():
        if not low <= c[section][key] <= high:
            errors.append(f"{section}.{key} must be between {low} and {high}")


# ---------- Reading the plug ----------

PM1_PATH = "/rpc/PM1.GetStatus?id=0"
STATUS_PATH = "/rpc/Shelly.GetStatus"
INFO_PATH = "/rpc/Shelly.GetDeviceInfo"
DEVICE_FIELDS = ("uptime", "wifi_signal", "cloud_connected", "free_memory", "update_available")


class PlugError(Exception):
    pass


def read_plug(host, password, device=False):
    """Returns the power meter status. With device=True also the state of the plug itself."""
    if not device:
        return _call(host, password, PM1_PATH)
    status = _call(host, password, STATUS_PATH)
    if not isinstance(status.get("pm1:0"), dict):
        raise PlugError(NO_METER)
    system, wifi, cloud = (status.get(k) or {} for k in ("sys", "wifi", "cloud"))
    free, size = system.get("ram_free"), system.get("ram_size")
    stable = (system.get("available_updates") or {}).get("stable") or {}
    # Only these values are kept. The rest, such as the Wi-Fi name, is dropped here.
    return {**status["pm1:0"], "device": {
        "uptime": system.get("uptime"),
        "wifi_signal": wifi.get("rssi"),
        "cloud_connected": cloud.get("connected"),
        "free_memory": round(100 * free / size) if free and size else None,
        "update_available": stable.get("version", ""),
    }}


def read_firmware(host, password):
    return _call(host, password, INFO_PATH).get("ver")


NO_METER = "this device has no PM1 power meter; is it a Shelly Plug PM Gen3?"


def _call(host, password, path):
    status, challenge, body = _get(host, path)
    if status == 401:
        if not password:
            raise PlugError("the plug asks for a password; set plug.password in config.yml")
        status, _, body = _get(host, path, _digest(challenge, password, path))
        if status == 401:
            raise PlugError("the plug refused the password")
    if status == 404:
        raise PlugError(NO_METER)
    if status != 200:
        raise PlugError(f"the plug answered with HTTP {status}")
    try:
        answer = json.loads(body)
    except ValueError as e:
        raise PlugError("unexpected answer from the plug") from e
    if not isinstance(answer, dict):
        raise PlugError("unexpected answer from the plug")
    return answer


def _get(host, path, authorization=None):
    connection = http.client.HTTPConnection(host, timeout=5)
    try:
        headers = {"Authorization": authorization} if authorization else {}
        connection.request("GET", path, headers=headers)
        r = connection.getresponse()
        return r.status, r.getheader("WWW-Authenticate", ""), r.read(65536)
    except (OSError, http.client.HTTPException) as e:
        raise PlugError(f"no connection to {host}: {e}") from e
    finally:
        connection.close()


def _digest(challenge, password, path):
    """Answers the SHA-256 challenge that Gen2+ devices use (RFC 7616).

    The plug only accepts SHA-256 here, so a slower password hash is not possible.
    The hash is only sent to the plug as proof of the password. It is never stored.
    """
    realm = re.search(r'realm="([^"]*)"', challenge)
    nonce = re.search(r'\bnonce="?([^",\s]+)', challenge)
    if not realm or not nonce:
        raise PlugError("the plug sent an unknown login challenge")
    realm, nonce, cnonce = realm[1], nonce[1], secrets.token_hex(16)

    def sha(text):
        return hashlib.sha256(text.encode()).hexdigest()

    response = sha(":".join((sha(f"admin:{realm}:{password}"), nonce, "00000001", cnonce,
                             "auth", sha(f"GET:{path}"))))
    return (f'Digest username="admin", realm="{realm}", nonce="{nonce}", uri="{path}", '
            f'algorithm=SHA-256, qop=auth, nc=00000001, cnonce="{cnonce}", response="{response}"')


# ---------- Measurements, and what is public ----------

BUCKET = 600  # the line charts use averages per 10 minutes

# Charts and values that need history: (name in the data file, field of the plug, options)
SERIES = (
    ("voltage", "voltage", ("voltage_history", "voltage_range")),
    ("frequency", "freq", ("frequency_history",)),
    ("power", "apower", ("power_history", "peak_power")),
    ("current", "current", ("current_history",)),
)


class Store:
    def __init__(self, path, config):
        self.path = path
        self.config = config
        self.show = config["public"]
        self.tz = ZoneInfo(config["timezone"])
        self.lock = threading.Lock()
        self.live = {}  # the latest reading, kept in memory only
        self.live_at = 0
        self.firmware = None
        data = {}
        # A damaged file raises an error here. Starting empty would overwrite the history.
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        self.last_total = data.get("last_total_wh")  # latest meter reading in Wh
        self.days = data.get("days_wh", {})  # "2026-12-31": Wh
        # These two also cover days that were removed by retention_days.
        self.total = data.get("total_wh", sum(self.days.values()))
        self.since = data.get("since", min(self.days, default=None))
        self.hours = data.get("hours_wh", {})  # "start of the hour": Wh
        # name: [start of the 10 minutes, sum, number of readings, lowest, highest]
        self.series = data.get("series", {})
        if "voltage" in data:  # file of an older version
            self.series["voltage"] = [[t, v, n, v / n, v / n] for t, v, n in data["voltage"]]
        # Only what is shown is stored, so switching an option off also deletes its history.
        wanted = [name for name, _, options in SERIES if any(self.show[o] for o in options)]
        self.series = {name: self.series.get(name, []) for name in wanted}
        if not self.show["hourly_usage"]:
            self.hours = {}

    def _date(self, now):
        return datetime.fromtimestamp(now, self.tz).date()

    def add(self, reading, now=None):
        """Processes one reading. Usage is the difference with the previous meter reading."""
        now = time.time() if now is None else now
        total = (reading.get("aenergy") or {}).get("total")
        with self.lock:
            self.live, self.live_at = reading, now
            if total is not None:
                if self.last_total is None:
                    used = 0  # the first reading is only the starting point
                elif total < self.last_total:
                    used = total  # the meter was reset
                else:
                    used = total - self.last_total
                self.last_total = total
                self.total += used
                day = self._date(now).isoformat()
                self.since = self.since or day
                self.days[day] = self.days.get(day, 0) + used
                if self.show["hourly_usage"]:
                    hour = str(int(now // 3600 * 3600))
                    self.hours[hour] = self.hours.get(hour, 0) + used
            for name, field, _ in SERIES:
                if name in self.series and reading.get(field) is not None:
                    self._add_point(self.series[name], reading[field], now)
            self._clean(now)

    @staticmethod
    def _add_point(points, value, now):
        start = int(now // BUCKET * BUCKET)
        if not points or points[-1][0] < start:
            points.append([start, value, 1, value, value])
            return
        p = points[-1]
        p[1:] = [p[1] + value, p[2] + 1, min(p[3], value), max(p[4], value)]

    def _clean(self, now):
        history = self.config["history"]
        for points in self.series.values():
            while points and points[0][0] < now - history["voltage_hours"] * 3600:
                points.pop(0)
        self.hours = {h: wh for h, wh in self.hours.items() if int(h) > now - history["hours"] * 3600}
        keep = self.config["storage"]["retention_days"]
        if keep:
            limit = (self._date(now) - timedelta(days=keep)).isoformat()
            self.days = {d: wh for d, wh in self.days.items() if d >= limit}

    def save(self):
        """Replaces the file in one step, so a power cut cannot leave half a file."""
        with self.lock:
            text = json.dumps({"last_total_wh": self.last_total, "total_wh": self.total,
                               "since": self.since, "days_wh": self.days, "hours_wh": self.hours,
                               "series": self.series}, separators=(",", ":"))
        temporary = self.path + ".tmp"
        with open(temporary, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temporary, self.path)

    def public(self, now=None):
        """ALL measured data that visitors can get.

        The last line only lets through what is switched on in config.yml.
        """
        now = time.time() if now is None else now
        with self.lock:
            values = {**self._live_values(now), **self._usage_values(now), **self._history_values()}
        return {name: values[name] for name, on in self.show.items() if on and name in values}

    def _live_values(self, now):
        online = now - self.live_at < max(60, 3 * self.config["plug"]["poll_seconds"])
        live = self.live if online else {}
        volts, amps, watts = (live.get(k) for k in ("voltage", "current", "apower"))
        apparent = None if volts is None or amps is None else volts * amps
        total = (live.get("aenergy") or {}).get("total")
        return {
            "status": online,
            "voltage": volts,
            "frequency": live.get("freq"),
            "live_power": watts,
            "live_current": amps,
            "apparent_power": _round(apparent, 1),
            # Without a real load the measured values are too small for a useful ratio.
            "power_factor": round(min(1, abs(watts) / apparent), 2) if watts and apparent and apparent > 1 else None,
            "last_reading": int(self.live_at) or None,
            "meter_total": _kwh(total),
            "measuring_since": self.since,
            "firmware": self.firmware if online else None,
            **dict.fromkeys(DEVICE_FIELDS), **live.get("device", {}),
        }

    def _usage_values(self, now):
        today = self._date(now)
        key = today.isoformat()
        # Without today, live usage cannot be worked out from the totals.
        hidden = 0 if self.show["include_today"] else self.days.get(key, 0)
        days = {d: wh for d, wh in self.days.items() if d < key or (self.show["include_today"] and d == key)}
        months, years = {}, {}
        for d, wh in days.items():
            months[d[:7]] = months.get(d[:7], 0) + wh
            years[d[:4]] = years.get(d[:4], 0) + wh
        month, year = months.get(key[:7]), years.get(key[:4])
        total = self.total - hidden if days else None
        first = today.replace(day=1)
        last_month = (first - timedelta(days=1)).replace(day=1)
        yesterday = today - timedelta(days=1)

        def average(start):
            """Average per full day. The first day of measuring is not a full day."""
            if not self.since:
                return None
            start = max(start, date.fromisoformat(self.since) + timedelta(days=1))
            count = (today - start).days
            begin = start.isoformat()
            return sum(wh for d, wh in days.items() if begin <= d < key) / count if count > 0 else None

        per_day = average(date.fromisoformat(min(self.days))) if self.days else None
        this_month_per_day = average(first)
        month_length = ((first + timedelta(days=32)).replace(day=1) - first).days

        # The same days of last month, if they were all measured.
        comparison = None
        if self.since and self.since < last_month.isoformat() and yesterday >= first \
                and min(self.days) <= last_month.isoformat():
            begin = last_month.isoformat()
            end = f"{begin[:7]}-{yesterday.day:02}"
            before = sum(wh for d, wh in self.days.items() if begin <= d <= end)
            so_far = sum(wh for d, wh in self.days.items() if first.isoformat() <= d < key)
            comparison = round(100 * (so_far - before) / before) if before else None

        weekdays = [[] for _ in range(7)]
        for back in range(1, 85):  # the last 12 weeks
            d = today - timedelta(days=back)
            if self.since and d.isoformat() > self.since and d.isoformat() >= min(self.days, default=key):
                weekdays[d.weekday()].append(self.days.get(d.isoformat(), 0))

        week_ago = (today - timedelta(days=7)).isoformat()
        week = [wh for d, wh in self.days.items() if week_ago <= d < key]
        best = max((d for d in self.days if d < key), key=self.days.get, default=None)
        history, energy = self.config["history"], self.config["energy"]

        def cost(wh):
            return None if wh is None else round(wh / 1000 * energy["price_per_kwh"], 2)

        def co2(wh):
            return None if wh is None else round(wh / 1e6 * energy["co2_per_kwh"], 2)

        return {
            "monthly_usage": {"this_month": _kwh(month), "months": _newest(months, history["months"])},
            "usage_today": _kwh(self.days.get(key)),
            "usage_yesterday": _kwh(self.days.get(yesterday.isoformat())),
            "usage_last_7_days": _kwh(sum(week)) if week else None,
            "usage_last_month": _kwh(months.get(last_month.isoformat()[:7])),
            "usage_year": _kwh(year),
            "usage_total": _kwh(total),
            "average_day": _kwh(per_day),
            "highest_day": {"period": best, "kwh": _kwh(self.days[best])} if best else None,
            "month_forecast": None if this_month_per_day is None else _kwh(this_month_per_day * month_length),
            "month_comparison": comparison,
            "cost_today": cost(self.days.get(key)),
            "cost_month": cost(month),
            "cost_year": cost(year),
            "cost_total": cost(total),
            "co2_month": co2(month),
            "co2_year": co2(year),
            "hourly_usage": [{"period": int(h), "kwh": round(wh / 1000, 3)} for h, wh in sorted(self.hours.items())],
            "daily_usage": _newest(days, history["days"]),
            "weekday_usage": [{"period": i, "kwh": _kwh(sum(w) / len(w))} for i, w in enumerate(weekdays) if w],
            "yearly_usage": _newest(years, 20),
        }

    def _history_values(self):
        def points(name, digits):
            return [{"ts": p[0], "v": round(p[1] / p[2], digits)} for p in self.series.get(name, [])]
        volts, power = self.series.get("voltage"), self.series.get("power")
        return {
            "voltage_history": points("voltage", 1),
            "frequency_history": points("frequency", 3),
            "power_history": points("power", 1),
            "current_history": points("current", 3),
            "voltage_range": {"low": round(min(p[3] for p in volts), 1),
                              "high": round(max(p[4] for p in volts), 1)} if volts else None,
            "peak_power": round(max(p[4] for p in power), 1) if power else None,
        }


def _round(value, digits):
    return None if value is None else round(value, digits)


def _kwh(wh):
    return None if wh is None else round(wh / 1000, 2)


def _newest(usage, count):
    return [{"period": p, "kwh": _kwh(wh)} for p, wh in sorted(usage.items())[-count:]]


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
  <div id="tiles"></div>
  <div id="charts"></div>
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
.tile small { display: block; }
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
.group { font-size: .95rem; color: var(--muted); margin: 1.25rem 0 .5rem; }
.tile h2 { color: var(--muted); font-weight: 500; }
.tile p { margin: .1rem 0 0; }
.tile b { font-size: 1.7rem; font-weight: 600; line-height: 1.4; }
.tile b.long { font-size: 1.2rem; line-height: 1.98; }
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
        "hours": c["history"]["hours"],
        "voltage_hours": c["history"]["voltage_hours"],
        "currency": c["energy"]["currency"],
        "show": show,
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
    show = config["public"]
    device = any(show[name] for name in DEVICE_FIELDS)
    failing, saved, firmware_at = False, time.monotonic(), None
    while not stop.is_set():
        try:
            store.add(read_plug(plug["host"], plug["password"], device))
            # The version rarely changes, so once an hour is enough.
            if show["firmware"] and (firmware_at is None or time.monotonic() - firmware_at > 3600):
                store.firmware = read_firmware(plug["host"], plug["password"])
                firmware_at = time.monotonic()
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
    log(f"Shelly Plug Public Statistics is running on port {config['server']['port']}")
    collect(config, store, stop)
    store.save()
    log("Stopped; all data is saved")


if __name__ == "__main__":
    main()
