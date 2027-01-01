"""West Virginia, full-year residents: Form IT-140 with Schedule M, the credit recap, the property tax credits and use tax.

The state locks its blank forms, so the packet lists what to write on each line. West Virginia starts from federal adjusted gross income and has no standard deduction.
The booklet and Form IT-140 name some Schedule M lines by last year's numbers. The numbers here are the ones printed on this year's Schedule M."""
from datetime import date
from decimal import Decimal as D

from common import InputError, Unsupported, by_status, dollars, flag, money
from states.base import State, line_sheets, percent

KEY = "west_virginia"
PHONE = "1-800-982-8297"
MAIN, M_FORM, RECAP, HEPTC, FTC, UT, DV, SB, SB2, CCGP, LOW = ("Form IT-140", "Schedule M", "Tax Credit Recap Schedule", "Schedule HEPTC-1", "Schedule FTC-1", "Schedule UT", "Form DV-1", "Form SB-1", "Form SB-1 for the other tax year", "Form CCGP-1", "Low-income exclusion worksheet")
KINDS = {"federal_law_enforcement": "30", "police_or_fire": "31", "military": "32", "teachers_or_public": "33a", "federal": "33b", "railroad": "40", "other": None}
STATUS = {"single": "1, Single", "hoh": "2, Head of Household", "mfj": "3, Married, Filing Joint", "qss": "5, Widow(er) with dependent child"}
OWNERS = ("taxpayer", "spouse", "joint")
NEIGHBORS = {"KY": "Kentucky", "MD": "Maryland", "OH": "Ohio", "PA": "Pennsylvania", "VA": "Virginia"}
HALVES = {"last_year_second_half": "second half of last year", "first_half": "first half", "second_half": "second half"}

COLUMNS = {"29": "Interest and dividends from US government bonds", "30": "Federal law enforcement pension", "31": "West Virginia police, deputy sheriff or firefighter pension", "32": "Military retirement", "33a": "Small box 33(a): West Virginia Teachers' or Public Employees' pension",
           "33b": "Small box 33(b): federal pension", "33": "Lines 33(a) and 33(b), up to the most allowed", "34a": "Small box 34(a): total Social Security benefits", "34b": "Small box 34(b): the part the federal return doesn't tax", "34c": "Small box 34(c): the part the federal return taxes",
           "34": "Social Security subtraction", "36": "Active duty military pay", "37": "Active military separation", "38": "State and local income tax refunds on the federal return", "39": "Deposits to West Virginia's 529 or prepaid tuition plan", "40": "Railroad Retirement Board income",
           "41": "Long-term care insurance", "43": "Deposits to a West Virginia ABLE plan", "44": "Jumpstart savings deposits", "47c": "Line 47, box (c): income not in lines 35 to 46, up to the most allowed", "47d": "Line 47, box (d): lines 29 through 34", "47": "Senior citizen or disability deduction",
           "48": "Surviving spouse deduction", "49": "Lines 29 through 48"}
SIDES = {"A": "taxpayer", "B": "spouse"}
SMALL_BUSINESS = {"5": "Total assessed value", "5 divided": "Line 5, divided as the box beside it says", "6": "Total paid on time", "7": "Amount eligible for the motor vehicle credit", "8": "Line 6 minus line 7", "9": "Total credit"}
LABELS = {
    MAIN: {"a": "Exemption box (a), yourself", "b": "Exemption box (b), spouse", "c": "Exemption box (c), dependents", "d": "Exemption box (d), surviving spouse", "e": "Exemption box (e), total. Also the blank on line 6",
           "1": "Federal adjusted gross income", "2": "Additions to income, from Schedule M line 59", "3": "Subtractions from income, from Schedule M line 50", "4": "West Virginia adjusted gross income", "5": "Low-income earned income exclusion", "6": "Exemptions", "7": "West Virginia taxable income",
           "8": "Income tax", "9": "Credits from the Tax Credit Recap Schedule", "10": "Total income tax due", "13": "Use tax", "14": "Total amount due", "15": "West Virginia income tax withheld", "16": "Estimated payments, extension payment and last year's overpayment", "17": "Non-family adoption credit",
           "18": "Senior citizen tax credit", "19": "Homestead excess property tax credit", "21A": "Line 21, box A: motor vehicle property tax", "21B": "Line 21, box B: disabled veteran real property tax", "21C": "Line 21, box C: small business property tax", "21": "Property tax adjustment credits",
           "23": "Payments and refundable credits", "24": "Balance due", "25": "Total overpayment", "28": "Refund"},
    M_FORM: {**{f"{k} {side}": f"{label} (column {side})" for k, label in COLUMNS.items() for side in SIDES if (k, side) != ("48", "B")}, "50": "Total subtractions", "52": "Interest from other states' bonds", "59": "Total additions"},
    RECAP: {"2": "Family Tax Credit", "11": "Conceal Carry Gun Permit Credit", "18": "Child and Dependent Care Expenses Credit", "24": "Volunteer Firefighter Tax Credit", "27": "Total nonrefundable credits"},
    HEPTC: {"1": "Property tax paid on their home", "2": "Senior citizen tax credit", "3": "Line 1 minus line 2", "4": "Federal adjusted gross income", "4a": "Additions from Schedule M", "4b": "Federal tax-exempt interest", "4c": "Workers' compensation", "4d": "Social Security and SSI that aren't in line 4",
            "4e": "Income of others in the home", "5": "Lines 4a through 4e", "6": "Total gross income", "7": "Line 6 times the form's percentage", "9": "Homestead excess property tax credit"},
    FTC: {"1": "Federal adjusted gross income", "2": "Additions, from Form IT-140 line 2", "3": "Tax-exempt interest that isn't on line 2", "4": "Modified federal adjusted gross income", "5": "Exemption boxes (a), (b) and (c)", "6": "Family Tax Credit percentage", "7": "Income tax, from Form IT-140 line 8", "8": "Family Tax Credit"},
    UT: {"1": "Purchases subject to West Virginia use tax", "3": "State use tax", **{f"{n}{c}": label for n in (4, 5, 6, 7) for c, label in (("b", "Purchases subject to the city's use tax"), ("d", "City tax due"))}, "8": "Total city use tax", "9": "State use tax", "10": "City use tax", "11": "Total use tax due"},
    DV: {**{v: f"Property tax paid: {v}" for v in HALVES.values()}, "total": "Total tax paid"},
    SB: SMALL_BUSINESS, SB2: SMALL_BUSINESS,
    CCGP: {**{f"{n} {side}": f"{label} (column {side})" for n, label in (("5", "Training cost"), ("6", "Total cost"), ("8", "Credit allowed")) for side in SIDES}, "9": "Total credit", "10": "Income tax left after other credits", "11": "Total allowable credit"},
    LOW: {"A": "Federal adjusted gross income", "B": "Earned income", "C": "Maximum exclusion", "D": "The smallest of lines A, B and C"},
}
ALWAYS = {MAIN: ("1", "4", "7", "8", "10", "14", "23")}        # written even when they're zero


