"""The public website. It serves a fixed list of files and one JSON address."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files

FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/icon.svg": ("icon.svg", "image/svg+xml"),
}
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
    web = files("shelly_stats") / "web"
    pages = {path: ((web / name).read_bytes(), kind) for path, (name, kind) in FILES.items()}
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
