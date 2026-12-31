"""New Jersey, full-year residents: Form NJ-1040 with Schedules NJ-DOP, NJ-BUS-1, NJ-BUS-2 and NJ-HCC, and Form NJ-2450.

New Jersey doesn't start from federal income. It taxes each kind of income by its own rules, and a loss in one kind never lowers another.
"""
from decimal import Decimal as D
from html import escape
from io import BytesIO

from pypdf import PdfReader
from reportlab.pdfgen import canvas

import pdfkit
from common import InputError, Unsupported, by_status, dollars, flag, money
from names import anyone_ssn, couple, full_name, given, ssn, surname
from states.base import FEDERAL_COPY, State, part_of

KEY = "new_jersey"


LABELS = {"15": "Wages", "13": "Exemptions", "16a": "Taxable interest", "16b": "Tax-exempt interest", "17": "Dividends", "18": "Business profit", "19": "Gain from sales", "20a": "Taxable pensions and IRA withdrawals", "20b": "Pensions and IRA withdrawals that aren't taxed",
          "25": "Alimony received", "26": "Other income", "28a": "Pension exclusion", "28b": "Other retirement income exclusion", "28c": "Retirement exclusions", "31": "Medical expenses", "32": "Alimony paid", "35": "Alternative business calculation", "37a": "NJBEST deduction", "37b": "NJCLASS deduction", "37c": "New Jersey tuition deduction", "40a": "Property tax, or 18% of rent", "41": "Property tax deduction",
          "27": "Total income", "29": "New Jersey gross income", "30": "Exemptions", "38": "Exemptions and deductions", "39": "Taxable income", "42": "New Jersey taxable income", "43": "Tax",
          "45": "Tax", "50": "Tax after credits", "51": "Use tax", "53c": "Payment for months without health insurance", "56": "Property tax credit", "58": "New Jersey earned income credit", "59": "Excess UI/WF/SWF withheld", "60": "Excess disability insurance withheld",
          "61": "Excess family leave insurance withheld", "64": "Child care credit", "65": "Child tax credit", "54": "Total tax due", "55": "New Jersey tax withheld", "57": "Estimated payments and credit from last year", "66": "Total payments and credits",
          "67": "Tax due", "68": "Overpayment", "79": "Balance due", "80": "Refund"}


def tax(income, status, data):
    """The printed table under $100,000, which taxes the middle of each $50 row, and the rate schedules from there."""
    if income <= 0:
        return 0
    rates = data["tax"]
    if income < data["tax_table_under"]:
        rates = data["tax_table"]                      # the joint column doesn't quite match the schedule
        step = data["tax_table_step"]
        income = income // step * step + D(step) / 2
    percent, less = next((p, m) for over, p, m in reversed(by_status(rates, status)) if income > over)
    return dollars(income * D(percent) / 100 - D(less))


def each(q, key, people, why):
    """{person: true or false} from an answer that has to name everyone."""
    x = q.get(key)
    if not isinstance(x, dict):
        raise InputError(f"{KEY}.{key} is missing. {why} It needs true or false for each of: {', '.join(people)}.")
    return {who: flag(x, who, f"{KEY}.{key}") for who in people}


def exemptions(q, fd, data):
    """Lines 6 to 13. E has how many of each, and who for the ovals."""
    people, deps, year = fd["people"], fd["deps"], data["year"]
    disabled, veteran = (each(q, key, people, why) for key, why in (("disabled", "It's total and permanent disability on December 31."), ("veteran", "It's an honorable discharge from active duty before December 31.")))
    who = {"6": list(people), "7": [w for w, p in people.items() if year - p["_born"].year >= 65], "8": [w for w, p in people.items() if p["blind"] or disabled[w]], "9": [w for w in people if veteran[w]]}
    who["10"], who["11"] = ([d["first"] for d in deps if bool(d["qualifying_child"]) == child] for child in (True, False))
    young = [d["first"] for d in deps if year - d["_born"].year < data["college_age_under"]]
    who["12"] = q.get("college_students", None if young else [])
    if not isinstance(who["12"], list):
        raise InputError(f"{KEY}.college_students is missing. List the first names of dependents under {data['college_age_under']} who were at college full time in five months of the year, if the family paid half or more of the cost. Use [] if none.")
    if len(set(who["12"])) < len(who["12"]) or set(who["12"]) - set(young):
        raise InputError(f"{KEY}.college_students can only have the first names of dependents under {data['college_age_under']}, once each.")
    E = {k: len(x) for k, x in who.items()}
    return dict(E, who=who, disabled=disabled, veteran=veteran, total=sum(n * data["exemptions"][k] for k, n in E.items()))


def owner(x, name, people):
    """Whose it is, or None on a joint return that doesn't say."""
    who = "taxpayer" if len(people) == 1 else x.get("owner")
    if who not in (None, "joint", *people):
        raise InputError(f"{name}: owner must be taxpayer, spouse or joint.")
    return who


SPLIT = "can't be split"         # one amount for accounts of more than one owner


def interest_and_dividends(ret, fd, q, people):
    """[(line, whose, name, exact amount)] for lines 16a, 16b, 17 and part of 19."""
    out, only = [], lambda owners: owners.pop() if len(owners) == 1 else SPLIT
    for i, x in enumerate(fd["interest"], 1):
        who, free = owner(x, f"interest #{i}", people), money(x.get("us_treasury"))
        out += [("16a", who, x["payer"], money(x.get("amount")) - free), ("16b", who, x["payer"], free)]
    for i, x in enumerate(ret.get("tax_exempt_interest") or [], 1):
        name, total = f"tax_exempt_interest #{i}", money(x.get("amount"))
        who, fund = owner(x, name, people), flag(x, "from_fund", name)
        free = part_of(x, f"{KEY}_exempt", name, total, "It's the part New Jersey doesn't tax: bonds of New Jersey and its towns, or everything the fund says is exempt there. A fund's part only counts if the fund is a New Jersey qualified investment fund.")
        out += [("16b", who, x["payer"], free), ("17" if fund else "16a", who, x["payer"], total - free)]
    us = money(q.get("us_government_dividends"), f"{KEY}.us_government_dividends")
    if fd["dividends"]:
        us = part_of(q, "us_government_dividends", KEY, sum(money(x.get("ordinary")) for x in fd["dividends"]), "It's the part of fund dividends that came from US government bonds. The fund's yearly tax notice says how much.")
        whose = only({owner(x, f"dividends #{i}", people) for i, x in enumerate(fd["dividends"], 1)})
        out += [("16b", whose, "US government bonds held in funds", us), ("17", whose, "", -us)]
        gains = sum(money(x.get("capital_gain_distributions")) for x in fd["dividends"])
        if gains:
            out.append(("19", whose, "", -part_of(q, "exempt_capital_gains", KEY, gains, "It's the part of funds' capital gain distributions that came from US government bonds, or from the exempt bonds of a New Jersey qualified investment fund. The fund's yearly tax notice says how much.")))
    for i, x in enumerate(fd["dividends"], 1):
        who = owner(x, f"dividends #{i}", people)
        out += [("17", who, x["payer"], money(x.get("ordinary"))), ("19", who, x["payer"], money(x.get("capital_gain_distributions")))]
    if fd["hsa"]:
        out.append(("16a", only({x["owner"] for x in ret["hsa"]}), "Health savings account", part_of(q, "hsa_earnings", KEY, D("Infinity"), "It's the interest or other earnings inside their health savings accounts in the year. New Jersey has no law that exempts it.")))
    return out


