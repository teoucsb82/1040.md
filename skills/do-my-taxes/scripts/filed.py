#!/usr/bin/env python3
"""Check a return that was already filed, or prepared somewhere else, against one worked out from the documents. Changes nothing.

  python3 filed.py return.json filed.json

return.json is built from the taxpayer's own documents. filed.json holds the lines on the other return.
The formats are in references/check-or-amend.md. To write an amended return: prepare.py return.json --amend filed.json --out FOLDER
"""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine  # noqa: E402
from common import InputError, Unsupported, day, flag, money  # noqa: E402

LINES = {
    "1a": "Wages", "1e": "Taxable child care benefits", "1z": "Total wages", "2a": "Tax-exempt interest", "4a": "IRA money, total", "4b": "IRA money, taxable", "5a": "Pensions, total", "5b": "Pensions, taxable",
    "6a": "Social Security, total", "6b": "Social Security, taxable", "2b": "Taxable interest", "3a": "Qualified dividends", "3b": "Ordinary dividends", "7a": "Capital gain or loss",
    "8": "Other income, from Schedule 1", "9": "Total income", "10": "Adjustments, from Schedule 1", "11a": "Adjusted gross income",
    "12e": "Standard or itemized deduction", "13a": "Qualified business income deduction", "13b": "Schedule 1-A deductions", "14": "Total deductions",
    "15": "Taxable income", "16": "Tax", "17": "Schedule 2, line 3", "18": "Tax plus Schedule 2, line 3", "19": "Child and dependent credits", "20": "Schedule 3, line 8", "21": "Total credits",
    "22": "Tax after credits", "23": "Other taxes", "24": "Total tax", "25a": "Withheld, W-2", "25b": "Withheld, 1099", "25c": "Withheld, other",
    "25d": "Total withheld", "26": "Estimated payments", "27a": "Earned income credit", "28": "Additional child tax credit", "29": "Refundable education credit", "31": "Schedule 3, line 15",
    "32": "Refundable credits", "33": "Total payments", "34": "Overpaid", "37": "Amount owed"}
CAN_BE_NEGATIVE = {"7a", "8", "9", "11a"}
# (line, how the form says to get it, in words)
SUMS = (
    ("11a", lambda v: v["9"] - v["10"], ("9", "10"), "line 9 minus line 10"),
    ("18", lambda v: v["16"] + v["17"], ("16", "17"), "lines 16 and 17 added up"),
    ("21", lambda v: v["19"] + v["20"], ("19", "20"), "lines 19 and 20 added up"),
    ("14", lambda v: v["12e"] + v["13a"] + v["13b"], ("12e", "13a", "13b"), "lines 12e, 13a and 13b added up"),
    ("15", lambda v: max(0, v["11a"] - v["14"]), ("11a", "14"), "line 11a minus line 14"),
    ("22", lambda v: max(0, v["18"] - v["21"]), ("18", "21"), "line 18 minus line 21"),
    ("24", lambda v: v["22"] + v["23"], ("22", "23"), "lines 22 and 23 added up"),
    ("33", lambda v: v["25d"] + v["26"] + v["32"], ("25d", "26", "32"), "lines 25d, 26 and 32 added up"),
    ("34", lambda v: max(0, v["33"] - v["24"]), ("33", "24"), "line 33 minus line 24"))


def load(filed, ret):
    """The filed lines as whole dollars."""
    if not isinstance(filed, dict) or not isinstance(filed.get("lines"), dict):
        raise InputError("filed.json needs a \"lines\" object, such as {\"11a\": 58000}.")
    if ret["tax_year"] != 2025:
        raise Unsupported("Only 2025 returns can be checked line by line or amended so far.")
    if filed.get("tax_year") != ret["tax_year"]:
        raise InputError("filed.json and return.json are for different tax years.")
    unknown = sorted(set(filed["lines"]) - set(LINES))
    if unknown:
        raise InputError(f"filed.json has lines this skill can't compare: {', '.join(unknown)}. Leave them out and look at them by hand.")
    out = {}
    for line, value in filed["lines"].items():
        minus = isinstance(value, (int, float)) and not isinstance(value, bool) and value < 0
        if minus and line not in CAN_BE_NEGATIVE:
            raise InputError(f"Line {line} can't be negative.")
        n = engine.dollars(money(-value if minus else value, f"line {line}"))
        out[line] = -n if minus else n
    return out


