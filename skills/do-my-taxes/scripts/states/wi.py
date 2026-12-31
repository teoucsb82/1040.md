"""Wisconsin: Form 1 with Schedules AD, SB, WD, WI-2441, PS, CS and H."""
from datetime import date
from decimal import Decimal as D

from common import InputError, Unsupported, dollars, flag, money
from names import anyone_ssn, couple, full_name, provider_id, ssn, surname
from states.base import FEDERAL_COPY, SCHEDULE_A_COPY, State, line_sheets, percent

KEY = "wisconsin"
CHILDREN = ("child", "son", "daughter", "stepchild", "stepson", "stepdaughter", "adopted", "foster")
SALES = {"1a": "1a", "1b": "1b", "2": "2", "3": "3", "8a": "9a", "8b": "9b", "9": "10", "10": "11"}      # Schedule D line: Schedule WD line
PENSIONS = {"military": "12", "old_state_or_local": "13", "old_federal": "14", "railroad": "15"}         # kinds Wisconsin doesn't tax, and their lines on Schedule SB
KINDS = (*PENSIONS, "other", "not_qualified")
DONATIONS = {"endangered_resources": "a", "cancer_research": "b", "veterans_trust_fund": "c", "multiple_sclerosis": "d", "military_family_relief": "e", "second_harvest": "f", "red_cross": "g", "special_olympics": "h"}
NONCASH = {"ssi_and_similar": ("9b", "SSI, SSI-E or caretaker supplement money. Social Security on an SSA-1099 is already counted."),
           "other_pensions": ("9d", "pensions and retirement money that isn't on a 1099-R here, such as veterans' pensions and disability payments."),
           "scholarships_and_military": ("9h", "tax-free scholarships and grants, and tax-free military pay, housing or G.I. Bill money."),
           "support_received": ("9i", "child support and other court-ordered support they got."),
           "cash_assistance": ("9j", "cash public assistance, such as kinship care, adoption assistance or disaster grants."),
           "workers_comp_and_sick_pay": ("11b", "workers' compensation, income continuation and untaxed sick pay."),
           "other_nontaxable": ("11f", "a clergy housing allowance, a resident manager's rent cut, tax-free tribal income, or income from outside Wisconsin that isn't on this return.")}
DEFERRED = ("D", "E", "F", "G", "H", "S", "Y")       # W-2 box 12 codes that count as household income


# ---------------------------------------------------------------- printed tables

def middle(x, step):
    """The middle of the row x is in, for tables with even rows."""
    return D(x) // step * step + D(step) / 2


def by_bracket(x, rows):
    """Exact tax. Each row's percent applies above its "over"."""
    tax = D(0)
    for row, after in zip(rows, rows[1:] + [None]):
        if x > row["over"]:
            tax += ((x if after is None else min(x, D(after["over"]))) - row["over"]) * D(str(row["percent"])) / 100
    return tax


def tax(income, status, data):
    """Form 1 line 12. The tax table is worked out at the middle of each row. From $100,000 there's a worksheet."""
    table, kind = data["tax_table"], "joint" if status == "joint" else "single"
    if income >= table["below"]:
        row = [r for r in data["tax_worksheet"][kind] if income >= r["over"]][-1]
        return dollars(D(income) * D(str(row["percent"])) / 100 - D(str(row["less"])))
    first = [0] + table["first_rows"]
    at = next((D(a + b) / 2 for a, b in zip(first, first[1:]) if a <= income < b), None)
    return dollars(by_bracket(middle(income, table["step"]) if at is None else at, data["brackets"][kind]))


