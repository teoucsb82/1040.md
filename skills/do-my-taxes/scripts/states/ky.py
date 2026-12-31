"""Kentucky, full-year residents: Form 740 with Schedules M, A, ITC, P and KW-2, and Form 8863-K."""
import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal as D

import credits as federal_credits
from common import SKILL, InputError, Unsupported, day, dollars, flag, money
from names import anyone_ssn, full_name, given, ssn, surname
from pdfkit import lines
from states.base import FEDERAL_COPY, State, line_sheets, percent

KEY = "kentucky"
MAIN, M, ITEMIZED, ITC, FAMILY, P, COLLEGE, KW2 = "Form 740", "Schedule M", "Schedule A", "Schedule ITC", "Family size worksheet", "Schedule P", "Form 8863-K", "Schedule KW-2"
KINDS = ("government", "railroad", "other")
PARTIES = {"democratic": "Demo", "republican": "Republican", "none": "No Desig"}
OWNERS = ("taxpayer", "spouse", "joint")
WHY_OWNER = "Kentucky lets a couple work out their tax apart on one return, which can lower it. Use taxpayer, spouse, or joint if they own it together."


def columns(names):
    """{"5A": ..., "5B": ...}. Column A is the spouse on a combined return. Column B is everyone else."""
    return {f"{k}{c}": f"{label}, column {c}" for k, label in names.items() for c in "AB"}


LABELS = {
    MAIN: {
        **columns({"5": "Federal adjusted gross income", "6": "Additions (Schedule M)", "7": "Income with additions", "8": "Subtractions (Schedule M)", "9": "Kentucky adjusted gross income", "10": "Deduction", "11": "Taxable income", "12": "Tax",
                   "14": "Total tax", "16": "Tax after business credits", "17": "Personal tax credits (Schedule ITC)", "18": "Tax after personal credits"}),
        "19": "Tax, both columns", "20": "Family size", "21": "Family size tax credit", "22": "Tax after family size credit", "23": "Education tuition tax credit (Form 8863-K)", "24 form": "Child care credit on federal Form 2441, line 11", "24": "Child and dependent care credit",
        "26": "Income tax", "27": "Use tax", "28": "Total tax with use tax", "30": "Total tax to pay", "31a": "Kentucky tax withheld (Schedule KW-2)", "31b": "Estimated and extension payments", "31e": "Development area tax credit (West End of Louisville)", "32": "Payments and refundable credits",
        "33": "Additional tax due", "36": "Amount you owe", "37": "Amount you overpaid", "41": "Refund"},
    M: columns({"1": "Interest from other states' bonds", "6": "Total additions", "7": "Taxable state tax refund", "8": "Interest from US government bonds", "9": "Retirement income that isn't taxed", "10": "Taxable Social Security and railroad benefits", "13": "Active duty military pay",
                "14": "Election worker pay", "15": "Subtractions", "17": "Total subtractions"}),
    ITEMIZED: {"1": "Mortgage interest and points on Form 1098", "3": "Points not on Form 1098", "6": "Total interest", "7": "Gifts by cash or check", "8": "Gifts of goods", "11": "Total gifts", "15": "Itemized deductions"},
    ITC: {"1": "65 or older, taxpayer", "2": "Blind, taxpayer", "3": "Kentucky National Guard, taxpayer", "4": "Taxpayer's credit", "5": "65 or older, spouse", "6": "Blind, spouse", "7": "Kentucky National Guard, spouse", "8": "Spouse's credit",
          "9": "Credit for one person", "10": "Combined return, column B", "11": "Combined return, column A", "12": "Joint return"},
    FAMILY: {"a": "Federal adjusted gross income, zero or more", "c": "Interest from other states' bonds", "e": "Total from the federal return", "f": "Kentucky adjusted gross income, zero or more", "i": "Total from the Kentucky return", "j": "Modified gross income"},
    P: {f"{k} {c}": f"{label}, column {c}" for k, label in (("1a", "Government pension, retired before 1998"), ("1b", "Government pension earned before 1998, and railroad benefits"), ("1c", "Exempt retirement income"), ("2", "Other retirement income"),
                                                          ("3", "Part of line 2 that isn't taxed"), ("4", "Total that isn't taxed")) for c in "AB"},
    COLLEGE: {**{f"1{k} {i}": f"{label}, student {i}" for i in (1, 2) for k, label in (("c", "College costs"), ("d", "Costs over the first part"), ("e", "Part of the rest that counts"), ("f", "American opportunity amount"))},
              "2": "American opportunity amounts", "3": "Share left after the income limit (federal Form 8863, line 6)", "4": "American opportunity credit before Kentucky's share", **{f"5d {i}": f"Lifetime learning costs, student {i}" for i in (1, 2)}, "6": "Lifetime learning costs", "7": "Costs that count",
              "8": "Lifetime learning amount", "9": "Share left after the income limit (federal Form 8863, line 17)", "10": "Lifetime learning credit before Kentucky's share", "11": "Both credits before Kentucky's share", "12": "Kentucky's share", "13": "Tax the credit can lower",
              "14": "Credit from earlier years", "15": "Tax left", "16": "This year's credit used", "17": "Education tuition tax credit", "18": "This year's credit left for later", "19": "Tax the old credits can lower",
              **{str(20 + i): f"Credit left over from {5 - i} year{'s' if i < 4 else ''} ago" for i in range(5)}, "25": "All credit left over", "26": "Tax after the first of those years", "27": "Second year's credit left for later", "28": "Tax after the second year", "29": "Third year's credit left for later",
              "30": "Tax after the third year", "31": "Fourth year's credit left for later", "32": "Tax after the fourth year", "33": "Last year's credit left for later", "34": "Old credit used"},
    KW2: {"11E": "Kentucky wages on W-2s", "11F": "Kentucky tax on W-2s", "17E": "Kentucky income on 1099s", "17F": "Kentucky tax on 1099s", "18": "Total Kentucky tax withheld"},
}
ALWAYS = {MAIN: ("5B", "9B", "11B", "12B", "19", "26", "28")}

