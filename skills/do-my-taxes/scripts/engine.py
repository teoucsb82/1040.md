"""The tax math. No PDFs, no network, no guessing.

compute(ret) takes the return described in references/return-format.md and gives back
every form line, or raises Unsupported when the return is outside what this skill covers.
"""
import json
from datetime import date
from decimal import Decimal as D, ROUND_HALF_UP
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
STATUSES = ("single", "mfj", "hoh", "qss")

# Every question must be answered, and every answer must be false. Each one is a situation
# that needs a form this skill does not fill in yet.
SCREENING = {
    "self_employment_or_1099_work": "Self-employment or 1099 work (Schedules C and SE)",
    "sold_investments_or_property": "Sales of stock, crypto, a home or other property (Form 8949, Schedule D)",
    "retirement_or_social_security_income": "IRA, pension, 401(k) or Social Security income",
    "unemployment_or_state_payments": "Unemployment, paid family leave or other 1099-G income",
    "rental_or_k1_income": "Rental, royalty, partnership, trust or S corporation income",
    "other_income": "Other income: gambling, prizes, jury pay, canceled debt, alimony and so on",
    "taxable_state_refund": "State tax refund received in the year after itemizing the year before",
    "tax_exempt_interest": "Tax-exempt interest or exempt-interest dividends",
    "foreign_accounts_or_income": "Foreign bank accounts, foreign trusts or foreign income",
    "hsa": "Health savings account activity, including employer contributions (Form 8889)",
    "marketplace_insurance": "Marketplace health insurance (Form 1095-A, Form 8962)",
    "child_or_dependent_care": "Child or dependent care expenses or benefits (Form 2441)",
    "education_costs": "College tuition or student loan interest (Form 8863, Schedule 1)",
    "ira_or_other_adjustments": "Deductible IRA contributions, educator expenses or other Schedule 1 adjustments",
    "retirement_savers_credit": "Eligible for the saver's credit (Form 8880)",
    "energy_or_vehicle_credits": "Home energy or clean vehicle credits",
    "household_employee": "Paid a nanny or other household employee (Schedule H)",
    "unreported_tips": "Tips not reported to an employer (Form 4137)",
    "itin_or_no_work_ssn": "Someone on the return lacks a Social Security number valid for work",
    "nonresident_or_dual_status": "Nonresident or dual-status for any part of the year",
    "registered_domestic_partner": "In a registered domestic partnership",
    "identity_protection_pin_or_notice": "An IRS notice about this return, or a prior credit was disallowed (Form 8862)",
}

# Box 12 codes that change nothing else on a basic return.
BOX12_OK = {"C", "D", "E", "G", "S", "AA", "BB", "DD", "EE", "FF", "V"}


class InputError(Exception):
    """The return file is incomplete or inconsistent."""


class Unsupported(Exception):
    """The return needs a form or rule this skill does not handle."""


def load(year, name):
    path = SKILL / "data" / str(year) / f"{name}.json"
    if not path.exists():
        have = sorted(p.name for p in (SKILL / "data").iterdir() if p.is_dir())
        raise Unsupported(f"Tax year {year} is not supported yet. Available: {', '.join(have)}.")
    return json.loads(path.read_text(encoding="utf-8"), parse_float=D)


def money(x, what="amount"):
    if x in (None, ""):
        return D(0)
    if isinstance(x, bool):
        raise InputError(f"{what} should be a number, not {x}.")
    try:
        v = D(str(x).replace(",", "").replace("$", ""))
    except Exception:
        raise InputError(f"{what} is not a number: {x!r}") from None
    if not v.is_finite() or v < 0:
        raise InputError(f"{what} must be zero or more: {x!r}")
    return v


def dollars(x):
    return int(D(x).quantize(D(1), ROUND_HALF_UP))


def day(text, what):
    try:
        return date.fromisoformat(text)
    except (TypeError, ValueError):
        raise InputError(f"{what} must be a date like 1990-05-31.") from None


def by_status(table, status):
    return table.get(status, table.get("other"))


def flag(obj, key, where):
    v = obj.get(key)
    if not isinstance(v, bool):
        raise InputError(f"{where}.{key} must be true or false. Ask the taxpayer; don't guess.")
    return v


# ---------------------------------------------------------------- tax tables

def bracket_tax(amount, brackets):
    amount, tax = D(amount), D(0)
    for i, (start, rate) in enumerate(brackets):
        end = brackets[i + 1][0] if i + 1 < len(brackets) else None
        if amount > start:
            top = amount if end is None else min(amount, D(end))
            tax += (top - start) * D(rate) / 100
    return tax


