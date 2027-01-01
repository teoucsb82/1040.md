"""North Dakota: Form ND-1 with Schedules ND-1SA, ND-1TC, ND-1FC, ND-1QEC, ND-1PSC and MCP. Rules and pages are cited in references/states/nd.md and the data file's sources."""
from datetime import date
from decimal import Decimal as D

from common import InputError, Unsupported, by_status, day, dollars, flag, money
from names import full_name, given, ssn, surname
from states.base import FEDERAL_COPY, State, line_sheets, percent, up_to

KEY = "north_dakota"
ND1, SA, TC, FC, QEC, PSC, MCP, GAIN, MARRIED = "Form ND-1", "Schedule ND-1SA", "Schedule ND-1TC", "Schedule ND-1FC", "Schedule ND-1QEC", "Schedule ND-1PSC", "Schedule MCP", "Capital gain worksheet", "Marriage penalty worksheet"
KINDS = {"railroad": "8", "peace_officer": "9", "military": "14", "other": None}        # which line takes each kind of pension
LEVELS = {"primary": 1, "high": 10, "college": 19}          # the first line of each part of Schedule ND-1PSC
TRIBAL = {"wages": "pay for work", "business": "business profit", "retirement": "pensions and IRAs", "qualified_dividends": "qualified dividends", "long_term_gain": "long-term gains", "other": "interest, other dividends and unemployment"}
SUBTRACTIONS = ("organ_donation", "stillborn_child", "employer_paid_education", "hiring_bonus")
CREDITS = ("endowment_gifts", "endowment_deducted", "endowment_left_over", "private_school_gifts", "maternity_home_gifts", "long_term_care_insurance", "family_care")
ROWS = 3            # gifts of each kind that fit on a schedule


def _schools():
    out = {}
    for level, name in (("primary", "primary school"), ("high", "high school"), ("college", "college")):
        n = LEVELS[level]
        out.update({str(n + i): f"{label}, {name}" for i, label in ((1, "Gifts"), (2, "Half of the gifts"), (4, "Credit before limits"), (5, "North Dakota tax"), (6, "Half of the tax"), (7, "Most the credit can be"), (8, "Credit"))})
    return out


LABELS = {
    ND1: {"1a": "Federal adjusted gross income", "1b": "Federal taxable income", "2": "Endowment gift added back", "4a": "Additions", "4b": "Income with additions", "5": "US government interest", "6": "Long-term capital gain exclusion", "7": "Exempt income of a tribal member", "8": "Railroad Retirement Board benefits",
          "9": "Peace officer retirement", "11": "Military pay", "12": "College SAVE deposits", "13": "Qualified dividend exclusion", "14": "Military retirement", "15": "Social Security", "16": "Subtractions from Schedule ND-1SA", "17": "Total subtractions", "18": "North Dakota taxable income",
          "19": "North Dakota taxable income", "20": "Tax", "22": "Marriage penalty credit", "23": "Credits from Schedule ND-1TC", "24": "Total credits", "25": "Net tax", "26": "North Dakota tax withheld", "27": "Estimated and extension payments", "28": "Total payments",
          "29": "Overpaid", "32": "Refund", "33": "Tax due", "36": "Balance due"},
    SA: {"6": "Organ donor costs", "7": "Hiring bonus or moving pay", "8a": "Stillborn child", "9": "College costs an employer paid back", "11": "Total subtractions"},
    TC: {"1": "Family member care", "14": "Long-term care insurance", "15a": "Endowment fund", "18": "Private primary school", "19": "Private high school", "20": "Private college", "24": "Maternity home, child placing agency or pregnancy help center", "26": "Total"},
    FC: {"1": "Care costs", "2": "Part deducted on the federal return", "3": "Costs that count", "4": "Federal taxable income", "5": "Share from the table", "6": "Costs times the share", "7": "Most for one person", "8": "Smaller of lines 6 and 7", "9": "Income limit", "10": "Income over the limit", "11": "Credit"},
    QEC: {"2": "Gifts of the least amount or more", "3": "Most that can count", "4": "Gifts that count", "5": "This year's credit", "6": "Credit left over from other years", "7": "Credit available", "8": "Credit used", "9": "Credit left for next year", "10": "Gifts deducted on Schedule A", "11a": "Itemized deductions",
          "11b": "Standard deduction they gave up", "11c": "Itemized deductions over that", "12": "Deducted part to add back", "13": "Gifts straight from an IRA", "14": "Gifts that count and aren't on line 12", "15": "IRA part to add back", "16": "Added back to income"},
    PSC: _schools(),
    MCP: {"2": "Gifts", "4": "Credit before limits", "5": "North Dakota tax", "6": "Half of the tax", "7": "Most the credit can be", "8": "Credit"},
    GAIN: {"1": "Net long-term gain", "2": "Net gain overall", "3": "Smaller of the two", "5": "Gain that can count", "6": "Part that's on line 7", "7": "The rest", "8": "Exclusion"},
    MARRIED: {"1": "North Dakota taxable income", "3a": "Your qualified income", "3b": "The spouse's qualified income", "4": "Smaller of the two", "5": "Amount to take off", "6": "Line 4 less line 5", "7": "Single tax on line 6", "8": "Line 1 less line 6", "9": "Single tax on line 8", "10": "Joint tax on line 1",
              "11": "Tax on two single returns", "12": "What a joint return costs them", "13": "Most the credit can be", "14": "Credit"},
}
ZEROS = {ND1: ("1a", "1b", "4b", "18", "19", "20", "25"), FC: ("4", "11"), QEC: ("7", "8")}


