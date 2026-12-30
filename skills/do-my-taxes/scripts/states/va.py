"""Virginia, full-year residents: Form 760 with Schedule ADJ, Schedule ADJS and Virginia Schedule A."""
from datetime import date
from decimal import Decimal as D, ROUND_HALF_UP
from io import BytesIO
from itertools import product
from xml.sax.saxutils import escape

from pypdf import PdfReader
from reportlab.pdfgen import canvas
from reportlab.platypus import Spacer

import pdfkit
from common import InputError, Unsupported, by_status, dollars, flag, money
from names import couple, full_name, ssn, surname
from states.base import State

KEY = "virginia"
OTHER_DEDUCTIONS = ("foster_children", "bone_marrow_fee", "teacher_courses", "long_term_care_premiums", "school_construction_gifts", "energy_sales_tax", "organ_donor_costs", "older_worker_premiums")
LABELS = {
    "Form 760": {"1": "Federal adjusted gross income", "2": "Additions", "3": "Lines 1 and 2", "4": "Age deduction", "5": "Social Security", "6": "State tax refund", "7": "Subtractions", "8": "Total subtractions",
                 "9": "Virginia adjusted gross income", "10": "Itemized deductions", "11": "Standard deduction", "12": "Exemptions", "13": "Deductions", "14": "Total deductions", "15": "Virginia taxable income", "16": "Tax",
                 "17": "Spouse Tax Adjustment", "18": "Net tax", "19a": "Your Virginia tax withheld", "19b": "Spouse's Virginia tax withheld", "20": "Estimated payments", "21": "Credit from last year", "22": "Extension payment",
                 "23": "Low-income or earned income credit", "26": "Payments and credits", "27": "Tax you owe", "28": "Overpayment", "33": "Use tax", "34": "Total to add", "35": "Amount you owe", "36": "Refund"},
    "Schedule ADJ": {"1": "Other states' bond interest", "3": "Total additions", "4": "US government interest", "5a": "Your disability income", "5b": "Spouse's disability income", "7": "Total subtractions", "9": "Total deductions",
                     "10": "Family income", "11": "People", "12": "Exemptions", "13": "Low-income credit", "14": "Federal earned income credit", "16b": "Refundable earned income credit", "17": "Credit"},
    "Virginia Schedule A": {"1": "Medical and dental", "2": "Federal adjusted gross income", "3": "The part of medical costs that doesn't count", "4": "Medical deduction", "5a": "State income or sales tax", "5b": "Real estate tax", "5c": "Personal property tax",
                            "7": "Total taxes", "10": "Mortgage interest", "14": "Gifts to charity", "17": "Total", "18": "State income tax taken back out", "19": "Virginia itemized deductions"},
}
CODES = {"22": "Railroad retirement", "28": "National Guard pay", "37": "Unemployment", "38": "Military basic pay", "39": "Federal or state salary", "60": "Military retirement",
         "101": "Child and dependent care", "102": "Foster care", "103": "Bone marrow screening", "104": "College savings", "105": "Teacher's courses", "106": "Long-term care premiums", "107": "School construction gifts",
         "109": "Energy efficient equipment", "110": "Organ donor costs", "111": "Charity miles", "114": "Funeral, medical or dental premiums", "115": "ABLE savings"}


