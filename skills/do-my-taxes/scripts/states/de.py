"""Delaware: Form PIT-RES with PIT-RSS (schedules) and PIT-RSA (itemized deductions). Rules and pages are cited in references/states/de.md and the data file's sources."""
import io
from decimal import Decimal as D

from pypdf import PdfReader
from reportlab.pdfgen import canvas

import pdfkit
from common import InputError, Unsupported, dollars, flag, money
from names import child_ssn, full_name, ssn, surname
from states.base import FEDERAL_COPY, State, line_sheets, percent

KEY = "delaware"
KINDS = ("pension", "military", "railroad", "plan", "other")
SHOW_ZERO = ("1", "4", "10", "12", "23", "24", "26", "33")
ROWS = 11           # W-2s and 1099s on one page of Schedule IV
NAMES = {
    "1": "Federal adjusted gross income", "2": "Interest from other states' bonds", "4": "Income with additions", "5": "US government interest", "6": "Pension and retirement exclusion", "7": "Delaware refund in federal income",
    "8a": "Social Security, railroad retirement and retirement money spent on college", "8b": "Delaware college savings and ABLE deposits", "9": "Total subtractions", "10": "Income after subtractions", "11": "Exclusion for people 60 or older, or disabled",
    "12": "Delaware adjusted gross income", "13": "Itemized deductions from PIT-RSA", "15": "Driving for charity", "16": "Union dues", "17": "Itemized deductions with those added", "19": "Net itemized deductions", "20": "Deduction", "21": "Additional standard deduction",
    "22": "Total deductions", "23": "Taxable income", "24": "Tax", "26": "Total tax", "27a": "Personal credits", "27b": "Personal credits for 60 or older", "29": "Volunteer firefighter credit", "31": "Child care credit", "32": "Credits that only lower tax",
    "33": "Tax after credits", "34": "Earned income credit", "35": "Delaware tax withheld", "36": "Estimated and extension payments", "40": "Total payments", "41": "Balance due", "42": "Overpaid"}
LABELS = {
    "Form PIT-RES": {**{f"{k}{at}": label + more for k, label in NAMES.items() for at, more in ((" spouse", ", spouse"), ("", "")) if k + at != "36 spouse"}, "46": "Net balance due", "47": "Net refund"},
    "Form PIT-RSS": {"12": "Delaware tax left after other credits", "13": "Federal earned income credit", "14": "The part that can be paid in cash", "15": "The part that can only lower tax", "16": "Refundable earned income credit", "17": "Nonrefundable earned income credit"},
    "Form PIT-RSA": {
        "1": "Medical and dental costs", "2": "Federal adjusted gross income", "3": "Medical costs that don't count", "4": "Medical deduction", "5a": "Income taxes that aren't Delaware's", "5b": "Sales tax", "5c": "Real estate tax", "5d": "Personal property tax", "5e": "State and local taxes",
        "5f": "State and local taxes after the limit", "6": "Foreign income tax", "7": "Taxes", "8a": "Mortgage interest on Form 1098", "8c": "Points not on Form 1098", "8e": "Mortgage interest and points", "10": "Interest", "11": "Gifts by cash or check", "12": "Other gifts", "14": "Gifts to charity",
        "17a": "Total itemized deductions", "17b spouse": "The spouse's part", "17b you": "Your part"},
    "Line 6 worksheet": {f"{k}{at}": label + more for k, label in (("1", "Pension"), ("2", "Other retirement income that counts"), ("4", "Pension and retirement exclusion")) for at, more in ((" spouse", ", spouse"), ("", ""))},
    "Filing status choice": {"2": "Tax after credits on a joint return", "4": "Tax after credits in two columns"},
}
BOX = {"1": "4", "2": "0", "3": "1", "4": "2", "5": "3"}        # what the form calls its filing status boxes


def _res():
    """PIT-RES. B1 is line 1, column B."""
    m = {"ssn": "taxPayerID", "sp_ssn": "spouseTaxpayerID", "first": "firstName", "mi": "middleInitial", "last": "lastName", "suffix": "suffix", "sp_first": "spouseFirstName", "sp_mi": "spouseMiddleInitial", "sp_last": "spouseLastName", "sp_suffix": "spouseSuffix",
         "street": "homeAddress", "city": "city", "state": "state", "zip": "zip", "listed": "PITRES_ClaimDependent/X", "name": "tpName", "id": "tpID", "standard": "ln20DeductionType/0", "itemized": "ln20DeductionType/1",
         "military A": "ln06SpouseMP/X", "military B": "ln06SelfMP/X", "529 A": "ln08bSpouse529/X", "529 B": "ln08bSelf529/X", "able A": "ln08bSpouseABLE/X", "able B": "ln08bSelfABLE/X",
         "65 A": "ln21ColAover65/Yes", "65 B": "ln21ColBover65/Yes", "blind A": "ln21ColAblind/Yes", "blind B": "ln21ColBblind/Yes", "exemptions": "ln27aNoOfExemptions", "exemptions A": "ln27aNoOfExemptionsColA", "exemptions B": "ln27aNoOfExemptionsColB",
         "60 A": "ln27bChkBoxSpouseOver65/Yes", "60 B": "ln27bChkBoxSelfOver65/Yes", "how many 60": "ln27bnumberBoxesChecked", "company A": "ln29SpouseFirefighter", "company B": "ln29SelfFirefighter",
         "refundable": "eitcRefundable/0", "nonrefundable": "eitcRefundable/1", "checking": "directDepositType/0", "savings": "directDepositType/1", "routing": "directDepositRoutingNum", "account": "directDepositAcctNum", "us_bank": "foreignAccount/1",
         "phone": "homePhone", "email": "emailAddress", "B46": "ln46ColB", "B47": "ln47ColB", **{f"status {n}": f"filingStatusRadio/{x}" for n, x in BOX.items()}}
    for k in NAMES:
        n = "08" if k == "8a" else k.rjust(3 if k[-1].isalpha() else 2, "0")
        m.update({f"{c}{k}": f"ln{n}Col{c}" for c in "AB"})
    return m


