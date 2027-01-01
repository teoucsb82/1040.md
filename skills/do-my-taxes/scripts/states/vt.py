"""Vermont, full-year residents: Form IN-111 with Schedules IN-112, IN-113, IN-119 and IN-153, and the IN-116 voucher."""
from datetime import date
from decimal import Decimal as D

from common import InputError, Unsupported, by_status, dollars, flag, money
from names import given, ssn, surname
from pdfkit import lines
from states.base import FEDERAL_COPY, State, line_sheets, part_of, percent

KEY = "vermont"
MAIN, PART1, PART2, MILITARY, TAX_CREDITS, GAINS, VOUCHER = "Form IN-111", "Schedule IN-112", "Schedule IN-112 Part II", "Schedule IN-113", "Schedule IN-119", "Schedule IN-153", "Form IN-116"
KINDS = ("military", "government_no_social_security", "railroad", "other")
BONDS = {"vsac": "VSAC", "build_america": "Build America", "telecom_authority": "VT Telecom", "public_power": "VT Public"}
HOUSING = ("own", "rent", "neither")
PHONE = "802-828-2865"
UNITS = ("active_duty_outside_vermont", "months_on_active_duty", "guard_training", "loan_repayment")

LABELS = {
    MAIN: {
        "1": "Federal adjusted gross income", "2": "Net changes to federal income (Schedule IN-112, line 19)", "3": "Federal income with changes", "4": "Standard deduction", "5a": "Exemption for you, how many",
        "5b": "Exemption for your spouse, how many", "5c": "Dependents, how many", "5d": "Exemptions, how many", "5e": "Exemptions, amount", "6": "Standard deduction and exemptions", "7": "Vermont taxable income", "8": "Vermont tax",
        "9": "Net adjustment to tax (Schedule IN-119)", "10": "Tax with adjustment", "11": "Gifts to charity", "12": "Percentage of gifts", "13": "Charitable contribution credit", "14": "Vermont income tax",
        "16": "Adjusted Vermont income tax", "18": "Vermont tax credits (Schedule IN-119)", "19": "Total credits", "20": "Tax after credits", "21": "Child care contribution for the self-employed", "22": "Use tax",
        "23": "Total Vermont taxes", "25": "Total taxes and voluntary gifts", "26a": "Vermont tax withheld", "26b": "Estimated payments, last year's refund and extension payment", "26c": "Refundable credits (Schedule IN-112)",
        "26f": "Total payments and credits", "27": "Overpayment", "29": "Refund", "30": "Tax due", "32": "Amount due"},
    PART1: {
        "1": "Tax-exempt interest", "2": "Part of it from Vermont", "3": "Interest from other states' bonds", "6": "Total additions", "7": "US government interest", "8": "Capital gains exclusion (Schedule IN-153)",
        "10": "State refund in federal income", "11": "Medical expense deduction", "12": "Social Security or government pension", "13": "Military retirement and survivor benefits", "14": "Railroad retirement",
        "15": "Interest from exempt Vermont and Build America bonds", "16a": "Student loan interest paid", "16b": "Student loan interest deducted on the federal return", "16c": "Student loan interest left", "18": "Total subtractions", "19": "Net changes"},
    PART2: {
        "1": "Federal child and dependent care credit", "2": "Vermont child and dependent care credit", "3": "Children born from 2019 through 2025, how many", "4": "Child tax credit", "5": "Children on federal Schedule EIC, how many",
        "6": "Federal earned income credit", "7": "Vermont earned income credit", "8": "Veteran credit: federal adjusted gross income", "9": "Income over the limit", "10": "Line 9 in hundreds, how many", "11": "Credit lost", "12": "Veteran tax credit",
        "13": "Total refundable credits"},
    MILITARY: {"30": "Federal adjusted gross income", "Months": "Months on active duty", "32": "Military pay Vermont doesn't tax", "33": "Total", "34": "Vermont income"},
    TAX_CREDITS: {"1": "Federal tax on early withdrawals", "4": "Total", "5": "Vermont's share", "7": "Total additions", "15": "Net adjustment to tax", "Part II 1a": "College savings that count", "Part II 1c": "College savings credit",
                  "Part II 9": "Total credits"},
    GAINS: {"1": "Net long-term capital gain", "4": "Net gain", "8": "Net gain", "9": "Flat exclusion", "10": "Net gain", "11": "Gains on things held three years or less", "12": "Gains on things held longer",
            "13c": "Public stocks, bonds and other financial instruments", "14": "Gains that don't count", "15": "Gains that count", "17": "Gains that count", "18": "Percentage exclusion", "19": "Larger exclusion",
            "Federal": "Federal taxable income", "20": "Limit", "21": "Capital gains exclusion"},
}
ALWAYS = {MAIN: ("1", "7", "23", "25")}


