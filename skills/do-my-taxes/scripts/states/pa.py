"""Pennsylvania, full-year residents: Form PA-40 with Schedules A, B, C, D, DC, O, SP and UE.

Pennsylvania doesn't start from federal income. It taxes each kind of income by its own rules, and a loss in one kind, or by one spouse, never lowers another.
"""
from datetime import date
from decimal import Decimal as D

from common import InputError, Unsupported, dollars, flag, money
from names import anyone_ssn, couple, full_name, provider_id
from states.base import FEDERAL_COPY, State

KEY = "pennsylvania"
JOB = {"owner", "employer", "duties", "union", "union_dues", "work_clothes", "work_clothes_what", "tools", "tools_what", "licenses", "licenses_what",
       "miles", "parking_and_tolls", "overnight_travel", "meals", "other", "reimbursed"}


LABELS = {"1a": "Pay", "1b": "Job expenses", "1c": "Pay after expenses", "2": "Interest", "3": "Dividends and capital gain distributions", "4": "Business profit or loss", "5": "Gain or loss from sales",
          "9": "Total Pennsylvania taxable income", "10": "Other deductions", "11": "Adjusted taxable income", "12": "Tax", "13": "Pennsylvania tax withheld", "14": "Credit from last year", "15": "Estimated payments",
          "16": "Extension payment", "18": "Other payments", "21": "Tax Forgiveness", "23": "Child care credit", "24": "Total payments and credits", "25": "Use tax", "26": "Tax due", "28": "Total payment",
          "29": "Overpayment", "30": "Refund"}


def owner(x, name, people):
    if len(people) == 1:
        return "taxpayer"
    if x.get("owner") not in (*people, "joint"):
        raise InputError(f"{name}: owner is missing. Pennsylvania keeps spouses' income apart, so say taxpayer, spouse or joint.")
    return x["owner"]


def by_owner(items, people):
    """{whose: {line: dollars}} from [(owner, {line: exact amount})]. Spouses each take half of what's joint, or share one schedule if everything is."""
    keys = {k for _, x in items for k in x}
    total = {k: dollars(sum((x.get(k, D(0)) for _, x in items), D(0))) for k in keys}
    if len(people) == 1 or all(who == "joint" for who, _ in items):
        return {"taxpayer" if len(people) == 1 else "joint": total}
    mine = {k: dollars(sum((x.get(k, D(0)) / (2 if who == "joint" else 1) for who, x in items if who != "spouse"), D(0))) for k in keys}
    return {"taxpayer": mine, "spouse": {k: total[k] - mine[k] for k in keys}}


def halves(x):
    """{person: amount} from {whose: amount}."""
    if "joint" not in x:
        return x
    mine = dollars(D(x["joint"]) / 2)
    return {"taxpayer": mine, "spouse": x["joint"] - mine}


def together(nets):
    """One spouse's loss can't lower the other's gain, but two losses add up."""
    gains = [x for x in nets.values() if x > 0]
    return sum(gains or nets.values())


def area(ret):
    """Philadelphia and Allegheny County have their own use tax tables."""
    county = str(ret["address"].get("county") or "").lower()
    if not county:
        raise InputError("address.county is missing. Pennsylvania's use tax table depends on the county.")
    return "philadelphia" if county.startswith("philadelphia") else "allegheny" if county.startswith("allegheny") else "other"


def interest_and_dividends(ret, fd, people):
    """Schedules A and B, one for each spouse unless everything is joint."""
    a, b = [], []
    for i, x in enumerate(fd["interest"], 1):
        a.append((owner(x, f"interest #{i}", people), {"1": money(x.get("amount")), "7": money(x.get("us_treasury"))}))
    for i, x in enumerate(fd["dividends"], 1):
        name, all_of_it = f"dividends #{i}", money(x.get("ordinary"))
        b.append((owner(x, name, people), {"1": all_of_it, "3": exempt(x, name, all_of_it, "It's the part of the ordinary dividends from US or Pennsylvania government bonds. The fund's yearly tax notice says how much."),
                                           "10": money(x.get("capital_gain_distributions"))}))
    for i, x in enumerate(ret.get("tax_exempt_interest") or [], 1):
        name, all_of_it = f"tax_exempt_interest #{i}", money(x.get("amount"))
        fund = flag(x, "from_fund", name)
        part = exempt(x, name, all_of_it, "It's the part from Pennsylvania's own bonds, or its towns' and schools'. Pennsylvania taxes the rest.")
        (b if fund else a).append((owner(x, name, people), {"7": all_of_it, "3": part} if fund else {"2": all_of_it, "6": part}))
    a += [(who, {"14": D(h["16"])}) for who, h in fd["hsa"].items() if h.get("16")]
    A, B = by_owner(a, people) if a else {}, by_owner(b, people) if b else {}
    for x in A.values():
        x["4"] = x.get("1", 0) + x.get("2", 0)
        x["9"] = x.get("6", 0) + x.get("7", 0)
        x["10"] = x["4"] - x["9"]
        x["16"] = x["10"] + x.get("14", 0)
    for x in B.values():
        x["5"] = x["3"]
        x["6"] = x.get("1", 0) - x["5"]
        x["12"] = x["6"] + x.get("7", 0) + x.get("10", 0)
    return A, B


def exempt(x, name, most, why):
    if x.get(f"{KEY}_exempt") is None:
        raise InputError(f"{name}: {KEY}_exempt is missing. {why} Enter 0 if none.")
    part = money(x[f"{KEY}_exempt"], f"{name} {KEY}_exempt")
    if part > most:
        raise InputError(f"{name}: {KEY}_exempt is more than the whole amount.")
    return part


def sales(ret, people, data):
    """Schedule D. There's no short or long term here, and no wash sale rule."""
    rows = []
    for i, s in enumerate(ret["sales"], 1):
        got = s.get("acquired") or "VARIOUS"
        if got[:1].isdigit() and got < data["old_property_before"]:
            raise Unsupported(f"sales #{i}: property bought before June 1, 1971 needs Schedule D-71.")
        cost = s["cost"] if s.get("correct_cost") is None else s["correct_cost"]
        rows.append((owner(s, f"sales #{i}", people), {"a": s.get("description") or f"{s['broker']}, see statement", "b": short(got), "c": short(s.get("sold") or "VARIOUS"), "d": dollars(money(s["proceeds"])), "e": dollars(money(cost))}))
    if not rows:
        return {}
    if len(people) == 1 or all(who == "joint" for who, _ in rows):
        out = {"taxpayer" if len(people) == 1 else "joint": [x for _, x in rows]}
    else:
        out = {"taxpayer": [], "spouse": []}
        for who, x in rows:
            if who == "joint":
                d, e = halves({"joint": x["d"]}), halves({"joint": x["e"]})
                for one in out:
                    out[one].append(dict(x, d=d[one], e=e[one]))
            else:
                out[who].append(x)
    for who, x in list(out.items()):
        if len(x) > 12:
            raise Unsupported("Schedule D has room for twelve sales. Enter each broker's total instead, and mail the broker's list.")
        if not x:
            del out[who]
            continue
        for r in x:
            r["f"] = r["d"] - r["e"]
        out[who] = {"rows": x, "12": sum(r["f"] for r in x)}
    return out


def short(day):
    """MM/DD/YY, the way Schedule D asks."""
    return f"{day[5:7]}/{day[8:10]}/{day[2:4]}" if day[:1].isdigit() else day


