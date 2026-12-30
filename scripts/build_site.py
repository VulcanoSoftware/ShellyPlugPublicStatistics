#!/usr/bin/env python3
"""Builds public/: the config generator, plus a demo of the real page with made-up data.

With --preview "pull request #1" it is marked as a test version with its own program.
"""
import argparse
import html
import shutil
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root))
import shelly_stats  # noqa: E402

out = root / "public"
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--preview", metavar="NAME")
args = parser.parse_args()

shutil.rmtree(out, ignore_errors=True)
shutil.copytree(root / "site", out)
(out / "demo").mkdir()
for name, text in (("index.html", shelly_stats.PAGE_HTML), ("style.css", shelly_stats.PAGE_CSS),
                   ("app.js", shelly_stats.PAGE_JS), ("icon.svg", shelly_stats.PAGE_ICON)):
    (out / "demo" / name).write_text(text, encoding="utf-8")
(out / "demo.js").rename(out / "demo" / "demo.js")


def replace(path, old, new):
    text = path.read_text(encoding="utf-8")
    if old not in text:
        raise SystemExit(f"{old} is missing in {path}")
    path.write_text(text.replace(old, new), encoding="utf-8")


app = '<script src="app.js"></script>'
replace(out / "demo" / "index.html", app, '<script src="demo.js"></script>\n' + app)
meta = f'<meta name="preview" content="{html.escape(args.preview)}">' if args.preview else ""
replace(out / "index.html", "<!--PREVIEW-->\n", meta + "\n" if meta else "")
if args.preview:
    shutil.copy(root / "shelly_stats.py", out)
print(f"Built {out}")
