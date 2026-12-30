import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import threading
import unittest
from datetime import datetime
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from zoneinfo import ZoneInfo

from shelly_stats import (DEFAULTS, ConfigError, PlugError, Store, create_server, load_config,
                          parse_config, read_plug)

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
        self.assertEqual(s.public(at(2026, 12, 2, 1))["months"],
                         [{"period": "2026-11", "kwh": 1.0}, {"period": "2026-12", "kwh": 0.7}])

    def test_today_is_hidden_unless_enabled(self):
        for today in (False, True):
            s = Store(self.path, config(public={"daily_usage": True, "include_today": today}))
            s.add(reading(0), at(2026, 12, 1, 10))
            s.add(reading(5000), at(2026, 12, 1, 11))
            p = s.public(at(2026, 12, 1, 11))
            self.assertEqual((len(p["months"]), len(p["days"]), p["month_kwh"]),
                             (1, 1, 5.0) if today else (0, 0, None))

    def test_only_enabled_fields_are_public(self):
        def fields(**public):
            s = Store(self.path, config(public=public))
            s.add({**reading(0), "mac": "AABBCC"})
            return set(s.public())
        base = {"online", "voltage", "frequency", "months", "month_kwh", "voltage_history"}
        self.assertEqual(fields(), base)
        self.assertEqual(fields(**dict.fromkeys(DEFAULTS["public"], False)), set())
        self.assertEqual(fields(live_power=True, live_current=True, daily_usage=True),
                         base | {"power", "current", "days"})

    def test_offline_hides_old_values(self):
        s = Store(self.path, config())
        s.add(reading(0), at(2026, 12, 1, 10))
        p = s.public(at(2026, 12, 1, 11))
        self.assertEqual((p["online"], p["voltage"]), (False, None))

    def test_retention(self):
        s = Store(self.path, config(storage={"retention_days": 7}))
        s.add(reading(0), at(2026, 11, 1, 10))
        s.add(reading(10), at(2026, 12, 1, 10))
        self.assertEqual((list(s.days), len(s.voltage)), (["2026-12-01"], 1))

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
                     ok + "server:\n  port: 0", ok + "server:\n  port: true"):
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
                  "public.live_power": True, "server.port": 9000, "language": "nl"}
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


class PlugTest(unittest.TestCase):
    def test_password(self):
        def sha(text):
            return hashlib.sha256(text.encode()).hexdigest()

        class Plug(BaseHTTPRequestHandler):
            def do_GET(self):
                p = dict(re.findall(r'(\w+)="?([^",]+)"?', self.headers.get("Authorization", "")))
                want = sha(":".join((sha("admin:shellyplug:s3cret"), "abc", p.get("nc", ""),
                                     p.get("cnonce", ""), "auth", sha("GET:" + self.path))))
                ok = p.get("response") == want
                self.send_response(200 if ok else 401)
                if not ok:
                    self.send_header("WWW-Authenticate", 'Digest qop="auth", realm="shellyplug", '
                                                         'nonce="abc", algorithm=SHA-256')
                self.end_headers()
                if ok:
                    self.wfile.write(json.dumps(reading(42)).encode())

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), Plug)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        host = f"127.0.0.1:{server.server_port}"
        self.assertEqual(read_plug(host, "s3cret"), reading(42))
        for wrong in ("", "wrong"):
            with self.assertRaises(PlugError):
                read_plug(host, wrong)


if __name__ == "__main__":
    unittest.main()