def businesses(ret, fd, q):
    """Schedule C. Meals count in full here. Income taxes and the federal flat rate for a home office don't count."""
    if not fd["sc"]:
        return []
    asked, out = q.get("businesses"), []
    if not isinstance(asked, list) or len(asked) != len(fd["sc"]):
        raise InputError(f"{KEY}.businesses needs one entry for each business, in the same order: {{\"income_taxes_deducted\": 0, \"home_office_costs\": 0}}.")
    for i, (c, b, x) in enumerate(zip(fd["sc"], ret["businesses"], asked), 1):
        def ask(key, why):
            if x.get(key) is None:
                raise InputError(f"{KEY}.businesses #{i}: {key} is missing. {why} Enter 0 if none.")
            return dollars(money(x[key], f"{KEY}.businesses #{i} {key}"))
        taxes = ask("income_taxes_deducted", "It's any tax on income that's in taxes_and_licenses, such as a city's tax on profits. Pennsylvania doesn't allow those.")
        home = ask("home_office_costs", "It's the office's share of what they really paid for rent, utilities, insurance and repairs. Pennsylvania doesn't take the federal flat rate.")
        if taxes > c["23"]:
            raise InputError(f"{KEY}.businesses #{i}: income_taxes_deducted is more than taxes_and_licenses.")
        C = {"c": c, "home": bool(home), "1a": c["1"], "1b": c["2"], "1c": c["3"], "2": c.get("4", 0), "3": c["5"], "4": c["6"], "5": c["7"],
             "6": c["8"], "10": c.get("9", 0), "11": c["10"], "17": c["15"], "18": c["16b"], "20": c["17"], "22": c["18"], "25": c["20a"] + c["20b"], "26": c["21"], "27": c["11"], "28": c["22"],
             "29": c["23"] - taxes, "31": c["24a"] + dollars(money(b.get("meals"))), "32": c["25"], "other": c["other"] + ([("Home office", home)] if home else [])}
        C["37"] = sum(n for _, n in C["other"])
        C["38"] = sum(C[str(k)] for k in (6, 10, 11, 17, 18, 20, 22, 25, 26, 27, 28, 29, 31, 32, 37))
        C["39"] = C["5"] - C["38"]
        out.append(C)
    return out


def job_expenses(q, pay, data, cents):
    """Schedule UE, one for each job. pay is {(person, employer): wages}."""
    asked, out = q.get("job_expenses"), []
    if not isinstance(asked, list):
        raise InputError(f"{KEY}.job_expenses is missing. Ask what each job cost them that the employer didn't pay back: union dues, uniforms, tools, licenses, driving between work sites. Use [] if nothing.")
    for i, x in enumerate(asked, 1):
        name = f"{KEY}.job_expenses #{i}"
        if set(x) - JOB:
            raise InputError(f"{name} has names this skill doesn't know: {', '.join(sorted(set(x) - JOB))}. Actual car costs, a work area at home, moving, classes and depreciation aren't covered.")
        job = (x.get("owner"), x.get("employer"))
        if job not in pay:
            raise InputError(f"{name}: owner and employer must match a W-2.")
        if any((e["owner"], e["employer"]) == job for e in out):
            raise InputError(f"{name}: put everything for {x['employer']} in one entry.")
        for key in ("duties", "reimbursed"):
            if x.get(key) in (None, ""):
                raise InputError(f"{name}: {key} is missing." + (" Enter 0 if the employer paid nothing back." if key == "reimbursed" else ""))
        E = {k: dollars(money(x.get(key), f"{name} {key}")) for k, key in (("1", "union_dues"), ("2", "work_clothes"), ("3", "tools"), ("4", "licenses"), ("miles", "miles"), ("11", "parking_and_tolls"),
                                                                           ("12", "overnight_travel"), ("13", "meals"), ("I", "reimbursed"))}
        for k, key in (("1", "union"), ("2", "work_clothes_what"), ("3", "tools_what"), ("4", "licenses_what")):
            if E[k] and not x.get(key):
                raise InputError(f"{name}: {key} is missing. Schedule UE asks for a few words.")
            E[f"{k}_what"] = x.get(key) if E[k] else None
        others = x.get("other") or []
        if len(others) > 2:
            raise Unsupported(f"{name}: more than two other expenses needs an extra page. Combine some.")
        if not all(o.get("what") for o in others):
            raise InputError(f"{name}: every other expense needs what.")
        spent = [(o["what"], dollars(money(o.get("amount"), o["what"]))) for o in others]
        E["other"] = "; ".join(f"{what} ${n:,}" for what, n in spent)
        E["5"] = E["1"] + E["2"] + E["3"] + E["4"]
        E["6"] = dollars(money(x.get("miles")) * D(cents) / 100)
        E["15"] = E["6"] + E["11"] + E["12"] + E["13"]
        E["16"] = sum(n for _, n in spent)
        E["H"] = E["5"] + E["15"] + E["16"]
        E["J"] = E["H"] - E["I"]
        if E["J"] > pay[job]:
            raise Unsupported(f"{name}: the expenses are more than the pay from {x['employer']}. The extra can't lower other pay, and this skill doesn't handle that.")
        out.append(dict(E, owner=x["owner"], employer=x["employer"], duties=x["duties"]))
    return out


def each(q, key, people, why):
    """{person: dollars} from an answer that has to name everyone."""
    x = q.get(key)
    if not isinstance(x, dict) or set(x) - set(people) or any(x.get(who) is None for who in people):
        raise InputError(f"{KEY}.{key} needs an amount for each of: {', '.join(people)}. {why} Use 0 if none.")
    return {who: dollars(money(x[who], f"{KEY}.{key}")) for who in people}


def other_deductions(q, fd, people, income, data):
    """Schedule O. income is each person's share of line 9, the most they can deduct."""
    O, used = {"college": [], "able": [], **{who: {} for who in people}}, set()
    for part, key, room, why in (("college", "college_savings", 10, "List what each spouse put into 529 college plans, any state's"), ("able", "able_savings", 3, "List what each spouse put into PA ABLE accounts")):
        rows = q.get(key)
        if not isinstance(rows, list):
            raise InputError(f"{KEY}.{key} is missing. {why}: [{{\"beneficiary\": \"Ana Sample\", \"taxpayer\": 1000}}]. Use [] if none.")
        if len(rows) > room:
            raise Unsupported(f"More than {room} accounts in {key} needs an extra page with Schedule O.")
        for i, x in enumerate(rows, 1):
            name = x.get("beneficiary")
            if not name or name in [n for n, _ in O[part]]:
                raise InputError(f"{KEY}.{key} #{i}: beneficiary is missing or listed twice. Give each person one entry.")
            O[part].append((name, each({f"{key} #{i}": {k: v for k, v in x.items() if k != "beneficiary"}}, f"{key} #{i}", people, "It's what each one put in.")))
    O["college"] = [(name, {who: min(n, data["college_savings_limit"]) for who, n in x.items()}) for name, x in O["college"]]
    if any(sum(x.values()) > data["able_limit"] for _, x in O["able"]) or any(sum(x[who] for _, x in O["able"]) > data["able_limit"] for who in people):
        raise Unsupported(f"Pennsylvania only deducts up to ${data['able_limit']:,} a year for one ABLE account, or from one person. Work out what counts by hand.")
    loans = each(q, "student_loan_interest", people, "It's the interest each one paid on student loans, before any limit.")
    for who in people:
        x = O[who]
        x["2"], x["4"] = (sum(n[who] for _, n in O[k]) for k in ("college", "able"))
        x["6"], x["7"] = fd["hsa"].get(who, {}).get("13", 0), min(loans[who], data["student_loan_limit"])
        used |= {code for code, k in (("T", "2"), ("A", "4"), ("H", "6"), ("S", "7")) if x[k]}
        x["8"], x["9"] = x["2"] + x["4"] + x["6"] + x["7"], income[who]
        x["10"] = min(x["8"], x["9"])
    O["11"] = sum(O[who]["10"] for who in people)
    O["code"] = "C" if len(used) > 1 else "".join(used)
    return O if O["11"] else None


