#!/usr/bin/env python3
"""Search the bundled tax law and IRS instructions. Works offline.

  python3 search.py "qualified overtime"           every source, best matches first
  python3 search.py "renter's credit" --in ca      sources: irs, usc, or a state such as ca
  python3 search.py --section 63                   print 26 U.S.C. 63
  python3 search.py --section ca:17054             print California R&TC 17054
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import setup_state  # noqa: E402

K = Path(__file__).resolve().parent.parent / "knowledge"
STATE_KEYS = {code.lower(): key for code, key in setup_state.KEYS.items()}
WHERE = {"irs": "irs", "usc": "us-code", "ca": "ca-law", **{c: f"{c}-law" for c in STATE_KEYS if c != "ca"}}


def chunks(source):
    files = sorted((K / WHERE[source]).rglob("*.md"))
    if source in STATE_KEYS:      # the state's own instructions, once setup_state.py has downloaded them
        files += sorted(setup_state.folder(setup_state.YEAR, STATE_KEYS[source]).glob("*.md"))
    for path in files:
        text = path.read_text(encoding="utf-8")
        title = text.split("\n", 1)[0].lstrip("# ")
        if "\n[[page " in text:
            for part in re.split(r"\n(?=\[\[page \d+\]\])", text)[1:]:
                yield f"{title}, {part[2:part.index(']]')]}", path, part
        else:
            yield title, path, text


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("words", nargs="?")
    ap.add_argument("--in", dest="source", choices=WHERE)
    ap.add_argument("--section")
    ap.add_argument("-n", type=int, default=8)
    a = ap.parse_args()
    if a.section:
        kind, _, num = a.section.rpartition(":")
        path = K / WHERE["ca" if kind == "ca" else "usc"] / f"s{num}.md"
        if not re.fullmatch(r"[\w.\-–]+", num) or not path.exists():
            sys.exit(f"No section {a.section}. See index.tsv in {path.parent}.")
        print(path.read_text(encoding="utf-8"))
        return
    if not a.words:
        ap.error("give some words to search for, or --section")
    norm = lambda s: s.lower().replace("’", "'")
    phrase, words = norm(a.words), norm(a.words).split()
    hits = []
    for source in [a.source] if a.source else WHERE:
        for title, path, text in chunks(source):
            low = norm(text)
            if all(w in low for w in words):
                score = 20 * (phrase in norm(title)) + min(10, 2 * low.count(phrase)) + min(5, sum(low.count(w) for w in words) / 10)
                hits.append((score, title, path, low, text))
    hits.sort(key=lambda h: -h[0])
    for _, title, path, low, text in hits[:a.n]:
        at = low.find(phrase)
        at = at if at >= 0 else low.find(words[0])
        snippet = re.sub(r"\s+", " ", text[max(0, at - 120):at + 260])
        print(f"{title}\n  {path}\n  ...{snippet}...\n")
    print(f"{len(hits)} matches." if hits else "No matches. Try fewer or different words.")


if __name__ == "__main__":
    main()
