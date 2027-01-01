#!/usr/bin/env python3
"""Compare return.json with the documents it came from. Changes nothing, writes nothing.

It looks for each amount in the file named in "document". It never prints what's inside a file.

What it can't catch:
  - an amount in the wrong box, when both numbers are on the page
  - a small number that happens to be somewhere else on the page
  - a 0 for a box that isn't blank
  - a document that isn't in the folder
"""
import re
import sys
import unicodedata
from decimal import Decimal as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tracing  # noqa: E402
from common import dollars, money  # noqa: E402
from redact import CantRead, read  # noqa: E402
from sort_documents import files  # noqa: E402

# Answers that should be on the form exactly as entered. The rest are yes or no, or worked out from several papers.
PRINTED = re.compile("|".join((
    r"w2s\[\]\.(?:box(?:[1-8]|10|11)|box12\.\w+|state\[\]\.(?:wages|tax|local_tax|disability_insurance))",
    r"interest\[\]\.(?:amount|us_treasury|\w+_withheld)",
    r"dividends\[\]\.(?:ordinary|qualified|capital_gain_distributions|section_199a|foreign_tax_paid|\w+_withheld)",
    r"retirement_income\[\]\.(?:box1|box2a|\w+_withheld)",
    r"ssa_1099\[\]\.(?:box5|federal_withheld)",
    r"unemployment\[\]\.(?:amount|\w+_withheld)",
    r"sales\[\]\.(?:proceeds|cost)",
    r"marketplace\.policies\[\]\.months\[\]\[\]",
    r"adjustments\.student_loan_interest",
    r"itemized_deductions\.mortgage_interest")))
NUMBER = re.compile(r"(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{2})(?!\d)|[ \u00a0](?=(\d{2})(?!\d)))?")


def amounts(text):
    """Every number in the text. Cents can be in a column of their own, so "58,123 45" is both 58123 and 58123.45."""
    out = set()
    for whole, cents, apart in NUMBER.findall(text):
        whole = whole.replace(",", "")
        if not cents:
            out.add(D(whole))
        if cents or apart:
            out.add(D(f"{whole}.{cents or apart}"))
    return out


def seen(amount, found):
    """Whole dollars match an amount with cents that rounds to them."""
    return amount in found or (amount == int(amount) and any(dollars(x) == amount for x in found))


def plain(name):
    """Macs store accents in two parts, and ignore capitals."""
    return unicodedata.normalize("NFC", str(name)).casefold()


def find(folder, name):
    """The files a document name could mean: the one at that path, or every one with that name."""
    there = list(files(folder))
    return ([p for p in there if plain(p.relative_to(folder)) == plain(name)]
            or [p for p in there if plain(p.name) == plain(name)])


def check_amounts(ret, folder):
    """Places in the return, or files, in lists by what happened."""
    out = {k: [] for k in ("matched", "not_seen", "missing_file", "ambiguous", "cant_check", "no_document")}
    papers, by_file = tracing.named(ret), {}
    for place, x in tracing.inputs(ret).items():
        if not PRINTED.fullmatch(tracing.pattern(place)) or not money(x, place):
            continue
        name = tracing.document(ret, place, papers)
        if name is None or name.strip().lower() == "none":
            out["no_document"].append(place)
        else:
            by_file.setdefault(name, []).append((place, abs(money(x, place))))
    for name, wanted in by_file.items():
        paths = find(folder, name)
        if len(paths) != 1:
            out["ambiguous" if paths else "missing_file"].append(name)
            continue
        try:
            text, warnings = read(paths[0])
        except CantRead as e:
            out["cant_check"].append((paths[0], str(e)))
            continue
        found = amounts(text)
        lost = [place for place, amount in wanted if not seen(amount, found)]
        out["matched"] += [place for place, _ in wanted if place not in lost]
        if lost and warnings:                   # part of the file is a picture or a form field, so the amount may well be there
            out["cant_check"].append((paths[0], " ".join(warnings)))
        else:
            out["not_seen"] += lost
    return out
