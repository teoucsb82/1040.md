"""Alabama, full-year residents: Form 40 with Schedules A, B, D, W-2, DS, HOF, ATP and RS.

The state's own PDF adds itself up and prints a barcode, but it's locked against changes, so the packet lists what to type.
Alabama has its own list of income and deductions. It doesn't start from the federal return."""
from decimal import Decimal as D

import engine
import income
from common import InputError, Unsupported, by_status, day, dollars, flag, money
from states.base import FEDERAL_COPY, State, line_sheets, percent, up_to

KEY = "alabama"
FORM, A_FORM, B_FORM, D_FORM, W_FORM, DS_FORM, ATP, RS = ("Form 40", "Alabama Schedule A", "Alabama Schedule B", "Alabama Schedule D", "Schedule W-2", "Schedules DS and HOF", "Schedule ATP", "Schedule RS")
FED_TAX, CAR, USE = "Federal Income Tax Deduction Worksheet", "Qualified Vehicle Loan Interest Worksheet", "Alabama Use Tax Worksheet"
BOX = {"single": "1, Single", "mfj": "2, Married filing joint", "hoh": "4, Head of Family"}
# alabama_kind: what Schedule RS, Part I calls it. None is taxed.
KINDS = {"taxable": None, "thrift_savings_plan": None, "defined_benefit": "Defined benefit plan, IRC 414(j)", "alabama_public": "Alabama Teachers', Employees' or Judicial Retirement System", "alabama_police_or_fire": "Alabama police or firefighter retirement",
         "federal_government": "US government retirement", "military": "Military retired pay", "tva": "TVA pension", "railroad": "Railroad retirement"}
FAMILY = ("child", "married_child", "parent", "relative", "other")
PURCHASES = {"general": "1", "vehicles_not_titled": "2", "groceries_before_september": "3", "groceries_from_september": "4", "farm_equipment": "5"}
ROWS = {"w2": 15, "pension": 7, "sales": 22}         # rows on the printed schedules

LABELS = {
    FORM: {
        "5a": "Alabama income tax withheld", "5b": "Wages, salaries and tips", "6": "Interest and dividend income", "7": "Other income, from page 2, Part I", "8": "Total income", "9": "Adjustments to income, from page 2, Part II", "10": "Adjusted gross income",
        "11": "Itemized or standard deduction", "12": "Federal tax deduction", "13": "Personal exemption", "14": "Dependent exemption", "15": "Total deductions", "16": "Taxable income", "17": "Income tax due", "18": "Net tax due Alabama",
        "19": "Additional taxes, from Schedule ATP", "21": "Total tax liability", "22": "Alabama income tax withheld, from line 5a", "23": "Estimated tax and extension payments", "27": "Total payments", "29": "Adjusted total payments", "30": "Amount you owe",
        "32": "Amount overpaid", "35": "Refunded to you",
        "I 2": "Page 2, Part I, line 2: business income or loss", "I 3": "Page 2, Part I, line 3: gain or loss from sales", "I 4": "Page 2, Part I, line 4: retirement income", "I 7": "Page 2, Part I, line 7: other income", "I 8": "Page 2, Part I, line 8: total other income",
        "II 1a": "Page 2, Part II, line 1a: your IRA deduction", "II 1b": "Page 2, Part II, line 1b: spouse's IRA deduction", "II 8": "Page 2, Part II, line 8: Alabama College Counts 529 or PACT payments",
        "II 9": "Page 2, Part II, line 9: health insurance at a small employer", "II 10": "Page 2, Part II, line 10: wind or flood retrofit", "II 12": "Page 2, Part II, line 12: health savings account", "II 15": "Page 2, Part II, line 15: ABLE account",
        "II 16": "Page 2, Part II, line 16: total adjustments", "III 1": "Page 2, Part III, line 1: number of dependents", "III 2": "Page 2, Part III, line 2: amount allowed",
        "IV 4 AGI": "Page 2, Part IV, line 4: federal adjusted gross income", "IV 4 taxable": "Page 2, Part IV, line 4: federal taxable income"},
    A_FORM: {"1": "Medical and dental expenses", "2": "Form 40, line 10", "3": "4% of line 2", "4": "Line 1 minus line 3", "5": "Real estate taxes", "6": "FICA tax and federal self-employment tax", "7": "Railroad retirement, Tier 1", "8": "Other taxes", "9": "Total taxes",
             "10a": "Home mortgage interest and points on Form 1098", "11a": "First vehicle loan, interest", "11b": "Second vehicle loan, interest", "11c": "Qualified vehicle loan interest", "12": "Points not on Form 1098", "14": "Total interest",
             "15": "Gifts by cash or check", "16": "Gifts other than cash or check", "18": "Total gifts", "20": "Job expenses nobody paid back", "21": "Tax preparation, safe deposit box and investment costs", "22": "Lines 20 and 21", "23": "2% of Form 40, line 10",
             "24": "Line 22 minus line 23", "26": "Long-term care insurance premiums", "27": "Total itemized deductions"},
    B_FORM: {"1 A": "Line 1, column A: exempt interest, all rows", "1 B": "Line 1, column B: taxable interest, all rows", "2": "Line 2: taxable dividends, all rows", "3": "Total taxable interest and dividends"},
    D_FORM: {"1": "Total net profit or loss"},
    W_FORM: {"16": "Alabama tax withheld from W-2s", "17": "Alabama tax withheld from 1099s", "18 G": "Line 18, column G: total Alabama tax withheld", "18 H": "Line 18, column H: total federal wages", "18 I": "Line 18, column I: total Alabama wages",
             "18 J": "Line 18, column J: total additional taxable wages"},
    DS_FORM: {"1b": "Schedule DS, line 1b: number of dependents"},
    ATP: {"1": "Part I, line 1: consumer use tax", "3": "Part I, line 3: total additional taxes"},
    RS: {"I 8": "Part I, line 8: tax withheld", **{f"{p} {n}": f"Part {p}, line {n}: {what}" for p in ("II", "III") for n, what in (("8", "tax withheld"), ("9", "retirement income taxable to Alabama"), ("10", "retirement exclusion"), ("11", "taxable retirement distribution"))},
         "IV 1": "Part IV, line 1: primary's taxable amount", "IV 2": "Part IV, line 2: spouse's taxable amount", "IV 3": "Part IV, line 3: total taxable amount", "V 1": "Part V, line 1: withheld from exempt distributions", "V 2": "Part V, line 2: withheld from primary's",
         "V 3": "Part V, line 3: withheld from spouse's", "V 4": "Part V, line 4: total withheld"},
    FED_TAX: {"1": "Federal Form 1040, line 22", "2": "Net investment income tax, Form 8960, line 17", "3": "Lines 1 and 2", "4a": "Earned income credit", "4b": "Additional child tax credit", "4c": "American opportunity credit", "5": "Lines 4a to 4e", "6": "Federal tax deduction"},
    CAR: {"1": "Schedule A, lines 11a and 11b", "2": "Line 1 or the limit, whichever is less", "3": "Form 40, line 10", "4": "Income where the deduction starts to shrink", "5": "Line 3 minus line 4", "6": "Thousands on line 5, rounded up", "7": "Line 6 times $200", "8": "Vehicle loan interest deduction"},
    USE: {"1": "Purchases, except the kinds below", "2": "Vehicles that aren't titled or registered", "3": "Groceries bought before September 1", "4": "Groceries bought on or after September 1", "5": "Farm machinery and parts", "6": "Total tax due"},
}
ALWAYS = {FORM: ("5b", "8", "10", "11", "12", "13", "15", "16", "17", "18", "21", "27", "29", "IV 4 AGI", "IV 4 taxable"), D_FORM: ("1",), DS_FORM: ("1b",), FED_TAX: ("1", "3", "6"), CAR: ("8",), B_FORM: ("3",), ATP: ("1", "3"), RS: ("IV 3",)}      # written even when they're zero


