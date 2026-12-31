"""Iowa, full-year residents: Form IA 1040, with its Schedule 1."""
from decimal import Decimal as D

from reportlab.platypus import Spacer
from xml.sax.saxutils import escape

import pdfkit
from common import InputError, Unsupported, dollars, flag, money
from names import full_name, given, ssn, surname
from states.base import FEDERAL_COPY, State, line_sheets, part_of, percent, under

KEY = "iowa"
MAIN, SCHEDULE, TEST, ALTERNATE, REDUCTION = "IA 1040", "IA 1040 Schedule 1", "Low-income test", "Alternate Tax Worksheet", "Income Tax Reduction Worksheet"
KINDS = ("military", "railroad", "qualified", "not_excluded")
UNDER_55 = ("no", "disabled", "survivor", "guard_duty")
CLAIMED = ("no", "iowa_return", "other_state_return")
PHONE = "515-281-3114"

LABELS = {
    MAIN: {
        "3a count": "Personal credits, how many", "3a": "Personal credits", "3b count": "65 or older, or blind: how many", "3b": "Credits for 65 or older, or blind", "3c count": "Dependents, how many", "3c": "Credits for dependents", "3d": "Total exemption credits",
        "1a": "Federal total income", "1b": "Federal adjustments", "1c": "Federal adjusted gross income", "1d": "Federal standard or itemized deduction", "1e": "Federal business income deduction", "1f": "Federal deduction for seniors",
        "2": "Federal taxable income", "3": "Iowa changes (Schedule 1, line 21)", "4": "Iowa taxable income", "5": "Iowa tax", "7": "Total tax", "8": "Exemption credits (Step 3)", "9": "Tuition and textbook credit",
        "10": "Volunteer firefighter, EMS and reserve officer credit", "11": "Total credits", "12": "Tax after credits", "14": "Balance", "16": "Balance", "18": "Balance", "19": "School district and EMS surtax", "20": "Total state and local tax",
        "21a": "Gift to the Fish and Wildlife Fund", "21b": "Gift to the Child Abuse Prevention Fund", "21": "Total gifts", "22": "Total tax and gifts", "24": "Child care or early childhood credit", "25": "Iowa earned income credit", "28": "Iowa tax withheld",
        "29": "Estimated and other payments", "30": "Total payments and credits", "31a": "Overpayment", "32": "Refund", "34": "Tax due", "37": "Total amount due"},
    SCHEDULE: {
        "1A": "Interest from other states' bonds, added", "1B": "US government interest", "2A": "Dividends from bond funds, added", "2B": "Fund dividends from US government bonds", "4B": "Military retirement", "5B": "Social Security in federal income",
        "6B": "Active duty military pay", "7B": "IRA, pension and railroad retirement", "12A": "Total additions", "12B": "Total subtractions from income", "13": "Net change to income", "14": "Iowa 529 college savings", "15": "Health insurance",
        "19": "Other adjustments", "20": "Total other subtractions", "21": "Net Iowa changes"},
    TEST: {"Total": "Income for the low-income test", "Limit": "Limit"},
    ALTERNATE: {"1a": "Iowa taxable income", "1b": "Federal standard or itemized deduction", "1c": "Federal deduction for seniors", "1d": "Federal business income deduction", "1": "Total", "2": "Limit", "3": "Income over the limit",
                "4": "Alternate tax", "5": "Tax at the regular rate", "6": "Smaller tax"},
    REDUCTION: {"1a": "Iowa taxable income", "1b": "Federal standard or itemized deduction", "1c": "Federal deduction for seniors", "1d": "Federal business income deduction", "1": "Total", "2": "Limit", "3": "Income over the limit",
                "4": "Tax after credits", "5": "Smaller amount"},
}
ALWAYS = {MAIN: ("2", "4", "20", "22"), TEST: ("Total", "Limit")}

