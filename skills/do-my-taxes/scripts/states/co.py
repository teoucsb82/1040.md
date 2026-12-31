"""Colorado, full-year residents: Form DR 0104 with its schedules DR 0104AD, CR, CN and TN, and forms DR 0347, 1217 and 1703.

It starts from federal taxable income, so the federal deductions for tips, overtime, car loans and seniors lower Colorado tax too for 2025.
"""
import re
from datetime import date
from decimal import Decimal as D

import engine
from common import InputError, Unsupported, by_status, dollars, flag, money
from credits import age_at_end
from names import anyone_ssn, child_ssn, full_name, provider_id, ssn, surname
from states.base import FEDERAL_COPY, State, line_sheets, percent, up_to

KEY = "colorado"
ROOMS = 5                       # dependents on page 2
RETIREMENT = {"periodic": "regular payments from a pension or annuity, or money taken out of their own business's plan with no extra federal tax", "military": "military retirement", "railroad": "railroad retirement (RRB-1099-R)", "lump_sum": "anything else"}
BENEFITS = {"own": "their own work or a living spouse's", "survivor": "paid because someone died", "railroad": "railroad retirement (RRB-1099)"}
YOUNG = {"not_student": "C1", "student": "C2", "homeless": "C3", "foster_youth": "C4", "none": ""}
DISABILITY = {"social_security": "C1", "human_services": "C2", "other_plan": "C3"}
LEVELS = ("I", "II", "III", "IV", "V", "VI")
ELECTRONIC = "Colorado only takes that electronically. Its free site is Colorado.gov/RevenueOnline."
LABELS = {
    "Form DR 0104": {
        "1": "Federal taxable income", "2": "State income tax addback", "3": "Business income deduction addback", "4": "Standard or itemized deduction addback", "5": "Business meals", "9": "Other states' bond interest", "10": "Subtotal", "11": "Subtractions",
        "12": "Colorado taxable income", "13": "Tax", "16": "Subtotal", "17": "Nonrefundable credits", "21": "Net income tax", "23": "Net tax", "24": "Colorado tax withheld", "25": "Credit from last year", "26": "Estimated payments", "27": "Extension payment",
        "31": "Refundable credits", "33": "Payments and credits", "34": "Federal adjusted gross income", "35": "Social Security that isn't taxed", "36": "State and local bond interest", "37": "Income for the sales tax refund", "38": "TABOR sales tax refund",
        "39": "Payments, credits and sales tax refund", "40": "Overpayment", "42": "Refund", "43": "Net tax due", "47": "Amount you owe"},
    "Schedule DR 0104AD": {
        "1": "State tax refund", "2": "US government interest", "3": "Social Security, taxpayer", "4": "Pension, annuity and IRA, taxpayer", "5": "Social Security, spouse", "6": "Pension, annuity and IRA, spouse", "7": "Military retirement under 55, taxpayer",
        "8": "Military retirement under 55, spouse", "10": "CollegeInvest", "11": "Colorado ABLE", "12": "Gifts to charity", "15": "Railroad retirement", "19": "FAMLI benefits", "22": "Total subtractions"},
    "Schedule DR 0104CR": {
        "1": "Child tax credit", "2": "Child care credit", "3": "Earned income", "4": "Federal earned income credit", "5": "Colorado earned income credit", "7": "Business personal property credit", "9": "Earned income credit under age 25", "10": "Early childhood educator credit",
        "21": "Colorado Promise tuition credit", "24": "Disability assistance credit", "25": "Care worker credit", "26": "Total refundable credits", "43A": "Long-term care insurance credit available", "43B": "Long-term care insurance credit used", "64A": "Total available", "65": "Nonrefundable credits used"},
    "Form DR 0104CN": {
        "1": "Federal adjusted gross income", "2": "Children under 6", "3": "Credit for each", "4": "Regular child tax credit", "5": "Children under 6", "6": "Credit for each", "7": "Family affordability credit under 6", "8": "Children 6 to 16", "9": "Credit for each",
        "10": "Family affordability credit 6 to 16", "11": "Total child tax credit"},
    "Form DR 0347": {
        "2e": "Child care costs", "2f": "Earned income", "2g": "Spouse's earned income", "3": "Smallest of those", "4": "Federal adjusted gross income", "5": "Form 2441, line 9a", "6": "Form 1040, line 18", "8": "Form 2441, line 11", "9": "Child care credit", "11": "Low-income credit before the limit", "12": "Low-income child care credit"},
    "Form DR 0104TN": {
        "1": "Form 1040, line 1z", "6": "Line 1 less line 5", "8": "Pay", "9a": "Schedule SE, line 3", "9c": "Self-employment", "9d": "Schedule SE, line 13", "9e": "Self-employment less line 9d", "10b": "Schedule C, line 31", "10c": "Self-employment without Schedule SE", "12": "Earned income",
        "13": "Table amount for earned income", "14": "Federal adjusted gross income", "16": "Table amount for line 14", "17": "Federal credit they would have had", "18": "Colorado earned income credit"},
}
ALWAYS = {"Form DR 0104": ("1", "10", "12", "13", "16", "21", "23", "33", "34", "37", "39"), "Form DR 0104CN": ("1",), "Form DR 0347": ("4", "5", "6"), "Form DR 0104TN": ("1", "8", "12", "14")}


# ------------------------------------------------ worksheets

def tax(income, data):
    """The booklet's table works out the tax at the middle of each row. Above it, it's just the rate."""
    t = data["table"]
    if income <= 0:
        return 0
    if income > t["through"]:
        return percent(income, data["rate"])
    top = up_to([[x, x] for x in t["small_tops"]], income, None)
    low = max((x for x in t["small_tops"] if x < income), default=0)
    if top is None:
        low = (income - 1) // t["step"] * t["step"]
        top = low + t["step"]
    return percent(D(low + top) / 2, data["rate"])


