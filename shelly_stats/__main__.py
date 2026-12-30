import argparse
import os
import signal
import sys
import threading
import time

from . import __version__
from .config import ConfigError, load_config
from .plug import PlugError, read_plug
from .server import create_server
from .store import Store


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
    parser = argparse.ArgumentParser(prog="shelly-stats", description="Shelly Plug Public Statistics")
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