# The PDF's names for the dollar boxes. Each has another box beside it for cents.
MONEY = {
    "3a": "III a Personal Credit", "3b": "b Amount for IIIb", "3c": "IIIc Dependends - Amount", "3d": "IIIc Total. Add lines a, b, and c",
    "1a": "1a Federal total income from federal 1040, line 9", "1b": "1b Federal adjustments to income from federal 1040, line 10", "1c": "1c Federal adjusted gross income from federal 1040, line 11",
    "1d": "1d Standard deduction or itemized deductions from federal 1040, line 12", "1e": "1e Qualified business income deduction from federal 1040, line 13", "1f": "1f Enhanced Deduction for Seniors from federal Schedule 1-A, line 37",
    "2": "2 Federal taxable income", "3": "3 Net Iowa modifications from IA 1040 Schedule 1, line 22", "4": "4 Iowa taxable income. Add lines 2 and 3", "5": "5 Iowa Tax from tables or alternate tax", "7": "7 Total Tax. Add lines 5 and 6",
    "8": "8 Total exemption credit amount from Step 3", "9": "9 Tuition and textbook credit for dependents K-12", "10": "10 Volunteer firefighter/EMS/reserve peace officer credit", "11": "11 Total Credits. Add lines 8, 9, and 10",
    "12": "12 BALANCE. Subtract line 11 from line 7", "14": "14 BALANCE. Subtract line 13 from line 12", "16": "16 BALANCE. Subtract line 15 from line 14", "18": "18 BALANCE. Subtract line 17 from line 16",
    "19": "19 School district surtax or EMS surtax", "20": "20 Total state and local tax. Add lines 18 and 19", "21a": "21 Contributions - Fish/wildlife", "21b": "21 Contributions - Child Abuse", "21": "21 Enter total here",
    "22": "22 Total contributions. Add lines 20 and 21", "24": "24 Amount", "25": "25 Iowa Earned Income Tax Credit", "28": "28 Iowa income tax withheld", "29": "29 Estimated and voucher payments", "30": "30 TOTAL. Add lines 23 through 29",
    "31a": "31a If line 30 is more than line 22, subtract line 22 from line 30", "32": "32 Amount of line 31 to be REFUNDED", "34": "34 If line 30 is less than line 22, subtract line 30 from line 22", "37": "37 TOTAL AMOUNT DUE. ADD lines 34, 35 and 36",
    "s1A": "1A Interest", "s1B": "1B Interest", "s2A": "2A Dividends", "s2B": "2B Dividends", "s4B": "4B Military retirement income", "s5B": "5B Social Security Benefits", "s6B": "6B Active Duty Military Pay",
    "s7B": "7 IRA/Pension/Railroad Retirement Income", "s12A": "12A Total modifications to federal total income. Add lines 1 through 11", "s12B": "12B Total modifications to federal total income. Add lines 1 through 11",
    "s13": "13 Net modifications to federal total income.Subtract line 12 column B from A", "s14": "14 Education Savings Plans", "s15": "15 Health Insurance Deduction for taxpayers over 65", "s19": "19B Other Adjustments",
    "s20": "20B Total modifications to federal taxable income. Add lines 14 through 19", "s21": "21 Net modifications to federal taxable income. Subtract line 20 column B from A",
}
BOXES = {
    "last": "Last Name", "first": "First Name", "mi": "Middle Initial", "ssn": "Social Security Number (SSN)", "sp_last": "Spouse's Last Name", "sp_first": "Spouse's First Name", "sp_mi": "Spouse's Middle Initial",
    "sp_ssn": "Spouse's Social Security Number (SSN)", "street": "Current mailing address", "city": "City", "state": "State", "zip": "ZIP", "dob": "Date of Birth MMDDYYYY", "sp_dob": "Spouse Date of Birth MMDDYYYY", "county": "County No",
    "district": "School District Number", "single": "Filing Status/Single", "mfj": "Filing Status/Married Joint", "hoh": "Filing Status/Head", "qss": "Filing Status/Widow",
    "claimed": "Single - Claimed on another person's return?/Yes", "not_claimed": "Single - Claimed on another person's return?/No", "child_last": "Step 2: Last Name", "child_first": "Step 2: First Name",
    "3a count": "a Personal Credit. Enter 1 (enter 2 if filing status 2 or 4)", "3b count": "b Enter 1 for each taxpayer 65 or older and/or 1 for each taxpayer who is blind", "3c count": "IIIc Dependends",
    "old": "Check if - over 65/over 65", "blind": "Check if - blind/blind", "sp_old": "Check if - spouse over 65/Spouse over 65", "sp_blind": "Check if - Spouse is blind/Spouse blind",
    "name": "Taxpayers Name", "box": "Check if using alternate tax (line 5), tax reduction calculation (line 12), or low-income exemption/Spouse over 65", "care": "24 Check one/child and dep", "early": "24 Check one/early",
    "routing": "32a Routing number", "account": "32b Accounting number", "checking": "32c Savings or Checking/Checking", "savings": "32c Savings or Checking/Savings", "codes": "19 Other Adjustments - Code",
    "phone": "Taxpayers phone number", "email": "Taxpayers email",
    **{f"d{i}_{k}": f"{i} {name}" for i in range(1, 5) for k, name in (("first", "Dependents first name"), ("last", "Dependents last name"), ("ssn", "Dependents SSN"), ("relationship", "Relationship"))},
}
MAPS = {"ia-1040": {**BOXES, **MONEY, **{f"{k} cents": f"{name} (cents)" for k, name in MONEY.items()}}}


