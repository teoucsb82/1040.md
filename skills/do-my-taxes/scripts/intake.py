#!/usr/bin/env python3
"""Compare return.json with the documents it came from. Changes nothing, writes nothing.

  python3 intake.py FOLDER return.json
  python3 intake.py FOLDER return.json --receipts receipts.json

It looks for the amounts that are copied straight from a form, in the file named in "document", then lists files in the folder that no answer names.
It never prints what's inside a file. Exits 1 if something needs a look.

What it can't catch:
  - an amount in the wrong box, when both numbers are on the page
  - a small number that happens to be somewhere else on the page
  - a 0 for a box that isn't blank
  - a document that isn't in the folder
  - answers that are worked out, such as business expenses. It says how many it left alone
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
from redact import CantRead, open_pdf, page_texts, read, redact  # noqa: E402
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
    r"itemized_deductions\.(?:mortgage_interest|points_not_on_1098|mortgage_insurance|real_estate_tax|personal_property_tax)",
    r"extra_deductions\.car_loans\[\]\.interest",
    r"tax_exempt_interest\[\]\.(?:amount|private_activity)",
    r"state_refund\.amount",
    r"hsa\[\]\.distributions",
    r"businesses\[\]\.gross_receipts")))
NUMBER = re.compile(r"(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{2})(?!\d)|\s{1,8}(?=(\d{2})(?!\d)))?")


def amounts(text):
    """Every number in the text. Cents can be in a column of their own, even on the next line, so "58,123 45" is both 58123 and 58123.45."""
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
    """Macs store accents in two parts and ignore capitals, and Windows writes folders with a backslash."""
    name = unicodedata.normalize("NFC", str(name)).casefold().replace("\\", "/")
    return name[2:] if name.startswith("./") else name


def find(folder, name):
    """The files a document name could mean: the one at that path, or every one with that name."""
    there = list(files(folder))
    return ([p for p in there if plain(p.relative_to(folder)) == plain(name)]
            or [p for p in there if plain(p.name) == plain(name)])


def each(folder, document):
    """The names in a document answer. "a.pdf, b.pdf" is two files, unless one file is really called that."""
    parts = [x.strip() for x in document.split(",") if x.strip()]
    return [document] if len(parts) < 2 or find(folder, document) else parts


def has_picture(path):
    """True if a page is a picture with few numbers in its text, such as a scan with the app's name at the bottom."""
    try:
        reader = open_pdf(path)
        for page, text in zip(reader.pages, page_texts(reader)):
            things = (page.get("/Resources") or {}).get("/XObject") or {}
            if len(re.findall(r"\d", text)) < 10 and any(x.get_object().get("/Subtype") == "/Image" for x in things.values()):
                return True
    except CantRead:
        pass
    return False


def why_not_seen(path, text, warnings):
    """Reasons an amount could be in the file and still not be found. Empty if there are none."""
    why = list(warnings)
    if not why and has_picture(path):
        why.append("A page is a picture, so its numbers can't be read here.")
    if "[number hidden]" in text:
        why.append("A column with a private heading is hidden, and the amount may be in it.")
    return why


