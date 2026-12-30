#!/usr/bin/env python3
"""Builds dist/shelly-stats.pyz: the whole program in one file, needs only Python 3.9+."""
import shutil
import subprocess
import sys
import tempfile
import zipapp
from pathlib import Path

root = Path(__file__).resolve().parent.parent
target = root / "dist" / "shelly-stats.pyz"
target.parent.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
                    "--root-user-action=ignore", "--no-compile", "--target", tmp,
                    "-r", root / "requirements.txt"], check=True)
    # Compiled speed-ups only work on one system; PyYAML also works without them.
    for pattern in ("_yaml", "**/*.so", "**/*.pyd", "bin"):
        for p in list(tmp.glob(pattern)):
            shutil.rmtree(p) if p.is_dir() else p.unlink()
    shutil.copytree(root / "shelly_stats", tmp / "shelly_stats",
                    ignore=shutil.ignore_patterns("__pycache__"))
    (tmp / "__main__.py").write_text("from shelly_stats.__main__ import main\n\nmain()\n")
    zipapp.create_archive(tmp, target, interpreter="/usr/bin/env python3", compressed=True)
print(f"{target} ({target.stat().st_size // 1024} kB)")
