#!/usr/bin/env python3
"""Look through a folder of tax documents and say what each one seems to be. Changes nothing, writes nothing.

  python3 sort_documents.py FOLDER
  python3 sort_documents.py FOLDER --year 2025 --prior WORKING_FOLDER/prior-year.json

--prior also lists forms that last year's transcript suggests but that aren't in the folder.
It never prints what's inside a file. To read one with private numbers masked, use redact.py.
It goes by words in the text, so it can be wrong. Confirm each one with the taxpayer.
"""
import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from redact import CantRead, read, redact  # noqa: E402

MAX_FILES = 300
READABLE = {".pdf", ".txt", ".csv", ".tsv"}
PICTURES = {".jpg", ".jpeg", ".png", ".heic", ".tif", ".tiff", ".gif", ".webp"}
SKIP = re.compile(r"-DRAFT-do-not-file\.pdf$|-amended-packet\.pdf$|-tax-packet\.pdf$|-where-numbers-came-from\.pdf$|-line-by-line\.csv$|-opentaxsolver-1040\.txt$|-turbotax\.txf$|^(?:return|filed|receipts|prior-year|private.*)\.json$", re.I)

# name: (number, words from the official title, what to do with it)
FORMS = {
    "W-2": (r"\bW-?2\b", r"wage and tax statement", "Covered. Goes in w2s."),
    "1099-INT": (r"\b1099-?INT\b", r"interest income", "Covered. Goes in interest."),
    "1099-DIV": (r"\b1099-?DIV\b", r"dividends and distributions|dividends?\s*&\s*distributions", "Covered. Goes in dividends."),
    "1099-B": (r"\b1099-?B\b", r"proceeds from broker", "Stocks and funds are covered. Goes in sales."),
    "1098": (r"\b(?:form\s+)?1098\b(?!-)", r"mortgage interest statement", "Covered. Goes in itemized_deductions."),
    "1099-OID": (r"\b1099-?OID\b", r"original issue discount", "Not covered: it isn't handled as plain interest."),
    "1099-NEC": (r"\b1099-?NEC\b", r"nonemployee compensation", "Covered. Goes in businesses."),
    "1099-K": (r"\b1099-?K\b", r"payment card and third party", "Ask what was sold. Business sales go in businesses."),
    "1099-MISC": (r"\b1099-?MISC\b", r"miscellaneous (?:income|information)", "Not covered: other_income or rental_or_k1_income."),
    "1099-DA": (r"\b1099-?DA\b", r"digital asset", "Covered. Goes in sales, with digital set to true."),
    "1099-R": (r"\b1099-?R\b", r"distributions from pensions", "Covered. Goes in retirement_income."),
    "SSA-1099": (r"\bSSA-?1099\b", r"social security benefit", "Covered. Goes in ssa_1099."),
    "1099-G": (r"\b1099-?G\b", r"certain government payments", "Unemployment goes in unemployment, and box 2 in state_refund. Other boxes: other_income."),
    "1099-S": (r"\b1099-?S\b", r"proceeds from real estate", "Not covered: sold_home_or_special_property."),
    "1099-SA": (r"\b1099-?SA\b", r"distributions from an hsa", "Covered. Goes in hsa."),
    "5498-SA": (r"\b5498-?SA\b", r"hsa, archer msa", "Covered. Goes in hsa."),
    "1095-A": (r"\b1095-?A\b", r"health insurance marketplace", "Covered. Goes in marketplace."),
    "1098-T": (r"\b1098-?T\b", r"tuition statement", "Covered. Goes in education."),
    "1098-E": (r"\b1098-?E\b", r"student loan interest", "Covered. Goes in adjustments."),
    "Schedule K-1": (r"\bK-?1\b", r"(?:partner|shareholder|beneficiary).{0,3}s share of", "Not covered: rental_or_k1_income."),
    "W-2G": (r"\bW-?2G\b", r"certain gambling winnings", "Not covered: other_income."),
}
OTHERS = (
    (r"form 1040(?:-?sr)? tax return transcript", "IRS Tax Return Transcript", "Use import_transcript.py. Don't open it."),
    (r"u\.?s\.? individual income tax return", "A tax return", "Not an income document. Don't open it."),
)
# transcript total: the form that usually comes with it
EXPECT = (("wages", "W-2"), ("taxable_interest", "1099-INT"), ("ordinary_dividends", "1099-DIV"), ("net_short_term", "1099-B"),
          ("net_long_term", "1099-B"), ("mortgage_interest", "1098"), ("pensions_and_annuities", "1099-R"), ("ira_distributions", "1099-R"),
          ("social_security_benefits", "SSA-1099"), ("unemployment", "1099-G"), ("business_income", "1099-NEC"),
          ("rental_partnership_estate", "Schedule K-1"), ("student_loan_interest", "1098-E"), ("education_credit", "1098-T"))


