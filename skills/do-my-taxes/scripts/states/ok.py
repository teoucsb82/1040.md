"""Oklahoma, full-year residents: Form 511 with its schedules, and Forms 511-EIC, 511-CR, 538-S, 538-H, 561 and 591-D."""
from datetime import date
from decimal import Decimal as D

from common import InputError, Unsupported, by_status, day, dollars, flag, money
from names import anyone_ssn, full_name, given, ssn, surname
from pdfkit import lines
from states.base import FEDERAL_COPY, SCHEDULE_A_COPY, State, line_sheets, part_of, percent, under

KEY = "oklahoma"
MAIN, A, B, C, ITEM, CHILD, EARNED = "Form 511", "Schedule 511-A", "Schedule 511-B", "Schedule 511-C", "Schedule 511-D", "Schedule 511-F", "Schedule 511-G"
EIC, CR, SALES, PROPERTY, GAIN, SCHOOL = "Form 511-EIC", "Form 511-CR", "Form 538-S", "Form 538-H", "Form 561", "Form 591-D"
PHONE = "405-521-3160"
KINDS = {"civil_service": "3", "military": "4", "public": "5", "other": "6", "railroad": "7", "none": None}
COMPANY = {"stock": "1", "interest": "2"}
FIREFIGHTER = ("basic", "advanced")
PARENTS = {"biological_parent": "Biological Parent", "adoptive_parent": "Adoptive Parent", "grandparent": "Grandparent", "aunt_or_uncle": "Aunt or Uncle", "legal_guardian": "Legal Guardian", "custodian": "Custodian"}
STATUS = {"single": "Single", "mfj": "Married Joint", "hoh": "HoH", "qss": "Widower"}
STUDENTS = 8        # Forms 591-D in one packet
COLUMNS = {"last year": "2023", "this year": "2024"}        # what the boxes on the 2025 Form 511-EIC are still called

HOUSEHOLD = {"1": "Pay, with the part that isn't taxed", "2": "Interest and dividends", "3": "Dependents' income", "4": "Social Security", "5": "Railroad retirement", "6": "Other pensions and IRAs", "7": "Alimony", "8": "Unemployment",
             "9": "Earned income credit they received", "10": "Income that isn't taxed", "11": "Gains from sales", "12": "Business income before costs", "13": "Other income, and other people's in the home", "14": "Total gross household income"}
EIC_LINES = {"1": "Pay, from Form 1040 line 1z", "3": "Line 1 minus line 2", "5": "Earned income from pay", "6": "Schedule SE, line 3", "8": "Lines 6 and 7", "9": "Schedule SE, line 13", "10": "Line 8 minus line 9", "12": "Business profit or loss not on line 6",
             "13": "Lines 11 and 12", "15": "Total earned income", "16": "Credit for line 15", "17": "Federal adjusted gross income", "19": "Credit for line 17", "20": "The smaller credit"}
LABELS = {
    MAIN: {"1": "Federal adjusted gross income", "2": "Oklahoma subtractions (Schedule 511-A)", "3": "Line 1 minus line 2", "5": "Line 3 minus line 4", "6": "Oklahoma additions (Schedule 511-B)", "7": "Oklahoma adjusted gross income",
           "8": "Oklahoma adjustments (Schedule 511-C)", "9": "Oklahoma income after adjustments", "10": "Standard or itemized deductions", "exemptions": "Line 11 box: number of exemptions", "11": "Exemptions", "12": "Total deductions and exemptions", "13": "Oklahoma taxable income",
           "14a": "Tax from the table", "14": "Oklahoma income tax", "15": "Child care or child tax credit", "17": "Other credits (Form 511-CR)", "18": "Income tax after credits", "19": "Use tax", "20": "Balance", "21": "Oklahoma tax withheld",
           "22": "Estimated tax paid, with last year's credit", "23": "Paid with an extension", "24": "Property tax credit (Form 538-H)", "25": "Sales tax relief (Form 538-S)", "28": "Oklahoma earned income credit", "students": "Line 29 box: number of homeschool students",
           "29": "Homeschool credit (Form 591-D)", "31": "Payments and credits", "33": "Total payments and credits", "34": "Overpayment", "38": "Refund", "39": "Tax due", "42": "Total due"},
    A: {"1": "Interest on US government obligations", "2": "Social Security benefits", "3": "Federal civil service retirement in place of Social Security", "4": "Military retirement", "5": "Oklahoma government or federal civil service retirement",
        "6": "Other retirement income", "7": "Railroad Retirement Board benefits", "12": "Oklahoma capital gain deduction (Form 561)", "13": "Income tax refund", "18": "Total subtractions"},
    B: {"1": "State and municipal bond interest", "10": "Total additions"},
    C: {"1": "Military pay", "3": "Oklahoma 529 contributions", "4": "Foster care", "6": "ABLE account contributions", "7": "Total adjustments"},
    ITEM: {"1": "Federal itemized deductions", "2": "State and local income or sales tax", "3": "Line 1 minus line 2", "4": "Medical and dental expenses", "5": "Gifts to charity", "6": "Line 3 minus lines 4 and 5", "9": "Medical and dental expenses",
           "10": "Gifts to charity", "11": "Oklahoma itemized deductions"},
    CHILD: {"1": "Federal child care credit", "2": "Line 1 times 20%", "3": "Federal child tax credit", "4": "Line 3 times 5%", "5": "The larger of lines 2 and 4", "6": "Oklahoma income as a percentage of federal income", "7": "Oklahoma child care or child tax credit"},
    EARNED: {"1": "Federal earned income credit under the 2020 rules", "2": "Line 1 times 5%", "3": "Oklahoma income as a percentage of federal income", "4": "Oklahoma earned income credit"},
    EIC: {f"{k} {when}": f"{label}, {when}" for when in COLUMNS for k, label in EIC_LINES.items() if when == "this year" or k not in ("12", "13")},      # last year's business income is all on line 6
    CR: {"11B": "Adoption expenses", "12B": "Volunteer firefighter", "15B": "Gift for biomedical research", "18B": "Gift for cancer research", "28": "Lines 1a through 27", "30": "Total"},
    SALES: {**HOUSEHOLD, "people": "Exemptions", "15": "Sales tax relief"},
    PROPERTY: {**HOUSEHOLD, "15": "Property tax paid on the home", "16": "Line 14 times 1%", "17": "Credit", "18": "Credit on Form 511"},
    GAIN: {"6": "Qualifying gains and losses", "7": "Loss carried over from last year", "8": "Line 6 minus line 7", "A": "Net short-term gain or loss", "D": "Net short-term loss", "E": "Net long-term gain or loss", "H": "Net long-term gain", "9": "Net capital gain in federal income", "10": "Oklahoma capital gain deduction"},
    SCHOOL: {f"{k} {i}": f"{label}, student {i}" for i in range(1, STUDENTS + 1) for k, label in (("3", "What they spent"), ("5", "Credit"))},
}
ALWAYS = {MAIN: ("1", "7", "13", "14", "18", "20", "33"), SALES: ("14",), PROPERTY: ("14",)}


def money_boxes(prefix, rows):
    return {k: f"{prefix} {k}" for k in rows}


def dependents(n):
    p = "511 Dependents"
    return {f"kid_first{n}": f"{p} First Name {n}", f"kid_last{n}": f"{p} Last Name {n}", f"kid_ssn{n}": f"{p} SSN {n}", f"kid_dob{n}": f"{p} Date of Birth {n}", f"kid_kin{n}": f"{p} Relationship {n}"}


def eic_boxes():
    """The last three lines and the questions are in Part II. The questions' names have the old years too."""
    out = {f"{k} {when}": f"Part {'I' if int(k) < 14 else 'II'} Tax Year {year} Line {k}" for when, year in COLUMNS.items() for k in EIC_LINES}
    for when, year in COLUMNS.items():
        for k, text in (("limit", "Line 15 No qualifying children or qualifying children"), ("same", "Line 18 Are the amounts on lines 15 and 17 the same"), ("low", "Line 19 If you have qualifyiing children")):
            out.update({f"{k} yes {when}": f"Part II {text}? {year}/Yes", f"{k} no {when}": f"Part II {text}? {year}/No"})
    return {**out, "name": "Name Shown on Form 511 or Form 511-NR", "ssn": "Social Security Number"}


