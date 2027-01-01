"""Missouri, full-year residents: Form MO-1040 with MO-A, MO-PTS, MO-CRP and MO-WFTC."""
from datetime import date
from decimal import Decimal as D

from common import InputError, Unsupported, by_status, day, dollars, flag, money
from names import anyone_ssn, child_ssn, full_name, split_ssn, ssn
from pdfkit import lines
from states.base import FEDERAL_COPY, State, line_sheets, percent, up_to

KEY = "missouri"
MAIN, ONE, TWO, NET, PUBLIC, PLANS, BENEFITS, ALL, PTS, CRP, WFTC, HEALTH, CARE, BUSINESS = (
    "MO-1040", "MO-A Part 1", "MO-A Part 2", "MO-A Part 2 worksheet", "MO-A Part 3 Section A", "MO-A Part 3 Section B", "MO-A Part 3 Section C", "MO-A Part 3 Section D", "MO-PTS", "MO-CRP", "MO-WFTC", "Form 5695", "Long-term care worksheet", "Business income worksheet")
SIDES = (("Y", "taxpayer", "yourself"), ("S", "spouse", "spouse"))
OWNERS = ("taxpayer", "spouse", "joint")
WHY_OWNER = "Missouri splits a couple's income, and works out each one's tax apart. Use taxpayer, spouse, or joint if they own it together."
WHY_BONDS = "Interest from bonds of Missouri and its cities, counties and schools, or from Puerto Rico, Guam or the US Virgin Islands."
PENSIONS = {"public": "from a federal, state or local government", "private": "from any other employer, or an annuity they bought", "military": "military retirement", "railroad": "from the Railroad Retirement Board"}
SOCIAL = {"social_security": "retirement or a living spouse's record", "survivor": "paid because a husband or wife died", "disability": "Social Security disability", "railroad": "a blue Form RRB-1099 from the Railroad Retirement Board"}
DISABLED = {"military_service": "B", "other": "C"}


def each(names):
    """{"1Y": ..., "1S": ...}. Column Y is the taxpayer and column S the spouse."""
    return {f"{k}{c}": f"{label}, {word}" for k, label in names.items() for c, _, word in SIDES}


LABELS = {
    MAIN: {**each({"1": "Federal adjusted gross income", "2": "Additions (MO-A)", "3": "Total income", "4": "Subtractions (MO-A)", "5": "Missouri adjusted gross income"}), "6": "Missouri adjusted gross income, together", **each({"7": "Share of the income"}),
           "8": "Pension and Social Security exemption (MO-A Part 3)", "9": "Federal income tax", "10": "Other federal tax", "11": "Total federal tax", "12": "Percentage for that income", "13": "Federal tax deduction", "14": "Standard or itemized deduction",
           "15": "Head of household or surviving spouse", "16": "Long-term care insurance", "17": "Health care sharing ministry", "18": "Active duty pay", "19": "Guard and Reserve pay", "25": "Total deductions", "26": "Income after deductions",
           **each({"27": "Share of line 26", "29": "Taxable income", "30": "Tax from the chart", "32": "Missouri income percentage", "33": "Balance", "35": "Subtotal"}), "36": "Total tax",
           "37": "Missouri tax withheld", "38": "Estimated tax and last year's credit", "41": "Paid with an extension", "43": "Property tax credit (MO-PTS)", "44": "Working family credit (MO-WFTC)", "45": "Total payments and credits", "49": "Overpayment", "53": "Refund", "54": "Underpayment", "56": "Amount due"},
    ONE: each({"1": "Interest from other states' bonds", "7": "Total additions", "8": "US government interest", "9": "State tax refund", "10": "Military retirement", "11": "Railroad retirement and combat pay", "12": "529 plan", "13": "Health insurance (Form 5695)", "15": "ABLE account", "17": "Business income deduction", "18": "Capital gain", "19": "Total subtractions"}),
    TWO: {"1": "Federal itemized deductions", "2": "Social Security tax, yourself", "3": "Social Security tax, spouse", "4": "Railroad retirement tax, yourself", "5": "Railroad retirement tax, spouse", "6": "Medicare tax", "7": "Self-employment tax", "8": "Total",
          "9": "State and local income tax", "10": "Earnings tax in that", "11": "Net state income tax", "12": "Missouri itemized deductions"},
    NET: {"1": "State and local taxes", "2": "State and local income tax", "3": "Earnings tax in that", "4": "Income tax without earnings tax", "5": "Share of all the taxes", "6": "Taxes the federal return allowed", "7": "Net state income tax"},
    PUBLIC: {**each({"1": "Taxable public pension", "2": "Up to the most Social Security pays", "3": "Social Security exemption", "4": "Public pension exemption"}), "5": "Total public pension exemption"},
    PLANS: {"1": "Missouri adjusted gross income", "2": "Taxable Social Security", "3": "Income without it", "4": "Income limit", "5": "Income over the limit", **each({"6": "Taxable private pensions and IRAs", "7": "Up to the limit for each person"}), "8": "Both together", "9": "Private pension exemption"},
    BENEFITS: {**each({"1": "Taxable Social Security", "2": "Taxable Social Security disability", "3": "Exemption"}), "4": "Total Social Security exemption"},
    ALL: {"Total": "Pension and Social Security exemption"},
    PTS: {"1": "Missouri adjusted gross income", "2": "Social Security that isn't taxed", "3": "Pensions, interest and other income that isn't taxed", "4": "Railroad retirement", "5": "Veterans benefits", "6": "Public assistance and child support", "7": "Losses not from a business",
          "8": "Household income", "9": "Deduction for a couple", "10": "Net household income", "11": "Property tax", "12": "Share of rent", "13": "Property tax and rent share", "14": "Property tax credit"},
    CRP: {f"{n} {i}": f"{label}, rental {i}" for i in range(1, 13) for n, label in (("6", "Rent paid"), ("7", "Percentage for that kind of home"), ("8", "Net rent"), ("9", "Share that counts as property tax"))},
    WFTC: {"5": "Federal earned income credit", "6": "Missouri's share of it", "7": "Missouri tax", "8": "Credits used before this one", "9": "Tax left", "10": "Working family credit"},
    HEALTH: {"1": "Social Security benefits", "2": "Taxable Social Security", "3": "Taxable share", **each({"4": "Premiums taken out of Social Security", "5": "Taxable share of those", "6": "Other premiums", "7": "Premiums that count"}), "8": "Both together", **each({"9": "Share of the premiums"}),
             "10": "Medical costs on Schedule A", "11": "Medical costs deducted", "12": "Share deducted", "13": "Premiums already deducted", "14": "Premiums left", "15": "Federal taxable income", "16": "Smaller amount", **each({"17": "Health insurance subtraction"})},
    CARE: {"A": "Long-term care premiums", "B": "Medical costs deducted", "C": "Medical costs on Schedule A", "D": "Long-term care premiums in that", "E": "Other medical costs", "F": "Premiums already deducted", "G": "Premiums left", "H": "Long-term care deduction"},
    BUSINESS: each({"1": "Business profit", "5": "Business income", "6": "Business income deduction"}),
}
ALWAYS = {MAIN: ("1Y", "5Y", "6", "13", "14", "25", "26", "29Y", "30Y", "36", "45"), PTS: ("1", "8", "9", "10"), WFTC: ("9", "10")}


def both(names, tail=""):
    """{"1Y": "1Y"}: boxes named after their lines."""
    return {f"{n}{c}": f"{n}{c}{tail}" for n in names for c in "YS"}