MAPS = {
    "740": {
        "name": "740Name", "ssn": "740PrimarySSN", "sp_ssn": "740SpouseSSN", "street": "740StreetAddress2", "city": "740City", "state": "740State", "zip": "740Zip",
        "single": "740FilingStatus/Single", "combined": "740FilingStatus/Combined", "joint": "740FilingStatus/Joint",
        **{f"party_{who}_{k}": f"{box}/{v}" for who, box in (("taxpayer", "740PolPartyTP"), ("spouse", "740PolPartySpouse")) for k, v in PARTIES.items()},
        **{f"{n}{c}": f"740Line{n}{c}" for n in (*range(5, 13), 14, 16, 17, 18) for c in "AB"}, "19": "740Line19",
        **{f"size{n}": f"740FSCheckbox/{n}" for n in (1, 2, 3, 4)}, "decimal": "740Line21FSTCdecimal", "percent": "740Line21FSTCPercentage", "24 form": "740Line24 from federal form 2441-K, line 11",
        **{k: f"740Line{k}" for k in ("21", "22", "23", "24", "26", "27", "28", "30", "31a", "31b", "31e", "32", "33", "36", "37", "41")},
        "phone": "740DaytimePhoneNum", "no_federal_copy": "740Enclose1040Checkbox/Yes"},
    "schedule-m": {"name": "SchMTPName", "ssn": "SchMTPSSN", "14a": "SchMLine14(a)Text", **{f"{n}{c}": f"SchMLine{n}{c}" for n in (1, 6, 7, 8, 9, 10, 13, 14, 15, 17) for c in "AB"}},
    "schedule-a": {"name": "740ATPName", "ssn": "740ATPSSN", **{k: f"740ALine{k}" for k in ("1", "3", "6", "7", "8", "11", "15")}},
    "schedule-itc": {"name": "SchITCTPName", "ssn": "SchITCTPSSN", "dob": "SchITCSecBTPDOB", "sp_dob": "SchITCSecBSpouseDOB", **{str(n): f"SchITCSecBLine{n}" for n in range(1, 13)},
                     **{f"{k}{i}": f"{box}{i}{end}" for i in (1, 2, 3) for k, box, end in (("kid_name", "SchITCDepenentName", ""), ("kid_ssn", "SchITCSecBDepSSN", ""), ("kid_kin", "SchITCSecBDepRelationship", ""), ("kid_yes", "SchITCSecBQualChildCheckbox", "/Yes"))}},
    "schedule-p": {"name": "SchPTPName", "ssn": "SchPSSN",
                   **{f"{k}{i}": f"{box}{i}" for i in (1, 2) for k, box in (("a_name", "SchPLine1(a)Name"), ("a_date", "SchPLine1Date"), ("a_A", "SchPLine1ColA"), ("a_B", "TSchPLine1ColB"))},
                   **{f"{k}{i}": f"{box}{i}" for i in (1, 2, 3) for k, box in (("b_name", "SchPLine1(b)Name"), ("b_date", "Text30SchPLine1(b)Date"), ("b_taxed", "Text30SchPLine1(b)TaxPen"), ("b_percent", "Text30SchPLine1(b)ExemptPerc"),
                                                                             ("b_A", "Text30SchPLine1(b)ColA"), ("b_B", "Text30SchPLine1(b)ColB"))},
                   "1a A": "SchPLine1ColATotal", "1a B": "TSchPLine1ColBTotal", "1b A": "Text30SchPLine1(b)ColATotal", "1b B": "Text30SchPLine1(b)ColBTotal", "1c A": "Text30SchPLine1(c)ColA", "1c B": "Text30SchPLine1(c)ColB",
                   **{f"{n} {c}": f"Text30SchPLine{n}{c}" for n in (2, 3, 4) for c in "AB"}},
    "8863-k": {"name": "8863KTPName", "ssn": "8863KTPSSN", "yes": ("8863KPart1KYInstitutionCheckbox/Yes", "8863KPart1KYUnderGradStudiesCheckbox/Yes", "8863KPart1KYFilingStatusCheckbox/Yes"),
               **{f"{k}{i}": f"{box}{i}" for i in (1, 2) for k, box in (("a_name", "8863KStudentName"), ("a_ssn", "8863KStudentSSN"), ("a_school", "8863KInstitutionName"), ("a_where", "8863KInstitutionAddress"),
                                                                       ("b_name", "8863KLLCStudentName"), ("b_ssn", "8863KLLCStudentSSN"), ("b_school", "8863KPart3KYInstitutionName"), ("b_where", "8863KPart3KYInstitutionAddress"), ("5d ", "8863KLine5(d)"))},
               **{f"1{c} {i}": f"8863KLine1column{c}{i}" for i in (1, 2) for c in "cdef"}, "9": "8863KLine9e", **{str(n): f"8863KLine{n}" for n in (2, 3, 4, 6, 7, 8, *range(10, 35))},
               **{f"left{c}": f"8863KWorksheetLine{c}" for c in "ABCDE"}},
    "kw-2": {"name": "KW2-NameOnReturn", "ssn": "KW2PrimarySSN", "sp_ssn": "KW2SecondarySSN", **{f"{n}{c}": f"KW2PartILine{n}{c}" for n in range(1, 11) for c in "ABCEF"},
             **{f"{n}{c}": f"KW2PartIILine{n}{'c' if (n, c) == (13, 'C') else c}" for n in range(12, 17) for c in "ACEF"}, "11E": "KW2PartILine11E", "11F": "KW2PartILine11F", "17E": "KW2PartIILine17E", "17F": "KW2PartIILine17F", "18": "KW2PartIIILine18F"},
}


def family_percent(income, size, data):
    """The table on Schedule ITC, page 2: "is over" and "is not over"."""
    f = data["family_size"]
    return next((share for top, share in zip(f["not_over"][str(size)], f["percents"]) if income <= top), 0)


class Spouse:
    """The spouse's part of each amount on a combined return. Something the couple owns together is half each."""

    def __init__(self):
        self.parts = {}

    def add(self, line, who, amount, name=""):
        amount = D(amount)
        if amount and who not in OWNERS:
            raise InputError(f"{name}: owner is missing. {WHY_OWNER}")
        self.parts[line] = self.parts.get(line, D(0)) + {"spouse": amount, "joint": amount / 2}.get(who, D(0))


