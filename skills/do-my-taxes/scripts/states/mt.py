"""Montana, full-year residents: Form 2 with Schedule I, Schedule 2EC, Worksheets A and B, Form WMRE and the payment voucher.

The state locks its blank forms, so the packet lists what to type on each line. Montana starts from federal taxable income, without the business income deduction,
and taxes long-term gains at their own rates. The law changed in 2025, but the new rates and the bigger earned income credit only start with 2026 returns."""
from datetime import date
from decimal import Decimal as D

from common import InputError, Unsupported, by_status, dollars, flag, money
from states.base import FEDERAL_COPY, State, line_sheets, percent, under

KEY = "montana"
PHONE = "406-444-6900"
PAGE_1, PAGE_2, S_FORM, ELDERLY, MILITARY, VOUCHER, EITC, STATE_TAX = "Form 2 page 1", "Form 2 page 2", "Schedule I", "Schedule 2EC", "Form WMRE", "Form IT voucher", "Worksheet A", "Worksheet B"
KINDS = (RETIRED, SURVIVOR, RAILROAD, OTHER) = ("military_retired", "military_survivor", "railroad", "other")
STATUS = {"single": "Single", "mfj": "Married Filing Jointly", "hoh": "Head of Household", "qss": "Qualifying Surviving Spouse"}

LABELS = {
    PAGE_1: {"1": "Federal adjusted gross income", "2": "Federal deductions, from Form 1040 lines 12e and 13b", "3": "Line 1 minus line 2", "4": "Montana additions, from Schedule I", "5": "Montana subtractions, from Schedule I",
             "6": "Subtraction for people 65 and older", "7": "Montana taxable income", "8": "Tax before credits, from page 2", "10": "Tax after nonrefundable credits", "11a": "Montana tax withheld on Forms W-2", "11b": "Montana tax withheld on Forms 1099",
             "11": "Total Montana tax withheld", "12": "Estimated tax payments", "13": "Overpayment applied from last year's return", "14": "Extension payment", "15 federal": "The small box on line 15: federal earned income credit", "15": "Montana earned income credit",
             "16": "Elderly homeowner/renter credit, from Schedule 2EC", "21": "Total payments", "22": "Tax due", "23": "Tax overpaid", "26": "Refund"},
    PAGE_2: {"1": "Montana taxable income", "2": "Net long-term capital gains", "3": "The smaller of lines 1 and 2", "4": "Line 1 minus line 3", "5": "Amount for the filing status", "6": "Line 5 minus line 4", "7": "The smaller of lines 3 and 6", "8": "Line 7 at the lower rate",
             "9": "Line 3 minus line 6", "10": "Line 9 at the higher rate", "11": "Net long-term capital gains tax", "12": "Ordinary income tax", "13": "Montana resident tax"},
    S_FORM: {"1": "Interest from other states' bonds", "4": "State income tax deduction", "7": "Total additions", "8": "State income tax refund", "9": "Interest and dividends from US government bonds", "12": "Active-duty military pay", "13": "Military retirement and survivor benefits, from Form WMRE",
             "14": "Medical savings account deposits and earnings", "15": "First-time homebuyer account earnings", "16": "529 plan deposits", "17": "ABLE account deposits", "22": "Tier I railroad retirement on Form 1040 line 6b", "23": "Railroad retirement on Form 1040 line 5b", "24": "Total subtractions",
             "II-1": "Medical savings account: beginning balance", "II-2": "Medical savings account: deposits that count", "II-3": "Medical savings account: earnings", "II-4": "Medical savings account: lines 2 and 3", "II-5": "Medical savings account: ending balance",
             "II-6": "Medical savings account: withdrawals", "II-7": "Medical savings account: withdrawals for eligible costs"},
    ELDERLY: {"1": "Wages", "2": "Interest, taxable or not", "3": "Dividends", "4": "IRA distributions", "5": "Pensions and annuities", "6": "Social Security and Tier I railroad benefits", "7": "Capital gains, without losses", "8": "Refundable credits received during the year", "9": "Alimony received", "10": "Business income, without losses",
              "14": "Unemployment", "15": "Other income", "16": "Government assistance and support money", "17": "Income of other people in the household", "18": "Gross household income", "19": "Standard exclusion (already on the form)", "20": "Line 18 minus line 19", "21": "Multiplier", "22": "Net household income",
              "23": "Property tax billed", "24": "Rent paid", "25": "Part of the rent that counts as property tax", "26": "Lines 23 and 25", "27": "Line 26 minus line 22", "28": "Line 27, up to the most allowed", "29": "Percentage", "30": "Elderly homeowner/renter credit"},
    MILITARY: {"II-1": "Part II: taxable military retirement income", "II-2": "Part II: Montana wages", "II-3": "Part II: Montana business income", "II-6": "Part II: lines 2 through 5", "II-7": "Part II: half of line 1", "II-8": "Part II: retirement exemption",
               "III-1": "Part III: taxable survivor benefits", "III-2": "Part III: survivor exemption"},
    VOUCHER: {"6": "Amount paid"},
    EITC: {"1": "Federal earned income credit", "2": "Montana's percentage of line 1", "3": "Federal earned income", "4": "Montana earned income, without active-duty pay", "5": "Line 4 divided by line 3", "6": "Montana earned income credit"},
    STATE_TAX: {"1": "State and local taxes, from federal Schedule A line 5e", "2": "Local income tax on line 5a", "3": "Real estate tax, from line 5b", "4": "Personal property tax, from line 5c", "5": "Line 1 minus lines 2 through 4", "6": "Total itemized deductions", "7": "Their federal standard deduction",
                "8": "Line 6 minus line 7", "9": "The smaller of lines 5 and 8", "11": "State income tax addition"},
}
ALWAYS = {PAGE_1: ("1", "2", "3", "7", "8", "10", "11", "21"), PAGE_2: ("1", "11", "12", "13"), ELDERLY: ("18", "20", "22")}       # typed even when they're zero
HOUSEHOLD = {"refundable_credits_received": ("8", "It's every refundable credit anyone in the household got in 2025, state or federal: the earned income credit, the refundable child tax credit, last year's elderly credit, and Montana's property tax rebate."),
             "alimony": ("9", "It's alimony or support from a former spouse, taxed or not."),
             "other_untaxed_income": ("15", "It's any other income that isn't on the federal return."),
             "government_assistance": ("16", "It's VA benefits, SSI, workers' compensation, cash assistance, child support and the like."),
             "income_of_others": ("17", "It's all the income, taxed or not, of everyone else who shared the home.")}