def sales(ret, q, people, notes):
    """Schedule NJ-DOP's rows. Short and long term are the same here, and nothing carries over from earlier years."""
    if not ret["sales"]:
        return []
    exempt, rows = flag(q, "sold_exempt_bonds", KEY), []
    for i, s in enumerate(ret["sales"], 1):
        name = f"sales #{i}"
        if exempt and flag(s, f"{KEY}_exempt", name):
            notes.append(f"{name} isn't on the New Jersey return, because gains and losses on US and New Jersey government bonds don't count there.")
            continue
        cost = s["cost"] if s.get("correct_cost") is None else s["correct_cost"]
        r = {"who": owner(s, name, people), "a": s.get("description") or f"{s['broker']}, see statement", "b": us_date(s.get("acquired")), "c": us_date(s.get("sold")),
             "d": dollars(money(s["proceeds"])), "e": dollars(money(cost)) - dollars(money(s.get("wash_sale_loss")))}
        rows.append(dict(r, f=r["d"] - r["e"]))
    if len(rows) > 6:
        raise Unsupported("Schedule NJ-DOP has room for six sales. Enter each broker's total instead, and mail the broker's list.")
    return rows


def us_date(day):
    day = day or "VARIOUS"
    return f"{day[5:7]}/{day[8:10]}/{day[:4]}" if day[:1].isdigit() else day


def businesses(ret, fd, q):
    """Schedule NJ-BUS-1's rows: the federal profit, with income taxes put back and meals taken off in full."""
    if not fd["sc"]:
        return []
    asked, out = q.get("businesses"), []
    if not isinstance(asked, list) or len(asked) != len(fd["sc"]):
        raise InputError(f"{KEY}.businesses needs one entry for each business, in the same order: {{\"income_taxes_deducted\": 0}}.")
    for i, (c, b, x) in enumerate(zip(fd["sc"], ret["businesses"], asked), 1):
        taxes = dollars(part_of(x, "income_taxes_deducted", f"{KEY}.businesses #{i}", money(b["expenses"].get("taxes_and_licenses")), "It's any tax on income that's in taxes_and_licenses. New Jersey doesn't allow those."))
        out.append({"owner": c["owner"], "name": c["C"] or c["A"], "profit": c["31"] + taxes - (dollars(money(b.get("meals"))) - c.get("24b", 0))})
    if len(out) > 3:
        raise Unsupported("Schedule NJ-BUS-1 has room for three businesses.")
    return out


def alternative(q, rows, L, data):
    """Schedule NJ-BUS-2: half of what a loss from this year or before would have saved."""
    left = q.get("business_loss_carryforward")
    if rows and left is None:
        raise InputError(f"{KEY}.business_loss_carryforward is missing. It's line 12 of last year's Schedule NJ-BUS-2. Enter 0 if none.")
    B = {"1a": L.get("18", 0), "1b": sum(r["profit"] for r in rows), "5b": dollars(money(left, f"{KEY}.business_loss_carryforward"))}
    B["6a"] = B["7"] = B["1a"]
    B["6b"] = B["1b"] - B["5b"]
    B["8"] = max(0, B["6b"])
    B["9"] = B["7"] - B["8"]
    B["11"] = dollars(D(B["9"]) * data["alternative_business_percent"] / 100)
    B["12"] = max(0, -B["6b"])
    return B if B["9"] or B["12"] else None


REASONS = ("none", "military", "railroad", "disability")


def retirement(ret, fd, q, data, notes):
    """Lines 20a and 20b by person: {person: [taxable, excludable]}."""
    out, iras = {who: [0, 0] for who in fd["people"]}, {}
    for i, x in enumerate(ret["retirement_income"], 1):
        name, who, total = f"retirement_income #{i}", x["owner"], money(x["box1"]) - money(x.get("rolled_over"))
        if str(x["code"]).upper() in ("G", "Q") or not total:
            continue
        if money(x.get("charity_direct")):
            raise Unsupported(f"{name}: New Jersey has no rule on its site for money sent straight from an IRA to a charity, so this skill can't say how much is taxed.")
        if x["kind"] == "ira":
            iras[who] = iras.get(who, 0) + dollars(total)
            continue
        reason = x.get(f"{KEY}_reason")
        if reason not in REASONS:
            raise InputError(f"{name}: {KEY}_reason must be one of {', '.join(REASONS)}.")
        if reason in ("military", "railroad") or reason == "disability" and data["year"] - fd["people"][who]["_born"].year < data["retirement"]["disability_age"]:
            continue
        taxed = part_of(x, f"{KEY}_taxable", name, total, "It's the part New Jersey taxes, which isn't box 2a if they paid into the plan. references/states/nj.md says how to work it out.")
        out[who][0] += taxed
        out[who][1] += total - taxed
    for who, total in iras.items():                                                     # Worksheet C
        x, name = (q.get("iras") or {}).get(who), f"{KEY}.iras.{who}"
        if not isinstance(x, dict):
            raise InputError(f"{name} is missing. New Jersey taxed IRA contributions going in, so it needs value, what all their IRAs were worth on December 31, and contributions_already_taxed, line 15 of last year's Worksheet C or everything they put in themselves that hasn't come back out.")
        value, paid = (dollars(part_of(x, k, name, D("Infinity"), why)) for k, why in (("value", "It's what all their IRAs were worth on December 31."), ("contributions_already_taxed", "It's what they put in themselves that hasn't come back out yet, not rollovers.")))
        whole = value + total
        taxed = dollars(D(total) * max(0, whole - paid) / whole)
        out[who][0] += taxed
        out[who][1] += total - taxed
        if paid > total - taxed:
            notes.append(f"Keep this for next year's New Jersey return: ${paid - total + taxed:,} of what the {who} put into IRAs has been taxed and is still inside.")
    return out


def exclusions(fd, q, E, L, pensions, own, data):
    """Lines 28a and 28b, with Worksheet D. own() gives one person's share of line 27."""
    r, status, people, income = data["retirement"], fd["status"], fd["people"], L["27"]
    old = [w for w, p in people.items() if data["year"] - p["_born"].year >= r["age"]]
    able = [w for w, p in people.items() if w in old or p["blind"] or E["disabled"][w]]
    a = b = 0
    share = next((D(1) if top == r["full_up_to"] else D(x) / 100 for top, x in [(r["full_up_to"], None)] + [(x["up_to"], x.get(status, x["other"])) for x in r["part"]] if income <= top), D(0))
    most = by_status(r["most"], status) if income <= r["full_up_to"] else dollars(income * share)
    if share:
        pension = sum(pensions[w][0] for w in able)
        a = min(most, dollars(pension * share))
        if old and L.get("15", 0) + L.get("18", 0) <= r["earned_most"]:
            b = max(0, most - a)
            if len(old) < len(people) and b:
                b = min(b, max(0, own(old[0]) - dollars(pensions[old[0]][0] * share)))
    if old and flag(q, "no_social_security", KEY):
        b += by_status(r["special"], status)
    return a, b