MAPS = {
    "511": {
        "ssn": ("511 SSN1", "511a SSN1"), "sp_ssn": "511 sSSN1", "first": "511 Your First Name", "mi": "511 Your Middle Initial", "last": "511 Your Last Name", "sp_first": "511 sFirst Name", "sp_mi": "511 sMiddle Initial", "sp_last": "511 sLast Name",
        "street": "511 Address", "city": "511 City", "state": "511 State", "zip": "511 ZIP", "county": "511 County", **{k: f"Filing Status/{x}" for k, x in STATUS.items()}, "absent spouse": "Status 3a", "spouse died": "Status 5a",
        **{f"count {i}": f"Exemptions {i}" for i in range(1, 11)}, "65": "511 65 Yourself?/Yes", "sp_65": "511 65 Spouse?/Yes", "more kids": "Dependents, if more than four, check here/Yes", **{k: x for n in (1, 2, 3, 4) for k, x in dependents(n).items()},
        **money_boxes("511 Part 1", ("1", "2", "3", "5", "6", "7")), **money_boxes("511 Part 2", ("8", "9", "10", "11", "12", "13", "14a", "14", "15", "17", "18", "19")), "exemptions": "511 Part 2 11 A", "credit code": "511 Part 2 18 Line #", "no use tax": "Part 3 20 ck/Yes",
        **money_boxes("511 Part 3", ("20", "21", "22", "23", "24", "25", "28", "29", "31", "33")), "students": "511 Part 3 29 Number of Eligible Students", **money_boxes("511 Part 4", ("34", "38")), "39": "511 Part 5 39", "42": "511 Part 5 42",
        "inside us": "511 Outside US?/No", "checking": "511 Refund/Checking", "savings": "511 Refund/Savings", "routing": "511 RN 1", "account": "511 AN 1", "job": "511 Taxpayer Occupation", "phone": "T511 Taxpayer Phone", "sp_job": "511 Spouse Occupation",
        "sp_phone": "511 Spouse Phone", **{f"A{k}": f"511A {k}" for k in LABELS[A]}, "B1": "511B 1", "B10": "511B 10", **{f"C{k}": f"511C {k}" for k in LABELS[C]}, "C6 kind": "511C 6 Other", **{f"D{k}": f"511D {k}" for k in LABELS[ITEM]},
        "limited": "511D 7/Yes", "not limited": "511D 7/No", **{f"F{k}": f"511F {k}" for k in ("1", "2", "3", "4", "5", "6", "7")}, "F6a": "511F 6a", "F6b": "511F 6b", **{f"G{k}": f"511G {k}" for k in ("1", "2", "3", "4")}, "G3a": "511G 3a", "G3b": "511G 3b"},
    "511-eic": eic_boxes(),
    "511-cr": {"name": "Name", "ssn": ("SSN", "FEIN or SSN 2"), **{f"{n}{c}": f"{c} {n}" for n in ("11", "12", "15", "18", "28") for c in "BC"}, "30": "C 30c"},
    "538-s": {"ssn": ("538-S SSN1", "538-S Your Social Security Number"), "sp_ssn": "538-S sSSN1", "first": "538-S Taxpayer First Name", "mi": "538-S Taxpayer Middle Initial", "last": "538-S Taxpayer Last Name", "sp_first": "538-S Spouse First Name",
              "sp_mi": "538-S Spouse Middle Initial", "sp_last": "538-S Spouse Last Name", "street": "538-S Mailing Address", "city": "538-S City", "state": "538-S State", "zip": "538-S ZIP", "disability": "538-S Physical Disability/Yes", "old": "538-S 65 or Over/Yes",
              "resident": "538-S Oklahoma Resident/Yes", **{f"{k}{i}": f"538-S Part 2 {n}{c}" for i, c in enumerate("abcd", 1) for k, n in (("kid", "1"), ("age", "2"), ("kid_kin", "4"), ("kid_income", "5"))}, **{f"kid_ssn{i}": f"538-S Part 2 3{c}-1" for i, c in enumerate("abcd", 1)},
              "you": "538-S Exemptions A", "spouse": "538-S Exemptions B", "kids": "538-S Exemptions C1", "all": "538-S Exemptions D1", **money_boxes("538-S Part 3", [str(i) for i in range(1, 14)]), "14": "538-S Part 3 14-1", "10 what": "538-S Part 3 10a",
              "13 what": "538-S Part 3 13a", "people": "538-S Part 4 15-1", "15": "538-S Part 4 15-3", "job": "538-S Taxpayer Occupation"},
    "538-h": {"ssn": ("SSN1", "Your Social Security Number"), "sp_ssn": "sSSN1", "first": "Taxpayer first name", "last": "Taxpayer last name", "sp_first": "Spouse's first name", "sp_last": "Spouse's last name", "street": "Present Home Address", "city": "City", "state": "State",
              "zip": "ZIP", "area": "Area Code", "phone": "Number", "resident": "Part 1 A/Yes", "old": "Part 1 B/Yes", "not old": "Part 1 B/No", "disabled": "Part 1 C/Yes", "not disabled": "Part 1 C/No", **money_boxes("Part 2", [str(i) for i in range(1, 14)]), "14": "Part 2 14a",
              "10 what": "Part 2 10a", "13 what": "Part 2 13a", "names": "Name(s) Shown of Form 538-S", "15": "Part 3 15", "16 of": "Part 3 16a", "16": "Part 3 16", "17": "Part 3 17", "18": "Part 3 18"},
    "561": {"name": "Names", "ssn_a": "SSN1", "ssn_b": "SSN2", "ssn_c": "SSN3", **{f"{k}{i}": f"{box}{'-' if box[1].isupper() else ''}{i}" for i in (1, 2, 3) for k, box in (("what", "1A1"), ("kind", "1A3"), ("bought", "1b"), ("sold", "1c"), ("price", "1d"), ("cost", "1e"), ("gain", "1f"))},
            **{k: k for k in LABELS[GAIN]}, "9": ("9", "I")},
    "591-d": {"first": " Taxpayers First Name", "mi": " Taxpayers Middle Initial", "last": " Taxpayers Last Name", "ssn": " Taxpayers SSN or ITIN", "street": " Taxpayers Mailing Address or PO Box", "city": " Taxpayers City", "state": " Taxpayers State", "zip": " Taxpayers ZIP",
              **{k: f"Part 1 Taxpayer Type/{x}" for k, x in PARENTS.items()}, "kid_first": " Eligible Student First Name", "kid_mi": " Eligible Student Middle Initial", "kid_last": " Eligible Student Last Name", "kid_ssn": " Eligible Student SSN", "kid_dob": " Eligible Student Date of Birth",
              "public yes": "Part 2 Eligible Student Enrolled/Yes", "dependent yes": "Part 2 Eligible Student Dependent/Yes", "dependent no": "Part 2 Eligible Student Dependent/No",
              **{f"{k}{i}": f" {box} {i}" for i in range(1, 11) for k, box in (("kind", "Qualified Expenses A"), ("vendor", "Vendor B"), ("what", "Description C"), ("date", "Date of Purchase D"), ("dollars", "Amount Dollars E"), ("cents", "Amount Cents E"))},
              "1": "Part 4 Credit Computation Dollars 1", "1c": "Part 4 Credit Computation Cent 1", "2": "Part 4 Credit Computation Dollars 2", "2c": "Part 4 Credit Computation Cents 2", "3": "Part 4 Credit Computation Dollars 3", "3c": "Part 4 Credit Computation Cents 3",
              "5": "Part 4 Credit Computation Dollars 5", "5c": "Part 4 Credit Computation Cents 5"},
}