# Some names are wrong: '10)' is line 3, '80)' line 4 of the worksheet, and '20)' line 16b.
MAPS = {
    "760": {
        "first": "Your Name", "mi": "Middle initial", "last": "Last name including suffix", "ssn": "SSN 1", "four": "First four letters of last name", "dob": "Your Birthdate",
        "sp_first": "Spouse Name", "sp_mi": "Middle initial_spouse", "sp_last": "Spouse Last Name", "sp_ssn": "Spouse SSN", "sp_four": "First four letters of last name_spouse", "sp_dob": "Spouse Birthdate",
        "moved": "Address change/Yes", "street": "Address", "city": "City, Town OR Post Office", "state": "State", "zip": "Zip Code", "locality": "Locality Code",
        "changed": "Name or Fliling Status Changed/spouse", "new": "Return Not Filed Last Year/spouse", "claimed": "Dependent on Another's Return/spouse", "schedule_c": "Schedule C filed with Federal/savings",
        "eic_claimed": "Earned Income Credit/savings", "eic": "Earned Income Credit Amount", "status": "Filing Status", "hoh": "Federal Head of household/spouse",
        "n_spouse": "Spouse if Filing Status 2", "n_deps": "Dependents", "n_a": "Total Exemptions Section A", "dollars_a": "Total Exemptions Dollar Amount Section A",
        "old": "You over 65", "sp_old": "Spouse over 65", "blind": "You Blind", "sp_blind": "Spouse Blind", "n_b": "Total Exemptions Section B", "dollars_b": "Total Exemption Dollar Amount Section B",
        "1": " Federal Adjusted Gross Income", "1_loss": "Loss 1/Yes", "2": " Additions", "3": " Add Lines 1 and 2", "3_loss": "Loss 3/Yes", "4": " Total Age Deduction", "4_you": "You Age Deduction", "4_spouse": "Spouse Age Deduction",
        "5": " Soc Sec and Rail benefits", "6": " State Income tax refund or overpayment", "7": " Subtractions", "8": " Add lines 4,5,6 and 7", "9": " Virginia Adjusted Gross Income", "9_loss": "loss 9/Yes",
        "10": " Itemized Deductions", "11": " Standard Deduction", "12": " Total Exemptions Section A plus Section B above", "13": "13 Total Deductions", "14": " Add Lines 10,11, 12 and 13",
        "15": " Virginia Taxable income", "15_loss": "loss 15/Yes", "ssn2": "SSN 2", "16": " Amount of tax", "17_income": " Spouse Tax Adjustment", "17": "17a Spouse Tax Adjustment Dollar Amount", "18": " Net Amount of Tax",
        "19a": "19a Your Virginia Witholding", "19b": "19b Spouse's Virginia Witholding", "20": " Estimated Payments Made", "21": " 2022 Overpayment applied to 2023", "22": " Extension Payments",
        "23": " Tax Credit for Low Income or Earned Income", "26": " Add Lines 19a Through 25", "27": " Tax you owe", "28": " Overpayment", "33": " Consumer's Use Tax", "no_use_tax": "Fill in oval if no sales tax is due/spouse",
        "34": " Add lines 29 Through 33", "35": " Amount You Owe", "36": " Your Refund", "checking": "Account Type/checking", "savings": "Account Type/savings", "routing": "Bank Routing Transit Number", "account": "Bank Account Number",
        "phone": "Your Phone Number", "sp_phone": "Spouse's Phone Number"},
    "schedule-adj": {
        "ssn": "Your SSN", "name": "Names as shown on Virginia return", "1": " Interest and Obligations", "3": " Total Additions", "4": " Income from obligations", "5a": "5a Your Disability", "5b": "5b Spouse Disability",
        **{f"s{i}_code": f"6{x} Subtraction Code" for i, x in enumerate("bcd", 1)}, **{f"s{i}": f"6{x} Amount" for i, x in enumerate("bcd", 1)}, "7": " Total Subtractions",
        **{f"d{i}_code": f"8{x} Deduction Code" for i, x in enumerate("abc", 1)}, **{f"d{i}": f"8{x} Amount" for i, x in enumerate("abc", 1)}, "9": " Total Deductions", "more": "Check if filing Sch ADJS/Yes",
        "you": "Your Name_2", "you_ssn": "Your Social Security Number_3", "you_income": "Your Virginia Adjusted Gross Income", "spouse": "Spouse Name_2", "spouse_ssn": "Spouse Social Security Number_2", "spouse_income": "Spouse Virginia Adjusted Gross Income",
        **{f"dep{i}": f"Dependent Name_{i}" for i in (1, 2)}, **{f"dep{i}_ssn": f"Social Security Number Dependent_{i}" for i in (1, 2)}, **{f"dep{i}_income": f"Virginia Adjusted Gross Income Dependent_{i}" for i in (1, 2)},
        "10": " Total Family Virginia Adj Gross Income", "10_loss": "10 Loss/Yes", "11": " total number of Exemptions", "12": " Personal and Dependent Exemptions", "13": " Multiply Line 12 by 300",
        "14": " Enter EIC claimed on Federal Return", "16b": "20)", "17": " credit amount"},
    "schedule-adjs": {
        "name": "Names as shown on Virginia return", "ssn": "Your Social Security Number", "22": "22 Total Subtractions", "33": "33 Total Deductions",
        **{f"s{i}_code": f"Code {i + 8}" for i in range(4, 14)}, **{f"s{i}": f"{i + 8} Dollar Amount" for i in range(4, 14)},
        **{f"d{i}_code": f"Code {i + 19}" for i in range(4, 14)}, **{f"d{i}": f"{i + 19} Dollar Amount" for i in range(4, 14)}},
    "schedule-a": {
        "ssn": "Your SSN", "name": "Your Name", "status": "Filing Status Claimed", "1": " Medical and Dental Expenses", "2": " Adjusted Gross Income", "3": "10)", "4": " Subtract Line 3 from Line 1",
        "sales_tax": " Fill in oval if claiming deduction for general sales taxes/savings", "5a": " State and Local Income Taxes or General Sales Taxes", "5b": " State and Local Real Estate Taxes", "5c": " State and Local Personal Property Taxes",
        "7": " Add Lines 5a, 5b, 5c and 6", "8a": " Home Mortgage Interest & Points from Form 1098", "8c": " Points Not Reported on Form 1098", "8e": " Add Lines 8a through 8c", "10": " Add Lines 8e and 9",
        "11": " Gifts by Cash or Check", "12": " Other than by Cash or Check", "14": " Add Lines 11 through 13", "17": " Add Lines 4, 7, 10, 14, 15 & 16c", "18": " Amount from Worksheet Part B, Line 15 or Line 5a and Line 6 Above",
        "19": " Virginia Itemized Deductions, Subtract Line 18 from Line 17",
        "c1": " Federal Adjusted Gross Income from federal return", "c3": " Subtotal Add Lines 1 and 2", "c5": " Conformity FAGI Subtract Line 4 from Line 3",
        "w1": " Enter the total amount from Virginia Schedule A, Lines 4, 5a, 5b, 5c, 6, 10, 14, 15, and 16c", "w2": " Enter total from Virginia Schedule A, Lines 4, 9 & 15 and 16a", "w3": " Subtract Line 2 from Line 1", "w4": "80)",
        "w5": " Enter the total from Line 1 of Form 760, 760PY or 763 or amount from Line 5 of Conformity Worksheet", "w6": " Enter Amount of Itemized Deduction Threshold", "w7": " Subtract Line 6 from Line 5", "w8": "03)",
        "w9": " Enter the smaller of Line 4 or Line 8", "w10": " Enter the amount from Line 3 above", "w11": " Divide Line 9 by Line 10", "w12a": " Subtract Line 9 from Line 1",
        "w13": " Enter state and local income tax from Schedule A, Line 5a", "w14": " Multiply Line 13 by Line 11", "w15": " Subtract Line 14 from Line 13"},
}


def digits(text):
    return "".join(c for c in str(text or "") if c.isdigit())[-10:]


def tax(income, data):
    """The rate schedule. The printed table gives the same tax at the middle of each row."""
    for b in data["brackets"]:
        if income > b["over"]:
            return dollars(D(b["base"]) + (D(income) - b["over"]) * D(str(b["percent"])) / 100)
    return 0


def age_deduction(born, income, joint, data):
    """{person: deduction} for everyone claiming it. income is federal AGI without Social Security. Couples share one income limit."""
    r = data["age_deduction"]
    out = {who: r["each"] for who, day in born.items() if day.isoformat() <= r["any_income_born_by"]}
    limited = [who for who, day in born.items() if r["any_income_born_by"] < day.isoformat() <= r["born_by"]]
    total = max(0, len(limited) * r["each"] - max(0, income - r["income"]["mfj" if joint else "other"]))
    if limited and total:
        half = total // len(limited)
        out.update({who: half for who in limited})
        out[limited[0]] += total - half * len(limited)
    return out


def spouse_adjustment(taxable, own, data):
    """Spouse Tax Adjustment Worksheet, from line 4. own is each spouse's income after their own exemptions."""
    r = data["spouse_adjustment"]
    low = min(own.values())
    if low <= 0 or taxable <= r["taxable_from"]:
        return 0
    if low > r["smaller_over"] and taxable > r["taxable_over"]:
        return r["most"]
    half = D(taxable) / 2
    return max(0, min(r["most"], tax(taxable, data) - tax(min(low, half), data) - tax(max(taxable - low, half), data)))