def _nd1():
    lines = {"1a": "SX 1a", "1b": "SS 1b", "2": "NK 2", "3": "AV 3", "4a": "Line 4a", "4b": "Line 4b", "5": "SN 5", "6": "NC 6", "7": "S4 7", "8": "SS 8", "9": "AW 9", "11": "NJ 11", "12": "AA 12", "13": "AO 13", "14": "AQ 14", "15": "AR 15", "16": "AB 16", "17": "Line 17", "18": "ND 18",
             "19": "Line 19", "20": "SB 20", "22": "AC 22", "23": "AE 23", "24": "Line 24", "25": "SE 25", "26": "SF 26", "27": "S& 27", "28": "AJ 28", "29": "SG 29", "32": "SR 32", "33": "SZ 33", "36": "Line 36"}
    return {**lines, "first": "First Name MI", "last": "Last Name", "ssn": "SSN", "sp_first": "Spouse Name, MI", "sp_last": "Spouse Last Name", "sp_ssn": "Spouse SSN", "street": "Address", "apt": "Apt", "city": "City", "state": "State", "zip": "Zip code", "extension": "extension/Yes",
            "single": "Single/Yes", "mfj": "Married, jointly/Yes", "hoh": "Head/Yes", "qss": "Surviving Spouse/Yes", "county code": "B-1", "district code": "B-2", "source": "C", "checking": "Checking/Yes", "savings": "Savings/Yes", "routing": "routing number", "account": "account number", "phone": "day phone"}


def _rows(boxes):
    """{key: box name with {} for the row}, for each of the rows a schedule has."""
    return {f"{k} {i}": box.format(i) for i in range(1, ROWS + 1) for k, box in boxes.items()}


def _psc():
    m = {"name": "Taxpayers name", "ssn": "SSN", **{str(n + i): f"Line {n + i}" for n in LEVELS.values() for i in (1, 2, 4, 5, 6, 8)}}
    for at, level in enumerate(LEVELS):
        m.update({f"{level} {k} {i}": f"{box} {at * ROWS + i}" for i in range(1, ROWS + 1) for k, box in (("school", "Name"), ("city", "Address"), ("amount", "Amount"))})
    return m


MAPS = {
    "nd-1": _nd1(),
    "nd-1sa": {"name": "Name", "ssn": "SSN", **{k: f"Line {k}" for k in LABELS[SA]}},
    "nd-1tc": {"name": "Name", "ssn": "SSN", **{k: f"TC {k}" for k in LABELS[TC]}},
    "nd-1fc": {"name": "Name", "ssn": "SSN #", "related": "Line A/Choice1", "relationship": "Relationship", "old enough": "Line B/Choice3", "low income": "Line C/Choice1", "relative": "Member name", **{k: f"Line {k}" for k in LABELS[FC]}},
    "nd-1qec": {"name": "Taxpayers name", "ssn": "SSN", **_rows({"fund": "Name {}", "address": "Address {}", "amount": "Amount {}", "border": "Border state box {}/Yes"}), **{k: f"Line {k}" for k in LABELS[QEC]}},
    "nd-1psc": _psc(),
    "mcp": {"name": "Taxpayers Name", "ssn": "Social Security Number", "home 1": "Qualified Org 1a", "address 1": "Address 1b", "amount 1": "Amount 1c", **{f"{k} {i}": f"{box} {i}" for i in (2, 3) for k, box in (("home", "Qualified Org 1a"), ("address", "Address 1b"), ("amount", "Amount 1c"))},
            **{k: f"Line {k}" for k in LABELS[MCP] if k != "7"}},
    "nd-1prv": {"name": "Name", "ssn": "SSN", "sp_name": "Spouse Name", "sp_ssn": "Spouse SSN", "address": "Address", "city": "City", "amount": "Amount"},
}


def schedule(income, status, data):
    """The tax rate schedule, to the cent."""
    b = next((b for b in data["brackets"][status] if income > b["over"]), data["brackets"][status][-1])
    return max(D(0), D(b["base"]) + (D(income) - b["over"]) * D(str(b["percent"])) / 100)


def tax(income, status, data):
    """The printed table under $100,000, and the schedule from there. Each row of the table has the tax on the middle of its 50 dollars."""
    table = data["tax_table"]
    if 0 < income < table["below"]:
        income = income - income % table["row"] + D(table["row"]) / 2
    return dollars(schedule(max(0, income), status, data))


def cents(n):
    return f"{D(n):,.2f}"


