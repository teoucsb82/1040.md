#!/usr/bin/env python3
"""Compute a return and build the packet.

  python3 prepare.py return.json --check                 validate and show the numbers, write nothing
  python3 prepare.py return.json --out OUTPUT_FOLDER     write the PDF packet, line sheet and exports

Social Security and bank numbers are optional and never printed. Three ways to handle them:
  (default)                 leave the boxes blank and write them in by hand
  --ask-private             type them at a hidden prompt in your own terminal
  --private private.json    read them from a file you made yourself
"""
import argparse
import getpass
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine  # noqa: E402
import export  # noqa: E402
import setup_california  # noqa: E402


def clean_private(p, deps):
    out = {}
    for k in ("taxpayer_ssn", "spouse_ssn"):
        out[k] = re.sub(r"\D", "", str(p.get(k) or ""))
    out["dependent_ssns"] = [re.sub(r"\D", "", str(x or "")) for x in p.get("dependent_ssns") or []]
    out["other_children_ssns"] = [re.sub(r"\D", "", str(x or "")) for x in p.get("other_children_ssns") or []]
    for n in [out["taxpayer_ssn"], out["spouse_ssn"], *out["dependent_ssns"], *out["other_children_ssns"]]:
        if n and len(n) != 9:
            raise engine.InputError("A Social Security number in the private details doesn't have 9 digits.")
    routing = re.sub(r"\D", "", str(p.get("routing") or ""))
    if routing:
        d = [int(c) for c in routing]
        if len(d) != 9 or (3 * (d[0] + d[3] + d[6]) + 7 * (d[1] + d[4] + d[7]) + d[2] + d[5] + d[8]) % 10:
            raise engine.InputError("The bank routing number isn't valid. Check for a typo.")
        account = re.sub(r"[^0-9A-Za-z-]", "", str(p.get("account") or ""))
        if not 4 <= len(account) <= 17:
            raise engine.InputError("The bank account number should be 4 to 17 characters.")
        if p.get("account_type") not in ("checking", "savings"):
            raise engine.InputError("account_type must be checking or savings.")
        out.update(routing=routing, account=account, account_type=p["account_type"])
    return out


def ask_private(ret, fd):
    def ask(what):
        return getpass.getpass(f"{what} (hidden, Enter to skip): ").strip()
    p = {"taxpayer_ssn": ask("Your SSN")}
    if "spouse" in fd["people"]:
        p["spouse_ssn"] = ask("Spouse's SSN")
    p["dependent_ssns"] = [ask(f"SSN for {d['first']}") for d in fd["deps"]]
    if fd["eic"]["children"]:
        p["other_children_ssns"] = [ask(f"SSN for {c['first']}") for c in ret["eitc"]["other_children"]]
    p["routing"] = ask("Bank routing number for direct deposit")
    if p["routing"]:
        p["account"] = ask("Bank account number")
        p["account_type"] = input("checking or savings: ").strip().lower()
    return p


def summary(result):
    fd, cd = result["federal"], result["california"]
    F = fd["f1040"]
    print(f"Federal: AGI ${F['11a']:,}, taxable income ${F['15']:,}, total tax ${F['24']:,}, payments ${F['33']:,}")
    print(f"  {'Refund' if F['34'] else 'Owe'}: ${F['34'] or F['37']:,}")
    if cd:
        L = cd["f540"]
        print(f"California: AGI ${L['17']:,}, taxable income ${L['19']:,}, total tax ${L['64']:,}, payments ${L['78']:,}")
        print(f"  {'Refund' if L['115'] else 'Owe'}: ${L['115'] or L['111']:,}")
    if result["california_stop"]:
        print("California return NOT prepared: " + result["california_stop"])
    for n in result["notes"]:
        print("Note: " + n)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("return_file")
    ap.add_argument("--out")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--private")
    ap.add_argument("--ask-private", action="store_true")
    a = ap.parse_args()
    try:
        ret = json.loads(Path(a.return_file).read_text(encoding="utf-8"))
        result = engine.compute(ret)
        summary(result)
        if a.check or not a.out:
            return 0
        if result["california"] and setup_california.ready(ret["tax_year"]):
            print("\nCalifornia forms aren't downloaded yet. Run setup_california.py, then run this again.")
            return 3
        private = {}
        if a.private:
            private = json.loads(Path(a.private).read_text(encoding="utf-8"))
        elif a.ask_private:
            private = ask_private(ret, result["federal"])
        private = clean_private(private, result["federal"]["deps"])
        import packet
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        year = ret["tax_year"]
        files = {f"{year}-tax-packet.pdf": packet.build(ret, result, private, setup_california.folder(year)),
                 f"{year}-line-by-line.csv": export.line_sheet(result).encode(),
                 f"{year}-opentaxsolver-1040.txt": export.opentaxsolver_1040(ret, result["federal"]).encode()}
        print()
        for name, data in files.items():
            fd = os.open(out / name, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "wb") as f:
                f.write(data)
            print(f"Wrote {out / name}")
        return 0
    except json.JSONDecodeError as e:
        print(f"The file isn't valid JSON: {e}", file=sys.stderr)
        return 2
    except engine.InputError as e:
        print(f"Needs fixing: {e}", file=sys.stderr)
        return 2
    except engine.Unsupported as e:
        print(f"STOP. {e}", file=sys.stderr)
        return 4
    except ImportError as e:
        print(f"A Python package is missing or too new ({e.name or 'reportlab'}). Run: python3 -m pip install pypdf 'reportlab<5'", file=sys.stderr)
        return 5


if __name__ == "__main__":
    sys.exit(main())
