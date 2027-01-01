"""Arkansas, full-year residents: Form AR1000F with AR1000ADJ, AR-OI, AR1000D, AR3, AR4, AR1000TC, AR2441, AR1075 and AR1000CE."""
from datetime import date
from decimal import ROUND_HALF_UP, Decimal as D
from itertools import product

from common import InputError, Unsupported, by_status, dollars, flag, money
from names import anyone_ssn, full_name, given, provider_id, ssn, surname
from pdfkit import lines
from states.base import FEDERAL_COPY, State, line_sheets, percent, under, up_to

KEY = "arkansas"
MAIN, ADJ, OI, GAINS, AR3, AR4, TC, CARE, TUITION, TEACHER, LOAN, IRA = ("AR1000F", "AR1000ADJ", "AR-OI", "AR1000D", "AR3", "AR4", "AR1000TC", "AR2441", "AR1075", "AR1000CE", "Student loan interest worksheet", "IRA worksheet")
KINDS = ("employer", "military", "railroad", "annuity")
SCHOOLS = {"two_year": "2-Year", "four_year": "4-Year", "technical": "Technical Institute"}
CLASSROOM = ("books", "supplies", "computers", "athletic", "food", "clothing")
OWNERS = ("taxpayer", "spouse", "joint")
WHY_OWNER = "Arkansas lets a couple work out their tax apart on one return, which can lower it. Use taxpayer, spouse, or joint if they own it together."
WHY_BONDS = "Interest from bonds of Arkansas and its cities, counties and schools, or from Puerto Rico, Guam or the US Virgin Islands."
PLANS = {"arkansas_plan": "arkansas_529", "rolled_into_arkansas": "rolled_529", "other_state_plan": "other_state_529"}


def columns(names):
    """{"8A": ..., "8B": ...}. Column B is only for a couple who file separately on the same return."""
    return {f"{k}{c}": f"{label}, column {c}" for k, label in names.items() for c in "AB"}


LABELS = {
    MAIN: {
        **columns({"8": "Wages", "9": "Active duty pay (not taxed)", "10": "Interest", "11": "Dividends", "13": "Business income", "14": "Capital gains (AR1000D)", "16": "IRA money with no exemption, and annuities", "17": "Military retirement (not taxed)"}),
        "18A gross": "Primary's pensions and IRAs, gross", "18A taxable": "Primary's pensions and IRAs, taxable", "18B gross": "Spouse's pensions and IRAs, gross", "18B taxable": "Spouse's pensions and IRAs, taxable",
        "18A": "Primary's pensions and IRAs after the exemption", "18B joint": "Spouse's pensions and IRAs after the exemption, column A", "18B": "Spouse's pensions and IRAs after the exemption, column B",
        **columns({"21": "Unemployment", "22": "Other income (AR-OI)", "23": "Total income", "24": "Adjustments (AR1000ADJ)", "25": "Adjusted gross income", "27": "Deduction", "28": "Net taxable income", "29": "Tax from the table"}),
        "30": "Combined tax", "32": "Extra tax on early withdrawals", "33": "Total tax", "7A": "Personal credits for the couple or person", "7B": "Personal credits for dependents", "34": "Personal tax credits", "35": "Child care credit (AR2441)", "36": "Other credits (AR1000TC)", "37": "Total credits", "38": "Net tax",
        "39A": "Arkansas tax withheld on W-2s", "39B": "Arkansas tax withheld on 1099s", "40": "Estimated tax and last year's credit", "41": "Paid with an extension", "43": "Early childhood program credit", "44": "Total payments", "46": "Adjusted total payments",
        "47": "Overpayment", "50": "Refund", "51": "Amount due", "52C": "Total due"},
    ADJ: {**columns({"2": "Tuition savings program", "3": "IRA", "5": "Health savings account", "6": "Student loan interest", "8": "Moving expenses"}), "13A": "People with permanent disabilities", **columns({"17": "Teachers' classroom costs (AR1000CE)", "18": "ABLE account", "19": "Total adjustments"})},
    OI: columns({"2": "Taxable money from a health savings account", "10": "Other income (crypto rewards)", "11": "Total additions", "20": "Net total"}),
    GAINS: {"1": "Federal long-term gain or loss", "4": "Federal short-term loss", "9": "Federal short-term gain",
            **columns({"3": "Long-term gain or loss", "6": "Short-term loss", "7a": "Net gain or loss", "7b": "Gain up to the limit, or the loss", "8": "Taxable amount", "11": "Short-term gain", "12": "Taxable gain or loss"})},
    AR3: {"1": "Medical and dental expenses", "2": "Arkansas adjusted gross income", "3": "Medical floor", "4": "Medical expenses that count", "5": "Real estate tax", "6": "Personal property and foreign tax", "7": "Total taxes", "8": "Mortgage interest", "10": "Points", "12": "Total interest",
          "13": "Gifts by cash or check", "15": "Gifts of goods", "16": "Gifts left over from earlier years", "17": "Total gifts", "19": "College tuition (AR1075)", "20": "Unreimbursed work costs", "21": "Other costs", "22": "Work and other costs", "23": "Arkansas adjusted gross income for the floor",
          "24": "Floor for work and other costs", "25": "Work and other costs that count", "26": "Volunteer firefighter costs", "29": "Other deductions", "30": "Itemized deductions", "31A": "Primary's adjusted gross income", "31B": "Spouse's adjusted gross income", "32": "Both spouses' adjusted gross income",
          "33": "Primary's share", "34": "Primary's part", "35": "Spouse's part"},
    AR4: {"I totalA": "Taxable interest, column A", "I totalB": "Taxable interest, column B", "II totalA": "Taxable dividends, column A", "II totalB": "Taxable dividends, column B",
          "III social security": "Social Security that isn't taxed", "III railroad": "Railroad retirement that isn't taxed", "III other": "US and Arkansas interest that isn't taxed", "III total": "Income not subject to Arkansas tax"},
    TC: {"1": "Political contributions", "5": "Stillborn child", "6": "Additional credit for lower incomes", "7": "People with developmental disabilities", "9": "Total credits"},
    CARE: {"3": "Care costs that count", "4": "Primary's earned income", "5": "Spouse's earned income (or primary's again)", "6": "Smallest of lines 3 to 5", "7": "Federal adjusted gross income", "8": "Decimal for that income", "9": "Federal credit before its tax limit", "10": "Arkansas credit",
           "11": "Dependent care benefits", "12": "Carried over from last year", "13": "Forfeited or carried forward", "14": "Benefits for the year", "15": "Care costs for the year", "16": "Smaller of lines 14 and 15", "17": "Primary's earned income for the benefits", "18": "Spouse's earned income for the benefits (or primary's again)",
           "19": "Smallest of lines 16 to 18", "20": "Most that can be left out", "22": "Benefits from an employer", "24": "Benefits that aren't taxed", "25": "Benefits that are taxed", "26": "Most care costs that count", "27": "Benefits already left out", "28": "Limit after benefits", "29": "Costs after benefits", "30": "Smaller of lines 28 and 29"},
    TUITION: {f"{n} {i}": f"{label}, form {i}" for i in range(1, 9) for n, label in (("2", "Tuition paid"), ("3", "Half of it"), ("4", "Most for that kind of school"), ("5", "Tuition deduction"))},
    TEACHER: columns({"1": "Books", "2": "School supplies", "3": "Computers and software", "4": "Athletic equipment", "5": "Food for students", "6": "Clothing for students", "7": "Classroom costs, up to the limit"}),
    LOAN: {"1": "Student loan interest", "2": "Interest up to the limit", "3": "Total income", "4": "Other adjustments", "5": "Modified income", "6": "Where the limit starts", "7": "Income over it", "8": "Share lost", "9": "Interest lost", "10": "Deduction"},
    IRA: {f"{k}{c}": f"{label}, {who}" for c, who in (("A", "primary"), ("B", "spouse")) for k, label in (("1", "Income where the deduction is gone"), ("2", "Arkansas income before the deduction"), ("3", "Income left"), ("4", "Most that can be deducted"), ("5", "Put in"), ("6", "IRA deduction"))},
}
ALWAYS = {MAIN: ("23A", "25A", "27A", "28A", "29A", "30", "33", "38"), GAINS: ("12A",)}


def pairs(names):
    """AR1000F page 2: {"8": 1} means column A is box 1 and column B is box 2."""
    return {f"{k}{c}": f"F_NR0-2-{n + i}" for k, n in names.items() for i, c in enumerate("AB")}


def triples(prefix, first, names):
    """A schedule with columns A, B and C, numbered across. Column C is for people who aren't full-year residents."""
    return {f"{k}{c}": f"{prefix}-{first + 3 * i + j}" for i, k in enumerate(names) for j, c in enumerate("AB") if k}