def deductions(q, L, data):
    """Lines 31, 32 and 37."""
    x, c, name = q.get("medical") or {}, data["college"], f"{KEY}.medical"
    spent = part_of(x, "expenses", name, D("Infinity"), "It's all they paid themselves for doctors, dentists, prescriptions and health insurance, even if they don't itemize.")
    L["31"] = max(0, dollars(spent) - dollars(D(L["29"]) * data["medical_floor_percent"] / 100))
    L["32"] = dollars(part_of(q, "alimony_paid", KEY, D("Infinity"), "Ask about court-ordered alimony they paid, even if the federal return leaves it out. Not child support."))
    for line, key, why in (("37a", "njbest", "It's what they put into NJBEST, New Jersey's own 529 plan."), ("37b", "njclass", "It's what they paid on NJCLASS student loans, principal and interest."),
                           ("37c", "nj_tuition", "It's tuition they paid to New Jersey colleges for themselves or a dependent.")):
        n = dollars(part_of(q, key, KEY, D("Infinity"), why))
        L[line] = min(n, c[key]) if L["29"] <= c["income_most"] else 0


def home_costs(q, E, L, data):
    """Line 40a, and line 1 of Worksheet H, which is a base year's tax for Senior Freeze households."""
    x, name = q.get("home"), f"{KEY}.home"
    if not isinstance(x, dict) or x.get("kind") not in ("owner", "renter", "both", "none"):
        raise InputError(f"{name} is missing. Say what kind of main home they had: {{\"kind\": \"owner\"}}, renter, both or none.")
    if x["kind"] == "none" or not flag(x, "qualifies", name) or not L["taxed"] and not E["7"] + E["8"]:
        return 0, 0
    any_amount = D("Infinity")
    owned = part_of(x, "property_tax", name, any_amount, "It's their share of the property tax due and paid on the home in the year.") if x["kind"] != "renter" else D(0)
    rent = part_of(x, "rent", name, any_amount, "It's their share of the rent paid in the year.") if x["kind"] != "owner" else D(0)
    paid = dollars(owned + rent * data["property_tax"]["rent_percent"] / 100)
    base = x.get("senior_freeze_base")
    return paid, paid if base is None else dollars(money(base, f"{name}.senior_freeze_base"))


def care_and_child_credits(fd, taxable, data):
    """Lines 64 and 65, and how many children count."""
    percent = next((p for top, p in data["child_care"] if taxable <= top), 0)
    c = data["child_credit"]
    young = sum(d["_born"].year >= c["born_from"] for d in fd["deps"])
    return dollars(D((fd["s3"] or {}).get("2") or 0) * percent / 100), young * next((n for top, n in c["rows"] if taxable <= top), 0), young


def earned_income_credit(ret, fd, q, data):
    """Line 58: a share of the federal credit, or a flat amount for people who only miss its age test."""
    import engine
    F, e, status, people = fd["f1040"], fd["data"]["eitc"], fd["status"], fd["people"]
    if F["27a"]:
        return dollars(D(F["27a"]) * data["eitc"]["percent"] / 100)
    limit = by_status(e["limits"], status)[0]
    if not 0 < fd["earned"] < limit or F["11a"] >= limit or fd["investment"] + F["2a"] > e["investment_income_limit"] or not ret["main_home_in_us_over_half_year"] or ret.get("married_but_lived_apart"):
        return 0
    claimable = any(p["can_be_claimed_as_dependent"] for p in people.values())
    if status != "mfj" and (claimable or ret["eitc"]["qualifying_child_of_another"]) or engine.eic_children(ret, fd["deps"], people, data["year"]):
        return 0
    if not any(data["year"] - p["_born"].year >= data["eitc"]["age"] for p in people.values()):
        return 0
    # The federal rules only ask a joint return's people if they could be claimed when it isn't joint. New Jersey asks if anyone listed them.
    return 0 if claimable and flag(q, "listed_as_dependent", KEY) else data["eitc"]["flat"]


def health(q, fd, L, data, notes):
    """Schedule NJ-HCC and Worksheet L."""
    x, r, name = q.get("health_coverage"), data["health"], f"{KEY}.health_coverage"
    if not isinstance(x, dict) or not isinstance(x.get("uninsured_now"), list):
        raise InputError(f"{name} is missing. It needs all_year, true if everyone on the return had health insurance in every month, and uninsured_now, a list of who has none today.")
    members = {w: (full_name(p), p["_born"]) for w, p in fd["people"].items() if not p["can_be_claimed_as_dependent"]}
    members.update({d["first"]: (full_name(d), d["_born"]) for d in fd["deps"]})
    H = {"now": bool(x["uninsured_now"]), "help": False, "yes": False, "pay": 0, "members": []}
    known = [*fd["people"], *(d["first"] for d in fd["deps"])]
    if set(x["uninsured_now"]) - set(known):
        raise InputError(f"{name}.uninsured_now can only have: {', '.join(known)}.")
    if H["now"]:
        H["help"] = flag(x, "get_covered_help", name)
        notes.append(f"Someone has no health insurance now, so New Jersey also wants its NJ-EZ Enroll form with the return. This skill doesn't fill it in: {data['sources']['ez_enroll']}."
                     + (" Answer Yes at its Step 3, to match line 53b." if H["help"] else ""))
    if not L["taxed"]:
        return H
    if flag(x, "all_year", name) or not members:
        return dict(H, yes=True)
    months, numbers = x.get("months") or {}, x.get("exemptions") or {}
    for who, (full, born) in members.items():
        m = months.get(who)
        if not isinstance(m, list) or set(m) - set(range(1, 13)):
            raise InputError(f"{name}.months needs a list for {who} with the months, 1 to 12, when they had health insurance (one day counts) or an exemption. Use [] if none.")
        H["members"].append({"who": who, "name": full, "months": sorted(set(m)), "exemption": str(numbers.get(who) or ""), "adult": data["year"] - born.year - ((born.month, born.day) > (1, 1)) >= r["adult_age"]})
    if len(members) > 5:
        raise Unsupported("Schedule NJ-HCC has room for five people.")
    missed = {w["who"]: 12 - len(w["months"]) for w in H["members"]}
    gap = sum(missed.values())
    if not gap or H["help"]:
        return H
    theirs = dollars(part_of(x, "dependents_income", name, D("Infinity"), "It's all the income of the dependents on the return, including tax-exempt interest.")) if fd["deps"] else 0
    income = D(max(0, L["27"] + L["16b"] + theirs - by_status(data["filing_threshold"], fd["status"]))) * D(r["income_percent"]) / 100
    never = gap == 12 * len(members)
    each_one = lambda w: D(r["adult" if w["adult"] else "child"]) if never else missed[w["who"]] * D(r["adult_month" if w["adult"] else "child_month"])
    flat = min(D(r["flat_most"]), sum(each_one(w) for w in H["members"]))
    H["pay"] = dollars(min(max(flat, income * gap / (12 * len(members))), D(r["most"][len(members) - 1])))
    notes.append(f"New Jersey charges ${H['pay']:,} for the months without health insurance. A gap under three months, low income or insurance that cost too much can excuse it, but they have to apply for an exemption number first. See {data['sources']['health_exemptions'].split('www.')[1]}.")
    return H


