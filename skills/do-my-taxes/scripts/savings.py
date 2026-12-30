#!/usr/bin/env python3
"""Look over a return for savings it may be missing. Changes nothing.

  python3 savings.py return.json

It works out what more deductions would be worth by running the return again, lists questions this return raises,
and names savings this skill can't put on a return. Everything here is a question for the taxpayer, never an answer.
"""
import argparse
import copy
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine  # noqa: E402
from common import InputError, Unsupported, day  # noqa: E402

STEP = 1000             # big enough that tax table rounding doesn't matter


def balance(result):
    """What the taxpayer gets back, or minus what they owe, in total."""
    F, cd = result["federal"]["f1040"], result["california"]
    return F["34"] - F["37"] + (cd["f540"]["115"] - cd["f540"]["111"] if cd else 0) + sum(st["refund"] - st["owed"] for st in result["states"].values())


def what_if(ret, result, change):
    """How much better off they are after a change, or None if the return can't be worked out that way."""
    r = copy.deepcopy(ret)
    change(r)
    try:
        return balance(engine.compute(r)) - balance(result)
    except (InputError, Unsupported):
        return None


def worth(ret, result):
    """[(what, dollars saved by STEP more of it)]"""
    out = []

    def itemized(key):
        def change(r):
            r["itemized_deductions"][key] = float(r["itemized_deductions"].get(key) or 0) + STEP
        return change

    for key, name in (("charity_cash", "gifts to charity"), ("real_estate_tax", "property tax"), ("medical_expenses", "medical bills")):
        out.append((name, what_if(ret, result, itemized(key))))
    for i, b in enumerate(ret.get("businesses") or []):
        def expense(r, i=i):
            r["businesses"][i].setdefault("other_expenses", []).append({"description": "Test", "amount": STEP})
        out.append((f"expenses for {b['what']}", what_if(ret, result, expense)))
    return [(n, x) for n, x in out if x is not None]


def questions(ret, result, today):
    """Questions this return raises. (question, why)"""
    fd, year = result["federal"], ret["tax_year"]
    out, item, extra = [], ret.get("itemized_deductions") or {}, ret.get("extra_deductions") or {}

    def ask(q, why):
        out.append((q, why))

    if any(s["state"] == "CA" and "disability_insurance" not in s for w in fd["w2s"] for s in w.get("state") or []):
        ask("Does W-2 box 14 show CASDI or SDI?", "It counts as state income tax when itemizing. Put it in disability_insurance.")
    if any(engine.money(w.get("box7")) for w in fd["w2s"]) and not extra.get("qualified_tips"):
        ask("The W-2 shows tips. Were they voluntary, in a job on the IRS list?", "26 USC 224. Up to the limit, they aren't taxed.")
    if fd["w2s"] and not extra.get("qualified_overtime"):
        ask("Were they paid overtime?", "26 USC 225. The extra pay above the regular rate may be deductible.")
    if not extra.get("car_loans"):
        ask("Are they paying off a new car bought after 2024?", "26 USC 163(h)(4). The interest may be deductible if it was assembled in the US.")
    if fd["status"] == "single" and any(d.get("qualifying_child") for d in ret.get("dependents") or []):
        ask("Did they pay more than half the cost of the home?", "26 USC 2(b). Head of household has lower tax than single.")
    if not item.get("charity_cash") and not item.get("charity_noncash"):
        ask("Did they give money or goods to charity?", "26 USC 170. Look through bank records and payroll deductions." if year < 2026 else
            "26 USC 170(p). From 2026, some cash gifts count even without itemizing.")
    if not item.get("mortgage_interest"):
        ask("Do they have a mortgage?", "26 USC 163(h). Form 1098 shows the interest.")
    if not item.get("real_estate_tax") and not item.get("personal_property_tax"):
        ask("Did they pay property tax, or a car registration fee based on value?", "26 USC 164.")
    if any(engine.money(s.get("proceeds")) and not engine.money(s.get("correct_cost", s.get("cost"))) for s in ret.get("sales") or []):
        ask("A sale shows a cost of zero. What did it really cost?", "The whole price is being taxed. Shares from work often have this mistake.")
    due = day(fd["data"]["due_date"], "due_date")
    late = f" Too late for {year} if they didn't." if today > due else f" It can still be done until {due:%B} {due.day}, {due.year}."
    adjust = ret["adjustments"]
    if not adjust.get("ira") and fd["earned"] > 0:
        ask("Did they put money into a traditional IRA?" + late, "26 USC 219. It may be deductible, depending on income and any plan at work.")
    if not ret["hsa"]:
        ask("Do they have a high-deductible health plan?" + late, "26 USC 223. Money put into a health savings account is deductible, even without itemizing.")
    if not adjust.get("student_loan_interest"):
        ask("Did they pay interest on a student loan?", "26 USC 221. Form 1098-E shows it.")
    if not adjust.get("educator_expenses"):
        ask("Did anyone work in a school and buy their own supplies?", "26 USC 62(a)(2)(D). It takes 900 hours a year in kindergarten to grade 12.")
    if not ret["education"] and not fd["claimed"]:
        ask("Did they, a spouse or a dependent pay for college or a course for job skills?", "26 USC 25A. Form 1098-T shows it. Part of the credit can come back even with no tax.")
    if not ret["care"] and any(year - d["_born"].year <= 13 for d in fd["deps"]):
        ask("Did they pay for child care, day camp or after-school care so they could work?", "26 USC 21.")
    if not ret["marketplace"]:
        ask("Did anyone have insurance from HealthCare.gov or a state exchange?", "26 USC 36B. Form 1095-A shows it. If help was paid ahead, the form is required.")
    if fd["sd"] and fd["f1040"]["7a"] > 0:
        ask("Is there a loss left over from an earlier year?", "26 USC 1212(b). It goes in capital_loss_carryover.")
    for b in ret.get("businesses") or []:
        what = b["what"]
        if not b.get("vehicle"):
            ask(f"{what}: did they drive for it?", "26 USC 162. A mileage log is needed (26 USC 274(d)).")
        if not b.get("home_office"):
            ask(f"{what}: is part of the home used only for it?", "26 USC 280A(c).")
        spent = b.get("expenses") or {}
        missing = [k.replace("_", " ") for k in ("advertising", "commissions_and_fees", "legal_and_professional", "supplies", "utilities") if not spent.get(k)]
        if missing:
            ask(f"{what}: nothing is entered for {', '.join(missing)}. Is that right?", "26 USC 162. Phone and internet count for the business part.")
    return out


