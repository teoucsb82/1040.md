#!/usr/bin/env python3
"""Add up receipts by where they go on the return, and hold back the ones that aren't ready. Changes nothing.

  python3 receipts.py receipts.json                 check and total them
  python3 receipts.py receipts.json return.json     also compare the totals with the return

receipts.json is a list. The format is in references/receipts.md.
A receipt only counts once the taxpayer has confirmed it.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from business import EXPENSES  # noqa: E402
from common import InputError, Unsupported, D, day, load, money  # noqa: E402

DAYS_APART = 5          # a purchase and its card charge usually post within this many days
KNOWN = {"source", "date", "payee", "amount", "use", "business", "note", "confirmed", "acknowledgment", "separate"}
PERSONAL = {"medical_expenses", "other_state_income_tax", "sales_tax", "real_estate_tax", "personal_property_tax", "mortgage_interest",
            "charity_cash", "charity_noncash"}
BUSINESS = set(EXPENSES) | {"meals", "other_expenses", "inventory"}
PAYMENTS = {"estimated_federal", "estimated_california"}


def read(items, year, people_limit):
    """(ready, waiting) where waiting is [(receipt, reason)]."""
    if not isinstance(items, list):
        raise InputError("receipts.json must be a list of receipts.")
    ready, waiting = [], []
    for i, r in enumerate(items, 1):
        name = f"receipt #{i}"
        if not isinstance(r, dict):
            raise InputError(f"{name} must be an object.")
        unknown = sorted(set(r) - KNOWN)
        if unknown:
            raise InputError(f"{name} has names this skill doesn't know: {', '.join(unknown)}.")
        use = r.get("use")
        if use not in PERSONAL | BUSINESS | PAYMENTS | {"none", "ask"}:
            raise InputError(f"{name}: use must be one of the names in references/receipts.md, not {use!r}.")
        amount = r.get("amount")
        refund = isinstance(amount, (int, float, D)) and not isinstance(amount, bool) and amount < 0
        value = -money(-amount, f"{name} amount") if refund else money(amount, f"{name} amount")
        if not value:
            raise InputError(f"{name}: amount is missing.")
        which = r.get("business", 1)
        if isinstance(which, bool) or not isinstance(which, int) or which < 1:
            raise InputError(f"{name}: business must be 1, 2 and so on, in the order they appear in return.json.")
        x = {**r, "n": i, "value": value, "when": day(r["date"], f"{name} date") if r.get("date") else None, "business": which}
        if use == "none":
            continue
        why = None
        if use == "ask":
            why = "ask what it was for"
        elif x["when"] is None:
            why = "it has no date"
        elif use not in PAYMENTS and x["when"].year != year:
            why = f"it's from {x['when'].year}, not {year}"
        elif r.get("confirmed") is not True:
            why = "the taxpayer hasn't confirmed it"
        elif use.startswith("charity") and value >= people_limit and r.get("acknowledgment") is not True:
            why = "a gift this size needs a written acknowledgment from the charity (26 USC 170(f)(8))"
        else:
            twin = next((y for y in ready if y["value"] == value and abs((y["when"] - x["when"]).days) <= DAYS_APART), None)
            if twin and r.get("separate") is not True:
                why = f"it looks like #{twin['n']} again: same amount, {abs((twin['when'] - x['when']).days)} days apart. If they're two purchases, set separate to true"
        if why:
            waiting.append((x, why))
        else:
            ready.append(x)
    return ready, waiting


def place(x):
    """Where a receipt goes in return.json."""
    use = x["use"]
    if use in PERSONAL:
        return f"itemized_deductions.{use}"
    if use in PAYMENTS:
        return f"estimated_payments.{use.removeprefix('estimated_')}"
    base = f"businesses #{x['business']}"
    return f"{base}.expenses.{use}" if use in EXPENSES else f"{base}.inventory.purchases" if use == "inventory" else f"{base}.{use}"


def in_return(ret, where):
    """The amount return.json has in that place."""
    top, _, rest = where.partition(".")
    if top.startswith("businesses #"):
        jobs, n = ret.get("businesses") or [], int(top.split("#")[1])
        if n > len(jobs):
            return None
        here = jobs[n - 1]
        if rest == "other_expenses":
            return sum((money(e.get("amount")) for e in here.get("other_expenses") or []), D(0))
    else:
        here = ret.get(top) or {}
    for key in rest.split("."):
        here = (here or {}).get(key) if isinstance(here, dict) else None
    return money(here)


def report(items, year, ret=None):
    ready, waiting = read(items, year, load(year, "federal")["charity_letter_from"])
    totals = {}
    for x in ready:
        totals.setdefault(place(x), []).append(x["value"])
    print(f"Ready for {year}:")
    for where, values in sorted(totals.items()):
        line = f"  {where}: ${sum(values):,.2f} from {len(values)} receipt{'s' * (len(values) != 1)}"
        if ret is not None:
            has = in_return(ret, where)
            line += (". That business isn't in return.json" if has is None else ". The return matches" if has == sum(values)
                     else f". The return has ${has:,.2f}")
        print(line)
    if not totals:
        print("  nothing yet")
    if waiting:
        print("\nNot counted yet:")
        for x, why in waiting:
            print(f"  #{x['n']} {x.get('payee') or 'unknown payee'}, ${x['value']:,.2f}: {why}")
    skipped = sum(r.get("use") == "none" for r in items)
    if skipped:
        print(f"\nMarked as not deductible: {skipped}")
    if ret is not None:
        print("\nreturn.json wasn't changed. Go over each difference with the taxpayer.")
    return totals, waiting


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("receipts")
    ap.add_argument("return_file", nargs="?")
    ap.add_argument("--year", type=int, help="needed without a return.json")
    a = ap.parse_args()
    try:
        from prepare import stop_if_private
        items = json.loads(Path(a.receipts).read_text(encoding="utf-8"), parse_float=D)
        stop_if_private(items)
        ret = json.loads(Path(a.return_file).read_text(encoding="utf-8")) if a.return_file else None
        year = ret.get("tax_year") if ret else a.year
        if not year:
            raise InputError("Say which tax year with --year, or give a return.json.")
        report(items, year, ret)
        return 0
    except json.JSONDecodeError as e:
        print(f"The file isn't valid JSON: {e}", file=sys.stderr)
        return 2
    except (InputError, OSError) as e:
        print(f"Needs fixing: {e}", file=sys.stderr)
        return 2
    except Unsupported as e:
        print(f"STOP. {e}", file=sys.stderr)
        return 4


if __name__ == "__main__":
    sys.exit(main())
