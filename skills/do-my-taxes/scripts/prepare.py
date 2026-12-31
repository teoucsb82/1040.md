#!/usr/bin/env python3
"""Compute a return and build the packet.

  python3 prepare.py return.json --check                 validate and show the numbers, write nothing
  python3 prepare.py return.json --out OUTPUT_FOLDER     write the PDF packet, line sheet and exports
  python3 prepare.py return.json --check --compare prior-year.json
                                                         also show last year's lines, from import_transcript.py

  python3 prepare.py return.json --amend filed.json --out OUTPUT_FOLDER
                                                         write Form 1040-X and the corrected return instead

Social Security and bank numbers are optional and never printed. Three ways to handle them:
  (default)                 leave the boxes blank and write them in by hand
  --ask-private             type them at a hidden prompt in your own terminal
  --private private.json    read them from a file you made yourself

They never belong in return.json. If something there looks like one, this stops and says where.
"""
import argparse
import getpass
import json
import os
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine  # noqa: E402
import export  # noqa: E402
import filed  # noqa: E402
import redact  # noqa: E402
import setup_state  # noqa: E402
import tracing  # noqa: E402
from states import STATES  # noqa: E402


PRIVATE_WORDS = {"ssn", "ssns", "itin", "itins", "atin", "atins", "routing", "account", "accounts", "iban"}


def find_private(x, where="return"):
    """Places in the return file that seem to hold a Social Security or bank number. Never includes the number."""
    if isinstance(x, dict):
        hits = []
        for k, v in x.items():
            words = re.sub(r"([a-z])([A-Z])", r"\1_\2", str(k)).lower()
            place = f"{where}.{k}" if not re.search(r"\d{4}", str(k)) else f"an entry in {where}"
            if redact.looks_like_ssn(str(k)):
                hits.append(f"the name of an entry in {where}")
            elif k not in engine.SCREENING and (PRIVATE_WORDS & set(re.split(r"[^a-z]+", words))
                                                or "socialsecurity" in re.sub(r"[^a-z]", "", words)):
                hits.append(place)
            else:
                hits += find_private(v, place)
        return hits
    if isinstance(x, list):
        return [h for i, v in enumerate(x, 1) for h in find_private(v, f"{where} #{i}")]
    if isinstance(x, bool) or x is None:
        return []
    if isinstance(x, float) and x.is_integer():
        x = int(x)
    text = str(x).strip()
    if where == "return.address.zip" and re.fullmatch(r"\d{9}", text):
        return []                                                   # ZIP+4 without the dash
    if re.fullmatch(r"(?=.*[A-Za-z])[A-Za-z0-9]{17}", text):
        return []                                                   # a VIN
    return [where] if redact.looks_like_ssn(text) else []


def stop_if_private(ret):
    hits = find_private(ret)
    if hits:
        raise engine.InputError("The return file seems to hold a Social Security or bank number, which must never be in it. "
                                "Remove it from: " + "; ".join(hits) + ". Leave it out, or use --ask-private in your own terminal.")


def clean_private(p, deps):
    out = {}
    for k in ("taxpayer_ssn", "spouse_ssn"):
        out[k] = re.sub(r"\D", "", str(p.get(k) or ""))
    out["dependent_ssns"] = [re.sub(r"\D", "", str(x or "")) for x in p.get("dependent_ssns") or []]
    out["other_children_ssns"] = [re.sub(r"\D", "", str(x or "")) for x in p.get("other_children_ssns") or []]
    out["care_provider_ids"] = [re.sub(r"\D", "", str(x or "")) for x in p.get("care_provider_ids") or []]
    if any(n and len(n) != 9 for n in out["care_provider_ids"]):
        raise engine.InputError("A care provider's tax number in the private details doesn't have 9 digits.")
    for n in [out["taxpayer_ssn"], out["spouse_ssn"], *out["dependent_ssns"], *out["other_children_ssns"]]:
        if n and len(n) != 9:
            raise engine.InputError("A Social Security number in the private details doesn't have 9 digits.")
    out["employer_ids"] = [re.sub(r"\D", "", str(x or "")) for x in p.get("employer_ids") or []]
    if any(n and len(n) != 9 for n in out["employer_ids"]):
        raise engine.InputError("An employer's tax number in the private details doesn't have 9 digits.")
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


