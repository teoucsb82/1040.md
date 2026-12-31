#!/usr/bin/env python3
"""Download a state's official blank forms, and check they're the exact files this skill was tested with.

  python3 setup_state.py CA              download anything missing (more than one state is fine: CA IL)
  python3 setup_state.py --folder IL     print where they're kept
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from states import STATES  # noqa: E402
from states.base import file_name  # noqa: E402

SKILL = Path(__file__).resolve().parent.parent
KEYS = {code: s.KEY for code, s in STATES.items()}
YEAR = 2025


def folder(year, key):
    """key is the state's name in lower case, such as new_york."""
    base = os.environ.get("TAX_SKILL_CACHE") or Path.home() / ".cache" / "1040md"
    return Path(base) / str(year) / key


def ready(year, code):
    """Names of files that are missing or don't match."""
    forms = json.loads((SKILL / "data" / str(year) / f"{KEYS[code]}.json").read_text(encoding="utf-8"))["forms"]
    bad = {}
    for name, f in forms.items():
        path = folder(year, KEYS[code]) / file_name(f)
        if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != f["sha256"]:
            bad[name] = (f, path)
    return bad


def fetch(url):
    if shutil.which("curl"):
        for name in (["-A", "Mozilla/5.0"], []):       # some states only take curl under its own name
            r = subprocess.run(["curl", "-sSfL", *name, "--max-time", "120", url], capture_output=True)
            if r.returncode == 0:
                return r.stdout
    with urllib.request.urlopen(url, timeout=120) as r:
        return r.read()


def make_searchable(pdf, title, url):
    """Save the instructions as text next to the PDF so search.py can use them."""
    try:
        from pypdf import PdfReader
        from pypdf.errors import DependencyError
    except ModuleNotFoundError:
        print("Install pypdf to make the instructions searchable: python3 -m pip install pypdf 'reportlab<5'")
        return
    try:
        texts = [p.extract_text() for p in PdfReader(str(pdf)).pages]
    except DependencyError:             # encrypted, though anyone may open it and copy its text
        if not shutil.which("pdftotext"):
            print(f"The instructions are encrypted, so they aren't searchable here. Read {pdf}, or install pdftotext (part of poppler) and run this again.")
            return
        out = subprocess.run(["pdftotext", str(pdf), "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace")
        texts = out.rstrip("\f").split("\f")
    pages = [f"\n[[page {i}]]\n{t}\n" for i, t in enumerate(texts, 1)]
    pdf.with_suffix(".md").write_text(f"# {title}\n\nSource: {url}\n" + "".join(pages), encoding="utf-8")


def download(code, year=YEAR):
    where = folder(year, KEYS[code])
    where.mkdir(parents=True, exist_ok=True)
    failed = False
    for f, path in ready(year, code).values():
        try:
            data = fetch(f["url"])
        except Exception as e:
            if path.exists():
                print(f"{path} isn't the file this skill was tested with. Either it's a different file, or the state has changed it.")
            print(f"Couldn't download {f['url']} ({e}).\nOpen that link in a browser and save the file as {path}\nThen run this again to check it.")
            failed = True
            continue
        if hashlib.sha256(data).hexdigest() != f["sha256"]:
            print(f"{f['url']} has changed since this skill was tested, so it wasn't used. Update the skill, or report it on GitHub.")
            failed = True
            continue
        path.write_bytes(data)
        print(f"Saved {path}")
    forms, bad = json.loads((SKILL / "data" / str(year) / f"{KEYS[code]}.json").read_text(encoding="utf-8"))["forms"], ready(year, code)
    for name, f in forms.items():                   # here, so files saved by hand get it too
        path = where / file_name(f)
        if f.get("searchable") and name not in bad and not path.with_suffix(".md").exists():
            make_searchable(path, f["searchable"], f["url"])
    if not failed:
        print(f"{code} files are ready in {where}")
    return 1 if failed else 0


def main():
    codes = [a.upper() for a in sys.argv[1:] if a != "--folder"]
    bad = [c for c in codes if c not in KEYS]
    if bad or not codes:
        print(f"Name the state, such as: python3 setup_state.py CA. This skill has {', '.join(sorted(KEYS))}.")
        return 2
    if "--folder" in sys.argv:
        for c in codes:
            print(folder(YEAR, KEYS[c]))
        return 0
    return max([download(c) for c in codes])


if __name__ == "__main__":
    sys.exit(main())