def _rss():
    m = {"name": "PIT-RSS_TaxpayerName", "id": "PIT-RSS_TaxpayerID", **{str(n): f"PIT-RSS_{box}" for n, box in ((12, "0150"), (13, "0160"), (14, "0170"), (15, "0180"), (16, "0190"), (17, "0195"))}}
    for i in (1, 2, 3):
        m.update({f"first{i}": f"PIT-RSS_0070-{i}", f"last{i}": f"PIT-RSS_0080-{i}", f"ssn{i}": f"PIT-RSS_0090-{i}", f"dob{i}": f"PIT-RSS_0100-{i}",
                  **{f"{k}{i} {x}": f"ln{n}Child{i}/{o}" for k, n in (("student", 10), ("disabled", 11)) for x, o in (("yes", 0), ("no", 1))}})
    for i in range(1, ROWS + 1):
        m.update({f"W-2 {i}": f"Sch4RadioLn{i:02}/0", f"1099-R {i}": f"Sch4RadioLn{i:02}/1", f"taxpayer {i}": f"sch4TPSpouse{i:02}/0", f"spouse {i}": f"sch4TPSpouse{i:02}/1",
                  **{f"{k} {i}": f"PIT-RSS_{n}-{i}" for k, n in (("employer", "0510"), ("ein", "0520"), ("state", "0530"), ("wages", "0540"), ("held", "0550"))}})
    return m


MAPS = {
    "pit-res": _res(), "pit-rss": _rss(),
    "pit-rsa": {"name": "PIT_RSA_0000", "id": "PIT_RSA_0010", "sales tax": "ln05bChk/X", "what 6": "ln06Desc", "less than standard": "ln18Chk/X", "17a": "ln17a", "17b spouse": "ln17bA", "17b you": "ln17bB",
                **{k: f"ln{k.rjust(3 if k[-1].isalpha() else 2, '0')}" for k in ("1", "2", "3", "4", "5a", "5b", "5c", "5d", "5e", "5f", "6", "7", "8a", "8c", "8e", "10", "11", "12", "14")}},
}


def tax(income, data):
    """The printed table under $60,000, and the schedule from there. Each row of the table has the tax on the middle of its 50 dollars."""
    income, table = max(0, income), data["tax_table"]
    if income < table["below"]:
        income = income - income % table["row"] + D(table["row"]) / 2
    b = next(b for b in data["brackets"] if income >= b["over"])
    return dollars(b["base"] + (income - b["over"]) * D(str(b["percent"])) / 100)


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
            raise InputError(f"{name}: owner is missing. Delaware lets a couple work out their tax apart on one form, which is often cheaper. Use taxpayer, spouse, or joint if they own it together.")

    def of(self, who):
        """Rounded, for one column. The taxpayer's is what's left of the total, so the two columns always add up to it."""
        whole = dollars(sum(self.values()))
        if len(who) == len(self):
            return whole
        return dollars(self["spouse"]) if who == ["spouse"] else whole - dollars(self["spouse"])