def income_tax(taxable, gains, status, data):
    """Page 2. gains is the net long-term capital gain."""
    t, edge = data["tax"], data["tax"]["bracket"][status]
    L = {"1": taxable, "11": 0}
    ordinary = taxable
    if gains > 0:
        L["2"], L["3"], L["5"] = gains, min(taxable, gains), edge
        L["4"] = ordinary = taxable - L["3"]
        L["6"] = max(0, edge - ordinary)
        L["7"], L["9"] = min(L["3"], L["6"]), max(0, L["3"] - L["6"])
        L["8"], L["10"] = percent(L["7"], t["gains"]["low_percent"]), percent(L["9"], t["gains"]["high_percent"])
        L["11"] = L["8"] + L["10"]
    r = t["ordinary"]
    L["12"] = percent(ordinary, r["low_percent"]) if ordinary < edge else dollars(D(ordinary) * D(str(r["high_percent"])) / 100 - t["less"][status])
    L["13"] = L["11"] + L["12"]
    return L


def reduced_credit(federal, earned, here, data):
    """Worksheet A, for people with active-duty pay. It rounds once, at the end."""
    whole, share = D(federal) * data["earned_income_credit_percent"] / 100, D(here) / D(earned)
    return {"1": federal, "2": dollars(whole), "3": earned, "4": here, "5": f"{share:.6f}", "6": dollars(whole * share)}