def who(ssn_boxes, spouse_boxes, first="First Name", sp_first="Spouses First Name", last="Last Name", sp_last="Spouses Last Name"):
    """The name block at the top of each form."""
    return {**{f"ssn_{c}": b for c, b in zip("abc", ssn_boxes)}, **{f"sp_ssn_{c}": b for c, b in zip("abc", spouse_boxes)}, "first": first, "mi": "MI", "last": last, "sp_first": sp_first, "sp_mi": "MI_2", "sp_last": sp_last}


MAPS = {
    "mo-1040": {
        **who(("Social Security Number", "undefined_8", "undefined_9"), ("Spouses Social Security Number", "undefined_10", "undefined_11")), "suffix": "Suffix", "sp_suffix": "Suffix_2",
        "street": "Present Address Include Apartment Number or Rural Route", "city": "City Town or Post Office", "state": "State", "zip": "ZIP Code", "county": "County of Residence",
        "extension": "Federal Extension/On", "federal": "Federal Extension Attach a copy Federal Extension Form 4868/SS - Yes",
        "single": "undefined_7/On", "claimed": "Single/On", "mfj": "Claimed as a/On", "hoh": "Married Filing_2/On", "qss": "Head of/On",          # the names are one box off
        **{f"{k}{c}": f"{w}{n}/On" for k, n in (("62", ""), ("65", "_2"), ("blind", "_3"), ("disabled", "_4")) for c, w in (("Y", "Yourself"), ("S", "Spouse"))},
        **both(("1", "2", "3", "4", "5", "7", "27", "28", "29", "30", "31", "32", "33", "34", "35")), **{n: n for n in ("6", *map(str, range(8, 20)), "24", "25", "26", *map(str, range(36, 46)))},
        "49": "00_4", "50": "00_5", "53": "00_22", "54": "53", "55": "54", "56": "55", "email": "Email Address", "phone": "Daytime Telephone"},
    "mo-a": {
        **who(("Social Security Number", "undefined_3", "undefined_4"), ("Spouses Social Security Number", "undefined_5", "undefined_6")), "suffix": "Suffix", "sp_suffix": "Suffix_2",
        f"{ONE}:1Y": "Yourself Y", f"{ONE}:1S": "Spouse S", **{f"{ONE}:{k}": b for k, b in both([str(n) for n in range(2, 20)]).items()}, "railroad": "Check Box #10/Railroad", "combat": "Check Box #10/Combot Pay",
        f"{TWO}:1": "Line 1", **{f"{TWO}:{n}": str(n) for n in range(2, 13)}, f"{NET}:1": "1", **{f"{NET}:{n}": f"{n}_2" for n in range(2, 8)},
        **{f"{PUBLIC}:{k}": f"{k[0]}{k[1]}X" for k in both("1234")}, f"{PUBLIC}:5": "5_3",
        f"{PLANS}:1": "6S_2", f"{PLANS}:2": "2XXXX", f"{PLANS}:3": "7Y_2", f"{PLANS}:4": "8S_2X", f"{PLANS}:5": "9S_2X", f"{PLANS}:6Y": "8Y_2", f"{PLANS}:6S": "8S_2", f"{PLANS}:7Y": "9Y_2", f"{PLANS}:7S": "9S_2", f"{PLANS}:8": "10_2", f"{PLANS}:9": "11_2",
        f"{BENEFITS}:1Y": "00_4", f"{BENEFITS}:1S": "00_5", f"{BENEFITS}:2Y": "00_11", f"{BENEFITS}:2S": "00_7", f"{BENEFITS}:3Y": "00_6", f"{BENEFITS}:3S": "00_9", f"{BENEFITS}:4": "00_10", f"{ALL}:Total": "00_16"},
    "mo-pts": {
        **who(("Social Security Number", "undefined_3", "undefined_4"), ("Spouses Social Security Number", "undefined_7", "undefined_8"), sp_last="Last Name_2"),
        "born_m": "Date of Birth MMDDYYYY", "born_d": "undefined_5", "born_y": "undefined_6", "sp_born_m": "Spouses Date of Birth MMDDYYYY", "sp_born_d": "undefined_9", "sp_born_y": "undefined_10",
        **{f"why {x}": f"Q/{x}" for x in "ABCD"}, "one": "FS/1", "couple": "FS/2", **{str(n): str(n) for n in range(1, 15)}},
    "mo-crp": {
        "ssn_a": "1 Social Security Number", "ssn_b": "undefined", "ssn_c": "If yes", "sp_ssn_a": "Spouses Social Security Number", "sp_ssn_b": "undefined_2", "sp_ssn_c": "undefined_3", "related": "related 1/Yes", "explain": "explain", "name": "2 Taxpayer Name",
        "street": "Unit PO Box Not Allowed", "apt": "Apartment", "city": "City", "state": "State", "zip": "ZIP Code", "l_name": "3 Landlords Name", "l_street": "Landlords Street Address", "l_apt": "Apartment_2", "l_city": "City_2", "l_state": "State_2", "l_zip": "ZIP Code_2",
        "l_phone": "4 Landlords Phone Number Must be completed", "from_m": "MMDDYY", "from_d": "undefined_5", "to_m": "MMDDYY_2", "to_d": "undefined_7", "6": "6_2", "7": "7_2", "8": "8_2", "9": "9",
        **{f"box {x}": f"Select 1/{x}" for x in "ABCDEFG"}, "sharing 1": "G1/50", "sharing 2": "G1/33", "sharing 3": "G1/25"},
    "mo-wftc": {
        **who(("Social Security Number", "undefined_3", "undefined_4"), ("Spouses Social Security Number", "undefined_5", "undefined_6")), "q1": "Check Box 1/Y", "q2": "Checkbox 2/N", "q3": "Checkbox 3/N",
        "kid1": "Child 1 Name.0", "kid2": "Child 2 Name", "kid3": "Child 3 Name", **{f"kid_ssn{i}": f"Childs Social Security NumberRow{i}" for i in (1, 2, 3)}, **{f"kid_born{i}": f"Childs Date of Birth MMDDYYYYRow{i}" for i in (1, 2, 3)}, **{str(n): str(n) for n in range(5, 11)}},
}


def tax_on(income, data):
    """The tax chart, for one person. Rounded once, at the end."""
    row = next(r for r in reversed(data["tax_chart"]) if income > r["over"] or not r["over"])
    return dollars(row["base"] + (income - row["over"]) * D(str(row["percent"])) / 100)