class Kentucky(State):
    CODE, NAME, KEY, AGENCY = "KY", "Kentucky", KEY, "Kentucky Department of Revenue"
    SAME_TAX = ("IL", "IN", "MI", "OH", "VA", "WV", "WI")
    MAPS = MAPS
    WRITE = staticmethod(lambda n: f"{n:,}")        # a loss has a minus sign in front
    OPTIONAL = ("extension_payment", "political_party", "loss_carryover_owner", "student_loan_owner", "us_government_dividends_spouse", "public_charities_only")

    # ------------------------------------------------ income

    def pensions(self, ret, fd, data):
        """({person: what isn't taxed}, {person: Schedule P lines}, Schedule P rows). Schedule P is empty when nobody needs it."""
        r, people = data["pension"], fd["people"]
        mine = {who: [] for who in people}
        for x, name, taxed in self.taxed_retirement(ret, fd["f1040"]):
            mine[x["owner"]].append((x, name, taxed))
        off, form, rows = {}, {}, {"a": [], "b": []}
        for who, plans in mine.items():
            total, parts = sum(taxed for *_, taxed in plans), {"1a": 0, "1b": 0}
            for x, name, taxed in plans if total > r["most"] else ():
                kind = "other" if x["kind"] == "ira" else x.get("kentucky_kind")
                if kind not in KINDS:
                    raise InputError(f"{name}: kentucky_kind is missing. The {who} has more than ${r['most']:,} of retirement income, and Kentucky doesn't tax some of the rest. Use government for a pension from the federal government, Kentucky or a Kentucky "
                                     "city, county or school, railroad for railroad retirement, or other. A 401(k), 457, TSP or other savings plan is other.")
                if kind == "other":
                    continue
                retired = day(x.get("retired_on"), f"{name}: retired_on")
                early = retired < date.fromisoformat(r["service_before"])
                share = D(100) if early or kind == "railroad" else self.exempt_share(x, name)
                if not share:
                    continue
                exempt = percent(taxed, share)
                parts["1a" if early else "1b"] += exempt
                rows["a" if early else "b"].append({"who": who, "name": x.get("payer") or "", "date": retired.strftime("%m/%d/%Y"), "taxed": taxed, "percent": f"{share.normalize():f}", "exempt": exempt})
            exempt = parts["1a"] + parts["1b"]
            form[who] = {**parts, "1c": exempt, "2": total - exempt, "3": min(total - exempt, r["most"])}
            off[who] = form[who]["4"] = exempt + form[who]["3"]
        if not rows["a"] and not rows["b"]:
            return off, {}, rows
        if len(rows["a"]) > r["rows_retired_before"] or len(rows["b"]) > r["rows_retired_after"]:
            raise Unsupported(f"Schedule P has room for {r['rows_retired_before']} pensions from before 1998 and {r['rows_retired_after']} from after. This return has more.")
        return off, form, rows

    def exempt_share(self, x, name):
        """The part of a government pension earned before 1998, as a percentage with two decimals."""
        if x.get("exempt_percent") is not None:
            share = money(x["exempt_percent"], f"{name} exempt_percent")
            if share > 100:
                raise InputError(f"{name}: exempt_percent can't be more than 100. Write 33.33% as \"33.33\".")
        else:
            months = [x.get(k) for k in ("all_service_months", "after_1997_service_months")]
            if any(isinstance(n, bool) or not isinstance(n, int) or n < 0 for n in months) or not months[0]:
                raise InputError(f"{name}: Kentucky doesn't tax the part of this pension earned before 1998. Enter exempt_percent if last year's Schedule P or the retirement system has it. Otherwise enter all_service_months and after_1997_service_months, in whole months.")
            if months[1] > months[0]:
                raise InputError(f"{name}: after_1997_service_months is more than all_service_months.")
            share = D(months[0] - months[1]) * 100 / months[0]
        return share.quantize(D("0.01"), ROUND_HALF_UP)

    def paid_for_service(self, q, fd):
        """{"13": {person: active duty pay}, "14": {person: election work pay}}"""
        out = {"13": self.by_person(q, "military_pay", fd["people"], "Active duty pay in box 1 of a W-2, with National Guard and Reserve training. Kentucky doesn't tax it."),
               "14": self.by_person(q, "election_work_pay", fd["people"], "Pay for working at a polling place or for the training, if it's in box 1 of a W-2.")}
        for who in fd["people"]:
            if sum(x.get(who, 0) for x in out.values()) > dollars(self.wages(fd, who)):
                raise InputError(f"{KEY}: military_pay and election_work_pay come to more than all the wages of the {who}.")
        return out

    def whose(self, ret, fd, q):
        """(the spouse's part of each line, whether both spouses had income). Raises InputError when a question is needed first."""
        F, s1, x = fd["f1040"], fd["s1"] or {}, Spouse()
        got = dict.fromkeys(OWNERS, D(0))

        def add(who, amount, name=""):
            x.add("5", who, amount, name)
            if who in got and amount > 0:
                got[who] += D(amount)
        benefits = F["1e"]
        for w in fd["w2s"]:
            add(w["owner"], money(w["box1"]))
            if benefits and money(w.get("box10")):
                add(w["owner"], benefits)
                benefits = 0
        for section, key in (("interest", "amount"), ("dividends", "ordinary"), ("digital_income", "amount")):
            for i, r in enumerate(ret[section], 1):
                add(r.get("owner"), money(r.get(key)), f"{section} #{i}")
        for i, r in enumerate(ret["interest"], 1):
            x.add("8", r.get("owner"), money(r.get("us_treasury")), f"interest #{i}")
        self.fund_interest(ret, q, x)
        for r, name, taxed in self.other_bonds(ret, "Interest from bonds of Kentucky and its cities, counties and schools, or from Puerto Rico, Guam or the US Virgin Islands."):
            x.add("1", r.get("owner"), taxed, name)

        for who, amount in self.gains(ret, fd, q).items():
            add(who, amount)
        for c in fd["sc"]:
            x.add("5", c["owner"], c["31"])
            got[c["owner"]] += c["1"]
        for who, se in fd["se"].items():
            x.add("5", who, -se["13"])
        for who, h in fd["hsa"].items():
            add(who, h.get("16", 0))
            x.add("5", who, -h["13"])
        asked = ret["adjustments"]
        for who, paid in (asked.get("educator_expenses") or {}).items():
            x.add("5", who, -min(money(paid), D(fd["data"]["educator_limit"])))
        if s1.get("20"):
            for who, p in asked["ira"].items():
                x.add("5", who, -money(p.get("traditional")))
        if s1.get("21"):
            x.add("5", self.owner(q, "student_loan_owner", "Who paid the student loan interest?"), -s1["21"])
        for r in ret["unemployment"]:
            add(r["owner"], money(r["amount"]) - money(r.get("repaid")))
        for line in ("5", "7"):
            x.add(line, "joint", s1.get("1", 0))
        for r, _, taxed in self.taxed_retirement(ret, F):
            add(r["owner"], taxed)
        benefits = sum(money(b["box5"]) for b in ret["ssa_1099"])
        for r in ret["ssa_1099"] if F["6b"] else ():
            part = F["6b"] * money(r["box5"]) / benefits
            add(r["owner"], part)
            x.add("10", r["owner"], part)
        return {k: dollars(v) for k, v in x.parts.items()}, all(got[who] + got["joint"] > 0 for who in ("taxpayer", "spouse"))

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
            x.add("8", owners.pop(), funds, "dividends")
        else:
            theirs = self.amount(q, "us_government_dividends_spouse", "The spouses own different funds. How much of us_government_dividends is the spouse's? Count half of a fund they own together.")
            if theirs > dollars(funds):
                raise InputError(f"{KEY}.us_government_dividends_spouse is more than us_government_dividends.")
            x.add("8", "spouse", theirs)

    def gains(self, ret, fd, q):
        """{person: gain or loss}, adding up to Form 1040 line 7a. Each has their own, and only the yearly limit of a joint loss counts."""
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
            x.add("gain", who, amount, name)
            total += amount
        theirs = x.parts.get("gain", D(0))
        own = {"taxpayer": total - theirs, "spouse": theirs}
        if total < F["7a"]:             # the yearly limit on losses belongs to whoever had them
            losses, room = -sum(v for v in own.values() if v < 0), F["7a"] - sum(v for v in own.values() if v > 0)
            own = {who: room * -v / losses if v < 0 else v for who, v in own.items()}
        return own

    # ------------------------------------------------ deductions and credits

    def itemized(self, fd, q, income, data, notes):
        """Kentucky Schedule A. income is Kentucky adjusted gross income, which limits gifts."""
        if not flag(q, "all_deductions_listed", KEY):
            raise InputError(f"{KEY}.all_deductions_listed is false. Kentucky's standard deduction is only ${data['standard_deduction']:,}, so many people itemize there and not on the federal return. Put all mortgage interest, points and gifts to charity in itemized_deductions.")
        sa, r = fd["sa"], data["charity"]
        cash, goods = sa["11"], sa["12"]
        S = {"1": sa["8a"], "3": sa["8c"], "7": cash, "8": goods}
        if D(cash + goods) * 100 > D(max(0, income)) * r["ask_over_percent"] and income > data["standard_deduction"]:
            if "public_charities_only" not in q:
                raise InputError(f"{KEY}.public_charities_only is missing. Their gifts are more than {r['ask_over_percent']}% of their Kentucky income, so a limit applies. Did every gift go to a public charity, such as a church, school, hospital or a group most people can give to? "
                                 "It's false if any went to a private foundation, a veterans' group, a fraternal society or a cemetery.")
            if flag(q, "public_charities_only", KEY):
                S["7"] = min(cash, percent(income, r["cash_percent"]))
                S["8"] = min(goods, max(0, percent(income, r["public_percent"]) - S["7"]))
            else:
                S["7"] = min(cash, percent(income, r["ask_over_percent"]))
                S["8"] = min(goods, percent(income, r["ask_over_percent"]) - S["7"])
        S["6"], S["11"] = S["1"] + S["3"], S["7"] + S["8"]
        S["15"] = S["6"] + S["11"]
        S["over"] = cash + goods - S["11"]
        return S

    def personal(self, fd, q, data, notes):
        """({ITC line: amount}, {person: credit})"""
        r, guard = data["personal_credits"], self.people_in(q, "national_guard", fd["people"], "Were they in the Kentucky National Guard on December 31? Reserves and other states' Guard don't count. Use {\"taxpayer\": true}, or {} if neither was.")
        S, each = {}, {}
        cutoff = date.fromisoformat(data["born_before_for_65"])
        for who, first in (("taxpayer", 1), ("spouse", 5)):
            p = fd["people"].get(who)
            if not p:
                continue
            S[str(first)] = r["older"] if p["_born"] < cutoff else 0
            S[str(first + 1)] = r["blind"] if p["blind"] else 0
            S[str(first + 2)] = r["national_guard"] if who in guard and flag(guard, who, f"{KEY}.national_guard") else 0
            each[who] = S[str(first + 3)] = min(sum(S[str(first + i)] for i in range(3)), r["most_each"])
            if p["_born"] == cutoff:
                notes.append(f"Kentucky: the {who} was born on {cutoff:%B} 1, {cutoff.year}. The federal rules count them as 65 the day before, but Kentucky's form asks for someone who was 65 on or before December 31. So the ${r['older']} credit isn't on this return. "
                             "They can ask the Department of Revenue, 502-564-4581.")
        return S, each

    def household(self, ret, fd, q, least, taxed, data, notes):
        """(family size, or None for no credit, the qualifying children). least is the smallest their modified gross income could be."""
        top = data["family_size"]["not_over"]["4"][-1]
        if least > top or not taxed:
            return None, []
        kids = [d for d in fd["deps"] if d["qualifying_child"] and d["lived_with_you_over_half_year"]]
        others = q.get("other_children")
        if not isinstance(others, list):
            raise InputError(f"{KEY}.other_children is missing. With this income, Kentucky's credit depends on family size. List their own children who lived with them more than half the year but are claimed by the other parent under a divorce or custody agreement: "
                             '[{"first": "Ana", "last": "Sample", "relationship": "Daughter"}]. Use [] if none.')
        for i, c in enumerate(others, 1):
            for k in ("first", "last", "relationship"):
                if not isinstance(c, dict) or not c.get(k):
                    raise InputError(f"{KEY}.other_children #{i}: {k} is missing.")
        if "spouse" in fd["people"] and not flag(q, "spouses_lived_together", KEY):
            notes.append("Kentucky: the family size tax credit is for couples who live together (KRS 141.066). They didn't, so it isn't on this return. The instructions for Schedule ITC say someone married who lived apart all year counts as a family of one, "
                         "so they may still get some of it. They can ask the Department of Revenue, 502-564-4581.")
            return None, []
        kids = kids + others
        return min(len(fd["people"]) + len(kids), 4), kids

    def tuition(self, ret, fd, q, data):
        """What doesn't depend on the tax: Form 8863-K lines 1 to 12, the students, and each earlier year's credit."""
        r, fed, year = data["tuition_credit"], fd["s8863"], ret["tax_year"]
        old = q.get("education_credit_left_over")
        years = [str(year - r["years_kept"] + i) for i in range(r["years_kept"])]
        if not isinstance(old, dict) or set(old) - set(years):
            raise InputError(f"{KEY}.education_credit_left_over is missing or has a year that's too old. It's the part of Kentucky's tuition credit they couldn't use before, from the worksheet on last year's Form 8863-K. Answer by the year it came from, {years[0]} to {years[-1]}, like {{\"{years[-1]}\": 120}}, or {{}} if none.")
        left = [dollars(money(old.get(y), f"{KEY}.education_credit_left_over")) for y in years]
        S, students, copy = {}, {"a": [], "b": []}, None
        if not ret["education"]:
            return S, students, left, copy
        if fed is None:             # no federal tax left to lower. Kentucky's form still wants the lines before that limit.
            whole = federal_credits.education(ret, fd["people"], fd["deps"], fd["status"], fd["data"], [])
            fed = copy = federal_credits.education_credit(ret, whole, fd["f1040"]["11a"], sum(s.get("30", 0) + s.get("31", 0) for s in whole), fd["people"], fd["status"], fd["data"], [])
            if copy:
                copy["19"] = 0
        paid = q.get("kentucky_college")
        whose = {x["student"] for x in ret["education"]}
        if not isinstance(paid, dict) or set(paid) - whose:
            raise InputError(f"{KEY}.kentucky_college is missing or names someone who isn't in education. For each student, it's the part of their costs that was for undergraduate classes at a school in Kentucky, after tax-free help: {{\"{sorted(whose)[0]}\": 3000}}. Use {{}} if none.")
        if fed is None:             # their income is over the federal limit
            return S, students, left, copy
        entries = {x["student"]: x for x in ret["education"]}
        for s in fed["students"]:
            exact = money(paid.get(s["student"]), f"{KEY}.kentucky_college")
            x = entries[s["student"]]
            cost, kind = max(D(0), money(x["paid"]) + (money(x["other_books"]) if "27" in s else 0) - money(x["tax_free_help"])), "a" if "27" in s else "b"
            if exact >= cost + 1:
                raise InputError(f"{KEY}.kentucky_college: the {s['student']}'s amount is more than all of their costs on the federal return, ${dollars(cost):,}.")
            if not dollars(exact):
                continue
            schools = [c for c in s["schools"] if re.search(r",\s*(KY|Kentucky)\b", c["address"])]
            if not schools:
                raise InputError(f"{KEY}.kentucky_college: the {s['student']}'s school has no Kentucky address. Write it like \"1 College Road, Lexington, KY 40506\". A school outside Kentucky doesn't count.")
            students[kind].append({**s, "cost": dollars(exact), "schools": schools})
        for kind, name in (("a", "American opportunity"), ("b", "lifetime learning")):
            if len(students[kind]) > 2:
                raise Unsupported(f"Form 8863-K has room for two students in its {name} part. This return has more.")
        if not students["a"] and not students["b"]:
            return S, students, left, None
        for i, s in enumerate(students["a"], 1):
            S[f"1c {i}"] = min(s["cost"], r["american_most"])
            S[f"1d {i}"] = max(0, S[f"1c {i}"] - r["american_full"])
            S[f"1e {i}"] = percent(S[f"1d {i}"], r["american_part_percent"])
            S[f"1f {i}"] = S[f"1e {i}"] + r["american_full"] if S[f"1d {i}"] else S[f"1c {i}"]
        S["2"] = sum(S.get(f"1f {i}", 0) for i in (1, 2))
        if S["2"]:
            S["3"] = self.share(fed, "6")
            S["4"] = min(dollars(S["2"] * D(S["3"])), fed["7"])
        for i, s in enumerate(students["b"], 1):
            S[f"5d {i}"] = s["cost"]
        S["6"] = sum(S.get(f"5d {i}", 0) for i in (1, 2))
        if S["6"]:
            S["7"] = min(S["6"], r["lifetime_most"])
            S["8"] = percent(S["7"], r["lifetime_percent"])
            S["9"] = self.share(fed, "17")
            S["10"] = min(dollars(S["8"] * D(S["9"])), fed["18"])
        S["11"] = S.get("4", 0) + S.get("10", 0)
        S["12"] = percent(S["11"], r["kentucky_percent"])
        return S, students, left, copy

    @staticmethod
    def share(fed, line):
        """Kentucky's form has room for three decimals."""
        return str(D(f"{fed[line + '_whole']}.{fed[line + '_part']}").quantize(D("0.001"), ROUND_HALF_UP))

    @staticmethod
    def tuition_used(first, left, tax):
        """The rest of Form 8863-K, with old credits first. tax is Form 740 line 22."""
        S = dict(first)
        if not S and not any(left):
            return {}
        if any(left):
            S["19"] = room = tax
            S.update({str(20 + i): x for i, x in enumerate(left)})
            S["25"], S["34"] = sum(left), min(tax, sum(left))
            for i, x in enumerate(left):                    # lines 26 to 33: what each year uses, and what it leaves
                if i:
                    S[str(25 + 2 * i)] = max(0, x - room)
                room = max(0, room - x)
                if i < len(left) - 1:
                    S[str(26 + 2 * i)] = room
        S["13"], S["14"] = tax, S.get("34", 0)
        S["15"] = S["13"] - S["14"]
        S["16"] = min(S["15"], S.get("12", 0))
        S["17"], S["18"] = S["14"] + S["16"], max(0, S.get("12", 0) - S["15"])
        return S

    # ------------------------------------------------ the return, one way

    def work(self, way, changes, deduct, known, data):
        """Every line that depends on how a couple files. changes is {column: {Schedule M line or "5": amount}}."""
        L, S, W = {}, {}, {}
        for c, x in changes.items():
            S.update({f"{k}{c}": n for k, n in x.items() if k != "5"})
            S[f"6{c}"] = x["1"]
            S[f"15{c}"] = S[f"17{c}"] = sum(x[k] for k in ("7", "8", "9", "10", "13", "14"))
            L[f"5{c}"], L[f"6{c}"], L[f"8{c}"] = x["5"], S[f"6{c}"], S[f"17{c}"]
            L[f"7{c}"] = L[f"5{c}"] + L[f"6{c}"]
            L[f"9{c}"] = L[f"7{c}"] - L[f"8{c}"]
            L[f"10{c}"] = deduct
            L[f"11{c}"] = max(0, L[f"9{c}"] - deduct)
            L[f"12{c}"] = L[f"14{c}"] = L[f"16{c}"] = percent(L[f"11{c}"], data["tax_percent"])
            L[f"17{c}"] = known["personal"][{"A": "spouse", "B": "taxpayer"}[c]] if way == "combined" else sum(known["personal"].values())
            L[f"18{c}"] = max(0, L[f"16{c}"] - L[f"17{c}"])
        L["19"] = sum(L[f"18{c}"] for c in changes)
        W["a"], W["c"] = sum(max(0, L[f"5{c}"]) for c in changes), known["bonds"]
        W["e"] = W["a"] + W["c"]
        W["f"] = W["i"] = sum(max(0, L[f"9{c}"]) for c in changes)
        W["j"] = max(W["e"], W["i"])
        L["share"] = family_percent(W["j"], known["size"], data) if known["size"] else 0
        L["21"] = percent(L["19"], L["share"])
        L["20"] = known["size"] if L["21"] else 0
        L["22"] = L["19"] - L["21"]
        T = self.tuition_used(known["tuition"], known["left"], L["22"])
        L["23"] = T.get("17", 0)
        L["24 form"], L["24"] = known["care"], percent(known["care"], data["child_care_percent"])
        L["26"] = max(0, L["22"] - L["23"] - L["24"])
        waits = sum(T.get(k, 0) for k in ("18", "27", "29", "31", "33"))
        return {"way": way, "L": L, "M": S, "W": W, "T": T, "waits": waits, "rank": (L["26"], -waits)}

    def compute(self, ret, fd, q, data, notes):
        F, people, status = fd["f1040"], fd["people"], fd["status"]
        if status not in ("single", "hoh", "qss", "mfj"):
            raise Unsupported("Married couples who file separate returns aren't supported.")
        couple = status == "mfj"
        self.stop_on(q, taxed_by_another_state="Another state taxed some of their income, so the return needs Kentucky's credit for tax paid to other states (Schedule ITC, line 6). This skill doesn't do that yet.",
                     other_adjustments="They have something this skill's Kentucky return doesn't handle yet. references/states/ky.md lists what that covers.",
                     other_credits="Kentucky's business and investment credits aren't supported.")
        wages = self.w2s(fd)

        # What both ways of filing share
        off, P1, rows = self.pensions(ret, fd, data)
        pay = self.paid_for_service(q, fd)
        bonds = dollars(sum((x for *_, x in self.other_bonds(ret, "Interest from bonds of Kentucky and its cities, counties and schools, or from Puerto Rico, Guam or the US Virgin Islands.")), D(0)))
        whole = {"5": F["11a"], "1": bonds, "7": (fd["s1"] or {}).get("1", 0), "8": self.government_interest(fd, q), "9": sum(off.values()), "10": F["6b"], "13": sum(pay["13"].values()), "14": sum(pay["14"].values())}
        income = whole["5"] + whole["1"] - sum(whole[k] for k in ("7", "8", "9", "10", "13", "14"))
        A = self.itemized(fd, q, income, data, notes)
        deduct = max(A["15"], data["standard_deduction"])
        ITC1, credit = self.personal(fd, q, data, notes)
        tuition, students, left, copy = self.tuition(ret, fd, q, data)
        least = max(0, F["11a"]) + bonds
        size, kids = self.household(ret, fd, q, least, income > deduct, data, notes)
        known = {"personal": credit, "bonds": bonds, "size": size, "tuition": tuition, "left": left, "care": (fd["s3"] or {}).get("2", 0)}
        best = self.work("joint" if couple else "single", {"B": whole}, deduct, known, data)

        # Two columns get two standard deductions. With one flat rate, nothing else about them lowers the tax.
        joint = best
        if couple and best["rank"][0] + best["L"]["23"] and deduct < 2 * data["standard_deduction"]:
            theirs, both = self.whose(ret, fd, q)
            if both:
                a = {k: theirs.get(k, 0) for k in whole}
                a.update({"9": off["spouse"], "13": pay["13"].get("spouse", 0), "14": pay["14"].get("spouse", 0)})
                other = self.work("combined", {"A": a, "B": {k: whole[k] - a[k] for k in whole}}, data["standard_deduction"], known, data)
                best = min(best, other, key=lambda x: x["rank"])
        way, L, T = best["way"], best["L"], best["T"]
        itemizes = way != "combined" and A["15"] > data["standard_deduction"]

        # Page 2
        L["27"] = self.use_tax(q, L["9B"] + L.get("9A", 0), data["use_tax_table"])
        if q["use_tax"] == "table":
            self.amount(q, "use_tax_large_items", f"The table leaves out things that cost ${data['use_tax_large_item']:,} or more each. It's what those cost, if no sales tax was paid.")
            L["27"] += percent(money(q["use_tax_large_items"]), data["use_tax_percent"])
        L["28"] = L["30"] = L["26"] + L["27"]
        K, slips = self.withholding(ret, fd, wages)
        L["31a"] = K.get("18", 0)
        L["31b"] = self.estimated(ret) + self.last_years_credit(q, "It's line 40 of last year's Form 740.") + self.extension(q)
        L["31e"] = self.west_end(ret, q)
        L["32"] = L["31a"] + L["31b"] + L["31e"]
        L["33"] = L["36"] = max(0, L["30"] - L["32"])
        L["37"] = L["41"] = max(0, L["32"] - L["30"])

        S = dict(ITC1)
        if way == "combined":
            S["10"], S["11"] = credit["taxpayer"], credit["spouse"]
        else:
            S["12" if couple else "9"] = sum(credit.values())
        SP = {f"{k} {'A' if who == 'spouse' else 'B'}": n for who, x in P1.items() for k, n in x.items()}
        self.explain(ret, fd, q, best, joint, A if itemizes else {}, T, data, notes)
        cover = [("Kentucky adjusted gross income (line 9)", L["9B"] + L.get("9A", 0)), ("Kentucky income tax (line 26)", L["26"])]
        cover += [(n, L[k]) for n, k in (("Use tax (line 27)", "27"), ("Tax withheld (line 31a)", "31a"), ("Estimated and extension payments (line 31b)", "31b"), ("Development area credit (line 31e)", "31e")) if L[k]]
        values = {MAIN: L, M: best["M"] if any(best["M"].values()) else {}, ITEMIZED: A if itemizes else {}, ITC: S if any(credit.values()) else {}, FAMILY: best["W"] if L["21"] else {}, P: SP, COLLEGE: T, KW2: K}
        return {"refund": L["41"], "owed": L["36"], "cover": cover, "sheets": line_sheets(LABELS, values, ALWAYS), "V": values, "way": way, "rows": rows, "slips": slips, "students": students, "federal_8863": copy,
                "kids": kids if L["21"] and kids else []}

    def west_end(self, ret, q):
        if "west_end_credit" not in q and "louisville" not in str(ret["address"]["city"]).lower():
            return 0
        return self.amount(q, "west_end_credit", "For someone who has owned and lived in a home in Louisville's West End development area since January 1, 2021: the property tax they paid on time in the year, less the property tax for 2021.")

    def withholding(self, ret, fd, wages):
        """(totals, rows) for Schedule KW-2, in whole dollars on each row."""
        rows = [("W-2", w["owner"], w, dollars(here), dollars(tax)) for w, here, tax in wages if tax]
        rows += [(kind, who, payer, income, dollars(tax)) for kind, who, payer, income, tax in self.payers(ret, fd["people"])]
        jobs, slips = [r for r in rows if r[0] == "W-2"], [r for r in rows if r[0] != "W-2"]
        if len(jobs) > 10 or len(slips) > 5:
            raise Unsupported("Schedule KW-2 has room for ten W-2s and five 1099s. This return has more with Kentucky tax withheld.")
        if not rows:
            return {}, []
        K = {"11E": sum(r[3] for r in jobs), "11F": sum(r[4] for r in jobs), "17E": sum(r[3] for r in slips), "17F": sum(r[4] for r in slips)}
        K["18"] = K["11F"] + K["17F"]
        return K, rows

    def explain(self, ret, fd, q, best, joint, A, T, data, notes):
        L = best["L"]
        if best["way"] == "combined":
            saved = joint["L"]["26"] - L["26"]
            notes.append(f"Kentucky: they file separately on one combined return (filing status 2), with the spouse in column A. It {f'saves ${saved:,} over' if saved else 'keeps more tuition credit for later than'} a joint return. "
                         "Once they file this way, they can't change to separate returns for the year (103 KAR 17:020).")
        if A.get("over"):
            notes.append(f"Kentucky: ${A['over']:,} of their gifts to charity is over the limit for this year's income there. Keep a record, because the rest may count on later Kentucky returns (Schedule A, line 10)."
                         + ("" if q["public_charities_only"] else " Some kinds of charities have a higher limit, so more may count this year. IRS Publication 526 explains it."))
        if T:
            year = ret["tax_year"]
            waits = {str(year - 4): T.get("27", 0), str(year - 3): T.get("29", 0), str(year - 2): T.get("31", 0), str(year - 1): T.get("33", 0), str(year): T["18"]}
            if any(waits.values()):
                notes.append("Kentucky: tuition credit left for next year, by the year it came from: " + ", ".join(f"${n:,} from {y}" for y, n in waits.items() if n) + ". Keep Form 8863-K.")
        if L["36"] > data["underpayment_note_over"]:
            notes.append(f"Kentucky may charge a penalty, because they owe more than ${data['underpayment_note_over']}. Line 34a is left blank, and the state can bill them. Form 2210-K shows how it's figured and who is excused.")
        away = self.withheld_elsewhere(fd)
        for employer, state in away:
            notes.append(f"{employer} took out {state} tax. {state} doesn't tax a Kentucky resident's pay there, so they file a {state} return to get it back.")
        local = "Kentucky: a city, county or school district can have its own tax on pay or business profit. It isn't on this return. Employers usually take it out of pay."
        if fd["sc"]:
            local += f" Someone with a business usually files a return with the city or county. If the business is an LLC, Kentucky also wants Form 725 and at least ${data['llc_minimum_tax']} of limited liability entity tax. This skill doesn't do those."
        notes.append(local)

    # ------------------------------------------------ the packet

    def forms(self, ret, fd, st, private, folder):
        V, L, people, a, q = st["V"], st["V"][MAIN], fd["people"], ret["address"], ret[KEY]
        me, names = ssn(private.get("taxpayer_ssn")), " & ".join(f"{surname(p)}, {given(p)}" for p in people.values())
        head = {"name": names, "ssn": me}
        spouse = {"sp_ssn": ssn(private.get("spouse_ssn"))} if "spouse" in people else {}
        phone = "".join(c for c in str(people["taxpayer"].get("phone") or "") if c.isdigit())
        business = bool(fd["sc"])
        always = ("5", "9", "10", "11", "12", "18")
        v = {**lines(L, (*(f"{n}{c}" for n in always for c in ("AB" if st["way"] == "combined" else "B")), "19", "22", "26", "28", "30", "32")), **head, **spouse, st["way"]: True, "city": a["city"], "state": a["state"], "zip": a["zip"],
             "street": " ".join(str(t) for t in (a["street"], a.get("apt") and f"Apt {a['apt']}") if t), "phone": f"{phone[:3]}-{phone[3:6]}-{phone[6:]}" if len(phone) == 10 else "", "no_federal_copy": not business}
        share, size = v.pop("share", 0), v.pop("20", 0)
        if share:
            v.update({f"size{size}": True, "decimal": f"{D(share) / 100:.2f}", "percent": str(share)})
        for who, party in (q.get("political_party") or {}).items():
            v[f"party_{who}_{party}"] = True
        out = [(MAIN, self.fill(folder, st, "740", v)[:3])]
        if V[M]:
            out.append((M, self.fill(folder, st, "schedule-m", {**lines(V[M]), **head, "14a": "Election worker pay" if V[M].get("14A") or V[M].get("14B") else ""})[:1]))
        if V[ITEMIZED]:
            out.append((ITEMIZED, self.fill(folder, st, "schedule-a", {**lines({k: n for k, n in V[ITEMIZED].items() if k != "over"}), **head})[:1]))
        if V[ITC] or st["kids"]:
            out.append((ITC, self.itc(folder, st, V[ITC], head, fd, private)))
        if V[P]:
            out.append((P, self.schedule_p(folder, st, head)))
        if V[COLLEGE]:
            out.append((COLLEGE, self.college_form(folder, st, head, private)))
        if V[KW2]:
            out.append((KW2, self.kw2(folder, st, {**head, **spouse}, fd, private)))
        if business or V[COLLEGE].get("11") and not st["federal_8863"]:
            out.append((FEDERAL_COPY, None))
        if st["federal_8863"]:
            from packet import form_8863
            out.append(("federal Form 8863", form_8863(st["federal_8863"], SKILL / "forms" / str(ret["tax_year"]), {"name": " & ".join(full_name(p) for p in people.values())}, private)))
        return out

    def itc(self, folder, st, S, head, fd, private):
        v = {**lines(S), **head, "dob": fd["people"]["taxpayer"]["_born"].strftime("%m/%d/%Y")}
        if "spouse" in fd["people"]:
            v["sp_dob"] = fd["people"]["spouse"]["_born"].strftime("%m/%d/%Y")
        numbers = private.get("dependent_ssns") or []
        for i, c in enumerate(st["kids"][:3], 1):
            at = next((n for n, d in enumerate(fd["deps"]) if d is c), len(numbers))
            v.update({f"kid_name{i}": f"{c['first']} {surname(c)}", f"kid_ssn{i}": ssn(numbers[at]) if at < len(numbers) else "", f"kid_kin{i}": c["relationship"], f"kid_yes{i}": True})
        return self.fill(folder, st, "schedule-itc", v)[:2]

    def schedule_p(self, folder, st, head):
        v = {**lines(st["V"][P]), **head}
        for i, r in enumerate(st["rows"]["a"], 1):
            v.update({f"a_name{i}": r["name"], f"a_date{i}": r["date"], f"a_{'A' if r['who'] == 'spouse' else 'B'}{i}": r["exempt"]})
        for i, r in enumerate(st["rows"]["b"], 1):
            v.update({f"b_name{i}": r["name"], f"b_date{i}": r["date"], f"b_taxed{i}": r["taxed"], f"b_percent{i}": f"{r['percent']}%", f"b_{'A' if r['who'] == 'spouse' else 'B'}{i}": r["exempt"]})
        return self.fill(folder, st, "schedule-p", v)[:1]

    def college_form(self, folder, st, head, private):
        T = st["V"][COLLEGE]
        v = {**lines(T, ("13", "15", "16", "17")), **head, "yes": True}
        v.update({f"left{c}": T.get(k, 0) for c, k in zip("ABCDE", ("27", "29", "31", "33", "18")) if T.get(k)})
        for kind, students in st["students"].items():
            for i, s in enumerate(students, 1):
                number = ssn(anyone_ssn(s["student"], private))
                v.update({f"{kind}_name{i}": f"{s['first']} {s['last']}", f"{kind}_ssn{i}": number.replace("-", " ") if kind == "a" else number, f"{kind}_school{i}": "; ".join(c["name"] for c in s["schools"]), f"{kind}_where{i}": "; ".join(c["address"] for c in s["schools"])})
        return self.fill(folder, st, "8863-k", v)[:3]

    def kw2(self, folder, st, head, fd, private):
        v, job, slip = {**lines(st["V"][KW2]), **head}, 1, 12
        for kind, who, x, income, tax in st["slips"]:
            at = job if kind == "W-2" else slip
            v.update({f"{at}A": ssn(anyone_ssn(who, private)), f"{at}C": self.CODE, f"{at}E": income, f"{at}F": tax})
            if kind == "W-2":
                v[f"{at}B"], job = self.employer_id(fd, private, x), job + 1
            else:
                slip += 1
        return self.fill(folder, st, "kw-2", v)

    def filing(self, ret, fd, st, private):
        V, data, q = st["V"], st["data"], ret[KEY]
        write = []
        if st["slips"]:
            write.append(("Finish Schedule KW-2.", "In column D, copy the Kentucky state ID number from box 15 of each W-2, or the state box of each 1099. If it has 6 digits, put three zeros in front."
                          + (" For each 1099, also copy the payer's federal ID number into column B." if any(r[0] != "W-2" for r in st["slips"]) else "")))
        if set(fd["people"]) - set(q.get("political_party") or {}):
            write.append(("Mark the political party boxes on page 1.", "Each person can send $2 to a party, or check No Designation. It doesn't change the tax or the refund."))
        others = [c for c in st["kids"][:3] if not any(c is d for d in fd["deps"])]
        if others:
            write.append(("Add a Social Security number on Schedule ITC, page 2,", "for " + " and ".join(c["first"] for c in others) + "."))
        if money(q.get("extension_payment")):
            write.append(f"Next to line 31b, write \"prepaid with extension\" and ${self.extension(q):,}.")
        attach = []
        if V[MAIN]["31e"]:
            attach.append("Line 31e has the development area credit. Add copies of the property tax bills for 2021 and this year, and proof of payment. Kentucky's instructions don't name a form for it.")
        return {"write": write, "attach": attach, "sign": "Form 740, page 3, with each signer's driver's license or state ID number",
                "ssn_where": "They go at the top of Form 740, page 1, and at the top of each schedule. Schedule KW-2 also has a column for them.",
                "pay": "The easiest way is the free bank payment at revenue.ky.gov. To pay by check, make it out to \"Kentucky State Treasurer\". Write your Social Security number and \"KY Income Tax-2025\" on it.",
                "address": data["mail"]["with_payment" if V[MAIN]["36"] else "no_payment"],
                "online": "Kentucky sends refunds of paper returns by check. For direct deposit, file online. KY File is free, at filetaxes.ky.gov."}
