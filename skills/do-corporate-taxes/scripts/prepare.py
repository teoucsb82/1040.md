#!/usr/bin/env python3
"""Compute a small C corporation's taxes and build the packet.

  python3 prepare.py company.json --check                 validate and show the numbers, write nothing
  python3 prepare.py company.json --out OUTPUT_FOLDER     write the PDF packet and the line-by-line sheet

The EIN, owners' Social Security numbers and bank numbers are optional and never printed on screen:
  (default)                 leave the boxes blank and write them in by hand
  --ask-private             type them at a hidden prompt in your own terminal
  --private private.json    read them from a file you made yourself:
                            {"ein": "", "owner_ssns": {"Name": ""}, "routing": "", "account": "", "account_type": "checking"}

They never belong in company.json. If something there looks like one, this stops and says where.
"""
import argparse
import csv
import getpass
import io
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine  # noqa: E402
import setup_california  # noqa: E402
from common import InputError, Unsupported  # noqa: E402

PRIVATE_WORDS = {"ssn", "ssns", "itin", "ein", "fein", "tin", "routing", "account", "iban"}
LOOKS_PRIVATE = re.compile(r"(?<!\d)(\d{3}[- ]\d{2}[- ]\d{4}|\d{2}-\d{7}|\d{9})(?!\d)")
NINE_DIGITS_OK = re.compile(r"\.(amount|percent|gross_assets|total_assets_at_year_end|authorized|issued_shares|zip)$")


def find_private(x, where="company file"):
    """Places that seem to hold a tax ID or bank number. Never includes the number."""
    if isinstance(x, dict):
        hits = []
        for k, v in x.items():
            place = f"{where}.{k}"
            hits += [place] if v and PRIVATE_WORDS & set(re.split(r"[^a-z]+", str(k).lower())) else find_private(v, place)
        return hits
    if isinstance(x, list):
        return [h for i, v in enumerate(x, 1) for h in find_private(v, f"{where} #{i}")]
    if isinstance(x, str) and LOOKS_PRIVATE.search(x) and not NINE_DIGITS_OK.search(where):
        return [where]
    return []


def clean_private(p, names):
    def digits(x):
        return re.sub(r"\D", "", str(x or ""))
    unknown = set(p.get("owner_ssns") or {}) - set(names)
    if unknown:
        raise InputError("owner_ssns has a name that isn't in the owners list. Names have to match exactly.")
    out = {"ein": digits(p.get("ein")), "owner_ssns": {k: digits(v) for k, v in (p.get("owner_ssns") or {}).items()}}
    if out["ein"] and len(out["ein"]) != 9:
        raise InputError("The EIN in the private details doesn't have 9 digits.")
    if any(v and len(v) != 9 for v in out["owner_ssns"].values()):
        raise InputError("A Social Security number in the private details doesn't have 9 digits.")
    if out["ein"]:
        out["ein"] = f"{out['ein'][:2]}-{out['ein'][2:]}"
    routing = digits(p.get("routing"))
    if routing:
        d = [int(c) for c in routing]
        if len(d) != 9 or (3 * (d[0] + d[3] + d[6]) + 7 * (d[1] + d[4] + d[7]) + d[2] + d[5] + d[8]) % 10:
            raise InputError("The bank routing number isn't valid. Check for a typo.")
        account = re.sub(r"[^0-9A-Za-z-]", "", str(p.get("account") or ""))
        if not 4 <= len(account) <= 17:
            raise InputError("The bank account number should be 4 to 17 characters.")
        if p.get("account_type") not in ("checking", "savings"):
            raise InputError("account_type must be checking or savings.")
        out.update(routing=routing, account=account, account_type=p["account_type"])
    return out


