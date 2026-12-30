"""Keeps the measurements and decides what is public."""
import json
import os
import threading
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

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