def check_amounts(ret, folder):
    """What happened to each amount, as places in the return. missing_file and ambiguous have file names instead,
    and cant_check has (document, why, places)."""
    out = {k: [] for k in ("matched", "not_seen", "missing_file", "ambiguous", "cant_check", "no_document", "not_compared")}
    papers, by_document = tracing.named(ret), {}
    for place, x in tracing.inputs(ret).items():
        name = tracing.document(ret, place, papers)
        said = name is None or name.strip().lower() == "none"
        if not PRINTED.fullmatch(tracing.pattern(place)):
            if not said and isinstance(x, (int, float)) and not isinstance(x, bool) and x:
                out["not_compared"].append(place)
        elif money(x, place):
            if said:
                out["no_document"].append(place)
            else:
                by_document.setdefault(name, []).append((place, money(x, place)))
    for document, wanted in by_document.items():
        places, found, why, missing = [place for place, _ in wanted], set(), [], False
        names = each(folder, document)
        for name in names:
            paths = find(folder, name)
            if len(paths) != 1:
                out["ambiguous" if paths else "missing_file"].append(name)
                missing = True
                continue
            try:
                text, warnings = read(paths[0])
            except CantRead as e:
                why.append(str(e))
                continue
            numbers = amounts(text)
            found |= numbers
            if any(not seen(amount, numbers) for _, amount in wanted):
                why += why_not_seen(paths[0], text, warnings)
        if missing:
            continue
        lost = [place for place, amount in wanted if not seen(amount, found)]
        out["matched"] += [place for place in places if place not in lost]
        if lost and len(names) > 1:
            why.insert(0, "This may be the total of several papers. Add them up with the taxpayer.")
        if lost and why:
            out["cant_check"].append((document, " ".join(why), lost))
        else:
            out["not_seen"] += lost
    return out


def digest(path):
    try:
        return hashlib.sha256(path.read_bytes()).digest()
    except OSError:
        return None


def leftover(ret, folder, receipts):
    """[(file, what it seems to be, whether it looks like an old return)] for every file no answer or receipt names."""
    names = [*tracing.named(ret).values(), *(r.get("source") for r in receipts)]
    used = {p for name in names if isinstance(name, str) for one in each(folder, name) for p in find(folder, one)}
    marks = {digest(p) for p in used} - {None}
    out = []
    for path in files(folder):
        if path not in used and digest(path) not in marks:
            forms, lines = look(path, ret["tax_year"], {})
            out.append((path, lines, bool({name for _, name, _ in OTHERS} & set(forms))))
    return out


def unused(ret, folder, receipts):
    """Files that may belong on the return. An old return or a transcript never does."""
    return [(path, lines) for path, lines, old in leftover(ret, folder, receipts) if not old]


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

    extra = leftover(ret, folder, receipts)

    def short(path):
        return redact(str(path.relative_to(folder)))

    show("Not seen in the document. Look at it again with redact.py, and read the box back to the taxpayer:",
         [f"{place}: the return says {money(answers[place]):,}, from {redact(tracing.document(ret, place))}" for place in got["not_seen"]])
    show("Named as a document, but not in the folder:", [redact(name) for name in got["missing_file"]])
    show("More than one file has this name. Write its folder too, such as bank/1099.pdf:", [redact(name) for name in got["ambiguous"]])
    show("Not on the return. Nothing says it came from these files:",
         [f"{short(path)}: {' '.join(lines)}" for path, lines, old in extra if not old])
    show("Can't be checked. The taxpayer compares these with the return:",
         [f"{redact(name)}, for {', '.join(lost)}: {why}" for name, why, lost in got["cant_check"]])
    show("No document. Ask for the paper, or confirm the amounts with the taxpayer:",
         [f"{entry}: {n} amount{'s' if n > 1 else ''}" for entry, n in Counter(place.split(".")[0] for place in got["no_document"]).items()])
    if any(old for *_, old in extra):
        print("Left out, because they look like an old return or a transcript: " + ", ".join(short(path) for path, _, old in extra if old))
    print(f"Amounts found in the document they came from: {len(got['matched'])}")
    if got["not_compared"]:
        print(f"Not compared, because they aren't copied straight from a form: {', '.join(got['not_compared'])}")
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
    except InputError as e:
        print(f"Needs fixing: {e}", file=sys.stderr)
        return 2
    except OSError as e:                        # the message would have the file's name in it
        print(f"Needs fixing: a file can't be opened. {e.strerror}.", file=sys.stderr)
        return 2
    except ImportError as e:
        print(f"A Python package is missing ({e.name}). Run: python3 -m pip install pypdf 'reportlab<5'", file=sys.stderr)
        return 5


if __name__ == "__main__":
    sys.exit(main())
