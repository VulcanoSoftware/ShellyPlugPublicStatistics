import hashlib
import json
import shutil
import subprocess
import tempfile
import threading
import unittest
from datetime import datetime, timedelta
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.request import parse_http_list, parse_keqv_list
from zoneinfo import ZoneInfo

from shelly_stats import (DEFAULTS, PAGE_JS, ConfigError, PlugError, Store, create_server, load_config,
                          parse_config, read_firmware, read_plug)

ROOT = Path(__file__).resolve().parent.parent


def config(**sections):
    c = parse_config("plug:\n  host: 192.168.1.50\n  password: s3cret")
    for name, values in sections.items():
        c[name].update(values)
    return c


def at(*args):
    return datetime(*args, tzinfo=ZoneInfo("Europe/Brussels")).timestamp()


def reading(total):
    return {"id": 0, "voltage": 231.0, "current": 0.4, "apower": 92.0, "freq": 50.0,
            "aenergy": {"total": total}}


class StoreTest(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = str(Path(folder.name) / "data.json")

    def test_usage_across_month_restart_and_reset(self):
        s = Store(self.path, config())
        s.add(reading(50000), at(2026, 11, 30, 12))  # starting point does not count
        s.add(reading(51000), at(2026, 11, 30, 23, 59))
        s.add(reading(51500), at(2026, 12, 1, 0, 1))
        s.save()
        s = Store(self.path, config())
        s.add(reading(200), at(2026, 12, 1, 12))  # meter was reset
        self.assertEqual(s.public(at(2026, 12, 2, 1))["monthly_usage"]["months"],
                         [{"period": "2026-11", "kwh": 1.0}, {"period": "2026-12", "kwh": 0.7}])

    def test_today_is_hidden_unless_enabled(self):
        for today in (False, True):
            s = Store(self.path, config(public={"daily_usage": True, "include_today": today}))
            s.add(reading(0), at(2026, 12, 1, 10))
            s.add(reading(5000), at(2026, 12, 1, 11))
            p = s.public(at(2026, 12, 1, 11))
            month = p["monthly_usage"]
            self.assertEqual((len(month["months"]), len(p["daily_usage"]), month["this_month"]),
                             (1, 1, 5.0) if today else (0, 0, None))

    def test_only_enabled_fields_are_public(self):
        def fields(**public):
            s = Store(self.path, config(public=public))
            s.add({**reading(0), "mac": "AABBCC"})
            return set(s.public())
        base = {"status", "voltage", "frequency", "monthly_usage", "voltage_history"}
        self.assertEqual(fields(), base)
        self.assertEqual(fields(**dict.fromkeys(DEFAULTS["public"], False)), set())
        everything = dict.fromkeys(DEFAULTS["public"], True)
        self.assertEqual(fields(**everything), set(everything) - {"include_today"})
        for name in set(everything) - {"include_today"}:
            self.assertEqual(fields(**{**dict.fromkeys(everything, False), name: True}), {name})

    def test_offline_hides_old_values(self):
        s = Store(self.path, config())
        s.add(reading(0), at(2026, 12, 1, 10))
        p = s.public(at(2026, 12, 1, 11))
        self.assertEqual((p["status"], p["voltage"]), (False, None))

    def test_retention(self):
        s = Store(self.path, config(storage={"retention_days": 7}))
        s.add(reading(0), at(2026, 11, 1, 10))
        s.add(reading(10), at(2026, 12, 1, 10))
        self.assertEqual((list(s.days), len(s.series["voltage"])), (["2026-12-01"], 1))

    def test_statistics(self):
        everything = {**dict.fromkeys(DEFAULTS["public"], True), "include_today": False}
        s = Store(self.path, config(public=everything, energy={"price_per_kwh": 0.5, "co2_per_kwh": 200.0}))
        noon = [datetime(2026, 10, 31, 12) + timedelta(days=i) for i in range(41)]  # until 10 December
        total = 0
        for d in noon:  # 1 kWh a day in November, 2 kWh a day in December
            total += 0 if d == noon[0] else 1000 if d.month == 11 else 2000
            s.add(reading(total), at(*d.timetuple()[:5]))
        p = s.public(at(2026, 12, 10, 12))
        want = {"usage_today": 2.0, "usage_yesterday": 2.0, "usage_last_7_days": 14.0, "usage_last_month": 30.0,
                "usage_year": 48.0, "usage_total": 48.0, "average_day": 1.23, "month_forecast": 62.0,
                "month_comparison": 100, "cost_today": 1.0, "cost_month": 9.0, "cost_year": 24.0, "cost_total": 24.0,
                "co2_month": 3.6, "co2_year": 9.6, "measuring_since": "2026-10-31", "meter_total": 50.0,
                "highest_day": {"period": "2026-12-01", "kwh": 2.0}}
        want["power_factor"] = round(92 / (231 * 0.4), 2)
        self.assertEqual({k: p[k] for k in want}, want)
        self.assertEqual((len(p["weekday_usage"]), len(p["hourly_usage"])), (7, 2))
        self.assertEqual(p["monthly_usage"]["this_month"], 18.0)

    def test_lowest_and_highest(self):
        s = Store(self.path, config(public={"voltage_range": True, "peak_power": True}))
        for volts, watts in ((229, 5), (240, 900), (231, 7)):
            s.add({**reading(0), "voltage": volts, "apower": watts}, at(2026, 12, 1, 10))
        p = s.public(at(2026, 12, 1, 10))
        self.assertEqual((p["voltage_range"], p["peak_power"]), ({"low": 229, "high": 240}, 900))

    def test_only_shown_history_is_stored(self):
        s = Store(self.path, config(public={"power_history": True, "hourly_usage": True}))
        s.add(reading(0))
        s.save()
        self.assertEqual(set(json.loads(Path(self.path).read_text())["series"]), {"voltage", "power"})
        s = Store(self.path, config())
        s.save()
        data = json.loads(Path(self.path).read_text())
        self.assertEqual((set(data["series"]), data["hours_wh"]), ({"voltage"}, {}))

    def test_data_file_of_the_first_version(self):
        start = at(2026, 12, 1, 10)
        Path(self.path).write_text(json.dumps({"last_total_wh": 100, "days_wh": {"2026-11-30": 40, "2026-12-01": 2},
                                               "voltage": [[int(start), 460, 2]]}))
        s = Store(self.path, config(public={"usage_total": True}))
        s.add(reading(110), start + 60)
        p = s.public(at(2026, 12, 2, 9))
        self.assertEqual((p["usage_total"], p["voltage_history"][0]["v"]), (0.05, 230.3))

    def test_damaged_data_file_is_not_overwritten(self):
        Path(self.path).write_text("{broken")
        with self.assertRaises(ValueError):
            Store(self.path, config())

    def test_website(self):
        c = config(server={"address": "127.0.0.1", "port": 0})
        store = Store(self.path, c)
        store.add(reading(0))
        server = create_server(c, store)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()

        def get(path):
            h = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
            h.request("GET", path)
            r = h.getresponse()
            return r.status, r.read().decode()
        status, body = get("/api/public")
        self.assertEqual((status, json.loads(body)["data"]["voltage"]), (200, 231.0))
        self.assertNotIn("s3cret", body)
        self.assertNotIn("192.168", body)
        self.assertEqual(get("/")[0], 200)
        for path in ("/config.yml", "/../config.yml", "/data.json"):
            self.assertEqual(get(path)[0], 404)


class ConfigTest(unittest.TestCase):
    def test_mistakes_are_refused(self):
        ok = "plug:\n  host: a\n"
        parse_config(ok)
        for text in ("", "[1]", "plug: 5", "plug:\n  host: 'http://1.2.3.4'", "  host: a",
                     ok + "  hots: b", ok + "  host: b", ok + "  password: 1234", ok + "  password: 'x",
                     ok + "language: fr", ok + "timezone: Mars/Base", ok + "title: a: b",
                     ok + "private_link:\n  url: 'javascript:alert(1)'",
                     ok + "public:\n  cost_month: true", ok + "energy:\n  price_per_kwh: 0,30",
                     ok + "energy:\n  currency: euro", ok + "server:\n  port: 0", ok + "server:\n  port: true"):
            with self.subTest(text), self.assertRaises(ConfigError):
                parse_config(text)

    def test_handwritten_yaml(self):
        c = parse_config("# comment\r\ntitle: It's mine # note\r\n\r\nplug:   # section\r\n"
                         "    host: 10.0.0.2\r\n    password: 'a''b # c'  # note\r\n"
                         "private_link:\r\n    text:\r\n    enabled: false\r\n")
        self.assertEqual((c["title"], c["plug"]["host"], c["plug"]["password"], c["private_link"]["text"],
                          c["private_link"]["enabled"]), ("It's mine", "10.0.0.2", "a'b # c", "", False))

    def test_example_has_every_setting_with_its_default(self):
        c = load_config(ROOT / "config.example.yml")
        c["plug"]["host"] = ""
        self.assertEqual(c, DEFAULTS)

    @unittest.skipUnless(shutil.which("node"), "needs Node.js")
    def test_generator_output(self):
        tricky = {"title": 'Jan\'s "plug": #1 \\ é ⚡', "plug.password": "no: #{x}\\\"'", "plug.host": "10.0.0.2",
                  "public.live_power": True, "server.port": 9000, "energy.price_per_kwh": 0.31, "public.cost_month": True,
                  "energy.co2_per_kwh": 150, "language": "nl"}
        script = ("const g = require('./site/generator.js');"
                  "const v = {...g.defaults(), ...JSON.parse(process.argv[1])};"
                  "process.stdout.write(JSON.stringify(['en','nl'].map(l => g.toYaml(v, l))))")
        out = subprocess.run(["node", "-e", script, json.dumps(tricky)], cwd=ROOT, check=True,
                             capture_output=True, encoding="utf-8").stdout
        for text in json.loads(out):
            c = parse_config(text)
            for name, value in tricky.items():
                target = c
                for part in name.split("."):
                    target = target[part]
                self.assertEqual(target, value)


class PageTest(unittest.TestCase):
    def test_every_option_is_on_the_page_in_both_languages_and_in_the_demo(self):
        dutch = PAGE_JS.index("  nl: {")
        demo = (ROOT / "site" / "demo.js").read_text(encoding="utf-8")
        for name in set(DEFAULTS["public"]) - {"status", "include_today"}:
            with self.subTest(name):
                self.assertRegex(PAGE_JS[:dutch], rf"\b{name}: ")
                self.assertRegex(PAGE_JS[dutch:PAGE_JS.index("const $ =")], rf"\b{name}: ")
                self.assertRegex(PAGE_JS[PAGE_JS.index("const TILES"):], rf"\b{name}: ")
                self.assertRegex(demo, rf"\b{name}\b")


class PlugTest(unittest.TestCase):
    def test_password(self):
        def sha(text):
            return hashlib.sha256(text.encode()).hexdigest()

        answers = {
            "/rpc/PM1.GetStatus?id=0": reading(42),
            "/rpc/Shelly.GetDeviceInfo": {"ver": "2.2.1", "mac": "AABBCC"},
            "/rpc/Shelly.GetStatus": {
                "pm1:0": reading(42), "cloud": {"connected": True}, "wifi": {"ssid": "Home", "rssi": -58},
                "sys": {"mac": "AABBCC", "uptime": 99, "ram_size": 200, "ram_free": 50,
                        "available_updates": {"stable": {"version": "2.3.0"}}}},
        }

        requests = []

        class Plug(BaseHTTPRequestHandler):
            def do_GET(self):
                requests.append(self.path)
                header = self.headers.get("Authorization", "").partition(" ")[2]
                p = parse_keqv_list(parse_http_list(header))
                want = sha(":".join((sha("admin:shellyplug:s3cret"), "abc", p.get("nc", ""),
                                     p.get("cnonce", ""), "auth", sha("GET:" + self.path))))
                ok = p.get("response") == want
                self.send_response(200 if ok else 401)
                if not ok:
                    self.send_header("WWW-Authenticate", 'Digest qop="auth", realm="shellyplug", '
                                                         'nonce="abc", algorithm=SHA-256')
                self.end_headers()
                if ok:
                    self.wfile.write(json.dumps(answers[self.path]).encode())

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), Plug)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        host = f"127.0.0.1:{server.server_port}"
        self.assertEqual(read_plug(host, "s3cret"), reading(42))
        self.assertEqual(read_firmware(host, "s3cret"), "2.2.1")
        self.assertEqual(read_plug(host, "s3cret", device=True), {**reading(42), "device": {
            "uptime": 99, "wifi_signal": -58, "cloud_connected": True, "free_memory": 25,
            "update_available": "2.3.0"}})
        for wrong in ("", "wrong"):
            requests.clear()
            with self.assertRaisesRegex(PlugError, "password"):
                read_plug(host, wrong)
            # One question and at most one login attempt, so the plug does not lock the account.
            self.assertEqual(len(requests), 2 if wrong else 1)


if __name__ == "__main__":
    unittest.main()