def itemized(sa, agi, status, data):
    """Virginia Schedule A from the federal one. The w lines are the Limited Itemized Deduction Worksheet, for high incomes."""
    r = data["itemized"]
    A = {k: sa.get(k, 0) for k in ("1", "5a", "5b", "5c", "8a", "8c", "8e", "11", "12", "14")}
    A["sales_tax"] = bool(sa["5a"] and sa["5a_sales"])
    A["2"] = max(0, agi)
    A["3"] = dollars(D(A["2"]) * r["medical_floor_percent"] / 100)
    A["4"] = max(0, A["1"] - A["3"])
    over = agi - r["limit_over"][status]
    if A["sales_tax"] or over > 0:
        A["5a"] = min(A["5a"], r["salt_cap"])
    A["7"], A["10"] = A["5a"] + A["5b"] + A["5c"], A["8e"]
    A["17"] = A["4"] + A["7"] + A["10"] + A["14"]
    A["18"] = 0 if A["sales_tax"] else A["5a"]
    if over > 0 and A["17"] > A["4"]:
        w = {"1": A["17"], "2": A["4"], "3": A["17"] - A["4"], "5": agi, "6": r["limit_over"][status], "7": over}
        w["4"], w["8"] = dollars(D(w["3"]) * r["most_percent"] / 100), dollars(D(over) * r["limit_percent"] / 100)
        w["9"], w["10"] = min(w["4"], w["8"]), w["3"]
        share = (D(w["9"]) / w["10"]).quantize(D("0.001"), ROUND_HALF_UP)
        w["11"], w["12a"], w["13"] = f"{share:.3f}", w["1"] - w["9"], A["18"]
        w["14"] = dollars(w["13"] * share)
        w["15"] = w["13"] - w["14"]
        A["17"], A["18"] = w["12a"], w["15"]
        A.update({f"w{k}": x for k, x in w.items()})
    A["19"] = max(0, A["17"] - A["18"])
    return A


def by_person(q, key, people, why):
    """{person: dollars} from an answer like {"taxpayer": 400}. {} means nobody."""
    x = q.get(key)
    if not isinstance(x, dict):
        raise InputError(f"{KEY}.{key} is missing. {why} Use {{\"taxpayer\": 400}}, or {{}} if none.")
    if set(x) - set(people):
        raise InputError(f"{KEY}.{key} is by person: {' or '.join(people)}.")
    return {who: dollars(money(v, f"{KEY}.{key}")) for who, v in x.items() if money(v, f"{KEY}.{key}")}


def savings(q, key, kind, limit, people, year, no_limit_age, notes):
    """What went into each account, up to a limit for each one until its owner is 70. The rest carries over."""
    asked, total, left = q.get(key), 0, []
    if not isinstance(asked, list):
        raise InputError(f"{KEY}.{key} is missing. List what went into each {kind}, with anything left over from earlier years: [{{\"plan\": \"Invest529 for Ana\", \"owner\": \"taxpayer\", \"amount\": 1200}}]. Use [] if none.")
    for i, x in enumerate(asked, 1):
        name = f"{KEY}.{key} #{i}"
        if not x.get("plan") or x.get("amount") is None or x.get("owner") not in people:
            raise InputError(f"{name} needs plan, amount, and owner ({' or '.join(people)}). The limit is for each account.")
        paid = dollars(money(x["amount"], f"{name} amount"))
        counts = paid if year - people[x["owner"]]["_born"].year >= no_limit_age else min(paid, limit)
        total += counts
        if paid > counts:
            left.append(f"${paid - counts:,} for {x['plan']}")
    if left:
        notes.append(f"Virginia takes off up to ${limit:,} a year for each {kind}. Left for next year's Virginia return: {', '.join(left)}.")
    return total


def retirement(ret, F):
    """({code: {person: subtraction}}, {person: what the federal return taxes})."""
    out, taxed = {"22": {}, "60": {}}, {}
    for i, x in enumerate(ret["retirement_income"], 1):
        name, moved = f"retirement_income #{i}", dollars(money(x.get("rolled_over"))) + dollars(money(x.get("charity_direct")))
        part = 0 if str(x.get("code")).upper() in ("G", "Q") else dollars(money(x["box1"] if x["kind"] == "ira" else x["box2a"])) - moved
        if not part:
            continue
        taxed[x["owner"]] = taxed.get(x["owner"], 0) + part
        kind = x.get("virginia_kind")
        if kind not in ("military", "railroad", "other"):
            raise InputError(f"{name}: virginia_kind is missing. Say what it is: military for retired pay or a survivor benefit from the US Armed Forces, railroad for railroad retirement, or other.")
        if kind == "military" and x.get("military_part") is not None:
            whole, part = part, dollars(money(x["military_part"], f"{name} military_part"))
            if part > whole:
                raise InputError(f"{name}: military_part is more than the ${whole:,} that's taxed.")
        if kind != "other":
            code = out["60" if kind == "military" else "22"]
            code[x["owner"]] = code.get(x["owner"], 0) + part
    if sum(taxed.values()) != F["4b"] + F["5b"]:
        raise Unsupported("The 1099-Rs don't add up to the retirement income on the federal return, so Virginia's part can't be worked out.")
    return out, taxed


class Shares:
    """Splits a couple's income between them, for the Spouse Tax Adjustment. Something they own together is half each."""

    def __init__(self):
        self.of = {"taxpayer": D(0), "spouse": D(0)}

    def add(self, who, amount, name):
        amount = D(amount)
        if who == "joint":
            for k in self.of:
                self.of[k] += amount / 2
        elif who in self.of:
            self.of[who] += amount
        elif amount:
            raise InputError(f"{name}: owner is missing. Virginia works out each spouse's own income, which can lower the tax. Use taxpayer, spouse, or joint if they own it together.")