COLUMNS = (("A", "59", "ui_wf_swf", "UI/WF/SWF"), ("B", "60", "disability_insurance", "disability insurance"), ("C", "61", "family_leave", "family leave insurance"))


def excess_contributions(fd, data, notes):
    """Form NJ-2450, one for each person whose employers together took too much."""
    out = {}
    for who, p in fd["people"].items():
        jobs = {}
        for w in fd["w2s"]:
            mine = [r for r in w.get("state") or [] if r.get("state") == "NJ"]
            if w["owner"] == who and mine:
                jobs.setdefault(w["employer"], []).append((w, mine))
        if len(jobs) < 2:
            continue
        rows = []
        for employer, slips in jobs.items():
            row = {"employer": employer, "w": slips[0][0], "wages": sum(money(r.get("wages")) for _, mine in slips for r in mine), "plan": next((r["private_plan"] for _, mine in slips for r in mine if r.get("private_plan")), "")}
            for col, _, key, what in COLUMNS:
                for _, mine in slips:
                    if all(r.get(key) is None for r in mine):
                        raise InputError(f"The W-2 from {employer}: {key} is missing from its New Jersey row. It's in box 14 or 19. The {who} had two or more employers, so some may come back. Enter 0 if none.")
                took, most = sum(money(r.get(key)) for _, mine in slips for r in mine), D(data["contributions"][col])
                if took > most:
                    notes.append(f"{employer} withheld ${took:,.2f} of {what} from the {who}, and the most is ${most}. Only the employer can give back the part over that.")
                row[col] = min(took, most)
            rows.append(row)
        N = {"rows": rows}
        for col, line, _, _ in COLUMNS:
            N[f"2{col}"] = sum(r[col] for r in rows)
            N[line] = max(D(0), N[f"2{col}"] - D(data["contributions"][col]))
        if any(N[line] for _, line, _, _ in COLUMNS):
            if len(rows) > 5:
                raise Unsupported("Form NJ-2450 has room for five employers.")
            out[who] = N
    return out


# ---------------------------------------------------------------- forms

# New Jersey's names for its boxes are often wrong or used twice, so these were matched by where each box is on the page.
# (first, last) is a whole row: one box for each digit, or a box for dollars and one for cents.
NJ1040 = {
    "ssn": ("undefined", "Text8"), "sp_ssn": ("undefined_3", "Text14"), "town_code": ("CM4", "CM1"),
    "name": "Last Name First Name Initial Joint Filers enter first name and middle initial of each Enter spousesCU partners last name ONLY if different",
    "street": "SpousesCU Partners SSN if filing jointly", "city": "CountyMunicipality Code See Table page 50", "state": "State", "zip": "ZIP Code", "15": ("15", "Text106"),
    "16a": ("undefined_43", "112"), "16b": ("16b", "117"), "17": ("17", "123"), "18": ("18", "129"), "19": ("19", "135"), "20a": ("20a", "141"), "20b": ("20b", "146"), "25": ("25", "176"),
    "26": ("26", "182"), "27": ("263", "188"), "28a": ("28a", "193"), "28b": ("28b", "198"), "28c": ("28c", "203"), "29": ("270", "209"), "30": ("30", "214"), "31": ("31", "219"),
    "32": ("32", "224"), "35": ("35", "239"), "37a": ("38b Block", "261"), "37b": ("264", "269"), "37c": ("271", "276"), "38": ("278", "250"), "39": ("279", "256"), "40a": ("39", "24539a#2"),
    "41": ("undefined_116", "Text18"), "42": ("Enter Code4332", "Text41"), "43": ("Enter Code4332243ew", "Text63"), "45": ("Enter Code4332243ewR@434", "Text110"),
    "50": ("Enter Code4332243ew6576z66z##", "Text130"), "51": ("50", "50_7"), "53c": ("52", "Text145"), "54": ("Enter Code4332243ew^^%$#", "Text152"), "55": ("undefined_1471qerw", "Text157"),
    "56": ("Text161", "Text164"), "57": ("56!#$$", "Text159"), "58": ("58", "Text172"), "59": ("59", "Text175"), "60": ("Text165", "Text178"), "61": ("60", "Text178"),
    "64": ("undefined_168", "Text196"), "65_count": "64", "65": ("undefined_162", "Text186"), "66": ("undefined_167", "Text204"), "67": ("67AA12vvff434tei7yt#", "Text20711231167AA12vvff434te"),
    "68": ("74112###5z5643", "Text23312###5z564312###5z5643"), "79": ("754112###", "Text238"), "80": ("764112###", "Text244"), "extension": "Check Box18/Yes", "moved": "Check Box20/Yes",
    "digital_yes": "Groupda/0", "digital_no": "Groupda/1", "single": "Group1/Choice1", "mfj": "Group1/Choice2", "hoh": "Group1/Choice4", "qss": "Group1/Choice5", "died_2023": "Group1qualwi5ab/0",
    "died_2024": "Group1qualwi5ab/1", "6s": "Check Box39/Yes", "7t": "Check Box41/Yes", "7s": "Check Box42/Yes", "8t": "Check Box43/Yes", "8s": "Check Box44/Yes", "9t": "Check Box45/Yes",
    "9s": "Check Box46/Yes", "n6": "Domestic", "n7": "undefined_9", "n8": "undefined_10", "n9": "undefined_11", "n10": ("Text47", "undefined_12"), "n11": ("Text48", "undefined_13"),
    "n12": ("Text49", "undefined_14"), "a6": "x  1000", "a7": "x  1000_2", "a8": "x  1000_3", "a9": "x  6000", "a10": "x  1500", "a11": "x  1500_2", "a12": "x  1000_4",
    "13": ("undefined_15", "Text53"), "owner": "Group182/Choice1", "renter": "Group182/Choice2", "both": "Group182/Choice3", "53a": "Check Box146aabb/Yes", "53b": "Check Box146aabbffdd/Yes",
    "53c_oval": "Check Box147/Yes", "name2": "Names as shown on Form NJ1040", "ssn2": "Your Social Security Number", "name3": "Names as shown on Form NJ1040_2",
    "ssn3": "Your Social Security Number_2", "name4": "Names as shown on Form NJ1040_3", "ssn4": "Your Social Security Number_3", "d1_name": "Last Name First Name Middle Initial 1",
    "d1_ssn": ("undefined_18", "Text59"), "d1_year": ("Birth Year", "Text62"), "d1_none": "Check Box63/Yes", "d2_name": "Last Name First Name Middle Initial 2",
    "d2_ssn": ("undefined_21", "Text69"), "d2_year": ("Text70", "Text73"), "d2_none": "Check Box74/Yes", "d3_name": "Last Name First Name Middle Initial 3", "d3_ssn": ("undefined_25", "Text79"),
    "d3_year": ("Text80", "Text83"), "d3_none": "Check Box84/Yes", "d4_name": "Last Name First Name Middle Initial 4", "d4_ssn": ("undefined_29", "Text89"), "d4_year": ("Text90", "Text93"),
    "d4_none": "Check Box94/Yes"
}
DOP = {
    "name": "Names as shown on Form NJ1040", "ssn": "Social Security Number", "2": ("Capital Gains Distributions_2", "f7a"),
    "4": ("Net Gains Add lines 1 2 and 3 Enter here and on line 19 If loss enter ZERO here and make no entry on line 19", "f9a")
}
BUS_1 = {
    "name": "Names as shown on Form NJ1040", "ssn": "Social Security Number", "4": ("4_2", "Paty111ada44"), "name1": "Business Name1", "id1": "Social Security Number Federal EIN1",
    "p1": ("Text1", "Paty111ada"), "name2": "Business Name2", "id2": "Social Security Number Federal EIN2", "p2": ("Text2", "Paty111ada22"), "name3": "Business Name3",
    "id3": "Social Security Number Federal EIN3", "p3": ("Text3", "Paty111ada33")
}
BUS_2 = {
    "name": "Name of Estate or Trust as shown on Form NJ1040", "ssn": "SSN", "1a": ("4a", "6b_2116446"), "1b": ("1b", "6b_2ewfSDFvzfqwajkg;8"), "5b": ("5b", "6b_2ewfSDFvz"),
    "6a": ("5a", "6b_2aa11ss12s1aa"), "6b": ("6b", "6b_2"), "7": ("7", "6b_2aa11ss12s1"), "8": ("8", "6b_2aa11ss12"), "9": ("9", "6b_2aa11ss"), "11": ("Adjustment Percentage", "6b_2aa11"),
    "12": ("fill_20", "6b_2aa")
}
HCC = {
    "name": "Names as shown on Form NJ1040", "ssn": "Social Security Number", "yes": "Group1/Choice1", "no": "Group1/Choice2"
}
NJ2450 = {
    "name": "Names as shown on Form NJ1040", "ssn": "Social Security Number", "claimant": "Claimant Name", "claimant_ssn": "Claimant SSN", "address": "Address", "city": "City", "state": "State",
    "zip": "ZIP Code", "2A": "Total Deducted Add lines 1A through 1F Enter here", "2B": "2Total Deducted Add lines 1A through 1F Enter here",
    "2C": "3Total Deducted Add lines 1A through 1F Enter here", "59": "14620Subtract line 3 column A from line 2 column A Enter on line 58 of the NJ1040",
    "60": "14620Subtract line 3 column A from line 2 column A Enter on line 58 of the NJ1040", "61": "2752Subtract line 3 column C from line 2 column C Enter on line 60 of the NJ1040"
}
VOUCHER = {
    "ssn": ("1", "9"), "name": "Last Name First Name Initial", "street": "Home Address Number and Street including apartment number", "city": "City Town Post Office", "state": "State",
    "zip": "ZIP Code", "79": ("10", "18")
}