CHILDREN = {"child", "son", "daughter", "stepchild", "stepson", "stepdaughter", "adoptedchild", "adoptedson", "adopteddaughter", "fosterchild", "fosterson", "fosterdaughter", "grandchild", "grandson", "granddaughter"}
OTHER_MONEY = {"alimony": "3", "insurance_and_inheritances": "4", "gifts_and_prizes": "5", "other_military_pay": "7", "home_sale_gain": "8", "education_grants": "9", "pretax_health_plan": "10", "other_support": "10"}


def forgiven(income, married, children, table):
    """The percent of tax forgiven, from the eligibility income tables."""
    over = income - table["married" if married else "single"] - children * table["each_child"]
    return max(0, 100 - 100 // table["steps"] * max(0, -(-over // table["step"])))


def forgiveness(ret, fd, q, L, exempt_interest, military, data):
    """Schedule SP. Only asks about money Pennsylvania doesn't tax when the rest is low enough to matter."""
    people, married = fd["people"], fd["status"] == "mfj"
    children = [d for d in fd["deps"] if "".join(c for c in d["relationship"].lower() if c.isalpha()) in CHILDREN]
    S = {"children": children, "1": L["9"], "2": exempt_interest, "4": sum(dollars(money(x["box1"])) for x in ret["retirement_income"] if str(x["code"]) == "4"), "7": military}
    if not L["12"] or not forgiven(S["1"] + S["2"] + S["4"] + S["7"], married, len(children), data["forgiveness"]):
        return None
    x = q.get("forgiveness")
    if not isinstance(x, dict):
        raise InputError(f"{KEY}.forgiveness is missing. Income is low enough that Pennsylvania may forgive some or all of the tax. It needs {', '.join(OTHER_MONEY)}, each 0 if none.")
    if people["taxpayer"]["can_be_claimed_as_dependent"]:
        if flag(x, "parents_get_forgiveness", f"{KEY}.forgiveness"):
            raise Unsupported("A dependent whose parents get Tax Forgiveness can get it too, but this skill doesn't fill in that kind of Schedule SP.")
        return None
    for key, line in OTHER_MONEY.items():
        S[line] = S.get(line, 0) + untaxed(x, key)
    S["11"] = sum(S[str(k)] for k in (1, 2, 3, 4, 5, 7, 8, 9, 10))
    S["12"] = S["14"] = L["12"]
    S["15"] = forgiven(S["11"], married, len(children), data["forgiveness"])
    S["16"] = dollars(D(S["14"]) * S["15"] / 100)
    return S if S["16"] else None


def untaxed(x, key):
    if x.get(key) is None:
        raise InputError(f"{KEY}.forgiveness.{key} is missing. Enter 0 if none.")
    return dollars(money(x[key], f"{KEY}.forgiveness.{key}"))


def child_care(fd, income, data):
    """Schedule DC: the federal credit before its limit, up to a cap. Only for people who get the federal one."""
    lines, r = (fd["care"] or {}).get("lines") or {}, data["child_care"]
    if not lines.get("9a") or not (fd["s3"] or {}).get("2"):
        return None
    n = len(fd["care"]["people"])
    return {"1": n, "2": min(lines["9a"], r["high" if income > r["over"] else "low"]["one" if n == 1 else "two_or_more"])}


# ---------------------------------------------------------------- forms

# Some of Pennsylvania's names describe the wrong line. These were matched by where the box is on the page.
PA40 = {
    "ssn": "Enter SSN shown first without dashes or spaces", "sp_ssn": "Enter SSN of spouse without dashes or spaces", "resident": "Residency Status/1", "extension": "Extension/1",
    "last": "Use all caps to enter taxpayer's last name", "suffix": "Use all caps to enter suffixes such as JR, SR, III", "first": "Use all caps to enter taxpayer's first name",
    "mi": "Use Cap For Your Middle Initial", "S": "Filing Status/1", "J": "Filing Status/2", "sp_first": "Use all caps to enter spouse's first name",
    "sp_mi": "Use Cap For Your Spouse's Middle Initial", "sp_last": "Use all caps to enter spouse's last name if different from above",
    "sp_suffix": "Use all caps to enter spouse's suffixes such as JR, SR, III", "street": "Use all caps to enter First Line of Address",
    "city": "Use all caps to enter City or Post Office", "state": "Use all caps to enter two character State abbreviation", "zip": "Enter five digit Zip Code",
    "district": "Name of School District", "phone": "Enter Daytime Telephone Number without parenthesis, dashes or spaces",
    "district_code": "Enter five digit School Code from list on pags 42 & 43", "job": "Your Occupation", "sp_job": "Spouse's occupation", "1a": "1a. Gross Compensation",
    "1b": "1b. Unreimbursed Employee Business Expenses", "1c": "1c. Net Compensation", "2": "2. Interest Income", "3": "3. Dividend  and Capital Gains Distributions Income",
    "4": "4. Net Income or Loss from the Operation of a Business, etc", "4_loss": "4. Loss/none", "5": "5. Net Gain or Loss from Sale, etc. of Property", "5_loss": "5. Loss/none",
    "9": "9. Total PA Taxable Income", "code": "Code", "10": "10.  Other Deductions", "11": "11. Adjusted PA Taxable Income", "name": "Name(s)",
    "12": "12. PA Tax Liability. Multiply Line 11 by 3.07%", "13": "13. Total PA Tax Withheld", "14": "14. Credit from your PA Income Tax Return", "15": "15. Estimated Installment Payments",
    "16": "16. Extension Payment", "18": "18.Total Estimated Payments and Credits", "unmarried": "Tax Forgiveness/1", "married": "Tax Forgiveness/2", "children": "Dependents",
    "20": "20. Total Eligibility Income", "21": "21. Tax Forgiveness Credit", "23": "23.Total Other Credits", "24": "24. Total Payments and Credits", "25": "25. USE TAX", "26": "26. TAX DUE",
    "28": "28. TOTAL PAYMENT", "29": "29. OVERPAYMENT", "30": "30. Refund"
}
SCHEDULE_A = {
    "name": "Name (if filing jointly, use name shown first on the PA-40)", "ssn": "Enter the Social Security number shown first on the PA-40",
    "taxpayer": "Click on the appropriate oval for taxpayer/spouse/joint to indicate who is reporting the interest income/1",
    "spouse": "Click on the appropriate oval for taxpayer/spouse/joint to indicate who is reporting the interest income/2",
    "joint": "Click on the appropriate oval for taxpayer/spouse/joint to indicate who is reporting the interest income/3",
    "1": "1. Enter the amount of interest income reported on your federal retur1. Enter the amount of interest income reported on your federal retur1. Enter the amount of interest income reported on your federal return",
    "2": "2. Enter the amount of tax-exempt interest income reported on Line 2a of your federal return", "4": "4. Add the amounts on Lines 1, 2 and 3 and enter the result",
    "6": "6. Enter the amount of interest income from direct obligations of the Commonwealth of Pennsylvania",
    "7": "7. Enter the amount of interest income from direct obligations of the U.S. government", "9": "9. Add the amounts on Lines 5, 6, 7 and 8 and enter the result",
    "10": "10. Subtract the amount on Line 9 from the amount on Line 4 and enter the result",
    "14": "14. Enter the amount of any distributions from Health/Medical Savings Accounts included in federal taxable income",
    "16": "16. Add the amounts on Lines 10 through 15 and enter the result here and include on Line 2 of your PA-40"
}
SCHEDULE_B = {
    "name": "Name (if filing jointly, use name shown first on the PA-40)", "ssn": "Enter the Social Security number shown first on the PA-40",
    "taxpayer": "Click on the appropriate oval for taxpayer/spouse/joint to indicate who is reporting the dividend and capital gains distributions income/1",
    "spouse": "Click on the appropriate oval for taxpayer/spouse/joint to indicate who is reporting the dividend and capital gains distributions income/2",
    "joint": "Click on the appropriate oval for taxpayer/spouse/joint to indicate who is reporting the dividend and capital gains distributions income/3",
    "1": "1. Dividend income from Line 3b of your federal return", "3": "3. Enter the amount of Pennsylvania exempt-interest dividend income. See the instructions",
    "5": "5. Add the amounts on Lines 2, 3 and 4 and enter the result", "6": "6. Subtract the amount on Line 5 from the amount on Line 1 and enter the result",
    "7": "7. Enter the amount of any tax exempt-interest dividends - See the instructions", "10": "10. Enter the amount of any capital gains distributions - See the instructions",
    "12": "12. Add the amounts on Lines 6, 7, 8, 9c, 10 and 11 and enter the result here and include on Line 3 of your PA-40"
}
SCHEDULE_C = {
    "year": "Year", "ssn": "Owner's Social Security Number", "name": "Name of Owner as shown PA tax return", "what": "Main business activity", "business": "Business Name",
    "street": "Business address (number & street)", "city": "City, State and Zip Code", "cost": "E. Method(s)/1", "cash": "F.  Accounting Method(s)/2", "naics": "Federal NAICS Code",
    "G_no": "C1. Yes/No/2", "home_yes": "C2. Yes/No/3", "home_no": "C2. Yes/No/4", "1a": "1. a Gross receipts or sales", "1b": "1. b. Returns & allowances", "1c": "1. c. Balance", "2": "2. Cost",
    "3": "3. Gross profit", "4": "4. Other Income. Include interest", "5": "5. Total Income", "6": "6. Advertising", "10": "10. Car & truck expenses", "11": "11. Commissions",
    "17": "17. Insurance", "18": "18. Interest on business indebtedness", "20": "20. Legal & professional services", "22": "22. Office supplies", "25": "25. Rent on business property",
    "26": "26. Repairs", "27": "27. Subcontractor fees", "28": "28. Supplies", "29": "29. Taxes", "31": "31. Travel and entertainment", "32": "32. Utilities", "37": "37. Total other expenses",
    "38": "38. Total Expenses. Add Lines 6 through 37", "39": "39. Net Profit of Loss", "loss": "41. Loss/2", "c1": "Schedule C-1 1. Inventory", "c2a": "2a. Purchases", "c2c": "2c. Balance",
    "c4": "4. Materials & supplies", "c5": "5. Other costs", "c6": "6. Add Lines 1, 2c, 3, 4, &  5", "c7": "7. Inventory at end of year", "c8": "8. Cost of goods sold and or operations"
}
SCHEDULE_D = {
    "name": "Enter the name of the taxpayer shown first on the PA-40", "ssn": "Enter the Social Security Number shown first on the PA-40",
    "taxpayer": "Click on the appropriate oval for taxpayer/spouse/joint to indicate who is reporting the sale, exchange or disposition of property gain or loss/1",
    "spouse": "Click on the appropriate oval for taxpayer/spouse/joint to indicate who is reporting the sale, exchange or disposition of property gain or loss/2",
    "joint": "Click on the appropriate oval for taxpayer/spouse/joint to indicate who is reporting the sale, exchange or disposition of property gain or loss/3",
    "digital_yes": "Digital Assets Yes/No/1", "digital_no": "Digital Asset Yes/No/2",
    "3": "3. - Add all positive amounts from Line 1 and subtract all amounts from Line 1 shown as losses and enter the net result",
    "3_loss": "Select the oval if the net result for Line 3 is less than zero/1.",
    "12": "12. - Add all positive amounts from Lines 3 through 11 and subtract all amounts from Lines 2 through 10 shown as losses and enter the net result here and include in Line 5 of your PA-40. See the instructions",
    "12_loss": "Select the oval if the net result for Line 12 is less than zero/1."
}
SCHEDULE_DC = {
    "name": "Name (if filing jointly, use name shown first on the PA-40)", "ssn": "Enter the Social Security number shown first on the return",
    "sp_name": "Enter the spouse’s name (even if filing separately)", "sp_ssn": "Enter the spouse’s Social Security number",
    "1": "1. - Enter the total number of qualifying persons from Section II from all Schedules DC. #1", "2": "2. - Enter the amount as shown on line 2 of your Federal Schedule 3 #2"
}
SCHEDULE_O = {
    "name": "Name (if filing jointly, use name shown first on the PA-40)", "ssn": "Enter the Social Security number shown first on the PA-40", "11": "PART III - Total Other Deductions 11",
    "t2": "Total IRC Section 529 Contributions  TAXPAYER", "s2": "Total IRC Section 529 Contributions  SPOUSE", "t4": "PART II - CONTRIBUTIONS BY TAXPAYER  - Total",
    "s4": "PART II - CONTRIBUTIONS BY SPOUSE - Total", "t6": "PART III - Health Savings Account contributions allowed for federal purposes TAXPAYER 6(c)",
    "s6": "PART III - Health Savings Account contributions allowed for federal purposes SPOUSE 6(d)", "t7": "PART III - Student Loan Interest Deduction TAXPAYER 7(c)",
    "s7": "PART III - Student Loan Interest Deduction TAXPAYER 7(d)", "t8": "PART III - Add Lines 2, 4, 5, 6, and 7 and enter amounts here TAXPAYER 8(c)",
    "s8": "PART III - Add Lines 2, 4, 5, 6, and 7 and enter amounts here SPOUSE 8(d)", "t9": "PART III - Total income reported on PA-40 Line 9 TAXPAYER 8(c)",
    "s9": "PART III - Total income reported on PA-40 Line 9 SPOUSE 8(d)", "t10": "PART III - Lesser of Line 7 or Line 8 for taxpayer and/or spouse. TAXPAYER 9(c)",
    "s10": "PART III - Lesser of Line 7 or Line 8 for taxpayer and/or spouse. SPOUSE 9(d)"
}
SCHEDULE_SP = {
    "name": "Enter the name of the taxpayer claiming Tax Forgiveness", "ssn": "Enter the Social Security number shown first on the return",
    "sp_name": "Enter the spouse’s name (even if filing separately)", "sp_ssn": "Enter the spouse’s Social Security number",
    "dependent_no": "1. – Enter: Yes, if a dependent on another taxpayer’s federal tax return; or, No, if not a dependent on another taxpayer’s federal return/No",
    "unmarried": "Click on the appropriate filing status of: unmarried; separated; married; or, deceased. See the instructions/1",
    "1a": "Click on the appropriate status of: single/unmarried/divorced; or, single and claimed as a dependent on another taxpayer’s return. See the instructions/1",
    "married": "Click on the appropriate filing status of: unmarried; separated; married; or, deceased. See the instructions/3",
    "3a": "Click on the appropriate status of: married; married filing separately; married with spouse who is a dependent on another’s return; or, separated and lived apart for less than six months. See the instructions/3",
    "children": "Enter the total number of dependents listed on Line 1", "name2": "Enter the taxpayer’s name (name shown first)", "ssn2": "Enter the taxpayer’s Social Security number",
    "1": "1. – Enter the total taxable income from Line 9 of the PA-40 return when completing the ovals for Lines 1a, 1b, 2, 3a or 4 in Section I",
    "2": "2. – Enter the total amount of any alimony received when completing the ovals for Lines 1a, 1b, 2, 3a or 4 in Section I. See the instructions",
    "3": "3. - Enter the total amount of any nontaxable interest, dividends and gains and/or annualized income when completing the ovals for Lines 1a, 1b, 2, 3a or 4 in Section I. See the instructions",
    "4": "4, - Enter the total amount of any insurance proceeds and inheritances when completing the ovals for Lines 1a, 1b, 2, 3a or 4 in Section I. See the instructions",
    "5": "5. – Enter the total amount of any gifts, awards or prizes received when completing the ovals for Lines 1a, 1b, 2, 3a or 4 in Section I. See the instructions",
    "7": "7. - Enter the total amount of any nontaxable military income received when completing the ovals for Lines 1a, 1b, 2, 3a or 4 in Section I. See the instructions",
    "8": "8, - Enter the total amount of any gain excluded from the sale of a residence when completing the ovals for Lines 1a, 1b, 2, 3a or 4 in Section I. See the instructions",
    "9": "9. – Enter the total amount of any nontaxable education assistance received when completing the ovals for Lines 1a, 1b, 2, 3a or 4 in Section I. See the instructions",
    "10": "10. – Enter the total amount of any cash received for personal purposes from outside the home when completing the ovals for Lines 1a, 1b, 2, 3a or 4 in Section I. See the instructions",
    "11": "11 – Add the Column A amounts for Lines 1 through 10 and enter the result here",
    "12": "12. – Enter the PA tax liability from Line 12 of the PA-40 return when completing the ovals for Lines 1a, 1b, 2, 3a or 4 in Section I",
    "14": "14. – Subtract Line 13 from Line 12 and enter the result here when completing the ovals for Lines 1a, 1b, 2, 3a or 4 in Section I",
    "16": "16 – Multiply Line 14 by the decimal on Line 15 and enter the result here and on Line 21 of the PA-40 return when completing the ovals for Lines 1a, 1b, 2, 3a or 4 in Section I",
    "15": "15 – Enter the appropriate percentage of Tax Forgiveness as a decimal from the appropriate eligibility income table found on Page 4 of the instructions  for this form while using the total number of dependents from Section II, Line 2"
}
SCHEDULE_UE = {
    "name": "Enter the name of the taxpayer claiming the expenses.  See the instructions",
    "ssn": "Enter the Social Security number of the taxpayer shown first on the PA-40 return. See the instructions", "employer": "Enter the name of employer for which the expenses were incurred",
    "employer_id": "Enter the employer identification number from Box b of the W-2 from the employer",
    "duties": "Enter a brief description of the duties of the position for which the expenses were incurred", "1_what": "1. Enter the name(s) of the union(s)",
    "2_what": "2. Enter description(s) of the work clothes and uniforms", "3_what": "3. Enter description(s) of the small tools and supplies",
    "4_what": "4. Enter whether the amount is for professional license fees, malpractice insurance and/or fidelity bond premiums",
    "miles": "6. Enter your total business miles driven. See the instructions", "other": "Enter descriptions and amounts for miscellaneous business expenses. See the instructions",
    "1": "1. Enter the total amount of union dues paid", "2": "2. Enter the total amount paid for work clothes and uniforms",
    "3": "3. Enter the total amount paid for work small tools and supplies",
    "4": "4. Enter the total amount paid for professional license fees, malpractice insurance and/or fidelity bond premiums",
    "5": "5. Add the amounts on Lines 1 through 4 and enter the result here and on Line A of Section III",
    "6": "6. Multiply the total business miles by the federal standard mileage rate for business expenses for the tax year",
    "11": "11. Enter the amount paid for parking fees, tolls, and transportation. See the instructions",
    "12": "12. Enter the amount paid for travel expenses while away from home overnight. See the instructions",
    "13": "13. Enter the amount of actual meals expenses while in overnight travel status. See the instructions",
    "15": "15. Add the amounts on Line 6 or 10 to the amounts on Lines 11 through 14 and enter the result here and on Line B of Section III. See the instructions",
    "16": "Add all the miscellaneous expense amounts and enter the total here and on Line C of Section III. See the instructions",
    "A": "A. Enter the total amount of direct expenses from Line 5 of Section I", "B": "B. Enter the total amount of business expenses from Line 15 of Section II",
    "C": "C. Enter the total amount of miscellaneous business expenses from Line 16 above", "H": "H. Add the amounts on Lines A through G and enter the result",
    "I": "I. Enter the amount of reimbursements received.  See the instructions",
    "J": "J. Subtract the amount on Line I from the amount on Line H and enter the amount here.  See the instructions for where to include the amount on the PA-40 return"
}
VOUCHER = {
    "ssn": "Enter the primary taxpayer’s nine-digit Social Security number (SSN shown first) from the PA-40 return", "letters": "Enter the first two letters of the primary taxpayer’s last name",
    "sp_ssn": "Enter the spouse’s nine-digit Social Security number from the PA-40 return", "last": "Enter the primary taxpayer’s last name", "first": "Enter the primary taxpayer’s first name",
    "mi": "Enter the primary taxpayer’s middle initial", "sp_last": "Enter the spouse’s last name", "sp_first": "Enter the spouse’s first name", "sp_mi": "Enter the spouse’s middle initial",
    "28": "Enter the amount of the payment being made with the PA-40 return", "street": "First Line of Address",
    "city": "Enter the city name for the taxpayer’s address", "state": "Enter the two-digit state abbreviation for the taxpayer’s address",
    "zip": "Enter the five-digit ZIP code for the taxpayer’s address", "phone": "Enter the ten-digit telephone number of the taxpayer including hyphens"
}
ROWS = ("i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii")
for _i, _r in enumerate(ROWS, 1):
    SCHEDULE_D.update({f"{_i}a": f"1{_r} a. - Enter a description of the property sold. Example: 100 shares of XYZ stock or 10 acres in Dauphin County", f"{_i}b": f"1{_r} b. - Enter the date acquired in the MM/DD/YY format",
                       f"{_i}c": f"1{_r} c. - Enter the date sold in the MM/DD/YY format", f"{_i}d": f"1{_r} d. - Enter the gross sales price less expenses of sale", f"{_i}e": f"1{_r} e. - Enter the cost or adjusted basis of the property sold",
                       f"{_i}f": f"1{_r} f. - Enter the gain or loss. Subtract Column (e) from Column (d) and enter the result here", f"{_i}loss": f"1{_r} f. - Select the oval if Column (e) is more than Column (d)/1."})
    if _i < 10:
        SCHEDULE_SP.update({f"{_i}_name": f"1{_r}.- Enter the dependent’s first and last name", f"{_i}_age": f"1{_r}. – Enter the dependent’s age", f"{_i}_ssn": f"1{_r}. – Enter the dependent’s Social Security number",
                            f"{_i}_rel": f"1{_r}. – Enter the dependent’s relationship (child, step-child, foster child, adopted child or grandchild) to the taxpayer. See the instructions"})
    if _i < 11:
        SCHEDULE_O.update({f"c{_i}": f"PART I - NAME ({_i})", f"c{_i}_ssn": f"PART I - SOCIAL SECURITY NUMBER  ({_i})", f"c{_i}_t": f"CONTRIBUTIONS BY TAXPAYER  ({_i})", f"c{_i}_s": f"CONTRIBUTIONS BY SPOUSE ({_i})"})
        SCHEDULE_C.update({f"o{_i}": f"37{'abcdefghij'[_i - 1]}. Other expenses (specify)", f"o{_i}_amount": f"37{'abcdefghij'[_i - 1]}-2. Other expenses/amount"})
    if _i < 4:
        SCHEDULE_O.update({f"a{_i}": f"PART II - NAME ({_i})", f"a{_i}_t": f"PART II - CONTRIBUTIONS BY TAXPAYER  ({_i})", f"a{_i}_s": f"PART II - CONTRIBUTIONS BY SPOUSE ({_i})"})
        _id = "Complete the appropriate oval to indicate if the ID provided is a SSN (Social Security number) or a"
        SCHEDULE_DC.update({f"p{_i}_name": f"{_i}. - Enter Care Provider's Name #{_i}", f"p{_i}_address": f"{_i}. - Enter Full Address of Care Provider #{_i}", f"p{_i}_id": f"{_i}. - Enter the Social Security or FEIN #{_i}",
                            f"p{_i}_paid": f"{_i}. - Enter Amount Paid #{_i}", f"q{_i}_first": f"{_i}. - Enter Qualifying Individuals First Name #{_i}", f"q{_i}_last": f"{_i}. - Enter Qualifying Individuals Last Name #{_i}",
                            f"q{_i}_dob": f"{_i}. - DOB (MM/DD/YYYY) #{_i}", f"q{_i}_ssn": f"{_i}. - Enter the Social Security or ITIN #{_i}", f"q{_i}_is_ssn": f"{_i}. – {_id} ITIN (individual taxpayer identification number) #{_i}/1",
                            f"q{_i}_rel": f"{_i}. - Provide the taxpayer’s relationship to each qualifying person listed #{_i}", f"q{_i}_cost": f"{_i}. - Enter the amount of qualified expenses for each qualifying person #{_i}"})
PAGES = {"pa-40": 2, "schedule-c": 2, "schedule-sp": 2}
ZEROS = {"pa-40": ("9", "11", "12", "25"), "schedule-c": ("38", "39"), "schedule-d": ("3", "12"), "schedule-sp": ("2", "3", "4", "5", "7", "8", "9", "10")}


class Pennsylvania(State):
    CODE, NAME, KEY, AGENCY = "PA", "Pennsylvania", KEY, "Pennsylvania Department of Revenue"
    FULL_NAMES = True
    OPTIONAL = ("extension_payment",)
    MAPS = {"pa-40": PA40, "schedule-a": SCHEDULE_A, "schedule-b": SCHEDULE_B, "schedule-c": SCHEDULE_C, "schedule-d": SCHEDULE_D, "schedule-dc": SCHEDULE_DC, "schedule-o": SCHEDULE_O, "schedule-sp": SCHEDULE_SP,
            "schedule-ue": SCHEDULE_UE, "pa-40-v": VOUCHER}

    def compute(self, ret, fd, q, data, notes):
        people = fd["people"]
        if flag(q, "special_income", KEY):
            raise Unsupported("Pennsylvania has special rules for property bought before June 1, 1971, life insurance, commercial and charity annuities, and college savings spent on something else. This skill doesn't do those yet.")
        if flag(q, "other_credits", KEY):
            raise Unsupported("Pennsylvania's credit for tax paid to another state and its Schedule OC credits aren't supported.")
        district = q.get("school_district")
        if not isinstance(district, dict) or not district.get("name") or not (str(district.get("code") or "").isdigit() and len(str(district["code"])) == 5):
            raise InputError(f"{KEY}.school_district needs the name and 5-digit code of the district where they lived on December 31: {{\"name\": \"Carlisle Area\", \"code\": \"21110\"}}. The PA-40 instructions list them by county.")
        if ret["digital_income"]:
            raise Unsupported("Pennsylvania doesn't say how it taxes crypto rewards, so this skill won't guess. Ask the Department of Revenue.")

        if ret.get("married_but_lived_apart"):
            raise Unsupported("Pennsylvania has no head of household status, so someone still married files there as married filing separately. This skill doesn't do that yet.")
        if len(people) == 2 and fd["claimed"]:
            raise Unsupported("When someone can claim a spouse as a dependent, Pennsylvania wants the couple to file separately. This skill doesn't do that yet.")

        # Pay
        pay, gross, held = {}, {who: 0 for who in people}, D(0)
        for w, wages, tax in self.w2s(fd):
            mine = [r for r in w.get("state") or [] if r.get("state") == self.CODE]
            if not mine:
                raise Unsupported(f"The W-2 from {w['employer']} doesn't show Pennsylvania wages in boxes 15 and 16. Ask the employer for a corrected one.")
            if any(r.get("wages") in (None, "") for r in mine):
                raise InputError(f"The W-2 from {w['employer']} is missing its Pennsylvania wages (box 16). They're often more than box 1.")
            job = (w["owner"], w["employer"])
            pay[job] = pay.get(job, 0) + dollars(wages)
            gross[w["owner"]] += dollars(wages)
            held += tax
        military = q.get("military_pay")
        if not isinstance(military, dict) or set(military) - set(people):
            raise InputError(f"{KEY}.military_pay is missing. It's pay in box 16 for active duty outside Pennsylvania, which isn't taxed: {{\"taxpayer\": 5000}}. Use {{}} if none.")
        for who, x in military.items():
            x = dollars(money(x, f"{KEY}.military_pay"))
            if x > gross[who]:
                raise InputError(f"{KEY}.military_pay is more than the {who}'s pay.")
            gross[who] -= x
        settled = False
        for i, x in enumerate(ret["retirement_income"], 1):
            code = str(x["code"]).upper()
            if code in ("1", "2"):
                name = f"retirement_income #{i}"
                if x.get("pennsylvania_taxable") is None:
                    raise InputError(f"{name}: pennsylvania_taxable is missing. For money taken out early, Pennsylvania taxes what's over their own contributions. "
                                     "It's 0 if it was all rolled over, or if it's a workplace plan and they retired under its age or service rules.")
                part = dollars(money(x["pennsylvania_taxable"], f"{name} pennsylvania_taxable"))
                if part > dollars(money(x["box1"])) - dollars(money(x.get("rolled_over"))):
                    raise InputError(f"{name}: pennsylvania_taxable is more than what was taken out and kept.")
                gross[x["owner"]] += part
            elif code not in ("G", "Q") and not settled:
                settled = True
                if not flag(q, "retirement_plans_qualify", KEY):
                    raise Unsupported("Pennsylvania taxes payments from a plan before retirement, and from annuities bought outside a retirement plan. This skill doesn't do that yet.")
        jobs = job_expenses(q, pay, data, max(r["cents"] for r in fd["data"]["schedule_c"]["mileage"]))
        spent = {who: 0 for who in people}
        for e in jobs:
            if e["J"] < 0:
                gross[e["owner"]] -= e["J"]
            else:
                spent[e["owner"]] += e["J"]

        A, B = interest_and_dividends(ret, fd, people)
        C, S = businesses(ret, fd, q), sales(ret, people, data)
        profit = {}
        for c in C:
            profit[c["c"]["owner"]] = profit.get(c["c"]["owner"], 0) + c["39"]
        L = {"1a": sum(gross.values()), "1b": sum(spent.values())}
        L["1c"] = L["1a"] - L["1b"]
        L["2"], L["3"] = sum(x["16"] for x in A.values()), sum(x["12"] for x in B.values())
        L["4"], L["5"] = together(profit), together({who: x["12"] for who, x in S.items()})
        L["9"] = sum(max(0, L[k]) for k in ("1c", "2", "3", "4", "5"))
        income = {who: gross[who] - spent[who] + max(0, profit.get(who, 0)) for who in people}
        for x in ({k: v["16"] for k, v in A.items()}, {k: v["12"] for k, v in B.items()}, {k: v["12"] for k, v in S.items()}):
            for who, n in halves(x).items():
                income[who] += max(0, n)
        A = A if any(x.get(k) for x in A.values() for k in ("2", "6", "7", "14")) else {}
        B = B if any(x.get(k) for x in B.values() for k in ("3", "7", "10")) else {}
        O = other_deductions(q, fd, people, income, data)
        L["10"] = O["11"] if O else 0
        L["11"] = L["9"] - L["10"]
        L["12"] = dollars(D(L["11"]) * data["rate"] / 100)

        # Payments and credits
        held += sum(x[-1] for x in self.payers({k: [dict(x, owner="taxpayer") for x in ret.get(k) or []] for k in ("interest", "dividends", "retirement_income", "unemployment", "ssa_1099")}, people))
        L["13"], L["14"] = dollars(held), self.amount(q, "credit_from_last_year", "It's any of last year's Pennsylvania refund they left as a credit.")
        L["15"], L["16"] = self.estimated(ret), dollars(money(q.get("extension_payment"), f"{KEY}.extension_payment"))
        L["18"] = L["14"] + L["15"] + L["16"]
        F = forgiveness(ret, fd, q, L, sum(x.get("9", 0) for x in A.values()) + sum(x["3"] for x in B.values()), sum(dollars(money(x)) for x in military.values()), data)
        K = child_care(fd, L["9"], data)
        L["21"], L["23"] = F["16"] if F else 0, K["2"] if K else 0
        L["24"] = L["13"] + L["18"] + L["21"] + L["23"]
        L["25"] = self.use_tax(q, L["9"], data["use_tax_tables"][area(ret) if q.get("use_tax") == "table" else "other"])
        due = L["12"] + L["25"] - L["24"]
        L["26"] = L["28"] = max(0, due)
        L["29"] = L["30"] = max(0, -due)
        owed, refund = (n if n >= data["smallest_payment"] else 0 for n in (L["28"], L["30"]))
        working = dollars(D(fd["f1040"]["27a"]) * data["working_credit_percent"] / 100)
        if working:
            notes.append(f"Pennsylvania also pays the Working Pennsylvanians Tax Credit, about ${working:,} here. The PA-40 has no line for it: the state works it out from the federal return in the envelope, so it isn't in the totals.")
        if owed >= data["electronic_from"]:
            notes.append(f"Pennsylvania wants payments of ${data['electronic_from']:,} or more to be electronic, at mypath.pa.gov. It adds a penalty for a check that big.")
        if owed > D(data["estimated_tax_income_over"]) * data["rate"] / 100:
            notes.append("Pennsylvania may add a penalty for paying too little during the year. Line 27 is left blank, and the state will bill you if one applies.")
        notes.append("Many Pennsylvania towns and school districts also tax pay and business profit, and want their own yearly return. This skill doesn't prepare it. Look up your collector at dced.pa.gov.")

        cover = [(LABELS[k] + f" (line {k})", L[k]) for k in ("9", "10", "12", "21", "23", "25", "13", "18") if L[k] or k in ("9", "12")]
        sheets = {"Form PA-40": {k: (LABELS[k], v) for k, v in L.items() if v}}
        if F:
            sheets["Schedule SP"] = {"11": ("Eligibility income", F["11"]), "16": ("Tax Forgiveness", F["16"])}
        if O:
            sheets["Schedule O"] = {"11": ("Other deductions", O["11"])}
        return {"refund": refund, "owed": owed, "cover": cover, "sheets": sheets, "L": L, "A": A, "B": B, "C": C, "D": S, "O": O, "S": F, "K": K, "expenses": jobs, "working": working, "military": military, "district": district}

    def fill(self, folder, st, form, values):
        """The downloads have the instructions behind the form, so keep only the form."""
        return super().fill(folder, st, form, values)[:PAGES.get(form, 1)]

    def forms(self, ret, fd, st, private, folder):
        L, people, addr, year = st["L"], fd["people"], ret["address"], ret["tax_year"]
        you, sp = people["taxpayer"], people.get("spouse")
        mine, theirs = private.get("taxpayer_ssn") or "", sp and private.get("spouse_ssn") or ""
        head = {"name": full_name(you), "ssn": mine}
        both = dict(head, **({"sp_name": full_name(sp), "sp_ssn": theirs} if sp else {}))
        phone = "".join(c for c in str(you.get("phone") or "") if c.isdigit())
        who = {"last": you["last"], "first": you["first"], "mi": you.get("middle_initial"), "street": " ".join(t for t in (addr["street"], addr.get("apt")) if t), "city": addr["city"], "state": addr["state"], "zip": addr["zip"][:5]}
        if sp:
            who.update({"sp_first": sp["first"], "sp_mi": sp.get("middle_initial")})
        out = []

        def add(name, form, values, whose=None):
            out.append((name + (f" ({whose})" if whose else ""), self.fill(folder, st, form, {k: v for k, v in values.items() if v != 0 or isinstance(v, bool) or k in ZEROS.get(form, ())})))

        def loss(values, *keys):
            for k in keys:
                if values.get(k, 0) < 0:
                    values.update({k: -values[k], f"{k}_loss": True})
            return values

        v = loss({k: n for k, n in L.items()}, "4", "5")
        v.update({k: str(x).upper() for k, x in who.items() if x})
        v.update({"ssn": mine, "sp_ssn": theirs, "suffix": (you.get("suffix") or "").upper(), "resident": True, "extension": bool(L["16"]), "J" if sp else "S": True, "name": couple(people).upper(), "phone": phone,
                  "district": st["district"]["name"], "district_code": st["district"]["code"], "job": you["occupation"]})
        if sp:
            v.update({"sp_job": sp["occupation"], "sp_suffix": (sp.get("suffix") or "").upper(), "sp_last": sp["last"].upper() if sp["last"] != you["last"] else ""})
        if st["O"]:
            v["code"] = st["O"]["code"]
        S = st["S"]
        if S:
            v.update({"married" if sp else "unmarried": True, "children": str(len(S["children"])), "20": S["11"]})
        add("Form PA-40", "pa-40", v)

        for e in st["expenses"]:
            p = people[e["owner"]]
            x = {**e, **head, "name": full_name(p), "employer_id": self.job_id(fd, private, e), "miles": str(e["miles"] or ""), "A": e["5"], "B": e["15"], "C": e["16"]}
            add("Schedule UE", "schedule-ue", {k: n for k, n in x.items() if k in SCHEDULE_UE}, f"{p['first']}, {e['employer']}")
        for form, key in (("Schedule A", "A"), ("Schedule B", "B")):
            for whose, x in st[key].items():
                add(form, form.lower().replace(" ", "-"), {**x, **head, whose: True}, people[whose]["first"] if len(st[key]) > 1 else None)
        for c in st["C"]:
            fed, p = c["c"], people[c["c"]["owner"]]
            x = {k: n for k, n in c.items() if k in SCHEDULE_C}
            x = loss(x, "39")
            x["loss"] = x.pop("39_loss", False)
            x.update({"year": str(year)[2:], "name": full_name(p), "ssn": mine if p is you else theirs, "what": fed["A"], "business": fed["C"], "naics": fed["B"], "cash": True, "G_no": True, "home_yes": c["home"], "home_no": not c["home"]})
            if "42" in fed:
                x.update({"cost": True, "c1": fed["35"], "c2a": fed["36"], "c2c": fed["36"], "c4": fed["38"], "c5": fed["39"], "c6": fed["40"], "c7": fed["41"], "c8": fed["42"]})
            for i, (what, n) in enumerate(c["other"], 1):
                x.update({f"o{i}": what, f"o{i}_amount": n})
            add("Schedule C", "schedule-c", x, fed["C"] or fed["A"])
        for whose, x in st["D"].items():
            v = {**head, whose: True, "digital_yes": ret["digital_assets"], "digital_no": not ret["digital_assets"], "3": x["12"], "12": x["12"]}
            for i, row in enumerate(x["rows"], 1):
                v.update({f"{i}{k}": n for k, n in row.items()})
                v.update({f"{i}f": abs(row["f"]), f"{i}loss": row["f"] < 0})
            add("Schedule D", "schedule-d", loss(v, "3", "12"), people[whose]["first"] if len(st["D"]) > 1 else None)
        if st["O"]:
            O, v = st["O"], dict(head, **{"11": st["O"]["11"]})
            for part, rows in (("c", O["college"]), ("a", O["able"])):
                for i, (name, x) in enumerate(rows, 1):
                    v.update({f"{part}{i}": name, f"{part}{i}_t": x["taxpayer"], f"{part}{i}_s": x.get("spouse", 0)})
            for tag, person in (("t", "taxpayer"), ("s", "spouse")):
                v.update({f"{tag}{k}": n for k, n in O.get(person, {}).items()})
            add("Schedule O", "schedule-o", v)
        numbers = private.get("dependent_ssns") or []
        if S:
            v = dict(both, **{k: n for k, n in S.items() if k.isdigit()}, dependent_no=True, children=str(len(S["children"])), name2=head["name"], ssn2=mine)
            v.update({"married": True, "3a": True} if sp else {"unmarried": True, "1a": True})
            v["15"] = "1.0" if S["15"] == 100 else f".{S['15']}"
            for i, d in enumerate(S["children"], 1):
                at = next(n for n, x in enumerate(fd["deps"]) if x is d)
                v.update({f"{i}_name": full_name(d), f"{i}_age": str(year - d["_born"].year), f"{i}_rel": d["relationship"], f"{i}_ssn": numbers[at] if at < len(numbers) else ""})
            add("Schedule SP", "schedule-sp", v)
        if st["K"]:
            v = dict(both, **{"1": str(st["K"]["1"]), "2": st["K"]["2"]})
            for i, p in enumerate(fd["care"]["providers"], 1):
                v.update({f"p{i}_name": p["name"], f"p{i}_address": ["", *(t.strip() for t in p["address"].split(",", 1)), ""], f"p{i}_id": provider_id(p, i - 1, private), f"p{i}_paid": p["paid"]})
            for i, p in enumerate(fd["care"]["people"], 1):
                number = anyone_ssn(p["who"], private)
                v.update({f"q{i}_first": p["first"], f"q{i}_last": p["last"], f"q{i}_dob": p["_born"].strftime("%m/%d/%Y"), f"q{i}_ssn": number, f"q{i}_is_ssn": True,
                          f"q{i}_rel": "Spouse" if p["who"] == "spouse" else fd["deps"][int(p["who"].split()[1]) - 1]["relationship"], f"q{i}_cost": p["expenses"]})
            add("Schedule DC", "schedule-dc", v)
        if fd["f1040"]["27a"] or st["K"] or S or fd["hsa"]:
            out.append((FEDERAL_COPY, None))
        if st["owed"]:
            v = {k: str(x).upper() for k, x in who.items() if x}
            v.update({"ssn": mine, "sp_ssn": theirs, "letters": you["last"][:2].upper(), "28": str(st["owed"]), "phone": f"{phone[:3]}-{phone[3:6]}-{phone[6:]}" if len(phone) == 10 else ""})
            if sp:
                v["sp_last"] = sp["last"].upper()
            add("Form PA-40 V", "pa-40-v", v)
        return out

    def job_id(self, fd, private, e):
        return self.employer_id(fd, private, next(w for w in fd["w2s"] if (w["owner"], w["employer"]) == (e["owner"], e["employer"]))).replace("-", "")

    def filing(self, ret, fd, st, private):
        L, data, attach, write = st["L"], st["data"], [], []
        attach.append("Add a copy of every W-2, right behind Form PA-40." if fd["w2s"] else None)
        for w, wages, tax in self.w2s(fd):
            if wages < money(w["box5"]):
                attach.append(f"The {w['employer']} W-2 shows less Pennsylvania pay (box 16) than Medicare pay (box 5). If boxes 12 and 14 don't explain why, add Form PA-40 W-2 RW from pa.gov.")
            if tax > wages * D(data["rate"]) / 100 + 1:
                attach.append(f"{w['employer']} withheld more than {data['rate']}%. Add a short note that says why.")
        if ret["retirement_income"]:
            attach.append("Add a copy of every 1099-R, even the ones Pennsylvania doesn't tax.")
        if any(money(x.get(f"{KEY}_withheld")) for k in ("interest", "dividends", "unemployment") for x in ret.get(k) or []):
            attach.append("Add every 1099 that shows Pennsylvania tax withheld.")
        if any(money(x) for x in st["military"].values()):
            attach.append("Add the military orders that show the duty was outside Pennsylvania.")
        if any("statement" in r["a"] or "VARIOUS" in (r["b"], r["c"]) for x in st["D"].values() for r in x["rows"]):
            attach.append("Add the broker's list of trades behind Schedule D.")
        if any(c["4"] for c in st["C"]) or any(c["c"].get("39") for c in st["C"]):
            attach.append("Add a short list of what's in other income (line 4) or other costs (Schedule C-1, line 5) behind Schedule C.")
        if st["S"] and st["S"]["children"]:
            attach.append("Add a birth certificate or Social Security card copy for any child you're claiming for Tax Forgiveness for the first time.")
        if st["C"]:
            write.append("Write in the business address on Schedule C, line D.")
        if st["expenses"]:
            write.append("Write in each employer's address and phone number on Schedule UE" + ("." if all(self.job_id(fd, private, e) for e in st["expenses"]) else ", and its tax number (box b of the W-2)."))
        if st["O"] and (st["O"]["college"] or st["O"]["able"]):
            write.append("Write in each beneficiary's Social Security number on Schedule O.")
        if st["K"]:
            write.append("Fill in the SSN or FEIN oval for each care provider on Schedule DC.")
        return {"write": write, "attach": [x for x in attach if x], "sign": "Form PA-40, side 2", "ssn_where": "They go at the top of Form PA-40, both sides, and at the top of each schedule.",
                "stack": "Copies of W-2s and 1099-Rs go right behind Form PA-40.",
                "pay": "The easiest way is mypath.pa.gov, and then you leave out Form PA-40 V. To pay by check, make it out to \"PA DEPT OF REVENUE\" and write the last four digits of your Social Security number, \"2025 PA-40 V\" and your phone number on it. "
                       "Put it in the envelope with Form PA-40 V, and don't staple it.",
                "address": data["mail"]["payment" if st["owed"] else "refund" if st["refund"] else "neither"],
                "online": "Pennsylvania also has its own free e-filing at mypath.pa.gov. It uses the numbers in this packet, and the refund can go straight to a bank account."}
