"""The tax math. No PDFs, no network, no guessing.

compute(ret) takes the return described in references/return-format.md and gives back
every form line, or raises Unsupported when the return is outside what this skill covers.
"""
import sys
from datetime import date
from decimal import Decimal as D, ROUND_HALF_UP
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import business  # noqa: E402
import credits  # noqa: E402
import income  # noqa: E402
from common import SKILL, InputError, Unsupported, by_status, day, dollars, flag, load, money  # noqa: E402,F401

STATUSES = ("single", "mfj", "hoh", "qss")

# Every question must be answered, and every answer must be false. Each one is a situation
# that needs a form this skill does not fill in yet.
SCREENING = {
    "sold_home_or_special_property": "Sales of a home, collectibles, business property, futures, or shares from incentive stock options",
    "rental_or_k1_income": "Rental, royalty, partnership, trust or S corporation income",
    "other_income": "Other income: gambling, prizes, jury pay, canceled debt, alimony and so on",
    "foreign_accounts_or_income": "Foreign bank accounts, foreign trusts or foreign income",
    "other_adjustments": "Self-employed health insurance or retirement plans, alimony paid, an early withdrawal penalty from a bank, or military moving costs",
    "retirement_account_penalty": "A missed required withdrawal, too much put into a retirement account, or a taxable 529, Coverdell or ABLE withdrawal (Form 5329)",
    "energy_or_vehicle_credits": "Home energy or clean vehicle credits",
    "household_employee": "Paid a nanny or other household employee (Schedule H)",
    "unreported_tips": "Tips not reported to an employer (Form 4137)",
    "itin_or_no_work_ssn": "Someone on the return lacks a Social Security number valid for work",
    "nonresident_or_dual_status": "Nonresident or dual-status for any part of the year",
    "registered_domestic_partner": "In a registered domestic partnership",
    "identity_protection_pin_or_notice": "An IRS notice about this return, or a prior credit was disallowed (Form 8862)",
}

# Box 12 codes that change nothing else on a basic return.
BOX12_OK = {"C", "D", "E", "G", "S", "AA", "BB", "DD", "EE", "FF", "V", "W"}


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
        if fed["year"] >= 2026 and not flag(p, "citizen_or_authorized_to_work", who):
            raise Unsupported("Form 1040 now asks whether each person is a US citizen, a national or authorized to work here. A \"no\" can change "
                              "which credits are allowed, and this skill doesn't handle that.")
    addr = ret.get("address") or {}
    for k in ("street", "city", "state", "zip"):
        if not addr.get(k):
            raise InputError(f"address.{k} is missing.")
    if not any(addr["state"] in g["states"] for g in fed["mail"]["groups"]):
        raise Unsupported("Only addresses in the 50 states and DC are supported.")
    flag(ret, "main_home_in_us_over_half_year", "return")
    flag(ret, "digital_assets", "return")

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
    income.check_present(ret)
    credits.check_present(ret)
    for i, w in enumerate(w2s, 1):
        name = f"W-2 #{i}"
        if w.get("owner") not in people:
            raise InputError(f"{name}: owner must be {' or '.join(people)}.")
        if not w.get("employer"):
            raise InputError(f"{name}: employer is missing.")
        for box in ("box1", "box2", "box3", "box4", "box5", "box6"):
            if box not in w:
                raise InputError(f"{name}: {box} is missing. Enter 0 if it's blank.")
        for box, why in (("box8", "allocated tips"), ("box11", "nonqualified plans")):
            if money(w.get(box)):
                raise Unsupported(f"{name}: {box} ({why}) isn't supported.")
        bad = sorted(set(w.get("box12") or {}) - BOX12_OK - set(fed.get("w2_deduction_codes", ())))
        if bad:
            raise Unsupported(f"{name}: box 12 code {', '.join(bad)} isn't supported.")
        if w.get("statutory_employee"):
            raise Unsupported(f"{name}: statutory employees file Schedule C.")
    return status, people, deps, w2s


def check_w2s(w2s, fed, notes):
    for i, w in enumerate(w2s, 1):
        name = f"W-2 #{i} ({w['employer']})"
        b = {k: money(w.get(k), f"{name} {k}") for k in ("box1", "box2", "box3", "box4", "box5", "box6", "box7")}
        want4, want6 = (b["box3"] + b["box7"]) * D("0.062"), b["box5"] * D("0.0145")
        if abs(want4 - b["box4"]) > 2:
            notes.append(f"{name}: box 4 is {b['box4']}, but 6.2% of boxes 3 and 7 is {want4:.2f}. Check for a typo.")
        extra = fed["additional_medicare"]
        want6 += max(D(0), b["box5"] - extra["withheld_over"]) * D(extra["rate"]) / 100
        if abs(want6 - b["box6"]) > 2:
            notes.append(f"{name}: box 6 is {b['box6']}, but Medicare tax on box 5 should be {want6:.2f}. Check for a typo.")
        if b["box2"] > b["box1"]:
            raise InputError(f"{name}: tax withheld (box 2) is more than wages (box 1).")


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
            if fed["year"] >= 2026 and not (flag(loan, "first_owner", "car_loans") and flag(loan, "assembled_in_us", "car_loans")):
                raise InputError("Car loan interest only counts for a new vehicle assembled in the US. Leave this loan out.")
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


def schedule_8812(agi, status, deps, tax, earned, w2s, fed, eic=0, half_se=0):
    """tax is Credit Limit Worksheet A: Form 1040 line 18, less the Schedule 3 credits. eic also has any extra Social Security tax."""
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
    L["13"] = tax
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
    L["21"] = dollars(sum((money(w["box4"]) + money(w["box6"]) for w in w2s), D(0)))
    L["22"], L["24"] = half_se, eic
    L["23"] = L["21"] + L["22"]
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


ITEMIZED = ("medical_expenses", "other_state_income_tax", "sales_tax", "real_estate_tax", "personal_property_tax",
            "mortgage_interest", "points_not_on_1098", "mortgage_insurance", "charity_cash", "charity_noncash")


