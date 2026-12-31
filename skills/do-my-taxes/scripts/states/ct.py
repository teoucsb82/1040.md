"""Connecticut, full-year residents: Form CT-1040 with Schedules 1, 3 and 4, CT-1040WH, CT-IT Credit, CT-EITC and CT-Dependent.

The blank forms aren't locked, but they have no boxes to fill in, and the state's specification for returns made by software (TPG-140) wants barcodes and a vendor number that this skill doesn't have.
So the packet lists what to write on each line of the state's own forms."""
from decimal import Decimal as D

from common import InputError, Unsupported, by_status, day, dollars, flag, money
from states.base import State, line_sheets, percent, up_to

KEY = "connecticut"
KINDS = ("pension", "teachers", "military", "railroad", "not_a_pension")
PURCHASES = {"computer_services": "69a", "general": "69b", "luxury": "69c", "boats": "69d"}
RELATIONSHIPS = {1: ("son", "daughter", "child", "stepson", "stepdaughter", "stepchild", "adopted son", "adopted daughter", "adopted child"), 2: ("niece", "nephew"), 3: ("grandson", "granddaughter", "grandchild"),
                 4: ("foster son", "foster daughter", "foster child")}
STATUS = {"single": "Single", "mfj": "Married filing jointly", "hoh": "Head of household", "qss": "Qualifying surviving spouse"}
FORM, MORE_W2S, IT, EITC, DEPENDENT = "Form CT-1040", "Supplemental Schedule CT-1040WH", "Schedule CT-IT Credit", "Schedule CT-EITC", "Schedule CT-Dependent"
TAX, BENEFITS, PENSIONS = "Tax Calculation Schedule", "Social Security Benefit Adjustment Worksheet", "Pension and Annuity Worksheet"

LABELS = {
    "1": "Federal adjusted gross income", "2": "Additions, from line 38", "3": "Lines 1 and 2", "4": "Subtractions, from line 50", "5": "Connecticut adjusted gross income", "6": "Income tax", "8": "Line 6 minus line 7", "10": "Lines 8 and 9",
    "11": "Property tax credit, from line 68", "12": "Line 10 minus line 11", "13": "Credits, from Schedule CT-IT Credit", "14": "Connecticut income tax", "15": "Use tax, from line 69", "16": "Lines 14 and 15", "17": "Line 16 again",
    **{f"18{row} {col}": "" for row in "abcde" for col in "BC"}, "18f": "Withheld, from Supplemental Schedule CT-1040WH", "18": "Total Connecticut tax withheld", "19": "Estimated tax payments and last year's credit", "20": "Paid with Form CT-1040 EXT",
    "20a": "Earned income tax credit, from Schedule CT-EITC", "21": "Total payments and refundable credits", "22": "Overpayment", "25": "Refund", "26": "Tax due", "30": "Total amount due",
    "31": "Interest from other states' bonds", "32": "Fund dividends from other states' bonds", "38": "Total additions", "39": "US government interest", "40": "Fund dividends from US government bonds", "41": "Social Security benefit adjustment",
    "42": "State and local income tax refunds", "43": "Railroad retirement", "44": "Military retirement pay", "45": "50% of Connecticut teachers' retirement pay", "48": "CHET college savings", "48b": "Pension, annuity and IRA income", "48d": "ABLE account",
    "50": "Total subtractions", "60": "Property tax on the home", "61": "Property tax on auto 1", "62": "Property tax on auto 2", "63": "Total property tax paid", "64": "Most the credit can be (already printed)", "65": "Line 63 or line 64, whichever is less",
    "66": "Decimal from the Property Tax Credit Table", "67": "Line 65 times line 66", "68": "Line 65 minus line 67", "69a": "Use tax at 1%", "69b": "Use tax at 6.35%", "69c": "Use tax at 7.75%", "69d": "Use tax at 2.99%", "69": "Individual use tax",
}
ALWAYS = ("1", "3", "5", "6", "8", "10", "12", "14", "15", "16", "17", "18", "21", "69")      # written even when they're zero
OTHER_LABELS = {
    IT: {"1 A": "Income tax liability, from Form CT-1040, line 12", "4 C": "Birth of a stillborn child: 2025 amount earned", "4 D": "Birth of a stillborn child: applied to 2025", "10 D": "Total credits"},
    EITC: {**{f"{line} C": "" for line in ("6a", "6b", "6c", "7a", "7b", "7c")}, "8": "Federal earned income credit", "10": "40% of line 8", "15a": "Extra amount for a qualifying child", "16": "Connecticut earned income tax credit"},
    DEPENDENT: {"3": "Total number of dependents"},
    TAX: {"1": "Connecticut adjusted gross income", "2": "Exemption (Table A)", "3": "Connecticut taxable income", "4": "First tax (Table B)", "5": "2% rate phase-out (Table C)", "6": "Tax recapture (Table D)", "7": "Lines 4, 5 and 6",
          "8": "Personal tax credit decimal (Table E)", "9": "Line 7 times line 8", "10": "Connecticut income tax"},
    BENEFITS: {"A": "Total benefits (federal worksheet, line 1)", "B": "Federal worksheet, line 9", "C": "Line A or line B, whichever is less", "D": "25% of line C", "E": "Taxable benefits", "F": "Line E minus line D"},
    PENSIONS: {"1": "Federal adjusted gross income", "2": "75% of IRA money, plus pensions", "3": "Decimal from the phase-out table", "4": "Line 2 times line 3"},
}


