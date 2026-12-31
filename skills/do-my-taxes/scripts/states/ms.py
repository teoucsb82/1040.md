"""Mississippi, full-year residents: Form 80-105 with Forms 80-107, 80-108 and 80-401, and the payment voucher 80-106."""
import re
from datetime import date
from decimal import Decimal as D

from common import InputError, Unsupported, dollars, flag, money
from names import anyone_ssn, full_name, surname
from pdfkit import lines
from states.base import FEDERAL_COPY, SCHEDULE_A_COPY, State, line_sheets, percent

KEY = "mississippi"
MAIN, SLIPS, A108, TAX, CREDITS, VOUCHER = "Form 80-105", "Form 80-107", "Form 80-108", "Tax computation", "Form 80-401", "Form 80-106"
OWNERS = ("taxpayer", "spouse", "joint")
WHY_OWNER = "On a joint return in Mississippi, each spouse's income goes in a separate column, and each can have income that isn't taxed. Use taxpayer, spouse, or joint if they own it together."
FUNDS = {"military_family_relief": "Military Family Relief Fund", "burn_care": "Burn Care Fund", "wildlife_heritage": "Wildlife Heritage Fund", "educational_trust": "Educational Trust Fund",
         "wildlife_parks_foundation": "Wildlife Fisheries and Parks Foundation", "volunteer_service": "Commission for Volunteer Service Fund"}
CODES = {"44": "Dependent care credit", "27": "Long-term care credit", "25": "Child adoption credit"}
ADDRESS = re.compile(r"(.+?),\s*([^,]+),\s*([A-Z]{2})\s+(\d{5})(?:-\d{4})?$")
INCOME, LESS = [str(n) for n in range(38, 49)], [str(n) for n in range(50, 65)]


def columns(names):
    """{"38A": ..., "38B": ...}. Column B is only for a couple who both have income."""
    return {f"{k}{c}": f"{label}, column {c}" for k, label in names.items() for c in "AB"}


LABELS = {
    MAIN: {
        "7": "Dependents", "8": "Boxes for 65 or older and blind", "9": "Dependents and boxes", "10": "Additional exemptions", "11": "Exemption for the filing status", "12": "Total exemptions",
        **columns({"13": "Mississippi adjusted gross income", "14": "Standard or itemized deductions", "15": "Exemptions", "16": "Mississippi taxable income"}),
        "17": "Income tax", "19": "Other credits", "20": "Income tax after credits", "21": "Use tax", "23": "Total Mississippi tax", "24": "Mississippi tax withheld", "25": "Estimated and extension payments, and last year's credit",
        "28": "Total payments", "29": "Overpayment", "31": "Overpayment after interest", "33": "Donations", "34": "Refund", "35": "Balance due", "37": "Amount you owe",
        **columns({"38": "Wages", "39": "Business income or loss", "40": "Capital gain or loss", "43": "Interest", "44": "Dividends", "46": "Taxable pensions and annuities", "47": "Unemployment", "48": "Other income", "49": "Total income",
                   "50": "IRA contributions", "55": "National Guard or Reserve pay", "56": "Prepaid college tuition (MPACT)", "57": "College savings (MACS)", "59": "Health savings account", "61": "Half of self-employment tax",
                   "62": "First-time home buyer savings", "64": "ABLE account", "65": "Total adjustments", "66": "Mississippi adjusted gross income"})},
    A108: {
        "A1": "Schedule A, line 1: federal adjusted gross income", "A2a": "Schedule A, line 2a: medical and dental expenses", "A2b": "Schedule A, line 2b: the part that doesn't count", "A2c": "Schedule A, line 2c: medical deduction",
        "A3a": "Schedule A, line 3a: total taxes paid", "A3b": "Schedule A, line 3b: state income taxes, or sales tax in place of them", "A3c": "Schedule A, line 3c: taxes that count", "A4": "Schedule A, line 4: mortgage interest", "A5": "Schedule A, line 5: gifts to charity",
        "A8": "Schedule A, line 8: Mississippi itemized deductions",
        "B1": "Schedule B, line 1: interest from all sources", "B2": "Schedule B, line 2: interest Mississippi doesn't tax", "B3": "Schedule B, line 3: Mississippi interest",
        "B4": "Schedule B, line 4: dividends from all sources", "B5": "Schedule B, line 5: the part Mississippi doesn't tax", "B6": "Schedule B, line 6: Mississippi dividends",
        **{k: f"Donation: {name}" for k, name in FUNDS.items()}, "gifts": "Total donations",
        "N4": "Schedule N, line 4: taxable dependent care benefits", "N5": "Schedule N, line 5: crypto rewards", "N10": "Schedule N, line 10: other income"},
    TAX: {"net": "Taxable income after combining a column below zero with the other", "1A": "First part, column A", "1B": "First part, column B", "1": "First part, not taxed", "2A": "The rest, column A", "2B": "The rest, column B", "2": "The rest, taxed", "4": "Income tax"},
    CREDITS: {**{f"{code}{c}": f"{name}, {what}" for code, name in CODES.items() for c, what in (("B", "this year's"), ("D", "from earlier years"), ("E", "used this year"), ("F", "lost"), ("G", "left for next year")) if code == "25" or c in "BEF"},
              "1": "Credits used this year", "2": "Credits left for next year"},
    SLIPS: {"income": "Mississippi income on W-2s and 1099s", "tax": "Mississippi tax withheld on W-2s and 1099s"},
}
ALWAYS = {MAIN: ("13A", "16A", "17", "20", "23", "28"), TAX: ("4",)}


