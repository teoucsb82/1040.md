"""New Mexico, full-year residents: Form PIT-1 with Schedules PIT-ADJ and PIT-RC, the Child Day Care Credit Worksheet and the PIT-PV voucher.

The state's forms aren't locked, but they have no boxes to type in, and it wants high-quality originals (instructions, page PIT-1-8). So the packet lists what to write on each line."""
import unicodedata
from datetime import date
from decimal import ROUND_HALF_UP, Decimal as D

from common import InputError, Unsupported, by_status, dollars, flag, money
from states.base import FEDERAL_COPY, State, line_sheets, percent, up_to

KEY = "new_mexico"
FORM, ADJ, RC, CARE, VOUCHER = "Form PIT-1", "Schedule PIT-ADJ", "Schedule PIT-RC", "Child Day Care Credit Worksheet", "Form PIT-PV"
KINDS = {"military": "24", "railroad": "10", "other": None}
OTHER_INCOME = {"wages": "4", "retirement": "5", "unemployment": "6", "public_assistance": "7", "business": "8", "gains": "9", "gifts": "10", "other": "11"}
STATUS = {"single": "(1) Single", "mfj": "(2) Married filing jointly", "hoh": "(4) Head of household", "qss": "(5) Surviving spouse with dependent child"}
ROWS = range(1, 8)

LABELS = {
    FORM: {"5": "Exemptions, how many", "9": "Federal adjusted gross income", "10": "State and local tax deduction, if you itemized", "11": "Additions, from PIT-ADJ, line 6", "12": "Federal standard or itemized deduction",
           "13": "Deduction for certain dependents", "14": "Low- and middle-income tax exemption", "15": "Deductions and exemptions, from PIT-ADJ, line 28", "17": "New Mexico taxable income", "18": "New Mexico tax",
           "22": "Net New Mexico income tax", "23": "The amount on line 22", "24": "Rebates and credits, from PIT-RC, line 26", "25": "Working families tax credit", "25a": "Federal earned income credit, for line 25",
           "27": "New Mexico income tax withheld", "30": "Estimated tax payments, with last year's credit", "31": "Other payments", "32": "Total payments and credits", "33": "Tax due", "38": "Tax, penalty and interest due",
           "39": "Overpayment", "42": "Amount to be refunded to you"},
    ADJ: {"1": "Interest and dividends from federal tax-exempt bonds", "6": "Total additions", "7": "New Mexico tax-exempt interest and dividends", "9": "Interest on US government obligations", "10": "Railroad retirement and sick pay",
          "11": "Income of a tribal member, earned on their own nation's land", "12": "Income of a person 100 or older", "13": "Exemption for people 65 or older, or blind", "15": "Contributions to a New Mexico 529 plan",
          "16": "Net capital gains deduction", "17": "Active duty pay", "18": "Medical care expense exemption for people 65 or older", "19": "Organ donation costs", "21": "State income tax refunds taxed on the federal return",
          "24": "Armed forces retirement pay", "25": "Social Security income", "27": "School supplies bought by a public school teacher", "28": "Total deductions and exemptions"},
    RC: {"1": "Exemptions from PIT-1, line 5", "2a": "Household members who don't qualify", "2b": "Allowable household members", "2c": "Extra exemption, blind", "2d": "Lines 2b and 2c", "2e": "Extra exemptions, you are 65 or older",
         "2f": "Extra exemptions, spouse is 65 or older", "2g": "Lines 2d, 2e and 2f", "3": "Total exemptions", "4": "Wages, salaries and tips", "5": "Social Security, pensions, annuities and railroad retirement",
         "6": "Unemployment and workers' compensation", "7": "Public assistance, TANF and SSI", "8": "Net profit from business, farm or rentals", "9": "Capital gains, without losses", "10": "Gifts", "11": "All other income",
         "12": "Modified gross income", "13": "Modified gross income, from line 12", "13a": "Total exemptions, from line 3", "14": "Low income comprehensive tax rebate", "15": "Property tax billed on your home",
         "16a": "Rent paid", "16c": "Line 16a times 0.06", "17a": "Lines 15 and 16c", "17b": "Maximum property tax liability, from Table 2", "17c": "Property tax rebate", "18a": "Property tax billed on your home",
         "18b": "Property tax rebate percentage, from Table 3", "18c": "Additional low income property tax rebate", "19": "Day care credit, from the worksheet", "20": "Children in day care, how many", "21": "Federal child care credit used",
         "22": "New Mexico child day care credit", "23": "Medical care credit for people 65 or older", "24": "Special needs adopted child tax credit", "25": "Child income tax credit", "26": "Total rebates and credits"},
    CARE: {**{f"{i}{c}": f"Row {i}, column {c}: {what}" for i in ROWS for c, what in (("C", "days of care"), ("D", "amount paid per day"), ("E", "day care expenses"), ("G", "available credit"))}, "Total": "Total day care credit available"},
    VOUCHER: {"Amount": "Amount enclosed"},
}
ALWAYS = {FORM: ("5", "9", "12", "17", "18", "22", "23", "32"), ADJ: ("28",), RC: ("1", "2b", "3", "12", "13", "13a", "26"), CARE: tuple(f"{i}G" for i in ROWS)}       # written even when they're zero