def income_tax_addback(sa, local, standard):
    """The worksheet in Income Tax Topics: State Income Tax Addback. sa is federal Schedule A, local the city income tax in it, standard the federal standard deduction they gave up."""
    if sa["5a_sales"]:
        return 0
    return min(max(0, sa["5e"] - local - sa["5b"] - sa["5c"]), max(0, sa["17"] - standard))


def deduction_addback(agi, deduction, already, status, data):
    """Line 4. already is what line 2 added back."""
    r = data["deduction_limit"]
    extra = max(0, deduction - by_status(r, status) - already)
    if agi == r["income"] and extra:
        raise Unsupported(f"With income of exactly ${agi:,}, Colorado's booklet and its law disagree on whether part of the deductions is added back. Ask the Colorado Department of Revenue.")
    return extra if agi > r["income"] else 0


def business_property_credit(paid, value, data):
    most = data["business_property_value"]
    return dollars(D(paid) if value <= most else D(paid) * most / D(value))


def sales_tax_refund(income, data):
    r = data["sales_tax_refund"]
    return up_to(r["rows"], income, r["above"])


def minimum_tax_applies(income, exemption, added, subtracted, regular, data):
    """Form DR 0104AMT, only to see whether it would add tax. income and exemption are federal Form 6251, lines 4 and 5."""
    return percent(max(0, income - exemption + added - subtracted), data["minimum_tax_rate"]) > regular


MAPS = {
    "dr-0104": {
        "full_year": "RB1/1", "last": "Last Name", "first": "First Name", "mi": "Middle Initial", "dob": "Date of Birth", "ssn": "Social Security Number", "sp_last": "Spouse Last Name", "sp_first": "Spouse First Name", "sp_mi": "Spouse Middle Initial",
        "sp_dob": "Spouse Date of Birth", "sp_ssn": "Spouse Social Security Number", "street": "Physical Street Address 2", "phone": "Phone Number 3", "city": "City 4", "state": "State 5", "zip": "ZIP Code 4", "explain": "Explain Other Additions",
        "routing": "Routing Number 4", "account": "Acount Number 4", "checking": "RB6/1", "savings": "RB7/2", "designee_no": "RB9/1",
        **{f"d{i}_{k}": box.format(i) for i in range(1, ROOMS + 1) for k, box in (("credit", "C6 - Qualifying Child {}/Yes"), ("last", "Last Name Dependent {}"), ("first", "First Name Dependent {}"), ("ssn", "Social Security Number Dependent {}"), ("year", "Year of Birth Dependent {}"))},
        **{k: f"Form Question {k}" for k in LABELS["Form DR 0104"]}},
    "dr-0104ad": {
        "name": "Name", "ssn": "SSN or ITIN", "college_ssn": "SSN or ITIN Owner CollegeInvest", "college_total": "Total Contribution CollegeInvest", "college_name": "Owners Name CollegeInvest", "able_ssn": "SSN or ITIN Owner Colorado ABLE",
        "able_total": "Total Contribution Colorado ABLE", "able_name": "Owners Name Colorado ABLE", "gifts": "Total Contribution Qualifying Charitable", **{k: f"Form Question {k}" for k in LABELS["Schedule DR 0104AD"]}},
    "dr-0104cr": {
        "last": ("Taxpayer Last Name", "Taxpayer Last Name_1"), "first": ("Taxpayer First Name", "Taxpayer First Name_1"), "mi": ("Taxpayer Middle Initial", "Taxpayer Middle Initial_1"), "ssn": ("Social Security Number", "Social Security Number_1"),
        **{k: f"{box}/Yes" for k, box in DISABILITY.items()}, **{k: f"Form Question {k}" for k in LABELS["Schedule DR 0104CR"] if k.isdigit() and k != "65"},
        "43A": "Credit Available 43A", "43B": "Credit Used 43B", "64A": "Credit Available 64A", "65": "Form Question 63"},
    "dr-0104cn": {"last": "Last Name", "first": "First Name", "mi": "Middle Initial", "ssn": "SSN or ITIN", **{k: f"Form Question {k}" for k in LABELS["Form DR 0104CN"]}},
    "dr-0347": {
        "year": "For Tax Year", "name": "Taxpayer Name", "ssn": "SSN or ITIN",
        "p1_name": "1(a) Care Providers First Name or Business Name", "p1_id": "(b) SSN, ITIN or FEIN", "p1_street": "Street Address of Care Provider", "p1_city": "City of Care Provider", "p1_state": "State of Care Provider", "p1_zip": "ZIP Code of Care Provider", "p1_paid": "(d) Amount Paid",
        "p2_name": "1(e) Care Providers First Name or Business Name 1", "p2_id": "(f) SSN, ITIN or FEIN", "p2_street": "(g) Street Address of Care Provider", "p2_city": "City of Care Provider 1", "p2_state": "State of Care Provider 1", "p2_zip": "ZIP Code of Care Provider 1", "p2_paid": "(h) Amount Paid",
        **{f"q{i}_{k}": box.format(x) for i, x in enumerate("abc", 1) for k, box in (("first", "2({}). Child's First Name"), ("last", "Last Name of Child (2{})"), ("year", "Year of birth (2{})"), ("ssn", "SSN or ITIN (2{})"), ("cost", "Qualified Expenses (2{})"))},
        "2e": "2(e). Sum of all child care expenses", "2f": "2(f). Enter earned income", "2g": "2(g). Earned Income for joint return", **{k: f"Form Question {k}" for k in ("3", "4", "5", "6", "8", "9", "11", "12")}},
    "dr-0104tn": {
        "last": "Last Name", "first": "First Name", "mi": "Middle Initial", "ssn": "ITIN or SSN", **{k: f"Line {k}" for k in LABELS["Form DR 0104TN"] if k not in ("16", "17", "18")}, "15_yes": "RB15Yes/Yes", "15_no": "RB15No/No", "16_yes": "RB16Yes/Yes", "16_no": "RB16No/No",
        "16": "ITIN or SSN 30", "17": "ITIN or SSN 32", "18": "ITIN or SSN 33", **{k: f"{box}/Yes" for k, box in YOUNG.items() if box}},
    "dr-1217": {"name": "Taxpayer's Name", "ssn": "SSN or ITIN", "1_id": "Form question 1 ID Number", "4_id": "Form question 4 ID Number", **{str(n): f"Form question {n}" for n in range(1, 8)}},
    "dr-1703": {
        "attest": ("CB1/Yes", "CB2/Yes"), "last": "Last Name", "first": "First Name", "mi": "Middle Initial", "ssn": "SSN/ITIN", "street": "Street Address", "city": "City", "state": "State", "zip": "ZIP", "sp_last": "Last Name 2", "sp_first": "First Name 2", "sp_mi": "Middle Initial 2", "sp_ssn": "SSN/ITIN 2",
        **{f"level{i}": f"RB{i} ECP {x}/{x}" for i, x in enumerate(LEVELS, 1)}, **{f"sp_level{i}": f"RB{i + 6} ECP {x}/{x}" for i, x in enumerate(LEVELS, 1)}, "2": "Question 2", "4": "ITIN or SSN 13", "5": "ITIN or SSN 14"},
}
PAGES = {"dr-0104": (0, 8), "dr-0104ad": (0, 3), "dr-0104cr": (0, 9), "dr-0104cn": (4, 6), "dr-0347": (2, 6), "dr-0104tn": (6, 9), "dr-1217": (3, 5), "dr-1703": (2, 4)}     # without the instructions and blank pages