def only(x, keys, where):
    """A group of answers. Everything in it is optional, but a name we don't know is a mistake."""
    if not isinstance(x, dict):
        raise InputError(f"{KEY}.{where} is missing. Use {{}} if none of it applies. references/states/nd.md shows what can go in it.")
    odd = sorted(set(x) - {*keys, "document"})
    if odd:
        raise InputError(f"{KEY}.{where} has {odd[0]}, which isn't one of its answers: {', '.join(keys)}.")
    return {k: v for k, v in x.items() if k != "document"}


class NorthDakota(State):
    CODE, NAME, KEY, AGENCY = "ND", "North Dakota", KEY, "North Dakota Office of State Tax Commissioner"
    SAME_TAX = ("MN", "MT")
    MAPS = MAPS
    WANTS_EMPLOYER_IDS = False
    WRITE = staticmethod(lambda n: f"{n:,}")        # page 11 of the booklet: a minus sign, not parentheses
    OPTIONAL = ("extension_payment", "federal_extension", "us_government_dividends", "home_every_month")

    # ------------------------------------------------ income North Dakota leaves out

    def neighbors(self, fd, q, notes):
        """Page 6: pay from Minnesota or Montana is taxed only at home."""
        if any(r.get("state") == "MN" for w in fd["w2s"] for r in w.get("state") or []):
            if q.get("home_every_month") is None:
                raise InputError(f"{KEY}.home_every_month is missing. A W-2 shows Minnesota. Did they come home to North Dakota at least once a month while they worked there? Use true or false. The two states' agreement needs it.")
            if not flag(q, "home_every_month", KEY):
                raise Unsupported("They didn't come home to North Dakota every month, so Minnesota can tax their pay. North Dakota's credit for tax paid to another state isn't in this skill yet.")
        for employer, state in self.withheld_elsewhere(fd):
            name = {"MN": "Minnesota", "MT": "Montana"}[state]
            notes.append(f"{employer} took out {name} tax, but {name} doesn't tax a North Dakota resident's pay. They have to file in {name} to get it back. Ask the employer to stop.")

    def pay(self, fd, who):
        """One person's exact wages, without sick pay from the Railroad Retirement Board."""
        return sum((money(w["box1"]) for w in fd["w2s"] if w["owner"] == who and not self.railroad(w)), D(0))

    def railroad(self, w):
        return "railroad retirement" in str(w["employer"]).lower()

    def pensions(self, taxed):
        """{person: {kind: dollars}} for what the federal return taxes."""
        out = {}
        for x, name, amount in taxed:
            kind = "other" if x["kind"] == "ira" else x.get("north_dakota_kind")
            if kind not in KINDS:
                raise InputError(f"{name}: north_dakota_kind is missing. Use military (a military pension, or a survivor's part of one), peace_officer (a licensed peace officer's own pension from the employer's plan, after 20 years or a disability), railroad (from the Railroad Retirement Board), or other.")
            mine = out.setdefault(x["owner"], dict.fromkeys(KINDS, 0))
            mine[kind] += amount
        return out

    def tier_1(self, ret, F):
        """The railroad part of the benefits the federal return taxes. The rest is Social Security."""
        got = {True: D(0), False: D(0)}
        if F["6b"]:
            for i, x in enumerate(ret["ssa_1099"], 1):
                if not isinstance(x.get("north_dakota_railroad"), bool):
                    raise InputError(f"ssa_1099 #{i}: north_dakota_railroad must be true or false. Is it a Form RRB-1099 from the Railroad Retirement Board? It goes on a different line.")
                got[x["north_dakota_railroad"]] += money(x["box5"])
        return dollars(F["6b"] * got[True] / (got[True] + got[False])) if got[True] else 0

    def tribal(self, ret, fd, q, pensions, profit, us):
        """{person: {part: dollars}} of an enrolled member's income from a reservation."""
        F, why = fd["f1040"], "Income of an enrolled tribal member who lived on a North Dakota reservation all year, from reservation sources, like {\"taxpayer\": {\"wages\": 30000}}."
        out = {}
        for who, x in self.people_in(q, "tribal_income", fd["people"], why).items():
            out[who] = {k: dollars(money(v, f"{KEY}.tribal_income.{who}.{k}")) for k, v in only(x, TRIBAL, f"tribal_income.{who}").items()}
            for k, most in (("business", max(0, profit[who])), ("retirement", pensions.get(who, {}).get("other", 0))):
                if out[who].get(k, 0) > most:
                    raise InputError(f"{KEY}.tribal_income.{who}.{k} is more than their {TRIBAL[k]} in federal income that isn't on another line.")
        spare = F["2b"] + F["3b"] - F["3a"] + (fd["s1"] or {}).get("7", 0) - us
        for k, most in (("qualified_dividends", F["3a"]), ("long_term_gain", self.gain(fd)["3"]), ("other", max(0, spare))):
            if sum(x.get(k, 0) for x in out.values()) > most:
                raise InputError(f"{KEY}.tribal_income: {k} is more than the {TRIBAL[k]} in federal income that isn't on another line.")
        return out

    def gain(self, fd):
        """The first lines of the capital gain worksheet on page 13."""
        sd = fd["sd"]
        if sd is None:
            return {"3": max(0, fd["f1040"]["7a"])}
        return {"1": sd["15"], "2": sd["16"], "3": max(0, min(sd["15"], sd["16"]))}

    def other_subtractions(self, q, people, data):
        """(Schedule ND-1SA, {person: the part that's in their wages})"""
        x, at, L = only(q.get("subtractions"), SUBTRACTIONS, "subtractions"), "subtractions", {}
        L["6"] = min(data["organ_donation"], dollars(money(x.get("organ_donation"), f"{KEY}.{at}.organ_donation")))
        L["8a"] = data["stillborn_child"] if "stillborn_child" in x and flag(x, "stillborn_child", f"{KEY}.{at}") else 0
        paid = {}
        for line, k in (("7", "hiring_bonus"), ("9", "employer_paid_education")):
            mine = self.by_person(x, k, people, "The part that's in box 1 of their W-2.") if k in x else {}
            L[line] = sum(mine.values())
            for who, n in mine.items():
                paid[who] = paid.get(who, 0) + n
        L["11"] = L["6"] + L["7"] + L["8a"] + L["9"]
        return (L if L["11"] else {}), paid

    # ------------------------------------------------ credits

    def marriage(self, fd, income, booklet, law, data, notes):
        """The worksheet on page 14. The booklet counts all pay and pensions. 57-38-01.28 counts only what's in North Dakota taxable income."""
        r = data["marriage_credit"]
        if fd["status"] != "mfj" or income <= r["taxable_over"]:
            return {}
        def work(own):
            W = {"1": income, "3a": own["taxpayer"], "3b": own["spouse"], "4": min(own.values()), "5": r["less"], "13": r["most"]}
            if W["4"] <= r["income_over"]:
                return dict(W, **{"14": 0})
            W["6"] = W["4"] - W["5"]
            W["8"] = max(0, W["1"] - W["6"])
            alone, rest, joint = schedule(W["6"], "single", data), schedule(W["8"], "single", data), schedule(income, "mfj", data)
            saved = max(D(0), joint - alone - rest)
            return dict(W, **{"7": cents(alone), "9": cents(rest), "10": cents(joint), "11": cents(alone + rest), "12": cents(saved), "14": dollars(min(saved, D(r["most"])))})
        ways = work(booklet), work(law)
        W = min(ways, key=lambda w: w["14"])
        if ways[0]["14"] != ways[1]["14"]:
            notes.append(f"The marriage penalty credit is ${W['14']:,} here. The law (57-38-01.28) counts only income that North Dakota taxes, and the booklet's worksheet doesn't take off things like military pay. Counted the other way it would be ${max(w['14'] for w in ways):,}. This return uses the smaller one. They can ask the state at 701-328-1247.")
        return W if W["14"] else {}

    def standard_deduction(self, fd):
        """The one they could have taken on the federal return."""
        fed, base = fd["data"], fd["dependent_deduction_base"]
        std = fed["standard_deduction"][fd["status"]]
        boxes = sum((p["_born"] < date.fromisoformat(fed["born_before_for_65"])) + bool(p["blind"]) for p in fd["people"].values())
        return (std if base is None else min(base, std)) + boxes * fed["extra_standard_deduction"][fd["status"]]

    def gifts(self, c, key, needs):
        """A list of gifts, with every answer there."""
        rows = c.get(key) or []
        for i, x in enumerate(rows, 1):
            for k in needs:
                if x.get(k) in (None, ""):
                    raise InputError(f"{KEY}.credits.{key} #{i}: {k} is missing.")
            money(x["amount"], f"{KEY}.credits.{key} #{i} amount")
        return rows

    def together(self, rows, keys, what):
        """Gifts to the same place, added up: [(first entry, exact amount)]."""
        out = {}
        for x in rows:
            at = tuple(str(x[k]).strip().lower() for k in keys)
            out[at] = (out.get(at, (x,))[0], out.get(at, (x, D(0)))[1] + money(x["amount"]))
        if len(out) > ROWS:
            raise Unsupported(f"They gave to more than three {what}, and North Dakota's schedule has room for three.")
        return list(out.values())

    def endowment(self, fd, c, data, notes):
        """Schedule ND-1QEC, apart from how much of the credit is used."""
        r, status = data["endowment"], fd["status"]
        rows = self.gifts(c, "endowment_gifts", ("name", "address", "border_state", "amount", "from_ira"))
        for i, x in enumerate(rows, 1):
            flag(x, "border_state", f"{KEY}.credits.endowment_gifts #{i}")
            if money(x["from_ira"], f"{KEY}.credits.endowment_gifts #{i} from_ira") > money(x["amount"]):
                raise InputError(f"{KEY}.credits.endowment_gifts #{i}: from_ira is more than the gift.")
        big, small, direct = [], [], D(0)
        for name in dict.fromkeys(str(x["name"]).strip().lower() for x in rows):
            mine = [x for x in rows if str(x["name"]).strip().lower() == name]
            total = sum(money(x["amount"]) for x in mine)
            (big if total >= r["least_gift"] else small).extend(mine)
            direct += sum(money(x["from_ira"]) for x in mine) if total >= r["least_gift"] else 0
        if small:
            notes.append(f"Gifts to an endowment fund count only when they add up to ${r['least_gift']:,} or more for that fund. Some of theirs don't, so they aren't on Schedule ND-1QEC.")
        left = c.get("endowment_left_over") or {}
        odd = sorted(set(left) - {*r["years"], "document"})
        if odd:
            raise InputError(f"{KEY}.credits.endowment_left_over has {odd[0]}. Only credits from {', '.join(r['years'])} can still be used.")
        left = {y: dollars(money(left.get(y), f"{KEY}.credits.endowment_left_over.{y}")) for y in r["years"]}
        if not big and not any(left.values()):
            return {}, [], left
        funds = self.together(big, ("name",), "endowment funds")
        E = {"2": dollars(sum(n for _, n in funds)), "3": by_status(r["most_gifts"], status), "6": sum(left.values())}
        E["4"] = min(E["2"], E["3"])
        E["5"] = percent(E["4"], r["percent"])
        E["7"] = E["5"] + E["6"]
        E["12"] = 0
        if funds and fd["itemized"]:
            if c.get("endowment_deducted") is None:
                raise InputError(f"{KEY}.credits.endowment_deducted is missing. How much of the endowment gifts is in the donations on their federal Schedule A? Enter 0 if none.")
            E["10"] = dollars(money(c["endowment_deducted"], f"{KEY}.credits.endowment_deducted"))
            if E["10"] > min(fd["sa"].get("14", 0), E["2"] - dollars(direct)) + 1:
                raise InputError(f"{KEY}.credits.endowment_deducted is more than the gifts could be. Leave out money straight from an IRA, which isn't deducted.")
            E["11a"], E["11b"] = fd["sa"]["17"], self.standard_deduction(fd)
            E["11c"] = max(0, E["11a"] - E["11b"])
            E["12"] = min(E["4"], E["10"], E["11c"])
        E["13"] = dollars(direct)
        E["14"] = E["4"] - E["12"] if E["13"] else 0
        E["15"] = min(E["13"], E["14"])
        E["16"] = E["12"] + E["15"]
        return E, funds, left

    def schools(self, c, owed, data):
        """(Schedule ND-1PSC, {level: [(entry, amount)]})"""
        r, S, lists = data["private_school"], {}, {}
        rows = self.gifts(c, "private_school_gifts", ("name", "city", "level", "amount"))
        for i, x in enumerate(rows, 1):
            if x["level"] not in LEVELS:
                raise InputError(f"{KEY}.credits.private_school_gifts #{i}: level is primary (through 8th grade), high (9th to 12th) or college.")
        for level, n in LEVELS.items():
            lists[level] = self.together([x for x in rows if x["level"] == level], ("name", "city"), "schools of one kind")
            if lists[level]:
                given_ = dollars(sum(a for _, a in lists[level]))
                half = percent(given_, r["percent"])
                S.update({str(n + 1): given_, str(n + 2): half, str(n + 4): half, str(n + 5): owed, str(n + 6): percent(owed, r["tax_percent"]), str(n + 7): r["most"]})
                S[str(n + 8)] = min(half, S[str(n + 6)], r["most"])
        return S, lists

    def homes(self, c, owed, data):
        """(Schedule MCP, [(entry, amount)])"""
        r, rows = data["maternity_home"], self.together(self.gifts(c, "maternity_home_gifts", ("name", "address", "amount")), ("name", "address"), "maternity homes, agencies or centers")
        if not rows:
            return {}, []
        total = dollars(sum(a for _, a in rows))
        M = {"2": total, "4": total, "5": owed, "6": percent(owed, r["tax_percent"]), "7": r["most"]}
        return dict(M, **{"8": min(M["4"], M["6"], M["7"])}), rows

    def family_care(self, fd, c, data, notes):
        """Schedule ND-1FC, for one relative."""
        x, r, at = c.get("family_care"), data["family_care"], f"{KEY}.credits.family_care"
        if not x:
            return {}
        for k in ("name", "relationship", "birth_date", "taxable_income", "paid"):
            if x.get(k) in (None, ""):
                raise InputError(f"{at}.{k} is missing.")
        disabled, married = flag(x, "disabled", at), flag(x, "married", at)
        old = day(x["birth_date"], f"{at}.birth_date") < date.fromisoformat(r["born_before"])
        if not (old or disabled) or money(x["taxable_income"], f"{at}.taxable_income") > r["relative_income_married" if married else "relative_income"]:
            notes.append("The family member care credit is for a relative who is 65 or older, or disabled, with a low taxable income. This relative doesn't meet that, so there's no credit.")
            return {}
        medical = fd["itemized"] and fd["sa"].get("4", 0)
        if medical and x.get("deducted") is None:
            raise InputError(f"{at}.deducted is missing. They deduct medical costs on the federal return. How much of the care is in there? Enter 0 if none.")
        A, status = {"1": dollars(money(x["paid"], f"{at}.paid")), "2": dollars(money(x.get("deducted"), f"{at}.deducted")), "4": fd["f1040"]["15"], "7": r["most"], "9": by_status(r["income"], fd["status"])}, fd["status"]
        A["3"] = max(0, A["1"] - A["2"])
        A["5"] = up_to(by_status(r["share"], status), A["4"], r["share_past_end"])
        A["6"] = dollars(D(A["3"]) * D(A["5"]))
        A["8"] = min(A["6"], A["7"])
        A["10"] = max(0, A["4"] - A["9"])
        A["11"] = max(0, A["8"] - A["10"])
        return A if A["11"] else {}

    # ------------------------------------------------ the return

    def compute(self, ret, fd, q, data, notes):
        F, people, status, s1 = fd["f1040"], fd["people"], fd["status"], fd["s1"] or {}
        self.stop_on(q, other_adjustments="Something they have needs a line of North Dakota's return that this skill doesn't do yet.", other_credits="They have a North Dakota credit that this skill doesn't do yet.")
        district, source = str(q.get("school_district") or ""), str(q.get("income_source") or "")
        if district not in data["school_districts"]:
            raise InputError(f"{KEY}.school_district is missing or isn't on the state's list. It's the code of the district they lived in for most of the year, like 08-001. Page 19 of the booklet has them all.")
        if source not in [str(n) for n in range(1, 13)]:
            raise InputError(f"{KEY}.income_source is missing. It's a number from 1 to 12, in quotes, for the kind of work most of their income came from. references/states/nd.md has the list.")
        self.neighbors(fd, q, notes)
        c = only(q.get("credits"), CREDITS, "credits")

        # Subtractions
        pensions = self.pensions(self.taxed_retirement(ret, F))
        kinds = {k: sum(x[k] for x in pensions.values()) for k in KINDS}
        railroad = self.tier_1(ret, F)
        profit = {who: sum(b["31"] for b in fd["sc"] if b["owner"] == who) for who in people}
        us = self.government_interest(fd, q)
        if fd["dividends"] and dollars(money(q.get("us_government_dividends"))) > F["3b"] - F["3a"] + 1:
            raise InputError(f"{KEY}.us_government_dividends is more than the dividends that aren't qualified. Dividends from government bonds are never qualified.")
        tribal = self.tribal(ret, fd, q, pensions, profit, us)
        military = self.by_person(q, "military_pay", people, "All military pay in box 1 of their W-2s: active duty, reserve and National Guard, training and bonuses.")
        SAs, in_pay = self.other_subtractions(q, people, data)
        for who in people:
            exempt = military.get(who, 0) + tribal.get(who, {}).get("wages", 0) + in_pay.get(who, 0)
            if exempt > dollars(self.pay(fd, who)) + 1:
                raise InputError(f"{KEY}: the {who}'s military_pay, tribal_income wages, hiring_bonus and employer_paid_education add up to more than their wages. Count each dollar once.")

        E, funds, left = self.endowment(fd, c, data, notes)
        L = {"1a": F["11a"], "1b": F["11b"] - F["14"], "2": E.get("16", 0)}
        L["4a"] = L["2"]
        L["4b"] = L["1b"] + L["4a"]
        L["5"] = us
        G = self.gain(fd)
        if G["3"]:
            G["5"], G["6"] = G["3"], sum(x.get("long_term_gain", 0) for x in tribal.values())
            G["7"] = G["5"] - G["6"]
            L["6"] = G["8"] = percent(G["7"], data["gain_percent"])
        L["7"] = sum(sum(x.values()) for x in tribal.values())
        L["8"] = kinds["railroad"] + railroad + dollars(sum((money(w["box1"]) for w in fd["w2s"] if self.railroad(w)), D(0)))
        L["9"], L["11"], L["14"] = kinds["peace_officer"], sum(military.values()), kinds["military"]
        saved = self.amount(q, "college_save", "What they put in a North Dakota College SAVE account during the year, without rollovers. It doesn't matter whose account it is.")
        L["12"] = min(saved, by_status(data["college_save"], status))
        L["13"] = percent(F["3a"] - sum(x.get("qualified_dividends", 0) for x in tribal.values()), data["dividend_percent"])
        L["15"], L["16"] = F["6b"] - railroad, SAs.get("11", 0)
        L["17"] = sum(L.get(str(n), 0) for n in range(5, 17))
        L["18"] = L["19"] = max(0, L["4b"] - L["17"])
        L["20"] = tax(L["18"], status, data)

        # Credits. The ones that can't be carried over go first
        M = {}
        if status == "mfj":
            half = {who: s["13"] for who, s in fd["se"].items()}
            box10 = [w["owner"] for w in fd["w2s"] if money(w.get("box10"))]
            extra = {who: F["1e"] if set(box10) == {who} else 0 for who in people}      # taxed child care benefits, when it's clear whose they are
            booklet = {who: dollars(self.pay(fd, who)) + extra[who] + (fd["se"][who]["3"] - half[who] if who in fd["se"] else 0) + sum(n for k, n in pensions.get(who, {}).items() if k != "railroad") for who in people}
            law = {who: dollars(self.pay(fd, who)) + extra[who] + profit[who] - half.get(who, 0) + pensions.get(who, {}).get("other", 0) - military.get(who, 0) - in_pay.get(who, 0)
                   - sum(tribal.get(who, {}).get(k, 0) for k in ("wages", "business", "retirement")) for who in people}
            M = self.marriage(fd, L["18"], booklet, law, data, notes)
        L["22"] = M.get("14", 0)
        A = self.family_care(fd, c, data, notes)
        S, schools = self.schools(c, L["20"], data)
        H, homes = self.homes(c, L["20"], data)
        insured = self.by_person(c, "long_term_care_insurance", people, "What they paid for each person's long-term care partnership policy.", data["long_term_care_each"]) if "long_term_care_insurance" in c else {}
        T = {"1": A.get("11", 0), "14": sum(insured.values()), "18": S.get("9", 0), "19": S.get("18", 0), "20": S.get("27", 0), "24": H.get("8", 0)}
        if E:
            E["8"] = min(E["7"], max(0, L["20"] - L["22"] - sum(T.values())))
            self.carry(E, left, data, notes)
            T["15a"] = E["8"]
        T["26"] = L["23"] = sum(T.values())
        L["24"] = L["22"] + L["23"]
        L["25"] = max(0, L["20"] - L["24"])

        # Payments
        L["26"] = dollars(sum(self.withheld(ret, fd).values()))
        L["27"] = self.estimated(ret) + self.last_years_credit(q, "It's on line 30 of the 2024 Form ND-1.") + self.extension(q)
        L["28"] = L["26"] + L["27"]
        over, under = max(0, L["28"] - L["25"]), max(0, L["25"] - L["28"])
        L["29"] = L["32"] = refund = over if over >= data["too_small"] else 0
        L["33"] = L["36"] = owed = under if under >= data["too_small"] else 0
        if L["25"] - L["26"] >= data["estimated_tax_from"]:
            notes.append("North Dakota may add interest for paying too little during the year (Schedule ND-1UT). It doesn't apply if last year's North Dakota tax was under the state's limit. Line 37 is left blank, and the state will bill them if it applies.")

        sheets = line_sheets(LABELS, {ND1: L, SA: SAs, TC: T if T["26"] else {}, FC: A, QEC: E, PSC: S, MCP: H, GAIN: G if G["3"] else {}, MARRIED: M}, ZEROS)
        cover = [("Federal taxable income (line 1b)", L["1b"]), ("North Dakota taxable income (line 18)", L["18"]), ("Tax (line 20)", L["20"])]
        cover += [(name, L[k]) for name, k in (("Credits (line 24)", "24"), ("North Dakota tax withheld (line 26)", "26"), ("Other payments (line 27)", "27")) if L[k]]
        return {"refund": refund, "owed": owed, "cover": cover, "sheets": sheets, "L": {ND1: L, SA: SAs, TC: T, FC: A, QEC: E, PSC: S, MCP: H, GAIN: G, MARRIED: M},
                "district": district, "source": source, "funds": funds, "schools": schools, "homes": homes, "care": c.get("family_care"), "extension": self.extended(q)}

    def carry(self, E, left, data, notes):
        """Line 9: the oldest credit goes first, and what's left of the oldest year is gone."""
        use, oldest = E["8"], data["endowment"]["years"][0]
        rest = {}
        for year, n in [*left.items(), (str(data["year"]), E["5"])]:
            rest[year] = n - min(n, use)
            use -= min(n, use)
        E["9"] = sum(n for year, n in rest.items() if year != oldest)
        if rest[oldest]:
            notes.append(f"${rest[oldest]:,} of the endowment credit from {oldest} is still unused, and it can't go to another year.")
        if E["9"]:
            parts = ", ".join(f"${n:,} from {year}" for year, n in rest.items() if n and year != oldest)
            notes.append(f"Endowment credit left for next year's North Dakota return: ${E['9']:,} ({parts}). Each year's part lasts three more years.")

    # ------------------------------------------------ paper

    def forms(self, ret, fd, st, private, folder):
        people, a, sheets = fd["people"], ret["address"], st["sheets"]
        head = {"name": " & ".join(full_name(p) for p in people.values()), "ssn": ssn(private.get("taxpayer_ssn"))}
        v = self.person_values(ret, fd, private)
        v = {k: x for k, x in v.items() if k in MAPS["nd-1"]}
        phone = "".join(ch for ch in str(people["taxpayer"].get("phone") or "") if ch.isdigit())
        v.update({"phone": f"({phone[:3]}) {phone[3:6]}-{phone[6:]}" if len(phone) == 10 else "", "county code": st["district"][:2], "district code": st["district"][3:], "source": st["source"], "extension": st["extension"]})

        def values(form):
            return {k: n for k, (_, n) in sheets[form].items() if k in MAPS[form_key[form]]}
        form_key = {ND1: "nd-1", SA: "nd-1sa", TC: "nd-1tc", FC: "nd-1fc", QEC: "nd-1qec", PSC: "nd-1psc", MCP: "mcp"}
        v.update(values(ND1))
        if st["refund"]:
            v.update({k: x for k, x in self.bank_values(private).items() if k != "deposit"})
        more = {SA: {}, TC: {}, FC: {}, QEC: {}, PSC: {}, MCP: {}}
        if FC in sheets:
            more[FC] = {"5": st["L"][FC]["5"].split(".")[1], "related": True, "old enough": True, "low income": True, "relationship": st["care"]["relationship"], "relative": st["care"]["name"]}
        for i, (x, n) in enumerate(st["funds"], 1):
            more[QEC].update({f"fund {i}": x["name"], f"address {i}": x["address"], f"amount {i}": dollars(n), f"border {i}": x["border_state"]})
        for level, rows in st["schools"].items():
            for i, (x, n) in enumerate(rows, 1):
                more[PSC].update({f"{level} school {i}": x["name"], f"{level} city {i}": x["city"], f"{level} amount {i}": dollars(n)})
        for i, (x, n) in enumerate(st["homes"], 1):
            more[MCP].update({f"home {i}": x["name"], f"address {i}": x["address"], f"amount {i}": dollars(n)})
        out = [(ND1, self.fill(folder, st, "nd-1", v)[:2])]
        pages = {SA: 1, TC: 2, FC: 1, QEC: 1, PSC: 2, MCP: 1}           # the rest of each file is instructions
        for form in pages:
            if form in sheets:
                out.append((form, self.fill(folder, st, form_key[form], {**head, **values(form), **more[form]})[:pages[form]]))
        out.append((FEDERAL_COPY, None))
        if st["owed"]:
            sp = people.get("spouse")
            street = " ".join(x for x in (a["street"], f"Apt {a['apt']}" if a.get("apt") else "") if x)
            out.append(("Form ND-1PRV", self.fill(folder, st, "nd-1prv", {"name": full_name(people["taxpayer"]), "ssn": head["ssn"], "sp_name": full_name(sp) if sp else "", "sp_ssn": ssn(private.get("spouse_ssn")) if sp else "",
                                                                          "address": street, "city": f"{a['city']}, {a['state']} {a['zip']}", "amount": st["owed"]})[:1]))
        return out

    def filing(self, ret, fd, st, private):
        L, sheets, write, attach, year = st["L"], st["sheets"], [], [], ret["tax_year"]
        N = L[ND1]
        if L[SA].get("8a"):
            write.append("On Schedule ND-1SA, lines 8b and 8c, write the 11-digit certificate number and the date from the Certification of Fetal Death.")
        if FC in sheets:
            write.append("On Schedule ND-1FC, line E, write your relative's Social Security number.")
        if fd["w2s"] or self.payers(ret, fd["people"]):
            attach.append("Add a copy of every W-2, and of every 1099 that shows North Dakota tax withheld.")
        for yes, text in (
                (N["9"], "Add the 1099-R for the peace officer pension. In the first year, also add page 1 of the POST board training profile, other proof of 20 years as a licensed officer, or proof of the disability."),
                (N["8"], "Add the forms from the Railroad Retirement Board."),
                (N["11"], "Make sure the military W-2 is in there. For pay as a dual status technician, add Standard Form 50 too."),
                (N["14"], "Add the 1099-R for the military pension."),
                (L[SA].get("7"), "Add the employer's statement about the hiring bonus, moving pay or other benefits."),
                (L[SA].get("9"), "Add the employer's letter about the education costs. It has to say that they paid you back, and how much of it is in box 1 of your W-2."),
                (L[TC].get("14"), "Add the insurance company's statement that the long-term care policy is a partnership policy, and the first page of the policy."),
                (FC in sheets, "Add a list of the care costs: what each was for, how much, and who did the work. If your relative is under 65, also add a letter that says they're disabled under Social Security's rules."),
                (st["funds"], "Add a letter from each endowment fund that says it and the organization meet North Dakota's rules (57-38-01.21)."),
                (PSC in sheets, "Add a letter from each school, or a copy of both sides of each check."),
                (MCP in sheets, "Add a letter from each maternity home, agency or center, or a copy of both sides of each check."),
                (any(x.get("made_in_2026") for rows in st["schools"].values() for x, _ in rows), f"For each school gift made in {year + 1}, add a page that says you choose to count it as made in {year}, with the school's name, the date and the amount.")):
            if yes:
                attach.append(text)
        pay = f"Pay online at www.tax.nd.gov under \"Make a Payment\", and leave Form ND-1PRV out. Or make a check out to \"ND State Tax Commissioner\". Write the last four digits of your Social Security number and \"{year} ND-1PRV\" on it. Cut Form ND-1PRV off at the line, and put it in the envelope with the check."
        return {"sign": "Form ND-1, page 2", "ssn_where": "They go near the top of Form ND-1. Yours also goes at the top of every North Dakota schedule" + (", and both go on Form ND-1PRV." if st["owed"] else "."), "bank_where": "on Form ND-1, page 2, under line 32" if st["refund"] else "",
                "write": write, "attach": attach, "stack": "W-2s and 1099s go right before the federal copy. Letters and other papers go after it. Keep every page loose, and don't staple anything.", "pay": pay, "address": st["data"]["mail"],
                "online": "A return without a signature or a full copy of the federal return gets sent back. Free ways to e-file are at www.tax.nd.gov/e-file-individuals. A refund from a paper return can take 6 weeks."}
