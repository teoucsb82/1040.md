#!/usr/bin/env python3
"""Search the corporate instructions and Delaware's law, plus the tax code if the do-my-taxes skill is installed next to this one.

  python3 search.py "organizational costs"
  python3 search.py "franchise tax" -n 3
"""
import argparse
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
FOLDERS = [HERE / "knowledge", HERE.parent / "do-my-taxes/knowledge/us-code", HERE.parent / "do-my-taxes/knowledge/ca-law"]


def chunks():
    for folder in FOLDERS:
        for path in sorted(folder.rglob("*.md")) if folder.exists() else ():
            text = path.read_text(encoding="utf-8")
            title = text.split("\n", 1)[0].lstrip("# ")
            if "\n[[page " in text:
                for part in re.split(r"\n(?=\[\[page \d+\]\])", text)[1:]:
                    yield f"{title}, {part[2:part.index(']]')]}", path, part
            else:
                yield title, path, text


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("words")
    ap.add_argument("-n", type=int, default=8)
    a = ap.parse_args()

    def norm(s):
        return re.sub(r"\s+", " ", s.lower().replace("’", "'"))
    phrase = norm(a.words)
    words, hits = phrase.split(), []
    for title, path, text in chunks():
        low = norm(text)
        if all(w in low for w in words):
            hits.append((20 * (phrase in norm(title)) + min(10, 2 * low.count(phrase)) + 3 * (HERE in path.parents), title, path, low))
    hits.sort(key=lambda h: -h[0])
    for _, title, path, low in hits[:a.n]:
        at = max(low.find(phrase), 0) or low.find(words[0])
        print(f"{title}\n  {path}\n  ...{low[max(0, at - 120):at + 260]}...\n")
    print(f"{len(hits)} matches." if hits else "No matches. Try fewer or different words.")


if __name__ == "__main__":
    main()