def income_tax(taxable, status, data):
    """Line 18. Each row of the printed table is the tax on its middle. Over the table, the printed schedule starts from the table's last row, a dollar or two under the law's exact amount."""
    t = data["tax"]
    if taxable <= 0:
        return 0
    if taxable > t["table_to"]:
        x, brackets = D(taxable), by_status(t["over_table"], status)
    else:
        edges = [0, *t["first_rows"]]
        low, high = next(((a, b) for a, b in zip(edges, edges[1:]) if taxable <= b), (None, None))
        if high is None:
            low = (taxable - 1) // t["row"] * t["row"]
            high = low + t["row"]
        x, brackets = D(low + high) / 2, by_status(t["brackets"], status)
    over, tax, rate = next(b for b in brackets if x > b[0])
    return dollars(D(str(tax)) + (x - over) * D(str(rate)) / 100)


def older_exemption(agi, status, data):
    """PIT-ADJ Table 1: the amount for each person who is 65 or older, or blind."""
    return up_to(by_status(data["older_or_blind"], status), agi, 0)


def plain(name):
    """A county's name without accents or the word County."""
    text = unicodedata.normalize("NFKD", str(name or "")).encode("ascii", "ignore").decode().lower().split()
    return " ".join(w for w in text if w != "county")


class NewMexico(State):
    CODE, NAME, KEY, AGENCY = "NM", "New Mexico", KEY, "New Mexico Taxation and Revenue Department"
    PRINTS = False
    BY_HAND = True
    WHY_NO_FORMS = "New Mexico's blank forms have no boxes to type in, and it wants its own forms and not copies"
    WANTS_EMPLOYER_IDS = False
    OPTIONAL = ("extension_payment", "federal_extension", "organ_donation_costs", "taxed_new_mexico_bonds")

    # ------------------------------------------------ the questions

    def names(self, q, key, allowed, why):
        """A list of who something applies to. [] means nobody."""
        x = q.get(key)
        if not isinstance(x, list) or any(n not in allowed for n in x) or len(set(x)) < len(x):
            raise InputError(f"{KEY}.{key} must be a list. {why} Choose from {', '.join(allowed) or 'nobody'}, or use [] if none.")
        return x

    def outside(self, q, fd):
        if fd["sc"] and flag(q, "business_outside_new_mexico", KEY):
            raise Unsupported("Part of their business income was earned outside New Mexico, so the tax has to be worked out on Schedule PIT-B. This skill doesn't do that yet.")

    # ------------------------------------------------ Schedule PIT-ADJ

    def retirement(self, ret, F, data):
        """(armed forces retirement up to each person's limit, railroad pensions) out of what the federal return taxes."""
        military, railroad = {}, 0
        for x, name, taxed in self.taxed_retirement(ret, F):
            kind = x.get("new_mexico_kind")
            if kind not in KINDS:
                raise InputError(f"{name}: new_mexico_kind must be one of {', '.join(KINDS)}. references/states/nm.md says which.")
            if kind == "military":
                military[x["owner"]] = military.get(x["owner"], 0) + taxed
            elif kind == "railroad":
                railroad += taxed
        return sum(min(x, data["military_retirement_limit"]) for x in military.values()), railroad

    def benefits(self, ret, F):
        """(Social Security, railroad retirement) out of what the federal return taxes. Only Social Security has an income limit."""
        if not F["6b"]:
            return 0, 0
        got = {True: D(0), False: D(0)}
        for i, x in enumerate(ret["ssa_1099"], 1):
            got[flag(x, "new_mexico_railroad", f"ssa_1099 #{i}")] += money(x["box5"])
        railroad = dollars(F["6b"] * got[True] / (got[True] + got[False]))
        return F["6b"] - railroad, railroad

    def capital_gain(self, fd, q, data):
        """Line 16. Net capital gain is long-term gain less any short-term loss (26 USC 1222(11)). Only the sale of a New Mexico business can give more than the flat amount."""
        r, sd = data["capital_gain"], fd["sd"]
        gain = max(0, min(sd["15"], sd["16"]) if sd else fd["f1040"]["7a"])
        best = min(gain, r["any"])
        if gain * r["business_percent"] > r["any"] * 100:
            sold = self.amount(q, "business_sale_gain", "It's the part of their long-term gain that came from selling a business in New Mexico.")
            if sold > gain:
                raise InputError(f"{KEY}.business_sale_gain is more than their net long-term gain of ${gain:,}.")
            best = max(best, percent(min(sold, r["business_most"]), r["business_percent"]))
        return best

    def tribal(self, fd, q):
        """{person: (nation, exact amount)}"""
        out = {}
        for who, x in self.people_in(q, "tribal_income", fd["people"], "It's what an enrolled member of a New Mexico nation, tribe or pueblo earned on its land while living there, "
                                     'like {"taxpayer": {"nation": "...", "amount": 30000}}.').items():
            if not isinstance(x, dict) or not x.get("nation") or x.get("amount") is None:
                raise InputError(f"{KEY}.tribal_income needs nation and amount for the {who}.")
            out[who] = (x["nation"], money(x["amount"], f"{KEY}.tribal_income.{who}.amount"))
        return out

    def schedule_adj(self, ret, fd, q, status, older, data, notes):
        F, people, agi, J = fd["f1040"], fd["people"], fd["f1040"]["11a"], {}
        bonds = self.other_bonds(ret, "It's the part from New Mexico and its cities, counties and schools, or from Puerto Rico, Guam, the US Virgin Islands, American Samoa or the Northern Mariana Islands.")
        J["1"] = J["6"] = F["2a"]
        income = max(0, agi + J["6"])
        if any(p["_born"] < date.fromisoformat(data["born_before_for_100"]) and not p["can_be_claimed_as_dependent"] for p in people.values()):
            if status == "mfj":
                raise Unsupported("One of them is 100 or older. New Mexico takes off their own income and half of what the couple earned together, and this skill can't split that yet.")
            J["12"] = J["28"] = income
            notes.append("New Mexico doesn't tax a person who is 100 or older, so there's no tax. They only need this return for a refund, a rebate or a credit.")
            return J
        taxed = self.amount(q, "taxed_new_mexico_bonds", "") if q.get("taxed_new_mexico_bonds") is not None else 0
        if taxed > F["2b"] + F["3b"]:
            raise InputError(f"{KEY}.taxed_new_mexico_bonds is more than all the interest and dividends the federal return taxes.")
        J["7"] = J["1"] - dollars(sum((x for *_, x in bonds), D(0))) + taxed
        J["9"] = self.government_interest(fd, q)
        J["24"], pensions = self.retirement(ret, F, data)
        security, railroad = self.benefits(ret, F)
        J["10"] = pensions + railroad
        J["25"] = security if agi <= by_status(data["social_security_agi"], status) else 0
        J["13"] = older_exemption(agi, status, data) * sum(who in older or bool(p.get("blind")) for who, p in people.items())
        J["15"] = self.amount(q, "college_savings", "It's what they put in a New Mexico 529 plan this year.")
        J["16"] = self.capital_gain(fd, q, data)
        duty = self.by_person(q, "active_duty_pay", people, "It's armed forces active duty pay that's in box 1 of a W-2.")
        for who, x in duty.items():
            if x > dollars(self.wages(fd, who)):
                raise InputError(f"{KEY}.active_duty_pay is more than all the wages of the {who}.")
        J["17"] = sum(duty.values())
        if older and money(q.get("medical_costs"), f"{KEY}.medical_costs") >= data["medical"]["from"]:
            J["18"] = data["medical"]["exemption"]
        if q.get("organ_donation_costs") is not None:
            J["19"] = min(self.amount(q, "organ_donation_costs", ""), data["organ_donation_limit"])
        J["21"] = (fd["s1"] or {}).get("1", 0)
        J["27"] = sum(self.by_person(q, "teacher_supplies", people, "It's what a licensed public school teacher spent on supplies their students used.", data["teacher_supplies_limit"]).values())
        J["28"] = sum(x for k, x in J.items() if k not in ("1", "6"))
        tribal = dollars(sum((x for _, x in self.tribal(fd, q).values()), D(0)))
        J["11"] = min(tribal, max(0, income - J["28"]))
        if J["11"] < tribal:
            notes.append("New Mexico: all the exemptions together can't be more than the income, so PIT-ADJ line 11 is smaller than the tribal income.")
        J["28"] += J["11"]
        return J

    # ------------------------------------------------ PIT-1, lines 10 to 14

    def tax_add_back(self, fd, status):
        """Line 10. The share of the federal tax deduction that was income or sales tax, up to what itemizing added."""
        a, fed = fd["sa"], fd["data"]
        if not fd["itemized"] or not a["5d"]:
            return 0
        share = (D(a["5a"]) / a["5d"]).quantize(D("0.0001"), ROUND_HALF_UP)
        boxes = sum((p["_born"] < date.fromisoformat(fed["born_before_for_65"])) + bool(p.get("blind")) for p in fd["people"].values())
        standard = fed["standard_deduction"][status]
        if fd["dependent_deduction_base"] is not None:
            standard = min(standard, fd["dependent_deduction_base"])
        standard += boxes * fed["extra_standard_deduction"][status]
        return min(a["5e"], dollars(a["5e"] * share), max(0, a["17"] - standard))

    def low_middle(self, agi, status, exemptions, data):
        """Line 14."""
        r = data["low_middle_exemption"]
        x = by_status(r, status)
        if agi > x["most"]:
            return 0
        return dollars(max(D(0), r["each"] - D(max(0, agi - x["start"])) * x["percent"] / 100) * exemptions)

    # ------------------------------------------------ Schedule PIT-RC

    def gross_income(self, ret, fd):
        """Lines 4 to 11, as far as the federal return knows. Losses don't count."""
        from engine import sale_row
        F, s1, G = fd["f1040"], fd["s1"] or {}, {}
        G["4"] = F["1z"]
        paid = sum(dollars(money(x["box1"])) - dollars(money(x.get("rolled_over"))) for x in ret["retirement_income"] if str(x.get("code")).upper() != "G")
        G["5"], G["6"] = F["6a"] + paid, s1.get("7", 0)
        G["8"] = sum(max(0, c["31"]) for c in fd["sc"])
        G["9"] = dollars(sum((money(x.get("capital_gain_distributions")) for x in fd["dividends"]), D(0)))
        for i, s in enumerate(ret["sales"], 1):
            _, row, proceeds, cost = sale_row(s, i, ret["tax_year"])
            G["9"] += max(0, row["h"] if row else proceeds - cost)
        G["11"] = F["2a"] + F["2b"] + F["3b"] + s1.get("1", 0) + s1.get("9", 0)
        return G

    def day_care(self, fd, q, data):
        """(worksheet, [child on each row], how many children). The daily and yearly limits are for each child."""
        r, rows = data["day_care"], q.get("day_care")
        young = [d["first"] for d in fd["deps"] if data["year"] - d["_born"].year < r["age_under"]]
        if not young:
            return {}, [], 0
        if len(set(young)) < len(young):
            raise InputError("Two children have the same first name. Add a middle initial so the day care worksheet can tell them apart.")
        if not isinstance(rows, list) or not all(isinstance(x, dict) for x in rows):
            raise InputError(f"{KEY}.day_care must be a list of day care they paid for in New Mexico so they could work, like [{{\"child\": \"Ana\", \"days\": 200, \"paid_per_day\": 10}}], or [] if none.")
        days, total = {}, {}
        for i, x in enumerate(rows, 1):
            name, n = f"{KEY}.day_care #{i}", x.get("days")
            if x.get("child") not in young:
                raise InputError(f"{name}: child must be a dependent under {r['age_under']} at the end of the year: {', '.join(young)}.")
            total[x["child"]] = total.get(x["child"], 0) + (n if isinstance(n, int) and not isinstance(n, bool) else 0)
            if isinstance(n, bool) or not isinstance(n, int) or n < 0 or total[x["child"]] > 366:
                raise InputError(f"{name}: days must be the number of days of care this year.")
            if x.get("paid_per_day") is None:
                raise InputError(f"{name}: paid_per_day is missing.")
            k = x["child"], min(money(x["paid_per_day"], f"{name} paid_per_day"), D(r["a_day"]))
            if n and k[1]:
                days[k] = days.get(k, 0) + n
        if len(days) > r["rows"]:
            raise Unsupported(f"The day care worksheet has {r['rows']} rows, and they need {len(days)}.")
        W, used, names = {}, {}, []
        for i, ((child, rate), n) in enumerate(days.items(), 1):
            spent = dollars(n * rate)
            credit = min(percent(spent, r["percent"]), r["each"] - used.get(child, 0))
            used[child] = used.get(child, 0) + credit
            W.update({f"{i}C": n, f"{i}D": str(int(rate)) if rate == int(rate) else f"{rate:.2f}", f"{i}E": spent, f"{i}G": credit})
            names.append(child)
        if W:
            W["Total"] = sum(used.values())
        return W, names, len(used)

    def home(self, q, R, income, older, data):
        """Sections 3 and 4: money back on property tax and rent. Returns (box for the county, did the government pay part of the rent)."""
        r, c, x = data["property_tax_rebate"], data["county_rebate"], q.get("home")
        if income > c["percents"][-1][0]:
            return "", False
        if not isinstance(x, dict):
            raise InputError(f"{KEY}.home is missing. It's about the home they lived in: {{\"county\": \"Taos\", \"property_tax\": 600, \"rent\": 0, \"government_paid_rent\": false}}, or {{}} if they paid no property tax and no rent.")
        if not x:
            return "", False
        tax, box, helped = self.amount(x, "home.property_tax", "It's the property tax billed for this year on the home they own and live in."), "", False
        if older and income <= r["expected"][-1][0]:
            R["15"], R["16a"] = tax, self.amount(x, "home.rent", "It's a year's rent for their home, with any part the government paid.")
            helped = bool(R["16a"]) and flag(x, "government_paid_rent", f"{KEY}.home")
            R["16c"] = percent(R["16a"], r["rent_percent"])
            R["17a"], R["17b"] = R["15"] + R["16c"], up_to(r["expected"], income, 0)
            R["17c"] = min(r["most"], max(0, R["17a"] - R["17b"]))
        if tax:
            if not plain(x.get("county")):
                raise InputError(f"{KEY}.home.county is missing. Four counties give back more property tax.")
            box = c["counties"].get(plain(x["county"]), "")
        if box:
            rate = up_to(c["percents"], income, 0)
            R["18a"], R["18b"], R["18c"] = tax, str(rate), min(c["most"], percent(tax, rate))
        return box, helped

    def schedule_rc(self, ret, fd, q, exemptions, older, data, notes):
        """(lines, day care worksheet, what fill_in needs to know). Everything is empty when nothing on it could pay."""
        people, deps, agi, R = fd["people"], fd["deps"], fd["f1040"]["11a"], {}
        limit, first = data["low_income_rebate"][-1][0], [d["first"] for d in deps]
        free = [who for who, p in people.items() if not p["can_be_claimed_as_dependent"]]
        adopted = self.names(q, "special_needs_adopted", first, "It's each dependent they adopted who is certified as a special needs child.") if deps else []
        children = sum(bool(d["qualifying_child"]) for d in deps)
        medical = any(who in older for who in free) and money(q.get("medical_costs"), f"{KEY}.medical_costs") >= data["medical"]["from"]
        G = self.gross_income(ret, fd)
        nothing = {}, {}, {"care": [], "adopted": adopted, "county": "", "helped": False, "true": {}}
        if not free or not (adopted or children or medical or sum(G.values()) <= limit):
            return nothing

        away = self.names(q, "away_over_six_months", list(people), "It's who was in New Mexico for less than six months of the year.")
        jailed = self.names(q, "inmate_over_six_months", list(people), "It's who was an inmate of a public institution for more than six months.")
        if set(free) <= set(jailed):
            notes.append("New Mexico: someone who was an inmate of a public institution for more than six months can't get the rebates and credits on Schedule PIT-RC, so this return has none.")
            return nothing
        outside = self.names(q, "dependents_outside_new_mexico", first, "It's each dependent who isn't a New Mexico resident. A student away at school still is.") if deps else []
        more = q.get("other_income")
        if not isinstance(more, dict) or set(more) - set(OTHER_INCOME):
            raise InputError(f"{KEY}.other_income is missing. It's money they, their spouse or their dependents got that isn't on the federal return, by kind: {', '.join(OTHER_INCOME)}. references/states/nm.md says what counts. Use {{}} if none.")
        for k, x in more.items():
            G[OTHER_INCOME[k]] = G.get(OTHER_INCOME[k], 0) + dollars(money(x, f"{KEY}.other_income.{k}"))
        G["11"] += max(0, agi - sum(G.values()))             # it can't be less than federal income
        fit = [who for who in free if who not in away and who not in jailed]

        R["1"] = exemptions
        R["2a"] = len(outside) + len(free) - len(fit) if fit else exemptions
        R["2b"] = R["1"] - R["2a"]
        extra = data["extra_exemptions"]
        R["2c"] = extra["blind"] * sum(bool(people[who].get("blind")) for who in fit)
        R["2d"] = R["2b"] + R["2c"]
        R["2e"], R["2f"] = (extra["older"] * (who in fit and who in older) for who in ("taxpayer", "spouse"))
        R["2g"] = R["3"] = R["2d"] + R["2e"] + R["2f"]
        if any(who in older or people[who].get("blind") for who in people if who not in fit):
            notes.append("New Mexico: Schedule PIT-RC has extra exemptions for people who are blind or 65 or older. This return leaves them out for someone who can't count for the rebate, because the form doesn't say if they still get them.")
        R.update(G)
        R["12"] = R["13"] = income = sum(G.values())
        R["13a"] = R["3"]
        if fit and income <= limit:
            row = up_to(data["low_income_rebate"], income, None)
            R["14"] = row[min(R["3"], len(row)) - 1]
        box, helped = self.home(q, R, income, [who for who in fit if who in older], data) if fit else ("", False)
        W, care, count = self.day_care(fd, q, data) if income <= data["day_care"]["income"] else ({}, [], 0)
        if W:
            R["19"], R["20"], R["21"] = min(W["Total"], data["day_care"]["most"]), count, (fd["s3"] or {}).get("2", 0)
            R["22"] = max(0, R["19"] - R["21"])
        R["23"] = data["medical"]["credit"] if medical else 0
        R["24"] = data["adopted_child"] * len(adopted)
        c = data["child_credit"]
        R["25"] = up_to(c["rows"], agi, c["above"]) * children
        R["26"] = sum(R.get(k, 0) for k in ("14", "17c", "18c", "22", "23", "24", "25"))
        true = {"A": list(people), "B": [who for who in people if who not in away], "C": free, "D": [who for who in people if who not in jailed]}
        return R, W, {"care": care, "adopted": adopted, "county": box, "helped": helped, "true": true}

    def working_families(self, ret, fd, data):
        """(federal earned income credit for line 25a, is it one only New Mexico gives). The state drops the federal minimum age of 25 to 18, for people without children."""
        import engine
        F, fed, status, people, agi, earned = fd["f1040"], fd["data"], fd["status"], fd["people"], fd["f1040"]["11a"], fd["earned"]
        if F["27a"]:
            return F["27a"], False
        e, q = fed["eitc"], ret.get("eitc")
        if not isinstance(q, dict) or not isinstance(q.get("other_children"), list) or fd["investment"] + F["2a"] > e["investment_income_limit"] or not ret["main_home_in_us_over_half_year"]:
            return 0, False
        if status != "mfj" and (q.get("qualifying_child_of_another") or people["taxpayer"]["can_be_claimed_as_dependent"]) or ret.get("married_but_lived_apart") or engine.eic_children(ret, fd["deps"], people, fed["year"]):
            return 0, False
        if not any(e["childless_born_before"] <= p["_born"].isoformat() <= data["working_families"]["born_by_for_18"] for p in people.values()):
            return 0, False
        credit = engine.eic_table(earned, 0, status, fed)
        if credit and agi != earned and agi >= by_status(e["phaseout_starts"], status)[0]:
            credit = min(credit, engine.eic_table(agi, 0, status, fed))
        return credit, bool(credit)

    # ------------------------------------------------ Form PIT-1

    def compute(self, ret, fd, q, data, notes):
        F, status, people = fd["f1040"], fd["status"], fd["people"]
        self.stop_on(q, taxed_by_another_state="Another state taxed some of their income, so the return needs line 20 and a copy of that return. This skill doesn't do that yet.",
                     other_adjustments="Something they have needs a line of Schedule PIT-ADJ or Form PIT-1 that this skill doesn't do yet.",
                     business_credits="They have a credit from Schedule PIT-CR, like the one for solar panels or an electric car. This skill doesn't do that yet.")
        self.outside(q, fd)
        older = [who for who, p in people.items() if p["_born"] < date.fromisoformat(fd["data"]["born_before_for_65"])]
        if older:
            self.amount(q, "medical_costs", f"It's what they paid this year for medical care that nobody paid back. It only matters from ${data['medical']['from']:,}, so an estimate is fine below that.")
        L = dict.fromkeys(LABELS[FORM], 0)
        J = self.schedule_adj(ret, fd, q, status, older, data, notes)
        L["5"] = sum(not p["can_be_claimed_as_dependent"] for p in people.values()) + len(fd["deps"])
        L["9"], L["10"], L["11"], L["12"] = F["11a"], self.tax_add_back(fd, status), J["6"], F["12e"]
        r = data["certain_dependents"]
        L["13"] = r["each"] * max(0, len(fd["deps"]) - 1) if status in r["statuses"] else 0
        L["14"] = self.low_middle(L["9"], status, L["5"], data)
        L["15"] = J["28"]
        L["17"] = max(0, L["9"] + L["10"] + L["11"] - L["12"] - L["13"] - L["14"] - L["15"])
        L["18"] = L["22"] = L["23"] = income_tax(L["17"], status, data)
        R, W, more = self.schedule_rc(ret, fd, q, L["5"], older, data, notes)
        L["24"] = R.get("26", 0)
        L["25a"], only_here = self.working_families(ret, fd, data)
        L["25"] = percent(L["25a"], data["working_families"]["percent"])
        L["27"] = dollars(sum(self.withheld(ret, fd).values()))
        L["30"], L["31"] = self.estimated(ret) + self.last_years_credit(q, "It's line 41 of last year's Form PIT-1."), self.extension(q)
        L["32"] = sum(L[k] for k in ("24", "25", "27", "30", "31"))
        L["33"] = L["38"] = max(0, L["23"] - L["32"])
        L["39"] = L["42"] = max(0, L["32"] - L["23"])

        u = data["underpayment"]
        if L["22"] >= u["from"] and (L["27"] + L["30"]) * 100 < L["22"] * u["paid_percent"]:
            notes.append("New Mexico may charge a penalty for paying too little during the year. Line 34 is left out, and the state sends a bill if there's any. There's none if what they paid is at least last year's tax. Form RPD-41272 works it out.")
        if 0 < L["42"] <= data["smallest_refund"]:
            notes.append("New Mexico only sends a refund of $1 or less if they ask for it in a signed letter.")
        if ret.get("qualifying_person_name"):
            notes.append("New Mexico: the child credit on Schedule PIT-RC, line 25, only counts children who are dependents on this return. The child who isn't one may still qualify. Ask the state at 866-285-2996.")
        if only_here:
            notes.append("New Mexico gives its working families credit from age 18, so there's one here even though the federal return has no earned income credit.")

        values = {FORM: L, ADJ: J if J["6"] or J["28"] else {}, RC: R if R.get("26") else {}, CARE: W if R.get("26") else {}, VOUCHER: {"Amount": L["38"]} if L["38"] else {}}
        cover = [("Federal adjusted gross income (line 9)", L["9"])]
        cover += [(name, x) for name, x in (("Additions (lines 10 and 11)", L["10"] + L["11"]), ("Federal deduction (line 12)", -L["12"]), ("Dependents deduction and income exemption (lines 13 and 14)", -(L["13"] + L["14"])), ("Other deductions and exemptions (line 15)", -L["15"])) if x]
        cover += [("Taxable income (line 17)", L["17"]), ("Tax (line 18)", L["18"])]
        cover += [(name, x) for name, x in (("Rebates and credits (line 24)", L["24"]), ("Working families tax credit (line 25)", L["25"]), ("New Mexico tax withheld (line 27)", L["27"]), ("Other payments (lines 30 and 31)", L["30"] + L["31"])) if x]
        st = {"refund": L["42"], "owed": L["38"], "cover": cover, "sheets": line_sheets(LABELS, values, ALWAYS), "L": L, "J": J, "R": R, "W": W, "only_here": only_here, "tribal": {} if "12" in J else self.tribal(fd, q), **more}
        return dict(st, fill_in=self.fill_in(ret, fd, st, older, data))

    # ------------------------------------------------ paper

    def forms(self, ret, fd, st, private, folder):
        """Page PIT-1-24: the federal return goes along only with big losses."""
        losses = sum(max(0, -c["31"]) for c in fd["sc"]) + (fd["sd"] or {}).get("21", 0)
        return [(FEDERAL_COPY, None)] if losses > st["data"]["federal_copy_over"] else []

    def fill_in(self, ret, fd, st, older, data):
        sheets, people = st["sheets"], fd["people"]
        out = [("Write in whole dollars.", "Commas are fine. Don't write dollar signs or decimal points. Put a minus sign in front of a number below zero."),
               "Every form: your name and Social Security number at the top, the same as on your driver's license or ID.",
               "Form PIT-1, lines 1 to 3: " + ("both names, both" if len(people) > 1 else "your name,") + " Social Security number" + ("s" if len(people) > 1 else "") + " and your address."]
        for n, (who, p) in enumerate(people.items(), 1):
            marks = [f"box {n}{b}" for b, yes in (("c", p.get("blind")), ("d", who in older)) if yes]
            out.append(f"Form PIT-1, line {n}: write R in box {n}e, and {p['_born'].strftime('%m/%d/%Y')} in box {n}f." + (f" Mark {' and '.join(marks)}." if marks else ""))
        if self.extended(ret[KEY]):
            out.append(f"Form PIT-1, line 6a: mark the extension box. Line 6b: the date it ends, which is 10/15/{data['year'] + 1} for a federal extension.")
        out.append(f"Form PIT-1, line 7: mark {STATUS[fd['status']]}." + (f" Write {ret['qualifying_person_name']} on line 4a next to it." if fd["status"] == "hoh" and ret.get("qualifying_person_name") else ""))
        out += [f"Form PIT-1, line 8: {d['first']} {d['last']}, {d['_born'].strftime('%m/%d/%Y')}, and the Social Security number." for d in fd["deps"]]
        if not st["L"]["5"]:
            out.append("Form PIT-1, line 5: write 00, because someone else can claim you.")
        if fd["itemized"]:
            out.append("Form PIT-1, line 12a: mark the box, because you itemized on the federal return.")
        out.append("Form PIT-1, line 18a: R.")
        if st["only_here"]:
            out.append("Form PIT-1, line 25b: mark the box. Your credit comes from New Mexico's own rule and not from the federal return.")
        if st["refund"]:
            out.append("Form PIT-1, page 2, RE.1 to RE.4: your bank's routing number, your account number, the type of account, and No if the account is in the US. Leave all four blank to get a check.")
        if ADJ in sheets:
            if "12" in st["J"]:
                out.append("Schedule PIT-ADJ, line 12: mark box 12a.")
            out += [f"Schedule PIT-ADJ, line {'11a' if who == 'taxpayer' else '11b'}: {nation}." for who, (nation, x) in st["tribal"].items() if x]
        if RC in sheets:
            out += [f"Schedule PIT-RC, Statement {k}: " + ("mark TRUE for " + " and ".join(who) + (" only" if len(who) < len(people) else "") if who else "leave it blank") + "." for k, who in st["true"].items()]
            if st["helped"]:
                out.append("Schedule PIT-RC, line 16b: mark the box, because the government paid part of the rent.")
            if st["county"]:
                out.append(f"Schedule PIT-RC, line 18: mark box {st['county']}.")
        if CARE in sheets:
            ages = {d["first"]: data["year"] - d["_born"].year for d in fd["deps"]}
            out.append(f"{CARE}: the tax year is {data['year']}. Read questions 1 and 2, and mark True for each one that is.")
            for i, child in enumerate(st["care"], 1):
                name = f'write "same child" for {child}' if child in st["care"][:i - 1] else child
                out.append(f"{CARE}, row {i}, columns A and B: {name}, age {ages[child]}.")
        if VOUCHER in sheets:
            out.append(f"Form PIT-PV: the tax year is {data['voucher_date']}. Fill in your names, address and Social Security numbers.")
        return out

    def attachments(self, st):
        J, R = st["J"], st["R"]
        out = [("Add your W-2s,", "and every 1099 that shows New Mexico tax withheld.")]
        if J.get("10"):
            out.append(("Add Forms RRB-1099 and RRB-1099-R,", "for the railroad retirement on Schedule PIT-ADJ, line 10."))
        if J.get("7", 0) > J["1"]:
            out.append(("Add a short note about Schedule PIT-ADJ, line 7.", "Say which New Mexico bonds paid interest that the federal return taxes."))
        if R.get("22"):
            out.append((f"Add copies of the {CARE} and a Form PIT-CG from each caregiver.", "Keep the originals. The caregiver fills in Form PIT-CG: https://realfile.tax.newmexico.gov/pit-cg.pdf"))
        if R.get("18c"):
            out.append(("Add your property tax bill", "if your mailing address isn't in the county you marked on Schedule PIT-RC."))
        if R.get("24"):
            out.append(("Add the special needs certificate for each adopted child", "the first year you claim the credit for them."))
        return out

    def filing(self, ret, fd, st, private):
        owed, data = st["owed"], st["data"]
        return {
            "sign": "Form PIT-1, page 2", "ssn_where": "They go on every form.", "fill_in": st["fill_in"],
            "print": "Use plain white letter paper and a good printer. Set the scale to None or 100%. New Mexico doesn't take photocopied forms.",
            "write": [("Use blue or black ink,", "not a pencil.")],
            "attach": [("Under your signature, write your driver's license or state ID number,", "its state and its expiration date. " + ("Your spouse does too. " if len(fd["people"]) > 1 else "") + "Write NONE if you don't have one, or DECLINED if you'd rather not say. Add your phone number and email."),
                       *self.attachments(st)],
            "stack": "Put the W-2s and 1099s last. Don't staple or tape anything." + (" If you pay by check, the check goes on the very top, loose." if owed else ""),
            "pay": "It's free with an electronic check at https://tap.state.nm.us. To pay by mail, make a check out to \"New Mexico Taxation and Revenue Department\". Write your Social Security number, \"PIT-PV\" and "
                   f"\"{ret['tax_year']} PIT-1\" on it, and send it with Form PIT-PV. Cut Form PIT-PV only on the dotted line. If you pay online, leave the voucher out and mail the return to {', '.join(data['mail'][1:])}. After the due date the state adds a penalty and interest.",
            "address": data["mail_with_payment"] if owed else data["mail"],
            "online": "Filing online is easier than paper, and it's free: https://tap.state.nm.us. You can type these same numbers there, and the refund comes sooner.",
        }