def bad_sums(v):
    """Places where the filed return doesn't add up by itself."""
    v = dict(v)
    if all(n in v for n in ("12e", "13a", "13b")):
        v.setdefault("14", v["12e"] + v["13a"] + v["13b"])
    if "18" in v and "21" in v:
        v.setdefault("22", max(0, v["18"] - v["21"]))
    return [f"Line {line} is {engine_amount(v[line])}, but {words} is {engine_amount(rule(v))}."
            for line, rule, needs, words in SUMS if line in v and all(n in v for n in needs) and rule(v) != v[line]]


def engine_amount(n):
    return f"-${-n:,}" if n < 0 else f"${n:,}"


def amend(ret, fd, filed, today):
    """Every amount on Form 1040-X, by line. Lines with three columns hold (A, B, C)."""
    v, F, x = load(filed, ret), fd["f1040"], filed.get("amend")
    if not isinstance(x, dict):
        raise InputError("filed.json needs an \"amend\" section. See references/check-or-amend.md.")
    need = ("11a", "12e", "13a", "13b", "15", "18", "21", "23", "24", "25d", "26", "27a", "28", "32", "33", "34")
    missing = [n for n in need if n not in v]
    if missing:
        raise InputError(f"Amending needs these lines from the filed return, with 0 for blank ones: {', '.join(missing)}.")
    v.setdefault("14", v["12e"] + v["13a"] + v["13b"])
    v.setdefault("22", max(0, v["18"] - v["21"]))
    wrong = bad_sums(v)
    if wrong:
        raise InputError("The filed lines don't add up, so check them against the return: " + " ".join(wrong))
    for n in ("29", "31"):
        v.setdefault(n, 0)
    if v["32"] != v["27a"] + v["28"] + v["29"] + v["31"]:
        raise InputError("Line 32 on the filed return should be lines 27a, 28, 29 and 31 added up. Enter lines 29 and 31 if they aren't blank. An adoption credit on line 30 isn't covered.")
    s3 = {n: 0 for n in ("9", "11")}
    if v["31"]:
        given = x.get("schedule_3")
        if not isinstance(given, dict):
            raise InputError("amend.schedule_3 is missing. Give lines 9 (premium credit) and 11 (extra Social Security tax) from the filed Schedule 3.")
        s3 = {n: engine.dollars(money(given.get(n), f"amend.schedule_3 line {n}")) for n in s3}
        if sum(s3.values()) != v["31"]:
            raise Unsupported("The filed Schedule 3 has payments or credits besides lines 9 and 11. Amending those isn't covered.")
    now = fd["s3"] or {"9": 0, "11": 0}
    if flag(x, "applied_to_next_year", "amend"):
        raise Unsupported("Part of the original refund was applied to the next year's tax. Amending that isn't covered.")
    due, sent = day(fd["data"]["due_date"], "due_date"), day(x.get("filed_on"), "amend.filed_on")
    if sent > today:
        raise InputError("amend.filed_on is in the future.")
    if today <= due:
        raise Unsupported(f"The return isn't due until {due}. A corrected return sent before then follows different rules, so ask a tax professional.")
    why = (x.get("explanation") or "").strip()
    if len(why) < 20:
        raise InputError("amend.explanation must say what changed and why, in the taxpayer's own words.")
    if "paid" not in x:
        raise InputError("amend.paid is missing. It's what they paid with the original return or later, without penalties and interest. Enter 0 if nothing.")
    before = x.get("dependents") or {}
    if any(isinstance(before.get(k), bool) or not isinstance(before.get(k), int) for k in ("children", "others")):
        raise InputError("amend.dependents needs \"children\" (who lived with them over half the year) and \"others\", as counted on the filed return.")

    L = {}

    def row(line, a, c):
        L[line] = (a, c - a, c)
    row("1", v["11a"], F["11a"])
    row("2", v["12e"], F["12e"])
    row("3", v["11a"] - v["12e"], F["11a"] - F["12e"])
    row("4a", v["13a"], F.get("13a", 0))
    row("4b", v["13b"], F.get("13b", 0))
    row("5", v["11a"] - v["14"], F["15"])           # column A may be below zero, as the instructions say
    row("6", v["18"], F["18"])
    row("7", v["21"], F["21"])
    row("8", v["22"], F["22"])
    row("10", v["23"], F["23"])
    row("11", v["24"], F["24"])
    row("12", v["25d"] + s3["11"], F["25d"] + now["11"])
    row("13", v["26"], F["26"])
    row("14", v["27a"], F["27a"])
    row("15", v["28"] + v["29"] + s3["9"], F["28"] + F["29"] + now["9"])
    L["16"] = engine.dollars(money(x["paid"], "amend.paid"))
    L["17"] = sum(L[n][2] for n in ("12", "13", "14", "15")) + L["16"]
    L["18"] = v["34"]
    L["19"] = L["17"] - L["18"]
    gap = L["11"][2] - L["19"]
    L["20"], L["21"] = max(0, gap), max(0, -gap)
    children = sum(bool(d["qualifying_child"] and d["lived_with_you_over_half_year"]) for d in fd["deps"])
    row("25", before["children"], children)
    row("27", before["others"], len(fd["deps"]) - children)
    if not any(L[n][1] for n in L if isinstance(L[n], tuple)) and not gap:
        raise InputError("Nothing changed between the filed return and this one, so there's nothing to amend.")
    F_gain = fd["sd"] or F["3a"] or F["7a"] > 0
    L["method"] = "QDCGTW" if F_gain and (F["3a"] or F["7a"] > 0) else "Table" if F["15"] < fd["data"]["tax_table_below"] else "TCW"
    start = max(sent, due)
    last = date(start.year + 3, start.month, min(start.day, 28) if (start.month, start.day) == (2, 29) else start.day)
    return {"lines": L, "credits_from": {n for n, a, b in (("8812", v["28"], F["28"]), ("8863", v["29"], F["29"]), ("8962", s3["9"], now["9"])) if a or b}, "why": why, "refund_deadline": last, "changed_since": flag(x, "changed_since_filing", "amend")}