def ask_private(ret, fd, states=()):
    def ask(what):
        return getpass.getpass(f"{what} (hidden, Enter to skip): ").strip()
    p = {"taxpayer_ssn": ask("Your SSN")}
    if "spouse" in fd["people"]:
        p["spouse_ssn"] = ask("Spouse's SSN")
    p["dependent_ssns"] = [ask(f"SSN for {d['first']}") for d in fd["deps"]]
    if fd["eic"]["children"]:
        p["other_children_ssns"] = [ask(f"SSN for {c['first']}") for c in ret["eitc"]["other_children"]]
    if fd["care"]:
        p["care_provider_ids"] = ["" if c.get("tax_exempt") else ask(f"SSN or EIN of {c['name']}") for c in fd["care"]["providers"]]
    if any(STATES[code].WANTS_EMPLOYER_IDS for code in states):
        p["employer_ids"] = [ask(f"Employer tax number (W-2 box b) for {w['employer']}") for w in fd["w2s"]]
    p["routing"] = ask("Bank routing number for direct deposit")
    if p["routing"]:
        p["account"] = ask("Bank account number")
        p["account_type"] = input("checking or savings: ").strip().lower()
    return p


def summary(result):
    F = result["federal"]["f1040"]
    print(f"Federal: AGI ${F['11a']:,}, taxable income ${F['15']:,}, total tax ${F['24']:,}, payments ${F['33']:,}")
    print(f"  {'Refund' if F['34'] else 'Owe'}: ${F['34'] or F['37']:,}")
    for st in result["states"].values():
        print(f"{st['name']}: " + ", ".join(f"{name} {'-' if x < 0 else ''}${abs(x):,}" for name, x in st["cover"]))
        print(f"  {'Refund' if st['refund'] else 'Owe'}: ${st['refund'] or st['owed']:,}")
    for state, why in result["state_stops"].items():
        print(f"{state} state return NOT prepared: {why}")
    for n in result["notes"]:
        print("Note: " + n)


# import_transcript.py's name for each Form 1040 line. A refund there is negative.
COMPARE = (("1z", "Wages", "wages"), ("2b", "Taxable interest", "taxable_interest"), ("3a", "Qualified dividends", "qualified_dividends"),
           ("3b", "Ordinary dividends", "ordinary_dividends"), ("7a", "Capital gain or loss", "capital_gain_or_loss"),
           ("9", "Total income", "total_income"), ("11a", "Adjusted gross income", "agi"),
           ("12e", "Standard or itemized deduction", ("itemized_deductions", "standard_deduction")), ("15", "Taxable income", "taxable_income"),
           ("24", "Total tax", "total_tax"), ("25d", "Federal tax withheld", "federal_withheld"),
           ("26", "Estimated tax payments", "estimated_payments"), ("27a", "Earned income credit", "earned_income_credit"),
           ("28", "Additional child tax credit", "additional_child_tax_credit"), ("33", "Total payments", "total_payments"),
           ("35a", "Refund", "refund_amount"))


def load_prior(path):
    prior = json.loads(Path(path).read_text(encoding="utf-8"))
    totals = prior.get("totals") if isinstance(prior, dict) else None
    if (not isinstance(totals, dict) or not isinstance(prior.get("tax_year"), int)
            or any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in totals.values())):
        raise engine.InputError("The --compare file isn't a prior-year.json from import_transcript.py.")
    return prior