def not_covered(ret, result, today):
    """Savings that need a form this skill doesn't have. (idea, source, when)"""
    fd = result["federal"]
    due, year = day(fd["data"]["due_date"], "due_date"), ret["tax_year"]
    open_still = f"Can still be done for {year} until {due:%B} {due.day}, {due.year}." if today <= due else f"Too late for {year}."
    out = []
    if ret.get("businesses"):
        out += [("Health insurance they bought themselves while self-employed", "26 USC 162(l)", ""),
                ("Retirement plan for the self-employed (SEP)", "26 USC 404(h) and 408(k)",
                 "The deadline is the return's due date, including an extension.")]
    if any(engine.money(d.get("foreign_tax_paid")) for d in ret.get("dividends") or []):
        out.append(("Credit for foreign tax on a 1099-DIV", "26 USC 901", ""))
    return out + [(x["what"], x["source"], x["when"]) for x in fd["data"]["home_and_car_credits"]]


def report(ret, today):
    result = engine.compute(copy.deepcopy(ret))         # compute() adds its own notes to the return
    fd = result["federal"]
    year, waiting = ret["tax_year"], fd["data"].get("estimate_only")
    if waiting:
        print(f"ESTIMATE for {year}. {waiting['why']}\n")
    total, standard = fd["sa"]["17"], fd["f1040"]["12e"]
    if fd["itemized"]:
        print(f"Federal: itemizing, with ${total:,} of deductions.")
    else:
        print(f"Federal: taking the ${standard:,} standard deduction. Itemized deductions come to ${total:,}, so itemizing "
              f"starts to help after ${standard - total:,} more.")
    print(f"\nWhat ${STEP:,} more would save, federal and state together:")
    for name, saved in worth(ret, result):
        print(f"  {name}: ${saved:,}")
    print("\nAsk about these:")
    for q, why in questions(ret, result, today):
        print(f"  - {q} {why}")
    print("\nThis skill can't put these on a return. If one applies, a tax professional or other software may save them money:")
    for what, source, when in not_covered(ret, result, today):
        print(f"  - {what} ({source}). {when}".rstrip())
    if today.year == year:
        print(f"\nBefore December 31, {year}: gifts to charity, property tax that's already billed, business purchases, and selling investments "
              "at a loss only count this year if they happen by then. Buying the same investment back within 30 days cancels the loss (26 USC 1091).")
    print("\nThis list isn't complete. Never enter a deduction without a record of it.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("return_file")
    a = ap.parse_args()
    try:
        from prepare import stop_if_private
        ret = json.loads(Path(a.return_file).read_text(encoding="utf-8"))
        stop_if_private(ret)
        report(ret, date.today())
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