def surtax(county, district, data):
    """The percentage in the state's table. Six counties add their own for emergency medical services."""
    return data["districts"][district][1] + (data["ems_surtax_percent"] if county in data["ems_counties"] else 0)


def reduced(total, tax, limit):
    """The Income Tax Reduction Worksheet: tax can't be more than what's over the limit."""
    return min(total - limit, tax)


def care_percent(income, data):
    return under(data["care_credit"]["income_under_percent"], income, 0)


def share(amounts, rule):
    """A percentage of the first so many dollars for each child, rounded once."""
    return dollars(sum((min(x, D(rule["most_expenses"])) for x in amounts), D(0)) * D(str(rule["percent"])) / 100)


def statement(who, number, rows):
    """The explanation Iowa wants for Schedule 1, line 19."""
    return pdfkit.make_pdf([pdfkit.para("2025 IA 1040, Schedule 1, line 19: other adjustments", pdfkit.H1), pdfkit.para(escape(who) + (f", {number}" if number else ""), pdfkit.ROW), Spacer(1, 8),
                            pdfkit.money_table([(escape(text), x) for text, x in rows])], "Mail this page with your Iowa return.")


class Iowa(State):
    CODE, NAME, KEY, AGENCY = "IA", "Iowa", KEY, "Iowa Department of Revenue"
    SAME_TAX = ("IL",)
    MAPS = MAPS
    FULL_NAMES = True
    WANTS_EMPLOYER_IDS = False
    OPTIONAL = ("donations", "extension_payment")

    # ------------------------------------------------ who and where

    def place(self, q, data):
        """(county, school district), as codes."""
        county, district = q.get("county"), q.get("school_district")
        if not isinstance(county, str) or county not in data["counties"]:
            raise InputError(f"{KEY}.county is missing or isn't one of Iowa's. Give the two-digit number of the county they lived in on December 31, in quotes, like \"77\" for Polk. The list is in data/2025/iowa.json.")
        there = data["counties"][county]
        if not isinstance(district, str) or district not in there["districts"]:
            raise InputError(f"{KEY}.school_district is missing or isn't in {there['name']} County. Give the four-digit number, in quotes, of the district they lived in on December 31. The choices there: "
                             + ", ".join(f"{n} {data['districts'][n][0]}" for n in there["districts"]) + ".")
        return county, district

    def claimed(self, fd, q):
        """Whether someone else claimed them, and on what return."""
        could = any(p["can_be_claimed_as_dependent"] for p in fd["people"].values())
        if fd["status"] != "single" and not could:
            return "no"
        x = q.get("claimed_as_dependent")
        if x not in CLAIMED:
            raise InputError(f"{KEY}.claimed_as_dependent is missing. Did someone else claim them on a 2025 return? Answer no, iowa_return, or other_state_return if that person filed in another state only.")
        if x != "no" and not could:
            raise InputError(f"{KEY}.claimed_as_dependent says someone claimed them, but can_be_claimed_as_dependent is false on the federal return. Fix the one that's wrong.")
        if x != "no" and fd["status"] != "single":
            raise Unsupported("Someone else claimed them as a dependent, and they aren't filing as single. Iowa's instructions only say how to figure the tax for a single person who's claimed.")
        return x

    # ------------------------------------------------ Schedule 1

    def bonds(self, ret):
        """Lines 1A and 2A: (bonds, funds)."""
        direct = funds = D(0)
        for x, name, taxed in self.other_bonds(ret, "It's the part from the Iowa bonds that Iowa's law exempts, or from Puerto Rico, Guam or another US territory. Most Iowa city, county and school bonds don't count."):
            if flag(x, "iowa_fund", name):
                funds += taxed
            else:
                direct += taxed
        return dollars(direct), dollars(funds)

    def retirement(self, ret, fd, data, notes):
        """(line 4, line 7). Each person's own age decides, not the couple's."""
        military = other = 0
        for x, name, part in self.taxed_retirement(ret, fd["f1040"]):
            kind, born = x.get("iowa_kind"), fd["people"][x["owner"]]["_born"]
            if kind not in KINDS:
                raise InputError(f"{name}: iowa_kind is missing. Say what it is: military for US military retirement or survivor pay, railroad for railroad retirement, not_excluded for a nonqualified annuity or nonqualified deferred pay, "
                                 "or qualified for any other pension, IRA, 401(k), 403(b) or 457(b).")
            if kind == "military":
                military += part
            elif kind == "railroad":
                other += part
            elif kind == "qualified" and born.isoformat() <= data["born_by"]["55_on_december_31"]:
                other += part
            elif kind == "qualified":
                why = x.get("iowa_under_55")
                if why not in UNDER_55:
                    raise InputError(f"{name}: iowa_under_55 is missing. Whoever got this wasn't 55 yet on December 31. Answer disabled, survivor, guard_duty or no. See references/states/ia.md for who counts.")
                if why == "guard_duty":
                    military += part
                elif why != "no":
                    other += part
        return military, other

    def college_savings(self, fd, q, data):
        """Up to a limit for each saver and each child."""
        rows = q.get("college_savings")
        if not isinstance(rows, list):
            raise InputError(f"{KEY}.college_savings is missing. It's what they put in Iowa's own 529 plans: a list of participant (taxpayer or spouse, whoever's name is on the account), beneficiary and amount. Use [] if none.")
        put = {}
        for i, x in enumerate(rows, 1):
            if x.get("participant") not in fd["people"]:
                raise InputError(f"{KEY}.college_savings #{i}: participant has to be {' or '.join(fd['people'])}. Iowa only counts what the person whose name is on the account put in.")
            pair = x["participant"], self.beneficiary(x, f"college_savings #{i}")
            put[pair] = put.get(pair, D(0)) + money(x.get("amount"), f"{KEY}.college_savings #{i} amount")
        return dollars(sum((min(n, D(data["college_savings_most"])) for n in put.values()), D(0)))

    def beneficiary(self, x, name):
        who = " ".join(str(x.get("beneficiary") or "").split()).lower()
        if not who:
            raise InputError(f"{KEY}.{name}: beneficiary is missing. It's the name of the person the account is for.")
        return who

    def adjustments(self, ret, fd, q, data):
        """Line 19: [(Iowa's code, what it is, dollars)]."""
        t, out = data["educator"], []
        spent = (ret["adjustments"].get("educator_expenses") or {}).values()
        out.append(("ee", "Educator expenses over the federal limit", dollars(sum((min(max(D(0), money(x) - t["federal_most"]), D(t["iowa_most"])) for x in spent), D(0)))))
        rows = q.get("able_savings")
        if not isinstance(rows, list):
            raise InputError(f"{KEY}.able_savings is missing. It's what they put in an ABLE account for someone with a disability: a list of beneficiary and amount. Use [] if none.")
        put = {}
        for i, x in enumerate(rows, 1):
            who = self.beneficiary(x, f"able_savings #{i}")
            put[who] = put.get(who, D(0)) + money(x.get("amount"), f"{KEY}.able_savings #{i} amount")
        out.append(("ii", "Contributions to an ABLE savings plan", dollars(sum((min(n, D(data["able_most"])) for n in put.values()), D(0)))))
        if fd["w2s"]:
            paid = self.amount(q, "employer_student_loan_payments", "It's what an employer paid on their own student loans, if it's in box 1 of a W-2.")
            if paid > dollars(sum((self.wages(fd, who) for who in fd["people"]), D(0))):
                raise InputError(f"{KEY}.employer_student_loan_payments is more than all their pay.")
            out.append(("pp", "Student loan payments by an employer, included in wages", paid))
        return [row for row in out if row[2]]

    def health(self, fd, q, data, old, income):
        """Line 15, for premiums paid by someone 65 or older. income is after adding back what Iowa's worksheet says."""
        if not old or income >= data["health_premiums_income_under"]:
            return 0
        why = "It's what they paid with after-tax money for health, dental, Medicare and long-term care insurance. Only count what someone 65 or older paid."
        paid = sum((money(x, f"{KEY}.health_premiums") for x in self.people_in(q, "health_premiums", old, why).values()), D(0))
        sa = fd["sa"] or {}
        bills = sa.get("1", 0) if fd["itemized"] else 0
        if not paid or not bills:
            return dollars(paid)
        inside = part_of(q, "premiums_in_medical", KEY, paid, "It's the part of health_premiums that's also in itemized_deductions.medical_expenses.")
        if inside > bills:
            raise InputError(f"{KEY}.premiums_in_medical is more than the medical bills on federal Schedule A.")
        return dollars(paid - inside + D(bills - sa.get("4", 0)) * inside / bills)

    def schedule(self, ret, fd, q, data, old, notes):
        F, S = fd["f1040"], {}
        S["1A"], S["2A"] = self.bonds(ret)
        S["1B"] = dollars(sum((money(x.get("us_treasury")) for x in fd["interest"]), D(0)))
        S["2B"] = self.government_interest(fd, q) - S["1B"]
        S["4B"], S["7B"] = self.retirement(ret, fd, data, notes)
        S["5B"] = F["6b"]
        if fd["w2s"]:
            for who, x in self.people_in(q, "active_duty_pay", fd["people"], "It's federal active duty military pay that's in box 1 of a W-2.").items():
                n = money(x, f"{KEY}.active_duty_pay")
                if n > self.wages(fd, who):
                    raise InputError(f"{KEY}.active_duty_pay is more than the {who}'s pay in box 1.")
                S["6B"] = S.get("6B", D(0)) + n
        S["6B"] = dollars(S.get("6B", D(0)))
        S["12A"] = S["1A"] + S["2A"]
        S["12B"] = S["1B"] + S["2B"] + S["4B"] + S["5B"] + S["6B"] + S["7B"]
        S["13"] = S["12A"] - S["12B"]
        S["14"] = self.college_savings(fd, q, data)
        rows = self.adjustments(ret, fd, q, data)
        S["19"] = sum(x for *_, x in rows)
        return S, rows

    # ------------------------------------------------ credits

    def children(self, q, key, who, why):
        """[exact amount] by child. who is the ones it can be for."""
        if not who:
            if q.get(key):
                raise InputError(f"{KEY}.{key} has an amount, but no dependent on this return is the right age for it.")
            return []
        return [money(x, f"{KEY}.{key}") for x in self.people_in(q, key, who, why + ' Answer by dependent, in the order on the return: {"dependent 1": 400}.').values()]

    def volunteers(self, fd, q, data):
        total = 0
        for who, months in self.people_in(q, "volunteer_months", fd["people"], "It's months as a volunteer firefighter, emergency medical worker or reserve peace officer in Iowa.").items():
            if type(months) is not int or not 0 <= months <= 12:
                raise InputError(f"{KEY}.volunteer_months has to be a whole number from 0 to 12 for each person. Part of a month counts as a month.")
            total += data["volunteer_credit"][months - 1] if months else 0
        return total

    def young(self, fd, data):
        """The dependents who were three, four or five at some time in the year."""
        rule, year, out = data["early_childhood"], data["year"], []
        for i, c in enumerate(fd["deps"], 1):
            born = c["_born"]
            if born.year + rule["youngest"] <= year and (born.year + rule["oldest"] + 1, born.month, born.day) > (year, 1, 1):
                out.append(f"dependent {i}")
        return out

    def care_or_early(self, fd, q, income, data):
        """(line 24, which credit). They can only take one, so it's the larger."""
        rule = data["early_childhood"]
        if income >= rule["income_under"]:
            return 0, None
        care = percent((fd["care"] or {}).get("lines", {}).get("9c", 0), care_percent(income, data))
        early = share(self.children(q, "early_childhood_expenses", self.young(fd, data), "It's what they paid for preschool, books, lessons and learning materials while the child was three, four or five."), rule)
        return max((care, "care"), (early, "early"), key=lambda x: x[0]) if care or early else (0, None)

    def gifts(self, q, data):
        x = q.get("donations") or {}
        if not isinstance(x, dict) or set(x) - {"fish_wildlife", "child_abuse_prevention"}:
            raise InputError(f"{KEY}.donations can have fish_wildlife and child_abuse_prevention.")
        exact = money(x.get("child_abuse_prevention"), f"{KEY}.donations.child_abuse_prevention")
        if 0 < exact < data["child_abuse_prevention_least"]:
            raise InputError(f"{KEY}.donations.child_abuse_prevention has to be at least ${data['child_abuse_prevention_least']}.")
        return dollars(money(x.get("fish_wildlife"), f"{KEY}.donations.fish_wildlife")), dollars(exact)

    # ------------------------------------------------ the tax

    def tax(self, L, status, old, claimed, data):
        """(lines 5 to 12, whether to check the box, worksheets). No lines at all means they're exempt from tax."""
        t, regular = data["low_income"], percent(max(0, L["4"]), data["tax_percent"])
        parts = {"1a": L["4"], "1b": L["1d"], "1c": L["1f"], "1d": L["1e"]}
        total, limit, W = sum(parts.values()), t[("single" if status == "single" else "other") + ("_65" if old else "")], {}
        if claimed:
            if L["4"] < t["claimed_on_iowa_return_under"]:
                return {}, True, W
            limit = None
        else:
            W[TEST] = {"Total": total, "Limit": limit}
            if total <= limit:
                return {}, True, W
        T, box = {"5": regular}, False
        if status != "single":
            other = percent(total - limit, data["alternate_tax_percent"])
            W[ALTERNATE] = {**parts, "1": total, "2": limit, "3": total - limit, "4": other, "5": regular, "6": min(other, regular)}
            T["5"], box = min(other, regular), other < regular
        T["7"], T["8"], T["9"], T["10"] = T["5"], L["3d"], L["tuition"], L["volunteer"]
        T["11"] = T["8"] + T["9"] + T["10"]
        T["12"] = max(0, T["7"] - T["11"])
        if limit is not None and status == "single":
            after = reduced(total, T["12"], limit)
            W[REDUCTION] = {**parts, "1": total, "2": limit, "3": total - limit, "4": T["12"], "5": after}
            T["12"], box = after, after < T["12"]
        return T, box, W

    def compute(self, ret, fd, q, data, notes):
        F, people, status, L = fd["f1040"], fd["people"], fd["status"], {}
        self.stop_on(q, taxed_by_another_state="Another state or country taxed some of their income. Iowa gives a credit for that on Form IA 130, which this skill doesn't prepare yet.",
                     other_additions="They have income or a deduction that Iowa adds back, which this skill can't work out yet. See references/states/ia.md.",
                     other_subtractions="They have income Iowa doesn't tax, or a deduction, that this skill can't work out yet. See references/states/ia.md.",
                     other_credits="They have an Iowa credit that this skill can't work out yet. See references/states/ia.md.")
        county, district = self.place(q, data)
        claimed = self.claimed(fd, q)
        for employer, code in self.withheld_elsewhere(fd):
            notes.append(f"{employer} withheld {code} tax, but only Iowa taxes that pay. File with {code} to get it back.")
        by = data["born_by"]
        born = {who: p["_born"].isoformat() for who, p in people.items()}
        old = [who for who in people if born[who] <= by["65_on_december_31"]]
        credited = [who for who in people if born[who] <= by["65_on_january_1"]]
        if credited != old and not old:
            notes.append("Iowa: someone on this return was born on January 1, 1961. Iowa counts them as 65 for the exemption credit. For its low-income limits and health insurance deduction the instructions say 65 on December 31, 2025, so this return doesn't use those. "
                         f"They can ask the state at {PHONE}.")

        # Step 3
        c = data["exemption_credits"]
        L["3a count"] = 2 if status in ("mfj", "hoh") else 1
        L["3b count"] = len(credited) + sum(bool(p["blind"]) for p in people.values())
        L["3c count"] = len(fd["deps"])
        L["3a"], L["3b"], L["3c"] = L["3a count"] * c["personal"], L["3b count"] * c["65_or_blind"], L["3c count"] * c["dependent"]
        L["3d"] = L["3a"] + L["3b"] + L["3c"]

        # Step 4
        L["1a"], L["1b"], L["1c"], L["1d"], L["1e"], L["1f"] = F["9"], F["10"], F["11a"], F["12e"], F["13a"], (fd["s1a"] or {}).get("37", 0)
        L["2"] = F["15"] or min(0, L["1c"] - L["1d"] - L["1e"] - F["13b"])
        S, rows = self.schedule(ret, fd, q, data, old, notes)
        before = L["2"] + S["13"] - S["14"] - S["19"]
        S["15"] = self.health(fd, q, data, old, before + max(0, min(L["1d"], L["1c"])) + L["1f"] + L["1e"] + S["5B"] + S["4B"] + S["7B"])
        S["20"] = -(S["14"] + S["15"] + S["19"])
        S["21"] = S["13"] + S["20"]
        L["3"] = S["21"]
        L["4"] = L["2"] + L["3"]

        # Step 5
        extra = {"tuition": share(self.children(q, "tuition_and_textbooks", [f"dependent {i}" for i in range(1, len(fd["deps"]) + 1)], "It's what they paid for tuition, textbooks and school fees, from kindergarten through 12th grade."), data["tuition_and_textbooks"]),
                 "volunteer": self.volunteers(fd, q, data)}
        T, box, W = self.tax({**L, **extra}, status, old, claimed == "iowa_return", data)
        if claimed == "other_state_return" and self.tax({**L, **extra}, status, old, True, data)[0].get("12", 0) != T.get("12", 0):
            raise Unsupported("Someone who filed in another state claimed them. The IA 1040 asks about an Iowa return, but Iowa's law (422.5) talks about anyone's return, and the two give a different tax here. "
                              f"They can ask the Iowa Department of Revenue, {PHONE}.")
        L.update(T)
        after = T.get("12", 0)
        if T:
            L["14"] = L["16"] = L["18"] = after
            L["19"] = percent(after, surtax(county, district, data))
        L["20"] = after + L.get("19", 0)
        L["21a"], L["21b"] = self.gifts(q, data)
        L["21"] = L["21a"] + L["21b"]
        L["22"] = L["20"] + L["21"]
        L["box"] = box

        # Step 6
        L["24"], which = self.care_or_early(fd, q, L["4"], data)
        L["25"] = percent(F["27a"], data["earned_income_percent"])
        L["28"] = dollars(sum(self.withheld(ret, fd).values(), D(0)))
        L["29"] = self.estimated(ret) + self.last_years_credit(q, "It's line 33 of last year's IA 1040.") + self.extension(q)
        L["30"] = L["24"] + L["25"] + L["28"] + L["29"]
        L["31a"] = L["32"] = max(0, L["30"] - L["22"])
        L["34"] = L["37"] = max(0, L["22"] - L["30"])

        if claimed == "iowa_return" and T.get("12"):
            notes.append("Iowa: a dependent can owe no tax when both they and the person who claimed them have low income. This return doesn't use that rule (Iowa rule 701-301.5), because it depends on the other person's income. "
                         f"They can ask the state at {PHONE}.")
        if L["34"] >= data["underpayment_note_from"]:
            notes.append("Iowa may charge a penalty for paying too little during the year. Line 35 is left blank, and the state can bill them. Form IA 2210 shows how it's figured and who is excused.")
        cover = [("Iowa taxable income (line 4)", L["4"])]
        cover += [(n, L[k]) for n, k in (("Tax after credits (line 12)", "12"), ("School district and EMS surtax (line 19)", "19"), ("Total state and local tax (line 20)", "20"), ("Gifts (line 21)", "21"),
                                         ("Child care or early childhood credit (line 24)", "24"), ("Earned income credit (line 25)", "25"), ("Tax withheld (line 28)", "28"), ("Other payments (line 29)", "29")) if L.get(k) or k == "20"]
        V = {MAIN: L, SCHEDULE: S, TEST: {}, ALTERNATE: {}, REDUCTION: {}, **W}
        return {"refund": L["32"], "owed": L["37"], "cover": cover, "sheets": line_sheets(LABELS, V, ALWAYS), "V": V, "rows": rows, "codes": ", ".join(code for code, *_ in rows), "credit_24": which, "claimed": claimed,
                "old": credited, "place": (county, district)}

    # ------------------------------------------------ the packet

    def forms(self, ret, fd, st, private, folder):
        L, S, people, a = st["V"][MAIN], st["V"][SCHEDULE], fd["people"], ret["address"]
        you, sp, number = people["taxpayer"], people.get("spouse"), ssn(private.get("taxpayer_ssn"))
        v = pdfkit.lines({k: L[k] for k in L if k in MAPS["ia-1040"]}, ("2", "4", "5", "7", "12", "14", "16", "18", "19", "20", "22"))
        v.update(pdfkit.lines({f"s{k}": x for k, x in S.items()}))
        v.update({f"{k} cents": "00" for k in MONEY if k in v})
        v.update({"last": surname(you), "first": you["first"], "mi": (you.get("middle_initial") or "")[:1], "ssn": number, "name": full_name(you), "street": " ".join(x for x in (a["street"], a.get("apt")) if x), "city": a["city"],
                  "state": a["state"], "zip": str(a["zip"])[:5], "dob": you["_born"].strftime("%m%d%Y"), "county": st["place"][0], "district": st["place"][1], fd["status"]: True, "email": you.get("email"),
                  "old": "taxpayer" in st["old"], "blind": bool(you["blind"]), "care": st["credit_24"] == "care", "early": st["credit_24"] == "early", "codes": st["codes"]})
        phone = "".join(c for c in str(you.get("phone") or "") if c.isdigit())
        v["phone"] = phone if len(phone) == 10 else ""
        if sp:
            v.update({"sp_last": surname(sp), "sp_first": sp["first"], "sp_mi": (sp.get("middle_initial") or "")[:1], "sp_ssn": ssn(private.get("spouse_ssn")), "sp_dob": sp["_born"].strftime("%m%d%Y"),
                      "sp_old": "spouse" in st["old"], "sp_blind": bool(sp["blind"])})
        if fd["status"] == "single":
            v["claimed" if st["claimed"] == "iowa_return" else "not_claimed"] = True
        if fd["status"] in ("hoh", "qss") and ret.get("qualifying_person_name"):
            v["child_first"], _, v["child_last"] = str(ret["qualifying_person_name"]).strip().rpartition(" ")
        numbers = private.get("dependent_ssns") or []
        for i, c in enumerate(fd["deps"][:4], 1):
            v.update({f"d{i}_first": given(c), f"d{i}_last": surname(c), f"d{i}_ssn": ssn(numbers[i - 1]) if i <= len(numbers) else "", f"d{i}_relationship": c["relationship"]})
        if L["32"] and private.get("routing"):
            v.update({"routing": private["routing"], "account": private["account"], private["account_type"]: True})
        out = [(MAIN, self.fill(folder, st, "ia-1040", v))]
        if st["rows"]:
            out.append(("Explanation of line 19", statement(full_name(you), number, [(f"Code {code}: {text}", x) for code, text, x in st["rows"]])))
        return out + [(FEDERAL_COPY, None)]

    def filing(self, ret, fd, st, private):
        L, data, (county, district) = st["V"][MAIN], st["data"], st["place"]
        write = [f"Check the county and school district on page 1. {county} is {data['counties'][county]['name']} County, and {district} is {data['districts'][district][0]}."]
        attach = ["Add the state copy of every W-2 and 1099 that shows Iowa tax withheld. They go in front of the IA 1040."] if L["28"] else []
        if st["V"][SCHEDULE]["2B"]:
            attach.append("Add the fund's statement that shows how much of its dividends came from US government bonds. Iowa doesn't allow that subtraction without it.")
        return {"print": "Print at actual size (100%) in black ink, on plain white letter paper. Mail all six pages of the IA 1040, even ones with nothing on them.", "write": write, "attach": attach, "sign": "IA 1040, page 6",
                "ssn_where": "They go at the top of all six pages of the IA 1040, and beside each dependent on page 2.", "stack": "Don't staple anything.",
                "pay": "The easiest way is govconnect.iowa.gov: choose Make a Payment. It's free from a bank account. To pay by check, make it out to \"Iowa Department of Revenue\" and write \"2025 IA 1040 income tax\" on it. "
                       "Print the IA 1040V voucher from govconnect.iowa.gov (Print a Payment Voucher), and put the check and voucher on top.",
                "address": data["mail"], "online": "Iowa's return is due April 30, 2026, two weeks after the federal one."}