def report(ret, filed, today):
    result = engine.compute(ret)
    F, v = result["federal"]["f1040"], load(filed, ret)
    print(f"{'Line':<42}{'Other return':>14}{'From documents':>16}{'Difference':>13}")
    gaps = []
    for line in LINES:
        if line not in v:
            continue
        ours = F.get(line) or 0
        if line in ("4a", "5a") and line not in F:     # left blank when it equals the taxable part, but some software fills it in
            ours = v[line] if v[line] == F[line[0] + "b"] else ours
        gap = v[line] - ours
        print(f"{line + ' ' + LINES[line]:<42}{v[line]:>14,}{ours:>16,}{f'{gap:+,}' if gap else 'same':>13}")
        if gap:
            gaps.append(line)
    print()
    for text in bad_sums(v):
        print(f"DOESN'T ADD UP: {text}")
    print(f"Lines that differ: {', '.join(gaps)}. Start with the first one, because the later ones follow from it." if gaps
          else "Every line entered matches.")
    if "24" in v and v["24"] != F["24"]:
        less = v["24"] < F["24"]
        print(f"The other return shows ${abs(v['24'] - F['24']):,} {'less' if less else 'more'} total tax than the documents do.")
    for state, why in result["state_stops"].items():
        print(f"{state} wasn't checked: {why}")
    for n in result["notes"]:
        print("Note: " + n)
    print("\nA match only means both returns say the same thing about these documents. It can't find income nobody mentioned, "
          "or show that a deduction can be proved.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("return_file")
    ap.add_argument("filed_file")
    a = ap.parse_args()
    try:
        from prepare import stop_if_private
        ret, filed = (json.loads(Path(p).read_text(encoding="utf-8")) for p in (a.return_file, a.filed_file))
        stop_if_private(ret)
        stop_if_private(filed)
        report(ret, filed, date.today())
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