def chart(income, tax, data):
    """The property tax credit chart. Each row takes another 1/16% of income, and amounts are the middle of each row and column (RSMo 135.030)."""
    p = data["property_tax"]
    c = p["chart"]
    if income <= c["all_up_to"] or tax <= 0:
        return max(0, tax)
    row = (income - c["all_up_to"] - 1) // c["income_step"]
    low = c["all_up_to"] + row * c["income_step"]
    high = min(low + c["income_step"], p["most_income_owner"])
    middle = D((tax - 1) // c["tax_step"] * c["tax_step"]) + D(c["tax_step"]) / 2
    return max(0, dollars(middle - D((row + 1) * c["sixteenths_per_step"]) / 1600 * (low + high) / 2))


def lost(agi, loss):
    """The part of a loss that really lowered federal income, which can't go below zero in Missouri (booklet page 18)."""
    return max(0, loss - max(0, -agi))


class Shares(dict):
    """{person: exact amount}. Something a couple owns together is half each."""

    def __init__(self, people):
        super().__init__(dict.fromkeys(people, D(0)))

    def add(self, who, amount, name=""):
        amount = D(amount)
        if len(self) == 1:
            who = "taxpayer"
        if who == "joint":
            for x in self:
                self[x] += amount / 2
        elif who in self:
            self[who] += amount
        elif amount:
            raise InputError(f"{name}: owner is missing. {WHY_OWNER}")

    def rounded(self):
        """{person: dollars}. They add up to the rounded total."""
        out = {"taxpayer": dollars(sum(self.values()))}
        if "spouse" in self:
            out["spouse"] = dollars(self["spouse"])
            out["taxpayer"] -= out["spouse"]
        return out


class Missouri(State):
    CODE, NAME, KEY, AGENCY = "MO", "Missouri", KEY, "Missouri Department of Revenue"
    MAPS = MAPS
    WANTS_EMPLOYER_IDS = False
    FULL_NAMES = True           # "Child 1 Name.0"
    OPTIONAL = ("extension_payment", "federal_extension", "railroad_tax", "us_government_dividends", "us_government_dividends_spouse", "loss_carryover_owner", "student_loan_owner", "health_insurance_in_medical_expenses",
                "long_term_care_in_medical_expenses", "business_all_in_missouri", "property_tax_credit")

    # ------------------------------------------------ whose income

    def income(self, ret, fd, q, plans, social):
        """({person: federal adjusted gross income}, {person: stock gains}), both exact."""
        from engine import sale_row
        F, s1, people = fd["f1040"], fd["s1"] or {}, fd["people"]
        x, gains, care = Shares(people), Shares(people), F["1e"]
        for w in fd["w2s"]:
            x.add(w["owner"], money(w["box1"]))
            if care and money(w.get("box10")):
                x.add(w["owner"], care)
                care = 0
        for section, key in (("interest", "amount"), ("dividends", "ordinary"), ("digital_income", "amount")):
            for i, r in enumerate(ret[section], 1):
                x.add(r.get("owner"), money(r.get(key)), f"{section} #{i}")
        for c in fd["sc"]:
            x.add(c["owner"], c["31"])

        for i, r in enumerate(ret["dividends"], 1):
            gains.add(r.get("owner"), dollars(money(r.get("capital_gain_distributions"))), f"dividends #{i}")
        for i, s in enumerate(ret["sales"], 1):
            _, row, proceeds, cost = sale_row(s, i, ret["tax_year"])
            gains.add(s.get("owner"), row["h"] if row else proceeds - cost, f"sales #{i}")
        left = sum(dollars(money(ret["capital_loss_carryover"][k])) for k in ("short", "long"))
        if left:
            if len(people) == 2 and q.get("loss_carryover_owner") not in OWNERS:
                raise InputError(f"{KEY}.loss_carryover_owner is missing. Whose stock losses were left over from last year? {WHY_OWNER}")
            gains.add(q.get("loss_carryover_owner"), -left)
        own = dict(gains)
        if sum(own.values()) < F["7a"]:             # the yearly limit on losses belongs to whoever had them
            losses, room = -sum(v for v in own.values() if v < 0), F["7a"] - sum(v for v in own.values() if v > 0)
            own = {who: room * -v / losses if v < 0 else v for who, v in own.items()}

        asked = ret["adjustments"]
        parts = [*own.items(), *((r["owner"], n) for r, _, n in plans), *social.items(), *((who, -se["13"]) for who, se in fd["se"].items()), *((who, h.get("16", 0) - h["13"]) for who, h in fd["hsa"].items())]
        parts += [(r["owner"], money(r["amount"]) - money(r.get("repaid"))) for r in ret["unemployment"]]
        parts += [(who, -min(money(paid), D(fd["data"]["educator_limit"]))) for who, paid in (asked.get("educator_expenses") or {}).items()] if s1.get("11") else []
        parts += [(who, -money(p.get("traditional"))) for who, p in asked["ira"].items()] if s1.get("20") else []
        if s1.get("21"):
            if len(people) == 2 and q.get("student_loan_owner") not in OWNERS:
                raise InputError(f"{KEY}.student_loan_owner is missing. Who paid the student loan interest? {WHY_OWNER}")
            parts.append((q.get("student_loan_owner"), -s1["21"]))
        parts.append(("joint", s1.get("1", 0)))         # a taxed state refund. Line 9 of MO-A takes it off the same way.
        for who, amount in parts:
            x.add(who, amount)
        off = F["11a"] - sum(x.values())
        if abs(off) > 10:
            raise Unsupported("Each spouse's income doesn't add up to the federal return, so Missouri's two columns can't be worked out.")
        x["taxpayer"] += off                            # the federal lines are rounded one by one
        return x, own

    def social(self, ret, fd):
        """{kind: {person: taxable Social Security}}, exact, by what each person was paid."""
        F, out = fd["f1040"], {k: Shares(fd["people"]) for k in SOCIAL}
        whole = sum((money(r["box5"]) for r in ret["ssa_1099"]), D(0))
        for i, r in enumerate(ret["ssa_1099"], 1):
            if r.get("missouri_kind") not in SOCIAL:
                raise InputError(f"ssa_1099 #{i}: missouri_kind is missing. Use {self.choices(SOCIAL)}.")
            if whole:
                out[r["missouri_kind"]].add(r["owner"], F["6b"] * money(r["box5"]) / whole)
        return out

    def choices(self, kinds):
        return ", ".join(f"{k} ({v})" for k, v in kinds.items())

    def pensions(self, plans, people):
        """{kind: {person: dollars}} for everything the federal return taxes. An IRA is private."""
        out = {k: dict.fromkeys(people, 0) for k in PENSIONS}
        for x, name, n in plans:
            kind = "private" if x["kind"] == "ira" else x.get("missouri_kind")
            if kind not in PENSIONS:
                raise InputError(f"{name}: missouri_kind is missing. Use {self.choices(PENSIONS)}.")
            out[kind][x["owner"]] += n
        return out

    def government(self, ret, fd, q):
        """US government interest, by person."""
        self.government_interest(fd, q)             # it checks the answer
        out, people = Shares(fd["people"]), fd["people"]
        for i, x in enumerate(ret["interest"], 1):
            out.add(x.get("owner"), money(x.get("us_treasury")), f"interest #{i}")
        funds = money(q.get("us_government_dividends")) if ret["dividends"] else D(0)
        if funds:
            owners, theirs = {x.get("owner") for x in ret["dividends"]}, D(0)
            if len(people) == 2 and len(owners) > 1:
                self.amount(q, "us_government_dividends_spouse", "They own different funds. How much of us_government_dividends is the spouse's? Count half of a fund they own together.")
                theirs = money(q["us_government_dividends_spouse"])
                if theirs > funds:
                    raise InputError(f"{KEY}.us_government_dividends_spouse is more than us_government_dividends.")
                out.add("spouse", theirs)
            out.add("taxpayer" if len(owners) > 1 else owners.pop(), funds - theirs, "dividends")
        return out

    # ------------------------------------------------ Form MO-A

    def military(self, fd, q):
        """{kind: {person: dollars}} of military pay in box 1 of a W-2."""
        out = {k: {} for k in ("active", "reserve", "combat")}
        why = 'Military pay in box 1 of a W-2, by kind: {"taxpayer": {"active": 30000, "reserve": 0, "combat": 0}}. reserve is National Guard and Reserve pay and bonuses. combat is pay from a combat zone.'
        for who, x in self.people_in(q, "military_pay", fd["people"], why).items():
            if not isinstance(x, dict) or set(x) - set(out):
                raise InputError(f"{KEY}.military_pay: for each person, use active, reserve and combat.")
            for k in x:
                out[k][who] = dollars(money(x[k], f"{KEY}.military_pay.{k}"))
            if sum(out[k].get(who, 0) for k in out) > dollars(self.wages(fd, who)) + 2:         # each part is rounded
                raise InputError(f"{KEY}.military_pay is more than all the wages of the {who}.")
        return out

    def saved(self, q, key, people, why, limit, what, notes):
        out = {}
        for who, n in self.by_person(q, key, people, why).items():
            out[who] = min(n, limit)
            if n > limit:
                notes.append(f"Missouri: ${n - limit:,} of the {who}'s {what} is over the limit of ${limit:,} for each person, so it doesn't come off.")
        return out

    def health(self, fd, q, people):
        """Form 5695, for premiums paid with money that was taxed."""
        F, sa, H = fd["f1040"], fd["sa"], {}
        paid = {}
        for who, x in self.people_in(q, "health_insurance", people, 'Health insurance they paid for with money that was taxed: {"taxpayer": {"from_social_security": 2220, "other": 1200}}. from_social_security is Medicare premiums taken out of their benefits. Leave out premiums taken from pay before tax, premiums the tax credit paid, and long-term care insurance.').items():
            if not isinstance(x, dict) or set(x) - {"from_social_security", "other"}:
                raise InputError(f"{KEY}.health_insurance: for each person, use from_social_security and other.")
            paid[who] = {k: dollars(money(n, f"{KEY}.health_insurance.{k}")) for k, n in x.items()}
        if not any(n for x in paid.values() for n in x.values()):
            return H
        H["1"], H["2"] = F["6a"], F["6b"]
        share = dollars(D(F["6b"]) * 100 / F["6a"]) if F["6a"] else 0
        if any(x.get("from_social_security") for x in paid.values()):
            if not F["6a"]:
                raise InputError(f"{KEY}.health_insurance has premiums from Social Security, but there's no Form SSA-1099.")
            H["3"] = f"{share}%"
        for c, who, _ in SIDES[:len(people)]:
            x = paid.get(who, {})
            H[f"4{c}"], H[f"6{c}"] = x.get("from_social_security", 0), x.get("other", 0)
            H[f"5{c}"] = percent(H[f"4{c}"], share)
            H[f"7{c}"] = H[f"5{c}"] + H[f"6{c}"]
        H["8"] = H["7Y"] + H.get("7S", 0)
        if not H["8"]:
            return H
        mine = dollars(D(H["7Y"]) * 100 / H["8"])
        H["9Y"] = f"{mine}%"
        H["13"], left = 0, H["8"]
        if fd["itemized"] and sa.get("4"):
            if q.get("health_insurance_in_medical_expenses") is None:
                raise InputError(f"{KEY}.health_insurance_in_medical_expenses is missing. Is this health insurance also in itemized_deductions.medical_expenses? It can't come off twice.")
            if flag(q, "health_insurance_in_medical_expenses", KEY):
                H["10"], H["11"] = sa["1"], sa["4"]
                part = dollars(D(sa["4"]) * 100 / sa["1"])
                H["12"], H["13"] = f"{part}%", percent(H["8"], part)
                H["14"] = left = H["8"] - H["13"]
        H["15"] = F["15"]
        H["16"] = min(left, F["15"])
        H["17Y"] = percent(H["16"], mine)
        if len(people) == 2:
            H["9S"], H["17S"] = f"{100 - mine}%", H["16"] - H["17Y"]
        return H

    def part_one(self, ret, fd, q, data, x, gains, pensions, social, military, notes):
        """(additions and subtractions by column, Form 5695, the business worksheet)"""
        people, A, B = fd["people"], {}, {}
        bonds, refund, rail = Shares(people), Shares(people), Shares(people)
        for r, name, taxed in self.other_bonds(ret, WHY_BONDS):
            bonds.add(r.get("owner"), taxed, name)
        refund.add("joint", (fd["s1"] or {}).get("1", 0))
        for who, n in social["railroad"].items():
            rail.add(who, n + pensions["railroad"][who] + military["combat"].get(who, 0))
        plan = self.saved(q, "college_savings", people, "Money they put into a 529 college savings plan during the year. Any state's plan counts.", data["savings_limit"]["529"], "529 plan money", notes)
        able = self.saved(q, "able_contributions", people, "Money they put into an ABLE account, for someone with a disability.", data["savings_limit"]["able"], "ABLE account money", notes)
        H = self.health(fd, q, people)
        profit = {who: sum(c["31"] for c in fd["sc"] if c["owner"] == who) for who in people}
        if fd["sc"]:
            if q.get("business_all_in_missouri") is None:
                raise InputError(f"{KEY}.business_all_in_missouri is missing. Did they do all the work of their business in Missouri? Missouri takes off {data['business_percent']}% of profit made there.")
            if not flag(q, "business_all_in_missouri", KEY):
                raise Unsupported("Part of their business income is from outside Missouri, so only part of it gets the business income deduction. Another state may tax it too. This skill doesn't do that yet.")
        line7 = fd["f1040"]["7a"]
        up = {who: max(D(0), n) for who, n in gains.items()}
        gain = Shares(people)
        if line7 > 0:           # a loss of one spouse uses up part of the other's gain
            for who, n in up.items():
                gain.add(who, line7 * n / sum(up.values()))
        by_line = {"1": bonds.rounded(), "8": self.government(ret, fd, q).rounded(), "9": refund.rounded(), "10": pensions["military"], "11": rail.rounded(), "12": plan, "15": able, "18": gain.rounded()}
        for c, who, _ in SIDES[:len(people)]:
            A.update({f"{k}{c}": n.get(who, 0) for k, n in by_line.items()})
            B[f"1{c}"], B[f"5{c}"] = profit[who], max(0, profit[who])
            A[f"13{c}"], A[f"17{c}"] = H.get(f"17{c}", 0), percent(B[f"5{c}"], data["business_percent"])
            B[f"6{c}"] = A[f"17{c}"]
            A[f"7{c}"] = A[f"1{c}"]
            A[f"19{c}"] = sum(A[f"{n}{c}"] for n in (8, 9, 10, 11, 12, 13, 15, 17, 18))
        return A, H, B if fd["sc"] else {}

    def itemized(self, fd, q, data):
        """MO-A Part 2. (lines, lines of its worksheet)"""
        sa, people, r, extra = fd["sa"], fd["people"], data["itemized"], fd["s8959"] or {}
        T, W, rail = {"1": sa["17"]}, {}, q.get("railroad_tax") or {}
        if not isinstance(rail, dict) or set(rail) - set(people) or any(not isinstance(x, dict) or set(x) - {"tier_1", "tier_2", "medicare"} for x in rail.values()):
            raise InputError(f'{KEY}.railroad_tax is by person, from box 14 of a railroad W-2: {{"taxpayer": {{"tier_1": 3000, "tier_2": 2000, "medicare": 700}}}}.')
        medicare = sum((money(w.get("box6")) for w in fd["w2s"]), D(0))
        for (_, who, _), social, railroad in zip(SIDES, "23", "45"):
            paid = {k: money(n, f"{KEY}.railroad_tax.{k}") for k, n in rail.get(who, {}).items()}
            T[social] = min(r["social_security_tax"], dollars(sum((money(w.get("box4")) for w in fd["w2s"] if w["owner"] == who), D(0))))
            T[railroad] = min(r["social_security_tax"] - T[social], dollars(paid.get("tier_1", 0))) + min(r["tier_2_tax"], dollars(paid.get("tier_2", 0)))
            medicare += paid.get("medicare", 0)
        T["6"] = max(0, dollars(medicare) + extra.get("7", 0) - extra.get("22", 0))
        T["7"] = max(0, (fd["s2"] or {}).get("4", 0) - (fd["s1"] or {}).get("15", 0) + extra.get("13", 0))
        T["8"] = sum(T[k] for k in "1234567")
        state = 0 if sa["5a_sales"] else sa["5a"]
        earnings = 0 if sa["5a_sales"] else min(state, dollars(sum((money(row.get("local_tax")) for w in fd["w2s"] for row in w.get("state") or []), D(0))))
        if sa["5d"] > r["worksheet_over"] or fd["f1040"]["11a"] > r["worksheet_income_over"]:
            W = {"1": sa["5d"], "2": state, "3": earnings, "4": state - earnings, "6": sa["5e"]}
            share = dollars(D(W["4"]) * 100 / W["1"]) if W["1"] else 0
            W["5"], W["7"] = f"{share}%", percent(W["6"], share)
            T["9"] = T["10"] = 0
            T["11"] = W["7"]
        else:
            T["9"], T["10"], T["11"] = state, earnings, state - earnings
        T["12"] = T["8"] - T["11"]
        return T, W

    def standard(self, fd):
        """The federal standard deduction they're allowed, even if they itemized there."""
        fed, status = fd["data"], fd["status"]
        n = fed["standard_deduction"][status]
        if fd["claimed"]:
            n = min(n, fd["dependent_deduction_base"])
        cutoff = date.fromisoformat(fed["born_before_for_65"])
        return n + sum((p["_born"] < cutoff) + p["blind"] for p in fd["people"].values()) * fed["extra_standard_deduction"][status]

    def part_three(self, fd, data, agi, pensions, social):
        """(Sections A, B and C, the total)"""
        people, r, F = fd["people"], data["retirement"], fd["f1040"]
        C, A, B = {}, {}, {}
        for c, who, _ in SIDES[:len(people)]:
            old = self.age(people[who], data) >= r["social_security_age"]
            sick, rest = dollars(social["disability"][who]), dollars(social["disability"][who] + social["social_security"][who] + social["survivor"][who])
            C[f"1{c}"] = rest if old and rest > sick else 0
            C[f"2{c}"] = 0 if C[f"1{c}"] else sick
            C[f"3{c}"] = C[f"1{c}"] + C[f"2{c}"]
            A[f"1{c}"], B[f"6{c}"] = pensions["public"][who], pensions["private"][who]
            A[f"2{c}"] = min(A[f"1{c}"], r["public"])
            A[f"3{c}"] = C[f"3{c}"] if A[f"1{c}"] else 0
            A[f"4{c}"] = max(0, A[f"2{c}"] - A[f"3{c}"])
            B[f"7{c}"] = min(B[f"6{c}"], r["private"])
        C["4"] = C["3Y"] + C.get("3S", 0)
        A["5"] = A["4Y"] + A.get("4S", 0)
        taxed = F["6b"] - dollars(sum(social["railroad"].values()))         # railroad benefits are out of line 6 already
        B.update({"1": agi, "2": taxed, "3": agi - taxed, "4": by_status(r["private_income"], fd["status"]), "8": B["7Y"] + B.get("7S", 0)})
        B["5"] = max(0, B["3"] - B["4"])
        B["9"] = max(0, B["8"] - B["5"])
        return A if any(pensions["public"].values()) else {}, B if B["8"] else {}, C if C["4"] else {}, A["5"] + B["9"] + C["4"]

    def age(self, p, data):
        """At the end of the tax year. Missouri counts birthdays up to December 31."""
        return data["year"] - p["_born"].year

    def care(self, fd, q):
        """The worksheet for line 16."""
        sa, W = fd["sa"], {"A": self.amount(q, "long_term_care_premiums", "Premiums for a qualified long-term care policy that covers at least 12 months, paid with money that was taxed. Leave out life insurance and riders.")}
        if not W["A"]:
            return {}
        W["H"] = W["A"]
        if fd["itemized"] and sa.get("4"):
            W.update({"B": sa["4"], "C": sa["1"], "D": self.amount(q, "long_term_care_in_medical_expenses", "How much of itemized_deductions.medical_expenses is long-term care insurance?")})
            if W["D"] > W["C"]:
                raise InputError(f"{KEY}.long_term_care_in_medical_expenses is more than all the medical expenses.")
            W["E"] = W["C"] - W["D"]
            W["F"] = max(0, W["B"] - W["E"])
            W["G"] = W["H"] = max(0, W["A"] - W["F"])
        return W

    # ------------------------------------------------ credits

    def qualifies(self, ret, fd, disabled, data):
        """The letter of the box on Form MO-PTS, or "" if nobody qualifies."""
        p, people = data["property_tax"], fd["people"]
        if any(self.age(x, data) >= p["age"] for x in people.values()):
            return "B" if "military_service" in disabled.values() else "A"
        for letter in ("B", "C"):
            if letter in (DISABLED[x] for x in disabled.values()):
                return letter
        widow = any(x["owner"] == "taxpayer" and x["missouri_kind"] == "survivor" and money(x["box5"]) for x in ret["ssa_1099"])
        return "D" if len(people) == 1 and widow and self.age(people["taxpayer"], data) >= p["survivor_age"] else ""

    def property_tax(self, ret, fd, q, data, L, A, social, bonds, letter, notes):
        """(MO-PTS lines, MO-CRP lines, rentals)"""
        F, p, couple, none = fd["f1040"], data["property_tax"], len(fd["people"]) == 2, ({}, {}, [])
        if not letter:
            return none
        both_sides = lambda n: A[f"{n}Y"] + A.get(f"{n}S", 0)       # noqa: E731
        plans = ret["retirement_income"]
        P = {"1": max(0, L["6"]),
             "2": dollars(sum((money(x["box5"]) for x in ret["ssa_1099"]), D(0))) - F["6b"] + dollars(sum(social["railroad"].values())),
             "3": dollars(sum((money(x.get("amount")) for x in ret["tax_exempt_interest"]), D(0)) - bonds) + both_sides(8) + both_sides(10) + dollars(sum((money(x.get("charity_direct")) for x in plans), D(0))),
             "4": dollars(sum((money(x["box1"]) for x in plans if x["kind"] != "ira" and x.get("missouri_kind") == "railroad"), D(0))),
             "7": lost(F["11a"], max(0, -F["7a"]))}
        if sum(P.values()) - (p["couple_owner"] if couple else 0) > p["most_income_owner"]:
            return none
        x = q.get("property_tax_credit")
        if x is None:
            raise InputError(f"{KEY}.property_tax_credit is missing. Someone here is old enough or disabled, and their income may be low enough for Missouri to pay back up to ${p['tax']:,} of property tax or rent. Did they pay property tax or rent on the home they lived in? See references/states/mo.md. Use {{}} if they paid neither.")
        names = {"home", "rentals", "veterans_benefits", "public_assistance", "other_untaxed_income", "lived_apart_all_year"}
        if not isinstance(x, dict) or set(x) - names - {"document"}:
            raise InputError(f"{KEY}.property_tax_credit has these parts: {', '.join(sorted(names))}.")
        if not x:
            return none
        at = f"{KEY}.property_tax_credit"
        if couple and flag(x, "lived_apart_all_year", at):
            notes.append("Missouri: they lived at different addresses all year, so each one can ask for the property tax credit alone on Form MO-PTC (booklet page 17). It isn't on this return. Form MO-PTC is at dor.mo.gov/forms.")
            return none
        ask = {"veterans_benefits": "Payments from Veterans Affairs for them. Veterans who are 100% disabled from their service don't count them.",
               "public_assistance": "SSI, Temporary Assistance, child support and other public assistance, for them and their minor children. Food stamps and help with heating don't count.",
               "other_untaxed_income": "Other pensions, interest or Social Security that isn't in this file, such as a minor child's Social Security."}
        money_in = {k: self.amount(x, f"property_tax_credit.{k}", why) for k, why in ask.items()}
        P["3"] += money_in["other_untaxed_income"]
        P["5"] = 0 if "military_service" in self.disabled(q, fd).values() else money_in["veterans_benefits"]
        P["6"] = money_in["public_assistance"]
        P["8"] = sum(P[k] for k in "1234567")
        own, rentals = x.get("home"), x.get("rentals")
        if not isinstance(own, dict) or not isinstance(rentals, list):
            raise InputError(f'{at} needs home, like {{"tax": 900, "all_year": true, "needs_form_948": false}}, or {{}} if they rented, and rentals, a list, or [] if they owned.')
        all_year = bool(own) and flag(own, "all_year", f"{at}.home")
        P["9"] = (p["couple_owner"] if all_year else p["couple"]) if couple else 0
        P["10"] = max(0, P["8"] - P["9"])
        most = p["most_income_owner" if all_year else "most_income"]
        if P["10"] > most:
            if own or rentals:
                notes.append(f"Missouri: no property tax credit. Their household income for it is ${P['10']:,}, and the most is ${most:,}." + (f" The law says ${p['most_income_law']:,} for people who rent or didn't own all year, but the form stops at ${most:,}. They can ask the state at 573-751-3505." if not all_year and P["10"] <= p["most_income_law"] else ""))
            return none
        P["11"] = 0
        if own:
            flag(own, "needs_form_948", f"{at}.home")
            P["11"] = min(p["tax"], self.amount(own, "property_tax_credit.home.tax", "Property tax paid for the year on the home, without special assessments, late fees or interest, and without any part used for business."))
        R, kept, room = {}, [], percent(P["8"], p["low_income_rent_percent"])
        for i, y in enumerate(rentals, 1):
            name = f"{at}.rentals #{i}"
            kind, others = self.rental(y, name, p, ret["tax_year"])
            if not flag(y, "landlord_pays_property_tax", name):
                notes.append(f"Missouri: {name.split('.')[-1]} doesn't count for the property tax credit, because nobody pays property tax on that building.")
                continue
            kept.append(y)
            n, rent = len(kept), dollars(money(y["paid"], f"{name} paid"))
            if y["kind"] == "low_income" and rent > room:
                notes.append(f"Missouri: rent in low income housing only counts up to {p['low_income_rent_percent']}% of household income, so ${room:,} of the ${rent:,} is on Form MO-CRP.")
                rent = room
            if y["kind"] == "low_income":
                room -= rent
            share = p["sharing"][str(others)] if others else kind[1]
            R.update({f"6 {n}": rent, f"7 {n}": f"{share}%", f"8 {n}": percent(rent, share)})
            R[f"9 {n}"] = percent(R[f"8 {n}"], p["rent_percent"])
        P["12"] = min(p["rent"], sum(n for k, n in R.items() if k[0] == "9"))
        P["13"] = min(p["tax"], P["11"] + P["12"])
        P["14"] = chart(P["10"], P["13"], data)
        return (P, R, kept) if P["14"] else none

    def rental(self, y, name, p, year):
        """Checks one home they rented. Returns ((box, percentage), people sharing)."""
        need = ("street", "city", "state", "zip", "landlord", "from", "to", "paid", "kind")
        if not isinstance(y, dict) or any(y.get(k) in (None, "") for k in need):
            raise InputError(f"{name} needs {', '.join(need)}, landlord_pays_property_tax, landlord_is_family and others_sharing.")
        boss = y["landlord"]
        if not isinstance(boss, dict) or any(not boss.get(k) for k in ("name", "street", "city", "state", "zip", "phone")):
            raise InputError(f"{name}: landlord needs name, street, city, state, zip and phone. Missouri can turn down the claim without them.")
        if not year == day(y["from"], f"{name} from").year == day(y["to"], f"{name} to").year or y["to"] < y["from"]:
            raise InputError(f"{name}: from and to are the first and last day they rented it in {year}.")
        kinds = {k: v for k, v in p["kinds"].items() if k != "hotel_with_meals"}
        if y["kind"] not in kinds:
            raise InputError(f"{name}: kind has to be {', '.join(kinds)}. A house, duplex or mobile home is apartment.")
        kind = p["kinds"]["hotel_with_meals"] if y["kind"] == "hotel" and flag(y, "meals_included", name) else kinds[y["kind"]]
        others = y.get("others_sharing")
        if isinstance(others, bool) or not isinstance(others, int) or not 0 <= others <= len(p["sharing"]):
            raise InputError(f"{name}: others_sharing is how many other adults helped pay the rent, apart from a husband or wife. Enter 0 to {len(p['sharing'])}.")
        if others and y["kind"] not in ("apartment", "mobile_home_lot"):
            raise Unsupported(f"{name}: Form MO-CRP has no way to show a shared home of this kind.")
        if flag(y, "landlord_is_family", name) and not y.get("relationship"):
            raise InputError(f"{name}: relationship is missing. How is the landlord related to them?")
        return kind, others

    def disabled(self, q, fd):
        x = self.people_in(q, "disabled", fd["people"], 'Is either of them 100% disabled, which means unable to do any real work for at least 12 months? {"taxpayer": "other"}, or "military_service" if the VA rates them 100% disabled from their service.')
        if set(x.values()) - set(DISABLED):
            raise InputError(f"{KEY}.disabled: for each person, use military_service or other.")
        return x

    def working_family(self, fd, data, tax, used):
        """Form MO-WFTC. It can only lower tax."""
        F, r = fd["f1040"], data["working_family"]
        if not F["27a"] or F["2a"] + F["2b"] + F["3b"] + max(0, F["7a"]) > r["investment_limit"]:
            return {}
        W = {"5": F["27a"], "6": percent(F["27a"], r["percent"]), "7": tax, "8": used, "9": max(0, tax - used)}
        W["10"] = min(W["6"], W["9"])
        return W

    # ------------------------------------------------ the return

    def compute(self, ret, fd, q, data, notes):
        F, s1, s2, s3, people, status = fd["f1040"], fd["s1"] or {}, fd["s2"] or {}, fd["s3"] or {}, fd["people"], fd["status"]
        if status not in ("single", "hoh", "qss", "mfj"):
            raise Unsupported("Married couples who file two separate returns aren't supported.")
        couple = status == "mfj"
        if fd["claimed"] and status in ("hoh", "qss"):
            raise Unsupported("Someone else can claim this person, and they're a head of household or surviving spouse. Form MO-1040 has one box for each and the booklet doesn't say which to use.")
        self.stop_on(q, taxed_by_another_state="Another state or city outside Missouri taxed some of their income, so the return needs Form MO-CR. This skill doesn't do that yet.",
                     other_adjustments="They have something this skill's Missouri return doesn't handle yet. references/states/mo.md lists what that covers.",
                     other_credits="They have a credit from Form MO-TC, which this skill doesn't do yet. references/states/mo.md lists them.")
        if not (q.get("county") or ret["address"].get("county")):
            raise InputError(f"{KEY}.county is missing. Form MO-1040 asks for the county they live in. For the city of St. Louis, use St. Louis City.")
        self.w2s(fd)
        sides = SIDES[:len(people)]
        disabled, plans = self.disabled(q, fd), self.taxed_retirement(ret, F)
        pensions, social, military = self.pensions(plans, people), self.social(ret, fd), self.military(fd, q)
        taxed = Shares(people)
        for x in social.values():
            for who, n in x.items():
                taxed.add(who, n)
        x, gains = self.income(ret, fd, q, plans, taxed)
        A, H, B = self.part_one(ret, fd, q, data, x, gains, pensions, social, military, notes)

        # Income
        L, whole = {}, max(0, F["11a"])
        mine = x.rounded()
        if min(mine.values()) < 0:              # nobody starts below zero, and the other spouse gets the whole joint amount
            best = max(mine, key=mine.get)
            mine = {who: whole if who == best else 0 for who in mine}
        for c, who, _ in sides:
            L[f"1{c}"], L[f"2{c}"], L[f"4{c}"] = mine[who], A[f"7{c}"], A[f"19{c}"]
            L[f"3{c}"] = L[f"1{c}"] + L[f"2{c}"]
            L[f"5{c}"] = L[f"3{c}"] - L[f"4{c}"]
        L["6"] = sum(L[f"5{c}"] for c, *_ in sides)
        share = 100
        if couple and L["6"] > 0:
            share = 0 if L["5Y"] <= 0 else 100 if L["5S"] <= 0 else dollars(D(L["5Y"]) * 100 / L["6"])
        shares = {"Y": share, "S": 100 - share}

        # Deductions
        public, private_plans, benefits, L["8"] = self.part_three(fd, data, L["6"], pensions, social)
        L["9"] = max(0, F["22"] - F.get("27a", 0) - F.get("29", 0) - s2.get("3", 0) - s3.get("9", 0))
        L["10"] = s2.get("3", 0) + s2.get("8", 0) + s3.get("1", 0)
        L["11"] = L["9"] + L["10"]
        rate = up_to(data["federal_tax"]["percent"], L["6"], data["federal_tax"]["percent_above"])
        L["12"], L["13"] = f"{rate}%", min(percent(L["11"], rate), by_status(data["federal_tax"]["most"], status))
        T, W = self.itemized(fd, q, data)
        L["14"], could = self.standard(fd), T["12"]
        if fd["itemized"] and T["12"] > L["14"]:
            L["14"] = T["12"]
        else:
            T, W = {}, {}
        L["15"] = data["head_of_household"] if status in ("hoh", "qss") else 0
        G = self.care(fd, q)
        L["16"], L["17"] = G.get("H", 0), self.amount(q, "health_care_sharing", "What they paid to a health care sharing ministry, apart from anything deducted on the federal return.")
        L["18"], L["19"] = sum(military["active"].values()), sum(military["reserve"].values())
        L["25"] = L["8"] + sum(L[str(n)] for n in range(13, 20))
        L["26"] = max(0, L["6"] - L["25"])

        # Tax
        for c, *_ in sides:
            L[f"7{c}"], L[f"32{c}"] = f"{shares[c]}%", "100%"
            L[f"27{c}"] = L[f"29{c}"] = percent(L["26"], shares[c])
            L[f"30{c}"] = L[f"33{c}"] = L[f"35{c}"] = tax_on(L[f"29{c}"], data)
        L["36"] = sum(L[f"35{c}"] for c, *_ in sides)
        if not fd["itemized"] and could > L["14"]:
            other = max(0, L["6"] - L["25"] + L["14"] - could)
            saved, less = L["36"] - sum(tax_on(percent(other, shares[c]), data) for c, *_ in sides), F["12e"] - fd["sa"]["17"]
            if saved > 0:
                notes.append(f"Missouri: itemizing on both returns would lower Missouri tax by about ${saved:,}, but the federal deduction would be ${less:,} smaller. Missouri only lets them itemize if the federal return does, and it adds payroll tax to the deductions. "
                             "This skill always takes the bigger federal deduction. To compare, multiply the smaller federal deduction by their federal tax rate.")

        # Payments and credits
        L["37"] = dollars(sum(self.withheld(ret, fd).values()))
        L["38"] = self.estimated(ret) + self.last_years_credit(q, "It's line 50 of last year's Form MO-1040.")
        L["41"] = self.extension(q)
        letter = self.qualifies(ret, fd, disabled, data)
        bonds = sum((taxed for *_, taxed in self.other_bonds(ret, WHY_BONDS)), D(0))
        P, R, rentals = self.property_tax(ret, fd, q, data, L, A, social, bonds, letter, notes)
        L["43"] = P.get("14", 0)
        E = self.working_family(fd, data, L["36"], L["43"])
        L["44"] = E.get("10", 0)
        L["45"] = sum(L[k] for k in ("37", "38", "41", "43", "44"))
        L["49"] = L["53"] = max(0, L["45"] - L["36"])
        L["54"] = L["56"] = max(0, L["36"] - L["45"])

        self.explain(ret, fd, data, L, A, P, letter, people, notes)
        cover = [("Missouri adjusted gross income (line 6)", L["6"]), ("Missouri tax (line 36)", L["36"])]
        cover += [(name, n) for name, n in (("Tax withheld (line 37)", L["37"]), ("Estimated and extension payments (lines 38 and 41)", L["38"] + L["41"]), ("Property tax credit (line 43)", L["43"]), ("Working family credit (line 44)", L["44"])) if n]
        used = any(A[k] for k in A)
        V = {MAIN: L, ONE: A if used else {}, TWO: T, NET: W, PUBLIC: public, PLANS: private_plans, BENEFITS: benefits, ALL: {"Total": L["8"]}, PTS: P, CRP: R, WFTC: E if L["44"] else {}, HEALTH: H if any(H.get(f"17{c}") for c in "YS") else {}, CARE: G, BUSINESS: B}
        return {"refund": L["53"], "owed": L["56"], "cover": cover, "sheets": line_sheets(LABELS, V, ALWAYS), "V": V, "status": "claimed" if fd["claimed"] and status == "single" else status, "disabled": disabled, "qualifies": letter if P else "",
                "rentals": rentals, "railroad": any(pensions["railroad"].values()) or any(social["railroad"].values()), "combat": any(military["combat"].values())}

    def explain(self, ret, fd, data, L, A, P, letter, people, notes):
        if fd["f1040"]["7a"] > 0:
            notes.append(f"Missouri: all ${fd['f1040']['7a']:,} of capital gains comes off Missouri income. That's new for 2025 (MO-A, line 18).")
            if P:
                notes.append(f"Missouri: the property tax credit doesn't count those capital gains in household income, because neither Form MO-PTS nor the law (section 135.010) has a line that adds them back. If the state counts them, the credit will be smaller. They can ask at 573-751-3505.")
        rule, paid = data["underpayment"], L["37"] + L["38"]
        tax = L["36"] - L["43"] - L["44"]
        if tax - L["37"] >= rule["from"] and paid * 100 < tax * rule["paid_percent"]:
            notes.append(f"Missouri may add a penalty, because less than {rule['paid_percent']}% of the tax was paid during the year. Line 55 is left blank, and the state can bill them. Form MO-2210 shows how it's figured and who is excused.")
        notes.append(f"Missouri: Kansas City and St. Louis have their own {data['earnings_tax_percent']}% earnings tax for people who live or work there. This packet doesn't include a city return. People with a business, or an employer that didn't take the tax out, usually have to file one with the city.")
        notes.append(f"Missouri: if they bought more than ${data['use_tax_over']:,} of things without sales tax, they owe use tax. It isn't on this return. It goes on Form 4340, due the same day.")

    # ------------------------------------------------ the packet

    def heading(self, fd, private):
        """Names and Social Security numbers, the same on every form."""
        v = {}
        for who, k in (("taxpayer", ""), ("spouse", "sp_")):
            p = fd["people"].get(who)
            if p:
                v.update({f"{k}first": p["first"], f"{k}mi": (p.get("middle_initial") or "")[:1], f"{k}last": p["last"], f"{k}suffix": p.get("suffix"), **split_ssn(private.get(f"{who}_ssn") or "", f"{k}ssn")})
        return v

    def forms(self, ret, fd, st, private, folder):
        V, head = st["V"], self.heading(fd, private)
        plain = {k: n for k, n in head.items() if not k.endswith("suffix")}
        out = [(MAIN, self.fill(folder, st, "mo-1040", self.page_one(ret, fd, st, head))[:5])]
        parts = [ONE, TWO, NET, PUBLIC, PLANS, BENEFITS, ALL]
        if any(V[k] for k in parts[:-1]):
            v = dict(head, railroad=st["railroad"], combat=st["combat"])
            for form in parts:
                zeros = {ONE: ("7Y", "19Y"), TWO: ("9", "10", "11"), PLANS: ("5", "9"), PUBLIC: ("4Y",)}.get(form, ())
                v.update({f"{form}:{k}": n for k, n in lines(V[form], zeros).items()})
            v[f"{NET}:5"] = V[NET].get("5", "").rstrip("%")
            out.append(("MO-A", self.fill(folder, st, "mo-a", v)))
        if V[PTS]:
            v = {**plain, **lines(V[PTS], ("1", "8", "9", "10")), f"why {st['qualifies']}": True, "couple" if "spouse" in fd["people"] else "one": True}
            for who, k in (("taxpayer", ""), ("spouse", "sp_")):
                if who in fd["people"]:
                    b = fd["people"][who]["_born"]
                    v.update({f"{k}born_m": f"{b.month:02}", f"{k}born_d": f"{b.day:02}", f"{k}born_y": str(b.year)})
            out.append((PTS, self.fill(folder, st, "mo-pts", v)))
        for i, y in enumerate(st["rentals"], 1):
            out.append((CRP, self.rent_form(folder, st, fd, head, i, y)))
        if V[WFTC]:
            kids = fd["eic"]["children"][:st["data"]["working_family"]["children"]]
            v = {**plain, **lines(V[WFTC], ("9",)), "q1": True, "q2": True, "q3": True}
            for i, c in enumerate(kids, 1):
                v.update({f"kid{i}": full_name(c), f"kid_ssn{i}": ssn(child_ssn(c, ret, fd, private)), f"kid_born{i}": date.fromisoformat(c["birth_date"]).strftime("%m/%d/%Y")})
            out.append((WFTC, self.fill(folder, st, "mo-wftc", v)[:1]))
        out.append((FEDERAL_COPY, None))
        return out

    def page_one(self, ret, fd, st, head):
        L, people, a, data = st["V"][MAIN], fd["people"], ret["address"], st["data"]
        v = {**head, "street": " ".join(str(t) for t in (a["street"], a.get("apt") and f"Apt {a['apt']}") if t), "city": a["city"], "state": a["state"], "zip": str(a["zip"])[:5], "county": ret[KEY].get("county") or a.get("county"),
             "email": people["taxpayer"].get("email"), "phone": people["taxpayer"].get("phone"), "federal": True, "extension": ret[KEY].get("federal_extension") is True or bool(L["41"]), st["status"]: True}
        for c, who, _ in SIDES[:len(people)]:
            older = people[who]["_born"] < date.fromisoformat(fd["data"]["born_before_for_65"])        # the same people as on the federal return
            v.update({f"65{c}": older, f"62{c}": not older and self.age(people[who], data) >= data["retirement"]["social_security_age"], f"blind{c}": people[who]["blind"], f"disabled{c}": who in st["disabled"]})
        zeros = [f"{n}{c}" for n in (1, 3, 5, 27, 29, 30, 33, 35) for c in "YS"[:len(people)]] + ["6", "13", "26", "36", "45"]
        v.update(lines({k: n.rstrip("%") if isinstance(n, str) else n for k, n in L.items() if k in MAPS["mo-1040"]}, zeros))
        return v

    def rent_form(self, folder, st, fd, head, i, y):
        R, boss, p = st["V"][CRP], y["landlord"], st["data"]["property_tax"]
        first, last = day(y["from"], "from"), day(y["to"], "to")
        v = {k: n for k, n in head.items() if "ssn" in k}
        v.update({"name": " and ".join(full_name(x) for x in fd["people"].values()), "related": y["landlord_is_family"], "explain": y.get("relationship") if y["landlord_is_family"] else "", "street": y["street"], "apt": y.get("apt"), "city": y["city"], "state": y["state"], "zip": str(y["zip"])[:5],
                  **{f"l_{k}": boss.get(k) for k in ("name", "street", "apt", "city", "state")}, "l_zip": str(boss["zip"])[:5], "l_phone": "".join(c for c in str(boss["phone"]) if c.isdigit())[-10:],
                  "from_m": f"{first.month:02}", "from_d": f"{first.day:02}", "to_m": f"{last.month:02}", "to_d": f"{last.day:02}", "7": R[f"7 {i}"].rstrip("%"), **{n: R[f"{n} {i}"] for n in "689"}})
        v[f"sharing {y['others_sharing']}" if y["others_sharing"] else f"box {p['kinds'][y['kind']][0]}"] = True
        if y["others_sharing"]:
            v["box G"] = True
        return self.fill(folder, st, "mo-crp", v)[:1]

    def filing(self, ret, fd, st, private):
        V, data, L, q = st["V"], st["data"], st["V"][MAIN], ret[KEY]
        where = "The blank form is at dor.mo.gov/forms."
        attach = []
        if fd["w2s"] or ret["retirement_income"] or ret["ssa_1099"] or ret["unemployment"]:
            attach.append("Add copies of every W-2, 1099 and SSA-1099.")
        if V[HEALTH]:
            attach.append(("Fill in Form 5695", f"with the numbers under \"Form 5695\" in the line-by-line file. Add it, with proof of the premiums. {where}"))
        if any(V[ONE].get(f"8{c}") for c in "YS"):
            attach.append("Add a list of the US government bonds, bills or funds behind MO-A line 8, by name. \"Interest on US obligations\" isn't enough for Missouri.")
        if any(V[ONE].get(f"{n}{c}") for n in (12, 15) for c in "YS"):
            attach.append("Add a statement from the 529 or ABLE plan that shows who put the money in, when, and how much.")
        if V[CARE]:
            attach.append("Keep proof of the long-term care premiums with your records.")
        if L["18"] or L["19"]:
            attach.append("Add the Leave and Earnings Statements for the military pay on lines 18 and 19.")
        if V[PTS]:
            home = q["property_tax_credit"].get("home") or {}
            if home:
                attach.append("Add a copy of the paid property tax receipt for your home.")
                if home["needs_form_948"]:
                    attach.append(("Add Form 948", f"filled in by the county assessor, for more than five acres or a mobile home. {where}"))
            if st["rentals"]:
                attach.append(("Add Form 5674", f"for each rental, filled in by the landlord. {where}"))
                if sum(n for k, n in V[CRP].items() if k[0] == "6") > V[PTS]["8"]:
                    attach.append("Your rent is more than your household income. Add a page that says how you paid the rest, or Missouri will turn down the credit.")
            proof = {"A": "", "B": "Add the letter from Veterans Affairs that says you're 100% disabled from your service.", "C": "Add a letter from Social Security, or the SSA-1099, that shows the disability.", "D": ""}[st["qualifies"]]
            if proof:
                attach.append(proof)
            if V[PTS]["5"] or V[PTS]["6"]:
                attach.append("Add the letters that show the veterans benefits, SSI or other assistance on MO-PTS lines 5 and 6.")
        if q.get("federal_extension") is True or L["41"]:
            attach.append("Add a copy of federal Form 4868.")
        return {"attach": attach, "sign": "Form MO-1040, page 5", "print": "Print in black ink.", "stack": "Don't staple anything.",
                "ssn_where": "They go at the top of Form MO-1040 and of each Missouri form." + (" The children's go on Form MO-WFTC, line 4." if V[WFTC] and fd["eic"]["children"] else ""),
                "pay": "The easiest way is dor.mo.gov. To pay by check, make it out to \"Missouri Department of Revenue\" and put it in with the return.",
                "address": data["mail"]["property_tax_credit" if V[PTS] else "owed" if L["56"] else "refund"]}
