"""Reads and checks config.yml."""
import copy
import re
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import yaml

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
            return parse_config(f)
    except (OSError, UnicodeDecodeError) as e:
        raise ConfigError(f"cannot read {path}: {e}") from e


def parse_config(source):
    try:
        given = yaml.safe_load(source)
    except yaml.YAMLError as e:
        raise ConfigError(f"this is not valid YAML: {e}") from e
    errors = []
    config = copy.deepcopy(DEFAULTS)
    _merge(config, {} if given is None else given, "", errors)
    if not errors:
        _validate(config, errors)
    if errors:
        raise ConfigError("\n  - ".join(["please fix config.yml:", *errors]))
    return config


def _merge(target, given, prefix, errors):
    if not isinstance(given, dict):
        errors.append(f"{prefix.rstrip('.') or 'the file'} must contain settings like 'name: value'")
        return
    for key, value in given.items():
        name = f"{prefix}{key}"
        if key not in target:
            errors.append(f"{name} is not a known setting")
        elif isinstance(target[key], dict):
            _merge(target[key], value, f"{name}.", errors)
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
        errors.append("timezone is unknown; use a name such as Europe/Brussels")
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