class Colorado(State):
    CODE, NAME, KEY = "CO", "Colorado", KEY
    AGENCY = "Colorado Department of Revenue"
    MAPS = MAPS
    FULL_NAMES = True

    # ------------------------------------------------ the math

    def compute(self, ret, fd, q, data, notes):
        F, s1, status, joint, agi = fd["f1040"], fd["s1"] or {}, fd["status"], fd["status"] == "mfj", fd["f1040"]["11a"]
        self.stop_on(q, other_additions="Colorado adds something to their income that this skill doesn't work out, such as a college savings withdrawal spent on something else (Form DR 0104, lines 6, 7 and 9).",
                     other_subtractions="Colorado takes something off their income that this skill doesn't work out, such as PERA contributions from 1984 to 1986 or farm land gains (Schedule DR 0104AD).",
                     other_credits="They have a Colorado credit that this skill doesn't work out, such as the one for an electric vehicle or for tax paid to another state.")

        # Additions
        L = {"1": F["11b"] - F["14"], "2": self.state_tax(ret, fd, q) if fd["itemized"] else 0}
        L["3"] = F["13a"] if agi > by_status(data["business_income_addback_over"], status) else 0
        L["4"] = deduction_addback(agi, F["12e"], L["2"], status, data)
        L["5"] = sum(c.get("24b", 0) for c in fd["sc"])
        L["9"] = dollars(sum((x for *_, x in self.other_bonds(ret, "How much came from Colorado and its cities and counties, or a US territory?")), D(0)))
        L["10"] = sum(L[k] for k in ("1", "2", "3", "4", "5", "9"))

        if L["1"] < 0 < L["10"] - L["1"]:
            notes.append(f"Line 1 of Colorado's form is -${-L['1']:,}, though line 15 of the federal return is 0. Colorado's booklet says to enter negative taxable income as negative: ${F['11b']:,} of income less ${F['14']:,} of deductions. It lowers the tax on what Colorado adds back.")
        AD = self.subtractions(ret, fd, q, data)
        L["11"] = AD["22"]
        L["12"] = L["10"] - L["11"]
        L["13"] = L["16"] = tax(L["12"], data)
        private = sum((money(x.get("private_activity")) for x in ret["tax_exempt_interest"]), D(0))
        before_exemption = F["11b"] - F["14"] + (fd["s1a"] or {}).get("37", 0) + (fd["sa"]["7"] if fd["itemized"] else F["12e"]) + dollars(private) - s1.get("1", 0)       # as in engine.check_amt
        if minimum_tax_applies(before_exemption, by_status(fd["data"]["amt"]["exemption"], status), L["10"] - L["1"] - L["2"], AD["22"] - AD["1"], L["13"], data):
            raise Unsupported("This return may owe Colorado's alternative minimum tax (Form DR 0104AMT), which this skill doesn't fill in.")

        # Payments, and the income that decides the sales tax refund
        held = self.withheld(ret, fd)
        L.update({"24": dollars(sum(held.values())), "25": self.last_years_credit(q, "It's line 41 of this year's form, and line 38 of the 2024 one."), "26": self.estimated(ret), "27": self.extension(q)})
        L.update({"34": agi, "35": F["6a"] - F["6b"], "36": L["9"]})
        L["37"] = L["34"] + L["35"] + L["36"]
        rebate = self.took_rebate(fd, q, L["37"], data, notes)
        L["38"] = 0 if rebate else self.sales_tax_refund(fd, q, L, data, notes)

        # Credits
        CN = self.child_credit(fd, agi, data)
        TN = self.young_worker(ret, fd, q, data)
        CC = self.child_care(fd, agi, data)
        W = self.care_workers(fd, q, agi, data)
        E = self.educators(fd, q, agi, data)
        CR = {"1": CN.get("11", 0), "2": CC.get("9", 0) or CC.get("12", 0), "9": TN.get("18", 0), "10": E.get("5", 0), "25": W.get("7", 0)}
        if F["27a"]:
            CR.update({"3": fd["earned"], "4": F["27a"], "5": percent(F["27a"], data["earned_income_percent"])})
        CR["7"] = self.business_property(fd, q, data)
        CR["21"] = self.amount(q, "promise_tuition_credit", "It's on the certificate a Colorado public college gives students whose families have $90,000 or less.")
        proof = self.disability(fd, q, agi, data)
        CR["24"] = 0 if rebate or not proof else up_to(by_status(data["disability"], status), agi, 0)
        CR["26"] = sum(CR.get(k, 0) for k in ("1", "2", "5", "7", "9", "10", "21", "24", "25"))
        CR["43A"] = CR["64A"] = self.long_term_care(q, F["15"], joint, data)
        CR["43B"] = CR["65"] = min(CR["43A"], L["16"])

        L["17"], L["31"] = CR["65"], CR["26"]
        L["21"] = L["23"] = L["16"] - L["17"]
        L["33"] = sum(L[k] for k in ("24", "25", "26", "27", "31"))
        L["39"] = L["33"] + L["38"]
        L["40"] = L["42"] = max(0, L["39"] - L["23"])
        L["43"] = L["47"] = max(0, L["23"] - L["39"])
        if L["23"] - L["24"] - L["31"] - L["38"] >= data["underpayment_over"]:
            notes.append(f"Colorado may add a penalty for paying too little during the year, because ${data['underpayment_over']:,} or more wasn't withheld. Line 46 is left blank. Form DR 0204 works it out and lists the exceptions, such as no Colorado tax the year before.")

        cover = [("Federal taxable income (line 1)", L["1"]), ("Colorado taxable income (line 12)", L["12"]), ("Tax (line 13)", L["13"])]
        cover += [(name, x) for name, x in (("Nonrefundable credits (line 17)", L["17"]), ("Tax withheld (line 24)", L["24"]), ("Other payments (lines 25 to 27)", L["25"] + L["26"] + L["27"]), ("Child tax credit (Schedule DR 0104CR, line 1)", CR["1"]),
                                            ("Earned income credit (Schedule DR 0104CR, lines 5 and 9)", CR.get("5", 0) + CR["9"]), ("Other refundable credits", CR["26"] - CR["1"] - CR.get("5", 0) - CR["9"]), ("TABOR sales tax refund (line 38)", L["38"])) if x]
        values = {"Form DR 0104": L, "Schedule DR 0104AD": AD, "Schedule DR 0104CR": CR, "Form DR 0104CN": CN, "Form DR 0347": CC, "Form DR 0104TN": TN}
        sheets = line_sheets(LABELS, values, ALWAYS)
        for name, x, rows in (("Form DR 1217", W, {"3": "Taxpayer", "6": "Spouse", "7": "Care worker credit"}), ("Form DR 1703", E, {"2": "Taxpayer", "4": "Spouse", "5": "Early childhood educator credit"})):
            if x:
                sheets[name] = {k: (label, x[k]) for k, label in rows.items() if x.get(k)}
        return {"refund": L["42"], "owed": L["47"], "cover": cover, "sheets": sheets, "L": L, "AD": AD, "CR": CR, "CN": CN, "TN": TN, "CC": CC, "W": W, "E": E, "proof": proof if CR["24"] else [], "federal_copy": bool(CC)}

    def state_tax(self, ret, fd, q):
        """Line 2, for people who itemized."""
        sa, rules, extra = fd["sa"], fd["data"], 0
        if sa["5a_sales"] or not sa["5a"]:
            return 0
        if money(ret["itemized_deductions"].get("other_state_income_tax")):
            extra = self.amount(q, "local_income_tax", "How much of itemized_deductions.other_state_income_tax was income tax to a city or county? Colorado only adds back state income tax.")
        local = dollars(sum((money(r.get("local_tax")) for w in fd["w2s"] for r in w.get("state") or []), D(0))) + extra
        if local > sa["5a"]:
            raise InputError(f"{KEY}.local_income_tax is more than all the income tax on Schedule A.")
        standard = rules["standard_deduction"][fd["status"]]
        if fd["claimed"]:
            standard = min(standard, fd["dependent_deduction_base"])
        boxes = sum((p["_born"] < date.fromisoformat(rules["born_before_for_65"])) + p["blind"] for p in fd["people"].values())
        return income_tax_addback(sa, local, standard + boxes * rules["extra_standard_deduction"][fd["status"]])

    # ------------------------------------------------ Schedule DR 0104AD

    def subtractions(self, ret, fd, q, data):
        F, sa, s1, joint = fd["f1040"], fd["sa"], fd["s1"] or {}, fd["status"] == "mfj"
        AD = {"1": s1.get("1", 0), "2": self.government_interest(fd, q), **self.retirement(ret, fd, data)}
        AD["saved"] = {}
        limit = by_status(data["savings_limit"], fd["status"])
        used = {}
        for line, key, plan in (("10", "college_savings", "CollegeInvest"), ("11", "able_savings", "Colorado ABLE")):
            rows = q.get(key)
            if not isinstance(rows, list):
                raise InputError(f"{KEY}.{key} is missing. What did they put into a {plan} account? [{{\"owner\": \"taxpayer\", \"beneficiary\": \"Ana Sample\", \"amount\": 1000}}]. Use [] if nothing.")
            if len(rows) > 1:
                raise Unsupported(f"They put money into more than one {plan} account. {ELECTRONIC}")
            for x in rows:
                if not x.get("owner") or not x.get("beneficiary"):
                    raise InputError(f"{KEY}.{key}: owner and beneficiary are needed. The owner is taxpayer, spouse or someone's full name.")
                given, who = dollars(money(x.get("amount"), f"{KEY}.{key}")), " ".join(x["beneficiary"].lower().split())
                AD[line] = min(given, limit - used.get(who, 0))
                used[who] = used.get(who, 0) + AD[line]
                if given:
                    AD["saved"][line] = (x["owner"], given)
        AD["gifts"] = 0 if fd["itemized"] or fd["claimed"] else sa["11"] + sa["12"]
        AD["12"] = max(0, AD["gifts"] - data["charity_floor"])
        if s1.get("7"):
            AD["19"] = self.amount(q, "famli_benefits", "How much of the money entered as unemployment was really FAMLI, Colorado's paid family leave?")
            if AD["19"] > s1["7"]:
                raise InputError(f"{KEY}.famli_benefits is more than the ${s1['7']:,} on Schedule 1, line 7.")
        AD["22"] = sum(AD.get(k, 0) for k in LABELS["Schedule DR 0104AD"] if k != "22")
        return AD

    def retirement(self, ret, fd, data):
        """Lines 3 to 8 and 15. Each person is worked out alone."""
        F, r, out = fd["f1040"], data["retirement"], {"15": 0}
        shares, groups = {}, {}
        for i, x in enumerate(ret["ssa_1099"], 1):
            if x.get("colorado_kind") not in BENEFITS:
                raise InputError(f"ssa_1099 #{i}: colorado_kind is missing. It's one of these: {'; '.join(f'{k} ({v})' for k, v in BENEFITS.items())}.")
            at = (x["owner"], x["colorado_kind"])
            groups[at] = groups.get(at, D(0)) + money(x["box5"])
        if F["6b"]:
            whole, left = sum(groups.values()), F["6b"]
            for at in list(groups)[:-1]:
                shares[at] = dollars(D(F["6b"]) * groups[at] / whole)
                left -= shares[at]
            shares[list(groups)[-1]] = left
        plans = {who: {"counts": 0, "died": 0, "military": 0} for who in fd["people"]}
        for x, name, taxed in self.taxed_retirement(ret, F):
            kind, code, mine = x.get("colorado_kind"), str(x["code"]), plans[x["owner"]]
            if x["kind"] == "ira":
                kind = "lump_sum" if code == "1" else "periodic"            # code 1 is a withdrawal the IRS charges extra for
            elif kind not in RETIREMENT:
                raise InputError(f"{name}: colorado_kind is missing. It's one of these: {'; '.join(f'{k} ({v})' for k, v in RETIREMENT.items())}.")
            if kind == "railroad":
                out["15"] += taxed
                continue
            if code == "4":
                mine["died"] += taxed
            elif kind == "military":
                mine["military"] += taxed
            if code == "4" or kind != "lump_sum":
                mine["counts"] += taxed
        out["15"] += sum(x for (_, kind), x in shares.items() if kind == "railroad")
        for who, p in fd["people"].items():
            benefit, survivor = sum(shares.get((who, k), 0) for k in ("own", "survivor")), shares.get((who, "survivor"), 0)
            mine, born = plans[who], p["_born"]
            if not benefit and not mine["counts"]:
                continue
            if (born.month, born.day) == (1, 1) and born.year in (r["older_born_by"] + 1, r["younger_born_by"] + 1):
                raise Unsupported(f"The {who}'s birthday is January 1, and Colorado doesn't say whether that person counts as a year older for its retirement subtraction. Ask the Colorado Department of Revenue.")
            social, plan, military = ("5", "6", "8") if who == "spouse" else ("3", "4", "7")
            if born.year <= r["older_born_by"]:
                out[social], most, counts = benefit, r["older"], mine["counts"]
            elif born.year <= r["younger_born_by"]:
                most, counts = r["younger"], mine["counts"]
                out[social] = benefit if F["11a"] <= by_status(r["all_benefits_income"], fd["status"]) else min(benefit, most)
            else:
                most, counts = r["younger"], mine["died"]
                out[social] = min(survivor, most)
                out[military] = min(mine["military"], r["military"])
            out[plan] = min(counts, max(0, most - out[social]))
        return out

    # ------------------------------------------------ credits and the sales tax refund

    def took_rebate(self, fd, q, income, data, notes):
        """The property tax, rent and heat rebate is its own application. It pays the sales tax refund too, and rules out the disability credit."""
        r, people = data["rebate"], fd["people"].values()
        if income >= by_status(r["income"], fd["status"]) or not any(p["_born"].year <= r["born_by"] for p in people):
            return False
        if flag(q, "applied_for_ptc_rebate", KEY):
            notes.append("Colorado pays the TABOR sales tax refund with the property tax, rent and heat rebate, so it isn't on this return. The disability credit can't be combined with that rebate either.")
            return True
        who = "" if any(p["_born"].year <= r["older_born_by"] for p in people) else " It's only for a surviving spouse at their age."
        notes.append(f"They may qualify for Colorado's property tax, rent and heat rebate, up to ${r['most']:,} (Form DR 0104PTC, Colorado.gov/PTC).{who} It's a separate application, not part of this return. Apply, or claim the disability credit here, but not both.")
        return False

    def sales_tax_refund(self, fd, q, L, data, notes):
        r = data["sales_tax_refund"]
        if not isinstance(q.get("prison_180_days"), list) or set(q["prison_180_days"]) - set(fd["people"]):
            raise InputError(f"{KEY}.prison_180_days is missing. List anyone who spent 180 days or more in prison for a felony from July 1, {data['year'] - 1} to June 30, {data['year']}, like [\"spouse\"]. Use [] if nobody.")
        if not flag(q, "postmarked_by_extension_date", KEY):
            notes.append(f"The TABOR sales tax refund is left out. Colorado only pays it on returns mailed by {date.fromisoformat(r['deadline']):%B %d, %Y}.")
            return 0
        cutoff, able = date.fromisoformat(r["adult_born_before"]), 0
        taxed = L["13"] > 0 or any(tax for *_, tax in self.w2s(fd))
        for who, p in fd["people"].items():
            if who in q["prison_180_days"]:
                continue
            if p["_born"] == cutoff and not taxed:
                raise Unsupported("Someone born on January 1, 2007 gets the TABOR sales tax refund according to Colorado's booklet, but not according to its form. Ask the Colorado Department of Revenue.")
            able += p["_born"] < cutoff or taxed
        return able * sales_tax_refund(L["37"], data)

    def child_credit(self, fd, agi, data):
        r, status = data["child_credit"], fd["status"]
        kids = [d["_born"].year for d in fd["deps"] if self.child(d, data)]
        young = sum(y > r["young_born_after"] for y in kids)
        each = by_status(r["young"], status)
        CN = {"1": agi, "2": young, "3": up_to(each, agi, 0)}
        CN["4"] = CN["2"] * CN["3"]
        CN.update({"5": young, "6": up_to(by_status(r["affordability"]["young"], status), agi, 0), "8": len(kids) - young, "9": up_to(by_status(r["affordability"]["older"], status), agi, 0)})
        CN["7"], CN["10"] = CN["5"] * CN["6"], CN["8"] * CN["9"]
        CN["11"] = CN["4"] + CN["7"] + CN["10"]
        if not CN["4"]:                     # Section B is skipped
            CN.update({"2": 0, "3": 0})
        if not young:
            CN["6"] = 0
        if len(kids) == young:
            CN["9"] = 0
        return CN if CN["11"] else {}

    def child(self, d, data):
        """Is the Child Tax Credit box checked?"""
        return d["qualifying_child"] and d["lived_with_you_over_half_year"] and d["_born"].year > data["child_credit"]["born_after"]

    def young_worker(self, ret, fd, q, data):
        """Form DR 0104TN. The federal credit leaves out workers under 25 with no children, and Colorado doesn't."""
        F, people, e, r, year = fd["f1040"], fd["people"], fd["data"]["eitc"], data["young_worker"], data["year"]
        ages = {who: age_at_end(p["_born"], year) for who, p in people.items()}
        limit = by_status(e["limits"], fd["status"])[0]
        if (F["27a"] or not all(p["_born"] > date.fromisoformat(r["born_after"]) for p in people.values()) or max(ages.values()) < r["least_age"] or fd["investment"] + F["2a"] >= e["investment_income_limit"] or fd["earned"] < 1
                or max(F["11a"], fd["earned"]) >= limit or not ret["main_home_in_us_over_half_year"] or fd["status"] != "mfj" and (fd["claimed"] or ret["eitc"]["qualifying_child_of_another"]) or engine.eic_children(ret, fd["deps"], people, year) or ret.get("married_but_lived_apart")):
            return {}
        why = ("Colorado has an earned income credit for workers under 25 with no children. For each person use not_student, student (at least half time in 5 months of the year), homeless, foster_youth (in foster care at 14 or later) or none, like {\"taxpayer\": \"not_student\"}.")
        answers = self.people_in(q, "under_25", people, why)
        if any(answers.get(who) not in YOUNG for who, age in ages.items() if age >= r["least_age"]):
            raise InputError(f"{KEY}.under_25 is missing. {why}")
        least = {"not_student": r["not_student_age"], "student": r["student_age"], "homeless": r["least_age"], "foster_youth": r["least_age"]}
        how = [x for who, x in answers.items() if x in least and ages[who] >= least[x]]
        if not how:
            return {}
        TN = {"1": F["1z"], "6": F["1z"], "8": F["1z"], "how": how}
        if fd["se"]:
            TN["9a"] = TN["9c"] = sum(x["3"] for x in fd["se"].values())
            TN["9d"] = sum(x["13"] for x in fd["se"].values())
            TN["9e"] = TN["9c"] - TN["9d"]
        TN["10b"] = TN["10c"] = sum(c["31"] for c in fd["sc"] if c["owner"] not in fd["se"])
        TN["12"] = TN["8"] + TN.get("9e", 0) + TN["10c"]
        TN["13"], TN["14"] = engine.eic_table(TN["12"], 0, fd["status"], fd["data"]), F["11a"]
        TN["17"] = TN["13"]
        if TN["14"] != TN["12"] and TN["14"] >= by_status(e["phaseout_starts"], fd["status"])[0]:
            TN["16"] = engine.eic_table(TN["14"], 0, fd["status"], fd["data"])
            TN["17"] = min(TN["13"], TN["16"])
        TN["18"] = percent(TN["17"], data["earned_income_percent"])
        return TN if TN["18"] else {}

    def child_care(self, fd, agi, data):
        """Form DR 0347: half the federal credit, or a smaller one for people with too little federal tax to get it."""
        x, r, tax_before = fd["care"], data["child_care"], fd["f1040"]["18"]
        if not x or not x["people"] or agi > r["income"]:
            return {}
        lines, people = x["lines"], x["people"]
        CC = {"2f": lines["4"], "2g": lines["5"] if fd["status"] == "mfj" else 0, "4": agi, "5": lines.get("9a", 0), "6": tax_before}
        if lines.get("11"):
            CC.update({"8": lines["11"], "9": percent(lines["11"], r["percent"])})
        elif not tax_before and agi <= r["low_income"]:
            people = [p for p in people if p["who"] != "spouse" and not p["over_12"]]
            if not people:
                return {}
            if x.get("deemed") or "12" in lines:
                raise Unsupported("Colorado's low-income child care credit doesn't say how to count benefits from an employer, or a spouse who was a student or disabled. Ask the Colorado Department of Revenue.")
        else:
            return {}
        cost = sum(p["expenses"] for p in people)
        CC["2e"], CC["3"] = cost, max(0, min([cost, CC["2f"]] + [CC["2g"]] * (fd["status"] == "mfj")))
        if "8" not in CC:
            CC["11"] = percent(CC["3"], r["low_income_percent"])
            CC["12"] = min(CC["11"], r["one"] if len(people) == 1 else r["two_or_more"])
        if not CC.get("9") and not CC.get("12"):
            return {}
        CC["people"], CC["providers"] = people, []
        if len(x["providers"]) > r["most_providers"]:
            raise Unsupported(f"They used more than two child care providers. {ELECTRONIC}")
        for i, p in enumerate(x["providers"], 1):
            if flag(p, "tax_exempt", f"care provider #{i}"):
                raise Unsupported(f"{p['name']} is a nonprofit. {ELECTRONIC}")
            at = re.fullmatch(r"(.+?),\s*([^,]+),\s*([A-Z]{2})\s+(\d{5}(?:-\d{4})?)", p["address"].strip())
            if not at:
                raise InputError(f"care provider #{i}: Colorado needs the whole address, written like \"5 Sample Road, Denver, CO 80203\".")
            CC["providers"].append({"name": p["name"], "paid": p["paid"], **dict(zip(("street", "city", "state", "zip"), at.groups()))})
        return CC

    def care_workers(self, fd, q, agi, data):
        """Form DR 1217."""
        r = data["care_worker"]
        if agi > by_status(r["income"], fd["status"]):
            return {}
        why = ("Did anyone work 720 hours or more in the year as a child care worker, or as a direct care worker who isn't a certified nurse aide? Use {\"taxpayer\": \"direct_care\"}, or for child care the six digits of the state's CCW number, like {\"spouse\": \"123456\"}.")
        W = {}
        for who, x in self.people_in(q, "care_workers", fd["people"], why).items():
            x = str(x).upper().replace("CCW_", "").lower()
            if x != "direct_care" and not re.fullmatch(r"\d{6}", x):
                raise InputError(f"{KEY}.care_workers: {why}")
            at = 3 if who == "spouse" else 0
            W.update({str(at + (2 if x == "direct_care" else 1)): r["credit"], str(at + 3): r["credit"]})
            if x != "direct_care":
                W[f"{at + 1}_id"] = x
        if W:
            W["7"] = W.get("3", 0) + W.get("6", 0)
        return W

    def educators(self, fd, q, agi, data):
        """Form DR 1703."""
        r = data["educator"]
        if agi > by_status(r["income"], fd["status"]):
            return {}
        why = "Did anyone hold a Colorado Early Childhood Professional credential, and work six months or more for a licensed, rated program? Use the highest level, like {\"taxpayer\": 3}."
        E = {}
        for who, level in self.people_in(q, "educator_credentials", fd["people"], why).items():
            if isinstance(level, bool) or level not in range(1, len(LEVELS) + 1):
                raise InputError(f"{KEY}.educator_credentials is a level from 1 to 6. {why}")
            E.update({"4" if who == "spouse" else "2": r["credit"][level - 1], f"{'sp_' * (who == 'spouse')}level{level}": True})
        if E:
            E["5"] = E.get("2", 0) + E.get("4", 0)
        return E

    def business_property(self, fd, q, data):
        if not fd["sc"]:
            return 0
        x = q.get("business_property_tax")
        if not isinstance(x, dict):
            raise InputError(f"{KEY}.business_property_tax is missing. Did they pay property tax on business equipment in the year? Use {{\"tax\": 200, \"actual_value\": 9000}} from the assessor's statement, or {{}} if not.")
        if not x:
            return 0
        paid, value = (money(x.get(k), f"{KEY}.business_property_tax.{k}") for k in ("tax", "actual_value"))
        if paid and not value:
            raise InputError(f"{KEY}.business_property_tax.actual_value is missing. It's on the assessor's statement.")
        return business_property_credit(paid, value, data)

    def disability(self, fd, q, agi, data):
        """Which benefits they had for the disability assistance credit."""
        if agi > by_status(data["disability"], fd["status"])[-1][0]:
            return []
        x = q.get("disability_benefits")
        if not isinstance(x, list) or set(x) - set(DISABILITY):
            raise InputError(f"{KEY}.disability_benefits is missing. If anyone was totally disabled all year, and got full benefits all year because of it, list where from: social_security (or SSI), human_services, other_plan. Use [] if not.")
        return x

    def long_term_care(self, q, taxable, joint, data):
        r = data["long_term_care"]
        if taxable > (r["two_policies_income"] if joint else r["income"]):
            return 0
        rows = q.get("long_term_care_policies")
        if not isinstance(rows, list):
            raise InputError(f"{KEY}.long_term_care_policies is missing. Did they pay for long-term care insurance? [{{\"premium\": 900, \"covers_both\": false}}], one for each policy. Use [] if none.")
        if len(rows) > 2:
            raise Unsupported("Colorado's long-term care insurance credit is for two policies at most.")
        most = r["two_policies_income"] if joint and (len(rows) == 2 or any(flag(x, "covers_both", f"{KEY}.long_term_care_policies") for x in rows)) else r["income"]
        credit = sum(min(r["each"], dollars(money(x.get("premium"), f"{KEY}.long_term_care_policies") * r["percent"] / 100)) for x in rows)
        if credit and taxable == most:
            raise Unsupported(f"With taxable income of exactly ${most:,}, Colorado's booklet and its law disagree on the long-term care insurance credit. Ask the Colorado Department of Revenue.")
        return credit if taxable < most else 0

    # ------------------------------------------------ the forms

    def forms(self, ret, fd, st, private, folder):
        L, AD, CR, CC, people, a = st["L"], st["AD"], st["CR"], st["CC"], fd["people"], ret["address"]
        you, sp, number = people["taxpayer"], people.get("spouse"), ssn(private.get("taxpayer_ssn"))
        head = {"last": surname(you), "first": you["first"], "mi": you.get("middle_initial"), "ssn": number}
        top = {"name": full_name(you), "ssn": number}
        spouse = {"sp_last": surname(sp), "sp_first": sp["first"], "sp_mi": sp.get("middle_initial"), "sp_ssn": ssn(private.get("spouse_ssn"))} if sp else {}
        home = {"street": f"{a['street']}, Apt {a['apt']}" if a.get("apt") else a["street"], "city": a["city"], "state": a["state"], "zip": a["zip"]}

        def lines(form, x):
            return {k: x[k] for k in LABELS[form] if x.get(k) or k in ALWAYS.get(form, ()) and k in x}

        def form(name, key, values):
            first, last = PAGES[key]
            return name, self.fill(folder, st, key, values)[first:last]

        v = {**lines("Form DR 0104", L), **head, **spouse, **home, "full_year": True, "dob": you["_born"].strftime("%m/%d/%Y"), "designee_no": True, "explain": "Interest on other states' bonds" if L["9"] else ""}
        if sp:
            v["sp_dob"] = sp["_born"].strftime("%m/%d/%Y")
        phone = "".join(c for c in str(you.get("phone") or "") if c.isdigit())[-10:]
        v["phone"] = f"{phone[:3]}-{phone[3:6]}-{phone[6:]}" if len(phone) == 10 else ""
        rows = [(d, anyone_ssn(f"dependent {i}", private), self.child(d, st["data"])) for i, d in enumerate(fd["deps"], 1)]
        rows += [(c, child_ssn(c, ret, fd, private), False) for c in fd["eic"]["children"] if not any(c is d for d in fd["deps"])]          # children who only count for the earned income credit are listed too
        if len(rows) > ROOMS:
            raise Unsupported(f"More than five children and dependents. {ELECTRONIC}")
        for i, (d, n, credit) in enumerate(rows, 1):
            v.update({f"d{i}_last": surname(d), f"d{i}_first": d["first"], f"d{i}_ssn": ssn(n), f"d{i}_year": str(d["_born"].year), f"d{i}_credit": credit})
        if st["refund"]:
            v.update({k: x for k, x in self.bank_values(private).items() if k != "deposit"})
        out = [form("Form DR 0104", "dr-0104", v)]
        if AD["22"]:
            v = {**lines("Schedule DR 0104AD", AD), **top, "gifts": AD["gifts"] if AD["12"] else None}
            for line, at in (("10", "college"), ("11", "able")):
                if line in AD["saved"]:
                    owner, given = AD["saved"][line]
                    mine = owner in people
                    v.update({f"{at}_name": full_name(people[owner]) if mine else owner, f"{at}_total": given, f"{at}_ssn": ssn(private.get(f"{owner}_ssn")) if mine else ""})
            out.append(form("Schedule DR 0104AD", "dr-0104ad", v))
        if CR["26"] or CR["65"]:
            out.append(form("Schedule DR 0104CR", "dr-0104cr", {**lines("Schedule DR 0104CR", CR), **head, **dict.fromkeys(st["proof"], True)}))
        if st["CN"]:
            out.append(form("Form DR 0104CN", "dr-0104cn", {**lines("Form DR 0104CN", st["CN"]), **head}))
        if CC:
            v = {**lines("Form DR 0347", CC), **top, "year": str(ret["tax_year"])}
            for i, (p, asked) in enumerate(zip(CC["providers"], fd["care"]["providers"]), 1):
                v.update({**{f"p{i}_{k}": x for k, x in p.items()}, f"p{i}_id": provider_id(asked, i - 1, private)})
            for i, p in enumerate(CC["people"], 1):
                v.update({f"q{i}_first": p["first"], f"q{i}_last": p["last"], f"q{i}_year": str(p["_born"].year), f"q{i}_ssn": ssn(anyone_ssn(p["who"], private)), f"q{i}_cost": p["expenses"]})
            out.append(form("Form DR 0347", "dr-0347", v))
        if st["TN"]:
            TN = st["TN"]
            same, again = TN["12"] == TN["14"], "16" in TN
            out.append(form("Form DR 0104TN", "dr-0104tn", {**lines("Form DR 0104TN", TN), **head, "15_yes": same, "15_no": not same, "16_yes": not same and not again, "16_no": again, **dict.fromkeys(TN["how"], True)}))
        if st["W"]:
            out.append(form("Form DR 1217", "dr-1217", {**st["W"], **top}))
        if st["E"]:
            out.append(form("Form DR 1703", "dr-1703", {**st["E"], **head, **(spouse if "4" in st["E"] else {}), **home, "attest": True}))
        if st["federal_copy"]:
            out.append((FEDERAL_COPY, None))
        return out

    def filing(self, ret, fd, st, private):
        L, AD, CR, CC, data, year = st["L"], st["AD"], st["CR"], st["CC"], st["data"], ret["tax_year"]
        write = [("Fill in the driver license or state ID boxes", "on Form DR 0104, page 1: the state, the last 4 characters of the number and the date it was issued" + (", for each spouse." if "spouse" in fd["people"] else "."))]
        attach = []
        if any(owner not in fd["people"] for owner, _ in AD["saved"].values()):
            write.append("Write the account owner's Social Security number on Schedule DR 0104AD, line 10 or 11.")
        if CC and any(not provider_id(p, i, private) for i, p in enumerate(fd["care"]["providers"])):
            write.append("Write each care provider's tax number on Form DR 0347, page 1. Form W-10 or the year-end statement has it.")
        if L["24"]:
            attach.append("Add a copy of every W-2 and 1099 that shows Colorado tax withheld.")
        if any(AD.get(k) for k in ("3", "4", "5", "6", "7", "8", "15")):
            attach.append("Add a copy of every SSA-1099, 1099-R, RRB-1099 and RRB-1099-R, because Colorado takes that income off.")
        if AD.get("19"):
            attach.append("Add the 1099-G from the FAMLI Division.")
        if AD["gifts"] > data["charity_receipts_over"] and AD["12"] > data["charity_receipts_over"]:
            attach.append("Add the receipts for the gifts to charity, and a list of any donated goods with what they were worth.")
        if CR["7"]:
            attach.append("Add the assessor's statement for the business property.")
        if CR["21"]:
            attach.append("Add the college's certificate for the Colorado Promise credit.")
        if CR["24"]:
            attach.append("Add proof of the disability benefits. From Social Security, it's a benefits letter less than 90 days old. From anyone else, it's a letter from whoever pays them. A VA letter has to show 50% or more.")
        if CR["65"]:
            attach.append("Add the insurer's year-end statement of long-term care premiums.")
        return {"sign": "Form DR 0104, page 8", "ssn_where": "They go at the top of every page of Form DR 0104 and its schedules, and beside each dependent on page 2.", "bank_where": "on Form DR 0104, page 7" if st["refund"] else "", "write": write, "attach": attach,
                "stack": "Mail every page of each form, even the empty ones.",
                "pay": f"You can pay online at Colorado.gov/RevenueOnline. Or put a check or money order in the envelope, made out to \"Colorado Department of Revenue\", with your Social Security number and \"{year} DR 0104\" on the memo line. Don't staple it, and don't send Form DR 0900.",
                "address": data["mail"]["with_payment" if st["owed"] else "no_payment"],
                "online": "You can file this return online for free instead, at Colorado.gov/RevenueOnline."}