def schedule_a(ret, agi, w2s, payers, fed):
    """Every line of Schedule A, whether or not itemizing turns out to be better."""
    x, rules = ret.get("itemized_deductions"), fed["schedule_a"]
    if not isinstance(x, dict):
        raise InputError("itemized_deductions is missing. Ask about mortgage interest, property tax, charity and "
                         "medical bills. Use {} only if there are none.")
    unknown = sorted(set(x) - set(ITEMIZED) - {"mortgage_within_limits"})
    if unknown:
        raise InputError(f"itemized_deductions has names this skill doesn't know: {', '.join(unknown)}.")
    v = {k: money(x.get(k), f"itemized_deductions.{k}") for k in ITEMIZED}
    if v["mortgage_insurance"] and "mortgage_insurance_phaseout" not in rules:
        raise InputError(f"Mortgage insurance isn't deductible for {fed['year']}. Leave mortgage_insurance out.")
    if v["mortgage_interest"] or v["points_not_on_1098"] or v["mortgage_insurance"]:
        if not flag(x, "mortgage_within_limits", "itemized_deductions"):
            raise Unsupported("The mortgage interest is limited, so it has to be worked out with Publication 936.")
    if v["charity_noncash"] > rules["noncash_without_form_8283"]:
        raise Unsupported(f"Donated goods worth more than ${rules['noncash_without_form_8283']} need Form 8283.")
    if v["charity_cash"] + v["charity_noncash"] > max(0, agi) * D(rules["charity_unlimited_percent"]) / 100:
        raise Unsupported(f"Donations over {rules['charity_unlimited_percent']}% of income may be limited. See Publication 526.")
    L = {"1": dollars(v["medical_expenses"])}
    if L["1"]:
        L["2"] = agi
        L["3"] = dollars(D(max(0, agi)) * D(rules["medical_floor_percent"]) / 100)
        L["4"] = max(0, L["1"] - L["3"])
    income_tax = v["other_state_income_tax"] + sum((money(x, k) for p in payers for k, x in p.items() if k.endswith("_withheld") and k != "federal_withheld"), D(0))
    for w in w2s:
        for row in w.get("state") or []:
            income_tax += money(row.get("tax")) + money(row.get("disability_insurance")) + money(row.get("local_tax"))
    L["5a_sales"] = v["sales_tax"] > income_tax
    L["5a"] = dollars(max(income_tax, v["sales_tax"]))
    L["5b"], L["5c"] = dollars(v["real_estate_tax"]), dollars(v["personal_property_tax"])
    L["5d"] = L["5a"] + L["5b"] + L["5c"]
    L["5e"] = L["7"] = min(L["5d"], rules["salt_cap"])
    L["8a"], L["8c"] = dollars(v["mortgage_interest"]), dollars(v["points_not_on_1098"])
    if v["mortgage_insurance"]:
        over = max(0, agi - rules["mortgage_insurance_phaseout"])
        tenths = min(10, -(-over // 1000))                          # 10% less for each $1,000 or part of it
        L["8d"] = dollars(v["mortgage_insurance"] * (10 - tenths) / 10)
    L["8e"] = L["10"] = L["8a"] + L["8c"] + L.get("8d", 0)
    L["11"], L["12"] = dollars(v["charity_cash"]), dollars(v["charity_noncash"])
    L["14"] = L["11"] + L["12"]
    if rules.get("charity_floor_percent"):
        L["14"] = max(0, L["14"] - dollars(D(max(0, agi)) * D(rules["charity_floor_percent"]) / 100))
    L["17"] = L.get("4", 0) + L["7"] + L["10"] + L["14"]
    return L


# ------------------------------------------------- stock sales and investment taxes

def sale_row(s, i, year):
    """One Form 8949 row, or a (term, None, proceeds, cost) total that goes straight on Schedule D."""
    name = f"sales #{i}"
    if not s.get("broker"):
        raise InputError(f"{name}: broker is missing.")
    if s.get("term") not in ("short", "long"):
        raise InputError(f"{name}: term must be short (held one year or less) or long.")
    for k in ("proceeds", "cost"):
        if k not in s:
            raise InputError(f"{name}: {k} is missing.")
    proceeds, cost = dollars(money(s["proceeds"], f"{name} proceeds")), dollars(money(s["cost"], f"{name} cost"))
    wash = dollars(money(s.get("wash_sale_loss"), f"{name} wash_sale_loss"))
    on_form = flag(s, "on_1099b", name)
    reported = flag(s, "basis_reported_to_irs", name)
    if reported and not on_form:
        raise InputError(f"{name}: the basis can't have been reported to the IRS without a 1099-B.")
    digital = s.get("digital", False)
    if not isinstance(digital, bool):
        raise InputError(f"{name}: digital must be true or false.")
    if digital and flag(s, "collectible", name):
        raise Unsupported(f"{name}: collectibles, including some NFTs, can be taxed at a higher rate and need an extra worksheet.")
    if digital and wash:
        raise InputError(f"{name}: wash_sale_loss is for stocks. Check that this belongs on a crypto sale.")
    fixed = s.get("correct_cost")
    fixed = None if fixed is None else dollars(money(fixed, f"{name} correct_cost"))
    if reported and not wash and fixed in (None, cost):
        return s["term"], None, proceeds, cost
    box = {"short": "GHI" if digital else "ABC", "long": "JKL" if digital else "DEF"}[s["term"]][0 if reported else 1 if on_form else 2]
    row = {"box": box, "d": proceeds, "e": cost, "g": wash, "f": "W" if wash else ""}
    if s.get("see_statement"):
        if fixed is not None:
            raise InputError(f"{name}: list the trades with a corrected cost one by one, not as a statement total.")
        row.update(a=f"{s['broker']} - see attached statement", b="", c="", f="M" + row["f"])
    else:
        if not s.get("description"):
            raise InputError(f"{name}: this one has to be listed on Form 8949. Enter each trade with a description and dates, "
                             "or set see_statement to true and attach the broker's list of trades.")
        sold = day(s.get("sold"), f"{name}: sold")
        if sold.year != year:
            raise InputError(f"{name}: the sale date isn't in {year}.")
        acquired = s.get("acquired")
        if acquired not in ("VARIOUS", "INHERITED"):
            got = day(acquired, f"{name}: acquired")
            # Long-term starts the day after the first anniversary.
            is_long = (sold.year - got.year, (sold.month, sold.day) > (got.month, got.day)) >= (1, True)
            if got > sold or is_long != (s["term"] == "long"):
                raise InputError(f"{name}: the dates don't match a {s['term']}-term sale.")
            acquired = got.strftime("%m/%d/%Y")
        elif acquired == "INHERITED" and s["term"] != "long":
            raise InputError(f"{name}: inherited property is long-term.")
        if wash > max(0, (fixed if fixed is not None else cost) - proceeds):
            raise InputError(f"{name}: the wash sale amount is more than the loss.")
        row.update(a=s["description"], b=acquired, c=sold.strftime("%m/%d/%Y"))
        if fixed is not None and fixed != cost:
            row["f"] = "B" + row["f"]
            if reported:
                row["g"] = wash + cost - fixed
            else:
                row["e"] = fixed
    row["h"] = row["d"] - row["e"] + row["g"]
    return s["term"], row, proceeds, cost


def schedule_d(ret, distributions, fed):
    sales, carry = ret.get("sales"), ret.get("capital_loss_carryover")
    if not isinstance(sales, list):
        raise InputError("sales is missing. Ask whether they sold any stock or funds. Use [] only if there were none.")
    if not isinstance(carry, dict) or not {"short", "long"} <= set(carry):
        raise InputError("capital_loss_carryover is missing. Ask whether last year's return had stock losses left over. "
                         'Use {"short": 0, "long": 0} if not.')
    carried = {k: dollars(money(carry[k], f"capital_loss_carryover.{k}")) for k in ("short", "long")}
    if not sales and not any(carried.values()):
        return None, []
    L, rows = {}, []
    for i, s in enumerate(sales, 1):
        term, row, proceeds, cost = sale_row(s, i, fed["year"])
        if row:
            rows.append(row)
            line = {"A": "1b", "B": "2", "C": "3", "D": "8b", "E": "9", "F": "10"}[chr(ord(row["box"]) - 6) if row["box"] > "F" else row["box"]]
            cells = {k: row[k] for k in "degh"}
        else:
            line = "1a" if term == "short" else "8a"
            cells = {"d": proceeds, "e": cost, "h": proceeds - cost}
        for k, amount in cells.items():
            L[f"{line}_{k}"] = L.get(f"{line}_{k}", 0) + amount
    L["6"], L["13"], L["14"] = carried["short"], distributions, carried["long"]
    L["7"] = sum(L.get(f"{n}_h", 0) for n in ("1a", "1b", "2", "3")) - L["6"]
    L["15"] = sum(L.get(f"{n}_h", 0) for n in ("8a", "8b", "9", "10")) + L["13"] - L["14"]
    L["16"] = L["7"] + L["15"]
    if L["16"] > 0:
        L["17_yes"] = L["15"] > 0
        L["17_no"] = not L["17_yes"]
        L["20_yes"] = L["17_yes"]
    if L["16"] < 0:
        L["21"] = min(-L["16"], fed["capital_loss_limit"])
    return L, rows


def loss_carryover(sd, taxable):
    """Capital Loss Carryover Worksheet. taxable is Form 1040 line 15 before stopping at zero."""
    if not sd or sd["16"] >= 0:
        return 0, 0
    l4 = min(sd["21"], max(0, taxable + sd["21"]))
    l5, l9 = max(0, -sd["7"]), max(0, -sd["15"])
    short = max(0, l5 - (l4 + max(0, sd["15"])))
    long = max(0, l9 - (max(0, sd["7"]) + max(0, l4 - l5)))
    return short, long


def form_8959(w2s, ses, status, fed):
    r = fed["additional_medicare"]
    earnings = sum(se["6"] for se in ses.values())
    wages = dollars(sum(money(w["box5"]) for w in w2s))
    limit = by_status(fed["additional_medicare_threshold"], status)
    if wages + earnings <= limit and all(money(w["box5"]) <= r["withheld_over"] for w in w2s):
        return None
    L = {"1": wages, "4": wages, "5": limit, "6": max(0, wages - limit)}
    L["7"] = dollars(D(L["6"]) * D(r["rate"]) / 100)
    if earnings:
        L["8"], L["9"], L["10"] = earnings, limit, wages
        L["11"] = max(0, limit - wages)
        L["12"] = max(0, earnings - L["11"])
        L["13"] = dollars(D(L["12"]) * D(r["rate"]) / 100)
    L["18"] = L["7"] + L.get("13", 0)
    L["19"], L["20"] = dollars(sum(money(w["box6"]) for w in w2s)), wages
    L["21"] = dollars(D(wages) * D("0.0145"))
    L["22"] = L["24"] = max(0, L["19"] - L["21"])
    return L


def form_8960(F, sa, status, fed):
    """sa is Schedule A when the taxpayer itemizes, otherwise None."""
    limit = by_status(fed["niit_threshold"], status)
    if F["11b"] <= limit:
        return None
    L = {"1": F["2b"], "2": F["3b"], "5a": F["7a"], "5d": F["7a"]}
    L["8"] = L["1"] + L["2"] + L["5d"]
    if L["8"] <= 0:
        return None
    if sa and sa["5a"] and not sa["5a_sales"]:
        # State income tax is split by investment income over AGI, the method in the Form 8960 instructions.
        allowed = D(sa["5a"]) * sa["5e"] / sa["5d"]
        L["9b"] = L["9d"] = L["11"] = dollars(allowed * L["8"] / F["11b"])
    L["12"] = max(0, L["8"] - L.get("11", 0))
    L["13"], L["14"] = F["11b"], limit
    L["15"] = L["13"] - L["14"]
    L["16"] = min(L["12"], L["15"])
    L["17"] = dollars(D(L["16"]) * D(fed["niit_rate"]) / 100)
    return L if L["17"] else None


def check_amt(F, s1a, sa, pref, status, fed, extra=0):
    """Form 6251, only to see whether it would add tax."""
    a = fed["amt"]
    income = F["11b"] - (F["14"] - (s1a or {}).get("37", 0)) + (sa["7"] if sa else F["12e"]) + extra
    excess = max(0, income - by_status(a["exemption"], status))

    def flat(x):
        return D(x) * a["low"] / 100 if x <= a["rate_change"] else D(x) * a["high"] / 100 - a["less"]
    tax = flat(excess)
    if pref:
        zero_top, fifteen_top = fed["capital_gain_thresholds"][status]
        ordinary = max(0, F["15"] - pref)
        gain = min(excess, pref)
        at_zero = min(gain, max(0, zero_top - ordinary))
        at_fifteen = min(gain - at_zero, max(0, fifteen_top - max(zero_top - ordinary, 0) - ordinary))
        tax = min(tax, flat(excess - gain) + D(at_fifteen) * D("0.15") + D(gain - at_zero - at_fifteen) * D("0.20"))
    if dollars(tax) > F["16"]:
        raise Unsupported("This return may owe the alternative minimum tax (Form 6251), which this skill doesn't fill in.")


def federal(ret, notes):
    fed = load(ret.get("tax_year"), "federal")
    status, people, deps, w2s = check_input(ret, fed)
    check_w2s(w2s, fed, notes)
    interest, dividends = ret.get("interest") or [], ret.get("dividends") or []
    for x in interest + dividends:
        if not x.get("payer"):
            raise InputError("Every interest and dividend entry needs a payer.")
    for d in dividends:
        if money(d.get("qualified")) > money(d.get("ordinary")):
            raise InputError(f"{d['payer']}: qualified dividends can't be more than ordinary dividends.")
        if money(d.get("foreign_tax_paid")):
            notes.append(f"{d['payer']}: foreign tax was paid. This skill doesn't claim the foreign tax credit, so the tax may be slightly high.")

    def total(items, key):
        return dollars(sum((money(x.get(key), key) for x in items), D(0)))

    withholders = interest + dividends + ret["retirement_income"] + ret["ssa_1099"] + ret["unemployment"]
    F = {"1a": total(w2s, "box1")}
    F["2b"], F["3a"], F["3b"] = total(interest, "amount"), total(dividends, "qualified"), total(dividends, "ordinary")
    for d in dividends:
        if any(money(d.get(k)) for k in ("box2b", "box2c", "box2d")):
            raise Unsupported(f"{d['payer']}: amounts in 1099-DIV boxes 2b, 2c or 2d need an extra worksheet.")
    distributions = total(dividends, "capital_gain_distributions")
    sd, sale_rows = schedule_d(ret, distributions, fed)
    F["7a"] = distributions if sd is None else sd["16"] if sd["16"] >= 0 else -sd["21"]
    if any(s.get("digital") for s in ret["sales"]) and not ret["digital_assets"]:
        raise InputError("There are crypto sales, so digital_assets has to be true.")
    side = business.side_income(ret, fed, people, w2s, notes)
    s1 = side["s1"] or {"3": 0, "8v": 0}
    half_se = s1.get("15", 0)
    each = {who: total([w for w in w2s if w["owner"] == who], "box1") + sum(c["31"] for c in side["c"] if c["owner"] == who)
            - side["se"].get(who, {}).get("13", 0) for who in people}
    care = credits.care(ret, people, deps, w2s, each, status, fed, notes)
    F["1e"] = care["taxable"] if care else 0
    F["1z"] = F["1a"] + F["1e"]
    earned = F["1z"] + s1.get("3", 0) - half_se
    claimed = any(p["can_be_claimed_as_dependent"] for p in people.values())
    F["2a"], private_activity = income.exempt_interest(ret)
    plans, early = income.retirement(ret, fed, people, notes)
    F.update(plans)
    accounts = income.hsa(ret, fed, people, w2s, status, notes)
    s1["1"] = income.refund(ret["state_refund"], fed)
    s1["7"], s1["7_repaid"] = income.unemployment(ret, people)
    s1["8f"] = sum(x.get("16", 0) for x in accounts.values())
    s1["9"] = s1.get("8v", 0) + s1["8f"]
    F["8"] = s1["10"] = s1["1"] + s1.get("3", 0) + s1["7"] + s1["9"]
    s1["11"] = income.educator(ret["adjustments"], people, fed)
    s1["13"] = sum(x["13"] for x in accounts.values())
    other = F["1z"] + F["2b"] + F["3b"] + F["4b"] + F["5b"] + F["7a"] + F["8"]
    F["6a"] = income.benefits(ret, people, notes)
    if F["6a"] and income.ira_covered(ret["adjustments"]) and any(money(p.get("traditional")) for p in ret["adjustments"]["ira"].values()):
        raise Unsupported("Social Security, a workplace retirement plan and a traditional IRA contribution in one year need the worksheets in Publication 590-A.")

    def with_benefits(ira):
        return income.taxable_benefits(F["6a"], other, F["2a"], half_se + s1["11"] + s1["13"] + ira, status, fed)
    # With benefits on the return, nobody has a plan at work, so the IRA deduction doesn't depend on income.
    s1["20"] = income.ira_deduction(ret["adjustments"], people, status, other + with_benefits(0) - half_se - s1["11"] - s1["13"], earned, fed)
    F["6b"] = with_benefits(s1["20"])
    F["9"] = other + F["6b"]
    s1["21"] = income.student_loan(ret["adjustments"], F["9"] - half_se - s1["11"] - s1["13"] - s1["20"], status, claimed, fed)
    F["10"] = s1["26"] = half_se + sum(s1[k] for k in ("11", "13", "20", "21"))
    side["s1"] = s1 if side["s1"] is not None or any(s1.values()) else None
    F["11a"] = F["11b"] = agi = F["9"] - F["10"]
    investment = F["2b"] + F["3b"] + max(0, F["7a"])
    if agi > fed["max_agi_supported"]:
        raise Unsupported(f"Income over ${fed['max_agi_supported']:,} brings in extra limits this skill doesn't handle.")
    if claimed and investment + F["4b"] + F["5b"] + F["6b"] + s1["1"] + s1["7"] + s1["8f"] > fed["kiddie_tax_unearned_limit"]:
        raise Unsupported("A dependent with this much income that isn't from work may need Form 8615 (kiddie tax).")
    eic = earned_income_credit(ret, agi, earned, investment + F["2a"], status, people, deps, fed, notes)

    # Line 12e: standard or itemized deduction, whichever is larger
    cutoff = date.fromisoformat(fed["born_before_for_65"])
    boxes = sum((p["_born"] < cutoff) + p["blind"] for p in people.values())
    std = fed["standard_deduction"][status]
    dep_base = None
    if claimed:
        m = fed["dependent_standard_deduction"]
        dep_base = earned + m["earned_income_add"] if earned > m["minimum"] - m["earned_income_add"] else m["minimum"]
        std = min(dep_base, std)
    F["12e"] = std + boxes * fed["extra_standard_deduction"][status]
    sa = schedule_a(ret, agi, w2s, withholders, fed)
    gifts = 0
    if "charity_without_itemizing" in fed:
        gifts = min(sa["11"], by_status(fed["charity_without_itemizing"], status))
    itemized = sa["17"] > F["12e"] + gifts
    if itemized:
        F["12e"], gifts = sa["17"], 0
    if gifts:
        F["12f"] = gifts

    for code, key in fed.get("w2_deduction_codes", {}).items():
        shown = sum((money((w.get("box12") or {}).get(code)) for w in w2s), D(0))
        if shown and key not in (ret.get("extra_deductions") or {}):
            raise InputError(f"W-2 box 12 has code {code}, so extra_deductions.{key} is probably missing. Enter it, because it lowers the tax.")
    s1a = schedule_1a(ret, agi, status, people, w2s, fed)
    F["13b"] = s1a["38"] if s1a else 0
    gain = F["7a"] if sd is None else max(0, min(sd["15"], sd["16"]))
    s8995 = business.business_income_deduction(ret, side, dividends, max(0, F["11b"] - F["12e"] - gifts - F["13b"]), F["3a"] + gain, status, fed, notes)
    F["13a"] = s8995["15"] if s8995 else 0
    F["14"] = F["12e"] + gifts + F["13a"] + F["13b"]
    F["15"] = max(0, F["11b"] - F["14"])
    if sd and not sd.get("20_yes"):
        sd["22_yes" if F["3a"] else "22_no"] = True
    pref = F["3a"] + gain
    F["16"] = (qualified_dividend_tax(F["15"], pref, status, fed) if pref else federal_tax(F["15"], status, fed))
    ptc = credits.marketplace(ret, F, people, deps, claimed, status, fed, notes)
    F["17"] = (ptc or {}).get("29", 0)
    F["18"] = F["16"] + F["17"]
    check_amt(F, s1a, sa if itemized else None, pref, status, fed, private_activity - s1["1"])
    s8959 = form_8959(w2s, side["se"], status, fed)
    s8960 = form_8960(F, sa if itemized else None, status, fed)
    if s8960 and s1.get("8v"):
        notes.append("Crypto rewards are not counted in the net investment income tax (Form 8960). The rules for them aren't clear, so ask a tax professional.")
    s2 = {"4": sum(se["12"] for se in side["se"].values()), "11": (s8959 or {}).get("18", 0), "12": (s8960 or {}).get("17", 0)}
    s2["8"] = dollars(D(sum(early.values())) * fed["retirement"]["early_percent"] / 100)
    s2["17c"] = s2["18"] = sum(x.get("17b", 0) for x in accounts.values())
    s2["21"] = s2["4"] + s2["8"] + s2["11"] + s2["12"] + s2["18"]
    s2.update({"1a": F["17"], "1z": F["17"], "3": F["17"]})
    s3 = {"2": credits.care_credit(care, agi, F["18"], status, fed) if care else 0}
    students = credits.education(ret, people, deps, status, fed, notes)
    college = credits.education_credit(ret, students, agi, F["18"] - s3["2"], people, status, fed, notes)
    s3["3"] = college["19"] if college else 0
    savers = credits.savers(ret, people, w2s, agi, F["18"] - s3["2"] - s3["3"], status, claimed, fed, notes)
    s3["4"] = savers["12"] if savers else 0
    F["20"] = s3["8"] = s3["2"] + s3["3"] + s3["4"]
    s3["9"], s3["11"] = (ptc or {}).get("26", 0), credits.excess_social_security(w2s, fed)
    F["31"] = s3["15"] = s3["9"] + s3["11"]
    s8812 = schedule_8812(agi, status, deps, F["18"] - F["20"], earned, w2s, fed, eic["27a"] + s3["11"], half_se)
    F["19"] = (s8812 or {}).get("14", 0)
    F["21"] = F["19"] + F["20"]
    F["22"] = max(0, F["18"] - F["21"])
    if s8959 and "21" in (s8812 or {}):
        raise Unsupported("Schedule 8812 needs an extra worksheet when Additional Medicare Tax applies.")
    F["23"] = s2["21"]
    F["24"] = F["22"] + F["23"]
    F["25a"] = total(w2s, "box2")
    F["25b"] = total(withholders, "federal_withheld")
    F["25c"] = (s8959 or {}).get("24", 0)
    F["25d"] = F["25a"] + F["25b"] + F["25c"]
    F["26"] = dollars(money((ret.get("estimated_payments") or {}).get("federal"), "estimated payments"))
    F["27a"] = eic["27a"]
    F["28"] = (s8812 or {}).get("27", 0)
    F["29"] = college["8"] if college else 0
    F["32"] = F["27a"] + F["28"] + F["29"] + F["31"]
    F["33"] = F["25d"] + F["26"] + F["32"]
    F["34"] = F["35a"] = max(0, F["33"] - F["24"])
    F["37"] = max(0, F["24"] - F["33"])
    if F["37"] >= 1000:
        notes.append("You owe $1,000 or more in federal tax, so the IRS may add an underpayment penalty. Line 38 is left blank and the IRS will bill you if one applies.")

    left = loss_carryover(sd, F["11b"] - F["14"])
    if any(left):
        notes.append(f"Stock losses left over for next year: ${left[0]:,} short-term and ${left[1]:,} long-term. Keep this for "
                     f"your {fed['year'] + 1} return.")
    if any("M" in r["f"] for r in sale_rows):
        notes.append("Form 8949 says \"see attached statement\". Mail your broker's list of trades with the return.")

    sb = None
    if F["2b"] > fed["schedule_b_threshold"] or F["3b"] > fed["schedule_b_threshold"]:
        if len(interest) > 14 or len(dividends) > 15:
            raise Unsupported("Too many payers to fit on one Schedule B.")
        sb = {"interest": [(x["payer"], dollars(money(x.get("amount")))) for x in interest],
              "dividends": [(x["payer"], dollars(money(x.get("ordinary")))) for x in dividends],
              "2": F["2b"], "4": F["2b"], "6": F["3b"]}
    return {"status": status, "people": people, "deps": deps, "w2s": w2s, "data": fed, "f1040": F, "s1a": s1a,
            "s8812": s8812, "eic": eic, "sb": sb, "earned": earned, "investment": investment, "claimed": claimed, "hsa": accounts, "early": early, "withholders": withholders,
            "dependent_deduction_base": dep_base, "sa": sa, "itemized": itemized,
            "s1": side["s1"], "sc": side["c"], "se": side["se"], "s8995": s8995 if s8995 and (s8995["15"] or side["c"]) else None,
            "sd": sd, "sales": sale_rows, "s2": s2 if s2["21"] or s2["3"] else None, "s3": s3 if s3["8"] or s3["15"] else None, "care": care, "s8863": college, "s8880": savers, "s8962": ptc, "s8959": s8959, "s8960": s8960, "carryover": left, "interest": interest, "dividends": dividends}


# ---------------------------------------------------------------- California return

def california_itemized(sa, agi, status, std, ca):
    """Schedule CA (540), Part II. California takes back the state income tax and lifts the federal cap."""
    names = ("1", "2", "3", "4", "5a", "5b", "5c", "5d", "5e", "7", "8a", "8c", "8e", "10", "11", "12", "14", "17")
    L = {k: sa[k] for k in names if k in sa}
    L["5a_B"] = L["5e_B"] = L["7_B"] = L["17_B"] = sa["5a"]
    L["5e_C"] = L["7_C"] = L["17_C"] = sa["5d"] - sa["5e"]
    L["18"] = L["26"] = L["28"] = L["17"] - L["17_B"] + L["17_C"]
    limit, cut = ca["itemized_limit"], 0
    if agi > limit[status]:
        base = L["28"] - sa.get("4", 0)
        if base > 0:
            cut = dollars(min(D(base) * limit["most"] / 100, D(agi - limit[status]) * limit["rate"] / 100))
    L["29"] = L["28"] - cut
    L["30"] = max(L["29"], std)
    return L


def check_california_amt(L, part2, sa, agi, status, ca):
    """Schedule P (540), only to see whether it would add tax."""
    a = ca["amt"]
    if part2:
        add = min(sa.get("4", 0), dollars(D(max(0, agi)) * D(a["medical_percent"]) / 100)) + sa["5b"] + sa["5c"]
        add -= part2["28"] - part2["29"]
    else:
        add = L["18"]
    income = L["17"] - L["18"] + add
    exempt = by_status(a["exemption"], status)
    exempt = max(D(0), exempt - D(max(0, income - by_status(a["phaseout"], status))) * a["phaseout_rate"] / 100)
    if dollars(max(D(0), income - exempt) * a["rate"] / 100) > L["31"]:
        raise Unsupported("This return may owe California's alternative minimum tax (Schedule P), which this skill doesn't fill in.")


def outside_california(ret):
    """Federally tax-exempt interest that California does tax, because it isn't from California."""
    total = D(0)
    for i, x in enumerate(ret["tax_exempt_interest"], 1):
        if "california_exempt" not in x:
            raise InputError(f"tax_exempt_interest #{i}: california_exempt is missing. It's the part from California bonds, or from a fund that says its dividends are exempt there.")
        part = money(x["california_exempt"], f"tax_exempt_interest #{i} california_exempt")
        if part > money(x["amount"]):
            raise InputError(f"tax_exempt_interest #{i}: california_exempt is more than the amount.")
        total += money(x["amount"]) - part
    return dollars(total)


def california(ret, fd, notes):
    ca = load(ret["tax_year"], "california")
    q, status, people, deps = ret["california"], fd["status"], fd["people"], fd["deps"]
    if not flag(q, "full_year_health_coverage", "california"):
        raise Unsupported("Anyone without health coverage all year needs form FTB 3853 for an exemption or penalty.")
    if flag(q, "other_state_credits", "california"):
        raise Unsupported("California credits other than the renter's credit aren't supported.")
    if len(deps) > 3:
        raise Unsupported("More than three dependents needs an extra statement with Form 540.")
    F, agi = fd["f1040"], fd["f1040"]["11b"]
    pensions = ret["retirement_income"]
    if pensions and flag(q, "military_retirement_pay", "california") and agi <= by_status(ca["military_pay_income_limit"], status):
        raise Unsupported("California doesn't tax part of military retirement pay, and this skill can't take it out yet.")
    state_wages = withheld = hsa_work = D(0)
    for i, w in enumerate(fd["w2s"], 1):
        rows = w.get("state") or []
        if [s for s in rows if s.get("state") != "CA"] or not rows:
            raise Unsupported(f"W-2 #{i} must show California, and only California, in boxes 15 to 17.")
        wages = sum(money(s.get("wages")) for s in rows)
        added = money((w.get("box12") or {}).get("W"))     # California taxes what employers put into an HSA
        if min(abs(wages - money(w["box1"]) - added), abs(wages - money(w["box1"]))) > 1:
            raise Unsupported(f"W-2 #{i}: California wages (box 16) don't match federal wages (box 1), so Schedule CA "
                              "needs an adjustment this skill doesn't make.")
        state_wages += wages
        hsa_work += added
        withheld += sum(money(s.get("tax")) for s in rows)
    withheld += sum(money(x.get("california_withheld")) for x in fd["withholders"])
    limit = ca["caleitc_income_limit"]
    adult = any(ca["year"] - p["_born"].year >= 18 for p in people.values())
    if fd["earned"] <= limit and agi <= limit and not fd["claimed"] and (deps or (adult and fd["earned"] > 0)):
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
    s1 = fd["s1"] or {}
    adj = {"2b_B": treasury, "6b_B": F["6b"], "s1_B": s1.get("1", 0), "s7_B": s1.get("7", 0), "8f_B": s1.get("8f", 0), "11_B": s1.get("11", 0), "13_B": s1.get("13", 0),
           "1h_C": dollars(hsa_work), "2b_C": outside_california(ret), "3b_C": 0}
    if ret["hsa"]:
        if flag(q, "hsa_investments_sold", "california"):
            raise Unsupported("California taxes gains inside a health savings account, which needs Schedule D (540).")
        for k, line in (("hsa_interest", "2b_C"), ("hsa_dividends", "3b_C")):
            if k not in q:
                raise InputError(f"california.{k} is missing. California taxes what a health savings account earns. It's on the account's statements. Enter 0 if none.")
            adj[line] += dollars(money(q[k], f"california.{k}"))
    adj["9a_B"], adj["26_B"] = adj["8f_B"], adj["11_B"] + adj["13_B"]
    adj["10_B"] = sum(adj[k] for k in ("2b_B", "6b_B", "s1_B", "s7_B", "9a_B"))
    adj["27_B"] = adj["10_B"] - adj["26_B"]
    adj["1z_C"] = adj["1h_C"]
    adj["10_C"] = adj["27_C"] = adj["1z_C"] + adj["2b_C"] + adj["3b_C"]
    L["13"], L["14"] = agi, max(0, adj["27_B"])
    L["15"] = L["13"] - L["14"]
    L["16"] = adj["27_C"] + max(0, -adj["27_B"])    # a negative subtraction moves to the additions line
    L["17"] = L["15"] + L["16"]
    std = ca["standard_deduction"][status]
    if fd["claimed"]:
        std = min(std, max(ca["dependent_minimum_deduction"], fd["dependent_deduction_base"]))
    L["18"] = std
    if any((ret["capital_loss_carryover"] or {}).values()) and not flag(q, "same_capital_loss_carryover", "california"):
        raise Unsupported("The California capital loss carryover is different from the federal one, which needs Schedule D (540).")
    part2 = california_itemized(fd["sa"], agi, status, std, ca)
    itemized = part2["29"] > std
    if itemized:
        L["18"] = part2["29"]
        notes.append("California also allows unpaid job expenses and tax preparation fees above 2% of income. This skill doesn't claim them.")
    L["19"] = max(0, L["17"] - L["18"])
    L["31"] = california_tax(L["19"], status, ca)
    L["31_table"] = L["19"] <= ca["tax_table_up_to"]
    check_california_amt(L, part2 if itemized else None, fd["sa"], agi, status, ca)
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
    child_care = california_care(ret, fd, ca, agi) if fd["care"] else None
    L["40"] = child_care["12"] if child_care else 0
    L["47"] = L["40"] + L["46"]
    L["48"] = max(0, L["35"] - L["47"])
    early = {who: {"1": x, "3": x, "4": dollars(D(x) * ca["early_withdrawal_percent"] / 100)} for who, x in fd["early"].items()}
    L["63"] = sum(x["4"] for x in early.values())
    L["64"] = L["48"] + L["63"]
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
    if any(adj.values()) or itemized:
        sca = {"b3": s1.get("3", 0), "8v": s1.get("8v", 0), "9a": s1.get("9", 0), "26": F["10"], "1a": F["1a"], "1e": F["1e"], "1z": F["1z"], "2b": F["2b"], "2b_B": treasury, "3a": F["3a"], "3b": F["3b"], "7a": F["7a"],
               "10": F["9"], "27": agi, "s1": s1.get("1", 0), "s7": s1.get("7", 0), **{k: F.get(k, 0) for k in ("2a", "4a", "4b", "5a", "5b", "6a", "6b")},
               **{k: s1.get(k, 0) for k in ("8f", "11", "13", "15", "20", "21")}, **adj}
    if itemized:
        sca.update({f"p2_{k}": v for k, v in part2.items()}, itemized_only_here=not fd["itemized"])
    return {"data": ca, "f540": L, "sca": sca, "early": early, "care": child_care, "itemized": itemized,
            "attach_federal": any((fd["s1a"], fd["s8812"], fd["eic"]["children"], fd["sd"], fd["s1"], fd["s2"], fd["s3"], fd["s8962"], fd["care"], fd["s8959"], fd["s8995"], fd["hsa"]))}


def california_care(ret, fd, ca, agi):
    """Form FTB 3506. It starts from the federal numbers, but the federal tax limit doesn't apply."""
    x, F, q = fd["care"], fd["f1040"], ret["california"]
    percent = next((p for top, p in ca["care_percent"] if agi <= top), 0)
    if not percent or not x["people"] or not x["lines"]["6"]:
        return None
    if not flag(q, "all_care_in_california", "california"):
        raise Unsupported("California only counts care given in California, so the costs have to be split, which this skill doesn't do.")
    if len(x["providers"]) > 2:
        raise Unsupported("More than two care providers needs an extra sheet with form FTB 3506.")
    for i, p in enumerate(x["providers"], 1):
        for k, why in (("phone", "phone number"), ("care_address", "address where the care was given, not a PO box")):
            if not p.get(k):
                raise InputError(f"care provider #{i}: {k} is missing. California wants the {why}.")
        if p.get("kind") not in ("person", "organization"):
            raise InputError(f"care provider #{i}: kind must be person or organization.")
    custody = [p.get("custody_percent") for p in x["people"]]
    if any(c is not None and (isinstance(c, bool) or not isinstance(c, (int, float)) or not 50 < c <= 100) for c in custody):
        raise Unsupported("California gives no child care credit to a parent with 50% or less custody.")
    other = q.get("other_household_money")
    if not isinstance(other, list):
        raise InputError("california.other_household_money is missing. California asks what else supported the home, such as child support or public assistance. "
                         "Use [{\"source\": \"Child support\", \"amount\": 0}], or [] if nothing.")
    s1 = fd["s1"] or {}
    funds = [(n, a) for n, a in (("Interest", F["2b"] + F["2a"]), ("Dividends", F["3b"]), ("Pensions and IRAs", F["4b"] + F["5b"]), ("Social Security", F["6a"]),
                                 ("Unemployment", s1.get("7", 0))) if a]
    funds += [(str(o.get("source") or "Other"), dollars(money(o.get("amount"), "california.other_household_money"))) for o in other]
    if len(funds) > 6:
        raise Unsupported("California's child care form has room for six kinds of other money.")
    f = x["lines"]
    L = {k: f[k] for k in "3456"}
    L["7"] = f"{credits.care_rate(agi, fd['status'], ca['care_rates'])}"
    L["8"] = dollars(D(L["6"]) * int(L["7"]) / 100)
    L["9"], L["10"] = str(percent), dollars(D(L["8"]) * percent / 100)
    L["12"] = L["10"]
    if "12" in f:       # benefits from work: the same steps with other line numbers
        L.update({ours: f[theirs] for ours, theirs in (("13", "12"), ("14", "13"), ("15", "14"), ("16", "15"), ("17", "16"), ("18", "17"), ("19", "18"), ("20", "19"), ("21", "20"),
                                                      ("22", "21"), ("24", "23"), ("25", "24"), ("26", "25"), ("27", "26"), ("28", "27"), ("29", "28"), ("30", "29"),
                                                      ("31", "30"), ("32", "31"), ("33", "31"))})
    L["funds"] = funds
    return L


RESIDENCY = ("full_year", "part_year", "nonresident")


def check_states(ret, fed, notes):
    """{state: residency} for every state return the taxpayer wants. Nothing is assumed from the address."""
    asked = ret.get("states")
    if not isinstance(asked, list):
        raise InputError("states is missing. Ask which states they lived or worked in, and which state returns they want. "
                         "Use [] only if they want none.")
    known = {s for g in fed["mail"]["groups"] for s in g["states"]}
    states = {}
    for i, x in enumerate(asked, 1):
        if not isinstance(x, dict) or x.get("state") not in known:
            raise InputError(f"states #{i}: state must be a two-letter code, such as CA.")
        if x.get("residency") not in RESIDENCY:
            raise InputError(f"states #{i}: residency must be one of {', '.join(RESIDENCY)}.")
        if x["state"] in states:
            raise InputError(f"{x['state']} is in states twice.")
        states[x["state"]] = x["residency"]
    if sum(r == "full_year" for r in states.values()) > 1:
        raise InputError("Someone can't normally be a full-year resident of two states. Ask where they lived, and when.")
    if "full_year" in states.values() and "part_year" in states.values():
        raise InputError("states has a full-year resident state and a part-year one. Ask where they lived, and when.")
    worked = {row.get("state") for w in ret["w2s"] for row in w.get("state") or [] if money(row.get("wages")) or money(row.get("tax"))}
    for code in sorted(c for c in worked if c and c not in states):
        notes.append(f"A W-2 shows {code} wages or tax, but no {code} return was asked for. Check whether one is needed.")
    return states


def compute(ret):
    """Returns {federal, california, states, state_stops, notes}. A state problem never blocks the federal return."""
    from states import STATES
    notes = []
    fd = federal(ret, notes)
    result = {"federal": fd, "california": None, "states": {}, "state_stops": {}, "notes": notes}
    if "estimate_only" in fd["data"] and (fd["f1040"]["27a"] or fd["f1040"]["28"]):
        notes.append(fd["data"]["estimate_only"]["unknown"])
    for code, residency in check_states(ret, fd["data"], notes).items():
        try:
            if code in STATES:
                result["states"][code] = STATES[code].prepare(ret, fd, residency, notes)
                continue
            if code != "CA":
                raise Unsupported(f"This skill doesn't prepare {code} returns yet. The state's own tax site has the forms, and may have free filing.")
            if not (SKILL / "data" / str(ret["tax_year"]) / "california.json").exists():
                raise Unsupported(f"California hasn't posted its {ret['tax_year']} forms and amounts yet.")
            if residency != "full_year":
                raise Unsupported("Part-year residents and nonresidents file Form 540NR, which this skill doesn't prepare yet.")
            if not isinstance(ret.get("california"), dict):
                raise InputError("They want a California return, but the california section is missing.")
            result["california"] = california(ret, fd, notes)
        except Unsupported as e:
            result["state_stops"][code] = str(e)
    return result