def standard_deduction(income, status, data):
    """The table on page 35, also worked out at the middle of each row. A head of household never gets less than a single person."""
    rules = data["standard_deduction"]
    end = rules["joint_last_row_ends"]
    at = middle(max(0, income), rules["step"])
    if status == "joint" and income // rules["step"] == end // rules["step"]:       # its last row is a short one
        at = D(end // rules["step"] * rules["step"] + end) / 2
        if income >= end:
            return 0

    def one(kind):
        r = rules[kind]
        return max(D(0), r["most"] - max(D(0), at - r["over"]) * D(str(r["percent"])) / 100)
    return dollars(max(one("hoh"), one("single")) if status == "hoh" else one(status))


def renter_credit(rent, heat, data):
    r = data["school_property_tax"]
    return 0 if rent < 1 else min(r["most"], dollars(middle(rent, r["rent_step"]) * r["heat_included" if heat else "heat_not_included"] * r["percent"] / 10000))


def homeowner_credit(paid, data):
    r = data["school_property_tax"]
    return 0 if paid < 1 else min(r["most"], dollars(middle(paid, r["tax_step"]) * r["percent"] / 100))


def homestead_offset(income, data):
    """Schedule H, Table A: how much of the rent or property tax they're expected to pay themselves."""
    r = data["homestead"]
    start, end = r["income_start"], r["income_limit"]
    if income < start:
        return 0
    low = start + (income - start) // r["income_step"] * r["income_step"]
    return dollars((D(low + min(low + r["income_step"], end)) / 2 - start) * r["most"] / (end - start))


def homestead_credit(left, data):
    """Schedule H, Table B."""
    r = data["homestead"]
    if left <= 0:
        return 0
    return percent(r["most"], r["credit_percent"]) if left >= r["most"] else max(r["least"], percent(middle(left, r["credit_step"]), r["credit_percent"]))


def care_rate(income, data):
    r = data["child_care"]
    return max(r["least"], r["most"] - max(0, -(-(income - r["over"]) // r["per"])))


# ---------------------------------------------------------------- schedules

def gains(sd, federal, carry, ordinary, data):
    """Schedule WD. federal is Form 1040 line 7, carry the losses left from last year's Wisconsin return, and ordinary the Wisconsin income without any gains or losses."""
    W = {}
    for theirs, ours in SALES.items():
        for column in "degh":
            if f"{theirs}_{column}" in sd:
                W[ours + column] = sd[f"{theirs}_{column}"]
    W["7"], W["14"], W["16"] = -carry["short"], sd.get("13", 0), -carry["long"]
    W["8"] = sum(W.get(f"{n}h", 0) for n in ("1a", "1b", "2", "3")) + W["7"]
    W["17"] = sum(W.get(f"{n}h", 0) for n in ("9a", "9b", "10", "11")) + W["14"] + W["16"]
    W["18"] = W["8"] + W["17"]
    gain = loss = 0
    if W["18"] >= 0:
        W["19"] = max(0, min(W["17"], W["18"]))
        W["20"] = W["26"] = percent(W["19"], data["gain_exclusion_percent"])
        W["27"] = gain = W["18"] - W["26"]
    else:
        W["28"] = loss = min(-W["18"], data["loss_limit"], max(0, ordinary))
    W["add"] = W["subtract"] = 0
    if gain - loss != federal:
        for mine, theirs, a, b, more, less in ((gain, max(0, federal), "29b", "29a", "29c", "29d"), (loss, max(0, -federal), "29f", "29e", "29g", "29h")):
            if mine or theirs:
                W[a], W[b] = mine, theirs
                W[more], W[less] = max(0, mine - theirs), max(0, theirs - mine)
        W["add"] = W.get("29c", 0) + W.get("29h", 0)
        W["subtract"] = W.get("29d", 0) + W.get("29g", 0)
    if -W["18"] > loss:
        W["30"], W["35"] = max(0, -W["8"]), max(0, -W["17"])
        W["33"] = 0
        if W["30"]:
            W["31"] = max(0, W["17"])
            W["32"] = max(0, W["30"] - W["31"])
            W["33"] = min(loss, W["32"])
            W["34"] = W["32"] - W["33"]
        if W["35"]:
            W["36"] = max(0, W["8"])
            W["37"] = max(0, W["35"] - W["36"])
            W["38"] = loss - W["33"]
            W["39"] = W["37"] - W["38"]
    return W


def college_schedule(x, room, data):
    """One beneficiary's Schedule CS. room is the income that's left to subtract from."""
    C = dict(x)
    C["6"] = C["2"] + C.get("5", 0)
    limit = data["college_savings"]
    for _ in range(2):                                          # the second time only when there's less income than that
        C["7"] = limit
        C["8"] = min(C["6"], limit)
        C["9"] = min(limit - C["8"], C["40"])
        C["10"] = C["8"] + C["9"]
        if C["10"] <= room:
            break
        limit = room
    if C["2"] or C["11"] or C["12"]:                            # only the account's owner keeps the running total
        C["13"] = C["2"] + C["11"] + C["12"]
    C["14"], C["15"] = C["6"], C["10"]
    C["16"] = C["41"] = max(0, C["14"] - C["15"])
    C["42"] = C["40"] + C["41"]
    C["43a"] = C["44"] = C["9"]
    C["45"] = C["42"] - C["44"]
    return C


def itemized_medical(sa, paid, subtracted, exact=D("0.0001")):
    """The page 17 worksheet: insurance that was already subtracted from income doesn't count again. paid and subtracted are (medical, long-term care)."""
    total, allowed = sa.get("1", 0), sa.get("4", 0)
    if not total or not allowed:
        return allowed
    shares = [dollars(allowed * (D(x) / total).quantize(exact)) for x in paid]
    return max(0, allowed - sum(shares)) + sum(max(0, share - less) for share, less in zip(shares, subtracted))


# ---------------------------------------------------------------- labels and boxes

LABELS = {
    "Form 1": {"1": "Federal adjusted gross income", "3": "Federal income for Wisconsin", "3w": "Wages included in line 3", "4": "Additions (Schedule AD)", "5": "Lines 3 and 4", "6": "Subtractions (Schedule SB)", "7": "Wisconsin income", "8": "Standard deduction",
               "9": "Line 7 less line 8", "10a": "Exemptions", "10b": "Exemptions for age 65", "10c": "All exemptions", "11": "Taxable income", "12": "Tax", "13": "Itemized deduction credit", "14": "Child care credit (Schedule WI-2441)", "15b": "Blind worker transportation credit",
               "16a": "School property tax credit for renters", "16b": "School property tax credit for homeowners", "18": "Married couple credit", "21": "All of these credits", "22": "Net tax", "23": "Sales and use tax", "24": "Donations", "25": "Penalty on retirement or HSA withdrawals",
               "27": "Total", "28": "Wisconsin tax withheld", "29": "Estimated payments and last year's credit", "30": "Earned income credit", "33": "Homestead credit (Schedule H)", "34": "Veterans and surviving spouses property tax credit", "37": "Total payments and credits",
               "39": "Payments", "40": "Overpaid", "41": "Refund", "43": "Underpaid", "45": "Amount you owe"},
    "Form 1, Schedule 1": {"s1-1": "Medical", "s1-2": "Interest", "s1-3": "Gifts", "s1-5": "Total", "s1-6": "Standard deduction", "s1-7": "Line 5 less line 6", "s1-9": "Itemized deduction credit"},
    "Form 1, Schedule 2": {"s2a-1": "Your wages", "s2b-1": "Spouse's wages", "s2a-2": "Your business income", "s2b-2": "Spouse's business income", "s2a-3": "Your earned income", "s2b-3": "Spouse's earned income", "s2a-4": "Your adjustments", "s2b-4": "Spouse's adjustments",
                           "s2a-5": "Your qualified earned income", "s2b-5": "Spouse's qualified earned income", "s2-6": "The smaller one, up to the limit", "s2-8": "Married couple credit"},
    "Schedule AD": {"1": "State and city bond interest", "2": "Capital gain addition", "33": "Total additions"},
    "Schedule SB": {"1": "State tax refund", "2": "US government interest", "3": "Unemployment", "4": "Social Security", "5": "Capital gain subtraction", "6": "Medical insurance", "7": "Long-term care insurance", "8": "Tuition", "9": "Private school tuition (Schedule PS)",
                    "10": "Edvest or Tomorrow's Scholar savings (Schedule CS)", "12": "Military retirement", "13": "State or local retirement from before 1964", "14": "Federal retirement from before 1964", "15": "Railroad retirement", "16": "Retirement income subtraction",
                    "17": "$5,000 retirement income subtraction", "18": "Active-duty military pay", "50": "Total subtractions"},
    "Schedule WD": {"8": "Net short-term gain or loss", "17": "Net long-term gain or loss", "18": "Both together", "19": "Gain that gets the 30% exclusion", "26": "Exclusion", "27": "Gain Wisconsin taxes", "28": "Loss Wisconsin allows", "29c": "Added to income", "29d": "Taken off income",
                    "29g": "Taken off income", "29h": "Added to income", "34": "Short-term loss to carry to next year", "39": "Long-term loss to carry to next year"},
    "Schedule WI-2441": {"3": "Care costs", "4": "Benefits from work", "5": "Line 3 less line 4", "6": "Up to the limit", "7": "Your earned income", "8": "Spouse's earned income, or yours again", "9": "The smallest one", "10": "Income", "11": "Percent", "14": "Credit"},
    "Schedule H": {"7": "Wisconsin income", "9a": "Untaxed unemployment", "9b": "Social Security and SSI", "9c": "Railroad retirement", "9d": "Untaxed pensions and IRA money", "9e": "Pay put in a retirement plan", "9f": "Deducted IRA contributions", "9g": "Untaxed interest", "9h": "Scholarships and military pay",
                   "9i": "Support received", "9j": "Cash assistance", "11b": "Workers' compensation and sick pay", "11d": "Untaxed gains", "11e": "Losses from earlier years", "11f": "Other untaxed income", "11h": "Car depreciation", "11j": "Losses added back (Schedule 4)",
                   "12a": "Household income before dependents", "12b": "For dependents", "12c": "Household income", "13": "Property tax bill", "14a": "Rent with heat", "14b": "20% of it", "14c": "Rent without heat", "14d": "25% of it", "15": "Property tax and share of rent",
                   "16": "Up to the limit", "17": "From Table A", "18": "Line 16 less line 17", "19": "Homestead credit"},
}
ZEROS = {"Form 1": ("7", "9", "11", "12", "22", "27"), "Schedule WI-2441": ("11",)}

SSN = {"a": "ss3", "b": "ss2", "c": "ss4"}
LEAD = {"last": "lname", "first": "fname", "mi": "mi", "ssn_a": "ss3", "ssn_b": "ss2", "ssn_c": "ss4", "sp_ssn_a": "sss3", "sp_ssn_b": "sss2", "sp_ssn_c": "sss4", "sp_last": "splname", "street": "address", "apt": "apt", "city": "city", "state": "state", "zip": "zip",
        "place_city": "district/city", "place_village": "district/village", "place_town": "district/town", "place": "reside99", "county": "county"}


def same(*names, start=""):
    return {n: start + n for n in names}


MAPS = {
    "1": {**LEAD, "sp_first": "sfname", "sp_mi": "smi", "school_district": "schdist", "single": "status/Single", "joint": "status/Joint", "hoh": "status/Head Household NOT Married",
          "last_again": ("lnamepg2", "lnamepg3", "lnamepg4", "lnamepg5"), "first_again": ("fnamepg2", "fnamepg3", "fnamepg4", "fnamepg5"), "ssn_a_again": ("ss3pg2", "ss3pg3", "ss3pg4"), "ssn_b_again": ("ss2pg2", "ss2pg3", "ss2pg4"), "ssn_c_again": ("ss4pg2", "ss4pg3", "ss4pg4"),
          **same("2", "3", "4", "5", "6", "7", "8", "9", "10c", "11", "12", "13", "14", "15a", "15b", "16b", "18", "19", "20", "21", "22", "23", "24", "25", "27", "33", "34", "37", "39", "40", "41", "43", "45"),
          "1": "line1", "3w": "3wages", "claimed": "8a/Yes", "10a_n": "10a", "10a": "line10a", "10b_you": "you/Yes", "10b_spouse": "spouse/Yes", "10b_n": "10b", "10b": "line10b", "16a_heat": "16a", "16a_none": "16aa", "16a": "Line16aaa", "16b_paid": "16b", "16b": "16bb",
          "no_use_tax": "23-checkbox/Yes", "25a": "25penalties", "28": "line28", "29": "line29", "30_n": "30", "30_federal": "30a", "30_percent": "30percent", "30": "line30", "phone_area": "area2", "phone": "phone2",
          **{f"s1-{n}": f"sch1-{n}" for n in (1, 2, 3, 5, 6, 7, 9)}, **{f"s2{c}-{n}": f"sch2{c}-{n}" for c in "ab" for n in range(1, 6)}, "s2-6": "sch2-6", "s2-8": "sch2-8", **{f"24{c}": f"sch3-1{c}" for c in "abcdefgh"}, "24_total": "sch3-2"},
    "AD": {"name": ("name", "namep2"), "ssn_a": ("ssn1", "ssn1a"), "ssn_b": ("ssn2", "ssn2a"), "ssn_c": ("ssn3", "ssn3a"), **{n: f"line{n}" for n in ("1", "2", "26", "27")}, "33": "line 33"},
    "SB": {"name": ("name", "namep2", "namep3"), "ssn_a": ("ssn1", "ssn1a"), "ssn_b": ("ssn2", "ssn2a"), "ssn_c": ("ssn3", "ssn3a"),
           **{n: f"line{n}" for n in ("1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "12", "13", "14", "15", "16", "17", "18", "29", "30", "44", "45", "50")}},
    "WD": {"name": ("name", "name2"), "ssn_a": ("ssn1", "ssn1a"), "ssn_b": ("ssn2", "ssn2a"), "ssn_c": ("ssn3", "ssn3a"), **same(*(f"{n}{c}" for n in SALES.values() for c in "degh" if n + c not in ("1ag", "9ag", "9bd", "9be", "9bg", "9bh"))),
           **{f"9b{c}": f"9{c}" for c in "degh"}, **same("7", "8", "14", "16", "17", "18", "19", "20", "26", "27", "28", "29a", "29b", "29c", "29d", "29e", "29f", "29g", "29h", *(str(n) for n in range(30, 40)))},
    "WI-2441": {"name": ("name", "name2"), "ssn_a": ("ss3", "ss3pg2"), "ssn_b": ("ss2", "ss2pg2"), "ssn_c": ("ss4", "ss4pg2"), "deemed": "B/Yes",
                **{k: v for i in (1, 2, 3) for k, v in {f"who{i}": f"Part I name{i}", f"where{i}": f"address{i}", f"city{i}": f"address{i}b", f"number{i}": f"{i}c", f"kind{i}": f"{i}d", f"paid{i}": f"{i}e"}.items()},
                "last1": "Part IIa1 persons last name", "first1": "Part IIa1 First name", "ssn1": "2b", "code1": "2c2", "cost1": "2d2", "last2": "Part IIa2 persons last name", "first2": "Part II2a First name", "ssn2": "2b2", "code2": "2c2c", "cost2": "2d2d",
                "last3": "Part IIa3 persons last name", "first3": "Part II3a First name", "ssn3": "2b3", "code3": "2c2c2", "cost3": "2d2d2", **{str(n): f"Part II {n}" for n in (3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 14)}},
    "PS": {"name": "Name", "ssn_a": "ss1", "ssn_b": "ss2", "ssn_c": "ss3", **{f"{k}{i}": f"{v}{i}" for i in range(1, 6) for k, v in {"school": "school", "where": "address", "town": "citystzp", "number": "fein"}.items()}, "3": "3",
           **{f"{k}{i}": v for i, row in enumerate((("fname1", "1name1", "ss1a", "ss2a", "ss3a", "grade1", "2"), ("fname2", "1name2", "ss4a", "ss5a", "ss6a", "grade2", "2a"), ("fname3", "lname3", "ss7a", "ss8a", "ss9a", "grade3", "2b"), ("fname4", "lname4", "ss10a", "ss11a", "ss13a", "grade4", "2c")), 1)
              for k, v in zip(("first", "last", "a", "b", "c", "grade", "tuition"), row)}},
    "CS": {"name": ("name", "name1pg2"), "ssn": ("ssn", "ssn1pg2"), "last": "Ln1", "first": "Ln1a", "other_last": "Ln4", "other_first": "Ln4a", "owner_last": "Ln3", "owner_first": "Ln3a", "owner_address": "Ln3b", "last_again": ("Pg2LastName", "Pg3LastName"), "first_again": ("Pg2FirstName", "Pg3FirstName"),
           **{str(n): f"Ln{n}" for n in (2, *range(5, 17), 40, 41, 42, 44, 45)}, "43a": "Ln43a2"},
    "H": {**LEAD, "last": "name", "sp_first": "spfname", "sp_mi": "smi", "name_again": ("p2name", "p3name", "p4name"), "first_again": ("p2aname", "p3aname", "p4aname"), "ssn_a_again": ("ss3a", "ss3b", "ss3c"), "ssn_b_again": ("ss2a", "ss2b", "ss2c"), "ssn_c_again": ("ss4a", "ss4b", "ss4c"),
          "1a": "1a", "1b": "1b", **{f"{k}_{a}": f"{b}/{a}" for k, b in {"1c": "1c", "1d": "1d-1", "2": "2", "3": "3", "4a": "4a", "5": "5", "6a": "6a"}.items() for a in ("yes", "no")},
          **same("7", "9a", "9b", "9c", "9d", "9e", "9f", "9g", "9h", "9i", "9j", "11b", "11d", "11e", "11f", "11h", "11j", "12a", "12b", "12c", "13", "14a", "14b", "14c", "14d", "15", "16", "17", "18", "19"), "10": ("line10", "line11a"), "12b_n": "12bdep", "phone_area": "area", "phone": "phone",
          "s4_no": "S4, Line 1/No", **{f"s4-{n}": f"sch4{n}" for n in (2, 3, 11, 12, 13)}},
}


class Wisconsin(State):
    CODE, NAME, KEY, AGENCY = "WI", "Wisconsin", KEY, "Wisconsin Department of Revenue"
    SAME_TAX = ("IL", "IN", "KY", "MI")
    WANTS_EMPLOYER_IDS = False
    MAPS = MAPS
    WRITE = staticmethod(str)
    OPTIONAL = ("donations", "extension_payment", "homestead", "veterans_credit", "veterans_credit_land", "married_but_lived_apart", "blind_transport", "interest_not_allowed", "medical_insurance_itemized", "long_term_care_itemized", "care_provider_kinds", "us_government_dividends")

    # ------------------------------------------------ answers

    def where_they_live(self, q, data):
        place = q.get("place")
        if not isinstance(place, dict) or place.get("type") not in ("city", "village", "town") or not place.get("name"):
            raise InputError('wisconsin.place is missing. Where they lived on December 31, like {"type": "city", "name": "Madison"}. The type is city, village or town, and it\'s on a property tax bill.')
        if not q.get("county"):
            raise InputError("wisconsin.county is missing. It's the county they lived in on December 31.")
        if str(q.get("school_district")) not in data["school_districts"]:
            raise InputError("wisconsin.school_district has to be a 4-digit number from the list on page 45 of the Form 1 instructions. It's the district they lived in on December 31.")

    def rows(self, q, key, why):
        x = q.get(key)
        if not isinstance(x, list):
            raise InputError(f"wisconsin.{key} is missing. {why} Use [] if none.")
        return x

    def member(self, who, fd, name, children=False):
        """The person behind "taxpayer", "spouse" or "dependent 1"."""
        deps = {f"dependent {i}": d for i, d in enumerate(fd["deps"], 1)}
        known = deps if children else {**fd["people"], **deps}
        if who not in known:
            raise InputError(f"wisconsin.{name}: who has to be one of {', '.join(known) or 'the dependents, and there are none'}.")
        return known[who]

    def pensions(self, ret, fd):
        """What Schedule SB lines 12 to 15 take off, and each person's retirement income that can count for lines 16 and 17."""
        SB, pool = {}, dict.fromkeys(fd["people"], 0)
        for x, name, taxed in self.taxed_retirement(ret, fd["f1040"]):
            kind = "other" if x["kind"] == "ira" else x.get("wisconsin_kind")
            if kind not in KINDS:
                raise InputError(f"{name}: wisconsin_kind has to be one of {', '.join(KINDS)}. Wisconsin doesn't tax some pensions.")
            if kind in PENSIONS:
                if str(x.get("code")) == "1":
                    raise Unsupported(f"{name}: Wisconsin has no early withdrawal penalty on a pension it doesn't tax. Working out the rest of the penalty needs a closer look.")
                SB[PENSIONS[kind]] = SB.get(PENSIONS[kind], 0) + taxed
            elif kind == "other":
                pool[x.get("owner") or "taxpayer"] += taxed
        return SB, pool

    def tuition(self, q, fd, agi, joint, data):
        r, paid = data["tuition"], {}
        for x in self.rows(q, "tuition", "Tuition and required fees they paid to a college or technical college in Wisconsin, for themselves or a dependent child, less scholarships and other tax-free money."):
            who = self.member(x.get("who"), fd, "tuition")
            words = str(who.get("relationship") or "").lower().replace("step ", "step").replace("-", "").split()
            if who in fd["deps"] and (not set(words) & set(CHILDREN) or set(words) & {"of", "law", "god"}):
                raise InputError(f"wisconsin.tuition: {who['first']} is a {who.get('relationship')}. Wisconsin only counts tuition for them, a spouse or their own child who's a dependent. Take it out.")
            paid[x["who"]] = paid.get(x["who"], D(0)) + money(x.get("paid"), "wisconsin.tuition paid")
        total, limit = sum(min(r["each"], dollars(x)) for x in paid.values()), r["joint" if joint else "other"]
        over = min(max(0, agi - limit["over"]), limit["width"])
        return dollars(total - D(total) * over / limit["width"])

    def private_school(self, q, fd, data):
        r, schools, children = data["private_school"], [], []
        for x in self.rows(q, "private_school", "Tuition they paid to a private school for a dependent child in kindergarten to grade 12."):
            child, school = self.member(x.get("who"), fd, "private_school", True), x.get("school") or {}
            if not x.get("grade") or not all(school.get(k) for k in ("name", "address", "city", "employer_id")):
                raise InputError("wisconsin.private_school: each child needs a grade, and a school with its name, address, city and employer_id. Schedule PS asks for them.")
            if any(c["who"] == x["who"] for c in children):
                raise Unsupported("A child who went to two private schools in one year needs a closer look than this skill gives.")
            if school not in schools:
                schools.append(school)
            low, high = (min(r[k], dollars(money(x.get(k), f"wisconsin.private_school {k}"))) for k in ("elementary", "secondary"))
            children.append({"who": x["who"], "first": child["first"], "last": surname(child), "grade": str(x["grade"]), "tuition": min(r["secondary"], low + high)})
        return {"schools": schools, "children": children, "3": sum(c["tuition"] for c in children)} if children else None

    def college(self, q):
        out = []
        for i, x in enumerate(self.rows(q, "college_savings", "Money put into Edvest or Tomorrow's Scholar accounts for 2025, one entry for each beneficiary."), 1):
            name = f"wisconsin.college_savings #{i}"
            if not x.get("first") or not x.get("last"):
                raise InputError(f"{name}: the beneficiary's first and last name are missing.")
            for key in ("contributed", "contributed_by_others", "contributed_2014_to_2024", "carryover_from_2024"):
                if key not in x:
                    raise InputError(f"{name}: {key} is missing. Enter 0 if none.")
            if any((x["first"], x["last"]) == (y["first"], y["last"]) for y in out):
                raise InputError(f"{name}: put everything for one beneficiary in one entry.")
            C = {"first": x["first"], "last": x["last"], **{line: dollars(money(x[key], name)) for line, key in (("2", "contributed"), ("11", "contributed_by_others"), ("12", "contributed_2014_to_2024"), ("40", "carryover_from_2024"))}}
            other = x.get("other_account")
            if other:
                if not all(other.get(k) for k in ("first", "last", "address")):
                    raise InputError(f"{name}: other_account needs the account owner's first and last name and address.")
                C.update({"5": dollars(money(other.get("contributed"), name)), "owner_first": other["first"], "owner_last": other["last"], "owner_address": other["address"]})
            out.append(C)
        return out

    def rent(self, rows, key, amount):
        """(rent with heat, rent without)."""
        out = {True: D(0), False: D(0)}
        for x in rows:
            out[flag(x, "heat_included", key)] += money(x.get(amount), f"{key} {amount}")
        return dollars(out[True]), dollars(out[False])

    def own_use_tax(self, q, data):
        x, r = q.get("use_tax"), data["use_tax"]
        if not isinstance(x, dict):
            if x in (None, "table"):
                raise InputError('wisconsin.use_tax is missing. It\'s tax on things bought without sales tax. Enter {"purchases": 200} with what they cost, or the tax itself, or 0. Wisconsin has no table to estimate it.')
            return dollars(money(x, "wisconsin.use_tax"))
        county = str(q["county"]).lower().replace(" county", "").strip()
        if county in r["changed_this_year"]:
            raise InputError(f"wisconsin.use_tax: the sales tax in {q['county'].replace(' County', '')} County changed during the year. Work it out with page 23 of the instructions, and enter the tax as a number.")
        rate = D(str(r["state"])) + D(str(r["counties"].get(county, r["county"])))
        if q["place"]["type"] == "city" and q["place"]["name"].strip().lower() == "milwaukee":
            rate += r["milwaukee_city"]
        return dollars(money(x.get("purchases"), "wisconsin.use_tax purchases") * rate / 100)

    def ira_deductions(self, ret, fd):
        """{person: deduction}. The federal return only has one number for both."""
        total, given = (fd["s1"] or {}).get("20", 0), {who: dollars(money(x.get("traditional"))) for who, x in ((ret["adjustments"].get("ira") or {}).items())}
        if not total or sum(given.values()) == total:
            return given if total else {}
        savers = [who for who, x in given.items() if x]
        if len(savers) > 1:
            raise Unsupported("Both spouses put money in an IRA and only part of it is deductible, so the married couple credit can't be split between them here.")
        return {savers[0]: total}

    # ------------------------------------------------ the return

    def compute(self, ret, fd, q, data, notes):
        self.where_they_live(q, data)
        if fd["status"] == "hoh" and flag(q, "married_but_lived_apart", KEY):
            raise Unsupported("Wisconsin wants the other spouse's name and Social Security number from a head of household who's still married, and halves some limits. This skill doesn't do that.")
        self.stop_on(q, other_income_changes="They have income or a deduction that Wisconsin treats differently, and this skill doesn't work it out.", other_credits="They have a Wisconsin credit that this skill doesn't work out.")
        answers = {"duty": self.by_person(q, "active_duty_pay", fd["people"], "Pay in W-2 box 1 for active duty in the US armed forces. Wisconsin doesn't tax it."),
                   "medical": self.amount(q, "medical_insurance", "Premiums they paid themselves for health, dental and vision insurance, with money that was taxed. Medicare premiums count. Pre-tax payroll deductions and HSA money don't."),
                   "care": self.amount(q, "long_term_care_insurance", "Premiums they paid themselves for long-term care insurance."), "college": self.college(q), "carry": self.losses(q),
                   "property_tax": self.amount(q, "property_tax_paid", "Property tax they paid in 2025 on their home, whatever year it was for, without special charges.")}
        for who, x in answers["duty"].items():
            if x > dollars(self.wages(fd, who)):
                raise InputError(f"wisconsin.active_duty_pay is more than the {who}'s wages.")
        kinds, pool = self.pensions(ret, fd)
        limits = data["retirement"]
        old = [who for who, p in fd["people"].items() if p["_born"] <= date.fromisoformat(data["born_by"]["67"])]
        most = min(limits["each"] * 2, sum(pool.values())) if len(old) == 2 else sum(min(limits["each"], pool[who]) for who in old)

        q = dict(q, _certified=bool(q.get("veterans_credit")))

        def way(subtraction, veteran=True, small=None):
            return self.figure(ret, fd, q if veteran else dict(q, veterans_credit=False), data, answers, kinds, pool, subtraction, small)

        def worth(x):
            return x["refund"] - x["owed"]

        def attempt(**how):
            """Another way to do the return, or None if this skill can't do that one."""
            try:
                return way(0, **how)
            except Unsupported as e:
                skipped.append(str(e))
        skipped, st = [], way(0)
        veteran, ways = st, [(st, [])]
        if st["L"].get("34"):                           # that credit rules out the homestead and school property tax credits
            ways.append((attempt(veteran=False), ["The veterans property tax credit isn't used this year, because Wisconsin doesn't allow it with the homestead and school property tax credits, and those are worth more here."]))
        for x, why in list(ways):
            if x and x["SB"].get("17") and x["unused"]:
                ways.append((attempt(veteran=x is veteran, small=max(0, x["SB"]["17"] - x["unused"])),
                             why + ["Only part of the $5,000 retirement subtraction (Schedule SB line 17) is used. Wisconsin lets people take less of it, so more of their insurance or tuition counts and the homestead credit is bigger."]))
        st, why = max(((x, why) for x, why in ways if x), key=lambda pair: worth(pair[0]))
        st["notes"] += why
        if skipped:
            st["notes"].append(f"They may do better with Wisconsin's homestead credit, but this skill couldn't work it out: {skipped[0]}")
        if most:
            other = way(most)
            saved = worth(other) - worth(st)
            if saved > 0:
                st = other
                st["notes"].append(f"Wisconsin's retirement income subtraction (Schedule SB line 16) is used, so the return claims no credits. That's the law's rule. This way comes out ${saved:,} better than keeping the credits.")
            elif saved < 0:
                st["notes"].append(f"Wisconsin's retirement income subtraction (Schedule SB line 16) isn't used, because it would cost them every credit. Keeping the credits comes out ${-saved:,} better.")
        notes += st.pop("notes")
        for employer, state in self.withheld_elsewhere(fd):
            notes.append(f"{employer} took out {state} tax, but Wisconsin residents only owe Wisconsin tax on that pay. They have to file a {state} return to get a refund of it.")
        return st

    def losses(self, q):
        x = q.get("loss_carryover")
        if not isinstance(x, dict) or not {"short", "long"} <= set(x):
            raise InputError('wisconsin.loss_carryover is missing. Lines 34 and 39 of last year\'s Wisconsin Schedule WD. They can differ from the federal ones. Use {"short": 0, "long": 0} if none.')
        return {k: dollars(money(x[k], f"wisconsin.loss_carryover.{k}")) for k in ("short", "long")}

    def figure(self, ret, fd, q, data, answers, kinds, pool, subtraction, small=None):
        """The whole return, with this much taken off on Schedule SB line 16. Taking any off gives up the credits. small is the most to take on line 17."""
        F, s1, people, notes = fd["f1040"], fd["s1"] or {}, fd["people"], []
        joint = fd["status"] == "mfj"
        status = "joint" if joint else "single" if fd["status"] == "single" else "hoh"
        agi, duty = F["11a"], sum(answers["duty"].values())
        exempt = "Wisconsin only leaves out interest from the bonds listed in the Schedule AD instructions, line 1. Most of its own city and state bonds aren't on the list."
        AD = {"1": dollars(sum((x for *_, x in self.other_bonds(ret, exempt)), D(0)))}

        # Subtractions that don't depend on how much income is left
        SB = {"1": s1.get("1", 0), "2": self.government_interest(fd, q), "4": F["6b"], **kinds, "16": subtraction, "18": duty}
        if s1.get("7"):
            room = max(0, agi - data["unemployment"]["joint" if joint else "other"] - F["6b"] - SB["1"])
            SB["3"] = s1["7"] - min(s1["7"], dollars(D(room) / 2))
        PS = self.private_school(q, fd, data)
        SB["9"] = PS["3"] if PS else 0
        limits, left = data["retirement"], subtraction
        if agi < limits["small_income"]["joint" if joint else "other"]:
            SB["17"] = 0
            for who, p in people.items():
                if p["_born"] <= date.fromisoformat(data["born_by"]["65"]):
                    used = min(left, pool[who]) if p["_born"] <= date.fromisoformat(data["born_by"]["67"]) else 0
                    left -= used
                    SB["17"] += min(limits["small"], pool[who] - used)
            SB["17"] = SB["17"] if small is None else min(SB["17"], small)
        repaid, credit = (fd["s8962"] or {}).get("29", 0), (fd["s8962"] or {}).get("26", 0)
        wanted = {"6": max(0, answers["medical"] - credit + repaid), "7": answers["care"], "8": self.tuition(q, fd, agi, joint, data)}

        def limited(income):
            """Lines 6, 7, 8 and 10 can't take income below zero. Returns them, the Schedules CS and what's left."""
            out, room, sheets = {}, max(0, income), []
            for line, x in wanted.items():
                out[line] = min(x, room)
                room -= out[line]
            for x in answers["college"]:
                sheets.append(college_schedule(x, room, data))
                room -= sheets[-1]["10"]
            out["10"] = sum(x["10"] for x in sheets)
            return out, sheets, room

        # Gains
        carry, distributions, WD = answers["carry"], dollars(sum((money(x.get("capital_gain_distributions")) for x in fd["dividends"]), D(0))), None
        base = agi + AD["1"] - sum(SB.values())
        excluded = 0
        if fd["sd"] or any(carry.values()):
            WD = gains(fd["sd"] or {"13": distributions}, F["7a"], carry, limited(base - F["7a"])[2], data)
            AD["2"], SB["5"], excluded = WD["add"], WD["subtract"], WD.get("26", 0)
            if WD.get("34") or WD.get("39"):
                notes.append(f"Losses left over for next year's Wisconsin return: ${WD.get('34', 0):,} short-term and ${WD.get('39', 0):,} long-term. They can differ from the federal ones, so keep Schedule WD.")
        elif distributions:
            SB["5"] = excluded = percent(distributions, data["gain_exclusion_percent"])
        more, CS, _ = limited(base + AD.get("2", 0) - SB.get("5", 0))
        SB.update(more)
        SB["50"] = sum(SB.values())
        AD["33"] = AD["1"] + AD.get("2", 0)
        for x in CS:
            if x["45"]:
                notes.append(f"${x['45']:,} put into college savings for {x['first']} can be subtracted on a later Wisconsin return. Keep Schedule CS.")

        L = {"1": agi, "3": agi, "3w": F["1a"], "4": AD["33"], "5": agi + AD["33"], "6": SB["50"]}
        L["7"] = L["5"] - L["6"]
        L["8"] = standard_deduction(L["7"], status, data)
        if fd["claimed"]:
            L["8"] = min(L["8"], max(data["dependent_deduction"]["least"], fd["earned"] - duty + data["dependent_deduction"]["add"]))
        L["9"] = max(0, L["7"] - L["8"])
        free = [who for who, p in people.items() if not p["can_be_claimed_as_dependent"]]
        older = [who for who in free if people[who]["_born"] <= date.fromisoformat(data["born_by"]["65"])]
        L["10a_n"], L["10b_n"] = len(free) + len(fd["deps"]), len(older)
        L["10a"], L["10b"] = L["10a_n"] * data["exemption"], L["10b_n"] * data["age_exemption"]
        L["10c"] = L["10a"] + L["10b"]
        L["11"] = max(0, L["9"] - L["10c"])
        L["12"] = tax(L["11"], status, data)
        st = {"L": L, "AD": AD, "SB": SB, "WD": WD, "PS": PS, "CS": CS, "CARE": None, "H": None, "older": older, "status": status, "notes": notes, "itemized": False, "claimant": None, "unused": sum(wanted.values()) - sum(more[k] for k in wanted)}
        if not subtraction:
            self.credits(ret, fd, q, data, answers, st)
        L["21"] = sum(L.get(k, 0) for k in ("13", "14", "15b", "16a", "16b", "18"))
        L["22"] = max(0, L["12"] - L["21"])

        L["23"] = self.own_use_tax(q, data)
        gifts = q.get("donations") or {}
        if set(gifts) - set(DONATIONS):
            raise InputError(f"wisconsin.donations can only have {', '.join(DONATIONS)}.")
        for key, letter in DONATIONS.items():
            L[f"24{letter}"] = dollars(money(gifts.get(key), f"wisconsin.donations.{key}"))
        L["24"] = sum(L[f"24{c}"] for c in DONATIONS.values())
        s2 = fd["s2"] or {}
        L["25a"] = s2.get("8", 0) + s2.get("17c", 0)
        L["25"] = percent(L["25a"], data["penalty_percent"])
        L["27"] = sum(L[k] for k in ("22", "23", "24", "25"))
        L["28"] = dollars(sum(self.withheld(ret, fd).values(), D(0)))
        L["29"] = self.estimated(ret) + self.last_years_credit(q, "Line 42 of the 2024 Form 1.") + self.extension(q)
        if not subtraction:
            self.homestead(ret, fd, q, data, st, duty, excluded, carry)
            L["33"] = (st["H"] or {}).get("19", 0)
        L["37"] = L["39"] = sum(L.get(k, 0) for k in ("28", "29", "30", "33", "34"))
        balance = L["39"] - L["27"]
        L["40" if balance >= 0 else "43"] = abs(balance)
        L["41" if balance >= 0 else "45"] = abs(balance)
        shown = L["22"] - L.get("30", 0) - L.get("33", 0) - L.get("34", 0)
        rule = data["underpayment"]
        if -balance >= rule["over"] and -balance * 100 > shown * rule["percent"]:
            notes.append(f"They owe Wisconsin ${rule['over']} or more, so the state may add underpayment interest. Line 44 is left blank, and the state will bill them if it applies.")
        for k in [k for k, x in L.items() if not x and k not in ("1", "7", "8", "9", "11", "12", "22", "27", "40", "41", "10a_n", "10b_n")]:
            del L[k]
        values = {"Form 1": L, "Form 1, Schedule 1": L if L.get("13") else {}, "Form 1, Schedule 2": L if L.get("18") else {}, "Schedule AD": AD if AD["33"] else {}, "Schedule SB": SB if SB["50"] else {}, "Schedule WD": WD or {}, "Schedule WI-2441": st["CARE"] or {}, "Schedule H": st["H"] or {}}
        st["sheets"] = line_sheets(LABELS, values, ZEROS)
        for x in CS:
            st["sheets"][f"Schedule CS, {x['first']} {x['last']}"] = {"6": (f"Put in for {x['first']} for the year", x["6"]), "9": ("Used from earlier years", x["9"]), "10": ("Subtraction", x["10"]), "45": ("Left for next year", x["45"])}
        if PS:
            st["sheets"]["Schedule PS"] = {"3": ("Private school tuition that counts", PS["3"])}
        st.update(refund=max(0, balance), owed=max(0, -balance))
        st["cover"] = [("Wisconsin income", L["7"]), ("Wisconsin tax after credits", L["22"]), ("Payments and refundable credits", L.get("39", 0))]
        return st

    def credits(self, ret, fd, q, data, answers, st):
        """Form 1 lines 13 to 18, 30 and 34."""
        L, SB, people, deps, sa, F = st["L"], st["SB"], fd["people"], fd["deps"], fd["sa"], fd["f1040"]

        # Schedule 1, the itemized deduction credit
        paid = [0, 0]
        if sa.get("4"):
            for i, (line, key) in enumerate((("6", "medical_insurance"), ("7", "long_term_care_insurance"))):
                if SB[line]:
                    paid[i] = self.amount(q, ("medical_insurance_itemized", "long_term_care_itemized")[i], f"It's how much of the medical_expenses in itemized_deductions is {key.replace('_', ' ')}.")
            if sum(paid) > sa.get("1", 0):
                raise InputError("wisconsin.medical_insurance_itemized and long_term_care_itemized are part of medical_expenses, so they can't be more.")
        medical = itemized_medical(sa, paid, (SB["6"], SB["7"]))
        interest, gifts = sa.get("10", 0), sa.get("14", 0)
        if interest and medical + interest + gifts > L["8"]:
            less = self.amount(q, "interest_not_allowed", "The part of their itemized mortgage and investment interest that's for a second home outside Wisconsin, a home that's a boat, or buying US government securities.")
            if less > interest:
                raise InputError("wisconsin.interest_not_allowed is more than the interest on Schedule A.")
            interest -= less
        total = medical + interest + gifts
        credit = percent(max(0, total - L["8"]), data["itemized_credit_percent"])
        if credit:
            L.update({"s1-1": medical, "s1-2": interest, "s1-3": gifts, "s1-5": total, "s1-6": L["8"], "s1-7": total - L["8"], "s1-9": credit, "13": credit})
            st["itemized"] = True

        care = fd["care"]
        if care and care["people"]:
            c, r, costs = care["lines"], data["child_care"], [dollars(money(p["expenses"])) for p in ret["care"]["people"]]
            C = {"3": sum(costs), "4": c.get("24", 0) + c.get("25", 0)}
            C["5"] = max(0, C["3"] - C["4"])
            C["6"] = min(C["5"], r["one" if len(costs) == 1 else "two_or_more"])
            C["7"], C["8"] = c["4"], c["5"]
            C["9"], C["10"] = min(C["6"], C["7"], C["8"]), L["1"]
            rate = care_rate(C["10"], data)
            C["11"], C["12"] = f"{rate:02d}", percent(C["9"], rate)
            C["14"] = C["12"]
            if C["14"]:
                kinds = q.get("care_provider_kinds")
                if not isinstance(kinds, list) or len(kinds) != len(care["providers"]) or set(kinds) - set("ABCD"):
                    if isinstance(kinds, list) and "E" in kinds:
                        raise Unsupported("Schedule WI-2441 wants a statement about a care provider of kind E (other), which this skill doesn't write.")
                    raise InputError("wisconsin.care_provider_kinds needs one letter for each care provider, in order: A for a day care, B for one run or sponsored by an employer, C for a relative or friend, D for a household employee, or E for anything else.")
                st["CARE"], L["14"] = dict(C, costs=costs, kinds=kinds), C["14"]

        riders = {who: p for who, p in people.items() if p["blind"] and self.wages(fd, who) + sum(max(0, c["31"]) for c in fd["sc"] if c["owner"] == who)}
        if riders:
            r = data["blind_transport"]
            L["15a"] = sum(self.by_person(q, "blind_transport", riders, "What a blind worker paid for buses, paratransit, taxis or rides between home and work.", r["most"]).values())
            L["15b"] = percent(L["15a"], r["percent"])

        rent = self.rent(self.rows(q, "rent", "Rent they paid in 2025 for their main home, less food and services. Leave out housing that pays no property tax, such as dorms and most public housing."), "wisconsin.rent", "paid")
        if answers["property_tax"] and flag(q, "veterans_credit", KEY):
            L["34"] = self.one_acre(q, answers["property_tax"])
        else:
            most = data["school_property_tax"]["most"]
            L.update({"16a_heat": rent[0], "16a_none": rent[1], "16b_paid": answers["property_tax"]})
            L["16a"] = min(most, renter_credit(rent[0], True, data) + renter_credit(rent[1], False, data))
            L["16b"] = min(most - L["16a"], homeowner_credit(answers["property_tax"], data))

        if "spouse" in people:
            r, ira, two = data["married_couple"], None, []
            for who, c in (("taxpayer", "a"), ("spouse", "b")):
                S = {"1": dollars(self.wages(fd, who)) - answers["duty"].get(who, 0), "2": sum(b["31"] for b in fd["sc"] if b["owner"] == who)}
                S["3"] = S["1"] + S["2"]
                two.append((who, c, S))
            if all(S["3"] > 0 for *_, S in two):
                ira = self.ira_deductions(ret, fd)
                for who, c, S in two:
                    S["4"] = ira.get(who, 0)
                    S["5"] = max(0, S["3"] - S["4"])
                least = min(r["most"], *(S["5"] for *_, S in two))
                if percent(least, r["percent"]):
                    for _, c, S in two:
                        L.update({f"s2{c}-{k}": x for k, x in S.items()})
                    L["s2-6"], L["s2-8"] = least, percent(least, r["percent"])
                    L["18"] = L["s2-8"]

        children = len(fd["eic"]["children"])
        if F["27a"] and children:
            L["30_n"], L["30_federal"], L["30_percent"] = children, F["27a"], data["earned_income_percent"][str(min(children, 3))]
            L["30"] = percent(F["27a"], L["30_percent"])

    def one_acre(self, q, paid):
        """Form 1 instructions, line 34, Worksheets 1 and 2: only the home and one acre count."""
        x, keys = q.get("veterans_credit_land"), ("land_value", "acres", "home_value", "total_value")
        if not isinstance(x, dict) or x and set(x) != set(keys):
            raise InputError("wisconsin.veterans_credit_land is missing. The veterans credit only counts one acre. Use {} if the home is on an acre or less. If not, it needs land_value, acres, home_value and total_value from the tax bill.")
        if not x:
            return paid
        land, acres, home, total = (money(x[k], f"wisconsin.veterans_credit_land.{k}") for k in keys)
        if acres <= 0 or total < land + home:
            raise InputError("wisconsin.veterans_credit_land: total_value is all the land and buildings on the bill, so it can't be less than land_value and home_value together. acres can't be 0.")
        return dollars(paid * min(D(1), (land / max(D(1), acres) + home) / total))

    def homestead(self, ret, fd, q, data, st, duty, excluded, carry):
        """Schedule H. It's asked about only when the income already known is under the limit."""
        L, SB, WD, F, s1, people, r = st["L"], st["SB"], st["WD"], fd["f1040"], fd["s1"] or {}, fd["people"], data["homestead"]
        x = q.get("homestead")
        if x is False or L.get("34"):
            return
        ages = {who: next((n for n in (62, 18) if p["_born"] <= date.fromisoformat(data["born_by"][str(n)])), 0) for who, p in people.items()}
        a = x if isinstance(x, dict) else {}
        young = [who for who, p in people.items() if ages[who] == 18 and p["can_be_claimed_as_dependent"]]
        claimed = a.get("claimed_as_dependent")
        able = [who for who in people if ages[who] and not (who in young and who in (claimed or []))]

        H = {"7": L["7"], "9a": SB.get("3", 0), "9b": F["6a"], "9c": 0, "9d": 0}
        for i, p in enumerate(ret["retirement_income"], 1):
            whole = 0 if str(p.get("code")).upper() == "G" else dollars(money(p["box1"])) - dollars(money(p.get("rolled_over")))
            H["9c" if p.get("wisconsin_kind") == "railroad" else "9d"] += whole
        H["9d"] -= F["4b"] + F["5b"] - sum(SB.get(k, 0) for k in ("12", "13", "14", "15", "17"))
        H["9e"] = dollars(sum((money((w.get("box12") or {}).get(c)) for w in fd["w2s"] for c in DEFERRED), D(0)))
        H["9f"] = s1.get("20", 0)
        H["9g"] = SB["2"] + F["2a"] - st["AD"]["1"]
        H["9h"] = duty
        H["11d"] = excluded
        losses, brought = [c for c in fd["sc"] if c["31"] < 0], sum(carry.values())
        stock = used = 0
        if WD:
            now = WD["18"] + brought
            stock = min(WD.get("28", 0), max(0, -now))
            used = brought if WD["18"] >= 0 else max(0, now) + WD["28"] - stock if brought else 0
        H["11e"] = used

        def miles(cs):
            return percent(sum(c.get("44a", 0) for c in cs), r["mile_cents"])
        H["11h"] = miles(fd["sc"])
        if losses or stock:
            H["s4-2"], H["s4-3"] = -sum(c["31"] for c in losses), stock
            H["s4-11"], H["s4-12"] = H["s4-2"] + stock, miles(losses)
            H["s4-13"] = H["11j"] = max(0, H["s4-11"] - H["s4-12"])
        for key, (line, why) in NONCASH.items():
            H[line] = H.get(line, 0) + (self.amount({key: a.get(key)}, f"homestead.{key}", f"It counts for the homestead credit: {why}") if a else 0)
        H["10"] = sum(H.get(k, 0) for k in ("7", "9a", "9b", "9c", "9d", "9e", "9f", "9g", "9h", "9i", "9j"))
        H["12a"] = H["10"] + sum(H.get(k, 0) for k in ("11b", "11d", "11e", "11f", "11h", "11j"))
        H["12b_n"] = sum(d["lived_with_you_over_half_year"] for d in fd["deps"])
        H["12b"] = H["12b_n"] * r["dependent"]
        H["12c"] = H["12a"] - H["12b"]
        if H["12c"] >= r["income_limit"] or not able:
            return
        if not a:
            raise InputError(f"wisconsin.homestead is missing. Their household income looks like it's under ${r['income_limit']:,}, so they may get Wisconsin's homestead credit, up to {percent(r['most'], r['credit_percent']):,} dollars. "
                             "See references/states/wi.md for what to ask. Use false only if they don't want it, or they don't pay rent or property tax on a home.")
        if flag(a, "disqualified", "wisconsin.homestead"):
            return
        if young and (not isinstance(claimed, list) or set(claimed) - set(people)):
            raise InputError('wisconsin.homestead.claimed_as_dependent is missing. List who someone else\'s 2025 federal return really claims, like ["taxpayer"], or [].')
        if q.get("_certified") and flag(a, "veterans_credit_on_2025_bill", "wisconsin.homestead"):
            return                                      # Schedule H, step 2e
        if flag(a, "special_case", "wisconsin.homestead"):
            raise Unsupported("Their homestead credit needs a part of Schedule H that this skill doesn't do, such as a move, a marriage or divorce, separate homes, more than an acre, or Wisconsin Works payments.")
        disabled = a.get("disabled")
        if not isinstance(disabled, list) or set(disabled) - set(people):
            raise InputError('wisconsin.homestead.disabled is missing. List who can\'t work because of a disability that lasts a year or longer, like ["taxpayer"], or [].')
        earned = {who: self.wages(fd, who) + sum(c["31"] for c in fd["sc"] if c["owner"] == who) for who in people}
        claimant = next((who for test in (lambda w: ages[w] == 62, lambda w: w in disabled, lambda w: earned[w] > 0 and sum(earned.values()) > 0) for who in able if test(who)), None)
        if not claimant:
            return
        H["13"] = self.amount(a, "homestead.property_tax_bill", "The net property tax on the bill they got in December 2025, after the lottery credit and without special charges, whether it's paid or not.")
        H["14a"], H["14c"] = self.rent(self.rows(a, "rent_certificates", "One entry for each rent certificate their landlord signed, with the rent from line 8a."), "wisconsin.homestead.rent_certificates", "rent")
        H["14b"], H["14d"] = percent(H["14a"], r["heat_included"]), percent(H["14c"], r["heat_not_included"])
        H["15"] = H["13"] + H["14b"] + H["14d"]
        if not H["15"]:
            return
        if any(c.get("30b") for c in fd["sc"]):
            raise Unsupported("Part of their home is used for a business, so the homestead credit needs Schedule 2 of Schedule H. This skill doesn't do that.")
        H["16"] = min(H["15"], r["most"])
        H["17"] = homestead_offset(H["12c"], data)
        H["18"] = max(0, H["16"] - H["17"])
        H["19"] = homestead_credit(H["18"], data)
        if not H["19"]:
            return
        st.update(H=H, claimant=claimant, disabled=disabled, ages=ages, low_income=H["12a"] < H["13"] + H["14a"] + H["14c"], no_benefits=not H["9b"] and not H["9c"] and any(p["_born"] <= date.fromisoformat(data["born_by"]["65"]) for p in people.values()))

    # ------------------------------------------------ the packet

    def forms(self, ret, fd, st, private, folder):
        people, deps, a, q, L = fd["people"], fd["deps"], ret["address"], ret[KEY], st["L"]

        def number(digits, at=""):
            return {f"{at}ssn_a": digits[:3], f"{at}ssn_b": digits[3:5], f"{at}ssn_c": digits[5:]} if digits else {}

        def head(first, second):
            """The name and address part that Form 1 and Schedule H share."""
            v = {**number(private.get(f"{first}_ssn")), "street": a["street"], "apt": a.get("apt"), "city": a["city"], "state": a["state"], "zip": a["zip"], f"place_{q['place']['type']}": True, "place": q["place"]["name"], "county": q["county"].replace(" County", "")}
            for who, at in ((first, ""), (second, "sp_")):
                if who:
                    p = people[who]
                    v.update({f"{at}last": surname(p), f"{at}first": p["first"], f"{at}mi": p.get("middle_initial")})
            if second:
                v.update(number(private.get(f"{second}_ssn"), "sp_"))
            v.update({f"{k}_again": x for k, x in v.items() if k in ("first", "ssn_a", "ssn_b", "ssn_c")})
            phone = "".join(c for c in str(people[first].get("phone") or "") if c.isdigit())
            if len(phone) == 10:
                v.update(phone_area=phone[:3], phone=f"{phone[3:6]}-{phone[6:]}")
            return {k: x.upper() if isinstance(x, str) else x for k, x in v.items()}
        second = "spouse" if "spouse" in people else None
        top = {"name": couple(people).upper(), **number(private.get("taxpayer_ssn"))}

        def some(values, form, zeros=()):
            return {k: x for k, x in values.items() if k in MAPS[form] and (x or k in zeros)}

        v = {**head("taxpayer", second), "last_again": surname(people["taxpayer"]).upper(), "school_district": str(q["school_district"]), st["status"]: True, "claimed": fd["claimed"], "10b_you": "taxpayer" in st["older"], "10b_spouse": "spouse" in st["older"], "no_use_tax": "23" not in L, "24_total": L.get("24"),
             **some(L, "1", ("1", "3", "5", "7", "8", "9", "10a_n", "10c", "11", "12", "22", "27"))}
        if L.get("40") == 0:
            v["41"] = 0
        out = [("Form 1", self.fill(folder, st, "1", v))]
        if st["H"]:
            H, first = st["H"], st["claimant"]
            other = next((who for who in people if who != first), None)
            v = {**head(first, other), "name_again": surname(people[first]).upper(), **some(H, "H", ("7", "12a", "12c", "17"))}
            year, young = ret["tax_year"], 62 not in st["ages"].values()
            for line, who in (("1a", first), ("1b", other)):
                if who:
                    born = people[who]["_born"]
                    v[line] = str(year - born.year + (born.month == born.day == 1))
            answers = {"2": True, "3": False, "4a": False, "5": False}
            if other:
                answers["6a"] = False
            if young:
                answers["1c"] = bool(st["disabled"])
                if not st["disabled"]:
                    answers["1d"] = True
            v.update({f"{k}_{'yes' if x else 'no'}": True for k, x in answers.items()})
            v["s4_no"] = "s4-11" in H
            out.append(("Schedule H", self.fill(folder, st, "H", v)))
        if st["AD"]["33"]:
            out.append(("Schedule AD", self.fill(folder, st, "AD", {**top, **some(st["AD"], "AD"), "26": st["AD"]["33"], "27": st["AD"]["33"]})))
        if st["SB"]["50"]:
            total = st["SB"]["50"]
            out.append(("Schedule SB", self.fill(folder, st, "SB", {**top, **some(st["SB"], "SB"), "29": total, "30": total, "44": total, "45": total})))
        if st["WD"]:
            out.append(("Schedule WD", self.fill(folder, st, "WD", {**top, **some(st["WD"], "WD", ("8", "17", "18", "19", "20", "26", "27", "28") + (("29a", "29b") if "29a" in st["WD"] else ()) + (("29e", "29f") if "29e" in st["WD"] else ()) + ("30", "31", "35", "36", "38") + (("33",) if st["WD"].get("30") else ()))})))
        if st["CARE"]:
            C, v = st["CARE"], {**top, "deemed": bool(fd["care"].get("deemed"))}
            v.update(some({k: x for k, x in C.items() if k not in ("costs", "kinds")}, "WI-2441"))
            for i, (p, kind) in enumerate(zip(fd["care"]["providers"], C["kinds"]), 1):
                street, _, rest = p["address"].partition(",")
                v.update({f"who{i}": p["name"], f"where{i}": street.strip(), f"city{i}": rest.strip(), f"number{i}": provider_id(p, i - 1, private), f"kind{i}": kind, f"paid{i}": p["paid"]})
            for i, (p, cost) in enumerate(zip(fd["care"]["people"], C["costs"]), 1):
                v.update({f"last{i}": p["last"], f"first{i}": p["first"], f"ssn{i}": ssn(anyone_ssn(p["who"], private)), f"code{i}": "C" if p["who"] == "spouse" else "B" if p["over_12"] else "A", f"cost{i}": cost})
            out.append(("Schedule WI-2441", self.fill(folder, st, "WI-2441", v)))
        if st["PS"]:
            v = {**top, "3": st["PS"]["3"]}
            for i, x in enumerate(st["PS"]["schools"], 1):
                v.update({f"school{i}": x["name"], f"where{i}": x["address"], f"town{i}": x["city"], f"number{i}": x["employer_id"]})
            for i, x in enumerate(st["PS"]["children"], 1):
                digits = anyone_ssn(x["who"], private)
                v.update({f"first{i}": x["first"], f"last{i}": x["last"], f"a{i}": digits[:3], f"b{i}": digits[3:5], f"c{i}": digits[5:], f"grade{i}": x["grade"], f"tuition{i}": x["tuition"]})
            out.append(("Schedule PS", self.fill(folder, st, "PS", v)[:1]))                 # the second page is its instructions
        for x in st["CS"]:
            v = {"name": top["name"], "ssn": ssn(private.get("taxpayer_ssn")), "last_again": x["last"], "first_again": x["first"], **{k: n for k, n in x.items() if k in MAPS["CS"] and k.isalnum() and k[0].isdigit() and (n or k in ("10", "45"))}}
            if x["2"] or x["40"] or not x.get("5"):
                v.update({"last": x["last"], "first": x["first"]})
            if x.get("5"):
                v.update({"other_last": x["last"], "other_first": x["first"], "owner_last": x["owner_last"], "owner_first": x["owner_first"], "owner_address": x["owner_address"]})
            out.append((f"Schedule CS for {x['first']}" if len(st["CS"]) > 1 else "Schedule CS", self.fill(folder, st, "CS", v)))
        if st["itemized"] and not fd["itemized"]:
            out.append((SCHEDULE_A_COPY, None))
        return out + [(FEDERAL_COPY, None)]

    def filing(self, ret, fd, st, private):
        L, H, attach = st["L"], st["H"], []
        write = ["If the Wisconsin Department of Revenue gave you a 7-character Identity Protection PIN, write it next to your signature. The IRS one doesn't work there."]
        if st["CARE"] and not all(provider_id(p, i, private) for i, p in enumerate(fd["care"]["providers"])):
            write.append("Write in each care provider's tax number on Schedule WI-2441, line 1. Form W-10 or the year-end statement has it.")
        if st["itemized"] and not fd["itemized"]:
            write.append("Write “Wisconsin” at the top of the copy of federal Schedule A. You didn't itemize on the federal return, but Wisconsin's credit uses it.")
        if H:
            names = {who: full_name(p) for who, p in fd["people"].items()}
            if H["14a"] or H["14c"]:
                attach.append(("Add your rent certificate,", "one for each home, right behind Schedule H. Your landlord fills it in and signs it. If they won't, the certificate says what to send instead."))
            if H["13"]:
                attach.append(("Add a copy of your 2025 property tax bill", "(the one that's payable in 2026) right behind Schedule H. A mortgage statement or a receipt doesn't count. If it shows no lottery credit, add a note that says why."))
            if 62 not in st["ages"].values() and st["disabled"]:
                attach.append(f"Add proof that {names[st['claimant']]} is disabled: a doctor's statement with the start date, a VA letter that says 100%, or a Social Security document.")
            if st["low_income"]:
                attach.append("Add a note that says how you paid for your home and living costs, because your household income is less than the rent or property tax.")
            if st["no_benefits"]:
                attach.append("Add a note that says the person who is 65 or older got no Social Security, SSI or railroad retirement in 2025.")
            if H.get("11h"):
                attach.append("On the copy of Schedule C, write the number of business miles next to line 9.")
        if L.get("34"):
            attach.append(("For the veterans property tax credit,", "add your property tax bill and proof of what you paid in 2025. Add the Wisconsin Department of Veterans Affairs certificate if this is your first year."))
        if L.get("28"):
            attach.append("Put a copy of every W-2 and 1099 that shows Wisconsin tax withheld behind the Wisconsin forms, in front of the federal copy.")
        if ret[KEY].get("extension_payment"):
            attach.append("If you got more time to file, add a copy of federal Form 4868 at the back, or a note that says which extension you used.")
        where = "They go at the top of every page of Form 1 and each schedule." + (" The children's numbers go on Schedule WI-2441, line 2." if st["CARE"] else "") + (" The children's numbers go on Schedule PS, line 2." if st["PS"] else "")
        return {"sign": "Form 1, page 3" + (", and Schedule H, page 3" if H else ""), "ssn_where": where, "write": write, "attach": attach,
                "print": "Use plain white letter paper and black ink, one side only. Mail these printed pages, not photocopies of them.", "stack": "Use a paper clip, not staples. Send all five pages of Form 1.",
                "pay": "Pay from a bank account at tap.revenue.wi.gov/pay. It's free, and a card costs extra. Or make a check out to \"Wisconsin Department of Revenue\" and paper clip it to the front of Form 1. No voucher is needed.",
                "address": st["data"]["mail"]["homestead" if H else "payment" if st["owed"] else "refund"],
                "online": "Wisconsin mails a check for the refund on a paper return. You can look it up at revenue.wi.gov." if st["refund"] else ""}