def ask_private(big):
    def ask(what):
        return getpass.getpass(f"{what} (hidden, Enter to skip): ").strip()
    p = {"ein": ask("The company's EIN"), "owner_ssns": {o["name"]: ask(f"SSN for {o['name']}") for o in big}, "routing": ask("Bank routing number for refunds")}
    if p["routing"]:
        p["account"] = ask("Bank account number")
        p["account_type"] = input("checking or savings: ").strip().lower()
    return p


def usd(n):
    return f"{'-' if n < 0 else ''}${abs(n):,}"


def summary(r):
    F = r["federal"]["f1120"]
    print(f"Federal: profit or loss {usd(F['28'])}, taxable income {usd(F['30'])}, tax ${F['31']:,}, paid ${F['33']:,}. {'Refund' if F['36'] else 'Owe'}: ${F['36'] or F['35']:,}")
    if r["california"]:
        L = r["california"]["form100"]
        print(f"California: profit or loss {usd(L['18'])}, tax ${L['30']:,}, paid ${L['36']:,}. {'Refund' if L['41'] else 'Owe'}: ${L['41'] or L['45']:,}")
    if r["delaware"]:
        de = r["delaware"]
        print(f"Delaware: franchise tax ${de['tax']:,} ({de['method']} method) plus a ${de['fee']} report fee")
    for state, why in r["state_stops"].items():
        print(f"{state} NOT prepared: {why}")
    for n in r["notes"]:
        print("Note: " + n)


def line_sheet(r):
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(("Form", "Line", "Amount"))
    fed, ca = r["federal"], r["california"]
    parts = [("Form 1120", fed["f1120"]), ("Form 1120, Schedule J", fed["schedule_j"])]
    if fed["goods"]:
        parts.append(("Form 1125-A", fed["goods"]["lines"]))
    for form, L in parts + ([("California Form 100", ca["form100"])] if ca else []):
        for line, x in L.items():
            w.writerow((form, line, x))
    for what, a in fed["other"]:
        w.writerow(("Form 1120, line 26 detail", what, a))
    if r["delaware"]:
        w.writerow(("Delaware", "Franchise tax", r["delaware"]["tax"]))
        w.writerow(("Delaware", "Report filing fee", r["delaware"]["fee"]))
    return out.getvalue()


def write(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    print(f"Wrote {path}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("company_file")
    ap.add_argument("--out")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--private")
    ap.add_argument("--ask-private", action="store_true")
    a = ap.parse_args()
    try:
        ret = json.loads(Path(a.company_file).read_text(encoding="utf-8"))
        hits = find_private(ret)
        if hits:
            raise InputError("The company file seems to hold a tax ID or bank number, which must never be in it. Remove it from: " + "; ".join(hits) + ".")
        r = engine.compute(ret)
        summary(r)
        if a.check or not a.out:
            return 0
        if r["california"] and setup_california.ready(r["year"]):
            print("\nCalifornia forms aren't downloaded yet. Run setup_california.py, then run this again.")
            return 3
        private = json.loads(Path(a.private).read_text(encoding="utf-8")) if a.private else ask_private(r["federal"]["owners"]["big"]) if a.ask_private else {}
        private = clean_private(private, [o["name"] for o in ret["owners"]])
        import packet
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        print()
        write(out / f"{r['year']}-corporate-tax-packet.pdf", packet.build(ret, r, private, setup_california.folder(r["year"])))
        write(out / f"{r['year']}-corporate-line-by-line.csv", line_sheet(r).encode())
        return 0
    except json.JSONDecodeError as e:
        print(f"The file isn't valid JSON: {e}", file=sys.stderr)
        return 2
    except InputError as e:
        print(f"Needs fixing: {e}", file=sys.stderr)
        return 2
    except Unsupported as e:
        print(f"STOP. {e}", file=sys.stderr)
        return 4
    except ImportError as e:
        print(f"A Python package is missing or too new ({e.name or 'reportlab'}). Run: python3 -m pip install pypdf 'reportlab<5'", file=sys.stderr)
        return 5


if __name__ == "__main__":
    sys.exit(main())