MAPS = {
    "ar1000f": {
        "first": "F_NR-1-4", "mi": "F_NR-1-5", "last": "F_NR-1-6", "ssn": "F_NR-1-8", "sp_first": "F_NR-1-9", "sp_mi": "F_NR-1-10", "sp_last": "F_NR-1-11", "sp_ssn": "F_NR-1-13", "street": "F_NR-1-14", "city": "F_NR-1-15", "state": "F_NR-1-16", "zip": "F_NR-1-17", "email": "F_NR-1-20", "sp_email": "F_NR-1-21",
        "extended": "F_NR-1-24/Yes", **{f"status{n}": f"F_NR-1-33/{n}" for n in range(1, 7)}, "child": "F_NR-1-34", "spouse_died": "F_NR-1-36",
        **{f"{who}_{k}": f"F_NR-1-{n}/Yes" for who, first in (("taxpayer", 37), ("spouse", 43)) for n, k in enumerate(("self", "older", "special", "blind", "deaf"), first)}, "one_parent": "F_NR-1-42/Yes",
        "boxes": "F_NR-1-48", "7A": "F_NR-1-49", **{f"kid_{k}{i}": f"F_NR-1-{47 + 3 * i + j}" for i in range(1, 7) for j, k in enumerate(("name", "ssn", "kin"))}, "kids": "F_NR-1-68", "7B": "F_NR-1-69", "7C": "F_NR-1-70",
        **pairs({"8": 1, "10": 6, "11": 9, "13": 15, "14": 18, "16": 24, "21": 44, "22": 47, "23": 50, "24": 53, "25": 56, "27": 60, "28": 62, "29": 64}), "9A": "F_NR0-2-4", "9B": "F_NR0-2-5", "17A": "F_NR0-2-27", "17B": "F_NR0-2-28",
        "18A gross": "F_NR0-2-29", "18A taxable": "F_NR0-2-30", "18A": "F_NR0-2-31", "18B gross": "F_NR0-2-33", "18B taxable": "F_NR0-2-34", "18B joint": "F_NR0-2-35", "18B": "F_NR0-2-36",
        "low": "F_NR0-2-59/Choice1", "standard": "F_NR0-2-59/Choice2", "itemized": "F_NR0-2-59/Choice3", "30": "F_NR0-2-66", **{str(n): f"F_NR0-2-{n + 36}" for n in range(32, 39)},
        "39A": "F_NR-3-1", "39B": "F_NR-3-1B", "40": "F_NR-3-2", "41": "F_NR-3-3", "certificate": "F_NR-3-5", "43": "F_NR-3-6", "44": "F_NR-3-7", "46": "F_NR-3-9", "47": "F_NR-3-10", "50": "F_NR-3-13", "51": "F_NR-3-14", "52C": "F_NR-3-17",
        "checking": "F_NR-3-19/Checking", "savings": "F_NR-3-19/Savings", **{f"routing{i}": f"F_NR-3-{20 + i}" for i in range(9)}, **{f"account{i}": f"F_NR-3-{29 + i}" for i in range(17)}, "deposit": "F_NR-3-46", "phone": "F_NR-3-76", "sp_phone": "F_NR-3-78"},
    "ar1000adj": {"name": "ADJ-1", "ssn": "ADJ-2", **triples("ADJ", 3, [str(n) for n in range(1, 12)]), **triples("ADJ", 38, [str(n) for n in range(12, 20)])},
    "ar-oi": {"name": "AROI-1", "ssn": "AROI-2", **triples("AROI", 3, [str(n) for n in range(1, 11)]), "11A": "AROI-32B", "11B": "AROI-32C", "20A": "AROI-54", "20B": "AROI-55"},
    "ar1000d": {"name": "D-1", "ssn": "D-2", "1": "D-3", "4": "D-13", "9": "D-31", **{f"{k}{c}": f"D-{n + i}" for k, n in (("3", 10), ("6", 20), ("7a", 23), ("7b", 26), ("11", 38), ("12", 41)) for i, c in enumerate("AB")}, "8A": "D-29", "8B": "D-30"},
    "ar3": {"name": "AR3-1", "ssn": "AR3-2", "6 what": "AR3-9", "21 what": "AR3-29",
            **{k: f"AR3-{n}" for k, n in {"1": 3, "2": 4, "3": 6, "4": 7, "5": 8, "6": 10, "7": 11, "8": 12, "10": 16, "12": 18, "13": 19, "15": 21, "16": 23, "17": 24, "19": 27, "20": 28, "21": 30, "22": 31, "23": 32, "24": 33, "25": 34, "26": 35, "29": 39, "30": 40, "31A": 41, "31B": 42, "32": 43, "33": 44, "34": 45, "35": 46}.items()}, "16 what": "AR3-22"},
    "ar4": {"name": "AR4-1", "ssn": "AR4-2", **{f"{part}{k}{i}": f"AR4-{first + 4 * (i - 1) + j}" for part, first in (("I", 3), ("II", 46)) for i in range(1, 11) for j, k in enumerate(("name", "A", "B"))},
            "I totalA": "AR4-43", "I totalB": "AR4-44", "II totalA": "AR4-86", "II totalB": "AR4-87", "III social security": ("AR4-89", "AR4-91"), "III railroad": ("AR4-92", "AR4-94"), "III other": ("AR4-99", "AR4-101"), "other what": "AR4-100", "III total": "AR4-102"},
    "ar1000tc": {"name": "TC-1", "ssn": "TC-2", "1": "TC-3", "5": "TC-7", "6": "TC-8", "7": "TC-8B", **{f"{k}{i}": f"TC-{7 + 2 * i + j}" for i in range(1, 7) for j, k in enumerate(("who", "number"))}, "9": "TC-40"},
    "ar2441": {"name": "AR41-1", "ssn": "AR41-2", **{f"{k}{i}": f"AR41-{4 * i + j}" for i in (1, 2) for j, k in enumerate(("provider", "where", "id", "paid"))},
               "kid_first1": "AR41-12", "kid_last1": "AR41-13", "kid_ssn1": "AR41-14", "kid_cost1": "AR41-15", "kid_first2": "AR41-16", "kid_last2": "AR41-17", "kid_ssn2": "AR41-18", "kid_cost2": "AR41-19",
               **{str(n): f"AR41-{17 + n}" for n in range(3, 8)}, "8": "AR41-25", "9": "AR41-26", "10": "AR41-27", **{str(n): f"AR41-{17 + n}" for n in range(11, 21)}, "22": "AR41-39", "24": "AR41-41", "25": "AR41-42", **{str(n): f"AR41-{17 + n}" for n in range(26, 31)}},
    "ar1075": {"name": "1075-1", "ssn": "1075-2", "student": "1075-3", "kin": "1075-4", "student_ssn": "1075-5", "school": "1075-6", **{k: f"1075-7/{v}" for k, v in SCHOOLS.items()}, "2": "1075-8", "3": "1075-9", "4": "1075-10", "5": "1075-11"},
    "ar1000ce": {"name": "CE-1", "ssn": "CE-2", "taxpayer": "CE-3/Choice1", "spouse": "CE-3/Choice2", "both": "CE-3/Choice3", **triples("CE", 4, [str(n) for n in range(1, 8)])},
}


def tax_on(income, data):
    """The regular tax table, which says "as much as" and "but less than", or the formula above it."""
    t = data["tax_table"]
    tax = under(t["rows"], income, None)
    return dollars(t["tax_at_over"] + (income - t["over"]) * D(t["percent_over"]) / 100) if tax is None else tax


def taxable_gain(long, short, limit, data):
    """AR1000D for one column. long and short are net amounts, and a loss is below zero."""
    r = data["capital_gain"]
    G = {"3": dollars(long), "6": min(0, dollars(short)), "11": max(0, dollars(short))}
    G["7a"] = G["3"] + G["6"]
    G["7b"] = min(G["7a"], r["most_counted"])
    G["8"] = percent(G["7b"], r["taxed_percent"]) if G["7b"] > 0 else G["7b"]
    G["12"] = max(-limit, G["8"] + G["11"])
    G["left"] = G["12"] - G["8"] - G["11"]
    return G


class Split:
    """Exact amounts by line and person. Something a couple owns together is half each."""

    def __init__(self, people):
        self.people, self.parts, self.missing = people, {}, []

    def add(self, line, who, amount, ask=""):
        """ask is what to say if the owner is missing and it turns out to matter."""
        amount = D(amount)
        if amount and who not in OWNERS:
            self.missing.append(ask)
        p = self.parts.setdefault(line, {"all": D(0), "spouse": D(0)})
        p["all"] += amount
        p["spouse"] += {"spouse": amount, "joint": amount / 2}.get(who, D(0))

    def get(self, line, way):
        """{column: dollars}. The two columns add up to the joint amount."""
        p = self.parts.get(line, {"all": D(0), "spouse": D(0)})
        whole, theirs = dollars(p["all"]), dollars(p["spouse"])
        return {"A": whole - theirs, "B": theirs} if way == "separate" else {"A": whole}