class Montana(State):
    CODE, NAME, KEY, AGENCY = "MT", "Montana", KEY, "Montana Department of Revenue"
    SAME_TAX = ("ND",)
    PRINTS = False
    WANTS_EMPLOYER_IDS = False
    OPTIONAL = ("extension_payment",)

    # ------------------------------------------------ Schedule I

    def standard_deduction(self, fd):
        """The one they could have taken on the federal return. MCA 15-30-2120(2)(j) points to section 63(c), which has more for age and blindness, and less for some dependents."""
        fed, base = fd["data"], fd["dependent_deduction_base"]
        std = fed["standard_deduction"][fd["status"]]
        boxes = sum((p["_born"] < date.fromisoformat(fed["born_before_for_65"])) + bool(p["blind"]) for p in fd["people"].values())
        return (std if base is None else min(base, std)) + boxes * fed["extra_standard_deduction"][fd["status"]]

    def state_tax(self, fd):
        """Worksheet B. Someone who deducted sales tax has no state income tax to add back."""
        sa = fd["sa"]
        if not fd["itemized"] or sa["5a_sales"]:
            return {}
        B = {"1": sa["5e"], "2": dollars(sum((money(r.get("local_tax")) for w in fd["w2s"] for r in w.get("state") or []), D(0))), "3": sa["5b"], "4": sa["5c"], "6": sa["17"], "7": self.standard_deduction(fd)}
        B["5"], B["8"] = max(0, B["1"] - B["2"] - B["3"] - B["4"]), max(0, B["6"] - B["7"])
        B["9"] = B["11"] = min(B["5"], B["8"])
        return B

    def medical_savings(self, fd, q, data):
        """Schedule I, Part II. Each person has their own account and limit."""
        rows = self.people_in(q, "medical_savings", fd["people"], "It's a Montana medical savings account, which isn't a federal HSA. {} if nobody has one. references/states/mt.md shows what goes in it.")
        M, used = dict.fromkeys(("II-1", "II-2", "II-3", "II-5", "II-6", "II-7"), 0), D(0)
        for who, x in rows.items():
            at = f"medical_savings.{who}"
            if not isinstance(x, dict):
                raise InputError(f"{KEY}.{at} needs beginning_balance, contributions, earnings, lost_money, ending_balance, withdrawn and eligible_costs.")
            lost = flag(x, "lost_money", f"{KEY}.{at}")
            v = {k: self.amount(x, f"{at}.{k}", why) for k, why in (("beginning_balance", "It's what was in the account on January 1."), ("contributions", "It's what went in this year."), ("earnings", "It's interest and other earnings that are on the federal return."),
                                                                      ("ending_balance", "It's what was in the account on the last business day of the year."), ("withdrawn", "It's everything taken out this year."), ("eligible_costs", "It's the part taken out for eligible medical costs or account fees."))}
            if money(x["eligible_costs"]) > money(x["withdrawn"]):
                raise InputError(f"{KEY}.{at}.eligible_costs is more than what was taken out.")
            if money(x["eligible_costs"]) < money(x["withdrawn"]):
                raise Unsupported("Some money came out of a Montana medical savings account for something other than eligible medical costs. It's taxed, and there may be a 10% penalty. This skill doesn't do that yet.")
            used += money(x["withdrawn"])
            for line, n in (("II-1", v["beginning_balance"]), ("II-2", min(v["contributions"], data["medical_savings_limit"])), ("II-3", 0 if lost else v["earnings"]), ("II-5", v["ending_balance"]), ("II-6", v["withdrawn"]), ("II-7", v["eligible_costs"])):
                M[line] += n
        M["II-4"] = M["II-2"] + M["II-3"]
        if used and fd["itemized"] and fd["sa"].get("4") and flag(q, "savings_paid_itemized_medical", KEY):
            raise Unsupported("Medical bills paid from a Montana medical savings account were also deducted on the federal return. Montana adds those back (Schedule I line 6, code AZ), which this skill doesn't do yet.")
        return M

    def retirement(self, ret, fd, q, data, notes):
        """(Form WMRE, taxable railroad pension)"""
        F, taken, railroad = fd["f1040"], {RETIRED: 0, SURVIVOR: 0}, 0
        for x, name, taxed in self.taxed_retirement(ret, F):
            if x["kind"] != "pension":
                continue
            kind = x.get("montana_kind")
            if kind not in KINDS:
                raise InputError(f"{name}: montana_kind must be one of {', '.join(KINDS)}. references/states/mt.md says which.")
            if kind == RAILROAD:
                railroad += taxed
            elif kind != OTHER:
                who = x.get("owner") or "taxpayer"
                lived = self.people_in(q, "military_residency", fd["people"], "For each person with military retired pay or survivor benefits: true if they moved to Montana after June 30, 2023, or already lived here when the money started and never moved away. {\"taxpayer\": true}")
                if not flag(lived, who, f"{KEY}.military_residency"):
                    continue
                if str(x["code"]) != "7":
                    notes.append(f"Montana: {name} is military money, but Form WMRE only counts a 1099-R with code 7 in box 7. This one isn't, so none of it is taken out. Ask the state at {PHONE} if they think it should be.")
                    continue
                taken[kind] += taxed
        W, half = {}, data["military_retirement_percent"]
        if taken[RETIRED]:
            away = sum((money(w["box1"]) for w in fd["w2s"] if any(r.get("state") in self.SAME_TAX for r in w.get("state") or [])), D(0))
            W.update({"II-1": taken[RETIRED], "II-2": max(0, F["1z"] - dollars(away)), "II-3": max(0, (fd["s1"] or {}).get("3", 0)), "II-7": percent(taken[RETIRED], half)})
            W["II-6"] = W["II-2"] + W["II-3"]
            W["II-8"] = min(W["II-6"], W["II-7"])
        if taken[SURVIVOR]:
            W["III-1"], W["III-2"] = taken[SURVIVOR], percent(taken[SURVIVOR], half)
        return (W if W.get("II-8", 0) + W.get("III-2", 0) else {}), railroad

    def railroad_benefits(self, ret, F):
        """Tier I's share of the Social Security benefits the federal return taxes."""
        if not F["6b"]:
            return 0
        got = {True: D(0), False: D(0)}
        for i, x in enumerate(ret["ssa_1099"], 1):
            got[flag(x, "montana_railroad", f"ssa_1099 #{i}")] += money(x["box5"])
        return dollars(F["6b"] * got[True] / (got[True] + got[False]))

    def schedule_i(self, ret, fd, q, data, notes):
        F, status, S = fd["f1040"], fd["status"], dict.fromkeys(LABELS[S_FORM], 0)
        B = self.state_tax(fd)
        S["1"] = dollars(sum((x for *_, x in self.other_bonds(ret, "It's the part from Montana and its cities, counties and schools, or from Puerto Rico, Guam or the US Virgin Islands.")), D(0)))
        S["4"] = B.get("11", 0)
        S["7"] = S["1"] + S["4"]
        S["8"], S["9"] = (fd["s1"] or {}).get("1", 0), self.government_interest(fd, q)
        duty = self.by_person(q, "active_duty_pay", fd["people"], "It's active-duty military pay that's in box 1 of the W-2.")
        for who, pay in duty.items():
            if pay > dollars(self.wages(fd, who)):
                raise InputError(f"{KEY}.active_duty_pay: the {who}'s is more than all of their wages.")
        S["12"] = sum(duty.values())
        W, S["23"] = self.retirement(ret, fd, q, data, notes)
        S["13"] = W.get("II-8", 0) + W.get("III-2", 0)
        S.update(self.medical_savings(fd, q, data))
        S["14"] = S["II-4"]
        S["15"] = self.amount(q, "homebuyer_savings_earnings", "It's what a Montana first-time homebuyer account earned this year, if it's on the federal return. Those accounts closed to new money after 2023.")
        S["16"] = min(self.amount(q, "college_savings", "It's what they put in 529 plans this year, for accounts that they, their spouse, or a child who lives in Montana owns."), by_status(data["college_savings_limit"], status))
        S["17"] = min(self.amount(q, "able_savings", "It's what they put in ABLE accounts this year, for accounts that they, their spouse, or a child who lives in Montana owns."), by_status(data["able_savings_limit"], status))
        if S["17"]:
            notes.append("Montana: page 20 of the booklet also lets them count deposits to an ABLE account that a parent, grandparent, brother or sister owns. The law doesn't list those, so they're left out. They can ask the state.")
        S["22"] = self.railroad_benefits(ret, F)
        S["24"] = sum(S[k] for k in ("8", "9", "12", "13", "14", "15", "16", "17", "22", "23"))
        return S, B, W

    # ------------------------------------------------ Schedule 2EC

    def household_income(self, ret, fd):
        """What the federal return already shows, by line. Losses don't count, and money that isn't taxed does."""
        F, s1, E = fd["f1040"], fd["s1"] or {}, {}
        E["1"], E["2"], E["3"] = F["1z"], F["2a"] + F["2b"], F["3b"]
        kept = {"ira": 0, "pension": 0}
        for x in ret["retirement_income"]:
            if str(x["code"]).upper() != "G":
                kept[x["kind"]] += dollars(money(x["box1"] if x["kind"] == "ira" else x["box2a"])) - dollars(money(x.get("rolled_over")))
        E["4"], E["5"], E["6"] = kept["ira"], kept["pension"], F["6a"]
        gains = sum((max(D(0), money(x["proceeds"]) - money(x["cost"] if x.get("correct_cost") is None else x["correct_cost"])) for x in ret["sales"]), D(0))
        E["7"] = dollars(gains + sum((money(x.get("capital_gain_distributions")) for x in fd["dividends"]), D(0)))
        E["10"], E["14"] = sum(max(0, c["31"]) for c in fd["sc"]), s1.get("7", 0)
        E["15"] = s1.get("1", 0) + max(0, s1.get("9", 0))
        return E

    def elderly_credit(self, ret, fd, q, data, notes):
        r, E = data["elderly_credit"], self.household_income(ret, fd)
        old = [who for who, p in fd["people"].items() if p["_born"] <= date.fromisoformat(r["born_by"])]
        if not old or sum(E.values()) >= r["income_below"]:
            return {}
        x = q.get("elderly_credit")
        if x is False:
            return {}
        if not isinstance(x, dict):
            raise InputError(f"{KEY}.elderly_credit is missing. Someone is 62 or older and income is low, so Montana may pay up to ${r['most']:,} for property tax or rent. references/states/mt.md says what to ask. Use false only if they never paid either one, or don't want it.")
        if not flag(x, "lived_there_six_months", f"{KEY}.elderly_credit") or not flag(x, "only_claim", f"{KEY}.elderly_credit"):
            return {}
        people = x.get("people")
        if isinstance(people, bool) or not isinstance(people, int) or people < len(fd["people"]):
            raise InputError(f"{KEY}.elderly_credit.people must be the number of people who lived in the home, with them.")
        for key, (line, why) in HOUSEHOLD.items():
            E[line] = E.get(line, 0) + self.amount(x, f"elderly_credit.{key}", why)
        E["18"], E["19"] = sum(E.values()), r["exclusion"]
        tax = self.amount(x, "elderly_credit.property_tax_billed", "It's the 2025 property tax bill for the home and up to one acre, with special assessments and fees.")
        rent = self.amount(x, "elderly_credit.rent_paid", "It's the rent they paid for the home, not counting help from a rental program.")
        if E["18"] >= r["income_below"]:
            return {}
        E["20"] = max(0, E["18"] - E["19"])
        E["21"] = under(r["reduction"], E["20"], r["reduction_above"])
        E["22"] = percent(E["20"], D(E["21"]) * 100)
        if tax and rent:
            notes.append("Montana: they both owned and rented a home during the year. The form lowers the credit once and the law lowers it for each home, so this return counts only the one that gives more. "
                         f"They may be able to get more by adding the other one. Ask the state at {PHONE}.")
            tax, rent = (tax, 0) if tax >= percent(rent, r["rent_percent"]) else (0, rent)
        E["23"], E["24"], E["25"] = tax, rent, percent(rent, r["rent_percent"])
        E["26"] = E["23"] + E["25"]
        E["27"] = max(0, E["26"] - E["22"])
        E["28"], E["29"] = min(E["27"], r["most"]), under(r["allowed"], E["18"], None)
        E["30"] = percent(E["28"], D(E["29"]) * 100)
        return dict(E, people=people, claimant=old[0]) if E["30"] else {}

    # ------------------------------------------------ Form 2

    def compute(self, ret, fd, q, data, notes):
        F, status = fd["f1040"], fd["status"]
        self.stop_on(q, other_adjustments="Something they have needs a line of Montana's Schedule I or Schedule IV that this skill doesn't do yet.",
                     other_credits="They have a Montana tax credit from Schedule III that this skill doesn't do yet.")
        S, B, W = self.schedule_i(ret, fd, q, data, notes)
        L = dict.fromkeys(LABELS[PAGE_1], 0)
        L["1"], L["2"] = F["11b"], F["12e"] + F["13b"]
        start = L["1"] - L["2"]
        L["3"], L["4"], L["5"] = max(0, start), S["7"], S["24"]
        old, r = [p["_born"] for p in fd["people"].values()], data["age_65"]
        by = date.fromisoformat(r["born_by"])
        L["6"] = r["amount"] * sum(b <= by for b in old)
        L["7"] = max(0, L["3"] + L["4"] - L["5"] - L["6"])
        if L["7"] > max(0, start + L["4"] - L["5"] - L["6"]):
            raise Unsupported(f"Their federal deductions are more than their income, and they also have Montana additions. The form starts at zero and taxes the additions in full. The law can be read to start below zero, which gives less tax. Ask the state at {PHONE}.")
        if any(b > by and b < date.fromisoformat(fd["data"]["born_before_for_65"]) for b in old):
            notes.append(f"Montana: someone was born on January 1, so the IRS counts them as 65 for {data['year']}. Montana doesn't say if it does too. This return leaves out Montana's ${r['amount']:,} subtraction for them. Ask the state at {PHONE}.")

        sd = fd["sd"]
        T = income_tax(L["7"], F["7a"] if sd is None else max(0, min(sd["15"], sd["16"])), status, data)
        L["8"] = L["10"] = T["13"]
        L["11a"] = dollars(sum((tax for *_, tax in self.w2s(fd)), D(0)))
        L["11b"] = dollars(sum((tax for *_, tax in self.payers(ret, fd["people"])), D(0)))
        L["11"] = L["11a"] + L["11b"]
        L["12"], L["13"], L["14"] = self.estimated(ret), self.last_years_credit(q, "It's line 24 of last year's Form 2."), self.extension(q)
        A = {}
        L["15 federal"] = F["27a"]
        L["15"] = percent(F["27a"], data["earned_income_credit_percent"])
        if F["27a"] and S["12"]:
            A = reduced_credit(F["27a"], fd["earned"], max(0, fd["earned"] - S["12"]), data)
            L["15"] = A["6"]
            notes.append("Montana: active-duty pay makes the earned income credit smaller. That's what the booklet says to do (Worksheet A). The law itself only mentions religious farming groups, so they may be able to ask for more.")
        E = self.elderly_credit(ret, fd, q, data, notes)
        L["16"] = E.get("30", 0)
        L["21"] = sum(L[k] for k in ("11", "12", "13", "14", "15", "16"))
        L["22"], L["23"] = max(0, L["10"] - L["21"]), max(0, L["21"] - L["10"])
        L["26"] = L["23"]

        for employer, _ in self.withheld_elsewhere(fd):
            notes.append(f"{employer} took out North Dakota tax. North Dakota doesn't tax a Montana resident's wages, so they have to file a North Dakota return to get it back. Montana gives no credit for it.")
        u = data["underpayment"]
        left = L["10"] - L["15"] - L["16"]
        if left - L["11"] > u["from"] and (L["11"] + L["12"] + L["13"]) * 100 < left * u["paid_percent"]:
            notes.append("Montana may charge interest for paying too little during the year. This return leaves it out (Schedule IV line 2), and the state can work it out and send a bill. There's none if they paid as much as last year's whole tax.")

        values = {PAGE_1: L, PAGE_2: T, S_FORM: S if S["7"] or S["24"] or S["II-1"] or S["II-6"] else {}, ELDERLY: E, MILITARY: W, VOUCHER: {"6": L["22"]}, EITC: A, STATE_TAX: B if B.get("11") else {}}
        cover = [("Federal adjusted gross income (line 1)", L["1"]), ("Federal deductions (line 2)", -L["2"])]
        cover += [(name, x) for name, x in (("Montana additions (line 4)", L["4"]), ("Montana subtractions (line 5)", -L["5"]), ("Subtraction for people 65 and older (line 6)", -L["6"])) if x]
        cover += [("Montana taxable income (line 7)", L["7"]), ("Tax (line 8)", L["8"])]
        cover += [(name, x) for name, x in (("Montana tax withheld (line 11)", L["11"]), ("Other payments (lines 12 to 14)", L["12"] + L["13"] + L["14"]), ("Earned income credit (line 15)", L["15"]), ("Elderly homeowner/renter credit (line 16)", L["16"])) if x]
        return {"refund": L["26"], "owed": L["22"], "cover": cover, "sheets": line_sheets(LABELS, values, ALWAYS), "L": L, "S": S, "E": E, "W": W}

    # ------------------------------------------------ paper

    def forms(self, ret, fd, st, private, folder):
        """Page 3: a paper return must include Form 1040 and its schedules."""
        return [(FEDERAL_COPY, None)]

    def fill_in(self, ret, fd, st):
        year, sheets, people = ret["tax_year"], st["sheets"], fd["people"]
        born = " and ".join(f"{p['first']}, {p['_born'].strftime('%m/%d/%Y')}" for p in people.values())
        out = ["Open the forms in Adobe Reader, not in a browser. One file has all of Form 2: page 1, page 2, Schedule I on page 3 and Schedule 2EC on page 10.",
               "Type whole dollars. The 00 for cents is already there.",
               "Page 1: names, mailing address and Social Security numbers. Every page you use also needs your name and Social Security number at the top.",
               f"Page 1, Federal Filing Status: {STATUS[fd['status']]}. Residency Status: Resident.",
               f"Page 2, signature section: dates of birth ({born}) and a daytime phone number."]
        if st["refund"]:
            out.append("Page 2, Direct Deposit: your bank's routing number, your account number, and Checking or Savings. Leave it blank if this is your first Montana return, because the state then mails a check.")
        if S_FORM in sheets and any(x.get("lost_money") for x in (ret[KEY].get("medical_savings") or {}).values()):
            out.append("Schedule I, Part II, line 3: mark the box and type 0, because an account lost money.")
        if ELDERLY in sheets:
            p, E = people[st["E"]["claimant"]], st["E"]
            out += [f"Schedule 2EC, top: the claimant is {p['first']} {p['last']}. Enter the physical address of the home if it isn't the mailing address.", "Schedule 2EC, Attestation: read all five statements, and mark each one if it's true.", f"Schedule 2EC, Household Occupancy: {E['people']}."]
        if MILITARY in sheets:
            boxes = [name for line, name in (("II-1", "Military Retiree"), ("III-1", "Beneficiary Receiving Military Survivor Benefits")) if line in sheets[MILITARY]]
            out += [f"Form WMRE, top: the name and Social Security number of the first person on Form 2. Mark {' and '.join(boxes)}. Enter the first year this exemption was taken, which can't be before 2024.",
                    "Form WMRE, Part I: the date you became a Montana resident (your birth date if you always were), and the date the military money started if you lived here before July 1, 2023.",
                    f"The state's link now opens the 2026 Form WMRE. Call {PHONE} for the {year} one. The {year} booklet has the same rules, on page 19."]
        if VOUCHER in sheets:
            out.append(f"Form IT voucher: mark box 1, Tax due with return. The Period Ending Date is 12/31/{year}. Add your name, phone and Social Security number.")
        return out

    def filing(self, ret, fd, st, private):
        sheets, year, data = st["sheets"], ret["tax_year"], st["data"]
        attach = [("Attach every W-2 and 1099 that shows Montana tax withheld.", "They go on top of Form 2, behind the voucher if there is one."), ("Attach a copy of your federal return,", "with all of its schedules. Montana requires it on paper returns.")]
        if st["S"]["12"]:
            attach.append(("Attach proof of active duty,", "such as your military orders."))
        if ELDERLY in sheets:
            attach.append((f"Attach your {year} property tax bill or signed rent receipts.", "A signed statement from the landlord works too."))
        return {
            "sign": "Form 2, page 2", "fill_in": self.fill_in(ret, fd, st), "attach": attach,
            "print": "Print only the pages you typed on, on plain white letter paper, one side only.",
            "write": [("Use blue or black ink", "for anything you write by hand, like the signature.")],
            "stack": "Do not staple anything.",
            "pay": ("Montana only takes payments this large online, at tap.dor.mt.gov. " if st["owed"] >= data["pay_online_from"] else "")
                   + f"You can pay from a bank account for free at tap.dor.mt.gov. To pay by check, make it out to \"Montana Department of Revenue\". Write your Social Security number and \"tax year {year}\" on the memo line, and mail it with the Form IT voucher and the return.",
            "address": data["mail"]["with_payment" if st["owed"] else "no_payment"],
            "online": "E-filing is faster: Montana says about 2 weeks, and about 18 weeks on paper. Some people can e-file for free. See revenue.mt.gov, under Free File.",
        }