def identify(text):
    """[(name, advice)] for every form the text seems to hold."""
    flat = re.sub(r"\s+", " ", text)
    for title, name, advice in OTHERS:
        if re.search(title, flat[:4000], re.I):
            return [(name, advice)]
    return [(name, advice) for name, (number, title, advice) in FORMS.items()
            if re.search(number, flat, re.I) and re.search(title, flat, re.I)]


def files(folder):
    for base, dirs, names in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        for name in sorted(names):
            path = Path(base) / name
            if not name.startswith(".") and not SKIP.search(name) and path.is_file() and not path.is_symlink():
                yield path


def look(path, year, seen):
    """(forms found, lines to show) for one file."""
    kind = path.suffix.lower()
    if kind in PICTURES:
        return [], ["A picture. A receipt can go in receipts.json. For a tax form, cover the private numbers first, or type the amounts in."]
    if kind not in READABLE:
        return [], ["Not a type this reads. Save it as a PDF or CSV."]
    try:
        mark = hashlib.sha256(path.read_bytes()).hexdigest()
        if mark in seen:
            return [], [f"Same file as {seen[mark]}. Don't count it twice."]
        text, warnings = read(path)
    except OSError:
        return [], ["Can't be opened."]
    except CantRead as e:
        return [], [str(e)]
    seen[mark] = redact(path.name)
    found = identify(text)
    lines = [f"{name}. {advice}" for name, advice in found] or ["Not a form this knows. Ask what it is, or read it with redact.py."]
    years = set(re.findall(r"(?<!\d)20[12]\d(?!\d)", text))
    if found and years and str(year) not in years:
        lines.append(f"CHECK THE YEAR: it never mentions {year}.")
    if re.search(r"\bcorrected\b", text, re.I) and any(n.startswith("1099") for n, _ in found):
        lines.append("It has the word \"corrected\". If there's an earlier version, use only the corrected one.")
    return [n for n, _ in found], lines + warnings


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder")
    ap.add_argument("--year", type=int, default=2025)
    ap.add_argument("--prior", metavar="PRIOR_YEAR_JSON")
    a = ap.parse_args()
    if not Path(a.folder).is_dir():
        print("STOP. That folder doesn't exist.", file=sys.stderr)
        return 2
    totals = {}
    if a.prior:
        try:
            totals = json.loads(Path(a.prior).read_text(encoding="utf-8"))["totals"]
            totals = {k: totals.get(k) for k, _ in EXPECT}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            print("STOP. The --prior file isn't a prior-year.json from import_transcript.py.", file=sys.stderr)
            return 2
    try:
        have, seen, count = {}, {}, 0
        for path in files(a.folder):
            count += 1
            if count > MAX_FILES:
                print(f"Stopped after {MAX_FILES} files. Point this at a smaller folder.")
                break
            forms, lines = look(path, a.year, seen)
            for f in forms:
                have[f] = have.get(f, 0) + 1
            print(redact(str(path.relative_to(a.folder))))
            for line in lines:
                print(f"  - {line}")
    except ImportError:
        print("The pypdf package is missing. Run: python3 -m pip install pypdf 'reportlab<5'", file=sys.stderr)
        return 5
    if not count:
        print("No documents found.")
    print("\nFiles with each form: " + (", ".join(f"{k} ({n})" for k, n in have.items()) or "none recognized"))
    missing = []
    for key, form in EXPECT:
        if totals.get(key) and form not in have and form not in missing:
            missing.append(form)
    if missing:
        print("Last year's return suggests these, and none are here: " + ", ".join(missing) + ". Ask about each one.")
    print("This goes by words in the text and can be wrong. Ask if anything is missing, because a folder is never proof that it's complete.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