MAPS = {
    "80-105": {
        "first": "Taxpayer First Name", "mi": "Taxpayer Initial", "last": "Taxpayer Last Name", "sp_first": "Spouse First Name", "sp_mi": "Spouse Initial", "sp_last": "Spouse Last Name",
        "street": "Address", "city": "City", "state": "State", "zip": "Zip", "county": "County Code", "sp_ssn": "Spouse SSN",
        **{f"kid_{ours}{i}": f"Dependent{theirs}{i}" for i in range(1, 5) for ours, theirs in (("name", "Name"), ("kin", "Relation"), ("ssn", "SSN"))}, "ssn": ("SSN", "Page2SSN", "Page3SSN"), **{f"filing{n}": f"Filing St/{n}" for n in range(1, 6)},
        "7": "TotalDependents", "older_taxpayer": "TaxpayerOver65/Yes", "blind_taxpayer": "TaxpayerBlind/Yes", "older_spouse": "SpouseOver65/Yes", "blind_spouse": "SpouseBlind/Yes",
        "9": "Total dependents line 7 plus number of boxes checked line 8", "10": "Line10", "11": "Line11", "12": "Line12",
        **{f"{n}{c}": f"{n}{c}" for n in (13, 14, 15, 16, *range(38, 67)) for c in "AB"}, **{str(n): str(n) for n in (17, 19, 20, 21, 23, 24, 25, 28, 29, 31, 33, 34, 35, 37)},
        "deposit": "Direct Deposit Request/Yes", "refund": "1D", "checking": "Check Box3/1", "savings": "Check Box3/2", "routing": "Routing Number 1", "account": "Account Number 1", "deposit_amount": "2D", "phone": "TaxpayerPhoneNumber"},
    "80-107": {
        "name": "Taxpayer Name",
        **{f"{ours}{n}": f"{theirs}" for n in range(1, 5) for ours, theirs in (
            ("w2_", f"Check Box{n}/1"), ("1099_", f"Check Box{n}/3"), ("code", f"{n}-1099R"), ("id", f"{n}PayerID"), ("who", f"{n}Taxpayer Name"), ("ssn", f"{n}{'Taxpayer' if n == 1 else 'Txpayer'} Social Security Number"),
            ("income", f"{n}{'Mississippi' if n == 1 else 'Mssissippi'} Taxable Income"), ("tax", f"{n}{'Mississippi' if n == 1 else 'Mssissippi'} Withholding Only"),
            ("payer", f"{n}Employer or payer name"), ("street", f"{n}Address"), ("city", f"{n}City"), ("state", f"{n}State"), ("zip", f"{n}Zip"))}},
    "80-108": {
        "name": "Taxpayer Name", "ssn": ("SSN", "SSN_2"), "A1": "FederalAGI", "A2a": "00", "A2b": "00_2", "A2c": "00_3", "A3a": "00_4", "A3b": "00_5", "A3c": "00_6", "A4": "00_7", "A5": "00_8", "A8": "00_16",
        **{f"B{n}": f"00_{18 + n}" for n in range(1, 7)}, "military_family_relief": "00_25", "burn_care": "00_27", "wildlife_heritage": "00_29", "educational_trust": "00_31",
        "wildlife_parks_foundation": "00_26", "volunteer_service": "00_28", "gifts": "00_32", "N4 what": "2 2", "N4": "00_56", "N5 what": "2 3", "N5": "00_57", "N10": "00_62"},
    "80-401": {"ssn": "SSN", **{f"{c}{n}": f"{'Code' if c == 'A' else c}{n}" for n in range(1, 5) for c in "ABDEFG"}, "1": "Line1", "2": "Line2", "child1": "AdopteeSSN1", "child2": "AdopteeSSN2"},
    "80-106": {
        "first": "Taxpayer First Name", "mi": "Taxpayer Middle Initial", "last": "Taxpayer Last Name", "sp_first": "Spouse First Name", "sp_mi": "Spouse Middle Initial", "sp_last": "Spouse Last Name",
        "street": "Address", "city": "City", "state": "State", "zip": "ZipCode", "ssn": "Taxpayer SSNITIN", "sp_ssn": "Spouse SSNITIN", "return_payment": "Check Box1/2", "individual": "Check Box2/1", "amount": "Amount Paid",
        "from_month": "Begin Month", "from_day": "Beg Day", "from_year": "Begin Year", "to_month": "End Month", "to_day": "End Day", "to_year": "End Year"},
}


def relationship(text):
    """The form's letter: C for a child, P for a parent, R for any other relative or person."""
    words = str(text or "").lower()
    if any(w in words for w in ("grand", "in-law", "in law", "great")):
        return "R"
    return "C" if any(w in words for w in ("son", "daughter", "child", "stepson")) and "person" not in words else "P" if any(w in words for w in ("mother", "father", "parent")) else "R"


class Spouse:
    """The spouse's exact part of each line. Something the couple owns together is half each."""

    def __init__(self):
        self.parts = {}

    def add(self, line, who, amount, name=""):
        amount = D(amount)
        if amount and who not in OWNERS:
            raise InputError(f"{name}: owner is missing. {WHY_OWNER}")
        self.parts[line] = self.parts.get(line, D(0)) + {"spouse": amount, "joint": amount / 2}.get(who, D(0))