def income_tax(taxable, data):
    """The tax table under $100,000, which taxes the middle of each row, and the rate schedule from there."""
    t, x = data["tax"], D(taxable)
    if taxable < t["table"]["below"]:
        start, width, _ = next(r for r in t["table"]["rows"] if taxable < r[2])
        if not start:
            return 0                # the table starts at 25
        x = start + (taxable - start) // width * width + D(width) / 2
    over, base, rate = [b for b in t["brackets"] if x >= b[0]][-1]
    return dollars(D(base) + (x - over) * D(rate) / 100)


def family_percent(income, size, data):
    """Family Tax Credit Table 1: "greater than" and "equal to or less than"."""
    r = data["family_credit"]
    over = income - r["full_up_to"][min(size, len(r["full_up_to"])) - 1]
    return 100 if over <= 0 else max(0, 100 - r["step_percent"] * -(-over // r["step"]))


class Split:
    """Exact amounts by person. Something a couple owns together is half each."""

    def __init__(self):
        self.you = self.spouse = D(0)

    def add(self, who, amount, name=""):
        amount = D(amount)
        if amount and who not in OWNERS:
            raise InputError(f"{name}: owner is missing. West Virginia wants each spouse's income in their own column. Use taxpayer, spouse, or joint if they own it together.")
        self.you += {"taxpayer": amount, "joint": amount / 2}.get(who, 0)
        self.spouse += {"spouse": amount, "joint": amount / 2}.get(who, 0)

    def columns(self):
        """Dollars that add up to the rounded total."""
        theirs = dollars(self.spouse)
        return {"taxpayer": dollars(self.you + self.spouse) - theirs, "spouse": theirs}


def a_day(x, name):
    try:
        return date.fromisoformat(x)
    except (TypeError, ValueError):
        raise InputError(f"{name} must be a date like 2024-03-05.") from None


class WestVirginia(State):
    CODE, NAME, KEY, AGENCY = "WV", "West Virginia", KEY, "West Virginia Tax Division"
    SAME_TAX = tuple(NEIGHBORS)
    PRINTS = False
    BY_HAND = True
    WHY_NO_FORMS = "the state locks its forms so that programs can't fill them, and none of them has boxes to type in"
    WANTS_EMPLOYER_IDS = False
    OPTIONAL = ("extension_payment", "federal_extension", "us_government_dividends_spouse", "loss_carryover_owner", "student_loan_owner")

    # ------------------------------------------------ whose income is whose

    def owner(self, q, key, why):
        if q.get(key) not in OWNERS:
            raise InputError(f"{KEY}.{key} is missing. {why} Use taxpayer, spouse or joint.")
        return q[key]

    def incomes(self, ret, fd, q):
        """({person: their part of federal AGI}, {person: the same without losses and deductions})"""
        F, s1, people = fd["f1040"], fd["s1"] or {}, fd["people"]
        if len(people) == 1:
            below = sum(max(0, -n) for n in (F["7a"], s1.get("3", 0))) + s1.get("26", 0)
            return {"taxpayer": F["11a"]}, {"taxpayer": F["11a"] + below}
        from engine import sale_row
        x, up, benefits = Split(), Split(), F["1e"]

        def add(who, amount, name=""):
            x.add(who, amount, name)
            up.add(who, max(D(0), D(amount)), name)
        for w in fd["w2s"]:
            add(w["owner"], money(w["box1"]))
            if benefits and money(w.get("box10")):
                add(w["owner"], benefits)
                benefits = 0
        for section, key in (("interest", "amount"), ("dividends", "ordinary"), ("digital_income", "amount")):
            for i, r in enumerate(ret[section], 1):
                add(r.get("owner"), money(r.get(key)), f"{section} #{i}")
        gains, left = Split(), sum(dollars(money(ret["capital_loss_carryover"][k])) for k in ("short", "long"))
        for i, r in enumerate(ret["dividends"], 1):
            gains.add(r.get("owner"), dollars(money(r.get("capital_gain_distributions"))), f"dividends #{i}")
        for i, s in enumerate(ret["sales"], 1):
            _, row, proceeds, cost = sale_row(s, i, ret["tax_year"])
            gains.add(s.get("owner"), row["h"] if row else proceeds - cost, f"sales #{i}")
        if left:
            gains.add(self.owner(q, "loss_carryover_owner", "Whose stock losses were left over from last year?"), -left)
        own, allowed = {"taxpayer": gains.you, "spouse": gains.spouse}, F["7a"]
        if sum(own.values()) < allowed:             # the yearly limit on losses belongs to whoever had them
            losses, room = -sum(v for v in own.values() if v < 0), allowed - sum(v for v in own.values() if v > 0)
            own = {who: room * -v / losses if v < 0 else v for who, v in own.items()}
        for who, amount in [*own.items(), *((c["owner"], c["31"]) for c in fd["sc"]), *((who, -se["13"]) for who, se in fd["se"].items()), *((r["owner"], taxed) for r, _, taxed in self.taxed_retirement(ret, F)),
                            *((who, h.get("16", 0)) for who, h in fd["hsa"].items()), *((who, -h["13"]) for who, h in fd["hsa"].items()), *((r["owner"], money(r["amount"]) - money(r.get("repaid"))) for r in ret["unemployment"]), ("joint", s1.get("1", 0))]:
            add(who, amount)
        asked = ret["adjustments"]
        for who, paid in (asked.get("educator_expenses") or {}).items():
            x.add(who, -min(money(paid), D(fd["data"]["educator_limit"])))
        if s1.get("20"):
            for who, p in asked["ira"].items():
                x.add(who, -money(p.get("traditional")))
        if s1.get("21"):
            x.add(self.owner(q, "student_loan_owner", "Who paid the student loan interest?"), -s1["21"])
        for r in ret["ssa_1099"] if F["6b"] else ():
            add(r["owner"], F["6b"] * money(r["box5"]) / sum(money(b["box5"]) for b in ret["ssa_1099"]))
        if abs(x.you + x.spouse - F["11a"]) > 10:
            raise Unsupported("Each spouse's income doesn't add up to the federal return, so West Virginia's senior or disability deduction can't be worked out.")
        theirs = dollars(x.spouse)
        return {"taxpayer": F["11a"] - theirs, "spouse": theirs}, up.columns()

    # ------------------------------------------------ Schedule M

    def us_interest(self, ret, fd, q):
        out, people = Split(), fd["people"]
        only = "taxpayer" if len(people) == 1 else None
        for i, x in enumerate(ret["interest"], 1):
            out.add(only or x.get("owner"), money(x.get("us_treasury")), f"interest #{i}")
        funds = self.government_interest(fd, q) - dollars(out.you + out.spouse)
        if funds and only:
            out.add(only, funds)
        elif funds:
            owners = {x.get("owner") for x in ret["dividends"]}
            if len(owners) == 1:
                out.add(owners.pop(), funds, "dividends")
            else:
                theirs = self.amount(q, "us_government_dividends_spouse", "The spouses own different funds. How much of us_government_dividends is the spouse's? Count half of a fund they own together.")
                if theirs > funds:
                    raise InputError(f"{KEY}.us_government_dividends_spouse is more than us_government_dividends.")
                out.add("spouse", theirs)
                out.add("taxpayer", funds - theirs)
        return out.columns()

    def late_spouse(self, ret, fd, q, data):
        """(1 for the extra exemption or 0, whether line 48 applies)"""
        if fd["status"] == "mfj":
            return 0, False
        x, name, year = q.get("late_spouse"), f"{KEY}.late_spouse", ret["tax_year"]
        if not isinstance(x, dict):
            raise InputError(f"{name} is missing. If their husband or wife died in the last two years and they haven't remarried, it's {{\"died\": \"2024-03-05\", \"was_65_or_disabled\": true}}. Otherwise use {{}}.")
        if not x:
            if fd["status"] == "qss":
                raise InputError(f"{name} is empty, but the filing status is qualifying surviving spouse. Enter the date their spouse died.")
            return 0, False
        died = a_day(x.get("died"), f"{name}.died")
        if fd["status"] == "qss" and died.year != ret["spouse_death_year"]:
            raise InputError(f"{name}.died isn't in the same year as spouse_death_year.")
        if died.year >= year:
            raise Unsupported(f"Their spouse died in {died.year}. A return for the year someone died isn't covered yet.")
        extra = int(died.year >= year - data["surviving_spouse_years"])
        return extra, died.year == year - 1 and flag(x, "was_65_or_disabled", name)

    def disabled(self, fd, q, year):
        """{person: the year their disability began}"""
        rows = self.people_in(q, "certified_disabled", fd["people"], "It's for anyone a doctor certified as permanently and totally disabled: the year it began, like {\"spouse\": \"2019\"}.")
        for who, began in rows.items():
            if not (isinstance(began, str) and began.isdigit() and len(began) == 4 and int(began) <= year):
                raise InputError(f"{KEY}.certified_disabled.{who} must be the year it began, in quotes, like \"2019\", and not after {year}.")
        return rows

    def benefits(self, ret, fd, data):
        """({person: line 34 boxes}, {person: Tier I railroad benefits the federal return taxes})"""
        F, boxes, tier = fd["f1040"], {}, {}
        whole = sum((money(x["box5"]) for x in ret["ssa_1099"]), D(0))
        if not F["6b"]:
            return boxes, tier
        share = D(100) if F["11a"] <= by_status(data["social_security"]["all_up_to"], fd["status"]) else D(data["social_security"]["percent_over"])
        for who in fd["people"]:
            got = {True: D(0), False: D(0)}
            for i, x in enumerate(ret["ssa_1099"], 1):
                railroad = x.get("west_virginia_railroad")
                if not isinstance(railroad, bool):
                    raise InputError(f"ssa_1099 #{i}: west_virginia_railroad is missing. True for a blue RRB-1099 from the Railroad Retirement Board, and false for an SSA-1099.")
                if x["owner"] == who:
                    got[railroad] += money(x["box5"])
            taxed = dollars(F["6b"] * got[False] / whole)
            tier[who] = dollars(F["6b"] * got[True] / whole)
            boxes[who] = {"34a": dollars(got[False]), "34b": dollars(got[False]) - taxed, "34c": taxed, "34": percent(taxed, share)}
        return boxes, tier

    def schedule_m(self, ret, fd, q, data, notes):
        """{line and column: dollars}"""
        people, year = fd["people"], ret["tax_year"]
        C = {who: dict.fromkeys(COLUMNS, 0) for who in people}
        for who, x in self.us_interest(ret, fd, q).items():
            if who in C:
                C[who]["29"] = x
        for x, name, taxed in self.taxed_retirement(ret, fd["f1040"]):
            if x["kind"] != "pension":
                continue
            if x.get("west_virginia_kind") not in KINDS:
                raise InputError(f"{name}: west_virginia_kind must be one of {', '.join(KINDS)}. references/states/wv.md says which.")
            line = KINDS[x["west_virginia_kind"]]
            if line:
                C[x["owner"]][line] += taxed
        boxes, tier = self.benefits(ret, fd, data)
        for who, L in C.items():
            most = data["retirement_limit"]
            L["33a"], L["33b"] = min(L["33a"], most), min(L["33b"], most)
            L["33"] = min(L["33a"] + L["33b"], most)
            L.update(boxes.get(who, {}))
            L["40"] += tier.get(who, 0)
        for key, line, why, limit in (("called_up_pay", "36", "Pay for being called to active duty from the National Guard or Reserve, if it's in box 1 of a W-2.", None), ("separation_pay", "37", "Active duty pay in the year they left the military, if it's in box 1 of a W-2.", None),
                                      ("college_savings", "39", "What each person put in West Virginia's SMART529 or prepaid tuition plan this year.", None), ("long_term_care_premiums", "41", "What each person paid for long-term care insurance, if the federal return didn't already take it off their income.", None),
                                      ("able_savings", "43", "What each person put in a West Virginia ABLE plan this year.", None), ("jumpstart_savings", "44", "What each person put in West Virginia's Jumpstart Savings Program this year.", data["jumpstart_limit"])):
            for who, x in self.by_person(q, key, people, why, limit).items():
                C[who][line] = x
        refund = Split()
        refund.add("joint" if len(people) == 2 else "taxpayer", (fd["s1"] or {}).get("1", 0))
        for who, L in C.items():
            L["38"] = refund.columns()[who]
            if L["36"] + L["37"] > dollars(self.wages(fd, who)) + 1:            # each one is rounded
                raise InputError(f"{KEY}: called_up_pay and separation_pay come to more than all the wages of the {who}.")
        self.seniors(ret, fd, q, C, data, notes)
        first = C["taxpayer"]
        extra, late = self.late_spouse(ret, fd, q, data)
        if late:
            first["48"] = max(0, data["senior_deduction"] - first["47d"] - first["47"])
        S = {}
        for side, who in SIDES.items():
            S.update({f"{line} {side}": x for line, x in C.get(who, {}).items()})
            if who in C:
                S[f"49 {side}"] = sum(C[who][k] for k in ("29", "30", "31", "32", "33", "34", "36", "37", "38", "39", "40", "41", "43", "44", "47", "48"))
                if not C[who]["47"]:
                    S[f"47c {side}"] = S[f"47d {side}"] = 0
        S["50"] = S["49 A"] + S.get("49 B", 0)
        S["52"] = S["59"] = dollars(sum((x for *_, x in self.other_bonds(ret, "It's the part from West Virginia and its cities, counties and schools, or from Puerto Rico, Guam or the US Virgin Islands.")), D(0)))
        put_in = sum(L[k] for L in C.values() for k in ("39", "43", "44"))
        if put_in > max(0, fd["f1040"]["11b"]):
            notes.append(f"West Virginia: their 529, ABLE or Jumpstart deposits are more than their income. The state lets some of what's left over count in later years. Keep the yearly statement and ask at {PHONE}.")
        return S, extra

    def seniors(self, ret, fd, q, C, data, notes):
        """Line 47, for each person who's 65 or disabled."""
        disabled, by = self.disabled(fd, q, ret["tax_year"]), date.fromisoformat(data["born_by_for_65"])
        mine = [who for who, p in fd["people"].items() if p["_born"] <= by or who in disabled]
        if any(by < p["_born"] < date.fromisoformat(fd["data"]["born_before_for_65"]) and who not in disabled for who, p in fd["people"].items()):
            notes.append(f"West Virginia: someone was born on January 1, so the IRS counts them as 65 for {data['year']}. The state doesn't say if it does too. This return leaves out the ${data['senior_deduction']:,} senior deduction for them. Ask the state at {PHONE}.")
        for L in C.values():
            L["47d"] = sum(L[k] for k in ("29", "30", "31", "32", "33", "34"))
        if not mine:
            return
        most, (net, gross) = data["senior_deduction"], self.incomes(ret, fd, q)
        for who in mine:
            L = C[who]
            off = sum(L[k] for k in ("36", "37", "38", "40"))
            L["47c"] = max(0, min(most, net[who] - off))
            L["47"] = max(0, L["47c"] - L["47d"])
            if L["47"] < max(0, min(most, gross[who] - off) - L["47d"]):
                notes.append(f"West Virginia: losses or deductions on the federal return made the senior or disability deduction smaller. That's how the law reads. Schedule M says \"all income\", so they may be able to claim more. Ask the state at {PHONE}.")

    # ------------------------------------------------ credits

    def family_credit(self, fd, L, data):
        size = L["a"] + L["b"] + L["c"]
        if not size:
            return {}
        X = {"1": L["1"], "2": L["2"], "3": max(0, fd["f1040"]["2a"] - L["2"]), "5": size, "7": L["8"]}
        X["4"] = X["1"] + X["2"] + X["3"]
        X["6"] = family_percent(X["4"], size, data)
        X["8"] = percent(X["7"], X["6"])
        return X if X["8"] else {}

    def recap(self, fd, q, L, data):
        """(Form FTC-1, Tax Credit Recap, Form CCGP-1). None of these can be more than the tax."""
        people, tax, G = fd["people"], L["8"], {}
        X, R = self.family_credit(fd, L, data), {}
        R["2"] = X.get("8", 0)
        R["18"] = percent((fd["s3"] or {}).get("2", 0), data["child_care_percent"])
        who = self.people_in(q, "volunteer_firefighters", people, "Active members of a West Virginia volunteer fire department for all of the year, whose chief will sign Form VFTC-1. Use {\"taxpayer\": true}, or {} if nobody is.")
        R["24"] = min(tax, data["firefighter_credit"] * sum(flag(who, p, f"{KEY}.volunteer_firefighters") for p in who))
        paid = self.by_person(q, "permit_training", people, "What each person paid for the class for their first West Virginia concealed carry permit, if they got the permit.")
        for side, p in SIDES.items():
            if paid.get(p):
                G[f"5 {side}"] = G[f"6 {side}"] = paid[p]
                G[f"8 {side}"] = min(paid[p], data["permit_credit"])
        if G:
            G["9"], G["10"] = G.get("8 A", 0) + G.get("8 B", 0), max(0, tax - R["2"] - R["18"] - R["24"])
            R["11"] = G["11"] = min(G["9"], G["10"])
        R["27"] = sum(R.values())
        return X, R, G

    def adoption(self, q, data):
        rows, total = q.get("adoption_credit"), 0
        if not isinstance(rows, list) or not all(isinstance(x, dict) for x in rows):
            raise InputError(f"{KEY}.adoption_credit is missing. It's for a child under 18 they adopted who isn't a stepchild: [{{\"child\": \"Ana\", \"amount\": {data['adoption_credit']}}}]. Use [] if none.")
        for i, x in enumerate(rows, 1):
            n = self.amount(x, "adoption_credit.amount", "It's the part of the credit they take this year.")
            if n > data["adoption_credit"]:
                raise InputError(f"{KEY}.adoption_credit #{i}: the most for one child is ${data['adoption_credit']:,}.")
            total += n
        return total

    def small_business(self, fd, q, data, notes):
        """[Form SB-1], one for each property tax year. It's empty when there's no credit."""
        if not fd["sc"]:
            return []
        rows, r, out = q.get("small_business"), data["small_business"], []
        if not isinstance(rows, list) or not all(isinstance(x, dict) for x in rows):
            raise InputError(f"{KEY}.small_business is missing. They have a business, and the state pays back half of the personal property tax on what it owns. references/states/wv.md says what to ask. Use [] if it paid none.")
        if len(rows) > 2:
            raise InputError(f"{KEY}.small_business has one entry for each property tax year, so at most two.")
        for x in rows:
            B = {line: self.amount(x, f"small_business.{key}", why) for line, key, why in (("5", "assessed_value", "It's the assessed value on all the business's personal property tax tickets for that year."), ("6", "paid_on_time", "It's what they paid on those tickets by the due dates."),
                                                                                       ("7", "vehicle_credit", "It's the part of that payment that counts for the motor vehicle credit."))}
            B["5 divided"] = dollars(D(B["5"]) / D(r["assessed_share"]))
            if B["5 divided"] > r["most_value"]:
                notes.append("West Virginia: the business's property is worth too much for the small business property tax credit, so that year is left out.")
                out.append({})
                continue
            B["8"] = max(0, B["6"] - B["7"])
            B["9"] = percent(B["8"], r["percent"])
            out.append(B if B["9"] else {})
        return out

    def home(self, fd, q, L, data, notes):
        """(senior credit, HEPTC-1, DV-1). A veteran's credit takes the place of the other two."""
        x, F, at = q.get("home"), fd["f1040"], f"{KEY}.home"
        if x is False:
            return 0, {}, {}
        if not isinstance(x, dict):
            raise InputError(f"{at} is missing. West Virginia pays back some of the property tax on their own home. references/states/wv.md says what to ask. Use false if they don't own the home they live in.")
        people = x.get("people")
        if isinstance(people, bool) or not isinstance(people, int) or people < len(fd["people"]):
            raise InputError(f"{at}.people must be the number of people who live in the home, with them.")
        V, vet = {}, x.get("disabled_veteran")
        if isinstance(vet, dict):
            V = {name: self.amount(vet, f"home.disabled_veteran.{key}", "It's the property tax they paid on time for that half.") for key, name in HALVES.items()}
            V["total"] = sum(V.values())
        elif vet is not False:
            raise InputError(f"{at}.disabled_veteran is missing. It's for a veteran the VA rates at least 90% disabled, or a widow(er) who took over the credit. Use false, or last_year_second_half, first_half and second_half.")
        small, income = data["smallest_property_credit"], F["11b"]

        def fits(r):
            return income <= r["first"] + r["each_more"] * (people - 1)
        senior, H, r = 0, {}, data["homestead_credit"]
        if fits(data["senior_credit_income"]):
            senior = self.amount(x, "home.senior_credit", "It's the credit on line 2 of Part III of the Form SCTC-A the state mailed them.")
        if fits(r["income"]):
            H = {"1": self.amount(x, "home.property_tax_paid", "It's the West Virginia property tax they paid on the home this year, after any discount and without interest."), "2": senior, "4": income, "4a": L["2"], "4b": F["2a"],
                 "4c": self.amount(x, "home.workers_compensation", "It's workers' compensation they got this year."), "4d": F["6a"] - F["6b"] + self.amount(x, "home.ssi", "It's Supplemental Security Income they got this year."),
                 "4e": self.amount(x, "home.income_of_others", "It's the income of everyone else in the home who files their own return.")}
            H["3"] = max(0, H["1"] - H["2"])
            H["5"] = sum(H[k] for k in ("4a", "4b", "4c", "4d", "4e"))
            H["6"] = H["4"] + H["5"]
            H["7"] = max(0, percent(H["6"], r["income_percent"]))
            H["9"] = min(r["most"], max(0, H["3"] - H["7"]))
            if flag(x, "other_owner_over_limit", at):
                H["9"] = 0
        excess = H.get("9", 0)
        if 0 < senior < small or 0 < excess < small:
            notes.append(f"West Virginia doesn't pay a senior or homestead credit under ${small}, so it's left out.")
        senior, excess = senior if senior >= small else 0, excess if excess >= small else 0
        if excess and L["2"]:
            notes.append("West Virginia: Schedule HEPTC-1 counts interest from other states' bonds twice, on lines 4a and 4b. This return follows the form, which makes the homestead credit a little smaller.")
        if V.get("total"):
            if V["total"] >= senior + excess:
                return 0, {}, V
            notes.append("West Virginia: the senior and homestead credits come to more than the disabled veteran credit, and they can't have both. This return takes the larger.")
        return senior, H if excess else {}, {}

    def use_tax_due(self, q, data):
        x, r = q.get("use_tax"), data["use_tax"]
        if x == 0 and not isinstance(x, bool):
            return {}, []
        if not isinstance(x, dict) or not isinstance(x.get("cities"), list):
            raise InputError(f"{KEY}.use_tax is missing. It's for things bought without sales tax. Use 0 if there were none, or {{\"purchases\": 300, \"cities\": [{{\"city\": \"Beckley\", \"purchases\": 300}}]}}, with [] for a place that has no city sales tax.")
        if len(x["cities"]) > r["city_rows"]:
            raise Unsupported("They owe use tax in more than four cities, and Schedule UT has room for four.")
        U = {"1": self.amount(x, "use_tax.purchases", "It's the total price of what they bought without sales tax.")}
        U["3"] = U["9"] = percent(U["1"], r["percent"])
        for n, c in enumerate(x["cities"], 4):
            if not isinstance(c, dict) or not c.get("city"):
                raise InputError(f"{KEY}.use_tax: each city needs city and purchases.")
            U[f"{n}b"] = self.amount(c, "use_tax.cities.purchases", "It's what they bought without sales tax and used in that city.")
            U[f"{n}d"] = percent(U[f"{n}b"], r["city_percent"])
        U["8"] = U["10"] = sum(U.get(f"{n}d", 0) for n in (4, 5, 6, 7))
        U["11"] = U["9"] + U["10"]
        return U, [c["city"] for c in x["cities"]]

    # ------------------------------------------------ Form IT-140

    def compute(self, ret, fd, q, data, notes):
        F, status, people = fd["f1040"], fd["status"], fd["people"]
        self.stop_on(q, other_adjustments="Something they have needs a line of West Virginia's Schedule M that this skill doesn't do yet.", other_credits="They have a West Virginia tax credit that this skill doesn't do yet.")
        S, extra = self.schedule_m(ret, fd, q, data, notes)
        L = dict.fromkeys(LABELS[MAIN], 0)
        L["a"] = int(not people["taxpayer"]["can_be_claimed_as_dependent"])
        L["b"] = int("spouse" in people and not people["spouse"]["can_be_claimed_as_dependent"])
        L["c"], L["d"] = len(fd["deps"]), extra
        L["e"] = L["a"] + L["b"] + L["c"] + L["d"]
        L["1"], L["2"], L["3"] = F["11b"], S["59"], S["50"]
        L["4"] = L["1"] + L["2"] - L["3"]
        W = {}
        if L["1"] <= data["low_income_exclusion"] and min(L["1"], fd["earned"]) > 0:
            W = {"A": L["1"], "B": fd["earned"], "C": data["low_income_exclusion"]}
            L["5"] = W["D"] = min(W.values())
        L["6"] = L["e"] * data["exemption"] or data["no_exemptions"]
        L["7"] = max(0, L["4"] - L["5"] - L["6"])
        L["8"] = income_tax(L["7"], data)
        X, R, G = self.recap(fd, q, L, data)
        L["9"] = R["27"]
        L["10"] = max(0, L["8"] - L["9"])
        U, cities = self.use_tax_due(q, data)
        L["13"] = U.get("11", 0)
        L["14"] = L["10"] + L["13"]
        L["15"] = dollars(sum(self.withheld(ret, fd).values()))
        L["16"] = self.estimated(ret) + self.last_years_credit(q, "It's line 27 of last year's Form IT-140.") + self.extension(q)
        L["17"] = self.adoption(q, data)
        L["18"], H, V = self.home(fd, q, L, data, notes)
        L["19"] = H.get("9", 0)
        L["21A"] = self.amount(q, "vehicle_tax_credit", "It's the \"Eligible Amount Paid on Time\" on the MV-1 letter the state mailed them, for the property tax on their cars and trucks.")
        L["21B"], B = V.get("total", 0), self.small_business(fd, q, data, notes)
        L["21C"] = sum(x.get("9", 0) for x in B)
        L["21"] = L["21A"] + L["21B"] + L["21C"]
        L["23"] = sum(L[k] for k in ("15", "16", "17", "18", "19", "21"))
        L["24"], L["25"] = max(0, L["14"] - L["23"]), max(0, L["23"] - L["14"])
        L["28"] = L["25"]

        for employer, code in self.withheld_elsewhere(fd):
            notes.append(f"{employer} took out {NEIGHBORS[code]} tax. {NEIGHBORS[code]} doesn't tax a West Virginia resident's wages, so they have to file a return there to get it back. West Virginia gives no credit for it.")
        u, left = data["underpayment"], L["10"] - L["17"] - L["18"] - L["19"] - L["21"]
        if left - L["15"] > u["from"] and (L["15"] + L["16"]) * 100 < left * u["paid_percent"]:
            notes.append("West Virginia may charge a penalty for paying too little during the year. This return leaves line 12 blank, and the state can work it out and send a bill. There's none if they paid as much as last year's whole tax.")

        values = {MAIN: L, M_FORM: S if S["50"] or S["59"] else {}, RECAP: R if R["27"] else {}, HEPTC: H, FTC: X, UT: U, DV: V, SB: B[0] if B else {}, SB2: B[1] if len(B) > 1 else {}, CCGP: G if R.get("11") else {}, LOW: W}
        cover = [("Federal adjusted gross income (line 1)", L["1"])]
        cover += [(name, x) for name, x in (("Additions (line 2)", L["2"]), ("Subtractions (line 3)", -L["3"]), ("Low-income exclusion (line 5)", -L["5"])) if x]
        cover += [("Exemptions (line 6)", -L["6"]), ("West Virginia taxable income (line 7)", L["7"]), ("Tax (line 8)", L["8"])]
        cover += [(name, x) for name, x in (("Credits (line 9)", -min(L["8"], L["9"])), ("Use tax (line 13)", L["13"]), ("West Virginia tax withheld (line 15)", L["15"]), ("Other payments (line 16)", L["16"]), ("Adoption credit (line 17)", L["17"]),
                                            ("Property tax credits (lines 18, 19 and 21)", L["18"] + L["19"] + L["21"])) if x]
        return {"refund": L["28"], "owed": L["24"], "cover": cover, "sheets": line_sheets(LABELS, values, ALWAYS), "cities": cities, "L": L}

    # ------------------------------------------------ paper

    def fill_in(self, ret, fd, st):
        """The boxes that don't hold an amount."""
        q, sheets, people, data, year = ret[KEY], st["sheets"], fd["people"], st["data"], ret["tax_year"]
        M, L = sheets.get(M_FORM, {}), st["L"]
        out = ["Form IT-140 is pages 3 and 4 of the state's booklet. Print just those two.",
               "Form IT-140, top: Social Security numbers, names, address and phone. Print the last name and Social Security number again at the top of page 2.",
               f"Form IT-140, Filing Status: check {STATUS[fd['status']]}."]
        if self.extended(q):
            out.append(f"Form IT-140, top of page 1: the date the extension ends, which is 10/15/{year + 1} for a federal extension.")
        if L["c"]:
            out.append("Form IT-140, box (c): each dependent's name, Social Security number and date of birth.")
        if L["d"]:
            out.append(f"Form IT-140, box (d): your late spouse's Social Security number, and Year Spouse Died: {q['late_spouse']['died'][:4]}.")
        if not L["e"]:
            out.append("Form IT-140, box (e): leave it blank. Line 6 has the amount for someone with no exemptions.")
        out.append(f"Form IT-140, line 8: check {'Tax Table' if L['7'] < data['tax']['table']['below'] else 'Rate Schedule'}.")
        if not L["13"]:
            out.append("Form IT-140, line 13: check the box for no use tax due.")
        if st["refund"]:
            out.append("Form IT-140, Direct Deposit: Checking or Savings, your bank's routing number and your account number. Check them twice, because the state can charge for a wrong one.")
        if M_FORM in sheets:
            out.append("Schedule M: use the line numbers printed on the form. The booklet and Form IT-140 call some of them by last year's numbers.")
        disabled = q.get("certified_disabled") or {}
        for side, who in SIDES.items():
            if f"47 {side}" in M:
                p = people[who]
                year_box = f"Year of birth: {p['_born'].year}" if p["_born"] <= date.fromisoformat(data["born_by_for_65"]) else f"Year of disability: {disabled[who]}"
                out.append(f"Schedule M, line 47, the row for {'You' if side == 'A' else 'Spouse'}: {year_box}.")
        if UT in sheets:
            out += [f"Schedule UT, line {n}: city {city}, and tax rate .0{data['use_tax']['city_percent']}." for n, city in enumerate(st["cities"], 4)]
        if HEPTC in sheets:
            out.append("Schedule HEPTC-1, Part I: say if you're required to file a federal return. Line 8: check Yes.")
        if DV in sheets:
            out.append("Form DV-1: Social Security numbers and names, the four Yes or No questions, and Part III from your property tax ticket.")
        if SB in sheets or SB2 in sheets:
            out.append("Form SB-1: your name and Social Security number, address, the two questions, and line 4 with every property tax ticket of the business. Use one form for each property tax year.")
        if CCGP in sheets:
            out.append("Form CCGP-1: names, Social Security numbers and dates of birth. It still says line 14 of the recap. Use line 11.")
        return out

    def attach(self, ret, fd, st):
        q, M, L, year = ret[KEY], st["sheets"].get(M_FORM, {}), st["L"], ret["tax_year"]

        def has(*names):
            return any(f"{n} {side}" in M for n in names for side in SIDES)
        out = []
        if self.extended(q):
            out.append(("Send a copy of federal Form 4868,", "if the extension came from the IRS."))
        if L["15"]:
            out.append(("Send your original W-2s and 1099s.", "West Virginia won't count the tax taken out without them."))
        if has("30", "31", "32", "33"):
            out.append(("Send the 1099-R for each pension on Schedule M,", "even if no tax was taken out."))
        if has("30"):
            out.append(("Send proof of federal law enforcement service,", "such as your FERS Summary of Federal Service, form RI 20-124 or your retired officer ID."))
        if has("36", "37"):
            out.append(("Send your military orders and that W-2.", "For pay before leaving the service, send the DD 214 too."))
        if has("39", "43", "44"):
            out.append(("Send the yearly statement", "for each 529, prepaid tuition, ABLE or Jumpstart plan on Schedule M."))
        if has("40"):
            out.append(("Send your forms RRB-1099 and RRB-1099-R", "from the Railroad Retirement Board."))
        if has("41"):
            out.append(("Send proof of what you paid", "for long-term care insurance."))
        if str(year) in (q.get("certified_disabled") or {}).values():
            out.append(("Send Schedule H, signed by the doctor,", f"for the person whose disability began in {year}. A copy of federal Schedule R, Part II, works too. The blank form is on page 15 of the booklet's file."))
        R = st["sheets"].get(RECAP, {})
        if "24" in R:
            out.append(("Send Form VFTC-1 for each firefighter,", "filled in and signed by the fire chief, then signed by the firefighter: " + st["data"]["sources"]["firefighter_form"]))
        if "18" in R:
            out.append(("Send a copy of federal Form 2441.", "It's with your federal forms."))
        if "11" in R:
            out.append(("Send the receipts and certificate", "from the concealed carry class, with the dates."))
        if L["17"]:
            out.append(("Send Form NFA-1 and the adoption papers.", f"The state hadn't posted a {year} form when this was checked. Ask for one at {PHONE}."))
        if L["18"]:
            out.append(("Send the original Form SCTC-A the state mailed you.", "A copy or a different form isn't accepted."))
        if L["19"]:
            out.append(("Send your Class 2 property tax receipt", "for the home."))
        if L["21A"]:
            out.append(("Send a copy of your MV-1 letter.", "To get another one, go to mytaxes.wvtax.gov."))
        if L["21B"]:
            out.append(("Send your VA disability rating letter", "and your property tax receipts."))
        if L["21C"]:
            out.append(("Send the business's property tax receipts.", ""))
        if 0 < st["refund"] <= st["data"]["smallest_refund"]:
            out.append(("Send a signed note asking for the refund.", f"The state only pays ${st['data']['smallest_refund']} or less if you ask."))
        return out

    def filing(self, ret, fd, st, private):
        year, mail = ret["tax_year"], st["data"]["mail"]
        return {
            "sign": "Form IT-140, page 2", "fill_in": self.fill_in(ret, fd, st), "attach": self.attach(ret, fd, st),
            "print": "Use plain white letter paper, one side only. Don't send photocopies.",
            "write": [("Use black ink and block capital letters.", "No pencil, colored ink or markers. The state scans every page."),
                      ("Write whole dollars and never a comma.", "The .00 is already printed. For a loss, use a dark minus sign, not parentheses."),
                      ("Leave a line blank", "when it isn't on your list. Don't write zeros.")],
            "stack": "Do not use staples.",
            "pay": f"You can pay from a bank account for free at mytaxes.wvtax.gov. To pay by check, make it out to \"West Virginia Tax Division\", write your Social Security number and \"{year} Form IT 140\" on it, and put it in with the return.",
            "address": mail["balance_due" if st["owed"] else "refund"],
            "online": "E-filing is faster, and some people can do it for free. See tax.wv.gov, under Individuals, then Electronic Filing. West Virginia doesn't want a copy of the federal return.",
        }