class Delaware(State):
    CODE, NAME, KEY, AGENCY = "DE", "Delaware", KEY, "Delaware Division of Revenue"
    MAPS = MAPS
    WRITE = str             # the form's own boxes write 1234 and -500
    OPTIONAL = ("extension_payment", "state_refund_from", "three_years_in_delaware", "disabled", "retirement_money_for_college", "listed_as_dependent", "charity_miles", "union_dues", "itemized_split", "other_income_tax_not_delaware",
                "us_government_dividends", "us_government_dividends_spouse", "loss_carryover_owner", "student_loan_owner")

    # ------------------------------------------------ whose income

    def income(self, ret, fd, q, taxed):
        """({person: federal adjusted gross income}, {person: stock gains}, {person: earned income})"""
        from engine import sale_row
        F, s1, people = fd["f1040"], fd["s1"] or {}, fd["people"]
        x, earned, gains = Shares(people), Shares(people), Shares(people)
        benefits = F["1e"]
        for w in fd["w2s"]:
            pay = money(w["box1"])
            if benefits and money(w.get("box10")):
                pay, benefits = pay + benefits, 0
            x.add(w["owner"], pay)
            earned.add(w["owner"], pay)
        for c in fd["sc"]:
            x.add(c["owner"], c["31"])
        for who in people:              # a business loss doesn't lower the pay that's tested for line 11
            earned.add(who, max(0, sum(c["31"] for c in fd["sc"] if c["owner"] == who)))
        for section, key in (("interest", "amount"), ("dividends", "ordinary"), ("digital_income", "amount")):
            for i, r in enumerate(ret[section], 1):
                x.add(r.get("owner"), money(r.get(key)), f"{section} #{i}")

        left = sum(dollars(money(ret["capital_loss_carryover"][k])) for k in ("short", "long"))
        for i, r in enumerate(ret["dividends"], 1):
            gains.add(r.get("owner"), dollars(money(r.get("capital_gain_distributions"))), f"dividends #{i}")
        for i, s in enumerate(ret["sales"], 1):
            _, row, proceeds, cost = sale_row(s, i, ret["tax_year"])
            gains.add(s.get("owner"), row["h"] if row else proceeds - cost, f"sales #{i}")
        if left:
            if len(people) == 2 and q.get("loss_carryover_owner") not in ("taxpayer", "spouse", "joint"):
                raise InputError(f"{KEY}.loss_carryover_owner is missing. Whose stock losses were left over from last year? Use taxpayer, spouse or joint.")
            gains.add(q.get("loss_carryover_owner"), -left)
        own, allowed = dict(gains), F["7a"]
        if sum(own.values()) < allowed:             # the yearly limit on losses belongs to whoever had them
            losses, room = -sum(v for v in own.values() if v < 0), allowed - sum(v for v in own.values() if v > 0)
            own = {who: room * -v / losses if v < 0 else v for who, v in own.items()}

        asked = ret["adjustments"]
        parts = [*own.items(), *((r["owner"], n) for r, _, n in taxed), *((who, -se["13"]) for who, se in fd["se"].items()), *((who, h.get("16", 0) - h["13"]) for who, h in fd["hsa"].items())]
        parts += [(who, -min(money(paid), D(fd["data"]["educator_limit"]))) for who, paid in (asked.get("educator_expenses") or {}).items()]
        parts += [(r["owner"], money(r["amount"]) - money(r.get("repaid"))) for r in ret["unemployment"]]
        if s1.get("20"):
            parts += [(who, -money(p.get("traditional"))) for who, p in asked["ira"].items()]
        if s1.get("21"):
            if len(people) == 2 and q.get("student_loan_owner") not in ("taxpayer", "spouse", "joint"):
                raise InputError(f"{KEY}.student_loan_owner is missing. Who paid the student loan interest? Use taxpayer, spouse or joint.")
            parts.append((q.get("student_loan_owner"), -s1["21"]))
        for who, amount in parts:
            x.add(who, amount)
        x.add("joint", s1.get("1", 0))
        for who, amount in self.benefits(ret, F, people).items():
            x.add(who, amount)
        off = F["11a"] - sum(x.values())
        if abs(off) > 10:
            raise Unsupported("Each spouse's income doesn't add up to the federal return, so Delaware's two columns can't be worked out.")
        x["taxpayer"] += off                        # the federal lines are rounded one by one
        return x, gains, earned

    def benefits(self, ret, F, people):
        """Taxable Social Security, by what each person was paid."""
        out, whole = Shares(people), sum(money(b["box5"]) for b in ret["ssa_1099"])
        for r in ret["ssa_1099"]:
            if F["6b"]:
                out.add(r["owner"], F["6b"] * money(r["box5"]) / whole)
        return out

    def government(self, ret, fd, q):
        """US government interest, by person."""
        self.government_interest(fd, q)             # it checks the answer
        out, people = Shares(fd["people"]), fd["people"]
        for i, x in enumerate(ret["interest"], 1):
            out.add(x.get("owner"), money(x.get("us_treasury")), f"interest #{i}")
        funds = dollars(money(q.get("us_government_dividends"))) if ret["dividends"] else 0
        if funds:
            owners, theirs = {x.get("owner") for x in ret["dividends"]}, 0
            if len(people) == 2 and len(owners) > 1:
                theirs = self.amount(q, "us_government_dividends_spouse", "They own different funds. How much of us_government_dividends is the spouse's? Count half of a fund they own together.")
                if theirs > funds:
                    raise InputError(f"{KEY}.us_government_dividends_spouse is more than us_government_dividends.")
                out.add("spouse", theirs)
            out.add("taxpayer" if len(owners) > 1 else owners.pop(), funds - theirs, "dividends")
        return out

    # ------------------------------------------------ subtractions

    def exclusion(self, ret, fd, q, data, taxed, gains, bonds, us, notes):
        """Line 6 for each person: ({person: {worksheet line: amount}}, who has a military pension, money spent on college, railroad retirement)."""
        people, r = fd["people"], data["retirement"]
        got = {who: dict.fromkeys(KINDS, 0) for who in people}
        for x, name, amount in taxed:
            kind = "plan" if x["kind"] == "ira" else x.get("delaware_kind")
            if kind not in KINDS:
                raise InputError(f"{name}: delaware_kind is missing. Use pension (from an employer or a government), military, railroad, plan (a 401(k), 403(b), 457(b) or the Thrift Savings Plan), or other (an annuity they bought themselves).")
            if str(x.get("code")) == "1" and kind != "railroad":
                kind = "early " + kind
            got[x["owner"]][kind] = got[x["owner"]].get(kind, 0) + amount

        spent = {}
        can = {who: sum(got[who].get(k, 0) for k in ("plan", "pension", "early plan", "early pension")) for who in people}
        if any(can.values()):
            why = "IRA, 401(k) or other retirement plan money, in federal income, that paid for college tuition, fees or books in the same year. It has to be for them, or a dependent who was under 26 at the end of the year."
            spent = self.by_person(q, "retirement_money_for_college", people, why)
            for who, n in spent.items():
                if n > can[who]:
                    raise InputError(f"{KEY}.retirement_money_for_college: the {who}'s is more than the retirement money in their income.")

        out, waiting = {}, []
        for who, p in people.items():
            mine, college = got[who], spent.get(who, 0)
            for k in ("early plan", "early pension", "plan", "pension"):
                used = min(college, mine.get(k, 0))
                mine[k], college = mine.get(k, 0) - used, college - used
            if p["_born"].isoformat() < r["born_before"]:
                stocks = [max(D(0), n) for n in (self.interest[who] - us[who] + bonds[who] + self.dividends[who], gains[who])]
                w = {"1": mine["pension"] + mine["military"], "2": mine["plan"] + dollars(sum(stocks))}
                w["4"] = min(r["most_60"], w["1"] + w["2"])
                if w["4"] < min(r["most_60"], w["1"] + w["2"] + dollars(us[who])):
                    notes.append(f"Delaware's retirement exclusion counts interest, but the {who}'s Treasury interest already comes off on line 5. This return doesn't take it off twice. The booklet doesn't say either way.")
                if w["4"]:
                    waiting.append(who)
            else:
                pension, military = min(r["pension_under_60"], mine["pension"]), min(r["military_under_60"], mine["military"])
                w = {"1": mine["pension"] if pension >= military else mine["military"], "4": max(pension, military)}
                if mine["plan"]:
                    notes.append(f"The {who} is under 60, so Delaware taxes money from an IRA, a 401(k) or a similar plan in full. Only a pension from an employer gets the smaller exclusion.")
            out[who] = w
        if waiting:
            stayed = self.people_in(q, "three_years_in_delaware", people, "A law signed in August 2026 (SB 219) says people 60 or older need three years in Delaware to get the retirement exclusion. Had they lived there for three years by the end of the year? Use {\"taxpayer\": true}, with true or false for each person who is 60 or older.")
            for who in waiting:
                if not flag(stayed, who, f"{KEY}.three_years_in_delaware"):
                    raise Unsupported(f"The {who} has lived in Delaware for less than three years. The 2025 booklet still gives them the retirement exclusion, but a law signed on August 17, 2026 (Senate Bill 219) takes it away and doesn't say from which tax year. Ask the Division of Revenue at 302-577-8200 before filing.")
        return out, {who for who in people if got[who]["military"]}, spent, {who: got[who]["railroad"] for who in people}

    # ------------------------------------------------ deductions

    def schedule_a(self, ret, fd, q, data, notes):
        """(PIT-RSA, {line 15 and 16 amounts}) or ({}, {}) when it can't beat the standard deduction."""
        F, sa, r, asked, people = fd["f1040"], fd["sa"], data["itemized"], ret["itemized_deductions"], fd["people"]
        rows = [x for w in fd["w2s"] for x in w.get("state") or []]
        A = {k: sa.get(k, 0) for k in ("1", "2", "3", "4")}
        own = money(asked.get("other_state_income_tax"))
        elsewhere = D(0)
        if own:
            elsewhere = money(q.get("other_income_tax_not_delaware"), f"{KEY}.other_income_tax_not_delaware") if q.get("other_income_tax_not_delaware") is not None else None
            if elsewhere is None:
                raise InputError(f"{KEY}.other_income_tax_not_delaware is missing. Delaware doesn't let them deduct its own income tax. How much of itemized_deductions.other_state_income_tax went to a city or to another state? Enter 0 if none.")
            if elsewhere > own:
                raise InputError(f"{KEY}.other_income_tax_not_delaware is more than itemized_deductions.other_state_income_tax.")
        A["5a"], sales = dollars(elsewhere + sum(money(x.get("local_tax")) for x in rows)), dollars(money(asked.get("sales_tax")))
        A["5b"] = 0
        if sales > A["5a"]:
            if fd["itemized"] and not sa["5a_sales"]:
                notes.append(f"The federal return deducts income tax, so Delaware's does too. Delaware's form seems to allow ${sales:,} of sales tax instead, but the law starts from what was deducted on the federal return. Ask the Division of Revenue before claiming it.")
            else:
                A["5a"], A["5b"] = 0, sales
        A["5c"], A["5d"] = sa["5b"], sa["5c"]
        A["5e"] = A["5a"] + A["5b"] + A["5c"] + A["5d"]
        A["5f"] = min(A["5e"], r["salt_cap"])
        foreign = dollars(sum(money(x.get("foreign_tax_paid")) for x in ret["dividends"]))
        A["6"] = 0 if fd["itemized"] else foreign
        A["7"] = A["5f"] + A["6"]
        A.update({k: sa.get(k, 0) for k in ("8a", "8c", "11", "12")})
        A["8e"] = A["10"] = A["8a"] + A["8c"]
        A["14"] = A["11"] + A["12"]
        A["17a"] = A["4"] + A["7"] + A["10"] + A["14"]
        least = data["standard_deduction"]
        if not any(money(v) for k, v in asked.items() if k != "mortgage_within_limits") and A["17a"] + r["union_dues"] * len(people) <= least:
            return {}, {}
        miles = self.amount(q, "charity_miles", "Miles they drove their own car as a volunteer for a charity.")
        dues = self.by_person(q, "union_dues", people, "What each person paid to belong to a labor union, without any part for insurance, retirement, politics, lobbying or legal costs.", r["union_dues"])
        if A["17a"] + dollars(D(miles) * r["mileage_cents"] / 100) + sum(dues.values()) <= least:
            return {}, {}
        if fd["itemized"] and foreign:
            notes.append(f"They paid ${foreign:,} of foreign tax that isn't on the federal return, so it isn't on Delaware's either. If they claim it there, it can also lower Delaware tax.")
        if any(money(x.get("disability_insurance")) for x in rows):
            notes.append("What they paid for state family or disability leave isn't in Delaware's itemized deductions. The booklet doesn't say if it counts.")
        return A, {"miles": miles, "dues": dues}

    def apart(self, q, A, extra, agi, data, home=None):
        """PIT-RSA line 17b and the parts of line 15, when each spouse has a column. {} if it can't be done.
        home is the spouse's dollars of real estate tax. Page 12 lets them divide it any way they like. Without it, it's the part they paid."""
        r, how = data["itemized"], q.get("itemized_split")
        if how is None:
            raise InputError(f"{KEY}.itemized_split is missing. Which part of the itemized deductions did the spouse pay? Give a percent, such as \"40%\", or \"by_income\" if they can't tell. Delaware then divides them by income.")
        if how == "by_income":
            own = {who: max(D(0), n) for who, n in agi.items()}
            share = own["spouse"] / (sum(own.values()) or 1)
        else:
            share = money(str(how).rstrip("% "), f"{KEY}.itemized_split") / 100
            if share > 1:
                raise InputError(f"{KEY}.itemized_split is a percent, so it can't be over 100.")
        cap, paid = r["salt_cap_apart"], dollars(A["5c"] * share)
        home = paid if home is None else home
        taxes = {"spouse": dollars(A["5e"] * share) - paid + home}
        taxes["taxpayer"] = A["5e"] - taxes["spouse"]
        if A["5e"] and any(agi[who] > r["salt_income_apart"] and taxes[who] for who in agi):
            return {}                           # the limit shrinks there, and the booklet doesn't say how on a form with two columns
        taxes = {who: min(cap, n) for who, n in taxes.items()}
        B = dict(A, **{"5f": sum(taxes.values())})
        B["7"] = B["5f"] + B["6"]
        B["17a"] = B["4"] + B["7"] + B["10"] + B["14"]
        rest = B["17a"] - B["5f"]
        B["17b spouse"] = taxes["spouse"] + dollars(rest * share)
        B["17b you"] = B["17a"] - B["17b spouse"]
        B["home"], B["moved"] = home, home - paid
        miles = D(extra["miles"]) * r["mileage_cents"] / 100
        B["15 A"] = dollars(miles * share)
        B["15 B"] = dollars(miles) - B["15 A"]
        return B

    # ------------------------------------------------ one way of filing

    def disabled(self, q, people, who):
        x = self.people_in(q, "disabled", people, "Their income is low enough for an exclusion that people under 60 only get if they were totally and permanently disabled on December 31. Was anyone? Use {\"taxpayer\": true}.")
        return who in x and flag(x, who, f"{KEY}.disabled")

    def column(self, who, facts, q, data, A, extra, letter, dependents):
        """One column of PIT-RES down to line 32, before the child care credit."""
        P, people, r, L = facts["by_person"], facts["people"], data["older_or_disabled"], {}
        L["1"], L["2"] = P["agi"].of(who), P["bonds"].of(who)
        L["4"] = L["1"] + L["2"]
        L["5"], L["6"], L["7"], L["8a"] = P["us"].of(who), sum(facts["exclusion"][w]["4"] for w in who), P["refund"].of(who), P["benefits"].of(who)
        c = data["college_savings"]
        college = min(sum(facts["college"].get(w, 0) for w in who), c["each"] * len(who)) if L["1"] < c["income_under"] * len(who) else 0
        able = min(sum(facts["able"].get(w, 0) for w in who), data["able_each"] * len(who))
        L["8b"], L["529"], L["able"] = college + able, bool(college), bool(able)
        L["9"] = L["5"] + L["6"] + L["7"] + L["8a"] + L["8b"]
        L["10"] = L["4"] - L["9"]
        if A:
            L["how"] = "itemized"
            L["13"] = A["17a"] if "17b spouse" not in A else A["17b spouse" if letter == "A" else "17b you"]
            L["15"] = A[f"15 {letter}"] if "17b spouse" in A else dollars(D(extra["miles"]) * data["itemized"]["mileage_cents"] / 100)
            L["16"] = sum(extra["dues"].get(w, 0) for w in who)
            L["17"] = L["19"] = L["20"] = L["13"] + L["15"] + L["16"]
            L["21"] = 0
        else:
            L["how"] = "standard"
            L["20"] = data["standard_deduction"] * len(who)
            L["21"] = data["age_or_blind"]["each"] * sum(facts["older"][w] + people[w]["blind"] for w in who)
        L["22"] = L["20"] + L["21"]
        L["11"], low = 0, sum(P["earned"][w] for w in who) < r["earned_under"] * len(who) and L["10"] <= r["income"] * len(who)
        taxable = L["10"] > L["22"]                 # don't ask about a disability when there's no tax to save
        if low and all(facts["sixty"][w] or taxable and self.disabled(q, people, w) for w in who):
            L["11"] = r["exclusion"] * len(who)
        L["12"] = L["10"] - L["11"]
        L["23"] = max(0, L["12"] - L["22"])
        L["24"] = L["26"] = tax(L["23"], data)
        each = data["credits"]["personal"]
        L["exemptions"] = sum(not facts["listed"][w] for w in who) + dependents
        L["27a"], L["27b"] = L["exemptions"] * each, sum(facts["sixty"][w] for w in who) * each
        L["29"] = sum(w in facts["firefighters"] for w in who) * data["credits"]["firefighter"]
        L["31"] = L["34"] = 0
        L["35"] = P["withheld"].of(who)
        L["36"] = facts["paid"] if letter == "B" else 0
        L["40"] = L["35"] + L["36"]
        return L

    def finish(self, cols, facts, data):
        """The credits a couple can only use in one column, and what they owe or get back. Returns PIT-RSS schedule II."""
        r, E = data["credits"], {}
        def left(L):
            return max(0, L["26"] - L["27a"] - L["27b"] - L["29"])
        if facts["care"]:
            lower = min(cols.values(), key=lambda L: (L["23"], -left(L)))
            lower["31"] = facts["care"]
        for L in cols.values():
            L["32"] = min(L["26"], L["27a"] + L["27b"] + L["29"] + L["31"])
            L["33"] = L["26"] - L["32"]
        if facts["eic"]:
            most = max(cols.values(), key=lambda L: (L["33"], L["23"]))
            E = {"12": most["33"], "13": facts["eic"], "14": percent(facts["eic"], r["eitc_refundable_percent"]), "15": percent(facts["eic"], r["eitc_percent"])}
            E["refundable"] = E["14"] >= E["12"]
            E["16" if E["refundable"] else "17"] = most["34"] = E["14"] if E["refundable"] else min(E["12"], E["15"])
            E["odd"] = most["23"] < max(L["23"] for L in cols.values())
        for L in cols.values():
            L["41"], L["42"] = max(0, L["33"] - L["34"] - L["40"]), max(0, L["34"] + L["40"] - L["33"])
        return E

    @staticmethod
    def homes(A):
        """What the spouse could deduct of the real estate tax: first the part they paid, then from nothing to all of it."""
        return [None] + sorted({A["5c"] * i // 20 for i in range(21)})

    def ways(self, facts, q, data, A, extra):
        """Every way they can file: [(net cost, filing status, columns, schedule II, PIT-RSA)], the simplest first."""
        people, n, out = facts["people"], facts["dependents"], []
        def add(status, split, sheet):
            cols = {letter: self.column(who, facts, q, data, sheet, extra, letter, k) for letter, who, k in split}
            E = self.finish(cols, facts, data)
            out.append((sum(L["33"] - L["34"] - L["40"] for L in cols.values()), status, cols, E, sheet))
        for sheet in ({}, A) if A else ({},):
            add(facts["status"], [("B", list(people), n)], sheet)
            if len(people) == 2:
                homes, found = self.homes(A) if sheet else [None], False
                for k in range(n + 1):
                    def attempt(home):
                        apart = self.apart(q, A, extra, facts["by_person"]["agi"], data, home) if sheet else {}
                        if sheet and not apart:
                            return None
                        add("4", [("A", ["spouse"], k), ("B", ["taxpayer"], n - k)], apart)
                        return out.pop()
                    tried = [w for w in map(attempt, homes) if w]
                    if not tried:
                        continue
                    found, best, step = True, min(tried, key=lambda w: w[0]), A["5c"] // 20 if sheet else 0
                    while step > 1 and best[4]:             # look closer around the best one
                        step = max(1, step // 4)
                        near = (best[4]["home"] + i * step for i in range(-4, 5) if i)
                        best = min([best, *(w for w in map(attempt, (h for h in near if 0 <= h <= A["5c"])) if w)], key=lambda w: w[0])
                    out.append(best)
                facts["skipped"] = facts["skipped"] or not found
        return out

    # ------------------------------------------------ the return

    def compute(self, ret, fd, q, data, notes):
        F, people, s1 = fd["f1040"], fd["people"], fd["s1"] or {}
        self.stop_on(q, other_adjustments="Something they have needs a line of Delaware's return that this skill doesn't do yet.", other_credits="They have a Delaware credit or payment that this skill doesn't do yet.")
        taxed = self.taxed_retirement(ret, F)
        agi, gains, earned = self.income(ret, fd, q, taxed)
        self.interest, self.dividends, bonds, refund, off = (Shares(people) for _ in range(5))
        for i, x in enumerate(ret["interest"], 1):
            self.interest.add(x.get("owner"), money(x.get("amount")), f"interest #{i}")
        for i, x in enumerate(ret["dividends"], 1):
            self.dividends.add(x.get("owner"), money(x.get("ordinary")), f"dividends #{i}")
        for x, name, amount in self.other_bonds(ret, "It's the part from Delaware and its cities, counties and authorities, or from a US territory such as Puerto Rico."):
            bonds.add(x.get("owner"), amount, name)
        us = self.government(ret, fd, q)
        if s1.get("1"):
            who = q.get("state_refund_from")
            if who == "both":
                raise Unsupported("Their taxable state refund came from two states, and only Delaware's comes off here. This skill can't divide it yet.")
            if who not in ("delaware", "another state"):
                raise InputError(f"{KEY}.state_refund_from is missing. A state tax refund is in their federal income. Was it from delaware, another state, or both? Delaware doesn't tax its own.")
            refund.add("joint", s1["1"] if who == "delaware" else 0)
        exclusion, military, spent, railroad = self.exclusion(ret, fd, q, data, taxed, gains, bonds, us, notes)
        for x in (self.benefits(ret, F, people), spent, railroad):
            for who, amount in x.items():
                off.add(who, amount)

        listed = dict.fromkeys(people, False)
        if fd["claimed"]:
            x = self.people_in(q, "listed_as_dependent", people, "Someone else could claim them. Did anyone actually list them as a dependent on a 2025 federal return? Use {\"taxpayer\": true}.")
            listed.update({who: flag(x, who, f"{KEY}.listed_as_dependent") for who in x})
            if any(yes and not people[who]["can_be_claimed_as_dependent"] for who, yes in listed.items()):
                raise InputError(f"{KEY}.listed_as_dependent names someone who can't be claimed as a dependent. Check can_be_claimed_as_dependent.")
        companies = {who: str(x).strip() for who, x in self.people_in(q, "volunteer_firefighter", people, "Active members of a Delaware volunteer fire, ambulance or rescue company, or its auxiliary, with the company's number, like {\"taxpayer\": \"12\"}.").items() if x not in (None, "", False)}
        if any(x == "True" for x in companies.values()):
            raise InputError(f"{KEY}.volunteer_firefighter needs the company's number. The credit isn't allowed without it.")
        college = self.by_person(q, "college_savings", people, "What each person put into Delaware's own 529 plan, leaving out rollovers and money for school before college.")
        able = self.by_person(q, "able_savings", people, "What each person put into a Delaware ABLE account, leaving out rollovers.")
        held = Shares(people)
        for who, amount in self.withheld(ret, fd).items():
            held.add(who, amount)
        facts = {
            "people": people, "status": {"mfj": "2", "hoh": "5"}.get(fd["status"], "1"), "by_person": {"agi": agi, "bonds": bonds, "us": us, "refund": refund, "benefits": off, "earned": earned, "withheld": held},
            "exclusion": exclusion, "college": college, "able": able, "listed": listed, "firefighters": companies, "dependents": len(fd["deps"]), "skipped": False,
            "sixty": {who: p["_born"].isoformat() < data["credits"]["born_before_for_60"] for who, p in people.items()}, "older": {who: p["_born"].isoformat() < data["age_or_blind"]["born_before"] for who, p in people.items()},
            "paid": self.estimated(ret) + self.last_years_credit(q, "It's on line 44 of the 2024 PIT-RES.") + self.extension(q),
            "care": percent((fd["s3"] or {}).get("2", 0), data["credits"]["child_care_percent"]), "eic": F["27a"]}
        A, extra = self.schedule_a(ret, fd, q, data, notes)
        ways = self.ways(facts, q, data, A, extra)
        cost, status, cols, E, A = min(ways, key=lambda w: w[0])
        self.explain(facts, ways, cost, status, E, A, data, notes)

        net = sum(L["41"] - L["42"] for L in cols.values())
        owed, refund = max(0, net), max(0, -net)
        if owed > data["estimated_tax_over"]:
            notes.append("Delaware may add a penalty for paying too little during the year (Form PIT-UND). Line 45 is left blank, and the Division of Revenue will bill you if it applies.")
        res = {k + (" spouse" if letter == "A" else ""): x for letter, L in cols.items() for k, x in L.items() if k in NAMES}
        res.update({"46": owed, "47": refund})
        work = {f"{k}{' spouse' if who == 'spouse' else ''}": x for who, w in exclusion.items() if w["4"] for k, x in w.items()}
        choice = {n: min(sum(L["33"] - L["34"] for L in w[2].values()) for w in ways if w[1] == n) for n in ("2", "4")} if len(people) == 2 else {}
        sheets = line_sheets(LABELS, {"Form PIT-RES": res, "Form PIT-RSS": {k: x for k, x in E.items() if k in LABELS["Form PIT-RSS"]}, "Form PIT-RSA": A, "Line 6 worksheet": work, "Filing status choice": choice})
        both = {k: sum(L.get(k, 0) for L in cols.values()) for k in NAMES}
        cover = [(f"{name} (line {k})", both[k]) for name, k in (("Delaware adjusted gross income", "12"), ("Delaware taxable income", "23"), ("Tax", "24"))]
        cover += [(f"{name} (line {k})", both[k]) for name, k in (("Personal and other credits", "32"), ("Earned income credit", "34"), ("Delaware tax withheld", "35"), ("Other payments", "36")) if both[k]]
        return {"refund": refund, "owed": owed, "cover": cover, "sheets": sheets, "status": status, "L": cols, "A": A, "E": E, "exclusion": {who: w["4"] for who, w in exclusion.items()},
                "military": military, "companies": companies, "listed": listed, "sixty": facts["sixty"], "older": facts["older"], "spent": spent}

    def explain(self, facts, ways, cost, status, E, A, data, notes):
        people = facts["people"]
        if len(people) == 2:
            other = min((w[0] for w in ways if (w[1] == "4") != (status == "4")), default=cost)
            if status == "4":
                notes.append(f"Delaware lets a couple work out their tax apart on one form (filing status 4), even with a joint federal return. It saves ${other - cost:,} here. The spouse is column A.")
            if A.get("moved"):
                notes.append(f"Delaware lets a couple divide their real estate tax any way they like. This return puts ${A['home']:,} of it with the spouse and ${A['5c'] - A['home']:,} with the taxpayer, because that costs the least.")
            if facts["skipped"]:
                notes.append("They could also itemize apart in Delaware, but one of them has more than $250,000 of income and the booklet doesn't say how the limit on state and local taxes works then. This return uses the best of the other ways. Ask the Division of Revenue if it could cost less.".replace("$250,000", f"${data['itemized']['salt_income_apart']:,}"))
        if E.get("odd"):
            notes.append("The spouse with more taxable income isn't the one with more tax left after credits. The earned income credit is in the column with more tax, as the law and Schedule II say. Page 10 of the booklet says more taxable income.")
        for who, p in people.items():
            for age, born in ((65, data["age_or_blind"]["born_before"]), (60, data["retirement"]["born_before"])):
                if p["_born"].isoformat() == born:
                    notes.append(f"The {who} turned {age} on January 1, the day after the year ended. Delaware's booklet asks for their age on December 31, so this return counts them as {age - 1}.")

    # ------------------------------------------------ paper

    def fill(self, folder, st, form, values):
        """Capital letters, as the form's own boxes do. Filling a form drops its boxes, and one of them isn't a box to fill: it's a small black mark that prints on page 1."""
        pages = super().fill(folder, st, form, {k: x.upper() if isinstance(x, str) else x for k, x in values.items()})
        for page, blank in zip(pages, PdfReader(str(self.blank(folder, st, form))).pages):
            for name, (x0, y0, x1, y1), *_ in pdfkit.widgets(blank):
                if name == "machPrintID":
                    buf = io.BytesIO()
                    c = canvas.Canvas(buf, pagesize=(float(blank.mediabox.width), float(blank.mediabox.height)))
                    c.rect(round(x0, 2), round(y0, 2), round(x1 - x0, 2), round(y1 - y0, 2), stroke=0, fill=1)
                    c.showPage()
                    c.save()
                    page.merge_page(PdfReader(io.BytesIO(buf.getvalue())).pages[0])
        return pages

    def withholding(self, ret, fd, private):
        """Schedule IV's rows: (type, name, employer's number, wages, withheld, whose)."""
        out = [("W-2", w["employer"], self.employer_id(fd, private, w).replace("-", ""), dollars(pay), dollars(held), w["owner"]) for w, pay, held in self.w2s(fd) if held]
        return out + [("1099-R" if kind == "R" else kind, payer, "", dollars(amount), dollars(held), who) for kind, who, payer, amount, held in self.payers(ret, fd["people"])]

    def forms(self, ret, fd, st, private, folder):
        people, a, cols, A, E = fd["people"], ret["address"], st["L"], st["A"], st["E"]
        you, sp = people["taxpayer"], people.get("spouse")
        head = {"name": " & ".join(full_name(p) for p in people.values()), "id": ssn(private.get("taxpayer_ssn"))}
        v = {**head, "first": you["first"], "mi": you.get("middle_initial"), "last": you["last"], "suffix": you.get("suffix"), "ssn": private.get("taxpayer_ssn"), "street": " ".join(x for x in (a["street"], f"Apt {a['apt']}" if a.get("apt") else "") if x),
             "city": a["city"], "state": a["state"], "zip": a["zip"], f"status {st['status']}": True, "listed": any(st["listed"].values()), "email": you.get("email")}
        if sp:
            v.update({"sp_first": sp["first"], "sp_mi": sp.get("middle_initial"), "sp_last": sp["last"], "sp_suffix": sp.get("suffix"), "sp_ssn": private.get("spouse_ssn")})
        phone = "".join(c for c in str(you.get("phone") or "") if c.isdigit())
        v["phone"] = f"({phone[:3]}) {phone[3:6]}-{phone[6:]}" if len(phone) == 10 else ""
        for letter, L in cols.items():
            v.update({f"{letter}{k}": x for k, x in L.items() if k in NAMES and (x or k in SHOW_ZERO)})
            v.update({f"529 {letter}": L["529"], f"able {letter}": L["able"], L["how"]: True, f"exemptions {letter}": str(L["exemptions"])})
        for who, letter in (("taxpayer", "B"), ("spouse", "A")):           # these boxes ask about the person, on a joint return too
            if who in people:
                v.update({f"military {letter}": who in st["military"] and st["exclusion"][who] > 0, f"60 {letter}": st["sixty"][who], f"company {letter}": st["companies"].get(who),
                          f"65 {letter}": st["older"][who] and "standard" in v, f"blind {letter}": people[who]["blind"] and "standard" in v})
        v.update({"exemptions": str(sum(L["exemptions"] for L in cols.values())), "how many 60": str(sum(st["sixty"].values()) or ""), "B46": st["owed"] or None, "B47": st["refund"] if not st["owed"] else None})
        if E:
            v["refundable" if E["refundable"] else "nonrefundable"] = True
        if st["refund"] and private.get("routing"):
            v.update(self.bank_values(private), us_bank=True)
            v.pop("deposit")
        out = [("Form PIT-RES", self.fill(folder, st, "pit-res", v)[:3])]          # page 4 is only for amended returns

        rows, pages = self.withholding(ret, fd, private), []
        if E:
            v = {**head, **{k: x for k, x in E.items() if k.isdigit()}}
            for i, c in enumerate(fd["eic"]["children"], 1):
                student, disabled = c["full_time_student"] and ret["tax_year"] - c["_born"].year < 24, c["disabled"]
                v.update({f"first{i}": c["first"], f"last{i}": surname(c), f"ssn{i}": ssn(child_ssn(c, ret, fd, private)), f"dob{i}": c["_born"].strftime("%m-%d-%Y"), f"student{i} {'yes' if student else 'no'}": True, f"disabled{i} {'yes' if disabled else 'no'}": True})
            pages.append(self.fill(folder, st, "pit-rss", v)[0])
        for at in range(0, len(rows), ROWS):
            v = dict(head)
            for i, (kind, name, number, pay, held, who) in enumerate(rows[at:at + ROWS], 1):
                v.update({f"{kind} {i}": True} if kind in ("W-2", "1099-R") else {}, **{f"employer {i}": name if kind in ("W-2", "1099-R") else f"{name} (1099-{kind})", f"ein {i}": number, f"state {i}": "DE", f"wages {i}": pay, f"held {i}": held, f"{who} {i}": True})
            pages.append(self.fill(folder, st, "pit-rss", v)[2])
        if pages:
            out.append(("Form PIT-RSS", pages))
        if A:
            v = {**head, **{k: x for k, x in A.items() if k in MAPS["pit-rsa"] and x}, "sales tax": bool(A["5b"]), "what 6": "Foreign income tax" if A["6"] else ""}
            standard = sum(st["data"]["standard_deduction"] * (2 if st["status"] == "2" else 1) + st["data"]["age_or_blind"]["each"] * sum(st["older"][w] + people[w]["blind"] for w in who)
                           for who in (([["taxpayer"], ["spouse"]]) if st["status"] == "4" else [list(people)]))
            v["less than standard"] = sum(L["20"] for L in cols.values()) < standard
            out.append(("Form PIT-RSA", self.fill(folder, st, "pit-rsa", v)))
        return out + [(FEDERAL_COPY, None)]

    def filing(self, ret, fd, st, private):
        write, attach, rows = [], [], self.withholding(ret, fd, private)
        missing = [name for kind, name, number, *_ in rows if not number]
        if missing:
            write.append("On Form PIT-RSS, Schedule IV, write the employer's or payer's tax number for each row that doesn't have one. It's on the W-2 or 1099.")
        if st["E"] and fd["eic"]["children"] and len(private.get("dependent_ssns") or []) < len(fd["deps"]):
            write.append("On Form PIT-RSS, Schedule II, write each child's Social Security number.")
        if st["refund"] and not private.get("routing"):
            write.append("If you wrote in a bank account on Form PIT-RES, page 3, answer the question next to it too: is the account outside the United States?")
        if rows or fd["w2s"]:
            attach.append("Attach your W-2s to the front of Form PIT-RES, with every 1099 that shows Delaware tax withheld or a pension.")
        if any(L["529"] or L["able"] for L in st["L"].values()):
            attach.append("Add a statement that shows what you put into the Delaware 529 plan or ABLE account.")
        if any(L["5"] for L in st["L"].values()):
            attach.append("Line 5 needs to show who paid the US government interest. If your federal return has no Schedule B that lists it, add a page with each payer and amount.")
        if st["spent"]:
            attach.append("Add Form 1098-T and proof of what you paid the college.")
        status = {"4": "The form has two columns: the spouse is column A and you're column B. Both of you sign it.", "2": "This is a joint return, so everything is in column B."}.get(st["status"], "")
        where = "payment" if st["owed"] else "refund" if st["refund"] else "zero"
        pay = "Pay online at tax.delaware.gov, or make a check out to \"Delaware Division of Revenue\". Write your Social Security number and \"2025 Form PIT-RES\" on it, and put it in the envelope with the return.".replace("2025", str(ret["tax_year"]))
        return {"sign": "Form PIT-RES, page 3", "ssn_where": "They go in the boxes on page 1 of Form PIT-RES. Yours also goes at the top of every other Delaware page.", "bank_where": "on Form PIT-RES, page 3" if st["refund"] else "", "write": write, "attach": attach, "warning": status,
                "pay": pay, "address": st["data"]["mail"][where], "online": "Delaware also takes returns online at tax.delaware.gov. Paper refunds take about 12 weeks."}
