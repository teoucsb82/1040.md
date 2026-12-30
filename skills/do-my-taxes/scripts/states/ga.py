"""Georgia, full-year residents: Form 500 with Schedule 1, and Forms IND-CR 202 and 204. The state locks its form, so the packet lists what to type on each line."""
from decimal import Decimal as D

from common import InputError, Unsupported, by_status, dollars, flag, money
from states.base import FEDERAL_COPY, State, line_sheets, percent, under

KEY = "georgia"
PAGE = "Form 500 Schedule 1, page "
SUMMARY = "Form IND-CR Summary Worksheet"
WORKSHEET = "Low Income Credit Worksheet"
OF = {"taxpayer": "you", "spouse": "spouse"}
LABELS = {
    "Form 500": {"7a": "Number of dependents", "7b": "Number of unborn dependents", "7c": "Total number of dependents", "8": "Federal adjusted gross income", "9": "Adjustments, from Schedule 1", "10": "Georgia adjusted gross income",
                 "11": "Standard deduction", "12a": "Federal itemized deductions", "12b": "Less adjustments", "12c": "Georgia itemized deductions", "13": "Line 10 minus the deduction", "14": "Dependent exemption",
                 "15a": "Income before net operating losses", "15c": "Georgia taxable income", "16": "Tax", "17a": "Low income credit: exemptions", "17b": "Low income credit: amount for each", "17c": "Low income credit",
                 "19": "Eligible itemizer credit", "20": "Credits from the IND-CR Summary Worksheet", "22": "Total credits used", "23": "Tax after credits", "24": "Georgia tax withheld", "26": "Estimated tax and Form IT-560 payments",
                 "28": "Total payments", "29": "Balance due", "30": "Overpayment", "45": "Amount you owe", "46": "Your refund"},
    PAGE + "1": {"1": "Interest from other states' bonds", "6": "Total additions", "7a": "Your retirement income exclusion", "7b": "Your military retirement exclusion", "7c": "Your disability exclusion",
                 "7d": "Spouse's retirement income exclusion", "7e": "Spouse's military retirement exclusion", "7f": "Spouse's disability exclusion", "8": "Taxable Social Security and railroad retirement", "9": "Path2College 529 plan",
                 "10": "Interest on US obligations", "12": "Other adjustments", "13": "Total subtractions", "14": "Net adjustments"},
    "Form IND-CR 202": {"1": "Federal child and dependent care credit", "3": "Line 1 times line 2", "4": "Credit used this year"},
    "Form IND-CR 204": {"1": "Caregiving expenses", "3": "Line 1 times line 2", "5": "Line 3 or 4, whichever is less", "6": "Credit used this year"},
    SUMMARY: {"2": "Child and dependent care credit", "4": "Caregiving credit", "13": "Total"},
    WORKSHEET: {"1": "Federal adjusted gross income", "2": "Exemptions: you, your spouse, and your own or adopted children", "3": "People 65 or older", "4": "Lines 2 and 3", "5": "Amount for each, from the table", "6": "Credit"},
}
EXCLUSION = {"1": "Salary and wages", "2": "Other earned income (losses)", "3": "Total earned income", "4": "Maximum earned income (already printed)", "5": "Line 3 or 4, whichever is less", "6": "Interest", "7": "Dividends", "9": "Capital gains (losses)",
             "10": "Other income", "11": "Taxable IRA distributions", "12": "Taxable pensions", "14": "Lines 6 through 13", "15": "Lines 5 and 14", "16": "Maximum exclusion", "17": "Exclusion"}
MILITARY = {"1": "Taxable military retirement", "2": "Base exclusion (already printed)", "3": "Line 1 or 2, whichever is less", "4": "Georgia salary and wages", "5": "Other earned Georgia income", "6": "Total Georgia earned income",
            "7": "Total exclusion (already printed)", "8": "Line 1 or 7, whichever is less"}
ALWAYS = {"Form 500": ("8", "10", "13", "15a", "15c", "16", "23"), PAGE + "1": ("14",)}
OWNERS = ("taxpayer", "spouse", "joint")


