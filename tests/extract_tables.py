#!/usr/bin/env python3
"""Pull the printed 2025 tax tables out of the official PDFs into tests/tables/*.csv.

  extract_tables.py i1040gi.pdf 2025-540-booklet.pdf     (needs pdftotext)
"""
import csv, re, subprocess, sys
from pathlib import Path

OUT = Path(__file__).parent / "tables"
NUM = r"\d[\d,]*"


def text(pdf):
    return subprocess.run(["pdftotext", "-layout", pdf, "-"], capture_output=True, text=True, check=True).stdout


def clean(s):
    return int(s.replace(",", ""))


def federal(pdf):
    t = text(pdf)
    t = t[t.index("Tax Table below to figure your tax"):t.index("2025 Tax Computation Worksheet")]
    rows = {}
    for line in t.split("\n"):
        n = [clean(x) for x in re.findall(NUM, line)]
        for i in range(0, len(n) - 5):
            a, b = n[i], n[i + 1]
            if b - a in (5, 10, 25, 50) and (a % 25 == 0 or a in (0, 5, 15)) and (i % 6 == 0 or len(n) % 6):
                s, m, sep, h = n[i + 2:i + 6]
                if s == sep or a > 300000:
                    if m <= h <= s and s <= a * 0.25 + 10:
                        rows.setdefault(a, (b, s, m, h))
    return rows


def california(pdf):
    t = text(pdf)
    t = t[t.rindex("2025 California Tax Table\n") if "2025 California Tax Table\n" in t else t.index("$1     $50"):]
    t = t[:t.index("How to Figure Tax Using the 2025 California Tax Rate Schedules")]
    rows = {}
    for line in t.split("\n"):
        n = [clean(x) for x in re.findall(NUM, line.replace("$", ""))]
        for i in range(0, len(n) - 4):
            a, b = n[i], n[i + 1]
            if a % 100 == 51 and b - a in (99, 49) and b % 50 == 0:
                s, j, h = n[i + 2:i + 5]
                if j <= h <= s:
                    rows.setdefault(a, (b, s, j, h))
    return rows


def earned_income_credit(pdf):
    """Eight credits per row: 0 to 3 children for single, then 0 to 3 for joint. Footnoted rows end at the income limit."""
    t = text(pdf)
    t = t[t.index("2025 Earned Income Credit (EIC) Table"):]
    t = t[:t.index("$68,675 or more")]
    notes = {(clean(a), clean(b)): clean(c) for a, b, c in re.findall(
        r"at least \$([\d,]+) but less than \$([\d,]+), and.*?your credit is \$(\d+)", t, re.S)}
    ends = {a: (b, c) for (a, b), c in notes.items()}
    rows = {}
    for line in t.split("\n"):
        n = [x if x[0] == "*" else clean(x) for x in re.findall(NUM + r"|\*+", line)]
        i = 0
        while i + 10 <= len(n):
            a, b, credits = n[i], n[i + 1], n[i + 2:i + 10]
            if isinstance(a, int) and isinstance(b, int) and b - a in (49, 50) and all(isinstance(x, str) or x < 9000 for x in credits):
                if any(isinstance(x, str) for x in credits):
                    end, credit = ends[a]
                    rows[a] = (end, *(credit if isinstance(x, str) else x for x in credits))
                    rows[end] = (b, *(0 if isinstance(x, str) else x for x in credits))
                else:
                    rows[a] = (b, *credits)
                i += 10
            else:
                i += 1
    return rows


OUT.mkdir(exist_ok=True)
for name, rows, head in (("federal_2025", federal(sys.argv[1]), "at_least,less_than,single,mfj,hoh"),
                         ("california_2025", california(sys.argv[2]), "from,to,single,mfj,hoh"),
                         ("eic_2025", earned_income_credit(sys.argv[1]),
                          "at_least,less_than,single_0,single_1,single_2,single_3,mfj_0,mfj_1,mfj_2,mfj_3")):
    with open(OUT / f"{name}.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(head.split(","))
        w.writerows([a, *rows[a]] for a in sorted(rows))
    print(name, len(rows))