def federal_tax(income, status, fed):
    """Tax Table under $100,000, Tax Computation Worksheet at or above it."""
    b = fed["brackets"][status]
    if income >= fed["tax_table_below"]:
        return dollars(bracket_tax(income, b))
    if income < 5:
        return 0
    if income < 25:
        low, width = (5, 10) if income < 15 else (15, 10)
    elif income < 3000:
        low, width = income // 25 * 25, 25
    else:
        low, width = income // 50 * 50, 50
    return dollars(bracket_tax(D(low) + D(width) / 2, b))


def california_tax(income, status, ca):
    """2025 California Tax Table up to $100,000, Tax Rate Schedules above it."""
    if income <= ca["tax_table_up_to"]:
        if income <= 50:
            return 0
        amount = D((income + 49) // 100 * 100)      # rows run 51-150, 151-250, ...
        if income > 99950:
            amount = D(99975)                       # the last row is 99,951-100,000
    else:
        amount = D(income)
    start, base, rate = [r for r in ca["brackets"][status] if amount > r[0]][-1]
    return dollars(D(base) + ((amount - start) * D(rate) / 100).quantize(D("0.01"), ROUND_HALF_UP))


def qualified_dividend_tax(taxable, preferential, status, fed):
    """Qualified Dividends and Capital Gain Tax Worksheet, Form 1040 line 16."""
    zero_top, fifteen_top = fed["capital_gain_thresholds"][status]
    l5 = max(0, taxable - preferential)
    l7 = min(taxable, zero_top)
    l9 = l7 - min(l5, l7)
    l10 = min(taxable, preferential)
    l12 = l10 - l9
    l16 = max(0, min(taxable, fifteen_top) - (l5 + l9))
    l17 = min(l12, l16)
    l20 = l10 - (l9 + l17)
    l23 = D(l17) * D("0.15") + D(l20) * D("0.20") + federal_tax(l5, status, fed)
    return min(dollars(l23), federal_tax(taxable, status, fed))


# ---------------------------------------------------------------- input checks

def check_input(ret, fed):
    status = ret.get("filing_status")
    if status == "mfs":
        raise Unsupported("Married filing separately is not supported. In community property states like "
                          "California it needs income split on Form 8958.")
    if status not in STATUSES:
        raise InputError(f"filing_status must be one of {', '.join(STATUSES)}.")
    screening = ret.get("screening") or {}
    missing = [k for k in SCREENING if not isinstance(screening.get(k), bool)]
    if missing:
        raise InputError("Unanswered screening questions: " + ", ".join(missing))
    hits = [SCREENING[k] for k in SCREENING if screening[k]]
    if hits:
        raise Unsupported("This return needs something this skill doesn't handle yet:\n- " + "\n- ".join(hits))

    people = {"taxpayer": ret.get("taxpayer") or {}}
    if status == "mfj":
        people["spouse"] = ret.get("spouse") or {}
    elif ret.get("spouse"):
        raise InputError("There is a spouse on the return but the filing status isn't mfj.")
    for who, p in people.items():
        for k in ("first", "last", "occupation"):
            if not p.get(k):
                raise InputError(f"{who}.{k} is missing.")
        p["_born"] = day(p.get("birth_date"), f"{who}.birth_date")
        for k in ("blind", "can_be_claimed_as_dependent"):
            flag(p, k, who)
    addr = ret.get("address") or {}
    for k in ("street", "city", "state", "zip"):
        if not addr.get(k):
            raise InputError(f"address.{k} is missing.")
    if not any(addr["state"] in g["states"] for g in fed["mail"]["groups"]):
        raise Unsupported("Only addresses in the 50 states and DC are supported.")
    flag(ret, "main_home_in_us_over_half_year", "return")
    flag(ret, "digital_assets", "return")
    if ret["digital_assets"]:
        raise Unsupported("Digital asset transactions need Form 8949 or extra income lines.")

    deps = ret.get("dependents") or []
    if len(deps) > 4:
        raise Unsupported("More than four dependents needs an extra statement.")
    for i, d in enumerate(deps, 1):
        for k in ("first", "last", "relationship"):
            if not d.get(k):
                raise InputError(f"dependent {i}: {k} is missing.")
        d["_born"] = day(d.get("birth_date"), f"dependent {i}: birth_date")
        if d["_born"].year > fed["year"]:
            raise InputError(f"dependent {i} was born after {fed['year']}.")
        for k in ("qualifying_child", "lived_with_you_over_half_year", "in_us", "full_time_student", "disabled"):
            flag(d, k, f"dependent {i}")
    if deps and any(p["can_be_claimed_as_dependent"] for p in people.values()):
        raise Unsupported("Someone who can be claimed as a dependent generally can't claim dependents. "
                          "This needs a closer look than this skill gives.")
    if status in ("hoh", "qss") and not deps and not ret.get("qualifying_person_name"):
        raise InputError(f"{status} needs a qualifying person: a dependent, or qualifying_person_name.")
    if status == "qss" and not any(d["qualifying_child"] for d in deps) and not ret.get("qualifying_person_name"):
        raise InputError("qss needs a dependent child, or qualifying_person_name.")

    w2s = ret.get("w2s") or []
    if not w2s:
        raise Unsupported("This version needs at least one W-2.")
    for i, w in enumerate(w2s, 1):
        name = f"W-2 #{i}"
        if w.get("owner") not in people:
            raise InputError(f"{name}: owner must be {' or '.join(people)}.")
        if not w.get("employer"):
            raise InputError(f"{name}: employer is missing.")
        for box in ("box1", "box2", "box3", "box4", "box5", "box6"):
            if box not in w:
                raise InputError(f"{name}: {box} is missing. Enter 0 if it's blank.")
        for box, why in (("box8", "allocated tips"), ("box10", "dependent care benefits"), ("box11", "nonqualified plans")):
            if money(w.get(box)):
                raise Unsupported(f"{name}: {box} ({why}) isn't supported.")
        bad = sorted(set(w.get("box12") or {}) - BOX12_OK)
        if bad:
            raise Unsupported(f"{name}: box 12 code {', '.join(bad)} isn't supported.")
        if w.get("statutory_employee"):
            raise Unsupported(f"{name}: statutory employees file Schedule C.")
    return status, people, deps, w2s


def check_w2s(w2s, status, fed, notes):
    base = fed["social_security_wage_base"]
    max_ss = D(base) * D("0.062")
    ss, medicare = {}, D(0)
    for i, w in enumerate(w2s, 1):
        name = f"W-2 #{i} ({w['employer']})"
        b = {k: money(w.get(k), f"{name} {k}") for k in ("box1", "box2", "box3", "box4", "box5", "box6", "box7")}
        want4, want6 = (b["box3"] + b["box7"]) * D("0.062"), b["box5"] * D("0.0145")
        if abs(want4 - b["box4"]) > 2:
            notes.append(f"{name}: box 4 is {b['box4']}, but 6.2% of boxes 3 and 7 is {want4:.2f}. Check for a typo.")
        if b["box5"] <= 200000 and abs(want6 - b["box6"]) > 2:
            notes.append(f"{name}: box 6 is {b['box6']}, but 1.45% of box 5 is {want6:.2f}. Check for a typo.")
        if b["box2"] > b["box1"]:
            raise InputError(f"{name}: tax withheld (box 2) is more than wages (box 1).")
        if b["box5"] > 200000:
            raise Unsupported(f"{name}: Medicare wages over $200,000 need Form 8959.")
        ss[w["owner"]] = ss.get(w["owner"], D(0)) + b["box4"]
        medicare += b["box5"]
    for who, total in ss.items():
        if total > max_ss + 1:
            raise Unsupported(f"Too much Social Security tax was withheld for the {who}. Claiming it back needs "
                              "Schedule 3, or a corrected W-2 if there was only one employer.")
    if medicare > by_status(fed["additional_medicare_threshold"], status):
        raise Unsupported("Medicare wages are high enough to need Form 8959 (Additional Medicare Tax).")


# ---------------------------------------------------------------- federal return

def schedule_1a(ret, agi, status, people, w2s, fed):
    r, x = fed["schedule_1a"], ret.get("extra_deductions") or {}
    L = {"1": agi, "2e": 0, "3": agi}

    def steps(over, per, up):
        whole, rest = divmod(max(0, over), 1000)
        return (whole + (1 if up and rest else 0)) * per

    tips = x.get("qualified_tips") or []
    wages = {}
    for w in w2s:
        wages[w["employer"]] = wages.get(w["employer"], D(0)) + money(w["box1"])
    total = D(0)
    for t in tips:
        if t.get("employer") not in wages:
            raise InputError("Each qualified_tips entry needs an employer that matches a W-2.")
        amt = money(t.get("amount"), "qualified tips")
        if amt > wages[t["employer"]]:
            raise InputError(f"Tips from {t['employer']} are more than the wages on that W-2.")
        total += amt
    if total:
        if len({t["employer"] for t in tips}) == 1 and len(tips) == 1:
            L["4a"], L["4b"] = dollars(total), 0
        else:
            L["4a"] = L["4b"] = 0
        L["4c"] = L["6"] = dollars(total)
        L["7"] = min(L["6"], r["tips_cap"])
        L["8"], L["9"] = agi, by_status(r["tips_overtime_phaseout"], status)
        L["10"] = max(0, agi - L["9"])
        if L["10"]:
            L["11"] = L["10"] // 1000
            L["12"] = steps(L["10"], 100, False)
        L["13"] = max(0, L["7"] - L.get("12", 0))

    overtime = money(x.get("qualified_overtime"), "qualified overtime")
    if overtime:
        if overtime + total > sum(wages.values()):
            raise InputError("Qualified overtime plus tips is more than total wages.")
        L["14a"] = L["14c"] = dollars(overtime)
        L["15"] = min(L["14c"], by_status(r["overtime_cap"], status))
        L["16"], L["17"] = agi, by_status(r["tips_overtime_phaseout"], status)
        L["18"] = max(0, agi - L["17"])
        if L["18"]:
            L["19"] = L["18"] // 1000
            L["20"] = steps(L["18"], 100, False)
        L["21"] = max(0, L["15"] - L.get("20", 0))

    loans = x.get("car_loans") or []
    if len(loans) > 2:
        raise Unsupported("More than two car loans needs an extra statement.")
    if loans:
        for tag, loan in zip("ab", loans):
            if len(str(loan.get("vin", ""))) != 17:
                raise InputError("Each car loan needs the 17-character VIN.")
            L[f"22{tag}_vin"] = loan["vin"].upper()
            L[f"22{tag}"] = dollars(money(loan.get("interest"), "car loan interest"))
        L["23"] = L["22a"] + L.get("22b", 0)
        L["24"] = min(L["23"], r["car_loan_cap"])
        L["25"], L["26"] = agi, by_status(r["car_loan_phaseout"], status)
        L["27"] = max(0, agi - L["26"])
        if L["27"]:
            L["29"] = steps(L["27"], 200, True)
            L["28"] = L["29"] // 200
        L["30"] = max(0, L["24"] - L.get("29", 0))

    cutoff = date.fromisoformat(fed["born_before_for_65"])
    seniors = [who for who, p in people.items() if p["_born"] < cutoff]
    if seniors:
        L["31"], L["32"] = agi, by_status(r["senior_phaseout"], status)
        L["33"] = max(0, agi - L["32"])
        if L["33"]:
            L["34"] = dollars(D(L["33"]) * D("0.06"))
        L["35"] = max(0, r["senior_amount"] - L.get("34", 0))
        for who, line in (("taxpayer", "36a"), ("spouse", "36b")):
            if who in seniors:
                L[line] = L["35"]
        L["37"] = L.get("36a", 0) + L.get("36b", 0)
    L["38"] = sum(L.get(k, 0) for k in ("13", "21", "30", "37"))
    return L if L["38"] else None


def schedule_8812(agi, status, deps, tax, earned, w2s, fed, eic=0):
    c = fed["child_credit"]
    born_after = date.fromisoformat(c["child_born_after"])
    kids = [d for d in deps if d["qualifying_child"] and d["_born"] > born_after]
    others = len(deps) - len(kids)
    for d in deps:
        d["_credit"] = "child" if any(d is k for k in kids) else "other"
    if not deps:
        return None
    L = {"1": agi, "2d": 0, "3": agi, "4": len(kids), "5": len(kids) * c["per_child"], "6": others,
         "7": others * c["per_other_dependent"]}
    L["8"] = L["5"] + L["7"]
    L["9"] = by_status(c["phaseout"], status)
    L["10"] = -(-max(0, agi - L["9"]) // 1000) * 1000
    L["11"] = dollars(D(L["10"]) * D("0.05"))
    L["12_yes"] = L["8"] > L["11"]
    if not L["12_yes"]:
        return L
    L["12"] = L["8"] - L["11"]
    L["13"] = tax                       # Credit Limit Worksheet A with no Schedule 3 credits
    L["14"] = min(L["12"], L["13"])
    L["16a"] = L["12"] - L["14"]
    if not L["16a"] or not kids:
        return L
    L["16b_count"] = len(kids)
    L["16b"] = len(kids) * c["refundable_per_child"]
    L["17"] = min(L["16a"], L["16b"])
    L["18a"] = earned
    L["19_yes"] = earned > c["earned_income_floor"]
    if L["19_yes"]:
        L["19"] = earned - c["earned_income_floor"]
    L["20"] = dollars(D(L.get("19", 0)) * D("0.15"))
    L["16b_big"] = L["16b"] >= 5100
    if not L["16b_big"] or L["20"] >= L["17"]:
        L["27"] = min(L["17"], L["20"])
        return L
    L["21"] = L["23"] = dollars(sum(money(w["box4"]) + money(w["box6"]) for w in w2s))
    L["22"], L["24"] = 0, eic
    L["25"] = max(0, L["23"] - L["24"])
    L["26"] = max(L["20"], L["25"])
    L["27"] = min(L["17"], L["26"])
    return L


def eic_table(amount, children, status, fed):
    """The printed EIC Table: $50 rows, each figured at its midpoint."""
    e = fed["eitc"]
    limit = by_status(e["limits"], status)[children]
    start = by_status(e["phaseout_starts"], status)[children]
    full, top = e["earned_income_amount"][children], e["maximum"][children]
    if amount <= 0 or amount >= limit:
        return 0
    low = amount // 50 * 50
    high = min(low + 50, limit)
    middle = D(low + high) / 2
    # A row that straddles the end of the phase-in or the start of the phaseout shows the full credit.
    credit = D(top) if high > full else D(e["rate"][children]) * middle / 100
    if low >= start:
        credit -= D(e["phaseout_rate"][children]) * (middle - start) / 100
    return max(0, dollars(credit))


def eic_children(ret, deps, people, year):
    """Everyone who passes the relationship, age, residency and joint return tests for the credit."""
    others = ret["eitc"].get("other_children")
    if not isinstance(others, list):
        raise InputError("eitc.other_children is missing. Ask about children who lived with the taxpayer but aren't "
                         "dependents on this return. Use [] only if there are none.")
    for i, c in enumerate(others, 1):
        for k in ("first", "last", "relationship"):
            if not c.get(k):
                raise InputError(f"eitc.other_children {i}: {k} is missing.")
        c["_born"] = day(c.get("birth_date"), f"eitc.other_children {i}: birth_date")
        if c["_born"].year > year:
            raise InputError(f"eitc.other_children {i} was born after {year}.")
        for k in ("lived_with_you_over_half_year", "in_us", "full_time_student", "disabled"):
            flag(c, k, f"eitc.other_children {i}")
    kids = []
    for c in [d for d in deps if d["qualifying_child"]] + others:
        age = year - c["_born"].year
        younger = any(c["_born"] > p["_born"] for p in people.values())
        c["_student_rule"] = younger and age < 24 and c["full_time_student"]
        c["_skip_4"] = younger and age < 19
        if (c["lived_with_you_over_half_year"] and c["in_us"]
                and (c["_skip_4"] or c["_student_rule"] or c["disabled"])):
            kids.append(c)
    return kids


def earned_income_credit(ret, agi, earned, investment, status, people, deps, fed, notes):
    """Form 1040 line 27a, following Steps 1 to 6 and Worksheet A in the instructions."""
    e = fed["eitc"]
    none = {"27a": 0, "27c": False, "children": []}
    limits = by_status(e["limits"], status)
    if investment > e["investment_income_limit"] or max(agi, earned) >= limits[3]:
        return none
    if not isinstance(ret.get("eitc"), dict):
        raise InputError("eitc is missing. Income is low enough that the earned income credit has to be checked.")
    if status != "mfj" and flag(ret["eitc"], "qualifying_child_of_another", "eitc"):
        return dict(none, **{"27c": True})
    kids = eic_children(ret, deps, people, fed["year"])
    if ret.get("qualifying_person_name") and not ret["eitc"]["other_children"] and ret["main_home_in_us_over_half_year"]:
        raise InputError("The qualifying child for this filing status isn't a dependent, but may still count for the "
                         "earned income credit. Add the child to eitc.other_children.")
    if not kids:
        if ret.get("married_but_lived_apart"):
            return none
        first, last = date.fromisoformat(e["childless_born_after"]), date.fromisoformat(e["childless_born_before"])
        if not any(first < p["_born"] < last for p in people.values()):
            return none
        if not ret["main_home_in_us_over_half_year"]:
            return dict(none, **{"27c": True})
        if status != "mfj" and people["taxpayer"]["can_be_claimed_as_dependent"]:
            return none
    n = min(len(kids), 3)
    if max(agi, earned) >= limits[n]:
        return none
    credit = eic_table(earned, n, status, fed)
    if credit and agi != earned and agi >= by_status(e["phaseout_starts"], status)[n]:
        credit = min(credit, eic_table(agi, n, status, fed))
    if not credit:
        return dict(none, **{"27c": True})
    shown = kids[:3]
    for c in shown:
        months = c.get("months_lived_with_you")
        if isinstance(months, bool) or not isinstance(months, int) or not 7 <= months <= 12:
            raise InputError(f"{c['first']}: months_lived_with_you must be a whole number from 7 to 12. "
                             "More than half the year but under 7 months counts as 7.")
        if c["_born"].year == fed["year"] and months != 12:
            raise InputError(f"{c['first']}: for a child born in {fed['year']}, months_lived_with_you is 12.")
    if shown:
        notes.append("You're claiming the earned income credit for a child. Keep school, medical or child care records "
                     "that show the child lived with you, because the IRS may ask for them.")
    return {"27a": credit, "27c": False, "children": shown}


def check_itemizing(ret, status, fed_std, w2s, fed):
    """Compare a rough itemized total with the standard deduction. Returns (federal, california) totals."""
    i = ret.get("possible_itemized_deductions")
    if not isinstance(i, dict):
        raise InputError("possible_itemized_deductions is missing. Ask about mortgage interest, property tax, "
                         "charity and large medical bills. Use {} only if there are none.")
    prop = money(i.get("property_and_vehicle_tax"))
    state_tax = sum((money(s.get("tax")) for w in w2s for s in w.get("state") or []), D(0))
    state_tax += money(i.get("other_state_income_tax"))
    core = sum(money(i.get(k)) for k in ("mortgage_interest", "charity", "medical_over_floor"))
    return dollars(core + min(D(fed["salt_cap"]), prop + state_tax)), dollars(core + prop)


def federal(ret, notes):
    fed = load(ret.get("tax_year"), "federal")
    status, people, deps, w2s = check_input(ret, fed)
    check_w2s(w2s, status, fed, notes)
    interest, dividends = ret.get("interest") or [], ret.get("dividends") or []
    for x in interest + dividends:
        if not x.get("payer"):
            raise InputError("Every interest and dividend entry needs a payer.")
    for d in dividends:
        if money(d.get("qualified")) > money(d.get("ordinary")):
            raise InputError(f"{d['payer']}: qualified dividends can't be more than ordinary dividends.")
        if money(d.get("foreign_tax_paid")):
            notes.append(f"{d['payer']}: foreign tax was paid. This skill doesn't claim the foreign tax credit, so the tax may be slightly high.")
        if money(d.get("section_199a")):
            notes.append(f"{d['payer']}: section 199A (REIT) dividends can give a small extra deduction on Form 8995 that this skill doesn't claim.")

    def total(items, key):
        return dollars(sum((money(x.get(key), key) for x in items), D(0)))

    F = {"1a": total(w2s, "box1")}
    F["1z"] = F["1a"]
    F["2b"], F["3a"], F["3b"] = total(interest, "amount"), total(dividends, "qualified"), total(dividends, "ordinary")
    F["7a"] = total(dividends, "capital_gain_distributions")
    F["9"] = F["1z"] + F["2b"] + F["3b"] + F["7a"]
    F["11a"] = F["11b"] = agi = F["9"]
    earned, investment = F["1z"], F["2b"] + F["3b"] + F["7a"]
    if agi > fed["max_agi_supported"]:
        raise Unsupported(f"Income over ${fed['max_agi_supported']:,} may involve the alternative minimum tax.")
    if investment and agi > by_status(fed["niit_threshold"], status):
        raise Unsupported("Investment income at this income level needs Form 8960 (net investment income tax).")
    claimed = any(p["can_be_claimed_as_dependent"] for p in people.values())
    if claimed and investment > fed["kiddie_tax_unearned_limit"]:
        raise Unsupported("A dependent with this much investment income may need Form 8615 (kiddie tax).")
    eic = earned_income_credit(ret, agi, earned, investment, status, people, deps, fed, notes)

    # Line 12e: standard deduction
    cutoff = date.fromisoformat(fed["born_before_for_65"])
    boxes = sum((p["_born"] < cutoff) + p["blind"] for p in people.values())
    std = fed["standard_deduction"][status]
    dep_base = None
    if claimed:
        m = fed["dependent_standard_deduction"]
        dep_base = earned + m["earned_income_add"] if earned > m["minimum"] - m["earned_income_add"] else m["minimum"]
        std = min(dep_base, std)
    F["12e"] = std + boxes * fed["extra_standard_deduction"][status]
    fed_item, ca_item = check_itemizing(ret, status, F["12e"], w2s, fed)
    if fed_item > F["12e"]:
        msg = f"Itemizing looks better: about ${fed_item:,} against a standard deduction of ${F['12e']:,}."
        if not ret.get("accept_standard_deduction"):
            raise Unsupported(msg + " This skill doesn't do Schedule A yet. The taxpayer may still choose the standard "
                              "deduction and pay more tax by setting accept_standard_deduction to true.")
        notes.append(msg + " You chose the standard deduction anyway.")

    s1a = schedule_1a(ret, agi, status, people, w2s, fed)
    F["13b"] = s1a["38"] if s1a else 0
    F["14"] = F["12e"] + F["13b"]
    F["15"] = max(0, F["11b"] - F["14"])
    pref = F["3a"] + F["7a"]
    F["16"] = (qualified_dividend_tax(F["15"], pref, status, fed) if pref else federal_tax(F["15"], status, fed))
    F["18"] = F["16"]
    s8812 = schedule_8812(agi, status, deps, F["18"], earned, w2s, fed, eic["27a"])
    F["19"] = (s8812 or {}).get("14", 0)
    F["21"] = F["19"]
    F["22"] = max(0, F["18"] - F["21"])
    F["23"] = 0
    F["24"] = F["22"]
    F["25a"] = total(w2s, "box2")
    F["25b"] = total(interest + dividends, "federal_withheld")
    F["25d"] = F["25a"] + F["25b"]
    F["26"] = dollars(money((ret.get("estimated_payments") or {}).get("federal"), "estimated payments"))
    F["27a"] = eic["27a"]
    F["28"] = (s8812 or {}).get("27", 0)
    F["32"] = F["27a"] + F["28"]
    F["33"] = F["25d"] + F["26"] + F["32"]
    F["34"] = F["35a"] = max(0, F["33"] - F["24"])
    F["37"] = max(0, F["24"] - F["33"])
    if F["37"] >= 1000:
        notes.append("You owe $1,000 or more in federal tax, so the IRS may add an underpayment penalty. Line 38 is left blank and the IRS will bill you if one applies.")

    sb = None
    if F["2b"] > fed["schedule_b_threshold"] or F["3b"] > fed["schedule_b_threshold"]:
        if len(interest) > 14 or len(dividends) > 15:
            raise Unsupported("Too many payers to fit on one Schedule B.")
        sb = {"interest": [(x["payer"], dollars(money(x.get("amount")))) for x in interest],
              "dividends": [(x["payer"], dollars(money(x.get("ordinary")))) for x in dividends],
              "2": F["2b"], "4": F["2b"], "6": F["3b"]}
    return {"status": status, "people": people, "deps": deps, "w2s": w2s, "data": fed, "f1040": F, "s1a": s1a,
            "s8812": s8812, "eic": eic, "sb": sb, "earned": earned, "investment": investment, "claimed": claimed,
            "dependent_deduction_base": dep_base, "ca_itemized": ca_item, "interest": interest, "dividends": dividends}


# ---------------------------------------------------------------- California return

def california(ret, fd, notes):
    ca = load(ret["tax_year"], "california")
    q, status, people, deps = ret["california"], fd["status"], fd["people"], fd["deps"]
    if not flag(q, "full_year_resident", "california"):
        raise Unsupported("Part-year residents and nonresidents file Form 540NR.")
    if not flag(q, "full_year_health_coverage", "california"):
        raise Unsupported("Anyone without health coverage all year needs form FTB 3853 for an exemption or penalty.")
    if flag(q, "other_state_credits", "california"):
        raise Unsupported("California credits other than the renter's credit aren't supported.")
    if len(deps) > 3:
        raise Unsupported("More than three dependents needs an extra statement with Form 540.")
    F, agi = fd["f1040"], fd["f1040"]["11b"]
    state_wages = withheld = D(0)
    for i, w in enumerate(fd["w2s"], 1):
        rows = w.get("state") or []
        if [s for s in rows if s.get("state") != "CA"] or not rows:
            raise Unsupported(f"W-2 #{i} must show California, and only California, in boxes 15 to 17.")
        wages = sum(money(s.get("wages")) for s in rows)
        if abs(wages - money(w["box1"])) > 1:
            raise Unsupported(f"W-2 #{i}: California wages (box 16) don't match federal wages (box 1), so Schedule CA "
                              "needs an adjustment this skill doesn't make.")
        state_wages += wages
        withheld += sum(money(s.get("tax")) for s in rows)
    withheld += sum(money(x.get("california_withheld")) for x in fd["interest"] + fd["dividends"])
    limit = ca["caleitc_income_limit"]
    adult = any(ca["year"] - p["_born"].year >= 18 for p in people.values())
    if fd["earned"] <= limit and agi <= limit and not fd["claimed"] and (deps or adult):
        raise Unsupported(f"Income is ${limit:,} or less, so this return may qualify for the California earned income "
                          "credit (form FTB 3514), which this skill doesn't calculate yet. CalFile does, for free: ftb.ca.gov/calfile.")

    treasury = dollars(sum(money(x.get("us_treasury")) for x in fd["interest"]))
    for x in fd["interest"]:
        if money(x.get("us_treasury")) > money(x.get("amount")):
            raise InputError(f"{x['payer']}: us_treasury can't be more than the total interest.")
    L = {}
    n = 2 if status in ("mfj", "qss") else 1
    if fd["claimed"]:
        n = 1 if status == "mfj" and not all(p["can_be_claimed_as_dependent"] for p in people.values()) else 0
    cutoff = date.fromisoformat(ca["born_before_for_65"])
    ok = [p for p in people.values() if not p["can_be_claimed_as_dependent"]]
    L["6"] = fd["claimed"]
    L["7n"], L["8n"], L["9n"], L["10n"] = n, sum(p["blind"] for p in ok), sum(p["_born"] < cutoff for p in ok), len(deps)
    per, dep = ca["personal_exemption"], ca["dependent_exemption"]
    for k in "789":
        L[k] = L[f"{k}n"] * per
    L["10"] = L["10n"] * dep
    L["11"] = L["7"] + L["8"] + L["9"] + L["10"]
    L["12"] = dollars(state_wages)
    L["13"], L["14"] = agi, treasury
    L["15"] = L["13"] - L["14"]
    L["16"] = 0
    L["17"] = L["15"]
    std = ca["standard_deduction"][status]
    if fd["claimed"]:
        std = min(std, max(ca["dependent_minimum_deduction"], fd["dependent_deduction_base"]))
    L["18"] = std
    if fd["ca_itemized"] > std:
        msg = f"Itemizing looks better for California: about ${fd['ca_itemized']:,} against a standard deduction of ${std:,}."
        if not q.get("accept_standard_deduction"):
            raise Unsupported(msg + " This skill doesn't do California itemizing yet. The taxpayer may still choose the "
                              "standard deduction by setting california.accept_standard_deduction to true.")
        notes.append(msg + " You chose the standard deduction anyway.")
    L["19"] = max(0, L["17"] - std)
    L["31"] = california_tax(L["19"], status, ca)
    L["31_table"] = L["19"] <= ca["tax_table_up_to"]
    credit, p = L["11"], ca["exemption_phaseout"]
    if agi > p[status]:
        steps = -(-(agi - p[status]) // p["step"])
        e = steps * p["per_step"]
        credit = (max(0, L["7"] + L["8"] + L["9"] - e * (L["7n"] + L["8n"] + L["9n"]))
                  + max(0, L["10"] - e * L["10n"]))
    L["32"] = credit
    L["33"] = max(0, L["31"] - credit)
    L["35"] = L["33"]
    cap, amount = ca["renters_credit"][status]
    L["46"] = amount if flag(q, "qualifies_for_renters_credit", "california") and L["17"] <= cap else 0
    if q["qualifies_for_renters_credit"] and not L["46"]:
        notes.append(f"Income is over ${cap:,}, so there's no California renter's credit.")
    L["47"] = L["46"]
    L["48"] = max(0, L["35"] - L["47"])
    L["64"] = L["48"]
    L["71"] = dollars(withheld)
    L["72"] = dollars(money((ret.get("estimated_payments") or {}).get("california")))
    L["78"] = L["71"] + L["72"]
    if q.get("use_tax") is None:
        raise InputError("california.use_tax is missing. Enter 0 if no use tax is owed.")
    L["91"] = dollars(money(q["use_tax"], "use tax"))
    L["93"] = max(0, L["78"] - L["91"])
    L["94"] = max(0, L["91"] - L["78"])
    L["95"], L["96"] = L["93"], 0
    L["97"] = max(0, L["95"] - L["64"])
    L["99"] = L["97"]
    L["100"] = max(0, L["64"] - L["95"])
    L["111"] = 0 if L["99"] else L["94"] + L["100"]
    L["114"] = L["111"]
    L["115"] = L["99"]
    if L["100"] >= 500 and D(L["71"]) < D(L["64"]) * D("0.9"):
        notes.append("California may add an underpayment penalty. Line 113 is left blank and the state will bill you if one applies.")
    sca = None
    if treasury:
        sca = {"1a": F["1a"], "1z": F["1z"], "2b": F["2b"], "2b_B": treasury, "3a": F["3a"], "3b": F["3b"], "7a": F["7a"],
               "10": F["9"], "10_B": treasury, "27": F["9"], "27_B": treasury}
    return {"data": ca, "f540": L, "sca": sca, "attach_federal": bool(fd["s1a"] or fd["s8812"] or fd["eic"]["children"])}


def compute(ret):
    """Returns {federal, california, california_stop, notes}. A California problem doesn't block the federal return."""
    notes = []
    fd = federal(ret, notes)
    result = {"federal": fd, "california": None, "california_stop": None, "notes": notes}
    if ret["address"]["state"] == "CA" and "california" not in ret:
        raise InputError("This is a California address but there's no california section in the return file.")
    if (ret.get("california") or {}).get("include", bool(ret.get("california"))):
        try:
            result["california"] = california(ret, fd, notes)
        except Unsupported as e:
            result["california_stop"] = str(e)
    return result