def gains(ret, fd, q, shares):
    """Line 7a of Form 1040. If the loss limit applies, it belongs to whoever had the losses."""
    from engine import sale_row
    own = Shares()
    for i, x in enumerate(ret["dividends"], 1):
        own.add(x.get("owner"), dollars(money(x.get("capital_gain_distributions"))), f"dividends #{i}")
    for i, s in enumerate(ret["sales"], 1):
        _, row, proceeds, cost = sale_row(s, i, ret["tax_year"])
        own.add(s.get("owner"), row["h"] if row else proceeds - cost, f"sales #{i}")
    left = sum(dollars(money(ret["capital_loss_carryover"][k])) for k in ("short", "long"))
    if left and q.get("loss_carryover_owner") not in ("taxpayer", "spouse", "joint"):
        raise InputError(f"{KEY}.loss_carryover_owner is missing. Whose stock losses were left over from last year? Use taxpayer, spouse or joint.")
    own.add(q.get("loss_carryover_owner"), -left, "capital_loss_carryover")
    total, allowed = sum(own.of.values()), fd["f1040"]["7a"]
    if total < allowed:
        losses = {who: x for who, x in own.of.items() if x < 0}
        room = allowed - sum(x for x in own.of.values() if x > 0)
        own.of.update({who: room * x / sum(losses.values()) for who, x in losses.items()})
    for who, x in own.of.items():
        shares.add(who, x, "")


def couples_income(ret, fd, q, taxed):
    """{person: federal AGI}, without Social Security, state refunds and unemployment, which Virginia takes off anyway."""
    F, s1, x = fd["f1040"], fd["s1"] or {}, Shares()
    for w in fd["w2s"]:
        x.add(w["owner"], money(w["box1"]), "")
        if money(w.get("box10")) and F["1e"]:
            x.add(w["owner"], F["1e"], "")
            F = dict(F, **{"1e": 0})
    for section, key in (("interest", "amount"), ("dividends", "ordinary"), ("digital_income", "amount")):
        for i, r in enumerate(ret[section], 1):
            x.add(r.get("owner"), money(r.get(key)), f"{section} #{i}")
    gains(ret, fd, q, x)
    for who, amount in taxed.items():
        x.add(who, amount, "")
    for c in fd["sc"]:
        x.add(c["owner"], c["31"], "")
    for who, se in fd["se"].items():
        x.add(who, -se["13"], "")
    for who, h in fd["hsa"].items():
        x.add(who, h.get("16", 0) - h["13"], "")
    asked = ret["adjustments"]
    for who, paid in (asked.get("educator_expenses") or {}).items():
        x.add(who, -min(money(paid), D(fd["data"]["educator_limit"])), "")
    if s1.get("20"):
        for who, p in asked["ira"].items():
            x.add(who, -money(p.get("traditional")), "")
    if s1.get("21"):
        if q.get("student_loan_owner") not in ("taxpayer", "spouse", "joint"):
            raise InputError(f"{KEY}.student_loan_owner is missing. Who paid the student loan interest? Use taxpayer, spouse or joint.")
        x.add(q["student_loan_owner"], -s1["21"], "")
    if abs(sum(x.of.values()) - (F["11a"] - F["6b"] - s1.get("1", 0) - s1.get("7", 0))) > 10:
        raise Unsupported("Each spouse's income doesn't add up to the federal return, so Virginia's Spouse Tax Adjustment can't be worked out.")
    return x.of