def decimal(percent_):
    """15 is ".15", the way the tables print it. 2.5 is ".025"."""
    x = f"{D(str(percent_)) / 100:.2f}" if D(str(percent_)) % 1 == 0 else str((D(str(percent_)) / 100).normalize())
    return x if x.startswith("1") else x[1:]


def bracket_tax(taxable, rows):
    """Table B. Each row is [over, the tax there, percent above it]."""
    over, tax, rate = [r for r in rows if taxable > r[0] or not r[0]][-1]
    return dollars(tax + D(taxable - over) * D(str(rate)) / 100)


def income_tax(agi, status, data):
    """The Tax Calculation Schedule, line by line."""
    T = {"1": agi, "2": up_to(data["exemption"][status], agi, 0)}
    T["3"] = max(0, agi - T["2"])
    T["4"] = bracket_tax(T["3"], data["brackets"][status])
    T["5"] = up_to(data["low_rate_add_back"][status], agi, data["low_rate_add_back_most"][status])
    T["6"] = up_to(data["recapture"][status], agi, data["recapture_most"][status])
    T["7"] = T["4"] + T["5"] + T["6"]
    credit = up_to(data["personal_credit_percent"][status], agi, 0)
    T["8"], T["9"] = decimal(credit), percent(T["7"], credit)
    T["10"] = T["7"] - T["9"]
    return T


def relationship(word):
    """Connecticut's code from 1 to 5. Anyone not on its list is 5, other."""
    word = " ".join(str(word).lower().replace("-", " ").split()).replace("step ", "step")
    return next((code for code, words in RELATIONSHIPS.items() if word in words), 5)


