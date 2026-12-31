#!/usr/bin/env python3
"""Check the quotes in data/2025/trace: are the words really on the page each entry names?

  check_trace.py            every list
  check_trace.py federal UT only these

Maintainers only. It downloads each official document once, into ~/.cache/1040md/trace, and uses the state files that setup_state.py already saved.
"""
import hashlib
import html
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/do-my-taxes/scripts"))
import setup_state  # noqa: E402
import tracing  # noqa: E402
from states import STATES  # noqa: E402

YEAR = 2025


def squeeze(text):
    """Only letters and digits, so line breaks, hyphens and curly quotes don't matter."""
    return re.sub(r"[^a-z0-9]", "", html.unescape(text).lower())


def saved(section, url, data):
    """The document on this computer. Downloads it if it isn't here."""
    for f in data.get("forms", {}).values():
        if f.get("url") == url:
            path = setup_state.folder(YEAR, STATES[section].KEY) / setup_state.file_name(f)
            if path.exists():
                return path
    path = setup_state.folder(YEAR, "x").parent.parent / "trace" / (hashlib.sha256(url.encode()).hexdigest()[:16] + (".pdf" if ".pdf" in url.lower() else ".html"))
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        content = setup_state.fetch(url)
        path.write_bytes(content)
    return path


def text(path, page=None):
    """One page of a PDF, or a whole web page."""
    if path.read_bytes()[:5] == b"%PDF-":
        pages = ["-f", str(page), "-l", str(page)] if page else []
        return subprocess.run(["pdftotext", *pages, str(path), "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace")
    raw = path.read_text(encoding="utf-8", errors="replace")
    return re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)\b.*?</\1>", " ", raw))


def check(section, lst, data, get=saved):
    """{"found": n, "read by eye": n}, and a list of what's wrong."""
    n, wrong, seen = {"found": 0, "read by eye": 0, "not reachable": 0}, [], {}
    for form, lines in lst.items():
        for line, x in lines.items():
            rule = x["rule"]
            if rule.get("read_by_eye"):
                n["read by eye"] += 1
                continue
            at = (rule["source"], rule.get("page"))
            if at not in seen:
                try:
                    seen[at] = squeeze(text(get(section, data["sources"][rule["source"]], data), rule.get("page")))
                except Exception as e:
                    print(f"  can't read {at[0]}: {e}")
                    seen[at] = None
            if seen[at] is None:
                n["not reachable"] += 1
            elif squeeze(rule["quote"]) in seen[at]:
                n["found"] += 1
            else:
                wrong.append(f"{form} line {line}: \"{rule['quote']}\" isn't in {rule['source']}" + (f" on PDF page {rule['page']}" if rule.get("page") else ""))
    return n, wrong


def main():
    bad = False
    for section in sys.argv[1:] or ("federal", *STATES):
        lst = tracing.load_list(YEAR, section)
        if lst is None:
            print(f"{section}: no list yet")
            continue
        key = "federal" if section == "federal" else STATES[section].KEY
        n, wrong = check(section, lst, json.loads((ROOT / f"skills/do-my-taxes/data/{YEAR}/{key}.json").read_text(encoding="utf-8")))
        print(f"{section}: " + ", ".join(f"{v} {k}" for k, v in n.items()) + f", {len(wrong)} not found")
        print("".join(f"  {w}\n" for w in wrong), end="")
        bad = bad or bool(wrong)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