def exclusion(P, limit, earned_limit):
    """Schedule 1, page 2. P has the person's income on lines 1, 2 and 6 to 13."""
    P = dict(P)
    P["3"] = P.get("1", 0) + P.get("2", 0)
    P["4"], P["16"] = earned_limit, limit
    P["5"] = max(0, min(P["3"], P["4"]))
    P["14"] = max(0, sum(P.get(str(n), 0) for n in range(6, 14)))
    P["15"] = P["5"] + P["14"]
    P["17"] = min(P["15"], P["16"])
    return P


def military(pay, wages, other, r):
    """Schedule 1, page 3. Line 8 is only there when both the pay and the earnings are high enough."""
    M = {"1": pay, "2": r["base"], "3": min(pay, r["base"])}
    if pay <= r["base"]:
        return M
    M.update({"4": wages, "5": other, "6": wages + other})
    if M["6"] > r["earned_over"]:
        M.update({"7": r["with_earnings"], "8": min(pay, r["with_earnings"])})
    return M


class Georgia(State):
    CODE, NAME, KEY, AGENCY = "GA", "Georgia", KEY, "Georgia Department of Revenue"
    PRINTS = False
    OPTIONAL = ("extension_payment",)

    # ------------------------------------------------ Schedule 1

    def ages(self, people, r, year):
        """Age at the end of the year."""
        out = {}
        for who, p in people.items():
            born = p["_born"]
            out[who] = year - born.year
            if (born.month, born.day) == (1, 1) and out[who] + 1 in (r["from_age"], r["senior_age"]):
                raise Unsupported(f"{p['first']} was born on January 1. Georgia doesn't say whether that person turned {out[who] + 1} in {year} or {year + 1}, and it changes what's taxed.")
        return out

    def share(self, x, name, who, joint):
        """How much of something belongs to one person. Georgia splits joint accounts in half."""
        if not joint:
            return 1
        if x.get("owner") not in OWNERS:
            raise InputError(f"{name}: owner is missing. Georgia's retirement exclusion goes by who the income belongs to: taxpayer, spouse or joint.")
        return D("0.5") if x["owner"] == "joint" else int(x["owner"] == who)

    def pensions(self, ret, fd, q):
        """{person: {"11": IRA, "12": pensions}} and the three kinds with their own rules."""
        people, got = fd["people"], {who: {"11": 0, "12": 0} for who in fd["people"]}
        for x, _, taxed in self.taxed_retirement(ret, fd["f1040"]):
            got[x["owner"]]["11" if x["kind"] == "ira" else "12"] += taxed
        special = {k: {} for k in ("military_retirement", "railroad_retirement", "veteran_survivor_income")}
        if ret["retirement_income"]:
            for k, why in (("military_retirement", "It's the taxable part of military retired pay."), ("railroad_retirement", "It's the taxable part of a pension from the Railroad Retirement Board."),
                           ("veteran_survivor_income", "It's taxable money a surviving family member gets because of a veteran's service.")):
                special[k] = self.by_person(q, k, people, why)
            for who in people:
                if sum(x.get(who, 0) for x in special.values()) > got[who]["12"]:
                    raise InputError(f"{KEY}: {', '.join(special)} come to more than the taxable pensions of the {who}.")
        return got, special

    def own_income(self, ret, fd, q, who, got, special, refund):
        """What goes on Schedule 1, page 2 for one person, before US government dividends come off line 7."""
        F, s1, joint = fd["f1040"], fd["s1"] or {}, len(fd["people"]) > 1
        P = {"1": dollars(self.wages(fd, who)), "2": sum(c["31"] for c in fd["sc"] or [] if c["owner"] == who)}
        P["6"] = dollars(sum(((money(x.get("amount")) - money(x.get("us_treasury"))) * self.share(x, f"interest #{i}", who, joint) for i, x in enumerate(fd["interest"], 1)), D(0)))
        P["7"] = dollars(sum((money(x.get("ordinary")) * self.share(x, f"dividends #{i}", who, joint) for i, x in enumerate(fd["dividends"], 1)), D(0)))
        gains = F["7a"] or 0
        if gains and joint:
            owner = q.get("capital_gains_owner")
            if owner == "mixed":
                raise Unsupported("Each spouse's own capital gains have to be worked out by hand for Georgia's retirement exclusion.")
            if owner not in OWNERS:
                raise InputError(f"{KEY}.capital_gains_owner is missing. Whose are the investment sales, fund gains and carried-over losses? Answer taxpayer, spouse, joint, or mixed if it's more than one of those.")
            gains = dollars(gains * (D("0.5") if owner == "joint" else int(owner == who)))
        P["9"] = gains
        out_of_work = sum((money(x["amount"]) - money(x.get("repaid")) for x in ret["unemployment"] if x["owner"] == who), D(0))
        coins = sum((money(x.get("amount")) * self.share(x, f"digital_income #{i}", who, joint) for i, x in enumerate(ret["digital_income"], 1)), D(0)) if s1.get("8v") else D(0)
        P["10"] = dollars(out_of_work + coins + D(refund) / len(fd["people"])) + ((fd["hsa"] or {}).get(who) or {}).get("16", 0)
        P["11"], P["12"] = got[who]["11"], got[who]["12"] - special["railroad_retirement"].get(who, 0) - special["veteran_survivor_income"].get(who, 0)
        return P

    def retirement(self, ret, fd, q, limits, got, special, refund, bonds, r):
        """Page 2 for each person who's old enough or disabled."""
        out, joint, F = {}, len(fd["people"]) > 1, fd["f1040"]
        us = self.amount(q, "us_government_dividends", "") if fd["dividends"] else 0
        for who, limit in limits.items():
            P = self.own_income(ret, fd, q, who, got, special, refund)
            owners = {x.get("owner") for x in fd["dividends"]} if joint else {who}
            if us and len(owners) == 1:
                P["7"] -= dollars(us * (D("0.5") if owners == {"joint"} else int(owners == {who})))
            elif us and exclusion(P, limit, r["earned_limit"])["17"] != exclusion({**P, "7": P["7"] - min(us, P["7"])}, limit, r["earned_limit"])["17"]:
                raise Unsupported("Part of the fund dividends came from US government bonds, and the funds have different owners. Splitting that for Georgia's retirement exclusion has to be done by hand.")
            out[who] = P = exclusion(P, limit, r["earned_limit"])
            theirs = dollars(sum((taxed * self.share(x, name, who, joint) for x, name, taxed in bonds), D(0)))
            if theirs and exclusion({**P, "6": P["6"] + theirs}, limit, r["earned_limit"])["17"] != P["17"]:
                raise Unsupported("They have interest from other states' bonds. Georgia's booklet doesn't say whether it counts for the retirement exclusion, and it would change the tax.")
            if F.get("1e") and P["3"] < P["4"]:
                raise Unsupported("Taxable child care benefits may count as earnings for Georgia's retirement exclusion, and that has to be worked out by hand.")
        return out

    def military_pages(self, fd, pay, ages, r, from_age):
        out, w2s = {}, self.w2s(fd)
        for who, n in pay.items():
            if ages[who] >= from_age:
                continue
            here = dollars(sum((wages for w, wages, _ in w2s if w["owner"] == who), D(0)))
            business = sum(c["31"] for c in fd["sc"] or [] if c["owner"] == who)
            out[who] = M = military(n, here, business, r)
            if n > r["base"] and (dollars(self.wages(fd, who)) + business > r["earned_over"]) != ("8" in M):
                raise Unsupported(f"The military retirement exclusion depends on pay earned in Georgia, and the W-2s of the {who} show a different amount for Georgia than in box 1. Work out by hand how much was earned in Georgia.")
        return out

    def premiums(self, fd, q):
        n = self.amount(q, "high_deductible_premiums", "It's what they paid themselves for a high-deductible health plan. Leave out anything taken from pay before tax, paid back by an employer, or deducted as self-employed health insurance.")
        sa = fd["sa"]
        if n and fd["itemized"] and sa.get("4"):
            if "premiums_in_medical_expenses" not in q:
                raise InputError(f"{KEY}.premiums_in_medical_expenses is missing. Are the high-deductible premiums part of the medical costs on Schedule A? Answer true or false.")
            if flag(q, "premiums_in_medical_expenses", KEY):
                if n > sa["1"]:
                    raise InputError(f"{KEY}.high_deductible_premiums is more than all the medical costs on Schedule A.")
                n -= dollars(D(n) * sa["4"] / sa["1"])
        return n

    def disabled(self, q, people, ages, from_age):
        x = {}
        if any(n < from_age for n in ages.values()):
            x = self.people_in(q, "disabled_under_62", people, "It's anyone under 62 who is permanently disabled and can't do any paid work, like {\"taxpayer\": {\"date\": \"2019-05-01\", \"type\": \"Back injury\"}}.")
        for who, d in x.items():
            if ages[who] >= from_age:
                raise InputError(f"{KEY}.disabled_under_62 is only for someone under {from_age}. The {who} is older, so leave them out.")
            for k in ("date", "type"):
                if not isinstance(d, dict) or not d.get(k):
                    raise InputError(f"{KEY}.disabled_under_62.{who}.{k} is missing. Georgia's form asks for the {k} of the disability.")
        return x

    def schedule_1(self, ret, fd, q, data):
        F, people, r = fd["f1040"], fd["people"], data["retirement"]
        ages = self.ages(people, r, ret["tax_year"])
        bonds = self.other_bonds(ret, "It's the part from Georgia and its counties, cities and schools, or from Puerto Rico, Guam or the Virgin Islands.")
        S = {"1": dollars(sum((taxed for *_, taxed in bonds), D(0)))}
        S["6"] = S["1"]
        got, special = self.pensions(ret, fd, q)
        disabled = self.disabled(q, people, ages, r["from_age"])
        for who in disabled:
            if special["military_retirement"].get(who):
                raise Unsupported("Someone under 62 has both military retirement and a disability. Georgia has an exclusion for each, and doesn't say how they work together.")
        refund = back = 0
        if (fd["s1"] or {}).get("1"):
            back = self.amount(q, "nontaxable_refund", "It's the part of the taxable state refund on the federal return that came from another state, or from Georgia's one-time surplus refund.")
            if back > fd["s1"]["1"]:
                raise InputError(f"{KEY}.nontaxable_refund is more than the taxable state refund on the federal return.")
            refund = fd["s1"]["1"] - back
        limits = {who: r["senior_limit"] if ages[who] >= r["senior_age"] else r["limit"] for who in people if ages[who] >= r["from_age"] or who in disabled}
        P = self.retirement(ret, fd, q, limits, got, special, refund, [b for b in bonds if b[2]], r)
        M = self.military_pages(fd, special["military_retirement"], ages, data["military"], r["from_age"])
        for who, (age, forces, sick) in (("taxpayer", ("7a", "7b", "7c")), ("spouse", ("7d", "7e", "7f"))):
            if who in P:
                S[sick if who in disabled else age] = P[who]["17"]
            if who in M:
                S[forces] = M[who].get("8", M[who]["3"])
        S["8"] = F["6b"] + sum(special["railroad_retirement"].values())
        plans = q.get("path2college")
        if not isinstance(plans, list):
            raise InputError(f"{KEY}.path2college is missing. List what they put in Georgia's Path2College 529 plan this year, one amount for each child or other beneficiary, or [] if none.")
        S["9"] = sum(min(dollars(money(x, f"{KEY}.path2college")), by_status(data["path2college"], fd["status"])) for x in plans)
        S["10"] = self.government_interest(fd, q)
        other = [(name, n) for name, n in (("High-deductible health plan premiums", self.premiums(fd, q)), ("State refund Georgia doesn't tax", back),
                                           ("Income from a veteran's service, paid to a survivor", sum(special["veteran_survivor_income"].values()))) if n]
        S["12"] = sum(n for _, n in other)
        S["13"] = sum(S.get(k, 0) for k in ("7a", "7b", "7c", "7d", "7e", "7f", "8", "9", "10", "12"))
        S["14"] = S["6"] - S["13"]
        return {"S": S, "P": P, "M": M, "other": other, "ages": ages, "disabled": disabled}

    # ------------------------------------------------ credits

    def low_income(self, fd, q, ages, tax, r):
        """Booklet page 35."""
        agi, people = fd["f1040"]["11a"], fd["people"]
        if not tax or agi >= r["agi_under"]:
            return {}
        claimed = [w for w, p in people.items() if p["can_be_claimed_as_dependent"]]
        if claimed and len(people) > 1:
            raise Unsupported("Someone else can claim one of the spouses. Georgia's low income credit doesn't say what a couple gets then.")
        if claimed:
            return {}
        x = q.get("low_income_credit")
        if not isinstance(x, dict):
            raise InputError(f"{KEY}.low_income_credit is missing. Their income is low enough for this credit. Answer children, inmate and filed_in_time. See references/states/ga.md.")
        kids = x.get("children")
        if not isinstance(kids, int) or isinstance(kids, bool) or not 0 <= kids <= len(fd["deps"]):
            raise InputError(f"{KEY}.low_income_credit.children must be how many of the dependents are their own or legally adopted children.")
        if flag(x, "inmate", f"{KEY}.low_income_credit") or not flag(x, "filed_in_time", f"{KEY}.low_income_credit"):
            return {}
        W = {"1": agi, "2": len(people) + kids, "3": sum(ages[w] >= r["senior_age"] for w in people), "5": under(r["each"], agi, 0)}
        W["4"] = W["2"] + W["3"]
        W["6"] = min(tax, W["4"] * W["5"])
        return W

    def deduction(self, fd, q, data):
        """Lines 12a to 12c."""
        sa = fd["sa"]
        if sa["5a"] and not sa["5a_sales"] and self.amount(q, "other_states_income_tax", "It's any income tax for another state that's part of Schedule A, line 5a."):
            raise Unsupported("Schedule A has income tax for another state. Georgia's booklet says to take it out, and the law no longer does.")
        return self.limited(sa, data)

    @staticmethod
    def limited(sa, data):
        L = {"12a": sa["17"], "12b": max(0, sa["7"] - data["state_and_local_tax_limit"])}
        L["12c"] = L["12a"] - L["12b"]
        return L

    def compute(self, ret, fd, q, data, notes):
        F, people, status = fd["f1040"], fd["people"], fd["status"]
        self.stop_on(q, other_adjustments="Something they have needs a line of Georgia's Schedule 1 that this skill doesn't do yet.", other_credits="They have a Georgia credit that this skill doesn't do yet.")
        unborn = q.get("unborn_dependents")
        if not isinstance(unborn, int) or isinstance(unborn, bool) or unborn < 0:
            raise InputError(f"{KEY}.unborn_dependents must be how many unborn children they can claim, or 0.")
        st = self.schedule_1(ret, fd, q, data)
        S, standard = st["S"], by_status(data["standard_deduction"], status)
        L = {"7a": len(fd["deps"]), "7b": unborn, "7c": len(fd["deps"]) + unborn, "8": F["11a"], "9": S["14"], "10": F["11a"] + S["14"]}
        L["14"] = L["7c"] * data["dependent_exemption"]
        if fd["itemized"]:
            L.update(self.deduction(fd, q, data))
        else:
            L["11"] = standard

        def tax(off):
            return percent(max(0, L["10"] - off - L["14"]), data["rate_percent"])
        off = L["12c"] if fd["itemized"] else standard
        L["13"] = L["10"] - off
        L["15a"] = L["15c"] = L["13"] - L["14"]
        L["16"] = tax(off)
        W = self.low_income(fd, q, st["ages"], L["16"], data["low_income_credit"])
        L["17a"], L["17b"], L["17c"] = (W.get(k, 0) for k in ("4", "5", "6"))
        room = L["16"] - L["17c"]
        C = {"1": (fd["s3"] or {}).get("2", 0)}
        C["3"] = percent(C["1"], data["care_credit_percent"])
        G = {"1": self.amount(q, "caregiving_expenses", "It's what they paid an outside helper to care for a relative who is 62 or older, or disabled.")}
        G["3"] = percent(G["1"], data["caregiving"]["percent"])
        G["5"] = min(G["3"], data["caregiving"]["most"])
        each = data["itemizer_credit"]
        if fd["itemized"]:
            if len(people) > 1 and each + C["3"] + G["5"] < room:
                x = q.get("itemizer_credit")
                if x is None:
                    notes.append(f"Georgia gives people who itemize ${each} \"per taxpayer\", and nothing official says whether a couple gets it once or twice. This return claims ${each}, which is right either way. They may be owed up to ${each} more. "
                                 f"Ask the Department of Revenue at 877-423-6711 before filing, and set {KEY}.itemizer_credit to {2 * each} if a couple gets both.")
                elif isinstance(x, bool) or x not in (each, 2 * each):
                    raise InputError(f"{KEY}.itemizer_credit must be {each} or {2 * each}, or left out.")
                else:
                    each = x
            L["19"] = min(each, room)
            room -= L["19"]
        C["4"] = min(C["3"], room)
        G["6"] = min(G["5"], room - C["4"])
        L["20"] = C["4"] + G["6"]
        L["22"] = L["17c"] + L.get("19", 0) + L["20"]
        L["23"] = L["16"] - L["22"]
        others = L["17c"] + C["3"] + G["5"]
        if fd["itemized"] and max(0, tax(standard) - others) < L["23"]:
            raise Unsupported("Georgia's standard deduction would save them more than itemizing. The booklet says they have to itemize because the federal return did, but the law lets them choose. Ask the Department of Revenue at 877-423-6711 before filing.")

        statements, exact = self.statements(ret, fd, data)
        L["24"], L["26"] = dollars(exact), self.estimated(ret) + self.extension(q) + self.last_years_credit(q, "It was on line 31.")
        L["28"] = L["24"] + L["26"]
        L["29"] = L["45"] = max(0, L["23"] - L["28"])
        L["30"] = L["46"] = max(0, L["28"] - L["23"])
        self.remarks(ret, fd, L, tax, others, data, notes)

        cover = [("Federal adjusted gross income (line 8)", L["8"])]
        cover += [(name, n) for name, n in (("Other states' bond interest", S["6"]), ("Income Georgia doesn't tax", -S["13"]), (("Itemized" if fd["itemized"] else "Standard") + " deduction (line 1" + ("2c)" if fd["itemized"] else "1)"), -off),
                                            ("Dependents (line 14)", -L["14"])) if n]
        cover += [("Georgia taxable income (line 15c)", L["15c"]), ("Tax (line 16)", L["16"])]
        cover += [(name, n) for name, n in (("Credits (line 22)", -L["22"]), ("Georgia tax withheld (line 24)", L["24"]), ("Other payments (line 26)", L["26"])) if n]
        st.update(L=L, C=C if C["4"] else {}, G=G if G["6"] else {}, W=W if W.get("6") else {}, statements=statements)
        return dict(st, refund=L["46"], owed=L["45"], cover=cover, sheets=self.sheets(st))

    def statements(self, ret, fd, data):
        """Income Statement Details: only what had Georgia tax withheld."""
        rows = [("W-2", w["employer"], dollars(wages), tax) for w, wages, tax in self.w2s(fd) if tax]
        rows += [("1099", payer, income, tax) for _, _, payer, income, tax in self.payers(ret, fd["people"])]
        if len(rows) > data["income_statements"]:
            raise Unsupported("Form 500 has room for six W-2s and 1099s with Georgia tax withheld, and they have more.")
        return [(kind, name, income, dollars(tax)) for kind, name, income, tax in rows], sum((tax for *_, tax in rows), D(0))

    def remarks(self, ret, fd, L, tax, others, data, notes):
        F, year = fd["f1040"], ret["tax_year"]
        if (fd["s1a"] or {}).get("38"):
            notes.append(f"Georgia doesn't give the new federal deductions for tips, overtime, car loans or people over 65 on {year} returns.")
        if L.get("12b"):
            notes.append(f"Georgia only allows ${data['state_and_local_tax_limit']:,} of state and local taxes, so ${L['12b']:,} of the federal deduction doesn't count there. The {year} booklet doesn't say this clearly, but the law does: O.C.G.A. 48-7-27(b)(3).")
        if not fd["itemized"]:
            theirs = tax(self.limited(fd["sa"], data)["12c"])
            saved = L["23"] - max(0, theirs - others - data["itemizer_credit"])
            less = max(0, F["12e"] - fd["sa"]["17"])
            rate = next(p for start, p in reversed(fd["data"]["brackets"][fd["status"]]) if F["15"] + less >= start)
            if saved > D(less) * rate / 100:
                notes.append(f"They might come out ahead if they itemized on both returns. Georgia's tax would drop by about ${saved:,}, but the federal deduction would be ${less:,} smaller. Georgia only lets them itemize if the federal return does. This skill always takes the bigger federal deduction, so compare the two by hand before filing.")
        if L["45"] and L["28"] * 100 < L["23"] * data["enough_paid_percent"]:
            notes.append(f"Georgia may charge a penalty for paying too little during {year}. Form 500 UET works it out, and it goes on Form 500, line 42. This packet leaves it out.")
        most = data["surplus_refund"]
        notes.append(f"Georgia sent a one-time refund of {year - 1} tax to people who filed both their {year - 1} and {year} returns on time: up to ${most['single']}, ${most['hoh']} for a head of household or ${most['mfj']} for a couple. It isn't part of this return. Check it at dor.georgia.gov/georgia-surplus-tax-refund.")

    # ------------------------------------------------ what the packet says

    def sheets(self, st):
        S = st["S"]
        out = line_sheets(LABELS, {"Form 500": st["L"], PAGE + "1": S if S["6"] or S["13"] else {}, "Form IND-CR 202": st["C"], "Form IND-CR 204": st["G"],
                                   SUMMARY: {"2": st["C"].get("4"), "4": st["G"].get("6"), "13": st["L"]["20"]}, WORKSHEET: st["W"]}, ALWAYS)
        rows = {}
        for i, (kind, name, income, tax) in enumerate(st["statements"]):
            box = "ABCDEF"[i]
            rows[f"{box}, 4"], rows[f"{box}, 5"] = (f"{kind} from {name}: Georgia wages or income", income), (f"{kind} from {name}: Georgia tax withheld", tax)
        main = out["Form 500"]
        before = [k for k in LABELS["Form 500"] if k in main and int(k.rstrip("abc")) < 24]
        out["Form 500"] = {**{k: main[k] for k in before}, **rows, **{k: v for k, v in main.items() if k not in before}}
        for page, labels, people in (("2", EXCLUSION, st["P"]), ("3", MILITARY, st["M"])):
            table = {f"{line}, {OF[who]}": (label, X[line]) for who, X in people.items() for line, label in labels.items() if X.get(line) or line in ("3", "17") and line in X}
            if table:
                out[PAGE + page] = table
        return out

    def forms(self, ret, fd, st, private, folder):
        """They want federal pages from $40,000 of income, and Schedule A or Form 2441 when Georgia uses them. The full copy has them all."""
        F = fd["f1040"]
        wages = sum(self.wages(fd, who) for who in fd["people"])
        return [(FEDERAL_COPY, None)] if F["11a"] >= st["data"]["federal_copy_from"] or F["11a"] < dollars(wages) or fd["itemized"] or st["C"] else []

    def filing(self, ret, fd, st, private):
        L, S, data, people, year = st["L"], st["S"], st["data"], fd["people"], ret["tax_year"]
        joint = len(people) > 1
        letter = {"single": "A", "mfj": "B", "hoh": "D", "qss": "D"}[fd["status"]]
        fill_in = ["Use a computer, not a phone or tablet. Type whole dollars, with no cents. Use a minus sign for a number below zero.",
                   "The state's form works out some lines by itself. Check that they match this list.",
                   f"Page 1: type your name, address, date of birth and Social Security number{', and the same for your spouse' if joint else ''}. Leave the dashes out of Social Security numbers. Add your driver's license or state ID number if you have one.",
                   "Line 4, Residency Status: type 1, for a full-year resident.",
                   f"Line 5, Filing Status: type {letter}."]
        for i, d in enumerate(fd["deps"], 1):
            fill_in.append(f"Line 7d, dependent {i}: {d['first']} {d['last']}, {d['relationship']}, and the Social Security number.")
        for i, (kind, name, _, _) in enumerate(st["statements"]):
            fill_in.append(f"Income Statement {'ABCDEF'[i]}: check {kind}, and type the federal and Georgia tax numbers of {name} from the {kind}.")
        if L["46"]:
            fill_in.append("Line 46a: for direct deposit, type your routing and account numbers and check the account type. If this is your first Georgia return, or the first in five years, a paper check comes instead.")
        if st["other"]:
            fill_in.append(f"Schedule 1, line 12: type \"{st['other'][0][0] if len(st['other']) == 1 else 'See attached list'}\" where it says Specify.")
        for who, line in (("taxpayer", "7c"), ("spouse", "7f")):
            if who in st["disabled"]:
                x = st["disabled"][who]
                fill_in.append(f"Schedule 1, line {line}: date of disability {x['date']}, type of disability {x['type']}.")
        if st["G"]:
            fill_in.append("Form IND-CR 204: type the name, Social Security number, relationship and age of the relative who got care, or the date they became disabled.")

        attach = []
        if st["statements"]:
            attach.append(("Add a copy of each W-2 and 1099 that shows Georgia tax withheld.", "Without it, they won't count the withholding."))
        if self.forms(ret, fd, st, private, None):
            attach.append(("Add the copy of your federal return,", "which this packet prints for you."))
        if len(st["other"]) > 1:
            attach.append(("Add a sheet that lists what's in Schedule 1, line 12:", "; ".join(f"{name}, ${n:,}" for name, n in st["other"]) + "."))
        send = ["pages 1 to 5 of Form 500, even if one is empty"]
        pages = [k[len(PAGE):] for k in st["sheets"] if k.startswith(PAGE)]
        send += [f"Schedule 1, page {k}" for k in pages] + [k for k in st["sheets"] if k.startswith("Form IND-CR 2")]
        return {
            "sign": "Form 500, page 5", "fill_in": fill_in, "attach": attach,
            "print": f"Send {', '.join(send[:-1]) + ' and ' + send[-1] if len(send) > 1 else send[0]}. Use the state's own form, and don't choose \"shrink to fit\" in the print window.",
            "write": [("Don't change a typed form by hand.", "It prints with a barcode that holds what you typed, so a handwritten change isn't in it. Fix it on the computer and print again."),
                      ("No computer?", f"Print the blank form and write the same numbers on it in black or blue ink: {data['sources']['form']}. Georgia takes that too, but it's slower.")],
            "stack": "Don't staple anything.",
            "pay": f"You can pay online at gtc.dor.ga.gov. To pay by check, make it out to \"Georgia Department of Revenue\" and write your Social Security number and \"{year} income tax\" on it. Type and print the payment voucher, Form 525-TV, and put both in the envelope with the return. The voucher: {data['sources']['voucher']}",
            "address": data["mail"]["payment" if st["owed"] else "refund"],
            "mail_step": ("Mail it separately from your federal return.", "USPS Certified Mail proves the date, but Georgia says it slows down the return and the refund. It's your choice."),
            "online": "Some people can e-file for free: see dor.georgia.gov/taxes/free-file-alliance.",
        }
