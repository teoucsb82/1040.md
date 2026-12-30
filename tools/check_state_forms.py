#!/usr/bin/env python3
"""Test the links in state_forms.json: is each one a PDF for 2025, unlocked, with boxes to fill in?

  check_state_forms.py tools/state_forms.json PDF_FOLDER REPORT.json [STATE ...]     (needs pypdf, curl, pdfinfo and pdftotext)
"""
import hashlib, json, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from pypdf import PdfReader

def run(*a, **k):
    return subprocess.run(a, capture_output=True, text=True, errors="replace", **k).stdout

def check(job):
    state, kind, name, url, folder = job
    out = {"state": state, "kind": kind, "name": name, "url": url}
    path = folder / f"{state}-{hashlib.sha256(url.encode()).hexdigest()[:10]}.pdf"
    if not path.exists():
        run("curl", "-sSL", "-A", "Mozilla/5.0", "--max-time", "45", "-o", str(path), url)
    if not path.exists() or path.read_bytes()[:1024].find(b"%PDF") < 0:
        if path.exists(): path.unlink()
        return dict(out, ok=False, why="not a PDF")
    data = path.read_bytes()
    info = run("pdfinfo", str(path))
    lock = re.search(r"Encrypted:\s+(.*)", info)
    lock = lock[1] if lock else "?"
    text = run("pdftotext", "-l", "3", str(path), "-")
    years = sorted(set(re.findall(r"\b20(?:2[3-7])\b", text + info.split("Creat")[0])))
    out.update(sha256=hashlib.sha256(data).hexdigest(), pages=int(re.search(r"Pages:\s+(\d+)", info)[1]) if "Pages:" in info else 0, years=years, locked="change:no" in lock, encrypted=lock[:3] == "yes")
    try:
        out["boxes"] = 0 if out["encrypted"] else sum(1 for p in PdfReader(str(path)).pages for a in (p.get("/Annots") or []) if a.get_object().get("/Subtype") == "/Widget")
    except Exception as e:
        out["boxes"] = -1; out["why"] = type(e).__name__
    problems = []
    title = re.search(r"Title:\s+(.*)", info)
    named = re.findall(r"\b20\d\d\b", title[1] if title else "")
    if "2025" not in years: problems.append("2025 isn't on the first pages")
    elif (named and "2025" not in named and "2026" in named) or text.count("2026") > text.count("2025"): problems.append("looks like the 2026 version")
    if kind in ("main_form", "schedules"):
        if out["locked"]: problems.append("locked against changes")
        elif not out["boxes"]: problems.append("no boxes to fill")
    return dict(out, ok=not problems, why="; ".join(problems) or out.get("why", ""))

def jobs(links, folder, only):
    for state, s in links.items():
        if only and state not in only: continue
        for kind in ("main_form", "schedules", "instructions", "tax_tables"):
            for name, url in (s.get(kind) or {}).items():
                yield state, kind, name, url, folder

if __name__ == "__main__":
    links = json.loads(Path(sys.argv[1]).read_text())
    links = links.get("states", links)
    folder, report = Path(sys.argv[2]), Path(sys.argv[3])
    folder.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(2) as pool:
        got = list(pool.map(check, jobs(links, folder, sys.argv[4:])))
    report.write_text(json.dumps(got, indent=1))
    for x in got:
        if not x["ok"]: print(x["state"], x["kind"], x["name"], "->", x["why"], x["url"])
    print(sum(x["ok"] for x in got), "of", len(got), "links pass")