_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "July", "Aug", "Sept", "Oct", "Nov", "Dec")
for _i, _n in enumerate(("1", "12", "123", "124", "1245"), 1):
    HCC.update({f"m{_i}_{_m}": f"{_x}{_n}/Yes" for _m, _x in enumerate(_MONTHS, 1)})
    HCC[f"m{_i}_7"] = f"July2{_n[1:]}/Yes"
    _long = "12345"[:_i]
    HCC.update({f"name{_i}": f"Name{_long}", f"ssn{_i}": f"SS{_long}", f"exemption{_i}": (f"E{_long}", f"E11{_long[1:]}")})
HCC.update({"m2_3": "Mar12aa/Yes", "m4_3": "Mar12/Yes", "m5_3": "Mar125/Yes"})
for _i in range(1, 7):
    _n = "" if _i == 1 else f"_{_i}"
    DOP.update({f"a{_i}": f"Kind of property and description1{_n}", f"b{_i}": f"Date acquired mmddyyyy1{_n}", f"c{_i}": f"Date sold mmddyyyy1{_n}", f"d{_i}": f"Gross sales price1{_n}",
                f"e{_i}": f"Cost or other basis as adjusted see instructions and expense of sale1{_n}", f"f{_i}": (f"f{_i}", f"f{_i}a")})
for _i in range(1, 6):
    _n = "" if _i == 1 else str(_i)
    NJ2450.update({f"name{_i}": f"Name{_i}", f"id{_i}": f"Fed Emp ID{_n}", f"plan{_i}": f"Private Plan{_n}", f"wages{_i}": "Wages12" if _i in (2, 3) else f"Wages1{_n}", f"A{_i}": f"A{_i}", f"B{_i}": f"B{_i}", f"C{_i}": f"C{_i}"})


def last_first(people):
    """SAMPLE, MARIA T & JAMES. The spouse's last name only shows if it's different."""
    you, sp = people["taxpayer"], people.get("spouse")
    return (f"{surname(you)}, {given(you)}" + (f" & {given(sp)}" + (f" {surname(sp)}" if surname(sp) != surname(you) else "") if sp else "")).upper()


