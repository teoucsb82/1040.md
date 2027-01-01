#!/usr/bin/env python3
"""Compare return.json with the documents it came from. Changes nothing, writes nothing.

  python3 intake.py FOLDER return.json
  python3 intake.py FOLDER return.json --receipts receipts.json

It looks for each amount in the file named in "document", then lists files in the folder that no answer names.
It never prints what's inside a file. Exits 1 if something needs a look.

What it can't catch:
  - an amount in the wrong box, when both numbers are on the page
  - a small number that happens to be somewhere else on the page
  - a 0 for a box that isn't blank
  - a document that isn't in the folder
"""
import argparse
import hashlib
import json
import re
import sys
import unicodedata
from collections import Counter
from decimal import Decimal as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tracing  # noqa: E402
from common import InputError, dollars, money  # noqa: E402
from redact import CantRead, read, redact  # noqa: E402
from sort_documents import OTHERS, files, look  # noqa: E402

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


def unused(ret, folder, receipts):
    """[(file, what it seems to be)] for every file no answer or receipt names. Old returns and transcripts are never a source."""
    names = [*tracing.named(ret).values(), *(r.get("source") for r in receipts)]
    used = {p for name in names if name for p in find(folder, name)}
    marks = {hashlib.sha256(p.read_bytes()).digest() for p in used}
    out = []
    for path in files(folder):
        if path in used or hashlib.sha256(path.read_bytes()).digest() in marks:
            continue
        forms, lines = look(path, ret["tax_year"], {})
        if not {name for _, name, _ in OTHERS} & set(forms):
            out.append((path, lines))
    return out


def report(ret, folder, receipts):
    """Print what needs a look. True if anything does."""
    tracing.check_documents(ret)
    got, answers, problems = check_amounts(ret, folder), tracing.inputs(ret), False

    def show(title, lines):
        nonlocal problems
        if lines:
            problems = True
            print(title)
            for line in lines:
                print(f"  - {line}")
            print()

    def short(path):
        return redact(str(path.relative_to(folder)))

    show("Not seen in the document. Look at it again with redact.py, and read the box back to the taxpayer:",
         [f"{place}: the return says {money(answers[place]):,}, from {redact(tracing.document(ret, place))}" for place in got["not_seen"]])
    show("Named as a document, but not in the folder:", [redact(name) for name in got["missing_file"]])
    show("More than one file has this name. Write its folder too, such as bank/1099.pdf:", [redact(name) for name in got["ambiguous"]])
    show("Not on the return. Nothing says it came from these files:",
         [f"{short(path)}: {' '.join(lines)}" for path, lines in unused(ret, folder, receipts)])
    show("Can't be checked. The taxpayer compares these with the return:", [f"{short(path)}: {why}" for path, why in got["cant_check"]])
    show("No document. Ask for the paper, or confirm the amounts with the taxpayer:",
         [f"{entry}: {n} amount{'s' if n > 1 else ''}" for entry, n in Counter(place.split(".")[0] for place in got["no_document"]).items()])
    print(f"{len(got['matched'])} amounts are in the document they came from.")
    print("A match only means the number is somewhere in the file. Read each box back to the taxpayer too.")
    return problems


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder")
    ap.add_argument("return_file")
    ap.add_argument("--receipts", metavar="RECEIPTS_JSON")
    a = ap.parse_args()
    try:
        from prepare import stop_if_private
        if not Path(a.folder).is_dir():
            raise InputError("That folder doesn't exist.")
        ret = json.loads(Path(a.return_file).read_text(encoding="utf-8"))
        stop_if_private(ret)
        receipts = json.loads(Path(a.receipts).read_text(encoding="utf-8")) if a.receipts else []
        if not isinstance(receipts, list) or not all(isinstance(r, dict) for r in receipts):
            raise InputError("The receipts file should be a list, as in references/receipts.md.")
        return 1 if report(ret, Path(a.folder), receipts) else 0
    except json.JSONDecodeError as e:
        print(f"The file isn't valid JSON: {e}", file=sys.stderr)
        return 2
    except (InputError, OSError) as e:
        print(f"Needs fixing: {e}", file=sys.stderr)
        return 2
    except ImportError as e:
        print(f"A Python package is missing ({e.name}). Run: python3 -m pip install pypdf 'reportlab<5'", file=sys.stderr)
        return 5


if __name__ == "__main__":
    sys.exit(main())