class Connecticut(State):
    CODE, NAME, KEY, AGENCY = "CT", "Connecticut", KEY, "Connecticut Department of Revenue Services"
    PRINTS = False
    BY_HAND = True
    WHY_NO_FORMS = "the state's forms have no boxes to type in"
    OPTIONAL = ("extension_payment", "stillborn_certificates")
    WANTS_EMPLOYER_IDS = False

    # ------------------------------------------------ Schedule 1

    def retirement(self, ret, F, status, data):
        """Lines 43, 44, 45 and 48b, and the worksheet for 48b."""
        got, agi = dict.fromkeys((*KINDS, "ira"), 0), F["11a"]
        for x, name, taxed in self.taxed_retirement(ret, F):
            kind = "ira" if x["kind"] == "ira" else x.get("connecticut_kind")
            if kind not in got:
                raise InputError(f"{name}: connecticut_kind must be one of {', '.join(KINDS)}. references/states/ct.md says which.")
            got[kind] += taxed
        others = percent(got["ira"], data["ira_percent"]) + got["pension"]
        if status == "qss" and others + got["teachers"] and up_to(data["pension_percent"]["mfj"], agi, 0) != up_to(data["pension_percent"]["other"], agi, 0):
            raise Unsupported("Connecticut takes some pension and IRA money off, up to an income limit. Its law and booklet give one limit for single people and one for joint returns, and don't say which a qualifying surviving spouse uses. Ask the state at 860-297-5962.")
        rate = up_to(by_status(data["pension_percent"], status), agi, 0)
        apart = {"45": percent(got["teachers"], data["teachers_percent"]), "48b": percent(others, rate)}
        together = {"45": 0, "48b": percent(others + got["teachers"], rate)}
        S = max(together, apart, key=lambda x: sum(x.values()))       # a teacher's pension can go on either line, but not both
        P = {}
        if others + got["teachers"] and rate and agi >= by_status(data["pension_worksheet_from"], status):
            P = {"1": agi, "2": others + (got["teachers"] if S is together else 0), "3": decimal(rate), "4": S["48b"]}
        return dict(S, **{"43": got["railroad"], "44": got["military"]}), P if P.get("2") else {}

    def benefits(self, ret, fd, status, data):
        """Line 41, the part for line 43, and the worksheet."""
        F, r = fd["f1040"], data["social_security"]
        if not F["6b"] or F["11a"] < by_status(r["full_below"], status):
            return F["6b"], 0, {}
        base = by_status(fd["data"]["social_security"]["base"], status)
        other = F["9"] - F["6b"] + F["2a"] - (F["10"] - (fd["s1"] or {}).get("21", 0))       # the federal worksheet leaves out the student loan deduction
        W = {"A": F["6a"], "B": dollars(D(F["6a"]) / 2 + other - base), "E": F["6b"]}
        W["C"] = min(W["A"], W["B"])
        W["D"] = percent(W["C"], r["percent"])
        W["F"] = max(0, W["E"] - W["D"])
        left = W["E"] - W["F"]
        railroad = {flag(x, "connecticut_railroad", f"ssa_1099 #{i}") for i, x in enumerate(ret["ssa_1099"], 1)} if left else {False}
        if len(railroad) > 1:
            raise Unsupported("They have both Social Security and railroad retirement, and Connecticut taxes part of the first and none of the second. Its worksheet doesn't say how to split them. Ask the state at 860-297-5962.")
        return W["F"], left if railroad == {True} else 0, W

    def savings(self, q, key, status, limit, data, carried=0):
        amount = self.amount(q, key, {"college_savings": "It's what they put in Connecticut's own 529 plan (CHET) this year.", "able_savings": "It's what they put in a Connecticut ABLE account this year."}[key]) + carried
        if status == "qss" and amount > data["savings_limit_in_law"]:
            raise Unsupported(f"Connecticut's booklet lets a qualifying surviving spouse take off up to ${limit:,} of college or ABLE savings. The law only gives that to joint returns, and ${data['savings_limit_in_law']:,} to one person. Ask the state at 860-297-5962.")
        return min(amount, limit), max(0, amount - limit)

    def schedule_1(self, ret, fd, q, status, data, notes):
        F, S = fd["f1040"], {}
        bonds = {True: D(0), False: D(0)}
        for x, name, taxed in self.other_bonds(ret, "It's the part from Connecticut and its towns, or from Puerto Rico, Guam, American Samoa or the US Virgin Islands."):
            if taxed:
                bonds[flag(x, "connecticut_fund", name)] += taxed
        S["31"], S["32"] = dollars(bonds[False]), dollars(bonds[True])
        S["38"] = S["31"] + S["32"]
        S["39"] = dollars(sum((money(x.get("us_treasury")) for x in fd["interest"]), D(0)))
        if fd["dividends"]:
            S["40"] = self.amount(q, "us_government_dividends", "It's the part of fund dividends that came from US government bonds. Only count a fund that had at least half its money in them at the end of every quarter. The fund's yearly tax notice says.")
            if S["40"] > F["3b"]:
                raise InputError(f"{KEY}.us_government_dividends is more than all the dividends.")
        retirement, P = self.retirement(ret, F, status, data)
        S.update(retirement)
        S["41"], more, W = self.benefits(ret, fd, status, data)
        S["43"] += more
        S["42"] = (fd["s1"] or {}).get("1", 0)
        carried = self.amount(q, "college_savings_carried_in", "It's CHET money from the last five years that was over the yearly limit and hasn't been taken off yet.")
        S["48"], left = self.savings(q, "college_savings", status, by_status(data["college_savings_limit"], status), data, carried)
        if left:
            notes.append(f"${left:,} of CHET college savings is over Connecticut's limit for this year. What they put in can be taken off in the next five years, so keep a record of it.")
        S["48d"], _ = self.savings(q, "able_savings", status, by_status(data["able_limit"], status), data)
        S["50"] = sum(S.get(k, 0) for k in ("39", "40", "41", "42", "43", "44", "45", "48", "48b", "48d"))
        return S, W, P

    # ------------------------------------------------ Schedules 3 and 4

    def property_tax(self, q, status, data, year):
        """{line: (the bill, dollars)}"""
        x = q.get("property_tax")
        if not isinstance(x, dict) or set(x) - {"home", "cars"} or not isinstance(x.get("cars") or [], list):
            raise InputError(f"{KEY}.property_tax is missing. It's property tax they paid in {year} to a Connecticut town on their main home and cars: {{\"home\": {{...}}, \"cars\": [...]}}, or {{}} if none. references/states/ct.md shows it.")

        def bill(b, name, what):
            for k in ("town", what):
                if not b.get(k):
                    raise InputError(f"{name}.{k} is missing. Connecticut denies the credit when Schedule 3 isn't complete.")
            if not b.get("dates_paid") or not isinstance(b["dates_paid"], list):
                raise InputError(f"{name}.dates_paid is missing. It's a list of the dates they paid, like [\"{year}-07-15\"].")
            if any(day(d, f"{name}.dates_paid").year != year for d in b["dates_paid"]):
                raise InputError(f"{name}: only tax paid during {year} counts. Take the other payments out.")
            return b, self.amount(b, f"{name.split('.', 1)[1]}.paid", "Leave out interest and fees.")
        out = {"60": bill(x["home"], f"{KEY}.property_tax.home", "address")} if x.get("home") else {}
        cars = sorted((bill(c, f"{KEY}.property_tax.cars #{i}", "car") for i, c in enumerate(x.get("cars") or [], 1)), key=lambda c: -c[1])
        return {**out, **dict(zip(("61", "62"), cars[:by_status(data["property_tax"]["cars"], status)]))}

    def purchases(self, q, data):
        x = q.get("use_tax")
        if x is None or isinstance(x, bool) or not (x == 0 or isinstance(x, list)):
            raise InputError(f"{KEY}.use_tax must be a list of things bought without Connecticut sales tax, like [{{\"kind\": \"general\", \"price\": 200, \"sales_tax_paid\": 0}}]. Use [] if none. Connecticut has no table to estimate it.")
        out = dict.fromkeys(PURCHASES.values(), D(0))
        for i, p in enumerate(x or [], 1):
            name = f"{KEY}.use_tax #{i}"
            if p.get("kind") not in PURCHASES or p.get("price") is None or p.get("sales_tax_paid") is None:
                raise InputError(f"{name} needs kind ({', '.join(PURCHASES)}), price and sales_tax_paid (to another state, 0 if none).")
            tax = money(p["price"], f"{name} price") * D(str(data["use_tax_percent"][p["kind"]])) / 100
            out[PURCHASES[p["kind"]]] += max(D(0), tax - money(p["sales_tax_paid"], f"{name} sales_tax_paid"))
        return {line: dollars(tax) for line, tax in out.items()}

    # ------------------------------------------------ withholding and the earned income credit

    def withholding(self, ret, fd):
        """[(payer, Connecticut income, tax)] in whole dollars, for each form that shows Connecticut tax."""
        rows = [(w["employer"], dollars(wages), dollars(tax)) for w, wages, tax in self.w2s(fd) if tax]
        plans = [(i, x) for i, x in enumerate(ret["retirement_income"], 1) if money(x.get("connecticut_withheld"))]
        for i, x in plans:
            if x.get("connecticut_distribution") is None:
                raise InputError(f"retirement_income #{i}: connecticut_distribution is missing. It's box 16 of the 1099-R. If that's empty, use box 1.")
        plans = iter(plans)
        for kind, _, payer, income, tax in self.payers(ret, fd["people"]):
            rows.append((payer, dollars(money(next(plans)[1]["connecticut_distribution"])) if kind == "R" else income, dollars(tax)))
        if len(rows) > 12:
            raise Unsupported("More than twelve W-2s and 1099s show Connecticut tax, so they need a second Supplemental Schedule CT-1040WH. This skill doesn't do that yet.")
        return rows

    def earned_income(self, fd, withheld, data):
        """Schedule CT-EITC: {line: amount} and {line: whose job or business}."""
        eic, r = fd["eic"], data["earned_income"]
        if not eic["27a"]:
            return {}, {}
        E, names = {"8": eic["27a"], "10": percent(eic["27a"], r["percent"]), "15a": r["with_a_child"] if eic["children"] else 0}, {}
        E["16"] = E["10"] + E["15a"]
        jobs = [] if withheld else [("Wages", w["employer"], dollars(money(w["box1"]))) for w in fd["w2s"]]
        work = [("Business income or loss", c["C"] or c["A"], c["31"]) for c in sorted(fd["sc"] or [], key=lambda c: -abs(c["31"]))]
        for n, items in (("6", jobs), ("7", work)):
            for row, (what, who, x) in zip("abc", items):
                E[f"{n}{row} C"], names[f"{n}{row} C"] = x, f"{what}, {who}"
        return E, names

    # ------------------------------------------------ Form CT-1040

    def compute(self, ret, fd, q, data, notes):
        F, status, year = fd["f1040"], fd["status"], ret["tax_year"]
        self.stop_on(q, taxed_by_another_state="Another state or a city outside Connecticut taxed some of their income, so the return needs Schedule 2 and a copy of that return. This skill doesn't do that yet.",
                     other_adjustments="Something they have needs a line of Connecticut's Schedule 1 that this skill doesn't do yet.",
                     other_credits="They have a Connecticut credit that this skill doesn't do yet.")
        if F["17"] > (fd["s8962"] or {}).get("29", 0):
            raise Unsupported("They owe the federal alternative minimum tax, so Connecticut wants Form CT-6251. This skill doesn't do that yet.")
        L = dict.fromkeys(LABELS, 0)
        S, W, P = self.schedule_1(ret, fd, q, status, data, notes)
        L.update(S)
        L["1"], L["2"], L["4"] = F["11a"], S["38"], S["50"]
        L["3"] = L["1"] + L["2"]
        L["5"] = L["3"] - L["4"]
        T = income_tax(L["5"], status, data)
        L["6"] = L["8"] = L["10"] = T["10"]

        bills, r = self.property_tax(q, status, data, year), data["property_tax"]
        cut = up_to(r["reduced_percent"][status], L["5"], 100)
        if not L["10"] or cut == 100:
            bills = {}
        if bills:
            L.update({line: x for line, (_, x) in bills.items()})
            L["63"], L["64"] = L["60"] + L["61"] + L["62"], r["most"]
            L["65"] = min(L["63"], L["64"])
            L["66"], L["67"] = decimal(cut) if cut else 0, percent(L["65"], cut)
            L["68"] = L["11"] = L["65"] - L["67"]
        L["12"] = max(0, L["10"] - L["11"])
        count, I = q.get("stillborn_certificates") or 0, {}
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise InputError(f"{KEY}.stillborn_certificates must be a number.")
        if count and L["12"]:
            I = {"1 A": L["12"], "4 C": count * data["stillborn_credit"]}
            I["4 D"] = I["10 D"] = L["13"] = min(I["1 A"], I["4 C"])
        L["14"] = L["12"] - L["13"]
        L.update(self.purchases(q, data))
        L["15"] = L["69"] = sum(L[k] for k in PURCHASES.values())
        L["16"] = L["17"] = L["14"] + L["15"]

        rows, H, names = self.withholding(ret, fd), {}, {}
        for row, (payer, income, tax) in zip("abcde", rows):
            L[f"18{row} B"], L[f"18{row} C"] = income, tax
            names.update({f"18{row} B": f"Connecticut income, {payer}", f"18{row} C": f"Connecticut tax withheld, {payer}"})
        more = {}
        if rows[5:]:
            H = {"1": len(rows) - 5}
            more = {"1": "Number of forms on this schedule"}
            for row, (payer, income, tax) in zip("abcdefg", rows[5:]):
                H[f"2{row} B"], H[f"2{row} C"] = income, tax
                more.update({f"2{row} B": f"Connecticut income, {payer}", f"2{row} C": f"Connecticut tax withheld, {payer}"})
            H["3"], more["3"] = sum(tax for *_, tax in rows[5:]), "Total withheld on this schedule"
        L["18f"] = H.get("3", 0)
        L["18"] = sum(tax for *_, tax in rows)
        L["19"], L["20"] = self.estimated(ret) + self.last_years_credit(q, "It's line 23 of last year's Form CT-1040."), self.extension(q)
        E, jobs = self.earned_income(fd, L["18"], data)
        L["20a"] = E.get("16", 0)
        L["21"] = L["18"] + L["19"] + L["20"] + L["20a"]
        L["22"] = L["25"] = max(0, L["21"] - L["17"])
        L["26"] = L["30"] = max(0, L["17"] - L["21"])
        if L["14"] - L["18"] >= data["underpayment_note_from"]:
            notes.append(f"Connecticut may charge interest for paying too little during {year}. Line 29 is left out, and the state sends a bill if there's any. Form CT-2210 works it out.")

        labels = {FORM: {**LABELS, **names}, MORE_W2S: more, **OTHER_LABELS, EITC: {**OTHER_LABELS[EITC], **jobs}}
        values = {FORM: L, MORE_W2S: H, IT: I, EITC: E, DEPENDENT: {"3": len(fd["deps"])}, TAX: T, BENEFITS: W, PENSIONS: P}
        always = {FORM: ALWAYS + tuple(names) + (("66",) if bills else ()), MORE_W2S: tuple(H), EITC: tuple(jobs), TAX: tuple(T), BENEFITS: tuple(W), PENSIONS: tuple(P)}
        cover = [("Federal adjusted gross income (line 1)", L["1"])]
        cover += [(name, x) for name, x in (("Additions (line 2)", L["2"]), ("Income Connecticut doesn't tax (line 4)", -L["4"])) if x]
        cover += [("Connecticut adjusted gross income (line 5)", L["5"]), ("Income tax (line 6)", L["6"])]
        cover += [(name, x) for name, x in (("Property tax credit (line 11)", -min(L["10"], L["11"])), ("Other credits (line 13)", -L["13"]), ("Use tax (line 15)", L["15"]), ("Connecticut tax withheld (line 18)", L["18"]),
                                            ("Other payments (lines 19 and 20)", L["19"] + L["20"]), ("Earned income tax credit (line 20a)", L["20a"])) if x]
        return {"refund": L["25"], "owed": L["30"], "cover": cover, "sheets": line_sheets(labels, values, always), "L": L, "T": T, "bills": bills}

    # ------------------------------------------------ paper

    def fill_in(self, ret, fd, st):
        L, year, sheets, a = st["L"], ret["tax_year"], st["sheets"], ret["address"]
        out = ["Write in whole dollars. Put a minus sign in front of a number below zero.",
               "Write the Social Security number at the top of every page and every schedule.",
               f"Filing status, page 1: {STATUS[fd['status']]}." + (" Leave the spouse's name and number blank." if fd["status"] == "qss" else ""),
               f"Name and address, page 1. The country code is USA. If {a['city']} isn't the town you live in, fill in the line for the town too."]
        if fd["deps"]:
            out.append("Page 1: check the box for Schedule CT-Dependent.")
        out.append("Page 1, health coverage: checking that box is a choice. It lets the state share your details with Access Health CT.")
        if L["18"]:
            out.append("Lines 18a to 18e, column A: the federal ID number of each employer or payer. It's box b of a W-2. The state takes away the withholding if it's missing." + (" The extra schedule needs them too." if MORE_W2S in sheets else ""))
        for line, (bill, _) in st["bills"].items():
            dates = ", ".join(day(d, "date").strftime("%m%d%Y") for d in bill["dates_paid"])
            out.append(f"Line {line}: {bill['town']}; {bill.get('address') if line == '60' else bill.get('car')}; paid {dates}.")
        if IT in sheets:
            out.append("Schedule CT-IT Credit: letters after a line number are its columns. Write the names at the top.")
        if EITC in sheets:
            kids = fd["eic"]["children"]
            out += [f"Schedule CT-EITC: line 1 Yes, line 2 No, line 3 No, line 4 {'Yes' if kids else 'No'}, line 11 No" + (", line 15a Yes." if kids else ", line 15a No."),
                    f"Schedule CT-EITC: line 6 {'Yes' if '6a C' in sheets[EITC] else 'No'}, line 7 {'Yes' if '7a C' in sheets[EITC] else 'No'}." + (" Columns A and B are the federal and state ID numbers, from the W-2 or the business's own. A business with no federal number uses your Social Security number." if {"6a C", "7a C"} & set(sheets[EITC]) else "")]
            out += [f"Schedule CT-EITC, Child {i}: {k['first']} {k['last']}, born {k['_born'].year}, code {relationship(k['relationship'])}, {k['months_lived_with_you']} months. Check the student or disabled box if it's checked on federal Schedule EIC."
                    for i, k in enumerate(kids, 1)]
        if fd["deps"]:
            out.append("Schedule CT-Dependent: line 1 Yes.")
            out += [f"Schedule CT-Dependent: {d['first']} {d['last']}, {d['_born'].strftime('%m-%d-%Y')}, code {relationship(d['relationship'])}, and the Social Security number." for d in fd["deps"]]
        return out

    def filing(self, ret, fd, st, private):
        owed, year = st["owed"], ret["tax_year"]
        write = [("Write everything by hand in blue or black ink.", "The state doesn't take pencil or other colors.")]
        if st["refund"]:
            write.append(("For direct deposit,", "fill in lines 25a to 25d on page 2. The state sends a check to anyone filing in Connecticut for the first time."))
        return {
            "sign": "Form CT-1040, page 2", "ssn_where": "They go on every page.", "fill_in": self.fill_in(ret, fd, st), "write": write,
            "attach": [("Don't send W-2s, 1099s or the federal return.", "Keep them, because the state may ask."), ("Send all four pages of Form CT-1040,", "even the ones with nothing on them.")],
            "stack": "Use a paper clip. Don't use staples." + (" The check goes in front." if owed else ""),
            "pay": f"You can pay for free at portal.ct.gov/DRS-myconneCT. To pay by mail, make a check out to \"Commissioner of Revenue Services\" and write \"{year} Form CT-1040\" on it. After the due date the state adds a 10% penalty and 1% for each month or part of a month. "
                   "Lines 27 and 28 are for those, and this packet leaves them out.",
            "address": st["data"]["mail"]["payment" if owed else "refund"],
            "online": "Many people can file this return for free at portal.ct.gov/DRS-myconneCT instead. The line numbers here are for the paper form.",
        }
