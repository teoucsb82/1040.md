#!/usr/bin/env python3
"""Download the official California forms and booklet, and check they're the exact files this skill was tested with.

  python3 setup_california.py            download anything missing
  python3 setup_california.py --folder   print where they're kept
"""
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
    """Names of files that are missing or don't match."""
    forms = json.loads((SKILL / "data" / str(year) / "california.json").read_text(encoding="utf-8"))["forms"]
    bad = {}
    for name, f in forms.items():
        path = folder(year) / f["url"].rsplit("/", 1)[-1]
        if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != f["sha256"]:
            bad[name] = (f, path)
    return bad


def fetch(url):
    if shutil.which("curl"):
        r = subprocess.run(["curl", "-sSfL", "--max-time", "120", url], capture_output=True)
        if r.returncode == 0:
            return r.stdout
    with urllib.request.urlopen(url, timeout=120) as r:
        return r.read()


def make_searchable(pdf, url):
    """Save the booklet's text next to it so search.py can use it."""
    try:
        from pypdf import PdfReader
    except ModuleNotFoundError:
        print("Install pypdf to make the booklet searchable: python3 -m pip install pypdf 'reportlab<5'")
        return
    pages = [f"\n[[page {i}]]\n{p.extract_text()}\n" for i, p in enumerate(PdfReader(str(pdf)).pages, 1)]
    pdf.with_suffix(".md").write_text(f"# California Form 540 booklet ({pdf.name[:4]})\n\nSource: {url}\n" + "".join(pages), encoding="utf-8")


def main(year=2025):
    folder(year).mkdir(parents=True, exist_ok=True)
    failed = False
    for name, (f, path) in ready(year).items():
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
        if name == "540-booklet":
            make_searchable(path, f["url"])
    if not failed:
        print(f"California files are ready in {folder(year)}")
    return 1 if failed else 0


if __name__ == "__main__":
    if "--folder" in sys.argv:
        print(folder(2025))
    else:
        sys.exit(main())
