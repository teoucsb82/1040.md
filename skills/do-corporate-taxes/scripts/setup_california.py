#!/usr/bin/env python3
"""Download California's official Form 100 and form FTB 3805Q, and check they're the exact files this skill was tested with."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent


def folder(year):
    base = os.environ.get("TAX_SKILL_CACHE") or Path.home() / ".cache" / "1040md"
    return Path(base) / str(year) / "california"


def ready(year):
    """Forms that are missing or don't match. Empty means ready."""
    forms = json.loads((SKILL / "data" / str(year) / "california.json").read_text(encoding="utf-8"))["forms"]
    out = []
    for f in forms.values():
        path = folder(year) / f["url"].rsplit("/", 1)[-1]
        if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != f["sha256"]:
            out.append((f, path))
    return out


def fetch(url):
    if shutil.which("curl"):
        r = subprocess.run(["curl", "-sSfL", "--max-time", "120", url], capture_output=True)
        if r.returncode == 0:
            return r.stdout
    with urllib.request.urlopen(url, timeout=120) as r:
        return r.read()


def main(year=2025):
    folder(year).mkdir(parents=True, exist_ok=True)
    failed = False
    for f, path in ready(year):
        try:
            data = fetch(f["url"])
        except Exception as e:
            print(f"Couldn't download {f['url']} ({e}).\nOpen that link in a browser and save the file as {path}")
            failed = True
            continue
        if hashlib.sha256(data).hexdigest() != f["sha256"]:
            print(f"{f['url']} has changed since this skill was tested, so it wasn't used. Update the skill, or report it on GitHub.")
            failed = True
            continue
        path.write_bytes(data)
        print(f"Saved {path}")
    if not failed:
        print(f"California forms are ready in {folder(year)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
