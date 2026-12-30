# Shelly Plug Public Statistics

*[Nederlands](README.nl.md)*

A tiny public web page for your **Shelly Plug PM Gen3**. Visitors see what you choose to share, such as
usage per month and mains voltage. Everything private stays on [control.shelly.cloud](https://control.shelly.cloud).

**[Create your config.yml and follow the setup steps](https://vulcanosoftware.github.io/ShellyPlugPublicStatistics/)** ·
**[See a demo](https://vulcanosoftware.github.io/ShellyPlugPublicStatistics/demo/)**

- **Light:** one file of about 400 kB and about 25 MB of memory. It needs Python 3.9 or newer and nothing else.
- **One settings file:** everything is in `config.yml`.
- **Private by default:** options that can show whether you are home are off. A field that is off never leaves the server.
- **English and Dutch**, for you and for your visitors.

## Quick start

1. Create `config.yml` with the [config generator](https://vulcanosoftware.github.io/ShellyPlugPublicStatistics/).
2. Download [shelly-stats.pyz](https://github.com/VulcanoSoftware/ShellyPlugPublicStatistics/releases/latest/download/shelly-stats.pyz) to the same folder.
3. Check your settings, then start:

```bash
python3 shelly-stats.pyz --check
python3 shelly-stats.pyz
```

The generator also explains how to start it automatically and how to put it online safely.
Never open the plug itself to the internet.

## What is stored?

The program creates `data.json` next to `config.yml`. It contains:

| Data | Kept for |
|---|---|
| Usage per day | forever, or `storage.retention_days` |
| Average voltage per 10 minutes | `history.voltage_hours`, 24 hours by default |
| Last meter reading | only the newest |

Live power, current and frequency are never written to disk. Visitors are not logged and there are no cookies.
The language that a visitor picks is remembered in their own browser.

The month total is updated once a day by default. Someone who writes it down every day can still work out the usage per day.

## Development

```bash
pip install -r requirements.txt
python3 -m unittest                 # tests; Node.js is needed for the generator test
python3 -m shelly_stats --config config.yml
python3 scripts/build.py            # dist/shelly-stats.pyz
python3 scripts/build_site.py       # public/: generator and demo
```

| Folder | Contents |
|---|---|
| `shelly_stats/` | the program, with the public page in `web/` |
| `site/` | the config generator |
| `scripts/` | building and publishing |

- **Pull requests:** every commit gets a preview of the generator, the demo and the program. The links appear in a comment.
- **Releases:** change `__version__` in `shelly_stats/__init__.py`. After the merge to `main`, the release is made automatically.

This is an independent project, not made by or connected to Shelly.