class Mississippi(State):
    CODE, NAME, KEY, AGENCY = "MS", "Mississippi", KEY, "Mississippi Department of Revenue"
    MAPS = MAPS
    WRITE = staticmethod(str)       # the state's own boxes write 1234 and -500
    OPTIONAL = ("extension_payment", "donations", "first_time_home_interest", "loss_carryover_owner", "us_government_dividends_spouse", "lived_apart_all_year")

    # ------------------------------------------------ who they are

    def filing_status(self, fd, q):
        """"married", "head_of_family" or "single". Mississippi has its own rule for a head of family."""
        if fd["status"] not in ("single", "hoh", "qss", "mfj"):
            raise Unsupported("Married couples who file separate returns aren't supported.")
        if fd["status"] == "mfj":
            return "married"
        family = bool(fd["deps"]) and self.yes(q, "head_of_family", "Did they keep up a home where one of their dependents lived with them all year? School, a hospital stay and trips count as living there. A parent in their own home doesn't.")
        if fd["status"] == "hoh" and self.yes(q, "still_married", "Were they legally married on December 31, without a legal separation? The IRS counts some married people as unmarried. Mississippi's rule is stricter."):
            if not self.yes(q, "lived_apart_all_year", "Did they and their spouse live apart for all of the year? A married person needs that to be a head of family in Mississippi.") or not family:
                raise Unsupported("They're married, and Mississippi only lets a married person file as head of family if the spouses lived apart all year and a dependent lived with them all year. So they need a married filing separate return, or a joint one. This skill doesn't do separate returns.")
        return "head_of_family" if family else "single"

    @staticmethod
    def yes(q, key, why):
        if not isinstance(q.get(key), bool):
            raise InputError(f"{KEY}.{key} is missing. {why} Answer true or false.")
        return q[key]

    @staticmethod
    def county(q, data):
        def plain(x):
            return re.sub("[^a-z]", "", str(x or "").lower())
        name = plain(q.get("county"))
        codes = {plain(k): code for k, code in data["counties"].items()}
        code = codes.get(name) or codes.get(re.sub("county$", "", name))
        if not code:
            raise InputError(f"{KEY}.county is missing or isn't a Mississippi county. It's the county they live in, like \"Hinds\". Use \"Living out of state\" for a Mississippi resident who lives somewhere else.")
        return code

    # ------------------------------------------------ income

    def pay(self, fd):
        """[(W-2, what Mississippi taxes, tax withheld)], in dollars."""
        out = []
        for i, (w, here, tax) in enumerate(self.w2s(fd), 1):
            box1 = money(w["box1"])
            if here and dollars(here) < dollars(box1):
                if not isinstance(w.get("mississippi_box16_correct"), bool):
                    raise InputError(f"W-2 #{i}: mississippi_box16_correct is missing. Box 16 has less than box 1, and Mississippi taxes the amount in box 16. Is box 16 right? They can ask the employer why it's less. Answer true to use box 16, or false to use box 1.")
                here = here if w["mississippi_box16_correct"] else box1
            out.append((w, dollars(here or box1), dollars(tax)))
        return out

    def pensions(self, ret, fd):
        """{index in retirement_income: dollars Mississippi taxes}. Retirement income is exempt. Money taken out early isn't."""
        out = {}
        for x, name, taxed in self.taxed_retirement(ret, fd["f1040"]):
            code = str(x["code"]).upper()
            if code == "2" and x["kind"] == "ira":
                raise Unsupported(f"{name}: code 2 is an early IRA withdrawal with an exception to the federal penalty. Mississippi's instructions don't say if that counts as retirement income. The Department of Revenue can, at 601-923-7700.")
            if code in ("2", "7") and x["kind"] != "ira":
                key = "mississippi_plan_rules_met"
                if not isinstance(x.get(key), bool):
                    raise InputError(f"{name}: {key} is missing. Mississippi doesn't tax retirement income once someone has reached the plan's own retirement age or years of service. Had they? It's true for railroad retirement, a survivor's pension and a military pension. "
                                     "It's false for money taken from a plan before that, severance pay, and an annuity they bought that isn't a retirement plan.")
                exempt = x[key]
            else:
                exempt = code != "1"
            if not exempt:
                out[next(i for i, r in enumerate(ret["retirement_income"]) if r is x)] = taxed
        return out

    def owner(self, q, key, why):
        if q.get(key) not in OWNERS:
            raise InputError(f"{KEY}.{key} is missing. {why} {WHY_OWNER}")
        return q[key]

    def fund_interest(self, ret, q, x):
        """US government interest that came through funds."""
        funds = money(q.get("us_government_dividends")) if ret["dividends"] else 0
        if not funds:
            return
        owners = {r.get("owner") for r in ret["dividends"]}
        if len(owners) == 1:
            x.add("44", owners.pop(), -funds, "dividends")
        else:
            theirs = self.amount(q, "us_government_dividends_spouse", "The spouses own different funds. How much of us_government_dividends is the spouse's? Count half of a fund they own together.")
            if theirs > dollars(funds):
                raise InputError(f"{KEY}.us_government_dividends_spouse is more than us_government_dividends.")
            x.add("44", "spouse", -theirs)

    def gains(self, ret, fd, q):
        """{person: gain or loss}, adding up to Form 1040 line 7a. Each has their own, and they share the yearly limit on losses."""
        from engine import sale_row
        x, F, total = Spouse(), fd["f1040"], D(0)
        rows = [(r.get("owner"), dollars(money(r.get("capital_gain_distributions"))), f"dividends #{i}") for i, r in enumerate(ret["dividends"], 1)]
        for i, s in enumerate(ret["sales"], 1):
            _, row, proceeds, cost = sale_row(s, i, ret["tax_year"])
            rows.append((s.get("owner"), row["h"] if row else proceeds - cost, f"sales #{i}"))
        left = sum(dollars(money(ret["capital_loss_carryover"][k])) for k in ("short", "long"))
        if left:
            rows.append((self.owner(q, "loss_carryover_owner", "Whose stock losses were left over from last year?"), -left, ""))
        for who, amount, name in rows:
            x.add("40", who, amount, name)
            total += amount
        theirs = x.parts.get("40", D(0))
        own = {"taxpayer": total - theirs, "spouse": theirs}
        if total < F["7a"]:
            losses, room = -sum(v for v in own.values() if v < 0), F["7a"] - sum(v for v in own.values() if v > 0)
            own = {who: room * -v / losses if v < 0 else v for who, v in own.items()}
        return own

    def sold_here(self, ret, q):
        """A gain on a Mississippi company held over a year can be exempt. That takes the losses of two years each way, so it stops."""
        from engine import sale_row
        for i, s in enumerate(ret["sales"], 1):
            _, row, proceeds, cost = sale_row(s, i, ret["tax_year"])
            if s["term"] == "long" and (row["h"] if row else proceeds - cost) > 0 and not s.get("digital"):
                if self.yes(q, "sold_mississippi_company", "Did they sell stock or a share of a company that's organized in Mississippi, after holding it more than a year? Its yearly report says where it's incorporated."):
                    raise Unsupported("Mississippi doesn't tax some gains on its own companies (Code section 27-7-9(f)(10)). It depends on losses over five years, and this skill can't work that out.")
                return

    def income(self, ret, fd, q, wages, pensions):
        """({line: dollars}, Schedule B and N lines) for everyone together."""
        F, s1 = fd["f1040"], fd["s1"] or {}
        if any(h.get("16") for h in fd["hsa"].values()):
            raise Unsupported("Some health savings account money wasn't spent on medical care. Mississippi's law on those accounts has its own rules for that, and this skill doesn't have them.")
        bonds = dollars(sum((x for *_, x in self.other_bonds(ret, "Interest from bonds of Mississippi and its cities, counties and schools, or from Puerto Rico, Guam or the US Virgin Islands.")), D(0)))
        treasury = dollars(sum((money(x.get("us_treasury")) for x in fd["interest"]), D(0)))
        S = {"B1": F["2b"] + F["2a"], "B2": treasury + F["2a"] - bonds, "B4": F["3b"], "B5": self.government_interest(fd, q) - treasury, "N4": F["1e"], "N5": s1.get("8v", 0)}
        S["B3"], S["B6"], S["N10"] = S["B1"] - S["B2"], S["B4"] - S["B5"], S["N4"] + S["N5"]
        return {"38": sum(n for _, n, _ in wages), "39": s1.get("3", 0), "40": F["7a"], "43": S["B3"], "44": S["B6"], "46": sum(pensions.values()), "47": s1.get("7", 0), "48": S["N10"]}, S

    def whose(self, ret, fd, q, wages, pensions):
        """(the spouse's part of each income line, whether both spouses had income). Raises InputError when a question is needed first."""
        x, benefits, got = Spouse(), fd["f1040"]["1e"], dict.fromkeys(OWNERS, D(0))

        def add(line, who, amount, name=""):
            x.add(line, who, amount, name)
            if who in got and amount > 0:
                got[who] += D(amount)
        for w, here, _ in wages:
            add("38", w["owner"], here)
            if benefits and money(w.get("box10")):
                add("48", w["owner"], benefits)
                benefits = 0
        for c in fd["sc"]:
            x.add("39", c["owner"], c["31"])
            got[c["owner"]] += c["1"]
        for who, amount in self.gains(ret, fd, q).items():
            add("40", who, amount)
        for i, r in enumerate(ret["interest"], 1):
            add("43", r.get("owner"), money(r.get("amount")) - money(r.get("us_treasury")), f"interest #{i}")
        for r, name, taxed in self.other_bonds(ret, ""):
            add("43", r.get("owner"), taxed, name)
        for i, r in enumerate(ret["dividends"], 1):
            add("44", r.get("owner"), money(r.get("ordinary")), f"dividends #{i}")
        self.fund_interest(ret, q, x)
        for i, taxed in pensions.items():
            add("46", ret["retirement_income"][i]["owner"], taxed)
        for r in ret["unemployment"]:
            add("47", r["owner"], money(r["amount"]) - money(r.get("repaid")))
        for i, r in enumerate(ret["digital_income"], 1):
            add("48", r.get("owner"), money(r.get("amount")), f"digital_income #{i}")
        return {k: dollars(v) for k, v in x.parts.items()}, all(got[who] + got["joint"] > 0 for who in ("taxpayer", "spouse"))

    def adjustments(self, ret, fd, q, wages, status, data, notes):
        """{line: {person: dollars}}"""
        people, s1, r = fd["people"], fd["s1"] or {}, data
        guard = self.by_person(q, "national_guard_pay", people, "Drill, annual training and state active duty pay in box 1 of a W-2, for the National Guard or the Reserves. Mississippi doesn't tax the first part of it. Pay for a full-time Guard job doesn't count.")
        for who, n in guard.items():
            if n > sum(here for w, here, _ in wages if w["owner"] == who):
                raise InputError(f"{KEY}.national_guard_pay is more than all the wages of the {who}.")
        out = {"55": {who: min(n, r["national_guard_most"]) for who, n in guard.items()},
               "56": self.by_person(q, "mpact", people, "What they paid the state in the year on a Mississippi prepaid tuition contract (MPACT).")}
        macs, room = self.by_person(q, "macs", people, "What they put into Mississippi college savings accounts (MACS) for the year. Money added by April 15 can count."), r["macs_most"]["married" if status == "married" else "single"]
        out["57"], out["64"] = self.capped(macs, room), {}
        able = self.by_person(q, "able_savings", people, "What they put into a Mississippi ABLE account, for someone with a disability, for the year.")
        out["64"] = self.capped(able, r["able_most"])
        if sum(able.values()) > r["able_most"]:
            notes.append(f"Mississippi: only ${r['able_most']:,} of their ABLE deposits is deducted, the yearly limit for one account. If the money went into accounts for two people, more may count. The Department of Revenue can say, at 601-923-7700.")
        home = self.by_person(q, "first_time_home_savings", people, "What they put into a first-time home buyer savings account. If a couple owns it together, put half under each.", r["first_time_home_most"])
        interest = self.by_person(q, "first_time_home_interest", people, "") if q.get("first_time_home_interest") else {}
        out["62"] = {who: home.get(who, 0) + interest.get(who, 0) for who in people}
        out["50"] = {who: dollars(money(p.get("traditional"))) for who, p in (ret["adjustments"].get("ira") or {}).items()} if s1.get("20") else {}
        if sum(out["50"].values()) != s1.get("20", 0):
            raise Unsupported("The IRA deduction on the federal return isn't the same as what each person put in, so Mississippi's columns can't be worked out.")
        out["59"] = {who: h["13"] for who, h in fd["hsa"].items()}
        out["61"] = {who: se["13"] for who, se in fd["se"].items()}
        missed = [n for n, k in (("student loan interest", "21"), ("teacher costs", "11")) if s1.get(k)]
        if missed:
            notes.append(f"Mississippi has no deduction for {' or '.join(missed)}, so it isn't on that return.")
        return out

    @staticmethod
    def capped(put, room):
        """Each person's amount, with one limit for the two together."""
        out = {}
        for who, n in put.items():
            out[who] = min(n, room)
            room -= out[who]
        return out

    # ------------------------------------------------ deductions, tax and credits

    def itemized(self, fd, q, data):
        """Schedule A on Form 80-108. Someone can itemize here even with the federal standard deduction."""
        if not self.yes(q, "all_deductions_listed", "Is everything they could itemize in itemized_deductions: mortgage interest, property tax, gifts to charity and medical bills? Mississippi's standard deduction is small, so many people itemize there and not on the federal return."):
            raise InputError(f"{KEY}.all_deductions_listed is false. Put all their mortgage interest, property tax, gifts to charity and medical bills in itemized_deductions first. Mississippi's standard deduction is small.")
        sa, agi = fd["sa"], fd["f1040"]["11a"]
        S = {"A1": agi}
        if sa["1"]:
            S["A2a"], S["A2b"] = sa["1"], percent(max(0, agi), data["medical_floor_percent"])
            S["A2c"] = max(0, S["A2a"] - S["A2b"])
        S["A3a"] = sa["7"]
        S["A3b"] = min(sa["5a"], S["A3a"])
        S["A3c"] = S["A3a"] - S["A3b"]
        S["A4"], S["A5"] = sa["10"], sa["14"]
        S["A8"] = S.get("A2c", 0) + S["A3c"] + S["A4"] + S["A5"]
        return S

    @staticmethod
    def tax(a, b, data):
        """The Schedule of Tax Computation, page 27. a and b are line 16. b is None with one column."""
        free, T = data["not_taxed"], {}
        if b is not None and (a < 0) != (b < 0):          # page 7: a column below zero lowers the other, and they share one untaxed part
            a, b = a + b, None
            T["net"] = a
        T["1A"], T["1B"] = min(max(0, a), free), min(max(0, b or 0), free)
        T["2A"], T["2B"] = max(0, a) - T["1A"], max(0, b or 0) - T["1B"]
        T["1"], T["2"] = T["1A"] + T["1B"], T["2A"] + T["2B"]
        T["4"] = percent(T["2"], data["tax_percent"])
        return T

    def split(self, a, b, deduct, exempt, data):
        """((deduction, exemption) for column A, and for column B). They can divide both any way they like, so this finds the lowest tax. Halves, if nothing beats that."""
        whole, free = deduct + exempt, data["not_taxed"]
        tries = [whole // 2, *(max(0, min(whole, n)) for n in (a - free, whole - (b - free), a, whole - b)), whole, 0]
        best = min(tries, key=lambda n: self.tax(a - n, b - (whole - n), data)["2"])
        mine = deduct // 2 if best == whole // 2 else min(deduct, best)
        return (mine, best - mine), (deduct - mine, exempt - (best - mine))

    def credits(self, ret, fd, q, tax, data, notes):
        """({Form 80-401 line: amount}, the adopted children). Credits that can't wait go first."""
        S, room, F = {}, tax, fd["f1040"]
        care, ltc, adopt = data["dependent_care_credit"], data["long_term_care_credit"], data["adoption_credit"]
        earned = {"44": percent((fd["s3"] or {}).get("2", 0), care["percent"]) if F["11a"] <= care["income_most"] else 0, "27": 0}
        for i, x in enumerate(self.rows(q, "long_term_care_premiums", "Premiums they paid in the year for long-term care insurance, one entry for each policy: [{\"insurer\": \"Example Life\", \"paid\": 900}]."), 1):
            name = f"{KEY}.long_term_care_premiums #{i}"
            if not x.get("insurer") or x.get("paid") is None:
                raise InputError(f"{name}: insurer or paid is missing.")
            earned["27"] += min(percent(money(x["paid"], name), ltc["percent"]), ltc["most_each"])
        for code, n in earned.items():
            if n:
                S[f"{code}B"], S[f"{code}E"] = n, min(n, room)
                S[f"{code}F"] = n - S[f"{code}E"]
                room -= S[f"{code}E"]

        year, new, children = ret["tax_year"], 0, []
        for i, x in enumerate(self.rows(q, "adoptions", "Children they adopted under Mississippi law, if the adoption became final in the year and the child is their dependent: [{\"who\": \"dependent 1\", \"costs\": 4000, \"lived_in_mississippi\": true}]."), 1):
            name = f"{KEY}.adoptions #{i}"
            if x.get("who") not in [f"dependent {n}" for n in range(1, len(fd["deps"]) + 1)] or x["who"] in children:
                raise InputError(f"{name}: who has to be one of their dependents, like \"dependent 1\", once each. Mississippi only gives this credit for a child they claim.")
            if x.get("costs") is None:
                raise InputError(f"{name}: costs is missing. It's what they paid for the adoption, like agency, court and lawyer fees, less anything someone paid back. Enter 0 if none.")
            here = flag(x, "lived_in_mississippi", name)
            most, cost = adopt["from_mississippi" if here else "from_elsewhere"], dollars(money(x["costs"], name))
            children.append(x["who"])
            new += min(cost, most)
            if here and cost < most:
                notes.append(f"Mississippi: the adoption credit here is what they paid, ${cost:,}. The booklet says \"up to\" ${most:,} for a child who lived in Mississippi. The law (Code section 27-7-22.32) reads like the full ${most:,}, whatever it cost. "
                             "They can ask the Department of Revenue, 601-923-7700, and amend if it agrees.")
        if children:
            notes.append("The IRS has an adoption credit too, on Form 8839. This skill doesn't do it, so it isn't on the federal return.")
        old, years = q.get("adoption_credit_left_over"), [str(year - n) for n in range(adopt["years_kept"], 0, -1)]
        if not isinstance(old, dict) or set(old) - set(years):
            raise InputError(f"{KEY}.adoption_credit_left_over is missing or has a year that's too old. It's adoption credit they couldn't use before, from last year's Form 80-401. Answer by the year it came from, {years[0]} to {years[-1]}, like {{\"{years[-1]}\": 900}}, or {{}} if none.")
        left = {y: dollars(money(old.get(y), f"{KEY}.adoption_credit_left_over")) for y in years}
        left[str(year)] = new
        if any(left.values()):
            S["25B"], S["25D"], S["25E"] = new, sum(left.values()) - new, 0
            for y in left:
                used = min(left[y], room)
                S["25E"], room, left[y] = S["25E"] + used, room - used, left[y] - used
            S["25F"] = left.pop(years[0])
            S["25G"] = sum(left.values())
            if S["25G"]:
                notes.append("Mississippi: adoption credit left for next year, by the year it came from: " + ", ".join(f"${n:,} from {y}" for y, n in left.items() if n) + ". Keep Form 80-401.")
        if S:
            S["1"], S["2"] = sum(S.get(f"{code}E", 0) for code in CODES), S.get("25G", 0)
        return S, children

    @staticmethod
    def rows(q, key, why):
        x = q.get(key)
        if not isinstance(x, list) or any(not isinstance(r, dict) for r in x):
            raise InputError(f"{KEY}.{key} is missing. {why} Use [] if none.")
        return x

    # ------------------------------------------------ the return

    def compute(self, ret, fd, q, data, notes):
        people = fd["people"]
        self.stop_on(q, taxed_by_another_state="Another state taxed some of their income, so the return needs Mississippi's credit for tax paid to another state (Form 80-160). This skill doesn't do that yet.",
                     other_adjustments="They have something this skill's Mississippi return doesn't handle yet. references/states/ms.md lists what that covers.",
                     other_credits="They have a Mississippi credit this skill doesn't do yet. Charity credits need the state's approval first, and the others are for businesses and land.")
        status, county = self.filing_status(fd, q), self.county(q, data)
        r, wages, pensions = data["filing"][status], self.pay(fd), self.pensions(ret, fd)
        self.sold_here(ret, q)
        whole, S = self.income(ret, fd, q, wages, pensions)
        less = self.adjustments(ret, fd, q, wages, status, data, notes)

        # Lines 7 to 12, and the deduction
        cutoff, L = date.fromisoformat(data["born_before_for_65"]), {"7": len(fd["deps"])}
        boxes = {f"{k}_{who}": yes for who, p in people.items() for k, yes in (("older", p["_born"] < cutoff), ("blind", bool(p["blind"])))}
        L["8"] = sum(boxes.values())
        L["9"] = L["7"] + L["8"]
        L["10"], L["11"] = L["9"] * data["extra_exemption"], r["exemption"]
        L["12"] = L["10"] + L["11"]
        A = self.itemized(fd, q, data)
        itemizes = A["A8"] > r["deduction"]
        deduct = A["A8"] if itemizes else r["deduction"]

        # One column. Then two, when both have income and there's tax to lower
        def column(money_in, money_out):
            C = {**{k: money_in.get(k, 0) for k in INCOME}, "49": sum(money_in.values()), **{k: money_out.get(k, 0) for k in LESS}, "65": sum(money_out.values())}
            C["66"] = C["13"] = C["49"] - C["65"]
            return C
        cols = {"A": column(whole, {k: sum(x.values()) for k, x in less.items()})}
        parts, T = {"A": (deduct, L["12"])}, self.tax(cols["A"]["66"] - deduct - L["12"], None, data)
        if status == "married" and T["4"]:
            theirs, both = self.whose(ret, fd, q, wages, pensions)
            if both:
                alone = T["4"]
                cols = {"A": column({k: n - theirs.get(k, 0) for k, n in whole.items()}, {k: x.get("taxpayer", 0) for k, x in less.items()}),
                        "B": column({k: theirs.get(k, 0) for k in whole}, {k: x.get("spouse", 0) for k, x in less.items()})}
                parts["A"], parts["B"] = self.split(cols["A"]["66"], cols["B"]["66"], deduct, L["12"], data)
                T = self.tax(*(cols[c]["66"] - sum(parts[c]) for c in "AB"), data)
                if T["4"] < alone:
                    notes.append(f"Mississippi: both spouses have income, so each has a column on one combined return. That saves ${alone - T['4']:,}, because each gets income that isn't taxed. The deductions and exemptions are split the way that gives the lowest tax.")
        for c, C in cols.items():
            C["14"], C["15"] = parts[c]
            C["16"] = C["13"] - C["14"] - C["15"]
            L.update({f"{k}{c}": n for k, n in C.items()})

        # The rest of page 1
        L["17"] = T["4"]
        K, children = self.credits(ret, fd, q, L["17"], data, notes)
        L["19"] = K.get("1", 0)
        L["20"] = L["17"] - L["19"]
        L["21"] = self.untaxed_purchases(q, data)
        L["23"] = L["20"] + L["21"]
        slips = self.slips(ret, fd, wages, pensions)
        L["24"] = sum(x["tax"] for x in slips)
        L["25"] = self.estimated(ret) + self.last_years_credit(q, "It's line 32 of last year's Form 80-105.") + self.extension(q)
        L["28"] = L["24"] + L["25"]
        L["29"] = L["31"] = max(0, L["28"] - L["23"])
        L["35"] = L["37"] = max(0, L["23"] - L["28"])
        gifts = self.donations(q, L["31"], data)
        L["33"] = S["gifts"] = sum(gifts.values())
        L["34"] = L["31"] - L["33"]

        if itemizes and fd["sa"]["5d"] > fd["sa"]["7"]:
            notes.append(f"Mississippi: their state and local taxes are over the federal limit of ${fd['sa']['7']:,}. Form 80-108 takes state income tax off after that limit, so this return does too. If the state agrees that it comes off first, they'd owe less. The Department of Revenue can say, at 601-923-7700.")
        if status == "single" and fd["status"] in ("hoh", "qss"):
            notes.append("Mississippi: they file as single there. A head of family needs a dependent who lived with them all year.")
        u = data["underpayment"]
        if L["20"] > u["tax_over"] and L["24"] * 100 < L["20"] * u["percent"]:
            notes.append(f"Mississippi may charge interest, because less than {u['percent']}% of the tax was taken out of their pay. It isn't on this return, and the state can bill them. Form 80-320 shows how it's figured, and estimated payments made on time lower it.")
        S = {**S, **gifts, **(A if itemizes else {})}
        cover = [("Mississippi adjusted gross income (line 13)", L["13A"] + L.get("13B", 0)), ("Mississippi income tax (line 20)", L["20"])]
        cover += [(n, L[k]) for n, k in (("Use tax (line 21)", "21"), ("Tax withheld (line 24)", "24"), ("Other payments (line 25)", "25"), ("Donations (line 33)", "33")) if L[k]]
        V = {MAIN: L, A108: S, TAX: T, CREDITS: K, SLIPS: {"income": sum(x["income"] for x in slips), "tax": L["24"]}}
        return {"refund": L["34"], "owed": L["37"], "cover": cover, "sheets": line_sheets(LABELS, V, ALWAYS), "V": V, "filing": r["box"], "county": county, "boxes": boxes, "slips": slips, "children": children,
                "two": "B" in cols, "itemized": itemizes}

    def untaxed_purchases(self, q, data):
        if q.get("use_tax") is None or q["use_tax"] == "table":
            raise InputError(f"{KEY}.use_tax is missing. It's tax on things bought from other states or online without any sales tax, at {data['use_tax_percent']}% of the price. Mississippi has no table for it. Enter the tax, or 0 if none.")
        return dollars(money(q["use_tax"], f"{KEY}.use_tax"))

    def donations(self, q, refund, data):
        given = q.get("donations") or {}
        if not isinstance(given, dict) or set(given) - set(FUNDS):
            raise InputError(f"{KEY}.donations is by fund: {', '.join(FUNDS)}.")
        out = {k: dollars(money(x, f"{KEY}.donations")) for k, x in given.items() if money(x)}
        if any(money(given[k]) < data["smallest_donation"] for k in out):
            raise InputError(f"{KEY}.donations: each gift has to be at least ${data['smallest_donation']}.")
        if sum(out.values()) > refund:
            raise InputError(f"{KEY}.donations come out of the refund, and the refund is only ${refund:,}.")
        return out

    def slips(self, ret, fd, wages, pensions):
        """What goes on Form 80-107: every W-2, each 1099 with income Mississippi taxes as a pension or unemployment, and any other with Mississippi tax taken out."""
        if any(money(x.get(f"{KEY}_withheld")) for x in ret["ssa_1099"]):
            raise InputError(f"Mississippi tax isn't withheld from Social Security. Check {KEY}_withheld on the SSA-1099.")
        out = [{"kind": "W-2", "who": w["owner"], "payer": w["employer"], "address": w.get("employer_address"), "income": here, "tax": tax, "code": "", "w2": w} for w, here, tax in wages]
        for section, box in (("retirement_income", None), ("unemployment", "amount"), ("interest", "amount"), ("dividends", "ordinary")):
            for i, x in enumerate(ret[section]):
                tax = dollars(money(x.get(f"{KEY}_withheld")))
                income = pensions.get(i, 0) if section == "retirement_income" else dollars(money(x.get(box)) - money(x.get("repaid")) - money(x.get("us_treasury")))
                if tax or income and section in ("retirement_income", "unemployment"):
                    out.append({"kind": "1099", "who": "spouse" if x.get("owner") == "spouse" else "taxpayer", "payer": x.get("payer") or "", "address": None, "income": income, "tax": tax, "code": str(x.get("code") or "").upper()})
        return out

    # ------------------------------------------------ the packet

    def forms(self, ret, fd, st, private, folder):
        V, L, people, a = st["V"], st["V"][MAIN], fd["people"], ret["address"]
        you, sp = people["taxpayer"], people.get("spouse")
        me = private.get("taxpayer_ssn") or ""
        phone = "".join(c for c in str(you.get("phone") or "") if c.isdigit())
        head = {"first": you["first"], "mi": you.get("middle_initial"), "last": surname(you), "ssn": me, "street": " ".join(str(t) for t in (a["street"], a.get("apt") and f"Apt {a['apt']}") if t), "city": a["city"], "state": a["state"], "zip": str(a["zip"])[:5]}
        if sp:
            head.update({"sp_first": sp["first"], "sp_mi": sp.get("middle_initial"), "sp_last": surname(sp), "sp_ssn": private.get("spouse_ssn")})
        name = {"name": full_name(you), "ssn": me}
        numbers = private.get("dependent_ssns") or []
        kids = {}
        for i, d in enumerate(fd["deps"], 1):
            kids.update({f"kid_name{i}": full_name(d), f"kid_kin{i}": relationship(d.get("relationship")), f"kid_ssn{i}": numbers[i - 1] if i <= len(numbers) else ""})
        zeros = ("17", "20", "23", "28", *(f"{n}{c}" for n in (13, 14, 15, 16, 49, 66) for c in ("AB" if st["two"] else "A")))
        v = {**lines({k: n for k, n in L.items() if k != "8"}, zeros), **head, "county": st["county"], f"filing{st['filing']}": True, **st["boxes"], **kids, "phone": f"{phone[:3]}-{phone[3:6]}-{phone[6:]}" if len(phone) == 10 else "", "refund": L["34"] or None}
        if L["34"] and private.get("routing"):
            v.update(self.bank_values(private), deposit_amount=L["34"])
        out = [(MAIN, self.fill(folder, st, "80-105", v))]
        some = [st["slips"][i:i + 4] for i in range(0, len(st["slips"]), 4)]
        if some:
            out.append((SLIPS, [p for four in some for p in self.fill(folder, st, "80-107", {"name": name["name"], **self.slip_boxes(four, fd, private)})]))
        S = lines(V[A108])
        if S:
            S.update({f"{k} what": text for k, text in (("N4", "Taxable dependent care benefits"), ("N5", "Digital asset rewards")) if k in S})
            pages = self.fill(folder, st, "80-108", {**S, **name})
            out.append((A108, pages if "N10" in S else pages[:1]))
        if V[CREDITS]:
            out.append((CREDITS, self.fill(folder, st, "80-401", self.credit_boxes(V[CREDITS], st["children"], me, private))[:1]))
        if st["itemized"] and not fd["itemized"]:
            out.append((SCHEDULE_A_COPY, None))
        out.append((FEDERAL_COPY, None))
        if L["37"]:
            year = str(ret["tax_year"])
            out.append((VOUCHER, self.fill(folder, st, "80-106", {**head, "return_payment": True, "individual": True, "amount": L["37"], "from_month": "01", "from_day": "01", "from_year": year, "to_month": "12", "to_day": "31", "to_year": year})))
        return out

    def slip_boxes(self, slips, fd, private):
        v = {}
        for n, x in enumerate(slips, 1):
            at = ADDRESS.match(str(x["address"] or "").strip())
            v.update({f"{'w2_' if x['kind'] == 'W-2' else '1099_'}{n}": True, f"code{n}": x["code"], f"who{n}": full_name(fd["people"][x["who"]]), f"ssn{n}": anyone_ssn(x["who"], private), f"income{n}": x["income"], f"tax{n}": x["tax"],
                      f"payer{n}": x["payer"], f"id{n}": self.employer_id(fd, private, x["w2"]).replace("-", "") if "w2" in x else ""})
            if at:
                v.update({f"{k}{n}": text for k, text in zip(("street", "city", "state", "zip"), at.groups())})
        return v

    @staticmethod
    def credit_boxes(K, children, me, private):
        v, n = {"ssn": me, "1": K["1"], "2": K["2"] or None}, 0
        for code in CODES:
            if f"{code}E" in K:
                n += 1
                v.update({f"A{n}": code, **{f"{c}{n}": K.get(f"{code}{c}") or (0 if c == "E" else None) for c in "BDEFG"}})
        v.update({f"child{i}": anyone_ssn(who, private) for i, who in enumerate(children[:2], 1)})
        return v

    def filing(self, ret, fd, st, private):
        V, data = st["V"], st["data"]
        write, attach = [], []
        blanks = [x for x in st["slips"] if x["kind"] == "1099" or not ADDRESS.match(str(x["address"] or "").strip())]
        if blanks or any("w2" in x and not self.employer_id(fd, private, x["w2"]) for x in st["slips"]):
            write.append(("Finish Form 80-107.", "Copy any tax ID number or address that's blank from the W-2 or 1099."))
        if len(st["children"]) > 2:
            write.append(("Add the other adopted children's Social Security numbers", "on a sheet of paper, for line 3 of Form 80-401."))
        slips = "W-2s" + (" and the 1099s listed on Form 80-107" if any(x["kind"] == "1099" for x in st["slips"]) else "")
        attach.append((f"Staple the {slips} to the back of the return." if st["slips"] else "Staple the pages together.", "Keep staples away from the barcode at the top of each form."))
        if V[CREDITS].get("25B"):
            attach.append(("Keep the adoption papers and receipts.", "The state can ask for them."))
        return {"write": write, "attach": attach, "sign": "Form 80-105, at the bottom of page 3",
                "print": "Use plain white letter paper, one side only, and black ink. Mail the pages you print, because Mississippi doesn't take photocopies.",
                "ssn_where": "They go on every page of Form 80-105, and at the top of the other Mississippi forms. Form 80-107 has a box for each W-2.",
                "bank_where": "on Form 80-105, page 3, line a. Also write your refund in the box beside them, check \"Direct Deposit Request\" on page 1," if V[MAIN]["34"] else "",
                "stack": "Cut the voucher off the bottom of Form 80-106. It and the check go on top, without a staple." if V[MAIN]["37"] else "",
                "pay": "The easiest way is online at tap.dor.ms.gov, without an account. Then leave out Form 80-106. To pay by check, make it out to \"Department of Revenue\", write your Social Security number on it, and put it with Form 80-106.",
                "address": data["mail"]["refund" if V[MAIN]["34"] else "other"],
                "online": "After Winter Storm Fern, everyone who lives in Mississippi had until June 8, 2026 to file and pay (Notice 80-26-001). If a penalty notice comes anyway, call 601-923-7700."}
