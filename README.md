# Shelly Plug Public Statistics

*[Nederlands](README.nl.md)*

A tiny public web page for your **Shelly Plug PM Gen3**. Visitors see what you choose to share, such as
usage per month and mains voltage. Everything private stays on [control.shelly.cloud](https://control.shelly.cloud).

**[Create your config.yml and follow the setup steps](https://vulcanosoftware.github.io/ShellyPlugPublicStatistics/)** ·
**[See a demo](https://vulcanosoftware.github.io/ShellyPlugPublicStatistics/demo/)**

- **Light:** one Python file and about 23 MB of memory. It needs Python 3.9 or newer. Only Windows also needs `tzdata`.
- **One settings file:** everything is in `config.yml`.
- **Private by default:** options that can show whether you are home are off. A field that is off never leaves the server.
- **English and Dutch**, for you and for your visitors.

## Quick start

1. Create `config.yml` with the [config generator](https://vulcanosoftware.github.io/ShellyPlugPublicStatistics/).
2. Download [shelly_stats.py](https://vulcanosoftware.github.io/ShellyPlugPublicStatistics/shelly_stats.py) to the same folder.
3. Check your settings, then start:

```bash
python3 shelly_stats.py --check
python3 shelly_stats.py
```

The generator also explains how to start it automatically and how to put it online safely.
Never open the plug itself to the internet.

## What can you show?

You choose every item yourself. Options marked with ⚠️ can reveal something about your home or your security. They are off by default.

| Group | Options |
|---|---|
| Now | online/offline, mains voltage, mains frequency, lowest and highest voltage, last measurement, power ⚠️, current ⚠️, apparent power ⚠️, power factor ⚠️, highest power ⚠️ |
| Usage | this month, last 7 days, last month, this year, total, average per day, forecast for this month, comparison with last month, today ⚠️, yesterday ⚠️, highest day ⚠️ |
| Costs and CO₂ | costs per month, year and in total, CO₂ per month and year, costs today ⚠️ |
| Charts | usage per month and year, mains voltage, mains frequency, usage per day ⚠️, hour ⚠️ and weekday ⚠️, power ⚠️, current ⚠️ |
| The plug | time since restart, Wi-Fi signal, Shelly Cloud connection, free memory, start of measuring, meter reading ⚠️, firmware ⚠️, firmware update ⚠️ |

An update never makes more public by itself: new options stay off until you switch them on.

## What is stored?

The program creates `data.json` next to `config.yml`. It contains:

| Data | Kept for |
|---|---|
| Usage per day | forever, or `storage.retention_days` |
| Usage per hour, only if you show it | `history.hours`, 48 hours by default |
| Average, lowest and highest value per 10 minutes, for the charts that you show | `history.voltage_hours`, 24 hours by default |
| Last meter reading, total usage and first day | only the newest |

History that you do not show is not stored either. By default, that includes power and current. Visitors are not logged and there are no cookies.
The language that a visitor picks is remembered in their own browser.

The month total is updated once a day by default. Someone who writes it down every day can still work out the usage per day.

## Development

```bash
python3 -m unittest                 # tests; Node.js is needed for the generator test
python3 shelly_stats.py --config config.yml
python3 scripts/build_site.py       # public/: generator and demo
```

| Path | Contents |
|---|---|
| `shelly_stats.py` | the whole program, including the public page |
| `site/` | the config generator |
| `scripts/` | building and publishing |

- **Pull requests:** every commit gets a preview of the generator, the demo and the program. The links appear in a comment.
- **Publishing:** everything on `main` goes live automatically, including the download of `shelly_stats.py`.

This is an independent project, not made by or connected to Shelly.