def income_tax(taxable, status, data):
    """Line 14a. The printed table taxes the middle of each $50 row. From $100,000 the packet adds a percentage to a rounded amount."""
    t = data["tax"]
    r = by_status(t, status)
    if taxable >= t["table_below"]:
        return dollars(r["at_top"] + D(taxable - t["table_below"]) * D(str(t["top_percent"])) / 100)
    middle, tax = D(max(0, taxable) // t["row"] * t["row"]) + D(t["row"]) / 2, D(0)
    for (start, rate), (end, _) in zip(r["steps"], [*r["steps"][1:], [D("Infinity"), 0]]):
        if middle > start:
            tax += (min(middle, end) - start) * D(str(rate)) / 100
    return dollars(tax)


def credit_2020(amount, children, status, e):
    """The 2020 federal table that Form 511-EIC prints: $50 rows, each worked out at its middle."""
    limit, start = by_status(e["limits"], status)[children], by_status(e["phaseout_starts"], status)[children]
    if amount <= 0 or amount >= limit:
        return 0
    rate, full = D(str(e["rate"][children])) / 100, e["earned_income_amount"][children]
    low = amount // 50 * 50
    high = min(low + 50, limit)
    middle = D(low + high) / 2
    if low >= start:
        return max(0, dollars(rate * full - D(str(e["phaseout_rate"][children])) / 100 * (middle - start)))
    return e["maximum"][children] if high > full else dollars(rate * middle)


def share(ours, federal):
    """Oklahoma income over federal income, as a percentage with two decimals. The rules (OAC 710:50-15-71 and 50-15-90) say what to do below zero."""
    if ours >= federal:
        return D(100)
    if ours <= 0:
        return D(0)
    return (D(ours) * 100 / D(federal)).quantize(D("0.01"))


class Oklahoma(State):
    CODE, NAME, KEY, AGENCY = "OK", "Oklahoma", KEY, "Oklahoma Tax Commission"
    MAPS = MAPS
    WANTS_EMPLOYER_IDS = False
    OPTIONAL = ("extension_payment", "federal_extension")

    # ------------------------------------------------ top of page 1

    def exemptions(self, ret, fd, q, data, notes):
        """{box: number}. Boxes 1 to 4 are the taxpayer's, 5 to 8 the spouse's, 9 the dependents and 10 the total."""
        status, limits, X = fd["status"], data["special_exemption_agi"], {}
        older = self.older(fd)
        for who, p in fd["people"].items():
            at = 1 if who == "taxpayer" else 5
            X[at] = int(not p["can_be_claimed_as_dependent"])
            X[at + 1] = int(who in older and fd["f1040"]["11a"] <= limits.get(status, D("-Infinity")))
            X[at + 2] = int(bool(p.get("blind")))
            X[at + 3] = X[at] + X[at + 1] + X[at + 2]
        if older and status not in limits:
            notes.append(f"Oklahoma: people 65 or older with a low income get one more exemption. The packet and the law give an income limit for every filing status but a qualifying surviving spouse, so this return leaves it out. Ask the state at {PHONE}.")
        if status == "hoh" and ret.get("married_but_lived_apart"):
            x = q.get("absent_spouse")
            if x is None or x is True or x is not False and not (isinstance(x, dict) and x.get("name")):
                raise InputError(f"{KEY}.absent_spouse is missing. They're still married. If the spouse had no income, isn't filing a return and can't be anyone's dependent, Oklahoma gives an exemption for them: {{\"name\": \"...\"}}. Otherwise use false.")
            if x:
                X[5] = X[8] = 1
        X[9] = len(fd["deps"])
        X[10] = X[4] + X.get(8, 0) + X[9]
        return X

    def older(self, fd):
        return [who for who, p in fd["people"].items() if p["_born"] < date.fromisoformat(fd["data"]["born_before_for_65"])]

    # ------------------------------------------------ Schedules 511-A, B and C

    def retirement(self, ret, F, people, data):
        """Lines 3 to 7. Lines 5 and 6 share one limit for each person."""
        out, public, other = dict.fromkeys("34567", 0), dict.fromkeys(people, 0), dict.fromkeys(people, 0)
        for x, name, taxed in self.taxed_retirement(ret, F):
            kind = x.get("oklahoma_kind")
            if kind not in KINDS:
                raise InputError(f"{name}: oklahoma_kind must be one of {', '.join(KINDS)}. references/states/ok.md says which.")
            who = x.get("owner") or "taxpayer"
            if kind == "civil_service":
                free = dollars(part_of(x, "oklahoma_part", name, taxed, "It's the part that was paid in place of Social Security: all of a CSRS pension, or the CSRS part or annuity supplement of a FERS pension."))
                out["3"] += free
                public[who] += taxed - free
            elif kind in ("military", "railroad"):
                out[KINDS[kind]] += taxed
            elif kind == "public" and str(x.get("code")) != "1":
                public[who] += taxed
            elif kind != "none":
                other[who] += taxed
        most = data["retirement_exclusion"]
        for who in people:
            first = min(most, public[who])
            out["5"] += first
            out["6"] += min(most - first, other[who])
        return out

    def benefits(self, ret, F):
        """(Social Security, railroad retirement) out of what the federal return taxes. Neither is taxed, but they go on different lines."""
        if not F["6b"]:
            return 0, 0
        got = {True: D(0), False: D(0)}
        for i, x in enumerate(ret["ssa_1099"], 1):
            got[flag(x, "oklahoma_railroad", f"ssa_1099 #{i}")] += money(x["box5"])
        railroad = dollars(F["6b"] * got[True] / (got[True] + got[False]))
        return F["6b"] - railroad, railroad

    def capital_gain(self, ret, fd, q, data):
        """Form 561 for stock in Oklahoma companies. Land and business property stop the federal return, so they never get here."""
        import engine           # engine imports the states
        year, rule, rows = data["year"], data["capital_gain"], []
        for i, s in enumerate(ret["sales"], 1):
            if s["term"] != "long":
                continue
            name, x = f"sales #{i}", s.get("oklahoma_company")
            if x is None or x is True or x is not False and not (isinstance(x, dict) and x.get("kind") in COMPANY):
                raise InputError(f"{name}: oklahoma_company is missing. Is it stock or an ownership interest in a company with its headquarters in Oklahoma for the three years before the sale, that they owned for at least {rule['years']} years? "
                                 "Answer {\"kind\": \"stock\" or \"interest\", \"bought\": date, \"sold\": date}, or false.")
            if not x:
                continue
            bought, sold = day(x.get("bought"), f"{name}: oklahoma_company.bought"), day(x.get("sold"), f"{name}: oklahoma_company.sold")
            if sold.year != year:
                raise InputError(f"{name}: oklahoma_company.sold isn't in {year}.")
            if (sold.year - bought.year, (sold.month, sold.day)) < (rule["years"], (bought.month, bought.day)):
                raise InputError(f"{name}: they owned it for less than {rule['years']} years, so oklahoma_company is false.")
            _, row, proceeds, cost = engine.sale_row(s, i, year)
            gain = row["h"] if row else proceeds - cost
            rows.append({"what": s.get("description") or s["broker"], "kind": COMPANY[x["kind"]], "bought": bought, "sold": sold, "price": proceeds, "cost": proceeds - gain, "gain": gain})
        if not rows:
            return {}, rows
        if len(rows) > rule["rows"]:
            raise Unsupported(f"Form 561 has room for {rule['rows']} sales of Oklahoma companies, and this skill doesn't add pages yet.")
        sd, G = fd["sd"], {"6": sum(r["gain"] for r in rows)}
        G["7"] = 0
        if sd["6"] or sd["14"]:
            G["7"] = self.amount(q, "company_loss_carryover", "It's the part of last year's stock losses that came from Oklahoma companies like these.")
            if G["7"] > sd["6"] + sd["14"]:
                raise InputError(f"{KEY}.company_loss_carryover is more than all the losses carried over.")
        G["8"] = max(0, G["6"] - G["7"])
        G["A"], G["E"] = sd["7"], sd["15"]
        G["D"], G["H"] = min(0, G["A"]), max(0, G["E"])
        G["9"] = max(0, G["H"] + G["D"])
        G["10"] = min(G["8"], G["9"])
        return G, rows

    def subtractions(self, ret, fd, q, data, gain):
        F, S = fd["f1040"], dict.fromkeys(LABELS[A], 0)
        S["1"] = self.government_interest(fd, q)
        S["2"], railroad = self.benefits(ret, F)
        S.update(self.retirement(ret, F, fd["people"], data))
        S["7"] += railroad
        S["12"], S["13"] = gain.get("10", 0), (fd["s1"] or {}).get("1", 0)
        S["18"] = sum(S.values())
        return S

    def adjustments(self, fd, q, data, notes):
        S, status = dict.fromkeys(LABELS[C], 0), fd["status"]
        pay = self.by_person(q, "military_pay", fd["people"], "It's active duty, Reserve and National Guard pay in box 1 of the W-2.")
        for who, x in pay.items():
            if x > dollars(self.wages(fd, who)):
                raise InputError(f"{KEY}.military_pay for {who} is more than their pay.")
        S["1"], limit = sum(pay.values()), by_status(data["savings_limit"], status)
        for line, key, what in (("3", "college_savings", "an Oklahoma 529 plan or OklahomaDream 529"), ("6", "able_savings", "an Oklahoma ABLE (STABLE) account")):
            put = self.amount(q, key, f"It's what they put in {what} for this year, plus amounts from the last {data['savings_carry_years']} years they couldn't deduct yet, less rollovers out and withdrawals that weren't allowed.")
            S[line] = min(put, limit)
            if put > limit:
                notes.append(f"Oklahoma: they put ${put - limit:,} more in {what} than one year allows. It can come off in the next {data['savings_carry_years']} years, so keep a record.")
        x, rule = q.get("foster_care"), data["foster_care"]
        if x is not False:
            if not isinstance(x, dict) or isinstance(x.get("months"), bool) or not isinstance(x.get("months"), int) or not 1 <= x["months"] <= 12 or x.get("spent") is None:
                raise InputError(f"{KEY}.foster_care is missing. If they had a contract with a child-placing agency and gave foster care for at least {rule['months']} months in a row, use {{\"spent\": dollars, \"months\": months of care this year, 1 to 12}}. Otherwise use false.")
            S["4"] = dollars(min(money(x["spent"], f"{KEY}.foster_care.spent"), D(rule["most"]) * min(x["months"], rule["months"]) / rule["months"]))
        S["7"] = sum(S.values())
        return S

    # ------------------------------------------------ deductions

    def itemized(self, sa, data):
        """Schedule 511-D. When the federal limit on state and local tax cuts line 5, nothing says which tax was cut. It only matters if the answer changes."""
        def work(tax):
            S = {"1": sa["17"], "2": tax, "4": sa.get("4", 0), "5": sa["14"]}
            S["3"] = S["1"] - tax
            S["6"] = S["3"] - S["4"] - S["5"]
            S["11"] = S["3"]
            if S["6"] > data["itemized_limit"]:
                S.update({"9": S["4"], "10": S["5"], "11": data["itemized_limit"] + S["4"] + S["5"]})
            return S
        most, least = work(min(sa["5a"], sa["5e"])), work(min(sa["5a"], max(0, sa["5e"] - sa["5b"] - sa["5c"])))
        if most["11"] != least["11"]:
            raise Unsupported("The federal limit cut their state and local taxes (Schedule A, line 5e). Oklahoma takes the income tax part back out, and its form doesn't say how much of it is left after the cut.")
        return most

    def itemizing_note(self, fd, L, data, notes):
        """Oklahoma follows the federal choice, and the federal return takes the larger deduction. Sometimes the smaller one costs less in the end."""
        sa, status = fd["sa"], fd["status"]
        try:
            other = self.itemized(sa, data)["11"]
        except Unsupported:
            return
        saved = L["14"] - income_tax(max(0, L["9"] - L["11"] - other), status, data)
        lowest = by_status(fd["data"]["brackets"], status)[0][1]
        if saved > 0 and saved > (min(fd["f1040"]["12e"] - sa["17"], fd["f1040"]["15"]) * D(lowest) / 100):
            notes.append(f"Oklahoma: they take the federal standard deduction, so they have to take Oklahoma's smaller one too. If they chose to itemize on both returns, Oklahoma tax would be about ${saved:,} lower and federal tax would go up. This skill can't make that choice yet. "
                         "A tax preparer or other software can compare the two.")

    # ------------------------------------------------ credits

    def child_credit(self, fd, L, data, notes):
        """Schedule 511-F. The federal line for the child tax credit also has the credit for other dependents, and Oklahoma's form only asks for the first."""
        r, F, K = data["child_credit"], fd["f1040"], fd["s8812"] or {}
        if L["1"] > r["agi_limit"]:
            return {}
        whole = F["19"] + F["28"]
        S = {"1": (fd["s3"] or {}).get("2", 0), "3": max(0, whole - K.get("7", 0))}
        S["2"], S["4"] = percent(S["1"], r["care_percent"]), percent(S["3"], r["child_percent"])
        S["5"] = max(S["2"], S["4"])
        rate = share(L["7"], L["1"])
        S["6"], S["7"] = str(rate), percent(S["5"], rate)
        more = percent(max(S["2"], percent(whole, r["child_percent"])), rate) - S["7"]
        if more > 0 and L["14"] > S["7"]:
            notes.append(f"Oklahoma: ${whole - S['3']:,} of the federal credit is for other dependents, not the child tax credit. The form only asks for the child tax credit, so this return leaves that part out. Counting it would make the Oklahoma credit ${more} larger. Ask the state at {PHONE}.")
        return S if S["5"] else {}

    def qualifying(self, ret, fd, e):
        """How many children count for the 2020 credit, or None if they can't get it. The tests are the federal ones, which haven't changed in ways that matter here."""
        import engine           # engine imports the states
        F, status, people = fd["f1040"], fd["status"], fd["people"]
        if max(F["11a"], fd["earned"]) >= by_status(e["limits"], status)[3] or fd["investment"] + F["2a"] > fd["data"]["eitc"]["investment_income_limit"]:
            return None
        if status != "mfj" and ret["eitc"]["qualifying_child_of_another"]:
            return None
        n = min(3, len(engine.eic_children(ret, fd["deps"], people, fd["data"]["year"])))
        if n:
            return n
        first, last = (date.fromisoformat(fd["data"]["eitc"][k]) for k in ("childless_born_after", "childless_born_before"))
        if ret.get("married_but_lived_apart") or not any(first < p["_born"] < last for p in people.values()) or not ret["main_home_in_us_over_half_year"] or status != "mfj" and people["taxpayer"]["can_be_claimed_as_dependent"]:
            return None
        return 0

    def eic_column(self, X, n, status, e, when):
        """One column of Form 511-EIC. X has lines 1, 6, 9, 12 and 17."""
        limit, low = by_status(e["limits"], status)[n], by_status(e["agi_test"], status)[n]
        X.update({"3": X["1"], "5": X["1"], "8": X["6"], "10": X["6"] - X["9"], "13": X["12"]})
        X["15"] = X["5"] + X["10"] + X["13"]
        ask = {"limit": X["15"] < limit}
        X["20"] = X["16"] = 0
        if ask["limit"]:
            X["20"] = X["16"] = credit_2020(X["15"], n, status, e)
            ask["same"] = X["15"] == X["17"]
            if not ask["same"]:
                ask["low"] = X["17"] < low
                if not ask["low"]:
                    X["19"] = credit_2020(X["17"], n, status, e)
                    X["20"] = min(X["16"], X["19"])
        return {f"{k} {when}": x for k, x in X.items()}, {f"{k} {'yes' if x else 'no'} {when}": True for k, x in ask.items()}

    def earned_income(self, ret, fd, q, L, data, notes):
        """({Form 511-EIC line: amount}, {Schedule 511-G line: amount}, boxes to check)"""
        e, F, status = data["earned_income_credit"], fd["f1040"], fd["status"]
        n = self.qualifying(ret, fd, e)
        if n is None or F["11a"] >= by_status(e["limits"], status)[n]:
            return {}, {}, {}
        rate, se = share(L["7"], L["1"]), fd["se"] or {}

        def paid(credit):
            return percent(percent(credit, e["percent"]), rate)
        now = {"1": F["1z"], "6": sum(s["3"] for s in se.values()), "9": sum(s["13"] for s in se.values()), "12": sum(c["31"] for c in fd["sc"] or [] if c["owner"] not in se), "17": F["11a"]}
        if "last_year_income" not in q or q["last_year_income"] is None:
            raise InputError(f"{KEY}.last_year_income is missing. If they earned more last year than this year, Oklahoma's earned income credit can use last year's income. Use {{\"wages\": Form 1040 line 1z, \"self_employment\": Schedule SE line 3, \"half_se_tax\": Schedule SE line 13, \"agi\": Form 1040 line 11}} "
                             "from last year's federal return, or false if they don't have it.")
        V, boxes = self.eic_column(now, n, status, e, "this year")
        best, x = V["20 this year"], q["last_year_income"]
        if x is not False:
            names = ("wages", "self_employment", "half_se_tax", "agi")
            if not isinstance(x, dict) or any(x.get(k) is None for k in names):
                raise InputError(f"{KEY}.last_year_income needs {', '.join(names)}, or false. Use 0 for the ones that don't apply.")
            wages, own, half, agi = (dollars(money(x[k], f"{KEY}.last_year_income.{k}")) for k in names)
            before, more = self.eic_column({"1": wages, "6": own, "9": half, "12": 0, "17": agi}, n, status, e, "last year")
            old = before["20 last year"]
            # The 2020 federal rule only looked back when pay fell, and still counted this year's other income.
            allowed = before["16 last year"] if before["15 last year"] > V["15 this year"] else 0
            if F["11a"] >= by_status(e["agi_test"], status)[n]:
                allowed = min(allowed, credit_2020(F["11a"], n, status, e))
            if old > best and allowed >= old:
                best = old
                V, boxes = {**V, **before}, {**boxes, **more}
            elif paid(old) > paid(best) and fd["investment"] + F["2a"] <= e["investment_income_limit"]:
                notes.append(f"Oklahoma: Form 511-EIC would let them use last year's income and get ${paid(old) - paid(best)} more. The law points to the 2020 federal rules, which only looked back when pay went down, so this return doesn't. Ask the state at {PHONE}.")
        if not best:
            return {}, {}, {}
        if fd["investment"] + F["2a"] > e["investment_income_limit"]:
            notes.append(f"Oklahoma: its earned income credit uses the 2020 federal rules, which stopped at ${e['investment_income_limit']:,} of investment income. They had more, so they don't get it. Form 511-EIC doesn't mention this limit. Ask the state at {PHONE}, because the credit would be ${paid(best)}.")
            return {}, {}, {}
        S = {"1": best, "2": percent(best, e["percent"]), "3": str(rate)}
        S["4"] = percent(S["2"], rate)
        return (V, S, boxes) if S["4"] else ({}, {}, {})

    def other_credits(self, fd, q, data, notes):
        """Form 511-CR."""
        r, status, S = data["credits"], fd["status"], {}
        spent = self.amount(q, "adoption_expenses", "It's what they paid this year for adopting a child, like fees, court costs, lawyers and travel, that nobody paid back.")
        most = by_status(r["adoption"]["most"], status)
        S["11B"] = min(percent(spent, r["adoption"]["percent"]), most)
        if status in ("hoh", "qss") and percent(spent, r["adoption"]["percent"]) > most:
            notes.append(f"Oklahoma: Form 511-CR gives a head of household or surviving spouse up to ${r['adoption']['most']['mfj']:,} for adoption costs. The state's rule (710:50-15-118) only gives that to a joint return, so this one stops at ${most:,}. Ask the state at {PHONE}.")
        fire = self.people_in(q, "volunteer_firefighters", fd["people"], "It's for a volunteer firefighter with this year's training and a signed form from the Firefighter Training Advisory Committee: {\"taxpayer\": \"basic\"} or \"advanced\".")
        if set(fire.values()) - set(FIREFIGHTER):
            raise InputError(f"{KEY}.volunteer_firefighters has to say basic or advanced for each person.")
        S["12B"] = sum(r["firefighter"][x] for x in fire.values())
        for line, key, what in (("15B", "biomedical_donations", "an independent biomedical research institute in Oklahoma"), ("18B", "cancer_donations", "a cancer research institute in Oklahoma")):
            S[line] = min(percent(self.amount(q, key, f"It's what they gave this year to {what}."), r["research"]["percent"]), by_status(r["research"]["most"], status))
        S["28"] = S["30"] = sum(S.values())
        return S if S["30"] else {}

    def homeschool(self, fd, q, data):
        """[one dict for each Form 591-D]"""
        rows, rule, out = q.get("homeschool"), data["homeschool"], []
        if not isinstance(rows, list):
            raise InputError(f"{KEY}.homeschool is missing. It's a list of the children they taught at home, with what they spent. Use [] if none.")
        if len(rows) > STUDENTS:
            raise Unsupported(f"This skill does up to {STUDENTS} homeschool students.")
        for i, x in enumerate(rows, 1):
            name, who = f"{KEY}.homeschool #{i}", x.get("student")
            theirs = isinstance(who, str)
            if theirs:
                n = who.split()[-1]
                if not who.startswith("dependent ") or not n.isdigit() or not 1 <= int(n) <= len(fd["deps"]):
                    raise InputError(f"{name}: student must be like \"dependent 1\", or have a first, last and birth_date.")
                p = fd["deps"][int(n) - 1]
            elif isinstance(who, dict) and who.get("first") and who.get("last"):
                p = {**who, "_born": day(who.get("birth_date"), f"{name}: birth_date")}
            else:
                raise InputError(f"{name}: student must be like \"dependent 1\", or have a first, last and birth_date.")
            if x.get("you_are") not in PARENTS:
                raise InputError(f"{name}: you_are must be one of {', '.join(PARENTS)}.")
            if not flag(x, "public_school_age", name):
                raise InputError(f"{name}: the credit is only for a child who could go to public school in Oklahoma: living there, and 4 or older by September 1. Leave this child out.")
            spent = x.get("expenses")
            if not isinstance(spent, list) or not spent:
                raise InputError(f"{name}: expenses is missing. List each one with type, vendor, what, date and amount.")
            if len(spent) > rule["rows"]:
                raise Unsupported(f"Form 591-D has room for {rule['rows']} expenses, and this skill doesn't add its extra page. {rule['rows']} is enough if they already add up to ${rule['most']:,}.")
            bought = []
            for j, s in enumerate(spent, 1):
                at = f"{name} expense #{j}"
                if isinstance(s.get("type"), bool) or s.get("type") not in (1, 2, 3, 4) or not s.get("vendor") or not s.get("what"):
                    raise InputError(f"{at} needs a type from 1 to 4, a vendor, and what it was.")
                paid = day(s.get("date"), f"{at}: date")
                if paid.year != data["year"]:
                    raise InputError(f"{at} wasn't paid in {data['year']}.")
                bought.append((str(s["type"]), s["vendor"], s["what"], paid, money(s.get("amount"), f"{at} amount")))
            total = sum((b[4] for b in bought), D(0))
            out.append({"p": p, "who": who if theirs else None, "you_are": x["you_are"], "bought": bought, "total": total, "credit": min(total, D(rule["most"]))})
        return out

    # ------------------------------------------------ Forms 538-S and 538-H

    def household(self, ret, fd, q):
        """Lines 1 to 14 of both forms: everything anyone in the home received, taxed or not. Losses don't count."""
        import engine           # engine imports the states
        F, h = fd["f1040"], q.get("household")
        if not isinstance(h, dict):
            raise InputError(f"{KEY}.household is missing. The sales tax and property tax credits count the income of everyone in the home. references/states/ok.md lists what goes in it.")
        ask = {k: self.amount(h, f"household.{k}", why) for k, why in (("nontaxable_pay", "It's pay on their W-2s that isn't taxed, like child care benefits or military housing."), ("alimony", "It's alimony they received."), ("eic_received", "It's the earned income credit they received during the year, federal and Oklahoma."),
                                                                         ("nontaxable_income", "It's child support, veterans benefits, workers' compensation, public assistance, scholarships and other money that isn't taxed."), ("others_income", "It's the income of anyone else who lived in the home."))}
        for key in ("nontaxable_income", "others_income"):
            if ask[key] and not h.get(key.replace("income", "from")):
                raise InputError(f"{KEY}.household.{key.replace('income', 'from')} is missing. The form asks what the money was.")
        kids = h.get("dependents_income")
        if not isinstance(kids, list) or len(kids) != len(fd["deps"]):
            raise InputError(f"{KEY}.household.dependents_income must be a list with each dependent's income for the year, in the same order as dependents. Use 0 for a child with none.")
        kids = [dollars(money(x, f"{KEY}.household.dependents_income")) for x in kids]
        railroad = dollars(sum((money(x["box5"]) for x in ret["ssa_1099"] if x.get("oklahoma_railroad")), D(0)))
        gains = 0
        for i, s in enumerate(ret["sales"], 1):
            _, row, proceeds, cost = engine.sale_row(s, i, fd["data"]["year"])
            gains += max(0, row["h"] if row else proceeds - cost)
        pensions = {True: D(0), False: D(0)}
        for x in ret["retirement_income"]:
            if str(x.get("code")).upper() != "G":
                pensions[x.get("oklahoma_kind") == "railroad"] += money(x["box1"]) - money(x.get("rolled_over"))
        S = {"1": F["1a"] + ask["nontaxable_pay"], "2": F["2a"] + F["2b"] + F["3b"], "3": sum(kids), "5": railroad + dollars(pensions[True]), "6": dollars(pensions[False]), "7": ask["alimony"],
             "4": dollars(sum((money(x["box5"]) for x in ret["ssa_1099"]), D(0))) - railroad, "8": dollars(sum((money(x.get("amount")) for x in ret["unemployment"]), D(0))), "9": ask["eic_received"], "10": ask["nontaxable_income"],
             "11": gains + (fd["sd"] or {}).get("13", F["7a"] if not fd["sd"] else 0), "12": sum(max(0, c["7"]) for c in fd["sc"] or []), "13": ask["others_income"] + (fd["s1"] or {}).get("8v", 0) + (fd["s1"] or {}).get("1", 0)}
        S["14"] = sum(S.values())
        return S, kids

    def relief(self, ret, fd, q, data, notes):
        """({538-S lines}, {538-H lines}, what the forms need besides amounts)"""
        agi, s, p = fd["f1040"]["11a"], data["sales_tax_relief"], data["property_tax_relief"]
        older, people = self.older(fd), [who for who, x in fd["people"].items() if not x["can_be_claimed_as_dependent"]]
        sales = home = False
        if agi <= s["income_with_more"] and people:         # household income can't be lower than this
            sales = q.get("sales_tax_relief")
            if sales is not False and not (isinstance(sales, dict) and isinstance(sales.get("left_out"), list) and isinstance(sales.get("disability"), bool)):
                raise InputError(f"{KEY}.sales_tax_relief is missing. Oklahoma pays ${s['each']} a person back to households with ${s['income']:,} or less of income, or ${s['income_with_more']:,} with a dependent, someone 65 or a disability. "
                                 "Use {\"left_out\": [people who don't count], \"disability\": true or false, \"filed_in_time\": true or false}, or false. references/states/ok.md says who can't claim it.")
            if sales and not flag(sales, "filed_in_time", f"{KEY}.sales_tax_relief"):
                notes.append(f"Oklahoma: no sales tax relief, because it's too late. Form 538-S had to be in by April 15, {data['year'] + 1}, or by the date of an extension.")
                sales = False
        if agi <= p["income"]:
            home = q.get("property_tax_relief")
            if home is not False and not (isinstance(home, dict) and home.get("paid") is not None and isinstance(home.get("disabled"), bool)):
                raise InputError(f"{KEY}.property_tax_relief is missing. Oklahoma pays back up to ${p['most']} of the property tax on a home they own, if the household had ${p['income']:,} or less of income and one of them is 65 or older or totally disabled. "
                                 "Use {\"paid\": this year's property tax, \"disabled\": true or false, \"filed_in_time\": true or false}, or false.")
            if home and not flag(home, "filed_in_time", f"{KEY}.property_tax_relief"):
                notes.append(f"Oklahoma: no property tax credit, because it's too late. Form 538-H had to be in by June 30, {data['year'] + 1}.")
                home = False
        if not sales and not home:
            return {}, {}, {}
        lines_, kids = self.household(ret, fd, q)
        total, S, H, x = lines_["14"], {}, {}, {"kids": kids, "older": bool(older)}
        if sales:
            known = {*fd["people"], *(f"dependent {i}" for i in range(1, len(fd["deps"]) + 1))}
            if set(sales["left_out"]) - known:
                raise InputError(f"{KEY}.sales_tax_relief.left_out can only have {', '.join(sorted(known))}.")
            mine, theirs = [w for w in people if w not in sales["left_out"]], [i for i in range(1, len(fd["deps"]) + 1) if f"dependent {i}" not in sales["left_out"]]
            limit = s["income_with_more"] if theirs or older or sales["disability"] else s["income"]
            if mine and total <= limit:
                n = len(mine) + len(theirs)
                S = {**lines_, "people": n, "15": n * s["each"]}
                x.update(mine=mine, theirs=theirs, disability=sales["disability"])
            else:
                notes.append(f"Oklahoma: no sales tax relief. The household's income of ${total:,} is over the ${limit:,} limit." if mine else "Oklahoma: no sales tax relief, because neither the taxpayer nor the spouse can count.")
        if home:
            if total > p["income"] or not (older or home["disabled"]):
                notes.append("Oklahoma: no property tax credit. " + (f"The household's income of ${total:,} is over ${p['income']:,}." if total > p["income"] else "Nobody is 65 or older or totally disabled."))
            else:
                H = {**lines_, "15": dollars(money(home["paid"], f"{KEY}.property_tax_relief.paid")), "16": percent(total, p["percent"])}
                H["17"] = H["18"] = min(p["most"], max(0, H["15"] - H["16"]))
                x["disabled"] = home["disabled"]
                H = H if H["17"] else {}
        return S, H, x

    # ------------------------------------------------ Form 511

    def compute(self, ret, fd, q, data, notes):
        F, status = fd["f1040"], fd["status"]
        self.stop_on(q, out_of_state_property="They have income or a loss from land, rentals or a business in another state. Oklahoma doesn't tax that, and it needs line 4 and Schedule 511-E, which this skill doesn't do yet.",
                     tribal_income="They have tribal income that Oklahoma may not tax. It needs proof of membership and of where they live and work (Schedule 511-A, line 10), and this skill doesn't do that yet.",
                     other_lines="Something they have needs a line of Schedule 511-A, 511-B or 511-C that this skill doesn't do yet.",
                     other_credits="They have an Oklahoma credit or extra tax that this skill doesn't do yet.")
        if not q.get("county"):
            raise InputError(f"{KEY}.county is missing. Form 511 asks which county they live in.")
        if any(x.get("16") for x in fd["hsa"].values()):
            raise Unsupported("Money came out of a health savings account for something other than medical costs. Oklahoma adds its own 10% tax to that, and this skill doesn't do it yet.")
        L = dict.fromkeys(LABELS[MAIN], 0)
        X = self.exemptions(ret, fd, q, data, notes)
        G, gains = self.capital_gain(ret, fd, q, data)
        S = self.subtractions(ret, fd, q, data, G)
        bonds = dollars(sum((x for *_, x in self.other_bonds(ret, "It's the part from Oklahoma and its public authorities, or its cities, counties and schools. references/states/ok.md says which local bonds count.")), D(0)))
        J = self.adjustments(fd, q, data, notes)
        L["1"], L["2"], L["6"], L["8"] = F["11a"], S["18"], bonds, J["7"]
        L["3"] = L["5"] = L["1"] - L["2"]
        L["7"] = L["5"] + L["6"]
        L["9"] = L["7"] - L["8"]
        P = self.itemized(fd["sa"], data) if fd["itemized"] else {}
        L["10"] = P.get("11", data["standard_deduction"][status])
        L["exemptions"], L["11"] = X[10], X[10] * data["exemption"]
        L["12"] = L["10"] + L["11"]
        L["13"] = max(0, L["9"] - L["12"])
        L["14a"] = L["14"] = income_tax(L["13"], status, data)
        if not fd["itemized"]:
            self.itemizing_note(fd, L, data, notes)
        K, R = self.child_credit(fd, L, data, notes), self.other_credits(fd, q, data, notes)
        L["15"], L["17"] = K.get("7", 0), R.get("30", 0)
        L["18"] = max(0, L["14"] - L["15"] - L["17"])
        gifts = R.get("15B", 0) + R.get("18B", 0)
        unused = min(gifts, max(0, L["15"] + L["17"] - L["14"]))
        if unused:
            notes.append(f"Oklahoma: ${unused:,} of the credit for research gifts is more than the tax. It can be used in the next {data['credits']['research']['carry_years']} years, so keep Form 511-CR.")
        used = [k[:-1] for k, x in R.items() if k.endswith("B") and x]
        L["credit code"] = "" if not used else used[0] if len(used) == 1 else "99"

        rule = data["use_tax"]
        if q.get("use_tax") == "table":         # its rows say "but less than"
            L["19"] = under(rule["rows"], L["1"], None) or percent(L["1"], rule["percent_above"])
        else:
            L["19"] = self.use_tax(q, L["1"], rule)
        L["20"] = L["18"] + L["19"]
        L["21"] = dollars(sum(self.withheld(ret, fd).values()))
        L["22"], L["23"] = self.estimated(ret) + self.last_years_credit(q, "It's line 35 of last year's Form 511."), self.extension(q)
        relief, tax_back, about = self.relief(ret, fd, q, data, notes)
        L["24"], L["25"] = tax_back.get("18", 0), relief.get("15", 0)
        E, W, boxes = self.earned_income(ret, fd, q, L, data, notes)
        L["28"] = W.get("4", 0)
        school = self.homeschool(fd, q, data)
        L["29"], L["students"] = dollars(sum((x["credit"] for x in school), D(0))), len(school)
        L["31"] = L["33"] = sum(L[k] for k in ("21", "22", "23", "24", "25", "28", "29"))
        L["34"] = L["38"] = max(0, L["33"] - L["20"])
        L["39"] = L["42"] = max(0, L["20"] - L["33"])

        if school:
            notes.append("Oklahoma: the state can only pay out a set amount of homeschool credits each year (70 O.S. 28-101), so it may cut this one.")
        u, liable = data["underpayment"], L["18"] - sum(L[k] for k in ("24", "25", "28", "29"))
        if liable >= u["tax_from"] and liable - L["21"] >= u["owed_from"] and (L["21"] + L["22"]) * 100 < liable * u["paid_percent"]:
            notes.append("Oklahoma may charge interest for paying too little during the year. Line 40 is left blank, and the state sends a bill if there's any. There's none if they paid at least last year's Oklahoma tax. Form OW-8-P works it out.")

        V = {MAIN: L, A: S if S["18"] else {}, B: {"1": bonds, "10": bonds} if bonds else {}, C: J if J["7"] else {}, ITEM: P, CHILD: K, EARNED: W, EIC: E, CR: R, SALES: relief, PROPERTY: tax_back, GAIN: G,
             SCHOOL: {f"{k} {i}": dollars(x[name]) for i, x in enumerate(school, 1) for k, name in (("3", "total"), ("5", "credit"))}}
        cover = [("Federal adjusted gross income (line 1)", L["1"])]
        cover += [("Oklahoma subtractions and additions (lines 2 and 6)", L["6"] - L["2"])] if L["2"] or L["6"] else []
        cover += [("Oklahoma adjustments (line 8)", -L["8"])] if L["8"] else []
        cover += [("Deductions and exemptions (line 12)", L["12"]), ("Oklahoma taxable income (line 13)", L["13"]), ("Tax (line 14)", L["14"])]
        cover += [(name, x) for name, x in (("Child care or child tax credit (line 15)", -L["15"]), ("Other credits (line 17)", -L["17"]), ("Use tax (line 19)", L["19"]), ("Oklahoma tax withheld (line 21)", L["21"]), ("Other payments (lines 22 and 23)", L["22"] + L["23"]),
                                            ("Property tax credit (line 24)", L["24"]), ("Sales tax relief (line 25)", L["25"]), ("Earned income credit (line 28)", L["28"]), ("Homeschool credit (line 29)", L["29"])) if x]
        return {"refund": L["38"], "owed": L["42"], "cover": cover, "sheets": line_sheets(LABELS, V, ALWAYS), "V": V, "X": X, "gains": gains, "school": school, "about": about, "boxes": boxes}

    # ------------------------------------------------ paper

    def person(self, ret, fd, private):
        """The names and address, which every form splits the same way."""
        v = self.person_values(ret, fd, private)
        for who, k in (("taxpayer", ""), ("spouse", "sp_")):
            p = fd["people"].get(who)
            if p:
                v.update({f"{k}first": p["first"], f"{k}mi": (p.get("middle_initial") or "")[:1], f"{k}last": surname(p), f"{k}ssn": private.get(f"{who}_ssn") or ""})
        v["street"] = " ".join(x for x in (v["street"], v["apt"] and f"Apt {v['apt']}") if x)
        return v

    def forms(self, ret, fd, st, private, folder):
        V, me = st["V"], self.person(ret, fd, private)

        def head(form):
            return {k: x for k, x in me.items() if k in MAPS[form]}
        pages = self.fill(folder, st, "511", self.main_values(ret, fd, st, private, me))[41:49]
        keep = [True, True, True, bool(V[A] or V[B]), bool(V[B] or V[C] or V[ITEM]), bool(V[CHILD]), bool(V[EARNED])]
        out = [(MAIN, [p for p, wanted in zip(pages, keep) if wanted])]
        name = full_name(fd["people"]["taxpayer"]) + (f" and {full_name(fd['people']['spouse'])}" if "spouse" in fd["people"] else "")
        if V[CR]:
            v = {k: x for k, x in V[CR].items() if x}
            v.update({k.replace("B", "C"): x for k, x in v.items() if k.endswith("B")})
            v.update({"28B": v.pop("28"), "28C": V[CR]["28"]})
            out.append((CR, self.fill(folder, st, "511-cr", {**v, "name": name, "ssn": me["ssn"]})[:2]))
        if V[GAIN]:
            v = {**lines(V[GAIN], ("7", "A", "D", "E", "H", "9")), "name": name, **{f"ssn_{k}": x for k, x in zip("abc", (me["ssn"][:3], me["ssn"][3:5], me["ssn"][5:]))}}
            for i, r in enumerate(st["gains"], 1):
                v.update({f"{k}{i}": x.strftime("%m/%d/%y") if isinstance(x, date) else x for k, x in r.items()})
            out.append((GAIN, self.fill(folder, st, "561", v)[:2]))
        if V[PROPERTY]:
            x = st["about"]
            v = {**head("538-h"), **lines(V[PROPERTY], ("14", "16")), "first": given(fd["people"]["taxpayer"]), "sp_first": given(fd["people"]["spouse"]) if "spouse" in fd["people"] else "", "ssn": ssn(me["ssn"]), "sp_ssn": ssn(me.get("sp_ssn")), "area": me.get("phone_area"),
                 "resident": True, "old" if x["older"] else "not old": True, "disabled" if x["disabled"] else "not disabled": True, "names": name, "16 of": V[PROPERTY]["14"], **self.what(ret)}
            out.append((PROPERTY, self.fill(folder, st, "538-h", v)[:2]))
        if V[SALES]:
            out.append((SALES, self.fill(folder, st, "538-s", self.sales_values(ret, fd, st, private, head("538-s")))[:2]))
        if V[EIC]:
            v = {k: x for k, x in V[EIC].items() if x or k.startswith(("1 ", "3 ", "5 ", "15 ", "16 ", "17 ", "20 "))}
            out.append((EIC, self.fill(folder, st, "511-eic", {**v, **st["boxes"], "name": name, "ssn": me["ssn"]})[:2]))
        for i, x in enumerate(st["school"], 1):
            out.append((SCHOOL if len(st["school"]) == 1 else f"{SCHOOL} for {x['p']['first']}", self.fill(folder, st, "591-d", self.school_values(x, private, head("591-d")))[:1]))
        if self.wants_federal(V):
            out.append((FEDERAL_COPY, None))
        elif V[ITEM]:
            out.append((SCHEDULE_A_COPY, None))
        return out

    def wants_federal(self, V):
        """Page 1 wants it whenever Oklahoma income isn't the same as federal income. So do these credits, and the exemption for age."""
        L = V[MAIN]
        return bool(L["1"] != L["7"] or L["2"] or L["15"] or L["24"] or L["25"] or L["28"])

    def what(self, ret):
        h = ret[KEY]["household"]
        return {"10 what": h.get("nontaxable_from") or "", "13 what": h.get("others_from") or ""}

    def main_values(self, ret, fd, st, private, me):
        V, L, X, people = st["V"], st["V"][MAIN], st["X"], fd["people"]
        v = {k: x for k, x in me.items() if k in MAPS["511"] and k not in ("phone", "account", "routing")}
        v.update({"county": ret[KEY]["county"], "spouse died": str(ret.get("spouse_death_year") or "") if fd["status"] == "qss" else "", "job": people["taxpayer"].get("occupation")})
        for who, k in (("taxpayer", ""), ("spouse", "sp_")):
            digits = "".join(c for c in str((people.get(who) or {}).get("phone") or "") if c.isdigit())
            v[f"{k}phone"] = f"{digits[:3]}-{digits[3:6]}-{digits[6:]}" if len(digits) == 10 else ""
        if "spouse" in people:
            v["sp_job"] = people["spouse"].get("occupation")
        absent = ret[KEY].get("absent_spouse")
        if X.get(5) and "spouse" not in people:
            v["absent spouse"] = absent["name"]
        v.update({f"count {i}": n for i, n in X.items() if n or i in (4, 9, 10) or i == 1 or i == 5 and "spouse" in people})
        older = self.older(fd)
        v.update({"65": "taxpayer" in older, "sp_65": "spouse" in older, "more kids": len(fd["deps"]) > 4})
        for i, d in enumerate(fd["deps"][:4], 1):
            v.update({f"kid_first{i}": given(d), f"kid_last{i}": surname(d), f"kid_ssn{i}": ssn(anyone_ssn(f"dependent {i}", private)), f"kid_dob{i}": d["_born"].strftime("%m/%d/%Y"), f"kid_kin{i}": d["relationship"]})
        v.update({k: x for k, x in lines(L, ("1", "3", "5", "7", "9", "13", "14a", "14", "18", "20", "31", "33")).items() if k in MAPS["511"]})
        v["no use tax"] = not L["19"]
        for form, k in ((A, "A"), (B, "B"), (C, "C"), (ITEM, "D"), (CHILD, "F"), (EARNED, "G")):
            v.update({f"{k}{n}": x for n, x in V[form].items() if x or form == ITEM and n in ("2", "3", "6")})
        if V[C].get("6"):
            v["C6 kind"] = "14"
        if V[ITEM]:
            v["limited" if "9" in V[ITEM] else "not limited"] = True
        for form, a, b in ((CHILD, "F6a", "F6b"), (EARNED, "G3a", "G3b")):
            if V[form]:
                v.update({a: L["7"], b: L["1"]})
        if L["38"] and private.get("routing"):
            v.update({"routing": private["routing"], "account": private["account"], private["account_type"]: True, "inside us": True})
        return v

    def sales_values(self, ret, fd, st, private, head):
        x, S = st["about"], st["V"][SALES]
        v = {**head, **{k: n for k, n in S.items() if n or k == "14"}, "resident": True, "old": x["older"], "disability": x["disability"], "you": str(int("taxpayer" in x["mine"])), "spouse": str(int("spouse" in x["mine"])) if "spouse" in fd["people"] else "",
             "kids": str(len(x["theirs"])), "all": str(S["people"]), "people": str(S["people"]), "job": fd["people"]["taxpayer"].get("occupation"), **self.what(ret)}
        for i, d in enumerate(fd["deps"][:4], 1):            # everyone, because line 3 adds up their income. Box C only counts the ones who qualify.
            v.update({f"kid{i}": full_name(d), f"age{i}": str(fd["data"]["year"] - d["_born"].year), f"kid_ssn{i}": anyone_ssn(f"dependent {i}", private), f"kid_kin{i}": d["relationship"], f"kid_income{i}": x["kids"][i - 1]})
        return v

    def school_values(self, x, private, head):
        def split(amount):
            whole = int(amount)
            return whole, f"{int((amount - whole) * 100):02d}"
        p, v = x["p"], {**head, "ssn": ssn(head["ssn"])}
        v.update({x["you_are"]: True, "kid_first": p["first"], "kid_mi": (p.get("middle_initial") or "")[:1], "kid_last": surname(p), "kid_dob": p["_born"].strftime("%m/%d/%Y"), "kid_ssn": ssn(anyone_ssn(x["who"], private)) if x["who"] else "",
                  "public yes": True, f"dependent {'yes' if x['who'] else 'no'}": True})
        for i, (kind, vendor, what, paid, amount) in enumerate(x["bought"], 1):
            v.update({f"kind{i}": kind, f"vendor{i}": vendor, f"what{i}": what, f"date{i}": paid.strftime("%m/%d/%Y")})
            v[f"dollars{i}"], v[f"cents{i}"] = split(amount)
        v["1"], v["1c"] = v["3"], v["3c"] = split(x["total"])
        v["2"], v["2c"] = 0, "00"
        v["5"], v["5c"] = split(x["credit"])
        return v

    def filing(self, ret, fd, st, private):
        V, L, data, q = st["V"], st["V"][MAIN], st["data"], ret[KEY]
        year, write, attach, signs = data["year"], [], [], ["Form 511, page 3"]
        if V[A].get("3"):
            write.append("On Schedule 511-A, line 3, write the retirement claim number from Form CSA 1099-R or CSF 1099-R.")
        if L["38"] and not private.get("routing"):
            write.append(("Choose how you want the refund,", f"on page 3 of Form 511. If you leave it all blank, the state sends a debit card. It only sends a paper check for ${data['smallest_check']} or more."))
        if q.get("absent_spouse"):
            write.append("On Form 511, page 1, write your spouse's Social Security number next to their name, under status 3. Don't mark box 3.")
        if st["gains"]:
            write.append("On Form 561, box A2, write the company's federal tax number. It's on its Form 1099-DIV, or you can ask the company.")
        if any(not x["who"] for x in st["school"]):
            write.append("On Form 591-D, write the student's Social Security number.")
        if fd["w2s"] or L["21"]:
            attach.append(("Add a copy of each W-2 and 1099", "that shows Oklahoma tax withheld."))
        if len(fd["deps"]) > 4:
            attach.append("Add a page with the dependents who didn't fit on page 1: name, Social Security number, birth date and relationship." + (" Form 538-S needs one too, with their age and yearly income." if V[SALES] else ""))
        if V[A]:
            if any(V[A][k] for k in "34567"):
                attach.append("Add a copy of each 1099-R and RRB-1099 for the retirement income Oklahoma doesn't tax." + (" For a FERS pension, add the notice that shows the CSRS part or the supplement." if V[A]["3"] else ""))
            if V[A]["1"]:
                attach.append("Add the 1099s that show interest from US government debt. For a fund, add its yearly notice with the percentage.")
        if fd["f1040"]["2a"]:
            attach.append("Add a list of the tax-exempt interest: each payer and amount.")
        if V[C]:
            if V[C]["1"]:
                attach.append("Add proof of the military pay, if the W-2 doesn't come from the armed forces.")
            for k, text in (("3", "Add proof of the 529 contributions, with the beneficiary and account number."), ("4", "Add a list of the foster care costs."), ("6", "Add proof of the ABLE contributions.")):
                if V[C][k]:
                    attach.append(text)
        if V[CR]:
            for k, text in (("11B", "Add a list of the adoption costs."), ("12B", "Add the signed form from the Firefighter Training Advisory Committee, 405-522-5015, for each volunteer firefighter."), ("15B", "Add the receipt for the gift to biomedical research."), ("18B", "Add the receipt for the gift to cancer research.")):
                if V[CR][k]:
                    attach.append(text)
        if V[PROPERTY]:
            attach.append("Add a copy of the property tax bill." + (" Add proof of the total disability, like a Social Security award letter." if st["about"]["disabled"] else ""))
            write.append("On Form 538-H, question D: mark Yes if you had to file an Oklahoma return this year.")
            signs.append(f"{PROPERTY}, page 2")
        if V[SALES]:
            if st["about"]["disability"]:
                attach.append("Add proof of the physical disability for Form 538-S, from a doctor, an insurance company, a state agency, Social Security or the VA.")
            signs.append(f"{SALES}, page 2")
        if any(k.endswith("last year") for k in V[EIC]):
            attach.append((f"If you didn't have to file an Oklahoma return for {year - 1},", f"add a complete copy of your {year - 1} federal return."))
        if st["school"]:
            attach.append("Add clear copies of every homeschool receipt.")
            signs.append("every Form 591-D" if len(st["school"]) > 1 else SCHOOL)
        if self.extended(ret[KEY]):
            attach.append("Add a copy of the extension: federal Form 4868, or Oklahoma's Form 504-I.")
        late = f" The sales tax relief is lost if this is mailed after April 15, {year + 1}, or after the date of your extension." if V[SALES] else ""
        late += f" The property tax credit is lost after June 30, {year + 1}." if V[PROPERTY] else ""
        return {"write": write, "attach": attach, "sign": " and ".join([", ".join(signs[:-1]), signs[-1]] if len(signs) > 1 else signs), "stack": "Don't staple anything. Use a paper clip." + late,
                "ssn_where": "They go at the top of every page. The children's go in the table on page 1.", "bank_where": "on Form 511, page 3" if L["38"] else "",
                "pay": "You can pay online at oktap.tax.ok.gov. To pay by check, make it out to \"Oklahoma Tax Commission\", write your Social Security number and \"" + str(year) + " Form 511\" on it, and put it in with the return.",
                "address": data["mail"], "online": "The state has free online filing at oktap.tax.ok.gov, and a return filed there is due April 20 instead of April 15."}