class Arkansas(State):
    CODE, NAME, KEY, AGENCY = "AR", "Arkansas", KEY, "Arkansas Department of Finance and Administration"
    MAPS = MAPS
    WANTS_EMPLOYER_IDS = False
    WRITE = staticmethod(lambda n: f"({-n})" if n < 0 else str(n))      # some boxes only hold 4 digits, so no commas
    OPTIONAL = ("extension_payment", "federal_extension", "filed_in_time", "stillborn_children", "loss_carryover_same", "loss_carryover_owner", "student_loan_owner", "us_government_dividends_spouse", "public_charities_only", "other_untaxed_income", "early_childhood_care",
                "texarkana_city_limits", "unclaimed_student_loan_interest")

    # ------------------------------------------------ income

    def plans(self, ret, fd, data):
        """{person: {"early", "gross", "taxable", "military", "railroad"}} in dollars, and the names of inherited accounts with no exemption."""
        out = {who: dict.fromkeys(("early", "gross", "taxable", "military", "railroad"), 0) for who in fd["people"]}
        inherited, taxed = [], {id(x): n for x, _, n in self.taxed_retirement(ret, fd["f1040"])}
        for i, x in enumerate(ret["retirement_income"], 1):
            name, n, code = f"retirement_income #{i}", taxed.get(id(x), 0), str(x.get("code")).upper()
            if not n:
                continue
            mine, kind = out[x["owner"]], "ira" if x["kind"] == "ira" else x.get("arkansas_kind")
            if kind not in ("ira", *KINDS):
                raise InputError(f"{name}: arkansas_kind is missing. Use employer for a pension, 401(k) or other plan from a job, military for retirement or survivor pay from the uniformed services, "
                                 "railroad for railroad retirement benefits from the federal board, or annuity for one they bought themselves.")
            if kind in ("military", "railroad"):
                mine[kind] += n
                continue
            exempt = kind == "employer" or kind == "ira" and code == "7"
            if code == "4" and kind != "annuity":
                exempt = flag(x, "inherited_from_spouse", name)
                if not exempt:
                    inherited.append(x["payer"])
            if exempt:
                mine["gross"] += dollars(money(x["box1"]))
                mine["taxable"] += n
            else:
                mine["early"] += n
        return out, inherited

    def income(self, ret, fd, q, data):
        """Everything that belongs to one spouse or the other, apart from retirement plans."""
        x, people = Split(fd["people"]), fd["people"]
        ask = "{}: owner is missing. " + WHY_OWNER
        military = self.by_person(q, "military_pay", people, "Active duty pay in box 1 of a W-2, with National Guard and Reserve pay. Arkansas doesn't tax it.")
        for who, n in military.items():
            if n > dollars(self.wages(fd, who)):
                raise InputError(f"{KEY}.military_pay is more than all the wages of the {who}.")
            x.add("9", who, n)
            x.add("8", who, -n)
        benefits = fd["f1040"]["1e"]
        for w in fd["w2s"]:
            x.add("8", w["owner"], money(w["box1"]))
            if benefits and money(w.get("box10")):
                x.add("8", w["owner"], benefits)
                benefits = 0
        for i, r in enumerate(ret["interest"], 1):
            x.add("10", r.get("owner"), money(r.get("amount")) - money(r.get("us_treasury")), ask.format(f"interest #{i}"))
        for r, name, taxed in self.other_bonds(ret, WHY_BONDS):
            x.add("10", r.get("owner"), taxed, ask.format(name))
        for i, r in enumerate(ret["dividends"], 1):
            x.add("11", r.get("owner"), money(r.get("ordinary")), ask.format(f"dividends #{i}"))
            x.add("long", r.get("owner"), dollars(money(r.get("capital_gain_distributions"))), ask.format(f"dividends #{i}"))
        self.fund_interest(ret, fd, q, x)
        for c in fd["sc"]:
            x.add("13", c["owner"], c["31"])
        self.sales(ret, q, x, ask)
        for r in ret["unemployment"]:
            x.add("21", r["owner"], money(r["amount"]) - money(r.get("repaid")))
        for who, h in fd["hsa"].items():
            x.add("OI 2", who, h.get("16", 0))
            x.add("ADJ 5", who, h["13"])
        for i, r in enumerate(ret["digital_income"], 1):
            x.add("OI 10", r.get("owner"), money(r.get("amount")), ask.format(f"digital_income #{i}"))
        return x

    def fund_interest(self, ret, fd, q, x):
        """Takes US government interest that came through funds out of dividends."""
        funds = money(q.get("us_government_dividends")) if ret["dividends"] else D(0)
        if ret["dividends"]:
            self.government_interest(fd, q)         # checks the answer
        if not funds:
            return
        owners = {r.get("owner") for r in ret["dividends"]}
        if len(owners) == 1:
            x.add("11", owners.pop(), -funds, "dividends: owner is missing. " + WHY_OWNER)
        elif q.get("us_government_dividends_spouse") is None:
            x.add("11", None, -funds, f"{KEY}.us_government_dividends_spouse is missing. The spouses own different funds. How much of us_government_dividends is the spouse's? Count half of a fund they own together.")
        else:
            theirs = money(q["us_government_dividends_spouse"], f"{KEY}.us_government_dividends_spouse")
            if theirs > funds:
                raise InputError(f"{KEY}.us_government_dividends_spouse is more than us_government_dividends.")
            x.add("11", "spouse", -theirs)
            x.add("11", "taxpayer", theirs - funds)

    def sales(self, ret, q, x, ask):
        from engine import sale_row
        for i, s in enumerate(ret["sales"], 1):
            term, row, proceeds, cost = sale_row(s, i, ret["tax_year"])
            x.add(term, s.get("owner"), row["h"] if row else proceeds - cost, ask.format(f"sales #{i}"))
        carried = {k: dollars(money(ret["capital_loss_carryover"][k])) for k in ("short", "long")}
        if any(carried.values()):
            if "loss_carryover_same" not in q:
                raise InputError(f"{KEY}.loss_carryover_same is missing. Stock losses were left over from last year. Is the amount left over on last year's Arkansas return the same as on the federal one? It usually is, unless they filed separately there or moved to Arkansas.")
            if not flag(q, "loss_carryover_same", KEY):
                raise Unsupported("Their loss carryover from last year isn't the same in Arkansas as on the federal return. This skill can't use two different amounts yet.")
            for k, n in carried.items():
                x.add(k, q.get("loss_carryover_owner"), -n, f"{KEY}.loss_carryover_owner is missing. Whose stock losses were left over from last year? " + WHY_OWNER)

    # ------------------------------------------------ adjustments

    def adjustments(self, ret, fd, q, x, data, notes):
        """The adjustments that don't depend on income. Returns the classroom costs for AR1000CE."""
        r, people = data["adjustments"], fd["people"]
        saved = self.people_in(q, "tuition_savings", people, 'Money put into a college savings (529) plan, with Arkansas plan money left over from the last four years: {"taxpayer": {"arkansas_plan": 1200}}. The other names are rolled_into_arkansas, for money moved in from another state\'s plan, and other_state_plan.')
        for who, plan in saved.items():
            if not isinstance(plan, dict) or set(plan) - set(PLANS):
                raise InputError(f"{KEY}.tuition_savings: for each person, use {', '.join(PLANS)}.")
            for k, n in plan.items():
                n = dollars(money(n, f"{KEY}.tuition_savings.{k}"))
                x.add("ADJ 2", who, min(n, r[PLANS[k]]))
                if k == "arkansas_plan" and n > r[PLANS[k]]:
                    notes.append(f"Arkansas: ${n - r[PLANS[k]]:,} of the college savings of the {who} is over this year's limit. It can come off in the next four years (AR1000ADJ, line 2). Keep a record.")
        for who, n in self.by_person(q, "able_contributions", people, "Money they put into an ABLE account, for someone with a disability. Count money left over from the last four years.").items():
            x.add("ADJ 18", who, min(n, r["able"]))
            if n > r["able"]:
                notes.append(f"Arkansas: ${n - r['able']:,} of the ABLE money of the {who} is over this year's limit. It can come off in the next four years (AR1000ADJ, line 18). Keep a record.")
        for who, n in self.by_person(q, "moving_expenses", people, "Costs of a move for a job or business that added at least 50 miles to the trip to work, and that nobody paid back. It's the total on Form AR3903.").items():
            x.add("ADJ 8", who, n)
        n = q.get("disabled_people")
        if isinstance(n, bool) or not isinstance(n, int) or n < 0:
            raise InputError(f"{KEY}.disabled_people is missing or isn't a whole number. How many people with a permanent disability did they support, each with a Form AR1000DC? Enter 0 if none.")
        x.add("ADJ 13", "taxpayer", n * r["disabled_person"])
        rooms = {}
        for who, costs in self.people_in(q, "teacher_expenses", people, 'Classroom costs of a teacher, counselor, principal or aide who worked at least 900 hours in the year, preschool to grade 12: {"taxpayer": {"supplies": 240}}. The names are ' + ", ".join(CLASSROOM) + ".").items():
            if not isinstance(costs, dict) or set(costs) - set(CLASSROOM):
                raise InputError(f"{KEY}.teacher_expenses: Form AR1000CE wants the costs by kind. For each person, use {', '.join(CLASSROOM)}.")
            row = [dollars(money(costs.get(k), f"{KEY}.teacher_expenses.{k}")) for k in CLASSROOM]
            if sum(row):
                rooms[who] = row + [min(sum(row), r["teacher"])]
                x.add("ADJ 17", who, rooms[who][-1])
        return rooms

    def ira(self, ret, fd, way, income, pay, data):
        """({column: deduction}, worksheet). income is Arkansas AGI before this deduction and the one for student loans, both columns together."""
        given_ = ret["adjustments"].get("ira") or {}
        put = {who: dollars(money(p.get("traditional"))) for who, p in given_.items()}
        cols, W = {"A": 0, "B": 0}, {}
        if not any(put.values()):
            return cols, W
        rules, r, year = data["ira"], fd["data"]["ira"], ret["tax_year"]
        covered = {who for who, p in given_.items() if p["covered_by_work_plan"]}
        for who, n in put.items():
            c = "B" if who == "spouse" else "A"
            most = limit = r["limit"] + (r["extra"] if year - fd["people"][who]["_born"].year >= r["extra_from_age"] else 0)
            if covered:
                start, end = rules["phaseout"][fd["status"]] if who in covered else rules["spouse_covered"]
                room = end - income
                if room <= 0:
                    most = 0
                elif room < end - start:
                    most = min(limit, max(r["minimum_deduction"], -(-room * limit // ((end - start) * 10)) * 10))
                W.update({f"1{c}": end, f"2{c}": income, f"3{c}": max(0, min(room, end - start))})
            if way == "separate":
                most = min(most, max(0, pay[c]))
            W.update({f"4{c}": most, f"5{c}": n, f"6{c}": min(n, most)})
            cols[c if way == "separate" else "A"] += min(n, most)
        return cols, W

    def loan(self, ret, fd, q, way, income, other, data):
        """({column: deduction}, worksheet)"""
        paid = money(ret["adjustments"].get("student_loan_interest"))
        if fd["claimed"]:
            paid += money(self.known_unclaimed(q), f"{KEY}.unclaimed_student_loan_interest")
        cols, r = {"A": 0, "B": 0}, data["student_loan"]
        if not paid:
            return cols, {}
        W = {"1": dollars(paid), "2": min(dollars(paid), r["limit"]), "3": income, "4": other, "5": income - other, "6": by_status(r["starts"], fd["status"])}
        W["7"] = max(0, W["5"] - W["6"])
        lost = min(D(1), D(W["7"]) / by_status(r["width"], fd["status"]))
        W["8"] = str(lost.quantize(D("0.001"), ROUND_HALF_UP))
        exact = min(paid, D(r["limit"]))
        W["10"] = dollars(exact - exact * lost)
        W["9"] = W["2"] - W["10"]
        cols["A"] = W["10"]
        if way == "separate":
            cols["B"] = {"spouse": W["10"], "joint": dollars(D(W["10"]) / 2)}.get(q.get("student_loan_owner"), 0)
            cols["A"] -= cols["B"]
        return cols, W

    def known_unclaimed(self, q):
        if q.get("unclaimed_student_loan_interest") is None:
            raise InputError(f"{KEY}.unclaimed_student_loan_interest is missing. Someone on this return can be claimed as a dependent, so the federal return leaves out student loan interest. Arkansas only leaves it out if someone did claim them. How much did they pay, if nobody claimed them? Enter 0 if none.")
        return q["unclaimed_student_loan_interest"]

    # ------------------------------------------------ deductions

    def deductions(self, ret, fd, q, data):
        """The answers behind Form AR3 that don't depend on income."""
        r, sa, people = data["itemized"], fd["sa"], fd["people"]
        if not flag(q, "all_deductions_listed", KEY):
            raise InputError(f"{KEY}.all_deductions_listed is false. Arkansas's standard deduction is only ${data['standard_deduction']:,} a person, so many people itemize there and not on the federal return. Put all medical bills, property tax, mortgage interest and gifts in itemized_deductions.")
        more = q.get("more_itemized_deductions")
        if not isinstance(more, dict) or set(more) - {"work_costs", "other_costs", "volunteer_firefighter", "gifts_left_over"}:
            raise InputError(f"{KEY}.more_itemized_deductions is missing or has a name this skill doesn't know. Arkansas still allows work_costs, other_costs, volunteer_firefighter and gifts_left_over. Use {{}} if none.")
        others = more.get("other_costs") or []
        if not isinstance(others, list) or any(not isinstance(x, dict) or not x.get("what") for x in others):
            raise InputError(f'{KEY}.more_itemized_deductions.other_costs is a list: [{{"what": "Union dues", "amount": 400}}].')
        fire = more.get("volunteer_firefighter") or {}
        if not isinstance(fire, dict) or set(fire) - set(people):
            raise InputError(f"{KEY}.more_itemized_deductions.volunteer_firefighter is by person: {' or '.join(people)}.")
        foreign = dollars(sum((money(x.get("foreign_tax_paid")) for x in ret["dividends"]), D(0)))
        S = {"1": sa["1"], "5": sa["5b"], "6": sa["5c"] + foreign, "8": sa["8a"], "10": sa["8c"], "cash": sa["11"], "goods": sa["12"], "old gifts": dollars(money(more.get("gifts_left_over"), "gifts_left_over")),
             "20": dollars(money(more.get("work_costs"), "work_costs")), "21": dollars(sum((money(x.get("amount"), "other_costs") for x in others), D(0))),
             "26": sum(min(dollars(money(n, "volunteer_firefighter")), r["firefighter"]) for n in fire.values())}
        S["21 what"] = "; ".join(x["what"] for x in others)
        S["6 what"] = "; ".join(f"{k} {n}" for k, n in (("Personal property", sa["5c"]), ("Foreign", foreign)) if n)
        T, rows = {}, []
        schools = q.get("college_tuition")
        if not isinstance(schools, list):
            raise InputError(f"{KEY}.college_tuition is missing. Arkansas has a deduction for half of college tuition, up to a limit. List what they paid for themselves or a dependent, after grants, and without fees, books or housing. "
                             'Like [{"student": "dependent 1", "school": "Example College", "kind": "four_year", "tuition": 4000}], or [] if none.')
        for i, x in enumerate(schools, 1):
            name, known = f"{KEY}.college_tuition #{i}", [*people, *(f"dependent {n}" for n in range(1, len(fd["deps"]) + 1))]
            if not isinstance(x, dict) or x.get("student") not in known or not x.get("school"):
                raise InputError(f"{name}: student has to be {', '.join(known)}, and school is its name.")
            if x.get("kind") not in SCHOOLS:
                raise InputError(f"{name}: kind has to be two_year, four_year or technical.")
            if any((x["student"], x["kind"]) == (y["student"], y["kind"]) for y in schools[:i - 1]):
                raise InputError(f"{name}: Arkansas wants one form for each student and kind of school. Add the tuition together, and list both schools.")
            if "tuition" not in x:
                raise InputError(f"{name}: tuition is missing.")
            paid = dollars(money(x["tuition"], f"{name} tuition"))
            T.update({f"2 {i}": paid, f"3 {i}": percent(paid, r["tuition_percent"]), f"4 {i}": r["tuition_most"][x["kind"]]})
            T[f"5 {i}"] = min(T[f"3 {i}"], T[f"4 {i}"])
            rows.append(x)
        S["19"] = sum(n for k, n in T.items() if k[0] == "5")
        return S, T, rows

    def itemized(self, q, known, agi, data):
        """AR3 lines 1 to 30, for this much Arkansas income."""
        r, income = data["itemized"], max(0, agi)
        S = {k: n for k, n in known.items() if k not in ("cash", "goods", "old gifts")}
        S["2"] = S["23"] = agi
        S["3"] = percent(income, r["medical_floor_percent"])
        S["4"] = max(0, S["1"] - S["3"])
        S["7"], S["12"] = S["5"] + S["6"], S["8"] + S["10"]
        cash, goods, old = known["cash"], known["goods"], known["old gifts"]
        room = whole = cash + goods + old
        if D(whole) * 100 > D(income) * r["ask_over_percent"]:
            sure = "public_charities_only" in q and flag(q, "public_charities_only", KEY)
            room = min(whole, percent(income, r["gifts_percent" if sure else "ask_over_percent"]))
        S["13"] = min(cash, room)
        S["15"] = min(goods, room - S["13"])
        S["16"] = min(old, room - S["13"] - S["15"])
        S["17"] = S["13"] + S["15"] + S["16"]
        S["over"] = whole - S["17"]
        S["22"] = S["20"] + S["21"]
        S["24"] = percent(income, r["costs_floor_percent"])
        S["25"] = max(0, S["22"] - S["24"])
        S["29"] = S["26"]
        S["30"] = sum(S[k] for k in ("4", "7", "12", "17", "19", "25", "29"))
        S["could be"] = S["30"] + S["over"] if "public_charities_only" not in q else 0      # what the answer could add
        return S

    # ------------------------------------------------ credits

    def small_credits(self, fd, q, data):
        """(AR1000TC lines that don't depend on income, the dependents with a disability)"""
        r, S = data["credits"], {}
        S["1"] = sum(self.by_person(q, "political_contributions", fd["people"], "Cash given to a candidate for an Arkansas office, an Arkansas political party or an approved committee, in 2025 or by April 15, 2026. Gifts for federal offices don't count.", r["political"]).values())
        births = q.get("stillborn_children", 0)
        if isinstance(births, bool) or not isinstance(births, int) or births < 0:
            raise InputError(f"{KEY}.stillborn_children needs a whole number.")
        S["5"] = births * r["stillborn"]
        x = q.get("developmentally_disabled")
        known = {f"dependent {i}": d for i, d in enumerate(fd["deps"], 1)}
        if not isinstance(x, dict) or set(x) - set(known):
            raise InputError(f'{KEY}.developmentally_disabled is missing or names someone who isn\'t a dependent. It\'s for a dependent with a developmental disability that Form AR1000-DD covers: {{"dependent 1": true}}. '
                             "Use true if Arkansas already has their Form AR1000-DD, false if it has to go with this return, and {} if nobody.")
        chosen = [(who, known[who], flag(x, who, f"{KEY}.developmentally_disabled")) for who in sorted(x)]
        S["7"] = len(chosen) * r["disability"]
        return S, chosen

    def care(self, ret, fd, q, data):
        """(AR2441 lines, how much of the credit is refundable)"""
        x = fd["care"]
        if not x:
            return {}, 0
        from credits import care_rate
        F, C = x["lines"], {}
        same = {"11": "12", "12": "13", "13": "14", "14": "15", "15": "16", "16": "17", "17": "18", "18": "19", "19": "20", "20": "21", "22": "23", "24": "25", "25": "26", "26": "27", "27": "28", "28": "29", "29": "30", "30": "31"}
        if "12" in F:
            C.update({k: F[v] for k, v in same.items() if v in F})
        C.update({k: F[k] for k in ("3", "4", "5", "6")})
        early = 0
        if C["6"]:
            C["7"] = fd["f1040"]["11a"]
            rate = care_rate(C["7"], fd["status"], fd["data"]["care"]["rates"])
            C["8"] = f".{rate:02d}"
            C["9"] = percent(C["6"], rate)
            C["10"] = percent(C["9"], data["credits"]["child_care_percent"])
            e = q.get("early_childhood_care")
            if not isinstance(e, dict):
                raise InputError(f"{KEY}.early_childhood_care is missing. Part of Arkansas's child care credit is paid even without tax, if the child was in an early childhood program the state approved. The program gives them Form AR1000EC with a number. "
                                 'Use {"cost": 3000, "certification_number": "..."}, or {} if they have no such form.')
            if e:
                if "cost" not in e or not e.get("certification_number"):
                    raise InputError(f"{KEY}.early_childhood_care needs cost and certification_number.")
                cost = min(dollars(money(e["cost"], f"{KEY}.early_childhood_care.cost")), C["6"])
                early = min(C["10"], percent(percent(cost, rate), data["credits"]["child_care_percent"]))
        return C, early

    # ------------------------------------------------ the return, one way

    def work(self, way, claims, low, K, data, standard=False):
        """Every line, for one way to file. standard is for the standard deduction when itemizing comes out between the two amounts below. claims has the people who use the $6,000 exemption. low is for the low income table, which nobody can use with an exemption. K has what doesn't change."""
        ret, fd, q, x = K["ret"], K["fd"], K["q"], K["income"]
        cols = "AB" if way == "separate" else "A"
        whose = {"A": ["taxpayer"], "B": ["spouse"]} if way == "separate" else {"A": list(fd["people"])}
        L, J, O, G, limit = {}, {}, {}, {}, data["capital_gain"]["loss_limit_each" if way == "separate" else "loss_limit"]
        got = {k: x.get(k, way) for k in ("8", "9", "10", "11", "13", "21", "long", "short", "OI 2", "OI 10", *(f"ADJ {n}" for n in (2, 5, 8, 13, 17, 18)))}
        for who, p in K["plans"].items():
            c = "B" if who == "spouse" else "A"
            home = c if way == "separate" else "A"
            pay = p["military"]
            L[f"18{c} gross"], L[f"18{c} taxable"] = p["gross"] + pay * low, p["taxable"] + pay * low
            off = min(L[f"18{c} taxable"], max(0, data["retirement_exemption"] - pay)) if who in claims else 0
            L["18B joint" if c == "B" and way == "joint" else f"18{c}"] = L[f"18{c} taxable"] - off
            L[f"16{home}"] = L.get(f"16{home}", 0) + p["early"]
            if not low:
                L[f"17{c}"] = pay
                L[f"9{c}"] = dollars(x.parts.get("9", {}).get("spouse", 0)) if c == "B" else dollars(x.parts.get("9", {}).get("all", 0)) - dollars(x.parts.get("9", {}).get("spouse", 0))
        for c in cols:
            for k in ("8", "10", "11", "13", "21"):
                L[f"{k}{c}"] = got[k][c]
            if low:
                L[f"8{c}"] += got["9"][c]
            g = taxable_gain(got["long"][c], got["short"][c], limit, data)
            G.update({f"{k}{c}": n for k, n in g.items()})
            L[f"14{c}"] = g["12"]
            O[f"2{c}"], O[f"10{c}"] = got["OI 2"][c], got["OI 10"][c]
            O[f"11{c}"] = O[f"20{c}"] = L[f"22{c}"] = O[f"2{c}"] + O[f"10{c}"]
            L[f"23{c}"] = sum(L.get(f"{k}{c}", 0) for k in ("8", "10", "11", "13", "14", "16", "18", "21", "22")) + (L.get("18B joint", 0) if c == "A" else 0)
            J.update({f"{n}{c}": got[f"ADJ {n}"][c] for n in (2, 5, 8, 13, 17, 18)})
        total = sum(L[f"23{c}"] for c in cols)
        base = sum(J.values())
        put, I = self.ira(ret, fd, way, total - base, {c: L[f"8{c}"] + L[f"13{c}"] for c in cols}, data)
        interest, W = self.loan(ret, fd, q, way, total, base + sum(put.values()), data)
        for c in cols:
            J[f"3{c}"], J[f"6{c}"] = put[c], interest[c]
            J[f"19{c}"] = L[f"24{c}"] = sum(J[f"{n}{c}"] for n in (2, 3, 5, 6, 8, 13, 17, 18))
            L[f"25{c}"] = L[f"23{c}"] - L[f"24{c}"]
        agi = sum(L[f"25{c}"] for c in cols)

        # Deduction and tax
        A, each = {}, data["standard_deduction"]
        S = self.itemized(q, K["deductions"], agi, data)
        allowed = sum(max(0, min(L[f"25{c}"], each * len(whose[c]))) for c in cols) if way == "separate" and not standard else each * len(fd["people"])
        if not low and S["30"] > allowed and all(L[f"25{c}"] >= 0 for c in cols):
            A = S
            L["27A"] = A["30"]
            if way == "separate":
                A["31A"], A["31B"], A["32"] = L["25A"], L["25B"], agi
                share = dollars(D(L["25A"]) * 100 / agi) if agi else 0
                A["33"], A["34"] = f"{share}%", percent(A["30"], share)
                A["35"] = A["30"] - A["34"]
                L["27A"], L["27B"] = A["34"], A["35"]
        for c in cols:
            if not A:
                L[f"27{c}"] = 0 if low else max(0, min(L[f"25{c}"], each * len(whose[c])))
            L[f"28{c}"] = max(0, L[f"25{c}"] - L[f"27{c}"])
            L[f"29{c}"] = up_to(data["low_income_table"][K["table"]], L[f"28{c}"], None) if low else tax_on(L[f"28{c}"], data)
        if low and L["29A"] is None:
            return None
        L["30"] = sum(L[f"29{c}"] for c in cols)
        L["32"] = percent((fd["s2"] or {}).get("8", 0), data["early_withdrawal_percent"])
        L["33"] = L["30"] + L["32"]

        # Credits
        boxes = []
        for who, p in fd["people"].items():
            old = p["_born"] <= date.fromisoformat(data["born_on_or_before_for_65"])
            boxes += [f"{who}_{k}" for k, yes in (("self", True), ("older", old), ("special", old and who not in claims), ("blind", p["blind"]), ("deaf", who in K["deaf"])) if yes]
        if fd["status"] in ("hoh", "qss"):
            boxes.append("one_parent")
        L["7A"], L["7B"] = len(boxes) * data["personal_credit"], len(fd["deps"]) * data["personal_credit"]
        L["34"] = L["7A"] + L["7B"]
        T = dict(K["credits"])
        T["6"] = sum(up_to(data["additional_credit"], L[f"28{c}"], 0) for c in cols) * (2 if way == "joint" else 1) if K["q"].get("filed_in_time") is not False else 0
        T["9"] = L["36"] = sum(T[k] for k in ("1", "5", "6", "7"))
        L["43"] = K["early"]
        L["35"] = K["care"].get("10", 0) - K["early"]
        L["37"] = L["34"] + L["35"] + L["36"]
        L["38"] = max(0, L["33"] - L["37"])
        return {"way": way, "low": low, "claims": claims, "L": L, "J": J, "O": O, "G": G, "A": A, "S": S, "I": I, "W": W, "TC": T, "boxes": boxes}

    def from_all_sources(self, best, K):
        """Total income for the low income table: everything they had, taxed or not, with no loss taken off. It leaves out what only they can tell."""
        ret, fd, L, G = K["ret"], K["fd"], best["L"], best["G"]
        n = sum(max(0, L.get(k, 0)) for k in ("8A", "10A", "11A", "13A", "16A", "18A", "18B joint", "21A", "22A"))
        n += max(0, G["7aA"] + G["11A"])
        n += sum(p["railroad"] for p in K["plans"].values()) + K["exempt"]["other"]
        return n + dollars(sum((money(x.get("box5")) for x in ret["ssa_1099"]), D(0)))

    def compute(self, ret, fd, q, data, notes):
        people, status = fd["people"], fd["status"]
        if status not in ("single", "hoh", "qss", "mfj"):
            raise Unsupported("Married couples who file two separate returns aren't supported.")
        couple = status == "mfj"
        self.stop_on(q, taxed_by_another_state="Another state taxed some of their income, so the return needs Arkansas's credit for tax paid to other states (AR1000TC, line 2). This skill doesn't do that yet.",
                     other_adjustments="They have something this skill's Arkansas return doesn't handle yet. references/states/ar.md lists what that covers.",
                     other_credits="They have an Arkansas credit this skill doesn't do yet. references/states/ar.md lists them.")
        if "texarkana" in str(ret["address"]["city"]).lower() or "texarkana_city_limits" in q:
            if "texarkana_city_limits" not in q:
                raise InputError(f"{KEY}.texarkana_city_limits is missing. Did they live inside the city limits of Texarkana, Arkansas? People who did don't pay Arkansas income tax.")
            if flag(q, "texarkana_city_limits", KEY):
                raise Unsupported("People who live inside the city limits of Texarkana, Arkansas don't pay Arkansas income tax. They still file a return, with the exemption on AR1000ADJ line 1 and Form AR-TX from their employer. This skill doesn't do that yet.")
        jobs = self.w2s(fd)
        x = self.income(ret, fd, q, data)
        plans, inherited = self.plans(ret, fd, data)
        rooms = self.adjustments(ret, fd, q, x, data, notes)
        fixed, T, schools = self.deductions(ret, fd, q, data)
        small, disabled = self.small_credits(fd, q, data)
        if len(disabled) > data["credits"]["rows_of_disabled"]:
            raise Unsupported("AR1000TC has room for six people with a developmental disability.")
        deaf = self.people_in(q, "deaf", people, 'Are they deaf? For this credit, the average hearing loss in the better ear is 86 decibels or worse. Use {"taxpayer": true}, or {} if neither is.')
        C, early = self.care(ret, fd, q, data)
        bonds = sum((money(b.get(f"{KEY}_exempt")) for b in ret["tax_exempt_interest"]), D(0))
        untaxed = dollars(sum((money(r.get("us_treasury")) for r in ret["interest"]), D(0)) + bonds + (money(q.get("us_government_dividends")) if ret["dividends"] else 0))
        exempt = {"social security": dollars(sum((money(b.get("box5")) for b in ret["ssa_1099"]), D(0))), "railroad": sum(p["railroad"] for p in plans.values()), "other": untaxed}
        group = "single" if status == "single" else f"{'joint' if couple else 'head'}_{2 if len(fd['deps']) > 1 else 1}"
        K = {"ret": ret, "fd": fd, "q": q, "income": x, "plans": plans, "deductions": fixed, "credits": small, "care": C, "early": early, "deaf": {who for who in deaf if flag(deaf, who, f"{KEY}.deaf")}, "exempt": exempt, "table": group}

        # Every way they can file. The first one wins a tie.
        used = [who for who, p in plans.items() if p["taxable"] and p["military"] < data["retirement_exemption"]]
        choices = [frozenset(who for who, yes in zip(used, take) if yes) for take in product((True, False), repeat=len(used))]
        best = joint = min((self.work("joint" if couple else "single", c, False, K, data) for c in choices), key=lambda w: w["L"]["38"])
        if couple and joint["L"]["38"]:
            best = self.apart(q, x, choices, K, data, joint)
        if best["L"]["38"]:
            best = self.low_income(q, K, data, best)
        L, A = best["L"], best["A"]
        if "filed_in_time" in q:
            flag(q, "filed_in_time", KEY)
        elif L["33"] > L["37"] - best["TC"]["6"] and best["TC"]["6"]:
            raise InputError(f"{KEY}.filed_in_time is missing. There's a credit for lower incomes, but only on a return that's filed on time. Was it, or will it be, mailed by April 15, {data['year'] + 1}, or by November 15 with an extension? Use true or false.")
        if L["38"] and not best["low"] and best["S"]["over"] and best["S"]["could be"] > data["standard_deduction"] * len(people):
            raise InputError(f"{KEY}.public_charities_only is missing. Their gifts are more than {data['itemized']['ask_over_percent']}% of their Arkansas income, so a limit applies. Did every gift go to a public charity, such as a church, school, hospital or a group most people can give to? "
                             "It's false if any went to a private foundation, a veterans' group, a fraternal society or a cemetery.")

        # Page 3
        L["39A"] = dollars(sum((tax for *_, tax in jobs), D(0)))
        L["39B"] = dollars(sum((tax for *_, tax in self.payers(ret, people)), D(0)))
        L["40"] = self.estimated(ret) + self.last_years_credit(q, "It's line 48 of last year's Form AR1000F.")
        L["41"] = self.extension(q)
        L["44"] = L["46"] = sum(L[k] for k in ("39A", "39B", "40", "41", "43"))
        L["47"] = L["50"] = max(0, L["46"] - L["38"])
        L["51"] = L["52C"] = max(0, L["38"] - L["46"])

        separate, G = best["way"] == "separate", {}
        if any(n for k, n in best["G"].items() if not k.startswith("left")):
            whole = {k: x.get(k, "joint")["A"] for k in ("long", "short")}
            G = {**best["G"], "1": whole["long"], "4": min(0, whole["short"]), "9": max(0, whole["short"])}
        rows = {} if not self.wants_ar4(L, exempt, data) else self.ar4(ret, q, separate, data)
        AR4L = {**{f"{part} total{c}": L.get(f"{k}{c}", 0) for part, k in (("I", "10"), ("II", "11")) for c in "AB"}, **{f"III {k}": n for k, n in exempt.items()}, "III total": sum(exempt.values())} if rows else {}
        CE = {}
        for who, row in rooms.items():
            c = "B" if who == "spouse" and separate else "A"
            for i, n in enumerate(row, 1):
                CE[f"{i}{c}"] = CE.get(f"{i}{c}", 0) + n
        partial = any(best["I"].get(f"5{c}", 0) > best["I"].get(f"6{c}", 0) for c in "AB")
        self.explain(fd, q, best, joint, used, inherited, data, notes)
        cover = [("Arkansas adjusted gross income (line 25)", L["25A"] + L.get("25B", 0)), ("Arkansas net tax (line 38)", L["38"])]
        cover += [(name, n) for name, n in (("Tax withheld (lines 39A and 39B)", L["39A"] + L["39B"]), ("Estimated and extension payments (lines 40 and 41)", L["40"] + L["41"]), ("Early childhood credit (line 43)", L["43"])) if n]
        values = {MAIN: L, ADJ: best["J"] if any(best["J"].values()) else {}, OI: best["O"] if any(best["O"].values()) else {}, GAINS: G, AR3: A, AR4: AR4L, TC: best["TC"] if best["TC"]["9"] else {}, CARE: C if C.get("10") or C.get("11") else {}, TUITION: T if A else {}, TEACHER: CE,
                  LOAN: best["W"], IRA: best["I"] if partial else {}}
        return {"refund": L["50"], "owed": L["51"], "cover": cover, "sheets": line_sheets(LABELS, values, ALWAYS), "V": values, "way": best["way"], "low": best["low"], "boxes": best["boxes"], "payers": rows, "schools": schools if A else [], "disabled": disabled, "teachers": list(rooms)}

    def apart(self, q, x, choices, K, data, joint):
        """Separately on the same return, if both had income and it's cheaper."""
        if K["fd"]["claimed"] or money(K["ret"]["adjustments"].get("student_loan_interest")):
            paid = money(K["ret"]["adjustments"].get("student_loan_interest")) + money(q.get("unclaimed_student_loan_interest"))
            if paid and q.get("student_loan_owner") not in OWNERS:
                x.missing.append(f"{KEY}.student_loan_owner is missing. Who paid the student loan interest? " + WHY_OWNER)
        if x.missing:
            raise InputError(x.missing[0])
        ways = [w for w in (self.work("separate", c, False, K, data, standard) for c in choices for standard in (False, True)) if w["L"]["23A"] > 0 and w["L"]["23B"] > 0]
        return min([joint, *ways], key=lambda w: w["L"]["38"])

    def low_income(self, q, K, data, best):
        """The low income table, if it's cheaper and their income from all sources is low enough. It means giving up every exclusion."""
        way = "single" if K["fd"]["status"] != "mfj" else "joint"
        low = self.work(way, frozenset(), True, K, data)
        most = data["low_income_table"][K["table"]][-1][0]
        if not low or low["L"]["38"] >= best["L"]["38"] or self.from_all_sources(low, K) > most:
            return best
        if q.get("other_untaxed_income") is None:
            raise InputError(f"{KEY}.other_untaxed_income is missing. The low income tax table could save them money, but it counts all income up to ${most:,}, even what isn't taxed. How much did they get that isn't in this file? "
                             "Examples are VA and workers' compensation benefits, disability benefits and child support. Enter 0 if none.")
        return best if self.from_all_sources(low, K) + self.amount(q, "other_untaxed_income", "") > most else low

    def explain(self, fd, q, best, joint, used, inherited, data, notes):
        L = best["L"]
        if best["way"] == "separate":
            notes.append(f"Arkansas: they file separately on the same return (filing status 4). It saves ${joint['L']['38'] - L['38']:,} over a joint return.")
        if best["low"]:
            notes.append("Arkansas: this return uses the low income tax table. It's for people who don't use the $6,000 retirement exemption or leave out military pay, and don't itemize.")
        for who in fd["people"]:
            if who in used and who not in best["claims"] and not best["low"]:
                notes.append(f"Arkansas: the {who} doesn't use the ${data['retirement_exemption']:,} exemption for retirement income. The \"65 Special\" credit of ${data['personal_credit']} lowers the tax more, and they can't have both.")
        for payer in inherited:
            notes.append(f"Arkansas: the money from {payer} was inherited from someone other than a spouse. The booklet only gives the ${data['retirement_exemption']:,} exemption to a surviving spouse, so none is taken. They can ask the state at 501-682-1100.")
        left = sum(best["G"].get(f"left{c}", 0) for c in "AB")
        if left:
            notes.append(f"Arkansas: ${left:,} of stock losses is left for next year's Arkansas return. " + (f"Each spouse can only use ${data['capital_gain']['loss_limit_each']:,} a year when they file separately on the same return, so this may not match the federal amount. " if best["way"] == "separate" else "") + "Keep Form AR1000D.")
        I = best["I"]
        lost = sum(I.get(f"5{c}", 0) - I.get(f"6{c}", 0) for c in "AB")
        if lost:
            notes.append(f"Arkansas: ${lost:,} of the IRA contributions doesn't come off Arkansas income, though it does on the federal return. Keep a record, because that part shouldn't be taxed again when it comes out.")
        A = best["A"]
        if A and A["over"]:
            notes.append(f"Arkansas: ${A['over']:,} of their gifts to charity is over this year's limit there. It may count in the next five years (Form AR3, line 16). Keep a record.")
        if q.get("filed_in_time") is False and L["38"] and any(L.get(f"28{c}", 0) <= data["additional_credit"][-1][0] for c in ("AB" if best["way"] == "separate" else "A")):
            notes.append("Arkansas: no additional tax credit for lower incomes, because it's only for a return that's filed on time.")
        if A and best["way"] == "separate" and A["30"] <= data["standard_deduction"] * 2:
            notes.append(f"Arkansas: they itemize ${A['30']:,}, which is less than two standard deductions. It's still the larger amount here, because one of them has less income than a standard deduction. Page 14 of the booklet can also be read the other way. They can ask the state at 501-682-1100.")
        rule = data["underpayment"]
        if L["38"] >= rule["from"] and L["44"] * 100 < L["38"] * rule["paid_percent"]:
            notes.append(f"Arkansas may charge a penalty, because the tax is ${rule['from']:,} or more and less than {rule['paid_percent']}% of it was paid during the year. Lines 52A and 52B are left blank, and the state can bill them. Form AR2210 shows how it's figured and who is excused.")
        notes.append("Arkansas: if they bought things without sales tax, they owe use tax. It isn't on this return. It goes on Form CU-1, on page 17 of the AR1000F booklet, and is mailed on its own.")

    # ------------------------------------------------ the packet

    def wants_ar4(self, L, exempt, data):
        most = data["schedule_ar4_from"]
        return any(L[f"{k}A"] + L.get(f"{k}B", 0) >= most for k in ("10", "11")) or any(exempt.values())

    def ar4(self, ret, q, separate, data):
        """{"I": rows, "II": rows, "list": names left off}. Each row is (payer, column A, column B)."""
        def row(name, who, amount):
            whole = dollars(amount)
            theirs = {"spouse": whole, "joint": dollars(D(amount) / 2)}.get(who, 0) if separate else 0
            return name, whole - theirs, theirs
        one = [row(r["payer"], r.get("owner"), money(r.get("amount")) - money(r.get("us_treasury"))) for r in ret["interest"]]
        one += [row(r.get("payer") or "Bond interest", r.get("owner"), taxed) for r, _, taxed in self.other_bonds(ret, WHY_BONDS)]
        two = [row(r["payer"], r.get("owner"), money(r.get("ordinary"))) for r in ret["dividends"]]
        funds = dollars(money(q.get("us_government_dividends"))) if ret["dividends"] else 0
        if funds:
            owners = {r.get("owner") for r in ret["dividends"]}
            theirs = 0 if not separate else row("", owners.pop(), funds)[2] if len(owners) == 1 else dollars(money(q.get("us_government_dividends_spouse")))
            two.append(("Less US government interest", theirs - funds, -theirs))
        out, room = {"list": []}, data["ar4_rows"]
        for part, rows in (("I", one), ("II", two)):
            rows = [r for r in rows if r[1] or r[2]]
            if len(rows) > room:
                rest = rows[room - 1:]
                out["list"] += [r[0] for r in rest]
                rows = rows[:room - 1] + [("Others, on the attached list", sum(r[1] for r in rest), sum(r[2] for r in rest))]
            out[part] = rows
        return out

    def forms(self, ret, fd, st, private, folder):
        V, L, people = st["V"], st["V"][MAIN], fd["people"]
        me = private.get("taxpayer_ssn") or ""
        head = {"name": full_name(people["taxpayer"]), "ssn": me}
        v = self.page_one(ret, fd, st, private)
        gaps = {**v, "ssn": f"{me[:3]}{' ' * 10}{me[3:5]}{' ' * 7}{me[5:]}" if me else ""}     # pages 2 and 3 have printed dashes
        out = [(MAIN, [*self.fill(folder, st, "ar1000f", v)[:1], *self.fill(folder, st, "ar1000f", gaps)[1:]])]
        plain = {ADJ: "ar1000adj", OI: "ar-oi", GAINS: "ar1000d"}
        for name, form in plain.items():
            if V[name]:
                out.append((name, self.fill(folder, st, form, {**lines({k: n for k, n in V[name].items() if k in MAPS[form]}, ("12A", "7aA", "8A") if name == GAINS else ("19A", "20A")), **head})[:1]))
        if V[AR3]:
            out.append((AR3, self.fill(folder, st, "ar3", {**lines({k: n for k, n in V[AR3].items() if k in MAPS["ar3"]}, ("4", "25", "30")), **head, "33": V[AR3].get("33", "").rstrip("%")})[:1]))
        for i, x in enumerate(st["schools"], 1):
            who = x["student"]
            p = people.get(who) or fd["deps"][int(who.split()[1]) - 1]
            v = {**head, "student": full_name(p), "kin": {"taxpayer": "Self", "spouse": "Spouse"}.get(who) or p["relationship"], "student_ssn": anyone_ssn(who, private), "school": x["school"], x["kind"]: True}
            out.append((TUITION, self.fill(folder, st, "ar1075", {**v, **{n: V[TUITION][f"{n} {i}"] for n in "2345"}})[:1]))
        if V[AR4]:
            v = {**lines(V[AR4]), **head, "other what": "US government and Arkansas interest" if V[AR4]["III other"] else ""}
            for part in ("I", "II"):
                for i, (name, a, b) in enumerate(st["payers"][part], 1):
                    v.update({f"{part}name{i}": name, f"{part}A{i}": a or None, f"{part}B{i}": b or None})
            out.append((AR4, self.fill(folder, st, "ar4", v)[:1]))
        if V[TC]:
            v = {**lines({k: n for k, n in V[TC].items() if k in MAPS["ar1000tc"]}), **head}
            for i, (who, p, _) in enumerate(st["disabled"], 1):
                v.update({f"who{i}": f"{p['first']} {surname(p)}"[:25], f"number{i}": anyone_ssn(who, private)})
            out.append((TC, self.fill(folder, st, "ar1000tc", v)[:1]))
        if V[CARE]:
            out.append((CARE, self.care_form(folder, st, fd, head, private)))
        if V[TEACHER]:
            who = "both" if len(st["teachers"]) == 2 else st["teachers"][0]
            out.append((TEACHER, self.fill(folder, st, "ar1000ce", {**lines(V[TEACHER]), **head, who: True})[:1]))
        if self.federal_pages(fd, L):
            out.append((FEDERAL_COPY, None))
        return out

    def federal_pages(self, fd, L):
        """Forms Arkansas wants a copy of: Schedules C and D, Form 8889, and the tax on early withdrawals."""
        return bool(fd["sc"] or fd["sd"] or fd["hsa"] or L["32"])

    def page_one(self, ret, fd, st, private):
        V, L, people, status = st["V"], st["V"][MAIN], fd["people"], fd["status"]
        v = {k: n for k, n in self.person_values(ret, fd, private).items() if k in ("ssn", "last", "sp_ssn", "sp_last", "city", "state", "zip", "email")}
        v["street"] = " ".join(str(t) for t in (ret["address"]["street"], ret["address"].get("apt") and f"Apt {ret['address']['apt']}") if t)
        for who, k in (("taxpayer", ""), ("spouse", "sp_")):
            p = people.get(who) or {}
            digits = "".join(c for c in str(p.get("phone") or "") if c.isdigit())
            v.update({f"{k}first": p.get("first"), f"{k}mi": (p.get("middle_initial") or "")[:1], f"{k}phone": f"{digits[:3]}-{digits[3:6]}-{digits[6:]}" if len(digits) == 10 else ""})
        if "spouse" in people:
            v["sp_email"] = people["spouse"].get("email")
        number = {"single": 1, "mfj": 4 if st["way"] == "separate" else 2, "hoh": 3, "qss": 6}[status]
        child = ret.get("qualifying_person_name") if not any(d["qualifying_child"] for d in fd["deps"]) else ""
        if status == "qss" and child:
            number = 3          # status 6 needs a child who is a dependent. Head of household doesn't, and the tax is the same.
        v.update({f"status{number}": True, "child": child if number == 3 else "", "spouse_died": str(ret.get("spouse_death_year") or "") if number == 6 else "", **dict.fromkeys(st["boxes"], True), "boxes": len(st["boxes"]), "extended": self.extended(ret[KEY])})
        numbers = private.get("dependent_ssns") or []
        for i, d in enumerate(fd["deps"], 1):
            v.update({f"kid_name{i}": f"{d['first']} {surname(d)}", f"kid_ssn{i}": numbers[i - 1] if i <= len(numbers) else "", f"kid_kin{i}": d["relationship"]})
        if fd["deps"]:
            v["kids"] = len(fd["deps"])
        v["low" if st["low"] else "itemized" if V[AR3] else "standard"] = True
        zeros = [f"{k}{c}" for k in ("23", "25", "27", "28", "29") for c in ("AB" if st["way"] == "separate" else "A")] + ["30", "33", "37", "38", "44", "46"]
        v.update(lines({k: n for k, n in L.items() if k in MAPS["ar1000f"]}, zeros))
        v["7C"] = L["34"]
        if L["43"]:
            v["certificate"] = str(ret[KEY]["early_childhood_care"]["certification_number"])
        if L["50"] and private.get("routing"):
            v.update({**{f"routing{i}": c for i, c in enumerate(private["routing"])}, **{f"account{i}": c for i, c in enumerate(private["account"])}, private["account_type"]: True, "deposit": L["50"]})
        return v

    def care_form(self, folder, st, fd, head, private):
        C, x = st["V"][CARE], fd["care"]
        v = {**lines(C), **head, "ssn": ssn(head["ssn"]), "8": C.get("8", "").lstrip(".")}      # the form prints the point
        for i, p in enumerate(x["providers"][:2], 1):
            v.update({f"provider{i}": p["name"], f"where{i}": p["address"], f"id{i}": provider_id(p, i - 1, private), f"paid{i}": p["paid"]})
        for i, p in enumerate(x["people"][:2], 1):
            v.update({f"kid_first{i}": p["first"], f"kid_last{i}": p["last"], f"kid_ssn{i}": ssn(anyone_ssn(p["who"], private)), f"kid_cost{i}": p["expenses"]})
        return self.fill(folder, st, "ar2441", v)[:2 if C.get("11") else 1]

    def filing(self, ret, fd, st, private):
        V, data, q, L = st["V"], st["data"], ret[KEY], st["V"][MAIN]
        attach = [("Staple the state copy of each W-2 to the left edge of page 1.", "Do the same with each 1099-R and 1099-G.")] if fd["w2s"] or ret["retirement_income"] or ret["unemployment"] else []
        where = "The blank form is on the state's income tax forms page at dfa.arkansas.gov."
        if st["payers"] and st["payers"]["list"]:
            attach.append("Add a list of the payers that didn't fit on Form AR4, with each amount: " + ", ".join(st["payers"]["list"]) + ".")
        if V[CARE] and (len(fd["care"]["providers"]) > 2 or len(fd["care"]["people"]) > 2):
            attach.append("Add a page to Form AR2441 with the third care provider or child. It needs the same facts as the form's table.")
        if any(V[OI].get(f"10{c}") for c in "AB"):
            attach.append("Add a page that says line 10 of Form AR-OI is crypto rewards.")
        if V[AR3]:
            if V[AR3]["15"]:
                attach.append("Add a page that lists the goods you gave away: what, when, to whom, and how you set the value (Form AR3, line 15).")
            if V[AR3]["20"]:
                attach.append(("Fill in Form AR2106", f"for the ${V[AR3]['20']:,} of work costs, and add it. " + where))
        for key, form, why in (("8", "AR3903", "for the moving expenses"), ("13", "AR1000DC", "for each person with a permanent disability")):
            if any(V[ADJ].get(f"{key}{c}") for c in "AB"):
                attach.append((f"Fill in Form {form}", f"{why}, and add it. " + where))
        for _, p, on_file in st["disabled"]:
            if not on_file:
                attach.append(f"Add Form AR1000-DD for {p['first']}, filled in by a doctor or other examiner. " + where)
        if V[TC].get("5"):
            attach.append("Add the certificate of birth resulting in stillbirth.")
        if L["43"]:
            attach.append("Add Form AR1000EC from the early childhood program.")
        write = [] if private.get("care_provider_ids") or not V[CARE] or not fd["care"]["providers"] else ["Write each care provider's tax number on Form AR2441, line 1."]
        if V[CARE].get("11"):
            write.append("Check \"No\" on Form AR2441, line 21. The file has no box there to fill in.")
        write.append("You can add your driver's license or state ID number on page 1. It's optional.")
        return {"write": write, "attach": attach, "sign": "Form AR1000F, page 3",
                "ssn_where": "They go on all three pages of Form AR1000F and at the top of each schedule. The children's go in the table on page 1.",
                "bank_where": "on Form AR1000F page 3, under line 52C" if L["50"] else "",
                "pay": "The easiest way is atap.arkansas.gov. To pay by check, make it out to \"Department of Finance and Administration\", write your Social Security number and \"2025\" on it, and add Form AR1000V from the state's forms page.",
                "address": data["mail"]["refund" if L["50"] else "no_refund"]}