def tax(income, status, data):
    """From the printed table, which uses the middle of each row, or the rate schedule at its end and above."""
    t = data["tax_table"]
    x, rows = D(income), data["tax_schedule"]["from_base_percent"][status]
    if income < t["under"]:
        if income < t["zero_under"]:
            return 0
        x, rows = D(income // t["row"] * t["row"]) + D(t["row"]) / 2, t["from_base_percent"][status]
    start, base, rate = [r for r in rows if r[0] < x or r is rows[0]][-1]
    return dollars(base + (x - start) * D(str(rate)) / 100)


def child_credit(children, agi, data):
    c = data["child_credit"]
    return children * max(0, c["each"] - c["less_per_1000"] * -(-max(0, agi - c["agi_over"]) // 1000))


def veteran_credit(agi, data):
    """Schedule IN-112, lines 8 to 12."""
    c = data["veteran_credit"]
    over = max(0, agi - c["full_up_to"])
    lost = over // 100 * c["less_per_100"]
    return {"8": agi, "9": over, "10": over // 100, "11": lost, "12": c["most"] - lost}


def share_left(agi, none_at, width):
    """How much of an exclusion is left, rounded to two decimals the way the worksheets say."""
    return D(dollars(min(D(1), max(D(0), D(none_at - agi)) / width) * 100)) / 100


# ---------------------------------------------------------------- forms

class Box(str):
    """A checkbox whose own setting has a slash in it, so its name ends at the first slash instead of the last."""

    def rpartition(self, _):
        return self.partition("/")


HEAD = {"last": "TPLastName", "first": "Taxpayer First name", "mi": "Mid Initial", "ssn": "TPSSN"}
IN111 = {
    "last": "TPLastName", "first": "TPFirstName", "mi": "TPInit", "ssn": "TPSSN", "sp_last": "SpLastName", "sp_first": "SpFirstName", "sp_mi": "SpInit", "sp_ssn": "SpSSN", "street": "MailingAddress", "home": "PhysicalStreetAddress",
    "city": "City", "state": "State", "zip": "ZIP", "school": "SchoolCode", "resident": "Residency/Resident", "single": "Filing Status/Single ($7650)", "mfj": Box("Filing Status/Married/ C U Filing Jointly ($15300)"),
    "hoh": "Filing Status/Head of Household ($11450)", "qss": "Filing Status/Qualifying Widow(er) ($15300)", "health": "HCC-Code", "extended": "Extended/Yes",
    **{str(i): f"Line{i}" for i in (*range(1, 5), *range(6, 15), *range(16, 22), 23, 25, 27, 29, 30, 32)}, **{f"5{c}": f"Line5{c}" for c in "abcde"}, **{f"26{c}": f"Line26{c}" for c in "abcf"},
    "15_whole": "Line15-a", "15_part": "Line15-b", "22": "Line22", "no_use_tax": "Line22-NoUseTax/Yes", "dob": "Sig-TP-DOB", "phone": "Sig-TP-Phone", "sp_dob": "Sig-SP-DOB", "sp_phone": "Sig-SP-Phone",
}
IN112 = {**HEAD, **{k: f"PartILine{k}" for k in LABELS[PART1]}, **{k: f"{name}/Yes" for k, name in BONDS.items()}, **{f"b{k}": f"PartIILine{k}" for k in LABELS[PART2]}}
for _i in (1, 2, 3):
    IN112.update({f"c{_i}_{k}": f"PartIILine3Child{_i}{name}" for k, name in (("last", "LastName"), ("first", "FirstName"), ("mi", "MiddleInitial"), ("ssn", "SSN"), ("year", "YearOfBirth"))})
IN113 = {"last": "TPLastName", "first": "TPFirstName", "mi": "TPInitial", "ssn": "TPSSN", "30": "Line 30", "Months": "Number of Months", "32": "Line 32", "33": "Line 33", "34": "Line 34", "whole": "Line 35-1", "part": "Line 35-2"}
IN119 = {**HEAD, **{k: f"Part I Line{k}" for k in ("1", "4", "5", "7", "15")}, "Part II 1a": "Part II Line1a", "Part II 1c": "Part II Line1b", "Part II 9": "Part II Line9"}
IN153 = {"last": "TPLastName", "first": "TPFirstName", "mi": "Mid Initial", "ssn": "TPSSN", **{k: f"Line {k}" for k in LABELS[GAINS] if k != "Federal"}, "Federal": "Federal Taxable Income"}
IN116 = {"last": "TPLastName", "first": "TPFirstName", "mi": "TPMI", "ssn": "TPSSN", "sp_last": "SPLast name", "sp_first": "SPFirst name", "sp_mi": "SPMI", "sp_ssn": "SPSSN", "street": "Mailing Address", "city": "City", "state": "State",
         "zip": "ZIP", "32": "Payment"}


def plain(text):
    """The forms' own boxes take capital letters and no punctuation."""
    return " ".join("".join(c if c.isalnum() else "" if c in ".'’" else " " for c in str(text or "")).upper().split())


def split_percent(x):
    whole, _, part = f"{x:.4f}".partition(".")
    return whole, part


class Vermont(State):
    CODE, NAME, KEY, AGENCY = "VT", "Vermont", KEY, "Vermont Department of Taxes"
    MAPS = {"in-111": IN111, "in-112": IN112, "in-113": IN113, "in-119": IN119, "in-153": IN153, "in-116": IN116}
    OPTIONAL = ("extension_payment", "federal_extension")
    WANTS_EMPLOYER_IDS = False
    WRITE = str

    # ------------------------------------------------ Schedule IN-112, Part I, and what feeds it

    def benefits(self, ret, F):
        """(Social Security, railroad retirement) out of what the federal return taxes. They go on different lines."""
        if not F["6b"]:
            return 0, 0
        got = {True: D(0), False: D(0)}
        for i, x in enumerate(ret["ssa_1099"], 1):
            got[flag(x, "vermont_railroad", f"ssa_1099 #{i}")] += money(x["box5"])
        railroad = dollars(F["6b"] * got[True] / (got[True] + got[False]))
        return F["6b"] - railroad, railroad

    def retirement(self, ret, F, status, agi, data, notes):
        """Lines 12 to 14."""
        got = dict.fromkeys(KINDS, 0)
        for x, name, taxed in self.taxed_retirement(ret, F):
            if x.get("vermont_kind") not in KINDS:
                raise InputError(f"{name}: vermont_kind must be one of {', '.join(KINDS)}. references/states/vt.md says which.")
            got[x["vermont_kind"]] += taxed
        social, tier1 = self.benefits(ret, F)
        r, m = data["retirement_exclusion"], data["military_retirement"]
        left = share_left(agi, by_status(r["none_at"], status), r["phase_out_width"])
        either = dollars(social * left), dollars(min(got["government_no_social_security"], r["most_from_other_systems"]) * left)
        if all(either):
            notes.append("Vermont lets a return leave out Social Security or a government pension, not both. This return uses the larger one.")
        return {"12": max(either), "13": dollars(got["military"] * share_left(agi, m["none_at"], m["phase_out_width"])), "14": got["railroad"] + tier1}

    def gains(self, fd, q, data):
        """Schedule IN-153. The federal return here has no home sales, rentals or equipment, so lines 2, 13a and 13b are empty."""
        F, sd, g = fd["f1040"], fd["sd"], data["capital_gains"]
        net = F["7a"] if sd is None else min(sd["15"], sd["16"])
        if net <= 0:
            return {}
        X = {"1": net, "4": net, "8": net, "9": min(net, g["flat"])}
        if percent(net, g["percent"]) > g["flat"]:          # otherwise the flat exclusion always wins
            what = q.get("eligible_gains")
            if not isinstance(what, dict) or set(what) - {"held_three_years_or_less", "publicly_traded"}:
                raise InputError(f"{KEY}.eligible_gains is missing. Did they sell something they'd held over three years that isn't a home, or a publicly traded stock, bond, fund or other financial instrument? Use {{}} if not. "
                                 "If so, use {\"held_three_years_or_less\": 0, \"publicly_traded\": 0}, with the net long-term gain of each kind that doesn't count.")
            if what:
                X.update({"10": net, "11": self.amount(what, "eligible_gains.held_three_years_or_less", "It's the net long-term gain on things held three years or less.")})
                X["12"] = max(0, net - X["11"])
                X["13c"] = X["14"] = self.amount(what, "eligible_gains.publicly_traded", "It's the net gain on publicly traded stocks, bonds, funds and other financial instruments held over three years.")
                X["15"] = X["17"] = max(0, X["12"] - X["14"])
                X["18"] = min(percent(X["17"], g["percent"]), g["most"])
        X["19"], X["Federal"] = max(X["9"], X.get("18", 0)), F["15"]
        X["20"] = percent(F["15"], g["most_percent_of_federal_taxable_income"])
        X["21"] = min(X["19"], X["20"])
        return X if X["21"] else {}

    def adjustments(self, ret, fd, q, before, gains, status, data, notes):
        """Schedule IN-112, Part I. before is Form IN-111, line 6. Line 4 is empty because the federal return here has no depreciation."""
        F, agi, sa = fd["f1040"], fd["f1040"]["11a"], fd["sa"] or {}
        A = {"1": F["2a"]}
        A["3"] = dollars(sum((x for *_, x in self.other_bonds(ret, "It's the part from Vermont and its towns, or from Puerto Rico, Guam or the US Virgin Islands.")), D(0)))
        A["2"] = A["1"] - A["3"]
        A["6"] = A["3"]
        A["7"] = self.government_interest(fd, q)
        A["8"] = gains.get("21", 0)
        A["10"] = (fd["s1"] or {}).get("1", 0)
        medical = sa.get("4", 0) if fd["itemized"] else 0
        if medical > before:
            fees = self.amount(q, "retirement_community_fees", "It's the monthly or entrance fees to a retirement community that are part of the medical expenses. Vermont doesn't allow those.")
            A["11"] = max(0, medical - fees - before)
            if fees:
                notes.append(f"Vermont: the instructions don't allow any retirement community fees as medical expenses, so this return leaves them all out. The law (32 V.S.A. 5811(21)(C)) may allow a part. They can ask the state at {PHONE}.")
        A.update(self.retirement(ret, F, status, agi, data, notes))
        if F["2b"] or F["3b"]:
            why = f"{KEY}.exempt_bond_interest is taxable interest from bonds of {', '.join(BONDS)}, like {{\"vsac\": 120}}. Use {{}} if none."
            bonds = q.get("exempt_bond_interest")
            if not isinstance(bonds, dict) or set(bonds) - set(BONDS):
                raise InputError(why)
            exact = sum((money(x, f"{KEY}.exempt_bond_interest") for x in bonds.values()), D(0))
            A["15"] = dollars(exact)
            taxed = sum((money(x.get("amount")) - money(x.get("us_treasury")) for x in fd["interest"]), D(0)) + sum((money(x.get("ordinary")) for x in fd["dividends"]), D(0)) - money(q.get("us_government_dividends"))
            if exact > taxed:
                raise InputError(f"{why} It's more than the interest and dividends on the federal return.")
        A["16a"], A["16b"] = self.amount(q, "student_loan_interest", "It's all the student loan interest they paid this year, even the part the federal return doesn't allow."), (fd["s1"] or {}).get("21", 0)
        if A["16a"] < A["16b"]:
            raise InputError(f"{KEY}.student_loan_interest is less than the ${A['16b']:,} on the federal return.")
        A["16c"] = 0 if agi > by_status(data["student_loan_agi_limit"], status) else A["16a"] - A["16b"]
        A["18"] = sum(A.get(k, 0) for k in ("7", "8", "10", "11", "12", "13", "14", "15", "16c"))
        A["19"] = A["6"] - A["18"]
        return A

    # ------------------------------------------------ the rest

    def military_pay(self, q, fd, changes, data, notes):
        """Schedule IN-113, Part II, and the percentage for line 15."""
        agi, pay = fd["f1040"]["11a"], q.get("military_pay")
        if not isinstance(pay, dict) or set(pay) - set(UNITS):
            raise InputError(f"{KEY}.military_pay is military pay in box 1 of a W-2 that Vermont doesn't tax. Use {{}} if none. references/states/vt.md has its parts: {', '.join(UNITS)}.")
        exact = [money(pay.get(k), f"{KEY}.military_pay.{k}") for k in ("active_duty_outside_vermont", "loan_repayment")]
        away, loans = map(dollars, exact)
        months, g = pay.get("months_on_active_duty"), data["guard_training"]
        if away and (isinstance(months, bool) or not isinstance(months, int) or not 1 <= months <= 12):
            raise InputError(f"{KEY}.military_pay.months_on_active_duty must be the number of months on active duty this year, 1 to 12.")
        training = self.by_person(pay, "guard_training", fd["people"], "It's pay for Guard or Reserve training in Vermont.", g["most"]) if pay.get("guard_training") else {}
        if sum(exact, D(0)) + sum((money(x) for x in (pay.get("guard_training") or {}).values()), D(0)) > sum((self.wages(fd, who) for who in fd["people"]), D(0)):
            raise InputError(f"{KEY}.military_pay is more than all the wages on the return.")
        free = away + loans + (sum(training.values()) if agi < g["agi_under"] else 0)
        if not free:
            return {}, D(100)
        if changes > 0:
            raise Unsupported("Vermont's schedule for military pay and its law (32 V.S.A. 5822(e)) work out the percentage differently when Schedule IN-112 adds income, and the law's tax is higher. "
                              f"Ask the Vermont Department of Taxes, {PHONE}, which one to use.")
        if changes < 0:
            notes.append("Vermont: this return works out the military pay percentage the way Schedule IN-113 says. A 2026 law (Act 164) changed the income it's based on, and by the law's wording their tax could be a little lower. "
                         f"They can ask the state at {PHONE}.")
        X = {"30": agi, "Months": months if away else 0, "32": free, "33": free, "34": agi - free}
        return X, (D(X["34"]) / agi * 100).quantize(D("0.0001")) if X["34"] > 0 else D(0)

    def credits(self, fd, q, agi, data):
        """Schedule IN-112, Part II."""
        F, B = fd["f1040"], {}
        if fd["care"] and fd["care"]["lines"].get("11"):
            B["1"] = fd["care"]["lines"]["11"]
            B["2"] = percent(B["1"], data["care_credit_percent"])
        young = [d for d in fd["deps"] if d["qualifying_child"] and data["year"] - d["_born"].year <= data["child_credit"]["oldest"]]
        each = child_credit(1, agi, data)
        if young and each:
            B["3"], B["4"] = len(young), each * len(young)
        if F["27a"]:
            B["5"], B["6"] = len(fd["eic"]["children"]), F["27a"]
            B["7"] = percent(F["27a"], data["earned_income_percent"]["with_children" if B["5"] else "without"])
        if agi < data["veteran_credit"]["none_at"] and flag(q, "veteran", KEY):
            B.update(veteran_credit(agi, data))
        B["13"] = sum(B.get(k, 0) for k in ("2", "4", "7", "12"))
        return (B if B["13"] else {}), young if B.get("3") else []

    def tax_credits(self, fd, q, status, data):
        """Schedule IN-119."""
        rows, totals, most, s2 = q.get("college_savings"), {}, by_status(data["college_savings"]["most"], status), fd["s2"] or {}
        if not isinstance(rows, list) or not all(isinstance(x, dict) and str(x.get("beneficiary") or "").strip() and x.get("amount") is not None for x in rows):
            raise InputError(f"{KEY}.college_savings must be a list of what they put in Vermont's own 529 plan (VHEIP), like [{{\"beneficiary\": \"Ana Sample\", \"amount\": 600}}], or [] if none.")
        for x in rows:
            who = " ".join(str(x["beneficiary"]).lower().split())
            totals[who] = totals.get(who, D(0)) + money(x["amount"], f"{KEY}.college_savings amount")
        C = {"1": s2.get("8", 0) + s2.get("17c", 0), "Part II 1a": dollars(sum((min(x, D(most)) for x in totals.values()), D(0)))}
        C["4"] = C["1"]
        C["5"] = C["7"] = C["15"] = percent(C["4"], data["federal_tax_share_percent"])
        C["Part II 1c"] = C["Part II 9"] = percent(C["Part II 1a"], data["college_savings"]["percent"])
        return C

    def child_care_contribution(self, fd, q, data):
        if not fd["se"]:
            return 0
        away = self.by_person(q, "self_employment_outside_vermont", fd["people"], "It's the part of Schedule SE, line 6, for work done outside Vermont.")
        if any(x > fd["se"].get(who, {}).get("6", 0) for who, x in away.items()):
            raise InputError(f"{KEY}.self_employment_outside_vermont is more than Schedule SE, line 6.")
        return percent(sum(s["6"] for s in fd["se"].values()) - sum(away.values()), data["child_care_contribution_percent"])

    def housing_note(self, fd, q, data, notes):
        h = data["housing"]
        if q.get("housing") not in HOUSING:
            raise InputError(f"{KEY}.housing must be own, rent or neither: did they own and live in their Vermont home, or rent one?")
        if q["housing"] == "own":
            notes.append(f"Vermont: everyone who owns and lives in a home there files a Homestead Declaration every year, Form HS-122. This skill doesn't make it. It's due {h['homestead_due']}, and late after {h['late_after']}. "
                         f"If everyone in the home made ${h['household_income_limit']:,} or less together, add Schedule HI-144 and ask for the property tax credit, up to ${h['most_credit']:,}. The state takes credit claims until {h['credit_last_day']}, "
                         f"less ${h['late_fee']} after {h['late_after']}. Both are free at myVTax.vermont.gov, and they need the property tax bill.")
        elif q["housing"] == "rent" and not fd["claimed"]:
            notes.append(f"The last day to claim Vermont's renter credit for 2025 was {h['renter_last_day']}. It was for people who rented there for {h['renter_months']} months or more. If they sent Form RCC-146 by then, nothing else is needed.")

    def compute(self, ret, fd, q, data, notes):
        F, status, people, deps = fd["f1040"], fd["status"], fd["people"], fd["deps"]
        agi = F["11a"]
        self.stop_on(q, taxed_by_another_state="Another state or a Canadian province taxed some of their income, so the return needs Schedule IN-117. This skill doesn't do that yet.",
                     other_adjustments="They have something this skill's Vermont return doesn't handle yet. references/states/vt.md lists what that covers.",
                     other_credits="Vermont credits other than children, child care, earned income, veterans, gifts and college savings aren't supported.")
        if q.get("school_district") not in data["school_districts"]:
            raise InputError(f"{KEY}.school_district must be the three-digit code of the school district they lived in on December 31, in quotes, like \"035\". The list is in data/{data['year']}/vermont.json.")
        home = plain(q.get("home_on_december_31"))
        home = plain(ret["address"]["street"]) if home == "SAME" else home
        if not home or home.replace(" ", "").startswith("POBOX"):
            raise InputError(f"{KEY}.home_on_december_31 is missing. It's the street address where they lived on December 31. Use \"same\" if it's the address on the return. It can't be a PO box.")
        covered = self.people_in(q, "full_year_health_coverage", people, "Did each of them have health insurance for all of the year? Use {\"taxpayer\": true}.")
        covered = [flag(covered, who, f"{KEY}.full_year_health_coverage") for who in people]
        health = (1 if covered[0] else 2) if len(covered) == 1 else {(True, True): 1, (False, False): 2, (True, False): 3, (False, True): 4}[tuple(covered)]
        self.housing_note(fd, q, data, notes)

        # Page 1
        s, mine = data["standard_deduction"], [not p["can_be_claimed_as_dependent"] for p in people.values()]
        boxes = sum((p["_born"] < date.fromisoformat(s["born_before_for_65"])) + bool(p["blind"]) for p in people.values())
        L = {"1": agi, "4": s[status] + boxes * s["each_box"], "5a": int(mine[0]), "5b": int(len(mine) > 1 and mine[1]), "5c": len(deps)}
        L["5d"] = L["5a"] + L["5b"] + L["5c"]
        L["5e"] = L["5d"] * data["exemption"]
        L["6"] = L["4"] + L["5e"]
        G = self.gains(fd, q, data)
        A = self.adjustments(ret, fd, q, L["6"], G, status, data, notes)
        L["2"] = A["19"]
        L["3"] = L["1"] + L["2"]
        L["7"] = max(0, L["3"] - L["6"])
        L["8"] = tax(L["7"], status, data)
        m = data["minimum_tax"]
        if agi > m["agi_over"]:
            least = percent(agi - A["7"], m["percent"])
            if least > L["8"] and A["14"]:
                raise Unsupported("Vermont's minimum tax would tax their railroad retirement, and federal law doesn't let a state do that (45 USC 231m). The instructions don't say how to fix it. "
                                  f"Ask the Vermont Department of Taxes, {PHONE}.")
            L["8"] = max(L["8"], least)
        C = self.tax_credits(fd, q, status, data)
        L["9"] = C["15"]
        L["10"] = max(0, L["8"] + L["9"])
        if not flag(q, "all_gifts_listed", KEY):
            raise InputError(f"{KEY}.all_gifts_listed is false. Vermont gives a credit for gifts to charity even without itemizing. Put every gift in itemized_deductions as charity_cash or charity_noncash.")
        sa = fd["sa"] or {}
        L["11"] = sa.get("11", 0) + sa.get("12", 0)
        L["12"] = percent(L["11"], data["charity_credit"]["percent"])
        L["13"] = min(L["12"], data["charity_credit"]["most"])
        L["14"] = max(0, L["10"] - L["13"])
        X, share = self.military_pay(q, fd, L["2"], data, notes)
        L["16"] = percent(L["14"], share)

        # Page 2
        L["18"] = L["19"] = C["Part II 9"]
        L["20"] = max(0, L["16"] - L["19"])
        L["21"] = self.child_care_contribution(fd, q, data)
        L["22"] = self.use_tax(q, agi, data["use_tax_table"])
        if q["use_tax"] == "table":
            L["22"] += percent(self.amount(q, "use_tax_large_items", "The table leaves out things that cost $1,000 or more each. It's what those cost, if no sales tax was paid."), data["use_tax_percent"])
        L["23"] = L["25"] = L["20"] + L["21"] + L["22"]
        L["26a"] = dollars(sum(self.withheld(ret, fd).values(), D(0)))
        L["26b"] = self.estimated(ret) + self.last_years_credit(q, "It's line 28a of last year's Form IN-111.") + self.extension(q)
        B, young = self.credits(fd, q, agi, data)
        L["26c"] = B.get("13", 0)
        L["26f"] = L["26a"] + L["26b"] + L["26c"]
        L["27"] = L["29"] = max(0, L["26f"] - L["25"])
        L["30"] = L["32"] = max(0, L["25"] - L["26f"])

        if status == "qss":
            notes.append(f"Vermont: its law (32 V.S.A. 5811(21)(C)) gives a surviving spouse one more exemption of ${data['exemption']:,}, for the spouse who died. The form's instructions for line 5b say not to take it, so this return leaves it out. "
                         f"They can ask the state at {PHONE}.")
        if boxes and fd["itemized"]:
            notes.append(f"Vermont: the instructions for line 4 add ${s['each_box']:,} for each 65-or-older or blind box on Form 1040, and this return does. The law (32 V.S.A. 5811(21)(C)) can be read to leave out people who itemize on the federal return, as they do. "
                         f"They can ask the state at {PHONE}.")
        if L["30"] >= data["underpayment_note_from"]:
            notes.append("Vermont may charge interest and a penalty for paying too little during the year. Line 31 is left blank, and the state can bill them. Worksheet IN-152 shows how it's figured and who is excused.")

        cover = [("Vermont taxable income (line 7)", L["7"]), ("Vermont income tax (line 14)", L["14"])]
        cover += [(n, L[k]) for n, k in (("College savings credit (line 18)", "18"), ("Child care contribution (line 21)", "21"), ("Use tax (line 22)", "22"), ("Total Vermont taxes (line 23)", "23"), ("Tax withheld (line 26a)", "26a"),
                                         ("Other payments (line 26b)", "26b"), ("Refundable credits (line 26c)", "26c")) if L[k] or k == "23"]
        values = {MAIN: L, PART1: A if any(A.values()) else {}, PART2: B, MILITARY: X, TAX_CREDITS: C, GAINS: G}
        return {"refund": L["29"], "owed": L["32"], "cover": cover, "sheets": line_sheets(LABELS, values, ALWAYS), "V": values, "percent": share, "health": health, "young": young}

    # ------------------------------------------------ the packet

    def forms(self, ret, fd, st, private, folder):
        V, people, a, q = st["V"], fd["people"], ret["address"], ret[KEY]
        you, sp, L = people["taxpayer"], people.get("spouse"), V[MAIN]
        head = {"last": plain(surname(you)), "first": plain(you["first"]), "mi": plain(you.get("middle_initial"))[:1], "ssn": ssn(private.get("taxpayer_ssn"))}
        both = dict(head)
        if sp:
            both.update({"sp_last": plain(surname(sp)), "sp_first": plain(sp["first"]), "sp_mi": plain(sp.get("middle_initial"))[:1], "sp_ssn": ssn(private.get("spouse_ssn"))})
        street = " ".join(t for t in (plain(a["street"]), plain(a.get("apt"))) if t)
        where = {"street": street, "city": plain(a["city"]), "state": a["state"], "zip": a["zip"]}
        v = {**lines(L, ("1", "2", "3", "5a", "5b", "5c", "7", "8", "10", "14", "16", "20", "22", "23", "25", "26f")), **both, **where, fd["status"]: True, "resident": True, "school": q["school_district"], "health": str(st["health"]),
             "home": street if str(q["home_on_december_31"]).strip().lower() == "same" else plain(q["home_on_december_31"]), "no_use_tax": not L["22"], "extended": q.get("federal_extension") is True}
        v["15_whole"], v["15_part"] = split_percent(st["percent"])
        for tag, p in (("", you), ("sp_", sp)):
            if p:
                phone = "".join(c for c in str(p.get("phone") or "") if c.isdigit())
                v.update({f"{tag}dob": p["_born"].strftime("%m%d%Y"), f"{tag}phone": f"{phone[:3]}-{phone[3:6]}-{phone[6:]}" if len(phone) == 10 else ""})
        out = [(MAIN, self.fill(folder, st, "in-111", v))]
        A, B = V[PART1], V[PART2]
        if A or B:
            w = {**lines(A), **{f"b{k}": n for k, n in lines(B, ("5", "9", "10", "11") if "12" in B else ("5",)).items()}, **head}
            for k, x in (q.get("exempt_bond_interest") or {}).items() if A.get("15") else ():
                w[k] = bool(money(x))
            numbers = private.get("dependent_ssns") or []
            for i, c in enumerate(st["young"][:3], 1):
                at = next(n for n, d in enumerate(fd["deps"]) if d is c)
                w.update({f"c{i}_last": plain(surname(c)), f"c{i}_first": plain(c["first"]), f"c{i}_mi": plain(c.get("middle_initial"))[:1], f"c{i}_ssn": ssn(numbers[at]) if at < len(numbers) else "", f"c{i}_year": str(c["_born"].year)})
            out.append((PART1, self.fill(folder, st, "in-112", w)))
        if V[MILITARY]:
            w = {**lines(V[MILITARY]), **head}
            w["whole"], w["part"] = split_percent(st["percent"])
            out.append((MILITARY, self.fill(folder, st, "in-113", w)))
        if any(V[TAX_CREDITS].values()):
            out.append((TAX_CREDITS, self.fill(folder, st, "in-119", {**lines(V[TAX_CREDITS]), **head})))
        if V[GAINS]:
            out.append((GAINS, self.fill(folder, st, "in-153", {**lines(V[GAINS]), **head})))
        if L["32"]:
            out.insert(0, (VOUCHER, self.fill(folder, st, "in-116", {**both, **where, "32": L["32"]})))
        return out + [(FEDERAL_COPY, None)]

    def filing(self, ret, fd, st, private):
        V, data, code = st["V"], st["data"], ret[KEY]["school_district"]
        write = [f"Check the school district on Form IN-111, page 1. {code} is {data['school_districts'][code]}."]
        if len(st["young"]) > 3:
            c = st["young"][3]
            write.append(("Add the fourth child.", f"Schedule IN-112 has room for three. On a plain sheet, write your name and Social Security number, \"Schedule IN-112, Part II, line 3\", and the fourth child's name ({c['first']} {surname(c)}), "
                          "Social Security number and year of birth. Put it behind the schedule."))
        attach = ["Add the state copy of every W-2 and 1099 that shows Vermont tax withheld."] if V[MAIN]["26a"] else []
        return {"print": "Print at actual size (100%), on plain white letter paper, one side only. Mail the pages you print, not photocopies, because Vermont says it can't process those. Use blue or black ink for anything you write.",
                "write": write, "attach": attach, "sign": "Form IN-111, page 2",
                "ssn_where": "They go at the top of both pages of Form IN-111, on page 1 of each schedule, and beside each child on Schedule IN-112.",
                "pay": "The easiest way is myVTax.vermont.gov. It's free from a bank account, and then you leave out Form IN-116. To pay by check, make it out to \"Vermont Department of Taxes\" and attach it to the lower left side of the return, with Form IN-116.",
                "late_from": (data["late_filing"]["from"], f"Vermont charges ${data['late_filing']['fee']} for filing this late, even with a refund, unless they have an extension that hasn't ended. It isn't in this packet. Vermont sends a bill."),
                "address": data["mail"]["with_payment" if V[MAIN]["32"] else "no_payment"],
                "online": "Vermont sends refunds of paper returns by check. It also has free e-filing through software companies, for people who qualify: tax.vermont.gov/free-file."}