class NewJersey(State):
    CODE, NAME, KEY, AGENCY = "NJ", "New Jersey", KEY, "New Jersey Division of Taxation"
    TAXES_UNEMPLOYMENT = False
    SAME_TAX = ("PA",)
    OPTIONAL = ("extension_payment", "federal_extension", "address_changed")
    MAPS = {"nj-1040": NJ1040, "schedule-nj-dop": DOP, "schedule-nj-bus-1": BUS_1, "schedule-nj-bus-2": BUS_2, "schedule-nj-hcc": HCC, "nj-2450": NJ2450, "nj-1040-v": VOUCHER}

    def pay(self, fd, notes):
        """Box 16 of every W-2. Returns (wages, tax withheld)."""
        wages, held = D(0), D(0)
        for w, here, withheld in self.w2s(fd):
            rows = w.get("state") or []
            mine = [r for r in rows if r.get("state") == self.CODE]
            if any(money(r.get("local_tax")) for r in rows):
                raise Unsupported(f"The W-2 from {w['employer']} shows a city wage tax, such as Philadelphia's. New Jersey gives a credit for that on Schedule NJ-COJ, which this skill doesn't do yet.")
            if not mine:
                raise InputError(f"The W-2 from {w['employer']} has no New Jersey wages in boxes 15 and 16. New Jersey taxes its residents on all their pay. Add a New Jersey row to it with the wages under New Jersey's rules (box 16) and tax 0.")
            if any(r.get("wages") in (None, "") for r in mine):
                raise InputError(f"The W-2 from {w['employer']} is missing its New Jersey wages (box 16). They're often more than box 1.")
            if any(money(r.get("tax")) for r in rows if r.get("state") == "PA"):
                notes.append(f"{w['employer']} withheld Pennsylvania tax. New Jersey residents don't owe Pennsylvania tax on pay, so file Form PA-40 with Pennsylvania to get it back, and give the employer Form REV-419.")
            wages, held = wages + here, held + withheld
        return wages, held

    def compute(self, ret, fd, q, data, notes):
        people, status = fd["people"], fd["status"]
        if q.get("municipality_code") not in data["municipalities"]:
            raise InputError(f"{KEY}.municipality_code needs the 4-digit code of the town where they live now, such as \"0409\" for Cherry Hill. data/{data['year']}/{KEY}.json lists them.")
        if status == "qss" and ret.get("spouse_death_year") not in (data["year"] - 2, data["year"] - 1):
            raise InputError(f"spouse_death_year is missing. New Jersey asks when the spouse died, and it has to be {data['year'] - 2} or {data['year'] - 1}.")
        if len({d["first"] for d in fd["deps"]}) < len(fd["deps"]):
            raise InputError("Two dependents have the same first name, and New Jersey's answers go by first name. Add a middle initial to first for one of them, such as \"Ana M\".")
        if flag(q, "taxed_elsewhere", KEY):
            raise Unsupported("New Jersey gives a credit for tax paid to another state or city on Schedule NJ-COJ. This skill doesn't do that yet, and without it the tax would be too high.")
        if flag(q, "special_income", KEY):
            raise Unsupported("One of the special kinds of income in references/states/nj.md needs a form or a rule this skill doesn't have for New Jersey.")
        if flag(q, "other_credits", KEY):
            raise Unsupported("New Jersey's Wounded Warrior Caregivers, Sheltered Workshop, Gold Star and organ donor credits, its conservation, Health Enterprise Zone, Archer MSA and organ donor deductions aren't supported.")

        wages, held = self.pay(fd, notes)
        E = exemptions(q, fd, data)
        L, enclose = {"15": dollars(wages)}, []
        money_in = interest_and_dividends(ret, fd, q, people)
        for k in ("16a", "16b", "17"):
            L[k] = dollars(sum((n for line, _, _, n in money_in if line == k), D(0)))
        shops, rows = businesses(ret, fd, q), sales(ret, q, people, notes)
        L["18"] = max(0, sum(s["profit"] for s in shops))
        DOP = {"rows": rows, "2": dollars(sum((n for line, _, _, n in money_in if line == "19"), D(0)))}
        DOP["4"] = L["19"] = max(0, sum(s["f"] for s in rows) + DOP["2"])
        pensions = retirement(ret, fd, q, data, notes)
        L["20a"], L["20b"] = (dollars(sum(x[i] for x in pensions.values())) for i in (0, 1))
        L["25"] = self.amount(q, "alimony_received", "Ask about court-ordered alimony they got, even if the federal return leaves it out. Not child support.")
        L["26"] = (fd["s1"] or {}).get("8v", 0)
        L["27"] = sum(L[k] for k in ("15", "16a", "17", "18", "19", "20a", "25", "26"))

        def own(who):
            """One spouse's part of line 27, with half of what's joint."""
            if L["25"] or L["26"]:
                raise Unsupported("One spouse is 62 or older and the other isn't. This skill can't split alimony or crypto rewards between them for New Jersey's retirement exclusion.")
            parts = [(line, whose, n) for line, whose, _, n in money_in if line != "16b"] + [("19", s["who"], D(s["f"])) for s in rows]
            if any(whose is None and n for _, whose, n in parts):
                raise InputError("One spouse is 62 or older and the other isn't, so New Jersey's retirement exclusion only covers the older one's income. Add owner (taxpayer, spouse or joint) to every interest, dividends and sales entry.")
            if any(whose == SPLIT and n for _, whose, n in parts):
                raise Unsupported("One spouse is 62 or older and the other isn't, and both have funds or health savings accounts. This skill can't tell whose share came from US government bonds, or which account earned what, for New Jersey's retirement exclusion.")
            mine = {line: sum((n / (2 if whose == "joint" else 1) for k, whose, n in parts if k == line and whose in (who, "joint")), D(0)) for line in ("16a", "17", "19")}
            mine["15"] = sum(money(r.get("wages")) for w in fd["w2s"] if w["owner"] == who for r in w["state"] if r["state"] == self.CODE)
            mine["18"] = sum(s["profit"] for s in shops if s["owner"] == who)
            return dollars(sum(max(D(0), n) for n in mine.values()) + pensions[who][0])
        L["28a"], L["28b"] = exclusions(fd, q, E, L, pensions, own, data)
        L["28c"] = L["28a"] + L["28b"]
        L["29"] = max(0, L["27"] - L["28c"])
        federal = fd["f1040"]["2a"] + fd["f1040"]["2b"]
        if L["16b"] > data["exempt_interest_list_over"]:
            enclose.append("A list of the tax-exempt interest on line 16b: " + "; ".join(f"{name} ${dollars(n):,}" for line, _, name, n in money_in if line == "16b" and n) + ".")
        if L["16a"] + L["16b"] != federal:
            enclose.append(f"The interest on lines 16a and 16b is ${L['16a'] + L['16b']:,}, and the federal return has ${federal:,}. " + "The difference is interest that came through funds, which New Jersey counts as dividends or exempt interest" + (", and earnings in a health savings account." if fd["hsa"] else "."))
        L["13"] = E["total"]
        BUS2 = alternative(q, shops, L, data)
        if BUS2 and BUS2["12"]:
            notes.append(f"Keep this for next year's New Jersey return: a business loss of ${BUS2['12']:,} carries over (Schedule NJ-BUS-2, line 12).")
        L["taxed"] = L["29"] > by_status(data["filing_threshold"], status)
        L["40a"], base = home_costs(q, E, L, data)
        off, credit, L["56"] = min(base, data["property_tax"]["most"]), data["property_tax"]["credit"], 0
        if L["taxed"]:
            L["30"] = L["13"]
            deductions(q, L, data)
            L["35"] = BUS2["11"] if BUS2 else 0
            L["38"] = sum(L[k] for k in ("30", "31", "32", "35", "37a", "37b", "37c"))
            L["39"] = L["42"] = max(0, L["29"] - L["38"])
            if off:                                                                     # Worksheet H, but counting the credits that depend on line 42
                less = max(0, L["39"] - off)
                saves = tax(L["39"], status, data) - tax(less, status, data)
                more = sum(care_and_child_credits(fd, less, data)[:2]) - sum(care_and_child_credits(fd, L["39"], data)[:2])
                if saves >= credit or saves + more > credit:
                    L["41"], L["42"] = off, less
                    if saves < credit:
                        notes.append(f"New Jersey's Worksheet H would point to the ${credit} property tax credit, but it doesn't look at the credits for children. The deduction makes those ${more:,} bigger, so this return takes the deduction.")
                else:
                    L["56"] = credit
            L["43"] = L["45"] = L["50"] = tax(L["42"], status, data)
        elif off:
            L["56"] = credit

        L["51"] = self.use_tax(q, L["29"], data["use_tax"])
        if q.get("use_tax") == "table":
            L["51"] = dollars(L["51"] + part_of(q, "big_purchases", KEY, D("Infinity"), "It's what they spent on things costing $1,000 or more each with no sales tax. The state's estimate leaves those out.") * D(data["use_tax"]["rate"]) / 100)
        HCC = health(q, fd, L, data, notes)
        L["53c"] = HCC["pay"]
        L["54"] = L.get("50", 0) + L["51"] + L["53c"]
        L["58"] = earned_income_credit(ret, fd, q, data)
        N2450 = excess_contributions(fd, data, notes)
        for _, line, _, _ in COLUMNS:
            L[line] = dollars(sum(n[line] for n in N2450.values()))
        L["64"], L["65"], young = care_and_child_credits(fd, L.get("42", 0), data)
        held += sum(x[-1] for x in self.payers({k: [dict(x, owner="taxpayer") for x in ret.get(k) or []] for k in ("interest", "dividends", "retirement_income", "unemployment", "ssa_1099")}, people))
        L["55"] = dollars(held)
        L["57"] = self.estimated(ret) + self.last_years_credit(q, "It's line 69 of last year's NJ-1040.") + self.extension(q)
        credits = sum(L.get(str(k), 0) for k in range(55, 66) if k != 57)
        L["66"] = credits + L["57"]
        L["67"] = L["79"] = max(0, L["54"] - L["66"])
        L["68"] = L["80"] = max(0, L["66"] - L["54"])

        if L.get("50", 0) - credits >= data["estimated_tax_from"]:
            notes.append("New Jersey may add interest for paying too little during the year (Form NJ-2210). Line 52 is left blank, and the state will bill you if any applies.")
        notes.append("New Jersey also sends money back for property tax or rent, and it isn't on this return: ANCHOR (owners and renters), Senior Freeze and Stay NJ (65 or older, or on Social Security disability). "
                     f"Each year has its own application and deadline. See {data['sources']['property_tax_relief'].split('www.')[1]}.")
        cover = [(LABELS[k] + f" (line {k})", L[k]) for k in ("29", "42", "43", "55", "57") if L.get(k)]
        sheets = {"Form NJ-1040": {k: (LABELS[k], v) for k, v in L.items() if v and k in LABELS}}
        return {"refund": L["80"], "owed": L["79"], "cover": cover, "sheets": sheets, "L": L, "E": E, "DOP": DOP, "BUS1": shops, "BUS2": BUS2, "HCC": HCC, "2450": N2450, "young": young, "enclose": enclose, "federal_b": L["16a"] > data["schedule_b_over"]}

    def forms(self, ret, fd, st, private, folder):
        L, E, H, people, deps, a, S = st["L"], st["E"], st["HCC"], fd["people"], fd["deps"], ret["address"], self.statement(ret, fd, st, private)
        q, you, name, out = ret[KEY], private.get("taxpayer_ssn"), last_first(people), []
        home = {"street": " ".join(str(x) for x in (a["street"], a.get("apt") and f"Apt {a['apt']}") if x).upper(), "city": a["city"].upper(), "state": a["state"], "zip": a["zip"]}
        v = {**{k: x for k, x in L.items() if k in NJ1040 and (x or k in ("13", "29", "51"))}, **home, "name": name, "ssn": you, "sp_ssn": private.get("spouse_ssn") if "spouse" in people else "", "town_code": q["municipality_code"], fd["status"]: True,
             "digital_yes": ret["digital_assets"], "digital_no": not ret["digital_assets"], "extension": bool(q.get("federal_extension")), "moved": bool(q.get("address_changed")),
             "6s": "spouse" in people, "53a": H["now"], "53b": H["help"], "53c_oval": L["taxed"], "65_count": str(st["young"]) if L["65"] else "", **({q["home"]["kind"]: True} if L["40a"] else {})}
        if fd["status"] == "qss":
            v[f"died_{ret['spouse_death_year']}"] = True
        for k in ("7", "8", "9"):
            v.update({f"{k}{who[0]}": True for who in E["who"][k]})
        for k in ("6", "7", "8", "9", "10", "11", "12"):
            if E[k]:
                v.update({f"n{k}": f"{E[k]:>2}" if int(k) > 9 else str(E[k]), f"a{k}": E[k] * st["data"]["exemptions"][k]})
        for i, d in enumerate(deps, 1):
            v.update({f"d{i}_name": f"{surname(d)}, {given(d)}".upper(), f"d{i}_ssn": anyone_ssn(f"dependent {i}", private), f"d{i}_year": str(d["_born"].year), f"d{i}_none": d["first"] in q["health_coverage"]["uninsured_now"]})
        for page in (2, 3, 4):
            v.update({f"name{page}": name, f"ssn{page}": ssn(you)})
        out.append(("Form NJ-1040", self.fill(folder, st, "nj-1040", v)))

        head = {"name": name, "ssn": ssn(you)}
        if st["DOP"]["rows"] or st["DOP"]["2"]:
            v = {**head, "2": st["DOP"]["2"] or None, "4": st["DOP"]["4"]}
            for i, r in enumerate(st["DOP"]["rows"], 1):
                v.update({f"{k}{i}": r[k] for k in "abcdef"})
            out.append(("Schedule NJ-DOP", self.fill(folder, st, "schedule-nj-dop", v)))
        if st["BUS1"]:
            v = {**head, "4": sum(s["profit"] for s in st["BUS1"])}
            for i, s in enumerate(st["BUS1"], 1):
                v.update({f"name{i}": s["name"], f"id{i}": ssn(private.get(f"{s['owner']}_ssn")), f"p{i}": s["profit"]})
            out.append(("Schedule NJ-BUS-1", self.fill(folder, st, "schedule-nj-bus-1", v)))
        if st["BUS2"]:
            out.append(("Schedule NJ-BUS-2", self.fill(folder, st, "schedule-nj-bus-2", {**head, **st["BUS2"]})))
        if L["taxed"]:
            v = {**head, "yes": H["yes"], "no": not H["yes"]}
            for i, m in enumerate(H["members"], 1):
                who = m["who"] if m["who"] in people else f"dependent {[d['first'] for d in deps].index(m['who']) + 1}"
                v.update({f"name{i}": m["name"], f"ssn{i}": ssn(anyone_ssn(who, private)), f"exemption{i}": m["exemption"], **{f"m{i}_{n}": True for n in m["months"]}})
            out.append(("Schedule NJ-HCC", self.fill(folder, st, "schedule-nj-hcc", v)))
        for who, n in st["2450"].items():
            v = {**head, "claimant": full_name(people[who]), "claimant_ssn": ssn(private.get(f"{who}_ssn")), **{k: x for k, x in home.items() if k != "street"}, "address": home["street"]}
            for i, r in enumerate(n["rows"], 1):
                v.update({f"name{i}": r["employer"], f"id{i}": self.employer_id(fd, private, r["w"]), f"plan{i}": r["plan"], f"wages{i}": f"{r['wages']:,.2f}", **{f"{c}{i}": f"{r[c]:,.2f}" for c in "ABC"}})
            v.update({k: f"{n[k]:,.2f}" for k in ("2A", "2B", "2C", "59", "60", "61")})
            out.append((f"Form NJ-2450 ({people[who]['first']})", self.fill(folder, st, "nj-2450", v)))
        if S:
            out.append(("Statement for New Jersey", S))
        if st["federal_b"] or st["BUS1"] or L["64"]:
            out.append((FEDERAL_COPY, None))
        if st["owed"]:
            out.append(("Payment voucher NJ-1040-V", self.fill(folder, st, "nj-1040-v", {**home, "ssn": you, "name": last_first({"taxpayer": people["taxpayer"]}), "79": st["owed"]})))
        return out

    def fill(self, folder, st, form, values):
        """Rows of digit boxes, ovals and names that are used twice go on top of what pdfkit prints."""
        path, fields = self.blank(folder, st, form), self.MAPS[form]
        values = {k: x for k, x in values.items() if x is not None and x is not False and x != ""}
        sharing = {}
        for k, name in fields.items():
            sharing.setdefault(name, []).append(k)
        ours = {k: x for k, x in values.items() if x is not True and (isinstance(fields[k], tuple) or len(sharing[fields[k]]) > 1)}
        ovals = fields if form == "nj-1040" else ("yes", "no")
        pages = pdfkit.fill(path, fields, {k: x for k, x in values.items() if k not in ours}, self.FULL_NAMES, self.WRITE, ovals)
        blanks = [list(pdfkit.widgets(p)) for p in PdfReader(str(path)).pages]
        lost = set(ours)
        for page, boxes in zip(pages, blanks):
            buf = BytesIO()
            c = canvas.Canvas(buf, pagesize=(float(page.mediabox.width), float(page.mediabox.height)))
            for k, x in ours.items():
                spot = fields[k]
                if isinstance(spot, tuple):
                    first = next((r for n, r, *_ in boxes if n == spot[0]), None)
                    row = sorted((r[0], n, r) for n, r, options, *_ in boxes if first and not options and abs(r[1] + r[3] - first[1] - first[3]) < 14 and r[0] >= first[0])
                    row = [r for _, _, r in row[:next((i for i, b in enumerate(row, 1) if b[1] == spot[1]), 0)]]
                    text = [f"{x:,}" if x >= 0 else f"({-x:,})", "00"] if len(row) == 2 and isinstance(x, int) else list(f"{x}00".rjust(len(row)) if isinstance(x, int) else x)
                else:
                    row = sorted((r for n, r, *_ in boxes if n == spot), key=lambda r: -r[1])[sharing[spot].index(k):][:1]
                    text = [x]
                if not row:
                    continue
                if len(text) > len(row):
                    raise RuntimeError(f"{path.name}: {x} doesn't fit in {k}")
                for r, part_of_it in zip(row, text):
                    small = r[2] - r[0] < 25
                    pdfkit.draw_text(c, r, part_of_it, 1 if small and len(part_of_it) == 1 else None, pdfkit.COMB if small else 0, isinstance(spot, tuple))
                lost.discard(k)
            c.showPage()
            c.save()
            page.merge_page(PdfReader(BytesIO(buf.getvalue())).pages[0])
        if lost:
            raise RuntimeError(f"{path.name}: no place on the form for {sorted(lost)}")
        return pages

    def statement(self, ret, fd, st, private):
        """What New Jersey asks people to explain, on one page of our own."""
        if not st["enclose"]:
            return None
        you = private.get("taxpayer_ssn")
        return pdfkit.make_pdf([pdfkit.para(f"{ret['tax_year']} Form NJ-1040: statement", pdfkit.H1), pdfkit.para(escape(couple(fd["people"])) + (f", {ssn(you)}" if you else ""), pdfkit.ROW), pdfkit.steps([escape(t) for t in st["enclose"]])],
                               "Mail this page with your New Jersey return.")

    def filing(self, ret, fd, st, private):
        L, E, H, data, q = st["L"], st["E"], st["HCC"], st["data"], ret[KEY]
        attach, write = ["Put in every W-2" + (", and every 1099 that shows New Jersey tax withheld." if L["55"] else ".")] if fd["w2s"] else [], []
        if H["now"]:
            attach.append(f"Fill in the NJ-EZ Enroll form and put it in. It's at {data['sources']['ez_enroll'].split('www.')[1]}.")
        first = [text for k, text in (("7", "proof of age, such as a copy of a driver's license or birth certificate"), ("8", "the doctor's or Social Security's letter about the disability"), ("9", "the DD-214 or other discharge papers")) if E[k]]
        if first:
            attach.append("If this is the first New Jersey return to claim it, put in " + ", and ".join(first) + ".")
        if any("statement" in r["a"] or "VARIOUS" in (r["b"], r["c"]) for r in st["DOP"]["rows"]):
            attach.append("Put in the broker's list of trades.")
        if q.get("federal_extension"):
            attach.append("If you asked the IRS for more time on paper, put in a copy of that form.")
        if L["80"] == 1:
            attach.append("New Jersey only sends a refund of $1 or less if you ask, so put in a signed note that asks for it.")
        if st["2450"]:
            write.append("Sign and date each Form NJ-2450 too. The person named on it signs." + ("" if all(self.employer_id(fd, private, r["w"]) for n in st["2450"].values() for r in n["rows"]) else " Write in each employer's tax number, from box b of the W-2."))
        write.append("On Form NJ-1040 page 4, fill in Yes or No for the Gubernatorial Elections Fund if you want to. It doesn't change what you owe or get back.")
        return {"write": write, "attach": attach, "sign": "Form NJ-1040, page 4",
                "ssn_where": "They go on every page of Form NJ-1040, beside each dependent, and on each New Jersey schedule. Use blue or black ink.",
                "stack": "Don't staple, clip or tape anything.",
                "pay": "The easiest way is nj.gov/taxation. Then leave out the payment voucher, and fill in the oval under line 79. To pay by check, make it out to \"State of New Jersey - TGI\" and write your Social Security number and the tax year on it"
                       + (", both numbers on a joint return" if len(fd["people"]) > 1 else "") + ". Cut out the voucher and put both in the envelope.",
                "address": data["mail"]["payment" if st["owed"] else "refund"],
                "online": f"New Jersey also has its own free e-filing at {data['sources']['online'].split('www.')[1]}. It uses the numbers in this packet."
                          + (" The paper form has no place for a bank account, so the refund comes as a check." if st["refund"] else "")}