class Virginia(State):
    CODE, NAME, KEY, AGENCY = "VA", "Virginia", KEY, "Virginia Department of Taxation"
    SAME_TAX = ("DC", "KY", "MD", "PA", "WV")
    MAPS = MAPS
    OPTIONAL = ("extension_payment", "dependents_income", "dependents_took_other_breaks", "charity_miles", "loss_carryover_owner", "student_loan_owner", "us_government_dividends_spouse")

    def adjustments(self, ret, fd, q, data):
        """Additions and subtractions, by person. joint means it doesn't matter whose, or half each."""
        F, people = fd["f1040"], fd["people"]
        if flag(q, "other_adjustments", KEY):
            raise Unsupported("Something they have needs a line of Virginia's Schedule ADJ that this skill doesn't do yet.")
        bonds = Shares()
        for i, x in enumerate(ret["tax_exempt_interest"], 1):
            name, whole = f"tax_exempt_interest #{i}", dollars(money(x.get("amount")))
            if x.get("virginia_exempt") is None:
                raise InputError(f"{name}: virginia_exempt is missing. It's the part from Virginia and its counties and cities, or from Puerto Rico, Guam or the Virgin Islands. Virginia taxes the rest. Enter 0 if none.")
            part = dollars(money(x["virginia_exempt"], f"{name} virginia_exempt"))
            if part > whole:
                raise InputError(f"{name}: virginia_exempt is more than the whole amount.")
            bonds.add(x.get("owner") if "spouse" in people else "taxpayer", whole - part, name)
        subtract, taxed = retirement(ret, F)
        subtract["60"] = {who: min(x, data["military_benefits_limit"]) for who, x in subtract["60"].items()}

        pay = {who: sum((money(w["box1"]) for w in fd["w2s"] if w["owner"] == who), D(0)) for who in people}
        salary = {who: sum((max(money(w["box1"]), money(w["box5"])) for w in fd["w2s"] if w["owner"] == who), D(0)) for who in people}
        disability = by_person(q, "disability_pay", people, "Pay in W-2 box 1 because they're permanently and totally disabled.")
        guard = by_person(q, "national_guard_pay", people, "W-2 pay from the Virginia National Guard, for up to 39 days, at rank O6 or below.")
        basic = by_person(q, "military_basic_pay", people, "Basic pay for more than 90 days in a row on active duty.")
        government = by_person(q, "government_salary", people, f"Pay from a federal or state job, if all their jobs together paid ${data['government_salary']:,} or less.")
        for who in people:
            if sum(x.get(who, 0) for x in (disability, guard, basic, government)) > dollars(pay[who]):
                raise InputError(f"{KEY}: disability_pay, national_guard_pay, military_basic_pay and government_salary add up to more than the {who}'s wages. The same pay only counts once.")
        most = data["military_pay"]
        service = {"28": {who: min(x, data["national_guard_limit"]) for who, x in guard.items()},
                   "38": {who: max(0, min(x, most) - max(0, x - most)) for who, x in basic.items()},
                   "39": {who: x for who, x in government.items() if salary[who] <= data["government_salary"]}}
        return bonds.of, subtract, taxed, {who: min(x, data["disability_limit"]) for who, x in disability.items()}, service

    def other_deductions(self, ret, fd, q, data, notes):
        """[(code, amount)] for Schedule ADJ line 8."""
        F, people, year, r = fd["f1040"], fd["people"], ret["tax_year"], data["other_deductions"]
        x = q.get("other_deductions")
        if not isinstance(x, dict) or set(x) - set(OTHER_DEDUCTIONS):
            raise InputError(f"{KEY}.other_deductions is missing, or has a name this skill doesn't know{': ' + ', '.join(sorted(set(x) - set(OTHER_DEDUCTIONS))) if isinstance(x, dict) else ''}. Use {{}} if none, or any of {', '.join(OTHER_DEDUCTIONS)}.")
        paid = {k: dollars(money(x.get(k), f"{KEY}.other_deductions.{k}")) for k in OTHER_DEDUCTIONS if k != "foster_children"}
        children = x.get("foster_children", 0)
        if type(children) is not int or not 0 <= children <= len(fd["deps"]):
            raise InputError(f"{KEY}.other_deductions.foster_children is how many of their dependents are in permanent foster care with them.")
        premiums = paid["long_term_care_premiums"], paid["older_worker_premiums"]
        if any(premiums) and fd["itemized"] and fd["sa"].get("4"):
            raise InputError(f"{KEY}.other_deductions: they itemized medical costs on the federal return. Virginia doesn't take off premiums that were deducted there. Leave out long_term_care_premiums and older_worker_premiums.")
        if premiums[1]:
            rule = r["premiums"]
            own = {who: sum((money(w["box1"]) for w in fd["w2s"] if w["owner"] == who), D(0)) + sum(c["31"] for c in fd["sc"] if c["owner"] == who) - fd["se"].get(who, {}).get("13", 0) for who in people}
            if F["11a"] > rule["agi"] or not any(year - p["_born"].year >= rule["age"] and own[who] >= rule["earned"] for who, p in people.items()):
                notes.append(f"Virginia's deduction for funeral, medical or dental premiums isn't claimed. It needs someone {rule['age']} or older who earned at least ${rule['earned']:,}, and federal income of ${rule['agi']:,} or less.")
                premiums = premiums[0], 0
        age = data["savings"]["no_limit_age"]
        out = [("101", fd["care"]["lines"].get("6", 0) if fd["care"] else 0), ("102", children * r["foster_child"]), ("103", paid["bone_marrow_fee"]),
               ("104", savings(q, "college_savings", "Commonwealth Savers 529 account", data["savings"]["college"], people, year, age, notes)),
               ("105", dollars(D(paid["teacher_courses"]) * r["teacher_percent"] / 100)), ("106", premiums[0]), ("107", paid["school_construction_gifts"]),
               ("109", min(dollars(D(paid["energy_sales_tax"]) * r["energy_percent"] / 100), r["energy_each"] * len(people))), ("110", min(paid["organ_donor_costs"], r["donor_each"] * len(people)))]
        if fd["itemized"]:
            miles, cents = self.amount(q, "charity_miles", "They itemize, and Virginia allows more than the federal return for each mile driven for a charity."), data["charity_mile_cents"]
            out.append(("111", dollars(D(miles) * (cents["virginia"] - cents["federal"]) / 100)))
        out += [("114", premiums[1]), ("115", savings(q, "able_savings", "ABLEnow or ABLEAmerica account", data["savings"]["able"], people, year, age, notes))]
        return [(code, amount) for code, amount in out if amount]

    def family_income(self, fd, q):
        """The dependents' own Virginia income. It counts for the low-income credit."""
        if not fd["deps"]:
            return {}
        x, names = q.get("dependents_income"), [d["first"] for d in fd["deps"]]
        if not isinstance(x, dict):
            raise InputError(f"{KEY}.dependents_income is missing. They may get a low-income credit, and it counts what their dependents made. Use {{\"Ana\": 700}}, or {{}} if none had income.")
        if set(x) - set(names):
            raise InputError(f"{KEY}.dependents_income has a name that isn't a dependent's first name: {', '.join(sorted(set(x) - set(names)))}.")
        return {name: dollars(money(v, f"{KEY}.dependents_income")) for name, v in x.items()}

    def compute(self, ret, fd, q, data, notes):
        F, people, deps, status, s1 = fd["f1040"], fd["people"], fd["deps"], fd["status"], fd["s1"] or {}
        joint, agi, claimed = "spouse" in people, F["11a"], fd["claimed"]
        if q.get("locality") not in data["localities"]:
            raise InputError(f"{KEY}.locality must be the three-digit code, in quotes, of the city or county where they lived on January 1, {ret['tax_year'] + 1}, like \"760\" for Richmond City. data/{ret['tax_year']}/{KEY}.json lists them.")
        for key in ("filed_last_year", "name_or_status_changed", "address_changed"):
            flag(q, key, KEY)
        if flag(q, "other_credits", KEY):
            raise Unsupported("They have a Virginia credit that this skill doesn't do yet.")
        bonds, subtract, taxed, disability, service = self.adjustments(ret, fd, q, data)
        us, idle = self.government_interest(fd, q), s1.get("7", 0)
        A = itemized(fd["sa"], agi, status, data) if fd["itemized"] else None
        standard = by_status(data["standard_deduction"], status)
        if claimed:
            standard = min(standard, max(0, fd["earned"]))
        deductions = self.other_deductions(ret, fd, q, data, notes)
        older = {who for who, p in people.items() if p["_born"].isoformat() <= data["age_deduction"]["born_by"]}
        extra = {who: (who in older) + p["blind"] for who, p in people.items()}
        shares = []

        def share():
            """Each spouse's income before the parts that depend on a choice. Only asked for when it matters."""
            if not shares:
                own, ours = couples_income(ret, fd, q, taxed), Shares()
                for x in ret["interest"]:
                    ours.add(x.get("owner"), money(x.get("us_treasury")), "interest")
                funds = dollars(money(q.get("us_government_dividends")))
                owners = {x.get("owner") for x in ret["dividends"]}
                if funds and len(owners) > 1:
                    theirs = self.amount(q, "us_government_dividends_spouse", "The spouses own different funds. How much of us_government_dividends is the spouse's?")
                    ours.add("spouse", theirs, "")
                    ours.add("taxpayer", funds - theirs, "")
                elif funds:
                    ours.add(min(owners), funds, "dividends")
                shares.append(own["spouse"] + bonds["spouse"] - ours.of["spouse"] - sum(x.get("spouse", 0) for x in subtract.values()))
            return shares[0]

        def attempt(credit, disabled):
            """The whole tax for one set of choices. credit gives up the age and service breaks. disabled is who takes disability pay off instead of the age deduction."""
            off = {who: x for who, x in disability.items() if who in disabled}
            aged = {} if credit else age_deduction({who: p["_born"] for who, p in people.items() if who not in off}, agi - F["6b"], joint, data)
            served = {} if credit else service
            J = {"1": dollars(sum(bonds.values())), "4": us, "5a": off.get("taxpayer", 0), "5b": off.get("spouse", 0),
                 "6": [(code, x) for code, x in sorted([("37", idle)] + [(code, sum(x.values())) for code, x in [*subtract.items(), *served.items()]]) if x], "8": deductions}
            J["3"], J["7"], J["9"] = J["1"], J["4"] + J["5a"] + J["5b"] + sum(x for _, x in J["6"]), sum(x for _, x in deductions)
            L = {"1": agi, "2": J["3"], "3": agi + J["3"], "4you": aged.get("taxpayer", 0), "4spouse": aged.get("spouse", 0), "4": sum(aged.values()), "5": F["6b"], "6": s1.get("1", 0), "7": J["7"]}
            L["8"] = L["4"] + L["5"] + L["6"] + L["7"]
            L["9"] = L["3"] - L["8"]
            L["10"], L["11"] = (A["19"], 0) if A else (0, standard)
            L["12a"], L["12b"] = len(people) + len(deps), 0 if credit else sum(extra.values())
            L["12"] = L["12a"] * data["exemption"] + L["12b"] * data["age_or_blind_exemption"]
            L["13"] = J["9"]
            L["14"] = L["10"] + L["11"] + L["12"] + L["13"]
            L["15"] = L["9"] - L["14"]
            L["16"] = 0 if L["9"] < by_status(data["no_tax_under"], status) else tax(L["15"], data)
            theirs, L["17"] = None, 0
            if joint and L["16"] and L["15"] > data["spouse_adjustment"]["taxable_from"]:
                theirs = dollars(share() - off.get("spouse", 0) - aged.get("spouse", 0) - sum(x.get("spouse", 0) for x in served.values()))
                L["17"] = spouse_adjustment(L["15"], {who: x - data["exemption"] - (0 if credit else extra[who] * data["age_or_blind_exemption"]) for who, x in (("taxpayer", L["9"] - theirs), ("spouse", theirs))}, data)
            L["18"] = L["16"] - L["17"]
            C, r = {}, data["low_income"]
            if credit:
                eic, n, most = F["27a"], len(people) + len(deps), r["poverty"]
                line = most[n - 1] if n <= len(most) else most[-1] + (n - len(most)) * r["more"]
                may = L["9"] <= line and L["18"]
                if eic or may:
                    family = self.family_income(fd, q)
                    if any(family.values()) and flag(q, "dependents_took_other_breaks", KEY):
                        eic = may = 0
                    C = {"10": L["9"] + sum(family.values()), "11": n, "14": eic, "16b": dollars(D(eic) * r["eitc_percent"] / 100)}
                    poor = may and C["10"] <= line
                    C["12"], C["13"] = (n, n * r["each"]) if poor else (0, 0)
                    C["17"] = max(C["16b"], min(C["13"], L["18"]))
                    C["family"] = [L["9"]] + [None] * joint + [family.get(d["first"], 0) for d in deps]      # a couple's income goes on one line
            L["23"] = C.get("17", 0)
            return {"L": L, "J": J, "C": C if L["23"] else {}, "cost": L["18"] - L["23"], "spouse_income": theirs if L["17"] else None}

        torn = sorted(set(disability) & older)
        tries = [attempt(False, set(disability) - {who for who, no in zip(torn, picks) if no}) for picks in product((True, False), repeat=len(torn))]
        best = min(tries, key=lambda x: x["cost"])
        if not claimed:
            other = attempt(True, set(disability))
            given = other["L"]["9"] != best["L"]["9"] or other["L"]["12"] != best["L"]["12"]
            if other["cost"] < best["cost"]:
                if given:
                    notes.append(f"The Virginia return gives up the age deduction, the extra age or blind exemptions, and any National Guard, military basic pay or government salary subtraction, because Virginia doesn't allow them with its low-income "
                                 f"or earned income credit. The credit is worth ${best['cost'] - other['cost']:,} more.")
                best = other
            elif other["L"]["23"] and given:
                notes.append("Virginia's low-income and earned income credits aren't claimed. They can't be combined with the age or service breaks on this return, which are worth at least as much.")
        L, J, C = best["L"], best["J"], best["C"]
        if C and len(str(abs(C["10"]))) > 5:
            raise Unsupported("The family's income has more than five digits, and Virginia's Schedule ADJ has only five boxes for it on line 10.")
        if torn and any(J[k] for k in ("5a", "5b")):
            notes.append("Someone 65 or older takes the disability subtraction instead of the age deduction, because it lowers the tax more. Virginia allows only one of them.")
        self.other_way(fd, A, standard, L, data, notes)

        for w in fd["w2s"]:
            for r in w.get("state") or []:
                if r.get("state") in self.SAME_TAX and money(r.get("tax")):
                    notes.append(f"{w['employer']} withheld {r['state']} tax. {r['state']} usually doesn't tax wages of Virginians who only commute there, and this return has no credit for it. File with {r['state']} to get it back.")
        held = {who: sum((t for w, _, t in self.w2s(fd) if w["owner"] == who), D(0)) for who in people}
        for _, who, _, _, x in self.payers(ret, people):
            held[who] += x
        L["19a"], L["19b"] = dollars(held["taxpayer"]), dollars(held.get("spouse", 0))
        L["20"], L["21"], L["22"] = self.estimated(ret), self.amount(q, "credit_from_last_year", "It's the part of last year's Virginia refund they left for this year."), dollars(money(q.get("extension_payment"), f"{KEY}.extension_payment"))
        L["26"] = sum(L[k] for k in ("19a", "19b", "20", "21", "22", "23"))
        L["27"], L["28"] = max(0, L["18"] - L["26"]), max(0, L["26"] - L["18"])
        L["33"] = L["34"] = self.own_use_tax(q, data)
        due = L["27"] + L["34"] - L["28"]
        L["35"], L["36"] = max(0, due), max(0, -due)
        if L["27"] > data["underpayment_note_over"]:
            notes.append("Virginia may add to the tax for paying too little during the year (Form 760C). Line 32 is left blank, and the state will bill you if it applies.")
        cover = [("Virginia adjusted gross income (line 9)", L["9"]), ("Virginia taxable income (line 15)", L["15"]), ("Tax (line 16)", L["16"])]
        cover += [(f"{name} (line {k})", L[k]) for name, k in (("Spouse Tax Adjustment", "17"), ("Net tax", "18"), ("Low-income or earned income credit", "23"), ("Use tax", "33")) if L[k] or k == "18"]
        cover += [(name, x) for name, x in (("Virginia tax withheld (lines 19a and 19b)", L["19a"] + L["19b"]), ("Other payments (lines 20 to 22)", L["20"] + L["21"] + L["22"])) if x]
        sheets = {form: {k: (name, x[k]) for k, name in LABELS[form].items() if x.get(k)} for form, x in (("Form 760", L), ("Schedule ADJ", {**J, **C}), ("Virginia Schedule A", A or {}))}
        sheets["Schedule ADJ"].update({f"code {code}": (CODES[code], x) for code, x in J["6"] + J["8"]})
        return {"refund": L["36"], "owed": L["35"], "cover": cover, "sheets": {k: x for k, x in sheets.items() if x}, "L": L, "J": J, "A": A, "C": C, "extra": extra, "spouse_income": best["spouse_income"]}

    def other_way(self, fd, A, standard, L, data, notes):
        """Virginia has to follow the federal choice to itemize. Say so when the other choice might cost less overall."""
        fed, F, status = fd["data"], fd["f1040"], fd["status"]
        if fd["claimed"] or not L["16"]:
            return
        if A:
            boxes = sum((p["_born"].isoformat() < fed["born_before_for_65"]) + p["blind"] for p in fd["people"].values())
            gap, better = F["12e"] - fed["standard_deduction"][status] - boxes * fed["extra_standard_deduction"][status], standard - A["19"]
        else:
            gap, better = F["12e"] - fd["sa"]["17"], itemized(fd["sa"], F["11a"], status, data)["19"] - standard
        saved = tax(L["15"], data) - tax(L["15"] - better, data)
        rate = max(percent for over, percent in fed["brackets"][status] if F["15"] >= over)
        if better > 0 and saved > D(gap) * D(str(rate)) / 100:
            kind = "the standard deduction" if A else "itemizing"
            notes.append(f"Virginia makes people follow the federal choice between itemizing and the standard deduction. The federal return uses the one that's better there. Choosing {kind} on both would add ${gap:,} to federal taxable income "
                         f"and save about ${saved:,} of Virginia tax, so it may cost less overall. Ask before changing it.")

    def own_use_tax(self, q, data):
        x = q.get("use_tax")
        if not isinstance(x, dict):
            if x is None or x == "table":
                raise InputError(f"{KEY}.use_tax is missing. It's tax on things bought without sales tax. Enter the tax, 0 if none, or {{\"purchases\": 200, \"food\": 0}} to work it out from what they spent. Virginia has no table by income.")
            return dollars(money(x, f"{KEY}.use_tax"))
        spent, food = self.amount(x, "use_tax.purchases", "What they spent on things bought without sales tax, apart from food."), self.amount(x, "use_tax.food", "Food and personal hygiene products bought without sales tax.")
        place = data["localities"][q["locality"]]
        return dollars(D(spent) * D(str(place[1] if len(place) > 1 else data["use_tax_percent"])) / 100 + D(food) * data["food_tax_percent"] / 100)

    def forms(self, ret, fd, st, private, folder):
        L, J, C, A, data, people, deps, a, q = st["L"], st["J"], st["C"], st["A"], st["data"], fd["people"], fd["deps"], ret["address"], ret[KEY]
        me, name = private.get("taxpayer_ssn"), couple(people)
        always = ("1", "3", "9", "14", "15", "16", "18", "26")
        v = {k: x for k, x in L.items() if k in MAPS["760"] and (x or k in always)}
        if not st["refund"] and not st["owed"]:
            v["35"] = 0
        street = f"{a['street']}, Apt {a['apt']}" if a.get("apt") else a["street"]
        v.update({"ssn": me, "ssn2": me, "street": street, "city": a["city"], "state": a["state"], "zip": a["zip"], "locality": q["locality"], "moved": q["address_changed"], "changed": q["name_or_status_changed"], "new": not q["filed_last_year"],
                  "claimed": fd["claimed"], "schedule_c": bool(fd["sc"]), "eic_claimed": bool(fd["f1040"]["27a"]), "eic": fd["f1040"]["27a"] or None, "status": "2" if fd["status"] == "mfj" else "1", "hoh": fd["status"] == "hoh",
                  "n_deps": str(len(deps) or ""), "n_a": str(L["12a"]), "dollars_a": L["12a"] * data["exemption"], "17_income": st["spouse_income"], "no_use_tax": not L["33"], "4_you": L["4you"] or None, "4_spouse": L["4spouse"] or None})
        if L["12b"]:
            v.update({"n_b": str(L["12b"]), "dollars_b": L["12b"] * data["age_or_blind_exemption"]})
        for who, p in people.items():
            at = "sp_" if who == "spouse" else ""
            v.update({f"{at}first": p["first"], f"{at}mi": p.get("middle_initial"), f"{at}last": surname(p), f"{at}ssn": private.get(f"{who}_ssn"), f"{at}dob": p["_born"].strftime("%m%d%Y"),
                      f"{at}four": "".join(c for c in p["last"] if c.isalpha())[:4].upper(), f"{at}phone": digits(p.get("phone"))})
            if L["12b"]:
                v.update({f"{at}old": "1" if st["extra"][who] > p["blind"] else "", f"{at}blind": "1" if p["blind"] else ""})
        if "spouse" in people:
            v["n_spouse"] = "1"
        if st["refund"]:
            v.update({k: x for k, x in self.bank_values(private).items() if k != "deposit"})
        out = [("Form 760", self.fill(folder, st, "760", v))]

        if J["3"] or J["7"] or J["9"] or C:
            top = {"ssn": me, "name": name}
            v, more = {**top, **{k: J[k] for k in ("1", "3", "4", "5a", "5b", "7", "9") if J[k]}}, dict(top)
            for letter, line in (("s", "6"), ("d", "8")):
                for i, (code, x) in enumerate(J[line], 1):
                    (v if i <= 3 else more).update({f"{letter}{i}_code": code, f"{letter}{i}": x})
            for line, total in (("6", "22"), ("8", "33")):
                if len(J[line]) > 3:
                    more[total], v["more"] = sum(x for _, x in J[line][3:]), True
            if C:
                v.update({k: C[k] for k in ("10", "13", "14", "16b", "17")})
                v.update({"11": C["11"], "12": C["12"] or None})
                for (key, who, number), income in list(zip([k for k in self.family(people, deps, private) if k[0]], C["family"])):
                    v.update({key: who, f"{key}_ssn": ssn(number), f"{key}_income": income})
            out.append(("Schedule ADJ", self.fill(folder, st, "schedule-adj", v)))
            if len(more) > len(top):
                out.append(("Schedule ADJS", self.fill(folder, st, "schedule-adjs", more)))
        if A:
            v = {k: x for k, x in A.items() if x or k in ("2", "3", "4", "7", "10", "14", "17", "18", "19")}
            v.update({"ssn": me, "name": name, "status": {"single": "1", "mfj": "2", "hoh": "4", "qss": "5"}[fd["status"]], "c1": L["1"], "c3": L["1"], "c5": L["1"]})
            out.append(("Virginia Schedule A", self.fill(folder, st, "schedule-a", v)))
        if C and len(C["family"]) > len(people) + 2:
            rows = [(f"{escape(who)}, {ssn(number) or 'Social Security number: _______________'}{' (counted on the line above)' if x is None else ''}", x or 0) for (_, who, number), x in zip(self.family(people, deps, private), C["family"])]
            out.append(("Statement for Virginia", pdfkit.make_pdf([pdfkit.para(f"{ret['tax_year']} Schedule ADJ, line 10: family Virginia adjusted gross income", pdfkit.H1), pdfkit.para(escape(name) + (f", {ssn(me)}" if me else ""), pdfkit.ROW),
                                                                  Spacer(1, 8), pdfkit.money_table(rows + [("Total, on Schedule ADJ line 10", C["10"])])], "Mail this page with your Virginia return.")))
        return out

    def family(self, people, deps, private):
        """[(name of the row on Schedule ADJ or "", who, number)] in the same order as the incomes."""
        numbers = private.get("dependent_ssns") or []
        rows = [("you" if who == "taxpayer" else who, full_name(p), private.get(f"{who}_ssn")) for who, p in people.items()]
        return rows + [(f"dep{i}" if i <= 2 else "", full_name(d), numbers[i - 1] if i <= len(numbers) else "") for i, d in enumerate(deps, 1)]

    def fill(self, folder, st, form, values):
        """Numbers go to the right end of the digit boxes, a loss fills the box marked LOSS, and ovals are filled in, not checked."""
        fields, path = self.MAPS[form], folder / st["data"]["forms"][form]["url"].rsplit("/", 1)[-1]
        blanks = [list(pdfkit.widgets(p)) for p in PdfReader(str(path)).pages]
        size = {name: int(most) for page in blanks for name, _, _, most, flags in page if flags & pdfkit.COMB and most}
        text, ours = {}, []
        for k, x in values.items():
            if x is True:
                ours.append(k)
            elif isinstance(x, int) and x is not False and fields[k] in size:
                if x < 0:
                    if f"{k}_loss" not in fields:
                        raise RuntimeError(f"{path.name}: {k} can't be negative")
                    ours.append(f"{k}_loss")
                if len(str(abs(x))) > size[fields[k]]:
                    raise RuntimeError(f"{path.name}: {x} doesn't fit in {k}")
                text[k] = str(abs(x)).rjust(size[fields[k]])
            else:
                text[k] = x
        out = pdfkit.fill(path, fields, text)
        self.ovals(form, out, blanks, ours)
        return out

    def ovals(self, form, out, blanks, keys):
        todo = {tuple(self.MAPS[form][k].rsplit("/", 1)) for k in keys}
        for page, boxes in zip(out, blanks):
            buf = BytesIO()
            c = canvas.Canvas(buf, pagesize=(float(page.mediabox.width), float(page.mediabox.height)))
            for name, r, options, *_ in boxes:
                hit = {(name, o) for o in options} & todo
                if hit:
                    c.roundRect(r[0] + 1, r[1] + 1, r[2] - r[0] - 2, r[3] - r[1] - 2, (r[3] - r[1]) / 2 - 1, stroke=0, fill=1)
                    todo -= hit
            c.showPage()
            c.save()
            page.merge_page(PdfReader(BytesIO(buf.getvalue())).pages[0])
        if todo:
            raise RuntimeError(f"{form}: no place on the form for {sorted(todo)}")

    def filing(self, ret, fd, st, private):
        L, C, data, year = st["L"], st["C"], st["data"], ret["tax_year"]
        attach, rule = [], data["electronic_payment"]
        if L["19a"] or L["19b"]:
            attach.append("Add a copy of every W-2 and 1099 that shows Virginia tax withheld, behind the forms.")
        write = ["If the Virginia Department of Taxation mailed you a 7-character ID Theft PIN, write it at the bottom of Form 760, page 2. The IRS one doesn't work there.",
                 "You can add your Virginia driver's license number and issue date on page 1. It's optional, and can speed things up."]
        if st["owed"] > rule["over"] or L["18"] > rule["tax_over"]:
            pay = f"Virginia requires an electronic payment when a payment is over ${rule['over']:,} or the year's tax is over ${rule['tax_over']:,}. Pay from a bank account at tax.virginia.gov/payments by the due date. It's free."
        else:
            pay = (f"Pay from a bank account at tax.virginia.gov/payments. It's free. Or make a check out to \"Department of Taxation\", write your Social Security number and \"{year} Virginia income tax payment\" on it, "
                   "and put it in the envelope. No voucher is needed.")
        pay += " A card costs extra. If you use one, fill in the oval on line 35."
        where = "They go at the top of both pages of Form 760, and at the top of each schedule." + (" Everyone's number also goes in the table on Schedule ADJ, page 2." if C else " Virginia doesn't ask for the children's numbers.")
        due = date.fromisoformat(data["due_date"])
        return {"warning": f"The Virginia return is due {due:%B} {due.day}, {due.year}, later than the federal one.", "sign": "Form 760, page 2", "ssn_where": where, "bank_where": "on Form 760 page 2, under line 36" if st["refund"] else "", "write": write, "attach": attach,
                "print": "Use plain white letter paper and black ink, one side only. Mail these printed pages, not photocopies of them.", "stack": "Don't use staples.", "pay": pay,
                "address": data["mail"]["payment" if st["owed"] else "refund"],
                "online": "You can also hand the return to the Commissioner of the Revenue, Director of Finance or Director of Tax Administration where you live." + (" A paper return's refund takes about 8 weeks, and Certified Mail can add 3 more." if st["refund"] else "")}