def income_tax(taxable, status, data):
    """Line 17. The printed table taxes the middle of each row, apart from the first two rows. The worksheet after it starts at the last row's tax."""
    t = data["tax"]
    r = by_status(t, status)
    if taxable >= t["table_to"]:
        return dollars(D(taxable - t["table_to"]) * t["percents"][-1] / 100 + r["at_table_end"])
    for below, tax in t["first_rows"]:
        if taxable < below:
            return tax
    middle, (low, high), (p1, p2, p3) = D(taxable // t["row"] * t["row"]) + D(t["row"]) / 2, r["edges"], t["percents"]
    return dollars((min(middle, low) * p1 + max(0, min(middle, high) - low) * p2 + max(0, middle - high) * p3) / 100)


def standard_deduction(agi, status, data):
    r = data["standard_deduction"][status]
    steps = (agi - r["starts_at"]) // r["step"] + 1 if agi >= r["starts_at"] else 0
    return max(r["least"], r["most"] - steps * r["less"])


def use_tax(bought, data):
    """{line: amount} of the use tax worksheet. bought is {kind: dollars and cents}. The table is for ordinary purchases below its last row."""
    r, spent = data["use_tax"], {k: money(x, f"{KEY}.untaxed_purchases.{k}") for k, x in bought.items() if k != "document"}
    spent = {k: x for k, x in spent.items() if x}
    U = {PURCHASES[k]: dollars(x) for k, x in spent.items()}
    general = spent.get("general", D(0))
    if set(spent) == {"general"} and general < r["table_below"]:
        spent["general"] = general // r["table_row"] * r["table_row"] + D(r["table_row"]) / 2
    U["6"] = dollars(sum((x * D(str(r["percents"][k])) for k, x in spent.items()), D(0)) / 100)
    return U


class Alabama(State):
    CODE, NAME, KEY, AGENCY = "AL", "Alabama", KEY, "Alabama Department of Revenue"
    PRINTS = False
    WHY_NO_FORMS = "the state locks its fillable form so that programs can't fill it"
    OPTIONAL = ("extension_payment",)
    TAXES_UNEMPLOYMENT = False

    # ------------------------------------------------ who

    def filing_status(self, ret, fd, q, notes):
        """Alabama has no box for a surviving spouse, and its own test for Head of Family (booklet, pages 6 and 7)."""
        status = fd["status"]
        if status == "qss":
            notes.append("Alabama has no box for a qualifying surviving spouse, and its booklet says a surviving spouse can't be Head of Family. This return uses Single, which gives a smaller exemption.")
            return "single"
        if status != "hoh":
            return status
        if ret.get("married_but_lived_apart"):
            raise Unsupported("They're still married, so Alabama doesn't let them be Head of Family, even if they lived apart. They'd file as married filing separate, which this skill doesn't do.")
        h = q.get("head_of_family")
        if not isinstance(h, dict):
            raise InputError(f"{KEY}.head_of_family is missing. Alabama has its own test for Head of Family. references/states/al.md says what to ask.")
        name = f"{KEY}.head_of_family"
        for k, why in (("person", "It's the name of the person they kept up a home for."), ("relationship", "It's who that person is to them, like Daughter.")):
            if not h.get(k):
                raise InputError(f"{name}.{k} is missing. {why}")
        if h.get("kind") not in FAMILY:
            raise InputError(f"{name}.kind must be one of {', '.join(FAMILY)}. Foster children, cousins and friends are other.")
        if h.get("home") not in ("rent", "own"):
            raise InputError(f"{name}.home must be rent or own.")
        home, paid = flag(h, "lived_with_them", name), flag(h, "paid_over_half_support", name)
        flag(h, "ever_married", name)
        if h["kind"] == "child" and home or h["kind"] in ("married_child", "relative") and home and paid or h["kind"] == "parent" and paid:
            return "hoh"
        notes.append("Alabama: they don't fit the state's test for Head of Family, so this return uses Single. A foster child doesn't count, and a parent or other relative has to get over half of their support from them.")
        return "single"

    def dependents(self, ret, fd):
        """The federal dependents who also fit Alabama's rule: a listed relative who got over half of their support from them."""
        out = []
        for i, d in enumerate(fd["deps"], 1):
            if not isinstance(d.get("alabama_dependent"), bool):
                raise InputError(f"dependents #{i}: alabama_dependent must be true or false. Did they pay for more than half of this person's support, and is the person a relative on Alabama's list? references/states/al.md has it.")
            if d["alabama_dependent"]:
                out.append(d)
        return out

    # ------------------------------------------------ income

    def pay(self, fd):
        """Schedule W-2: [(W-2, federal wages, Alabama wages, other taxable wages, Alabama tax)]"""
        rows = []
        for i, (w, here, held) in enumerate(self.w2s(fd), 1):
            whole, name = money(w["box1"]), f"w2s #{i}"
            short = max(D(0), whole - here)
            if w.get("alabama_exempt_pay") is None:
                if short >= 1:
                    raise InputError(f"{name}: alabama_exempt_pay is missing. The W-2 shows ${dollars(short):,} less in Alabama wages than in federal wages. How much of that does Alabama not tax? "
                                     "It's usually overtime through June 30, in box 14 as EX OT WAGES. The rest is taxed as pay from elsewhere. Enter 0 if none.")
                exempt = short
            else:
                exempt = money(w["alabama_exempt_pay"], f"{name} alabama_exempt_pay")
            if exempt > short + 1:
                raise InputError(f"{name}: alabama_exempt_pay is more than the ${dollars(short):,} that Alabama wages leave out.")
            rows.append((w, dollars(whole), dollars(here), dollars(max(D(0), short - exempt)), dollars(held)))
        if len(rows) > ROWS["w2"]:
            raise Unsupported(f"More than {ROWS['w2']} W-2s don't fit on one Schedule W-2.")
        return rows

    def interest(self, ret, fd, q, data):
        """(Schedule B, its rows, whether it's needed). The form rounds each row, then adds."""
        rows, whole = [], D(0)
        for x in fd["interest"]:
            amount, exempt = money(x.get("amount")), money(x.get("us_treasury"))
            rows.append((x["payer"], dollars(exempt), dollars(amount - exempt)))
            whole += amount
        for x, _, taxed in self.other_bonds(ret, "It's the part from Alabama and its cities, counties and schools, or from Puerto Rico, Guam or the US Virgin Islands."):
            rows.append((x.get("payer") or "Tax-exempt interest", dollars(money(x["amount"]) - taxed), dollars(taxed)))
            whole += money(x["amount"])
        paid, government = [(x["payer"], dollars(money(x.get("ordinary")))) for x in fd["dividends"]], 0
        whole += sum((money(x.get("ordinary")) for x in fd["dividends"]), D(0))
        if fd["dividends"]:
            government = self.amount(q, "us_government_dividends", "It's the part of fund dividends that came from US government bonds. The fund's yearly tax notice says how much.")
            if government > fd["f1040"]["3b"]:
                raise InputError(f"{KEY}.us_government_dividends is more than all the dividends.")
        if government:
            rows.append(("Fund dividends from US government bonds", government, 0))
        B = {"1 A": sum(r[1] for r in rows), "1 B": sum(r[2] for r in rows), "2": max(0, sum(x for _, x in paid) - government)}
        B["3"] = B["1 B"] + B["2"]
        return B, {"interest": rows, "dividends": paid, "government": government}, whole >= data["schedule_b_from"]

    def sales(self, ret, fd, notes):
        """(net gain or loss, [(name, proceeds, cost)]). All of it counts this year, and nothing from earlier years."""
        sd, by_broker = fd["sd"], {}
        if sd is None:
            gain = fd["f1040"]["7a"]
        else:
            gain = sum(sd.get(f"{n}_h", 0) for n in ("1a", "1b", "2", "3", "8a", "8b", "9", "10")) + sd["13"]
        for i, s in enumerate(ret["sales"], 1):
            _, row, proceeds, cost = engine.sale_row(s, i, ret["tax_year"])
            net = row["h"] if row else proceeds - cost
            a = by_broker.setdefault(s["broker"], [0, 0])
            a[0], a[1] = a[0] + proceeds, a[1] + proceeds - net
        rows = [(name, proceeds, cost) for name, (proceeds, cost) in by_broker.items()]
        rows += [(x["payer"], dollars(money(x["capital_gain_distributions"])), 0) for x in fd["dividends"] if money(x.get("capital_gain_distributions"))]
        if len(rows) > ROWS["sales"]:
            raise Unsupported(f"More than {ROWS['sales']} brokers and funds don't fit on one Schedule D.")
        if sd and (sd["6"] or sd["14"]):
            notes.append("Alabama lets the whole loss count in the year of the sale, so losses can't carry over. Losses left from earlier years aren't on this return.")
        if gain < 0:
            notes.append("Alabama: the whole loss from sales counts this year. The federal return may only use part of it.")
        if any(money(s.get("wash_sale_loss")) for s in ret["sales"]):
            notes.append("Alabama: a wash sale loss is left out here, the way it is on the federal return. The state's booklet doesn't mention wash sales.")
        return gain, rows

    def retirement(self, ret, fd, data, notes):
        """(Schedule RS, its rows, {reason: exempt amount the federal return taxes})"""
        R, rows, exempt = dict.fromkeys(LABELS[RS], 0), {"I": [], "II": [], "III": []}, {}
        taxed_there = {id(x): taxed for x, _, taxed in self.taxed_retirement(ret, fd["f1040"])}
        for i, x in enumerate(ret["retirement_income"], 1):
            name, taxed, code = f"retirement_income #{i}", taxed_there.get(id(x), 0), str(x.get("code")).upper()
            reason = "Qualified Roth distribution" if code == "Q" else "Rollover" if code == "G" or money(x.get("rolled_over")) else "Direct gift to charity" if money(x.get("charity_direct")) else "Not taxable on the federal return"
            if taxed:
                kind = x.get("alabama_kind")
                if kind == "already_taxed":
                    raise Unsupported(f"{name}: some of this money was already taxed by Alabama, or was rolled over from a pension Alabama doesn't tax. The taxable part has to be worked out with the worksheet on page 13 of the booklet.")
                if kind not in KINDS:
                    raise InputError(f"{name}: alabama_kind must be one of {', '.join(KINDS)}, already_taxed. references/states/al.md says which.")
                if kind == "thrift_savings_plan":
                    notes.append(f"Alabama: this return taxes the ${taxed:,} from the Thrift Savings Plan, because it works like a 401(k). Alabama doesn't tax US government retirement benefits, and its booklet doesn't mention this plan. Ask the Alabama Department of Revenue if they'd like to leave it out.")
                if KINDS[kind]:
                    reason = KINDS[kind]
                    exempt[reason] = exempt.get(reason, 0) + taxed
                    taxed = 0
            part = "I" if not taxed else "II" if x["owner"] == "taxpayer" else "III"
            held = dollars(money(x.get(f"{KEY}_withheld")))
            rows[part].append((x, dollars(money(x["box1"])), held, taxed, reason))
            R[f"{part} 8"] += held
            if taxed:
                R[f"{part} 9"] += taxed
        if any(len(x) > ROWS["pension"] for x in rows.values()):
            raise Unsupported(f"More than {ROWS['pension']} retirement payments don't fit on one part of Schedule RS.")
        limit = data["retirement_exclusion"]
        for who, p in fd["people"].items():
            part, born = "II" if who == "taxpayer" else "III", p["_born"].isoformat()
            if born < limit["born_before"]:
                R[f"{part} 10"] = min(R[f"{part} 9"], limit["most"])
            elif born == limit["born_before"] and R[f"{part} 9"]:
                notes.append(f"Alabama: the {who} turned 65 on January 1, {data['year'] + 1}. This return doesn't take the ${limit['most']:,} retirement exclusion, because the state doesn't say if that counts as 65 for {data['year']}.")
            R[f"{part} 11"] = R[f"{part} 9"] - R[f"{part} 10"]
        R["IV 1"], R["IV 2"] = R["II 11"], R["III 11"]
        R["IV 3"] = R["IV 1"] + R["IV 2"]
        R["V 1"], R["V 2"], R["V 3"] = R["I 8"], R["II 8"], R["III 8"]
        R["V 4"] = R["V 1"] + R["V 2"] + R["V 3"]
        return R, rows, exempt

    # ------------------------------------------------ adjustments, page 2, Part II

    def adjustments(self, ret, fd, q, pay, total, status, data, notes):
        people, J = fd["people"], {}
        J["II 8"] = min(self.amount(q, "college_savings", "It's what they put into Alabama College Counts 529 or the PACT program this year."), by_status(data["college_savings_limit"], status))
        J["II 15"] = sum(self.by_person(q, "able_savings", people, "It's what went into an Alabama ABLE account this year.", data["able_limit"]).values())
        r = data["storm_retrofit"]
        J["II 10"] = min(percent(self.amount(q, "storm_retrofit_cost", "It's the cost of making their home stand up to wind or flood damage, if they have the certificate for it."), r["percent"]), r["most"])
        J["II 12"] = sum(x["13"] for x in fd["hsa"].values())
        health, r = self.by_person(q, "health_premiums_at_small_employer", people, "It's health insurance at a job with fewer than 25 employees, paid from their pay after tax."), data["small_employer_health"]
        fits = {who: x for who, x in health.items() if max(sum(row[1] for row in pay if row[0]["owner"] == who), sum(row[2] + row[3] for row in pay if row[0]["owner"] == who)) <= r["wages"]}
        if total - sum(J.values()) > by_status(r["income"], status):
            fits = {}
        J["II 9"] = sum(fits.values())
        if fits != health:
            notes.append(f"Alabama: some health premiums at a small employer aren't deducted. It's only for people paid ${r['wages']:,} or less, with Alabama income of ${by_status(r['income'], status):,} or less. They can count as medical expenses instead.")
        given = ret["adjustments"].get("ira") or {}
        if any(money(p.get("traditional")) for p in given.values()):
            try:
                income.ira_deduction(ret["adjustments"], people, fd["status"], total - sum(J.values()), fd["earned"], fd["data"])
            except Unsupported:
                raise Unsupported("Alabama tests the IRA deduction against its own income (booklet, page 16). There, only part of the IRA contribution is deductible, and this skill doesn't work that out yet.")
            J["II 1a"], J["II 1b"] = (dollars(money((given.get(who) or {}).get("traditional"))) for who in ("taxpayer", "spouse"))
        J["II 16"] = sum(J.values())
        return J

    # ------------------------------------------------ deductions

    def costs(self, q, key, why):
        rows = q.get(key)
        if not isinstance(rows, list) or not all(isinstance(x, dict) for x in rows):
            raise InputError(f"{KEY}.{key} must be a list like [{{\"what\": \"Union dues\", \"amount\": 300}}], or [] if none. {why}")
        for i, x in enumerate(rows, 1):
            if not x.get("what") or x.get("amount") is None:
                raise InputError(f"{KEY}.{key} #{i} needs what and amount.")
        return dollars(sum((money(x["amount"], f"{KEY}.{key} #{i}") for i, x in enumerate(rows, 1)), D(0)))

    def car_loans(self, ret, agi, status, data):
        """(interest on each loan, the worksheet on page 31)"""
        loans, r = (ret.get("extra_deductions") or {}).get("car_loans") or [], data["car_loan"]
        if not loans:
            return [], {}
        for i, x in enumerate(loans, 1):
            bought = x.get("alabama_bought")
            if bought is None or day(bought, f"car_loans #{i}: alabama_bought").year < data["year"]:
                raise InputError(f"car_loans #{i}: alabama_bought must be the day they bought the vehicle, like {data['year']}-03-10. A loan from before {data['year']} doesn't count, so leave that one out.")
        paid = [dollars(money(x.get("interest"))) for x in loans]
        C = {"1": sum(paid), "2": min(sum(paid), r["most"]), "3": agi, "4": by_status(r["starts_at"], status)}
        C["5"] = max(0, agi - C["4"])
        C["6"] = -(-C["5"] // r["step"])
        C["7"] = C["6"] * r["less"]
        C["8"] = max(0, C["2"] - C["7"])
        return paid, C

    def schedule_a(self, ret, fd, q, agi, status, data, notes):
        if not flag(q, "all_deductions_listed", KEY):
            raise InputError(f"{KEY}.all_deductions_listed is false. Alabama counts the Social Security and Medicare tax taken from their pay as an itemized deduction, so many people itemize there and not on the federal return. "
                             "Add every medical bill, property tax, mortgage interest and gift to itemized_deductions, then make this true.")
        f, rules, A = fd["sa"], fd["data"]["schedule_a"], {}
        premiums = self.amount(q, "long_term_care_premiums", "It's everything they paid for long-term care insurance.")
        inside = min(f["1"], self.amount(q, "long_term_care_in_medical_expenses", "It's how much of those premiums is already in itemized_deductions.medical_expenses.")) if premiums else 0
        A["1"], A["26"] = f["1"] - inside, premiums
        if A["1"]:
            A["2"], A["3"] = agi, percent(max(0, agi), data["medical_floor_percent"])
        A["4"] = max(0, A["1"] - A.get("3", 0))
        # Page 19: Social Security tax over the yearly most is a credit on the federal return, and so is the extra 0.9% Medicare tax that was withheld.
        back, extra = (fd["s3"] or {}).get("11", 0), fd["f1040"]["25c"]
        fica = dollars(sum((money(w.get("box4")) + money(w.get("box6")) for w in fd["w2s"]), D(0)))
        A["5"] = f["5b"]
        A["6"] = max(0, fica - back - extra) + self.amount(q, "self_employment_tax_paid", f"It's federal self-employment tax they paid during {data['year']} for {data['year'] - 1} or earlier years.")
        A["7"] = self.amount(q, "railroad_tier_1_tax", "It's Tier 1 railroad retirement tax from box 14 of the W-2.")
        local = dollars(sum((money(row.get("local_tax")) for w in fd["w2s"] for row in w.get("state") or []), D(0)))
        A["8"] = f["5c"] + local
        A["9"] = A["5"] + A["6"] + A["7"] + A["8"]
        A["10a"], A["12"] = f["8a"], f["8c"]
        paid, C = self.car_loans(ret, agi, status, data)
        A["11a"], A["11b"], A["11c"] = (paid + [0, 0])[0], (paid + [0, 0])[1], C.get("8", 0)
        A["14"] = A["10a"] + A["11c"] + A["12"]
        A["15"], A["16"] = f["11"], f["12"]
        most = percent(max(0, agi), rules["charity_unlimited_percent"])
        A["18"] = min(A["15"] + A["16"], most)
        A["20"], A["21"] = self.costs(q, "job_expenses", "It's what they spent for a job and didn't get back, like union dues, tools and uniforms."), self.costs(q, "tax_and_investment_costs", "It's things like tax preparation and a safe deposit box.")
        A["22"] = A["20"] + A["21"]
        if A["22"]:
            A["23"] = percent(max(0, agi), data["job_costs_floor_percent"])
        A["24"] = max(0, A["22"] - A.get("23", 0))
        A["27"] = sum(A[k] for k in ("4", "9", "14", "18", "24", "26"))
        if A["27"] > standard_deduction(agi, status, data):
            if A["5"] + f["5c"] > rules["salt_cap"]:
                raise Unsupported(f"Their property tax is over the federal limit of ${rules['salt_cap']:,}. Alabama uses that limit with its own income, and this skill doesn't work that out.")
            if extra:
                notes.append(f"Alabama: ${extra:,} of extra Medicare tax that was withheld isn't counted with FICA on Schedule A, line 6, because it's credited on the federal return.")
            if A["15"] + A["16"] > most:
                notes.append(f"Alabama: ${A['15'] + A['16'] - most:,} of their gifts isn't on this return. Gifts over {rules['charity_unlimited_percent']}% of Alabama income may be limited. IRS Publication 526 has the limits, and gifts to churches and public charities usually have a higher one. If all of it counts, line 18 can be bigger.")
        return A, C, {"fica": fica - back - extra, "local": local, "property": f["5c"]}

    def federal_tax(self, fd, notes):
        """The worksheet on page 31. Self-employment tax, the extra Medicare tax and penalties aren't part of it."""
        F, W = fd["f1040"], {}
        W["1"], W["2"] = F["22"], (fd["s8960"] or {}).get("17", 0)
        W["3"], W["4a"], W["4b"], W["4c"] = W["1"] + W["2"], F["27a"], F["28"], F["29"]
        W["5"] = W["4a"] + W["4b"] + W["4c"]
        W["6"] = max(0, W["3"] - W["5"])
        if (fd["s3"] or {}).get("9") and W["6"]:
            notes.append("Alabama: the federal tax deduction follows the state's worksheet, which doesn't take off the Marketplace insurance credit. A state rule (810-3-15-.20) says every credit paid as a refund comes off, so the state could ask about it.")
        return W

    # ------------------------------------------------ Form 40

    def compute(self, ret, fd, q, data, notes):
        F, s1 = fd["f1040"], fd["s1"] or {}
        self.stop_on(q, exempt_pay_in_box_16="Box 16 of a W-2 has pay that Alabama doesn't tax. Ask the employer for a corrected W-2 first (booklet, page 7).",
                     irs_changed_another_year="A change to an earlier year's federal tax can add to this year's federal tax deduction, or to income. This skill doesn't do that yet.",
                     taxed_by_another_state="Another state or a foreign country taxed some of their income, so the return needs Schedule CR or OC. This skill doesn't do that yet.",
                     other_dependents="They may have an Alabama dependent who isn't on the federal return. This skill can't add one yet.",
                     other_itemized_deductions="They have a deduction that needs a line of Alabama's Schedule A this skill doesn't do yet.",
                     other_adjustments="They have income or an adjustment that needs a part of Form 40 this skill doesn't do yet.",
                     other_credits="They have an Alabama credit (Schedule OC), which this skill doesn't do yet.")
        if fd["status"] == "mfj":
            self.stop_on(q, spouse_lives_elsewhere="One spouse lives in another state, so Alabama doesn't take a joint return from them (booklet, page 6). This skill doesn't do separate returns.")
        if s1.get("8f"):
            raise Unsupported("Money from a health savings account that didn't pay for medical care is taxed on the federal return. Alabama's booklet doesn't say what to do with it.")
        status, deps = self.filing_status(ret, fd, q, notes), self.dependents(ret, fd)
        L, pay = dict.fromkeys(LABELS[FORM], 0), self.pay(fd)
        R, rs_rows, exempt = self.retirement(ret, fd, data, notes)
        other_held = sum(dollars(x[4]) for x in self.payers(ret, fd["people"]) if x[0] != "R")
        W = {"16": sum(r[4] for r in pay), "17": R["V 4"] + other_held, "18 H": sum(r[1] for r in pay), "18 I": sum(r[2] for r in pay), "18 J": sum(r[3] for r in pay)}
        W["18 G"] = W["16"] + W["17"]
        L["5a"] = L["22"] = W["18 G"]
        L["5b"] = W["18 I"] + W["18 J"]
        B, b_rows, b_needed = self.interest(ret, fd, q, data)
        L["6"] = B["3"]
        L["I 2"], (L["I 3"], d_rows), L["I 4"], L["I 7"] = sum(c["31"] for c in fd["sc"]), self.sales(ret, fd, notes), R["IV 3"], F["1e"] + s1.get("8v", 0)
        L["7"] = L["I 8"] = L["I 2"] + L["I 3"] + L["I 4"] + L["I 7"]
        L["8"] = L["5b"] + L["6"] + L["7"]
        L.update(self.adjustments(ret, fd, q, pay, L["8"], status, data, notes))
        L["9"] = L["II 16"]
        L["10"] = L["8"] - L["9"]
        if L["10"] > fd["data"]["max_agi_supported"]:
            raise Unsupported(f"Alabama income over ${fd['data']['max_agi_supported']:,} brings in extra federal limits this skill doesn't handle.")
        A, C, parts = self.schedule_a(ret, fd, q, L["10"], status, data, notes)
        standard = standard_deduction(L["10"], status, data)
        if A["27"] <= standard:
            A = C = {}
        L["11"] = A.get("27", standard)
        X = self.federal_tax(fd, notes)
        d = data["dependent_exemption"]
        L["III 1"], L["III 2"] = len(deps), len(deps) * up_to(d["rows"], L["10"], d["above"])
        L["12"], L["13"], L["14"] = X["6"], data["personal_exemption"][status], L["III 2"]
        L["15"] = L["11"] + L["12"] + L["13"] + L["14"]
        L["16"] = L["10"] - L["15"]
        L["17"] = L["18"] = income_tax(L["16"], status, data)
        bought = q.get("untaxed_purchases")
        if not isinstance(bought, dict) or set(bought) - set(PURCHASES) - {"document"}:
            raise InputError(f"{KEY}.untaxed_purchases must say what they spent on things bought without sales tax, by kind: {', '.join(PURCHASES)}. Use {{}} if none.")
        U = use_tax(bought, data)
        L["19"] = U["6"]
        L["21"] = L["18"] + L["19"]
        L["23"] = self.estimated(ret) + self.extension(q) + self.last_years_credit(q, f"It's the amount applied to {data['year']} estimated tax on last year's Form 40.")
        L["27"] = L["29"] = L["22"] + L["23"]
        L["30"] = max(0, L["21"] - L["29"])
        L["32"] = L["35"] = max(0, L["29"] - L["21"])
        L["IV 4 AGI"], L["IV 4 taxable"] = F["11a"], F["15"]

        if bool(A) != bool(fd["itemized"]):
            notes.append("Alabama: they itemize there and take the standard deduction on the federal return. That's allowed, and common, because Alabama counts Social Security and Medicare tax." if A else "Alabama: they itemize on the federal return and take the standard deduction there. That's allowed.")
        r = data["underpayment"]
        if L["30"] >= r["from"] and L["27"] * 100 < L["21"] * r["paid_percent"]:
            notes.append("Alabama may charge a penalty for paying too little during the year. Line 31 is left out, and the state sends a bill if there's any. There's none if what they paid is at least last year's tax. Form 2210AL works it out.")
        if any(c.get("30") for c in fd["sc"]):
            notes.append("Alabama: the home office deduction is the federal amount. Alabama doesn't have the federal limits, so the state may allow more (booklet, page 13).")
        if fd["sc"]:
            notes.append(f"Alabama: self-employment tax they pay for {data['year']} can't be deducted until the year they pay it. If they pay it in {data['year'] + 1}, keep the amount for next year's Alabama Schedule A.")
        if L["10"] < 0:
            notes.append("Alabama: income is below zero, so they may have a loss to use in another year. Form NOL-85 works that out, and this skill doesn't do it.")
        if status == "mfj" and sum(any(r[0]["owner"] == who and r[2] + r[3] for r in pay) for who in fd["people"]) == 2:
            notes.append("Alabama lets a couple file two separate state returns, even with a joint federal return. That's sometimes a little cheaper when one of them earns much less. This skill only does the joint one.")

        values = {FORM: L, A_FORM: A, B_FORM: B if b_needed else {}, D_FORM: {"1": L["I 3"]} if d_rows else {}, W_FORM: W, DS_FORM: {"1b": len(deps)} if deps or status == "hoh" else {}, ATP: {"1": U["6"], "3": U["6"]},
                  RS: R if ret["retirement_income"] else {}, FED_TAX: X, CAR: C, USE: U if U["6"] else {}}
        cover = [("Alabama income (line 8)", L["8"])]
        cover += [("Adjustments (line 9)", -L["9"])] if L["9"] else []
        cover += [(("Itemized" if A else "Standard") + " deduction (line 11)", -L["11"]), ("Federal tax deduction (line 12)", -L["12"]), ("Exemptions (lines 13 and 14)", -(L["13"] + L["14"])), ("Taxable income (line 16)", L["16"]), ("Tax (line 17)", L["17"])]
        cover += [(name, x) for name, x in (("Use tax (line 19)", L["19"]), ("Alabama tax withheld (line 22)", L["22"]), ("Other payments (line 23)", L["23"])) if x]
        st = {"refund": L["35"], "owed": L["30"], "cover": cover, "sheets": line_sheets(LABELS, values, ALWAYS), "status": status}
        left_out = {**exempt, "Social Security": F["6b"], "Unemployment": s1.get("7", 0), "Pay Alabama doesn't tax": left_out_pay(pay)}
        if not b_needed:
            left_out["US government interest"] = sum(r[1] for r in b_rows["interest"][:len(fd["interest"])]) + b_rows["government"]
        rows = {"pay": pay, "b": b_rows if b_needed else None, "d": d_rows, "rs": rs_rows, "deps": deps, "other": [("child care benefits from work", F["1e"]), ("crypto rewards", s1.get("8v", 0))], "left_out": {k: x for k, x in left_out.items() if x}}
        return dict(st, fill_in=self.fill_in(ret, fd, q, st, rows, parts if A else {}))

    # ------------------------------------------------ paper

    def forms(self, ret, fd, st, private, folder):
        """Page 8: pages 1 and 2 of the federal return and Schedule 1. Page 13: federal Schedule C."""
        return [(FEDERAL_COPY, None)]

    def fill_in(self, ret, fd, q, st, rows, parts):
        year, sheets, people, status = ret["tax_year"], st["sheets"], fd["people"], st["status"]

        def usd(x):
            return f"{x:,}"
        out = [("Yellow boxes fill themselves.", "Check them against this list. If one is different, look for a number that's missing or in the wrong box."),
               "Use whole dollars, and a minus sign for a number below zero.",
               "Form 40, page 1: names, Social Security numbers, address and phone.",
               f"Form 40, filing status: box {BOX[status]}."]
        if status == "hoh":
            h = q["head_of_family"]
            out.append(f"Schedule HOF: {h['person']}, the Social Security number, and {h['relationship']}. Home: {h['home']}. Lived with you: {'yes' if h['lived_with_them'] else 'no'}. Paid more than half of the support: {'yes' if h['paid_over_half_support'] else 'no'}. "
                       + ("Married, divorced or separated: yes, and fill in the dates." if h["ever_married"] else "Married, divorced or separated: no."))
        out += [f"Schedule DS: {d['first']} {d['last']}, the Social Security number, {d['relationship']}, and yes for more than half of the support." for d in rows["deps"]]
        for w, whole, here, other, held in rows["pay"]:
            code = "AL" if here or held else "OS"
            out.append(f"Schedule W-2, one row: {people[w['owner']]['first']}'s job at {w['employer']}. Type the Social Security number, the employer's numbers from boxes b and 15, and state {code}. Column G: {usd(held)}. H: {usd(whole)}. I: {usd(here)}. J: {usd(other)}.")
        if rows["b"]:
            out += [f"Schedule B, interest: {name}. Column A: {usd(a)}. Column B: {usd(b)}." for name, a, b in rows["b"]["interest"]]
            out += [f"Schedule B, dividends: {name}. Column B: {usd(x)}." for name, x in rows["b"]["dividends"]]
            if rows["b"]["government"]:
                out.append(f"Schedule B, dividends: take {usd(rows['b']['government'])} off the funds that hold US government bonds. That part is on the interest rows, in column A.")
        elif "6" in sheets[FORM]:
            out.append("Schedule B isn't required for this little interest. If line 6 is yellow on your screen, list each payer on Schedule B instead.")
        out += [f"Schedule D, one row: {name}. Column (d), amount received: {usd(got)}. Column (f), cost: {usd(cost)}. The dates can be Various." for name, got, cost in rows["d"]]
        for part, what in (("I", "exempt"), ("II", "the first person's"), ("III", "the spouse's")):
            for x, gross, held, taxed, reason in rows["rs"][part]:
                out.append(f"Schedule RS, Part {part} ({what}): {x['payer']}. Type the payer's number{', check IRA' if x['kind'] == 'ira' else ''}, code {str(x['code']).upper()}. Column E: {usd(gross)}. H: {usd(held)}. " + (f"I: {usd(taxed)}." if taxed else f"I, reason: {reason}."))
        for part in ("II", "III"):
            if f"{part} 9" in sheets.get(RS, {}):
                out.append(f"Schedule RS, Part {part}, line 10: {'Yes' if f'{part} 10' in sheets[RS] else 'No'}.")
        out += [f"Form 40, page 2, Part I, line 7: write \"{what}\"." for what, x in rows["other"] if x]
        out.append(f"Form 40, line 11: check box {'a, Itemized Deductions' if A_FORM in sheets else 'b, Standard Deduction'}.")
        if parts:
            out.append(f"Schedule A, line 6: {usd(parts['fica'])} is Social Security and Medicare tax from the W-2s." if parts["fica"] else "Schedule A, line 6: only self-employment tax.")
            if parts["local"] or parts["property"]:
                out.append(f"Schedule A, line 8: list " + " and ".join(f"{t} {usd(parts[k])}" for t, k in (("personal property tax", "property"), ("city or county tax on pay", "local")) if parts[k]) + ".")
            for line, key in (("20", "job_expenses"), ("21", "tax_and_investment_costs")):
                if q[key]:
                    out.append(f"Schedule A, line {line}: list " + ", ".join(f"{x['what']} {usd(dollars(money(x['amount'])))}" for x in q[key]) + ".")
            for tag, x in zip("ab", (ret.get("extra_deductions") or {}).get("car_loans") or []):
                out.append(f"Schedule A, line 11{tag}: bought {day(x['alabama_bought'], 'alabama_bought').strftime('%m/%d/%Y')}, VIN {x['vin'].upper()}.")
        if "19" not in sheets[FORM]:
            out.append("Schedule ATP, Part I, line 1: check the box that says no use tax is due.")
        out += ["Form 40, page 2, Part IV: check Full Year. Say if you filed an Alabama return for " + str(year - 1) + ", and give your employers' names and addresses.",
                "Form 40, page 2, Part IV, line 5: " + ("Yes. " + ". ".join(f"{k}: {usd(x)}" for k, x in rows["left_out"].items()) + ". There are only two rows, so put the rest together in the second one." if len(rows["left_out"]) > 2 else "Yes. " + ". ".join(f"{k}: {usd(x)}" for k, x in rows["left_out"].items()) + "." if rows["left_out"] else "No."),
                "Form 40, page 2: driver's license, phone and occupation for each person."]
        return out

    def filing(self, ret, fd, st, private):
        year, owed, back = ret["tax_year"], st["owed"], st["refund"]
        attach = [("Staple the state copy of each W-2 and 1099", "to the front of Form 40, on the left where the form says to. Send every one that shows Alabama tax withheld, and every 1099-R."),
                  ("Add your federal return.", "Alabama needs pages 1 and 2, plus Schedule 1 and Schedule C if you have them.")]
        return {
            "sign": "Form 40, page 2", "fill_in": st["fill_in"],
            "warning": "Download the form first and open it with Adobe Reader, which is free. It doesn't work in a browser or in Preview. All the schedules are inside the same file.",
            "print": "Use the green Print button on the form, because the normal print menu gives blank pages. Schedule W-2 only prints sideways. Print only the pages you filled in, on plain white letter paper.",
            "write": [("Don't write anything on the forms by hand except your signature.", "The barcode only has what you typed. Sign in black ink, because Alabama doesn't take other colors.")],
            "attach": attach, "stack": "Put your name and Social Security number on any extra page, and put those last." + (" The check and Form 40V go in loose." if owed else ""),
            "pay": f"You can pay from a bank account for free at myalabamataxes.alabama.gov. Then you don't need a voucher. To pay by mail, get Form 40V at revenue.alabama.gov/forms. Make the check out to \"Alabama Department of Revenue\". Write your Social Security number, phone number and \"{year} Form 40\" on it. "
                   "Put the check and Form 40V in the envelope loose. After the due date the state adds interest and 1% a month.",
            "address": st["data"]["mail"]["refund" if back else "payment" if owed else "neither"],
            "address_from": (f"{year + 2}-01-01", st["data"]["mail"]["prior_year"]),      # the booklet doesn't say which day a year becomes a prior one
            "online": "You can file online for free at myalabamataxes.alabama.gov and type in these same numbers there."
                      + (" For direct deposit on a paper return, type your bank details into the state's form if it asks for them. Otherwise the refund comes as a check." if back else ""),
        }


def left_out_pay(pay):
    """Pay on the federal return that isn't on Alabama's, like exempt overtime. Pay that only Alabama taxes doesn't make up for it."""
    return sum(max(0, whole - here - other) for _, whole, here, other, _ in pay)