def compare(year, F, prior):
    """Print this return beside the transcript. Differences are only shown, never treated as errors."""
    other, totals = prior["tax_year"], prior["totals"]
    if year - other not in (0, 1):
        print(f"\nNot compared: the transcript is for {other}, and this return is for {year}.")
        return
    print(f"\nThis return beside the {other} transcript" + (" (same year, so a difference means one of them needs a look):" if year == other else ":"))
    print(f"{'Line':<34}{f'{year} return':>16}{f'{other} IRS':>16}{'Difference':>16}")
    for line, name, key in COMPARE:
        ours = F.get(line) or 0
        if isinstance(key, tuple):
            key = next((k for k in key if totals.get(k)), key[0])
        if key not in totals:
            print(f"{line + ' ' + name:<34}{ours:>16,}{'not found':>16}")
            continue
        theirs = engine.dollars(engine.D(str(totals[key])))
        if key == "refund_amount":
            theirs = max(0, -theirs)
        if ours or theirs:
            gap = ours - theirs
            print(f"{line + ' ' + name:<34}{ours:>16,}{theirs:>16,}{f'{gap:+,}' if gap else 'same':>16}")


def write(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    print(f"Wrote {path}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("return_file")
    ap.add_argument("--out")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--compare", metavar="PRIOR_YEAR_JSON")
    ap.add_argument("--amend", metavar="FILED_JSON")
    ap.add_argument("--private")
    ap.add_argument("--ask-private", action="store_true")
    a = ap.parse_args()
    try:
        ret = json.loads(Path(a.return_file).read_text(encoding="utf-8"))
        stop_if_private(ret)
        prior = load_prior(a.compare) if a.compare else None
        old = json.loads(Path(a.amend).read_text(encoding="utf-8")) if a.amend else None
        stop_if_private(old)
        result = engine.compute(ret)
        waiting = result["federal"]["data"].get("estimate_only")
        if waiting:
            print(f"DRAFT for {ret['tax_year']}. Don't file it. {waiting['why']}\n")
        summary(result)
        if prior:
            compare(ret["tax_year"], result["federal"]["f1040"], prior)
        change = filed.amend(ret, result["federal"], old, date.today()) if old else None
        if change:
            L = change["lines"]
            print(f"\nAmending: total tax goes {'down' if L['11'][1] < 0 else 'up'} by ${abs(L['11'][1]):,}. " + (f"They'd owe ${L['20']:,} more." if L["20"] else f"They'd get ${L['21']:,} more back."))
            print("This packet is federal only. A state return they filed probably needs amending too.")
        if a.check or not a.out:
            return 0
        if waiting:
            import packet
            out = Path(a.out)
            out.mkdir(parents=True, exist_ok=True)
            write(out / f"{ret['tax_year']}-DRAFT-do-not-file.pdf", packet.build_draft(ret, result))
            print("Keep return.json. Once the forms are out, update the skill and run this again to get the packet you can mail.")
            return 0
        wanted = list(result["states"])
        missing = [] if change else [code for code in wanted if setup_state.ready(ret["tax_year"], code)]
        if missing:
            print(f"\nState forms aren't downloaded yet. Run setup_state.py {' '.join(missing)}, then run this again.")
            return 3
        private = {}
        if a.private:
            private = json.loads(Path(a.private).read_text(encoding="utf-8"))
        elif a.ask_private:
            private = ask_private(ret, result["federal"], result["states"])
        private = clean_private(private, result["federal"]["deps"])
        import packet
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        year = ret["tax_year"]
        if change:
            write(out / f"{year}-amended-packet.pdf", packet.build_amended(ret, result, change, private))
            return 0
        txf, by_hand = export.turbotax_txf(ret, result, date.today())
        files = {f"{year}-tax-packet.pdf": packet.build(ret, result, private, lambda key: setup_state.folder(year, key)),
                 f"{year}-line-by-line.csv": export.line_sheet(result).encode(),
                 f"{year}-opentaxsolver-1040.txt": export.opentaxsolver_1040(ret, result["federal"]).encode(),
                 f"{year}-turbotax.txf": txf.encode("ascii")}
        print()
        for name, data in files.items():
            write(out / name, data)
        try:
            write(out / f"{year}-where-numbers-came-from.pdf", tracing.build(ret, result))
        except Exception as e:                          # it's only for their records, so it never holds up the return
            print(f"Couldn't write {year}-where-numbers-came-from.pdf ({type(e).__name__}). The other files are fine. Please report this.")
        print("\nThe TurboTax file can't carry everything. Enter these there by hand:\n- " + "\n- ".join(by_hand))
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
