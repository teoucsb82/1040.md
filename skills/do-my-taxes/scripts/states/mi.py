"""Michigan, full-year residents: Form MI-1040 with Schedules 1 and W, Form 4884 for pensions and MI-1040CR for the property tax credit. The state locks its forms, so the packet lists what to type on each line."""
from datetime import date, timedelta
from decimal import Decimal as D

from common import InputError, Unsupported, by_status, day, dollars, flag, money
from credits import person
from income import birthday_plus
from states.base import FEDERAL_COPY, State

KEY = "michigan"
# What a 1099-R's money is. Only the first three go on Form 4884.
KINDS = {"private": "Private", "public": "Public", "fire_police": "Public", "military": None, "railroad": None, "not_qualifying": None}
CONDITIONS = ("deaf", "blind", "hemiplegic", "paraplegic", "quadriplegic", "disabled")
RENTALS = ("regular", "mobile_home_lot", "subsidized", "service_fee")
OTHER_INCOME = {"child_support": "22", "gifts": "24", "ssi_and_child_benefits": "21", "public_assistance": "27", "disability_compensation": "26", "other": "25"}
LABELS = {
    "MI-1040": {"9a#": "Number of exemptions", "9a": "Exemptions", "9b#": "Number of special exemptions", "9b": "Special exemptions", "9c#": "Number of disabled veterans", "9c": "Disabled veteran exemptions",
                "9d#": "Number of stillbirth certificates", "9d": "Stillbirth exemptions", "9e": "Claimed as a dependent", "9f": "Total exemptions", "10": "Federal adjusted gross income", "11": "Additions, from Schedule 1",
                "12": "Lines 10 and 11", "13": "Subtractions, from Schedule 1", "14": "Income subject to tax", "15": "Exemption allowance", "16": "Taxable income", "17": "Tax", "20a": "Organ donation costs", "20b": "Organ donation credit",
                "21": "Income tax", "24": "Use tax", "25": "Total tax", "26": "Property tax credit", "28a": "Federal earned income credit", "28b": "Michigan earned income credit", "31": "Michigan tax withheld, from Schedule W",
                "32": "Estimated tax, extension payment and credit from last year", "34": "Total credits and payments", "36": "You owe", "37": "Overpayment", "39": "Refund"},
    "Schedule 1": {"1": "Interest from other states' bonds", "2": "Self-employment tax deduction", "9": "Total additions", "10": "US government interest", "11": "Military and railroad retirement", "14": "Taxable Social Security and military pay",
                   "16": "Michigan state and city tax refunds", "17": "Michigan 529 and MiABLE savings", "18": "Michigan Education Trust", "24A": "Filer: year of birth", "24B": "Filer: age on December 31", "24E": "Spouse: year of birth", "24F": "Spouse: age on December 31",
                   "25": "Tier 2 Michigan Standard Deduction", "26": "Tier 3 Michigan Standard Deduction", "27": "Retirement and pension benefits, from Form 4884", "28": "Dividend, interest and capital gains deduction",
                   "29": "Lines 10 to 28", "31": "Total subtractions"},
    "MI-1040CR": {"9": "Taxable value of your home", "10": "Property taxes", "11": "Rent", "12": "23% of line 11", "13": "Lines 10 and 12", "14": "Wages", "15": "Interest and dividends", "16": "Business income", "18": "Pensions and IRAs", "19": "Capital gains less losses",
                  "20": "Other taxable income", "21": "Social Security, SSI and railroad benefits", "22": "Child support and foster care payments", "23": "Unemployment", "24": "Gifts and bills others paid, over $300", "25": "Other nontaxable income",
                  "26": "Workers' and veterans' disability pay", "27": "FIP and other MDHHS benefits", "28": "Lines 14 to 27", "29": "Line 28", "30": "Adjustments from federal Schedule 1", "31": "Health insurance premiums", "32": "Lines 30 and 31",
                  "33": "Total household resources", "34": "Tax that isn't refunded", "35": "Line 13 minus line 34", "36": "Line 35", "37": "Percentage from Table A", "38": "Line 36 times line 37", "39": "Line 35, up to the limit", "40": "Line 35", "41": "60% of line 40",
                  "42": "Credit before the income limit", "43": "Percentage from Table B", "44": "Property tax credit", "45": "Taxable value of the home where you lived on December 31", "46": "Taxable value of the home you moved from",
                  "47A": "Days in the home you moved into", "47B": "Days in the home you moved from", "48A": "Percent of the year, moved into", "48B": "Percent of the year, moved from", "49A": "2025 property taxes, moved into", "49B": "2025 property taxes, moved from",
                  "50A": "Taxes for those days, moved into", "50B": "Taxes for those days, moved from", "51": "Taxes that count", "53": "Total rent", "55": "Rent in subsidized or service fee housing", "56": "10% of line 55"},
    "Form 4884": {"4": "Filer: year of birth", "5": "Spouse: year of birth", "7c": "Late spouse: year of birth", "9": "Limit for pensions", "10": "Military and railroad retirement, from Schedule 1", "11": "Line 9 minus line 10", "12": "Public benefits",
                  "13": "Line 11 minus line 12", "14": "Private benefits", "15": "Line 13 or 14, whichever is less", "16": "Section A total", "17": "Section B total", "18": "Section C total", "19": "Section D total"},
}
SECTION_LINE = {"A": "16", "B": "17", "C": "18", "D": "19"}
ALWAYS = {"MI-1040": ("10", "14", "16", "17", "21", "24", "25"), "MI-1040CR": ("33", "34", "43", "44")}      # typed even when they're zero


def part(amount, percent):
    return dollars(D(amount) * D(str(percent)) / 100)


def from_rows(rows, x):
    """The value for the first row that x doesn't go over, or the last one."""
    return next((v for top, v in rows if x <= top), rows[-1][1])


def by(born, text):
    return born <= date.fromisoformat(text)


def reached(born, age, on):
    """Michigan counts a birthday as the day before."""
    return birthday_plus(born, age, 0) - timedelta(days=1) <= on


def use_tax_estimate(agi, data):
    table = data["use_tax"]
    return next((tax for top, tax in table["rows"] if agi <= top), None) or part(agi, table["percent_above"])


def section(name, public, private, military, exempt, status, r):
    """What one section of Form 4884 allows (Worksheets 3.1 to 3.3). exempt is how many of boxes 24C and 24G are checked."""
    room = max(0, by_status(r["private_limit"], status) - military)
    if name == "D":
        return min(part(room, r["phase_in_percent"]), public + private)
    total = public + min(max(0, room - public), private)
    extra = exempt * r["exempt_each"]
    return {"A": total, "B": min(total, by_status(r["standard"], status) + extra), "C": min(total, extra)}[name]


class Michigan(State):
    CODE, NAME, KEY, AGENCY = "MI", "Michigan", KEY, "Michigan Department of Treasury"
    SAME_TAX = ("IL", "IN", "KY", "MN", "OH", "WI")
    PRINTS = False
    OPTIONAL = ("extension_payment", "stillbirth_certificates", "organ_donation_costs")
    WANTS_EMPLOYER_IDS = False

    # ------------------------------------------------ answers

    def listed(self, q, key, why):
        x = q.get(key)
        if not isinstance(x, list):
            raise InputError(f"{KEY}.{key} is missing. {why} Use [] if none.")
        return x

    def late_spouse(self, q, fd, year):
        """Someone whose spouse died before this year, and who hasn't remarried, can use that spouse's year of birth."""
        if fd["status"] == "mfj":
            return None
        x = q.get("late_spouse")
        if not isinstance(x, dict):
            raise InputError(f"{KEY}.late_spouse is missing. If their husband or wife died before {year} and they haven't remarried, it needs birth_date, death_date and claimed_on_last_joint_return. Otherwise use {{}}.")
        if not x:
            return None
        born, died = (day(x.get(k), f"{KEY}.late_spouse.{k}") for k in ("birth_date", "death_date"))
        if died.year >= year:
            raise InputError(f"{KEY}.late_spouse is for someone who died before {year}. For a death in {year}, a joint return is usual.")
        return {"born": born, "died": died, "qualifies": flag(x, "claimed_on_last_joint_return", f"{KEY}.late_spouse")}

    def special(self, q, fd, data):
        """{who: condition}. The federal return already knows who's blind."""
        x = q.get("special_exemptions")
        if not isinstance(x, dict):
            raise InputError(f"{KEY}.special_exemptions is missing. It's anyone on the return who is {', '.join(CONDITIONS[:-1])} or totally and permanently disabled, like {{\"taxpayer\": \"deaf\"}}. Use {{}} if nobody.")
        out = {who: "blind" for who, p in fd["people"].items() if p["blind"]}
        for who, why in x.items():
            p = person(who, fd["people"], fd["deps"], f"{KEY}.special_exemptions")
            if why not in CONDITIONS:
                raise InputError(f"{KEY}.special_exemptions: {who} must be one of {', '.join(CONDITIONS)}.")
            if why == "disabled" and by(p["_born"], data["exemptions"]["disabled_not_if_born_by"]):
                raise InputError(f"{KEY}.special_exemptions: {who} turned 66 too early for \"disabled\" to count. Take it out.")
            out[who] = why
        return out

    def savings(self, q, key, plan, limit):
        total = 0
        for i, x in enumerate(self.listed(q, key, f"It's what they put in {plan}: [{{\"plan\": \"for Ana\", \"contributed\": 1200, \"withdrawn\": 0}}], one entry for each one."), 1):
            put, out = (self.amount(x, f"{key} #{i}.{k}", why) for k, why in (("contributed", "It's what they put in this year."), ("withdrawn", "It's what was taken out this year, for costs that qualify or as a rollover.")))
            total += max(0, put - out)
        return min(total, limit)

    def pensions(self, ret, fd, late):
        """Each 1099-R that's taxed, with what Michigan needs to know."""
        out = []
        for i, x in enumerate(ret["retirement_income"], 1):
            name, code = f"retirement_income #{i}", str(x["code"]).upper()
            whole = dollars(money(x["box1"] if x["kind"] == "ira" else x.get("box2a")))
            taxed = 0 if code in ("G", "Q") else whole - sum(dollars(money(x.get(k))) for k in ("rolled_over", "charity_direct"))
            if not taxed:
                continue
            kind = x.get("michigan_kind")
            if kind not in KINDS:
                raise InputError(f"{name}: michigan_kind must be one of {', '.join(KINDS)}. references/states/mi.md says which.")
            row = {"x": x, "who": x.get("owner") or "taxpayer", "kind": kind, "amount": taxed, "code": code, "exempt": False, "retired": False, "late": False}
            if KINDS[kind]:
                if code == "1":
                    raise InputError(f"{name}: code 1 means it was taken out early, and Michigan taxes that. Use not_qualifying.")
                if code == "4":
                    if not (late and (late["qualifies"] or kind == "fire_police")):
                        raise Unsupported(f"{name}: code 4 means a survivor's benefit. This skill only does Michigan's subtraction for an unremarried widow or widower who took a retirement or Social Security subtraction on their last joint return. "
                                          "If it came from someone else, use not_qualifying.")
                    row["late"] = True
                elif late and x.get("michigan_from_late_spouse"):
                    row["late"] = True
                if kind != "private":
                    row["exempt"] = flag(x, "michigan_ssa_exempt", name)
                    row["retired"] = row["exempt"] and flag(x, "michigan_retired_by_2013", name)
            out.append(row)
        return out

    # ------------------------------------------------ Schedule 1

    def older_people(self, fd, S, rows, late, exemptions, data, year):
        """Lines 24 to 28: the standard deduction by year of birth or Form 4884, whichever takes off more."""
        r, status, end, people = data["retirement"], fd["status"], date(year, 12, 31), fd["people"]
        older = min(p["_born"] for p in people.values())
        rows = [x for x in rows if KINDS[x["kind"]]]
        public, private = (sum(x["amount"] for x in rows if KINDS[x["kind"]] == k) for k in ("Public", "Private"))
        military = S.get("11", 0)
        exempt = {x["who"] for x in rows if x["exempt"]}
        retired = {x["who"] for x in rows if x["retired"]}
        if late and exempt:
            raise Unsupported("Michigan has more rules for a widow or widower with a pension from a job that didn't pay into Social Security. This skill doesn't have them.")
        ages_62_to_79 = not by(older, r["tier_1_born_by"]) and by(older, r["turned_62_born_by"])
        checked = {who for who in exempt if ages_62_to_79 or who in retired}                                # boxes 24C and 24G
        checked_too = {who for who in retired if not by(people[who]["_born"], r["tier_2_born_by"])}         # boxes 24D and 24H

        choices, tier = {}, ""
        if not by(older, r["tier_1_born_by"]) and by(older, r["turned_67_born_by"]):        # Worksheet 2
            tier_2 = by(older, r["tier_2_born_by"])
            both = checked if tier_2 else checked & checked_too
            amount = max(0, by_status(r["standard"], status) + len(both) * r["exempt_each"] - S.get("military_pay", 0) - military)
            tier = "25" if tier_2 or both else "26"
            if tier == "26":
                amount = max(0, amount - S.get("social_security", 0) - exemptions)
            choices[tier] = amount

        # "Which Section of Form 4884 Should I Complete?" The key person is the older of the two.
        widow = late and late["qualifies"]
        key, on = (late["born"], late["died"]) if widow and late["born"] < older else (older, end)
        phase_in = by(key, r["phase_in_born_by"]) or by(older, r["phase_in_born_by"])
        if not rows:
            sections = ""
        elif any(x["kind"] == "fire_police" for x in rows) or by(key, r["tier_1_born_by"]):
            sections = "A"
        elif reached(key, r["standard_age"], on):
            sections = "D"
        elif key != older and by(key, r["tier_2_born_by"]):
            sections = "BD"
        else:
            sections = ("B" if checked & retired else "C" if checked else "") + "D" * phase_in
        choices.update({s: section(s, public, private, military, len(checked), status, r) for s in sections})

        choice = max(choices, key=choices.get, default="")          # the standard deduction comes first, so it wins a tie
        amount = choices.get(choice, 0)
        if not amount:
            choice = ""
        S["27" if choice in SECTION_LINE else choice or "27"] = amount

        widow_of_senior = bool(late and by(late["born"], r["tier_1_born_by"]) and reached(late["born"], data["investment_income_age"], late["died"]))
        if by(older, r["tier_1_born_by"]) or widow_of_senior:
            F = fd["f1040"]
            earned = F["2b"] + F["3b"] + max(0, F["7a"]) - S.get("10", 0)       # US interest is already off on line 10
            S["28"] = min(max(0, by_status(data["investment_income"], status) - military - S.get("27", 0)), max(0, earned))
        P = {}
        if choice in SECTION_LINE:
            P = {"4": people["taxpayer"]["_born"].year, "5": people["spouse"]["_born"].year if "spouse" in people else 0, SECTION_LINE[choice]: amount}
            if late and (key != older or any(x["late"] for x in rows)):
                P["7c"] = late["born"].year
            if choice == "A":
                limit = by_status(r["private_limit"], status)
                P.update({"9": limit, "10": military, "11": max(0, limit - military), "12": public, "14": private})
                P["13"] = max(0, P["11"] - public)
                P["15"] = min(P["13"], private)
        if any(S.get(k) for k in ("25", "26", "27", "28")):
            for who, (a, b) in zip(people, (("24A", "24B"), ("24E", "24F"))):
                S[a], S[b] = people[who]["_born"].year, year - people[who]["_born"].year
        boxes = [box for who, c, d in (("taxpayer", "24C", "24D"), ("spouse", "24G", "24H")) for box, on in ((c, who in checked), (d, who in checked_too)) if on]
        return {"choice": choice, "choices": choices, "P": P, "boxes": boxes, "rows": rows, "widow_28": widow_of_senior and bool(S.get("28")), "fire": any(x["kind"] == "fire_police" for x in rows),
                "6b": not by(older, r["turned_67_born_by"]) and bool(retired)}

    def schedule_1(self, ret, fd, q, late, exemptions, data):
        F, s1, S, status, year = fd["f1040"], fd["s1"] or {}, {}, fd["status"], ret["tax_year"]
        S["1"] = 0
        for i, x in enumerate(ret["tax_exempt_interest"], 1):
            name, whole = f"tax_exempt_interest #{i}", dollars(money(x.get("amount")))
            if x.get("michigan_exempt") is None:
                raise InputError(f"{name}: michigan_exempt is missing. It's the part from Michigan, its cities and schools, or a US territory. Michigan taxes the rest. Enter 0 if none.")
            mine = dollars(money(x["michigan_exempt"], f"{name} michigan_exempt"))
            if mine > whole:
                raise InputError(f"{name}: michigan_exempt is more than the whole amount.")
            S["1"] += whole - mine
        S["2"] = s1.get("15", 0)
        S["9"] = S["1"] + S["2"]
        S["10"] = self.government_interest(fd, q)

        rows = self.pensions(ret, fd, late)
        S["11"] = sum(x["amount"] for x in rows if x["kind"] in ("military", "railroad"))
        railroad = {flag(x, "michigan_railroad", f"ssa_1099 #{i}") for i, x in enumerate(ret["ssa_1099"], 1)}
        if F["6b"] and (len(railroad) > 1 or (railroad == {True} and len(ret["ssa_1099"]) > 1)):
            raise Unsupported("Michigan wants the taxable part of each railroad retirement statement on its own, and they have more than one statement. This skill can't split it yet.")
        S["11" if railroad == {True} else "social_security"] = F["6b"] + (S["11"] if railroad == {True} else 0)

        military = self.listed(q, "military_w2s", "It's which W-2s are for active duty in the US Armed Forces, by their place in w2s, such as [1].")
        if any(not isinstance(n, int) or not 1 <= n <= len(fd["w2s"]) for n in military):
            raise InputError(f"{KEY}.military_w2s has a number with no W-2. The first W-2 is 1.")
        S["military_pay"] = sum(dollars(money(fd["w2s"][n - 1]["box1"])) for n in set(military))
        S["14"] = S.get("social_security", 0) + S["military_pay"]
        if s1.get("1") and flag(q, "state_refund_from_michigan", KEY):
            S["16"] = s1["1"]
        limit = by_status(data["savings_limit"], status)
        S["17"] = self.savings(q, "college_savings", "a Michigan 529 plan (MESP or the MI 529 Advisor Plan)", limit) + self.savings(q, "able_savings", "MiABLE, Michigan's ABLE plan", limit)
        S["18"] = self.amount(q, "education_trust", "It's what they paid or gave to the Michigan Education Trust, the state's prepaid tuition plan.")
        st = self.older_people(fd, S, rows, late, exemptions, data, year)
        S["29"] = S["31"] = sum(S.get(k, 0) for k in ("10", "11", "14", "16", "17", "18", "25", "26", "27", "28"))
        return dict(st, S=S, pensions=rows, military=sorted(set(military)))

    # ------------------------------------------------ Schedule W

    def withholding(self, ret, fd, st):
        """The two tables. Each row is typed in whole dollars, so the totals add those."""
        one = [(w["owner"], w["employer"], dollars(money(w["box1"])), t) for i, (w, _, t) in enumerate(self.w2s(fd), 1) if t or i in st["military"]]
        two = [(who, payer, income, t) for kind, who, payer, income, t in self.payers(ret, fd["people"]) if kind != "R"]
        taxed = {id(x["x"]): x for x in st["pensions"]}
        for x in ret["retirement_income"]:          # military and railroad money is listed even with nothing withheld
            row, held = taxed.get(id(x)), money(x.get("michigan_withheld"))
            if held or (row and row["kind"] in ("military", "railroad")):
                two.append((x.get("owner") or "taxpayer", x["payer"], row["amount"] if row else 0, held))
        if fd["f1040"]["6b"]:
            two += [(x.get("owner") or "taxpayer", "Railroad Retirement Board", fd["f1040"]["6b"], D(0)) for x in ret["ssa_1099"] if x["michigan_railroad"]]
        if len(one) > 5 or len(two) > 5:
            raise Unsupported("They have more than five W-2s or 1099s for Schedule W, so it needs a second Schedule W. This skill doesn't do that yet.")
        W = {"4": sum(dollars(t) for *_, t in one), "5": sum(dollars(t) for *_, t in two)}
        W["6"] = W["4"] + W["5"]
        return one, two, W

    # ------------------------------------------------ MI-1040CR

    def resources(self, ret, fd, c, r, H):
        """Total household resources: nearly all money that came in, taxed or not."""
        F, s1 = fd["f1040"], fd["s1"] or {}
        other = c.get("other_income")
        if not isinstance(other, dict):
            raise InputError(f"{KEY}.property_tax_credit.other_income is missing. It needs {', '.join(OTHER_INCOME)}.")
        more = {line: self.amount(other, f"property_tax_credit.other_income.{k}", "Michigan counts money that isn't taxed too.") for k, line in OTHER_INCOME.items()}
        care = (fd["care"] or {}).get("lines", {})
        reimbursed = max(0, care.get("12", 0) + care.get("13", 0) - care.get("14", 0) - F.get("1e", 0))
        retirement = F["4b"] + F["5b"]
        for i, x in enumerate(ret["retirement_income"], 1):
            retirement += dollars(money(x.get("charity_direct")))
            if str(x["code"]).upper() == "Q":
                retirement += self.amount(x, "michigan_roth_earnings", f"For retirement_income #{i}, it's how much of this Roth money is above everything they ever put in.")
        H.update({"14": F["1a"], "15": F["2a"] + F["2b"] + F["3b"], "16": max(0, s1.get("3", 0)), "18": retirement, "19": F["7a"], "20": s1.get("9", 0) + F.get("1e", 0),
                  "21": sum(dollars(money(x["box5"])) for x in ret["ssa_1099"]) + more["21"] - self.amount(c, "property_tax_credit.medicare_premiums", "It's what Medicare took out of Social Security. The SSA-1099 shows it."),
                  "22": more["22"], "23": s1.get("7", 0), "24": max(0, more["24"] - r["gifts_free"]), "25": more["25"] + reimbursed, "26": more["26"], "27": more["27"]})
        if H["21"] < 0:
            raise InputError(f"{KEY}.property_tax_credit.medicare_premiums is more than the Social Security it came out of.")
        H["28"] = H["29"] = sum(H[str(n)] for n in range(14, 28) if str(n) in H)
        H["30"] = F["10"]
        H["31"] = self.amount(c, "property_tax_credit.health_premiums", "It's health, dental, vision and drug insurance they paid for themselves with taxed money. Leave out Medicare taken from Social Security, anything their employer took out before tax, "
                              "and anything the premium tax credit paid.")
        H["32"] = H["30"] + H["31"]
        H["33"] = H["29"] - H["32"]

    def housing(self, c, r, H, notes):
        """Lines 9 to 13, with Parts 3 to 5. Returns the rent."""
        homes, rentals = ([dict(x) for x in self.listed(c, k, f"In property_tax_credit, it's {why}")] for k, why in (("homes", "each Michigan home they owned and lived in."), ("rentals", "each Michigan home they rented.")))
        days = 0
        for i, x in enumerate(homes, 1):
            name = f"property_tax_credit.homes #{i}"
            x["_value"], x["_tax"] = (self.amount(x, f"{name}.{k}", "The property tax bill or assessment notice shows it.") for k in ("taxable_value", "property_taxes"))
            x["_end"] = flag(x, "home_on_december_31", f"{KEY}.{name}")
            if not isinstance(x.get("days"), int) or not 1 <= x["days"] <= 365:
                raise InputError(f"{KEY}.{name}.days is missing. It's how many days of the year they lived there, 1 to 365.")
            days += x["days"]
        if len(homes) > 2 or (len(homes) == 2 and homes[0]["_end"] == homes[1]["_end"]):
            raise Unsupported("Michigan's property tax credit form has room for the home they moved from and the one they moved into. They have something else.")
        months = 0
        for i, x in enumerate(rentals, 1):
            name = f"property_tax_credit.rentals #{i}"
            if x.get("kind") not in RENTALS:
                raise InputError(f"{KEY}.{name}: kind must be one of {', '.join(RENTALS)}.")
            if not isinstance(x.get("months"), int) or not 1 <= x["months"] <= 12:
                raise InputError(f"{KEY}.{name}.months is missing. It's 1 to 12.")
            months += x["months"]
            lot = r["mobile_home_tax_a_month"] if x["kind"] == "mobile_home_lot" else 0
            x["_rent"] = max(0, self.amount(x, f"{name}.monthly_rent", "It's only what they paid themselves.") - lot)
            x["_total"], x["_lot"] = x["_rent"] * x["months"], lot * x["months"]
        if months > 12 or days > 365 or days + 28 * months > 365:
            raise InputError(f"{KEY}.property_tax_credit: the days and months add up to more than a year. They can only claim one home at a time.")
        if {"subsidized", "service_fee"} <= {x["kind"] for x in rentals}:
            raise Unsupported("They lived in both subsidized and service fee housing. The Michigan form has one line for the rent of both, so this skill can't fill it in.")

        fine = [x for x in homes if x["_value"] <= r["taxable_value_limit"]]
        if len(fine) < len(homes):
            notes.append(f"Michigan gives no property tax credit for a home with a taxable value above ${r['taxable_value_limit']:,}, so that home isn't counted.")
        H["9"] = next((x["_value"] for x in sorted(fine, key=lambda x: not x["_end"])), 0)
        taxes = 0
        for x in fine:
            if days == 365 and len(homes) == 1:
                taxes = x["_tax"]
                continue
            col = "A" if x["_end"] else "B"
            percent = (D(x["days"]) * 100 / 365).quantize(D("0.01"))
            H.update({"45" if x["_end"] else "46": x["_value"], f"47{col}": x["days"], f"48{col}": str(percent), f"49{col}": x["_tax"], f"50{col}": part(x["_tax"], percent)})
            taxes = H["51"] = H.get("51", 0) + H[f"50{col}"]
        H["53"] = sum(x["_total"] for x in rentals if x["kind"] in ("regular", "mobile_home_lot"))
        H["55"] = sum(x["_total"] for x in rentals if x["kind"] in ("subsidized", "service_fee"))
        service = any(x["kind"] == "service_fee" for x in rentals)
        H["56"] = part(H["55"], r["service_fee_percent"]) if service else 0
        H["10"] = taxes + H["56"] + sum(x["_lot"] for x in rentals)
        H["11"] = H["53"] + (0 if service else H["55"])
        H["12"] = part(H["11"], r["rent_percent"])
        H["13"] = H["10"] + H["12"]
        return H["53"] + H["55"], rentals

    def property_tax_credit(self, ret, fd, q, late, special, data, notes):
        c, r, year = q.get("property_tax_credit"), data["property_tax_credit"], ret["tax_year"]
        if not isinstance(c, dict):
            raise InputError(f"{KEY}.property_tax_credit is missing. Renters and homeowners with less than about ${r['resources_limit']:,} coming in can get up to ${r['most']:,}. Use {{}} only if they can't or don't want to claim it.")
        if not c:
            return None
        if flag(c, "needs_another_form", f"{KEY}.property_tax_credit"):
            raise Unsupported("Their property tax credit needs Form MI-1040CR-2, or rules this skill doesn't have. It can still do the rest of the Michigan return if they leave the credit out and file it later. The deadline is four years away.")
        H = {}
        rent, rentals = self.housing(c, r, H, notes)
        blind = any(p["blind"] for p in fd["people"].values()) or "blind" in [special.get(w) for w in fd["people"]]
        if blind and H["9"]:
            raise Unsupported("Homeowners who are blind can use Form MI-1040CR-2 if it gives them more. This skill doesn't have that form.")
        self.resources(ret, fd, c, r, H)
        thr, end = H["33"], date(year, 12, 31)
        senior = any(by(p["_born"], r["born_by_for_65"]) for p in fd["people"].values()) or bool(late and reached(late["born"], data["investment_income_age"], late["died"]))
        disabled = any(w in special for w in fd["people"])
        before = self.amount(c, "property_tax_credit.rent_before_moving", "If they moved from one rental to another in the last two years, it's the last month's rent at the old one.") if senior and rent else 0
        if thr > r["resources_limit"]:
            notes.append(f"No Michigan property tax credit: total household resources are ${thr:,}, and the limit is ${r['resources_limit']:,}.")
            return None
        if not H["13"]:
            return None
        percent = r["percent_of_resources"]
        if senior or disabled:
            percent = next((p for top, p in r["low_income_percent"] if thr <= top), percent)
        H["34"] = max(0, part(thr, percent))
        H["35"] = max(0, H["13"] - H["34"])
        if disabled:
            H["39"] = credit = min(H["35"], r["most"])
        elif senior:
            H["36"], H["37"] = H["35"], from_rows(r["senior_percent"], thr)
            H["38"] = credit = min(part(H["36"], H["37"]), r["most"])
        else:
            H["40"] = H["35"]
            H["41"] = credit = min(part(H["40"], r["other_percent"]), r["most"])
        sheets = {}
        if H["27"]:
            if thr <= 0 or credit > thr:
                raise Unsupported("With MDHHS benefits and this little other money, Michigan's worksheet and its law can give different property tax credits. Ask Treasury, or a free VITA tax site.")
            left = max(0, thr - H["27"])
            share = (D(left) * 100 / thr).quantize(D("0.01"))
            sheets["MI-1040CR Worksheet 4"] = {"A": ("MDHHS benefits", H["27"]), "B": ("Total household resources", thr), "C": ("Line B minus line A", left), "D": ("Line C divided by line B", f"{share}%"), "E": ("Credit so far", credit), "F": ("Line E times line D", part(credit, share))}
            credit = part(credit, share)
        H["42"], H["43"] = credit, from_rows(r["phase_out"], thr)
        H["44"] = part(credit, H["43"])
        if senior and rent:
            paid = min(rent, before * 12) if before else rent
            share = part(max(0, thr), r["renter_65_percent_of_resources"])
            other = max(0, paid - share)
            best = min(max(H["44"], other), r["most"])
            sheets["MI-1040CR Worksheet 5"] = {"A": ("Line 42 times line 43", H["44"]), "B": ("Rent", paid), "C": ("40% of total household resources", share), "D": ("Line B minus line C", other), "E": ("The larger of A and D, for line 44", best)}
            H["44"] = best
        if not H["44"]:
            return None
        return {"H": H, "senior": senior, "disabled": disabled, "worksheets": sheets, "rentals": rentals}

    # ------------------------------------------------ the return

    def compute(self, ret, fd, q, data, notes):
        F, people, deps, status, year, x = fd["f1040"], fd["people"], fd["deps"], fd["status"], ret["tax_year"], data["exemptions"]
        code = q.get("school_district")
        if not (isinstance(code, str) and len(code) == 5 and code.isdigit() and code != "10000"):
            raise InputError(f"{KEY}.school_district must be the five-digit code of the public school district where they lived on December 31, {year}, in quotes. The list: {data['sources']['school_districts']}")
        if flag(q, "other_adjustments", KEY):
            raise Unsupported("Something they have needs a line of Michigan's Schedule 1 that this skill doesn't do yet.")
        if flag(q, "other_credits", KEY):
            raise Unsupported("They have a Michigan credit that this skill doesn't do yet.")
        claimed = [w for w, p in people.items() if p["can_be_claimed_as_dependent"]]
        if claimed and len(people) > 1:
            raise Unsupported("Someone else can claim one of the spouses. Michigan's exemption line doesn't cover that on a joint return.")
        late, special = self.late_spouse(q, fd, year), self.special(q, fd, data)
        veterans = self.listed(q, "disabled_veterans", "It's anyone on the return who is a veteran with a service-connected disability, like [\"taxpayer\"].")
        for who in veterans:
            person(who, people, deps, f"{KEY}.disabled_veterans")
        births = q.get("stillbirth_certificates", 0)
        if not isinstance(births, int) or isinstance(births, bool) or births < 0:
            raise InputError(f"{KEY}.stillbirth_certificates must be how many certificates they have.")

        L = {"9a#": 0 if claimed else len(people) + len(deps), "9b#": len(special), "9c#": len(set(veterans)), "9d#": births, "9e": x["claimed"] if claimed else 0, "10": F["11a"]}
        for line, each in (("9a", x["each"]), ("9b", x["special"]), ("9c", x["veteran"]), ("9d", x["stillbirth"])):
            L[line] = L[line + "#"] * each
        L["9f"] = L["15"] = sum(L[k] for k in ("9a", "9b", "9c", "9d", "9e"))
        st = self.schedule_1(ret, fd, q, late, L["9a"] + L["9d"], data)
        S = st["S"]
        L["11"], L["13"] = S["9"], S["31"]
        L["12"] = L["10"] + L["11"]
        L["14"] = max(0, L["12"] - L["13"])
        L["16"] = max(0, L["14"] - L["15"])
        L["17"] = part(L["16"], data["rate_percent"])
        L["20a"] = dollars(money(q.get("organ_donation_costs"), f"{KEY}.organ_donation_costs"))
        L["20b"] = min(L["20a"], data["organ_donation_limit"])
        L["21"] = max(0, L["17"] - L["20b"])
        sheets = {}
        if q.get("use_tax") == "table":
            if q.get("use_tax_big_purchases") is None:
                raise InputError(f"{KEY}.use_tax_big_purchases is missing. The table is only for things under $1,000. Enter what they paid for each thing of $1,000 or more with no sales tax, added up, or 0.")
            big = money(q["use_tax_big_purchases"], f"{KEY}.use_tax_big_purchases") * data["use_tax"]["percent"] / 100
            small = use_tax_estimate(L["10"], data)
            L["24"] = dollars(small + big)
            sheets["Worksheet 1 (use tax)"] = {"1": ("From Table 1", small), "2": ("6% of single purchases of $1,000 or more", f"{big:.2f}"), "3": ("Use tax", L["24"])}
        else:
            L["24"] = self.use_tax(q, L["10"], data["use_tax"])
        L["25"] = L["21"] + L["24"]

        cr = self.property_tax_credit(ret, fd, q, late, special, data, notes)
        H = cr["H"] if cr else {}
        L["26"], L["28a"] = H.get("44", 0), F["27a"]
        L["28b"] = part(L["28a"], data["eitc_percent"])
        one, two, W = self.withholding(ret, fd, st)
        L["31"] = W["6"]
        L["32"] = self.estimated(ret) + self.amount(q, "credit_from_last_year", f"It's the part of the {year - 1} Michigan refund they left with the state for {year}.") + dollars(money(q.get("extension_payment"), f"{KEY}.extension_payment"))
        L["34"] = sum(L[k] for k in ("26", "28b", "31", "32"))
        L["36"] = max(0, L["25"] - L["34"])
        L["37"] = L["39"] = max(0, L["34"] - L["25"])

        self.remarks(ret, fd, q, st, L, W, data, notes)
        cover = [("Federal adjusted gross income (line 10)", L["10"])]
        cover += [(name, n) for name, n in (("Additions (line 11)", L["11"]), ("Income Michigan doesn't tax (line 13)", -L["13"]), ("Exemptions (line 15)", -L["15"])) if n]
        cover += [("Michigan taxable income (line 16)", L["16"]), ("Income tax (line 21)", L["21"])]
        cover += [(name, n) for name, n in (("Use tax (line 24)", L["24"]), ("Property tax credit (line 26)", L["26"]), ("Michigan earned income credit (line 28b)", L["28b"]), ("Michigan tax withheld (line 31)", L["31"]), ("Other payments (line 32)", L["32"])) if n]
        return dict(st, refund=L["39"], owed=L["36"], cover=cover, sheets={**self.sheets(st, L, S, H, W, one, two, cr), **sheets, **(cr["worksheets"] if cr else {})},
                    L=L, H=H, W=W, cr=cr, special=special, veterans=veterans, claimed=bool(claimed), late=late, tables=(one, two))

    def remarks(self, ret, fd, q, st, L, W, data, notes):
        year = ret["tax_year"]
        notes.append("Some Michigan cities, such as Detroit and Grand Rapids, have their own income tax and return. This skill doesn't do those. If you lived or worked in one, check with that city.")
        away = sorted({r["state"] for w in fd["w2s"] for r in w.get("state") or [] if r.get("state") in self.SAME_TAX and money(r.get("tax"))})
        for code in away:
            notes.append(f"{code} withheld its own tax, but only Michigan taxes that pay. File with {code} to get it back, and give the employer that state's form to stop it.")
        if st["choices"]:
            names = {"25": "Tier 2 standard deduction", "26": "Tier 3 standard deduction", **{s: f"Form 4884, Section {s}" for s in SECTION_LINE}}
            options = ", ".join(f"{names[k]} ${n:,}" for k, n in st["choices"].items())
            notes.append(f"Michigan's choices for their age and pensions: {options}. The return uses the largest.")
        if L["21"] - (L["34"] - L["32"]) > data["underpayment_note_over"]:
            notes.append(f"Michigan may charge for paying too little during {year}. Treasury works it out and sends a bill, or they can file Form MI-2210. This packet leaves it out.")
        if (fd["s1a"] or {}).get("13") or (fd["s1a"] or {}).get("21"):
            notes.append(f"Michigan still taxes tips and overtime on {year} returns. Its deduction for them starts in {year + 1}.")
        if not q["property_tax_credit"] and L["10"] <= data["property_tax_credit"]["resources_limit"]:
            notes.append("Michigan's property tax credit isn't claimed. Check that they really can't use it: renters and homeowners can both get it, even with no income.")
        if L["9e"] and L["10"] < data["no_return_agi_under"] and not W["6"]:
            notes.append("They don't need to file a Michigan return this year: someone else can claim them, their income is low and no Michigan tax was withheld.")

    def sheets(self, st, L, S, H, W, one, two, cr):
        def table(form, values):
            return {k: (name, values[k]) for k, name in LABELS[form].items() if values.get(k) or (k in values and k in ALWAYS.get(form, ()))}
        out = {"MI-1040": {k.replace("#", " count"): v for k, v in table("MI-1040", L).items()}}
        if S["9"] or S["31"]:
            out["Schedule 1"] = table("Schedule 1", S)
        if cr:
            out["MI-1040CR"] = table("MI-1040CR", H)
            for i, x in enumerate([x for x in cr["rentals"] if x["kind"] in ("regular", "mobile_home_lot")], 1):
                out["MI-1040CR"].update({f"52C, row {i}": ("Months rented", x["months"]), f"52D, row {i}": ("Monthly rent", x["_rent"]), f"52E, row {i}": ("Total rent paid", x["_total"])})
            order = {k: i for i, k in enumerate([*LABELS["MI-1040CR"]])}
            out["MI-1040CR"] = dict(sorted(out["MI-1040CR"].items(), key=lambda kv: order.get(kv[0], order["53"] - .5)))
        if one or two:
            out["Schedule W"] = {}
            for n, rows, total in ((1, one, "4"), (2, two, "5")):
                for i, (_, name, income, tax) in enumerate(rows, 1):
                    out["Schedule W"][f"Table {n}, row {i}, D"] = (f"{'Box 1 wages' if n == 1 else 'Taxable amount'}: {name}", income)
                    if tax:
                        out["Schedule W"][f"Table {n}, row {i}, E"] = (f"Michigan tax withheld: {name}", dollars(tax))
                if W[total]:
                    out["Schedule W"][total] = (f"Total of Table {n}, column E", W[total])
            if W["6"]:
                out["Schedule W"]["6"] = ("Total withheld", W["6"])
        if st["P"]:
            P = table("Form 4884", st["P"])
            first = {k: P.pop(k) for k in ("4", "5", "7c") if k in P}
            listed = {}
            for x in st["rows"]:         # the same payer and code go on one row
                k = (x["x"]["payer"], x["code"], KINDS[x["kind"]], x["late"])
                listed[k] = listed.get(k, 0) + x["amount"]
            if len(listed) > 25:
                raise Unsupported("Form 4973 only has room for 17 more pensions, and they have more.")
            st["listed"] = list(listed)
            rows = [(payer, n) for (payer, *_), n in listed.items()]
            out["Form 4884"] = {**first, **{f"Row {i}, F": (f"Line 8, amount from {payer}", n) for i, (payer, n) in enumerate(rows[:8], 1)}, **P}
            if rows[8:]:
                out["Form 4973"] = {f"Row {i}, F": (f"Line 4, amount from {payer}", n) for i, (payer, n) in enumerate(rows[8:], 1)}
        return out

    def forms(self, ret, fd, st, private, folder):
        """They want a copy of each federal schedule in the booklet's Table 3."""
        F = fd["f1040"]
        big = max(F["2b"], F["3b"], st["S"]["10"]) > st["data"]["schedule_b_over"]
        return [(FEDERAL_COPY, None)] if any(fd[k] for k in ("s1", "s2", "s3", "sc", "sd")) or fd["itemized"] or big else []

    # ------------------------------------------------ what the packet says

    def filing(self, ret, fd, st, private):
        L, S, data, q, year = st["L"], st["S"], st["data"], ret[KEY], ret["tax_year"]
        joint, cr, forms = "spouse" in fd["people"], st["cr"], st["sheets"]
        code, status = q["school_district"], "7b, Married filing jointly" if joint else "7a, Single"
        fill_in = ["Type in CAPITAL letters. Use whole dollars, with no cents, commas or dollar signs.",
                   "Type your name and Social Security number at the top of every page that asks for them. They aren't printed here.",
                   f"MI-1040, line 4: school district code {code}.",
                   "MI-1040, line 5: checking a box sends $3 of your tax to the campaign fund. It doesn't change your refund.",
                   f"MI-1040, line 7: check {status}." + (" Michigan has no head of household or surviving spouse status." if fd["status"] in ("hoh", "qss") else ""),
                   "MI-1040, line 8: check a, Resident."]
        if st["claimed"]:
            fill_in.append("MI-1040, line 9e: check the box, and type 0 on line 9a.")
        if ret["digital_assets"]:
            fill_in.append("MI-1040, line 40: check the box, because you had digital assets.")
        if st["refund"] or (cr and not st["owed"]):
            fill_in.append("MI-1040, page 3: for direct deposit, type your routing and account numbers and check the account type.")
        if st["boxes"] and any(S.get(k) for k in ("25", "26", "27", "28")):
            fill_in.append(f"Schedule 1, line 24: check {' and '.join(st['boxes'])}, for a pension from a job that didn't pay into Social Security.")
        if st["widow_28"]:
            fill_in.append("Schedule 1, below line 28: check the box for the unremarried surviving spouse.")
        if cr:
            fill_in += self.credit_boxes(cr, joint, code)
        if "Schedule W" in forms:
            for n, rows in enumerate(st["tables"], 1):
                for i, (who, name, _, _) in enumerate(rows, 1):
                    fill_in.append(f"Schedule W, Table {n}, row {i}: put an X for {'Spouse' if who == 'spouse' else 'Filer'}, the {'employer number from box b of the W-2' if n == 1 else 'payer number from the 1099'}, and the name {name}.")
        if st["P"]:
            if st["fire"]:
                fill_in.append("Form 4884, line 6a: check the box for fire, police or county corrections.")
            if st["6b"]:
                fill_in.append("Form 4884, line 6b: check the box.")
            if st["P"].get("7c"):
                fill_in.append("Form 4884, lines 7a and 7b: type your late spouse's name and Social Security number.")
            for i, (payer, dist, kind, late) in enumerate(st["listed"], 1):
                where = f"Form 4884, line 8, row {i}" if i <= 8 else f"Form 4973, row {i - 8}"
                fill_in.append(f"{where}: {kind}{', an X in column B for your late spouse' if late else ''}, the payer number from the 1099-R, the name {payer}, and code {dist}.")
            if len(st["listed"]) > 8:
                fill_in.append("Form 4884, below line 8: check the box for Form 4973.")

        attach = []
        if self.forms(ret, fd, st, private, None):
            attach.append(("Add a copy of your federal schedules,", "which this packet prints for you."))
        if S["10"] > data["us_interest_statement_over"]:
            attach.append(("Add a list of your US government interest:", "the amounts, who paid them and which agency issued the bonds."))
        if L["9d"]:
            attach.append(("Add a copy of each stillbirth certificate", "from MDHHS."))
        if L["20b"]:
            attach.append(("Add proof of the organ donation costs.", ""))
        if cr and len([x for x in cr["rentals"] if x["kind"] in ("regular", "mobile_home_lot")]) > 2:
            attach.append(("Add a sheet with the rentals", "that don't fit on MI-1040CR, line 52."))
        attach.append(("Don't send W-2s or 1099s.", "Keep them for six years."))
        pay = (f"The easiest way is michigan.gov/iit. To pay by check, make it out to \"State of Michigan\" and write \"{year} income tax\" and the last four digits of your Social Security number on it. Put it in the envelope, but don't staple it to the return.")
        return {
            "sign": "MI-1040, page 3" + (", and MI-1040CR, page 3" if cr else ""), "fill_in": fill_in, "attach": attach,
            "print": "Use plain white letter paper. Print every page of each form, even an empty one.",
            "warning": "This packet has only the state return. Some Michigan cities, such as Detroit and Grand Rapids, have their own income tax and return. If you lived or worked in one, check with that city.",
            "stack": "Don't staple anything.", "pay": pay, "address": data["mail"]["with_payment" if st["owed"] else "no_payment"],
            "online": f"Michigan takes four years of late claims: a refund or credit for {year} can be claimed until April 15, {year + 5}.",
        }

    def credit_boxes(self, cr, joint, code):
        kinds = {x["kind"] for x in cr["rentals"]}
        checks = [b for b, on in (("5a (65 or older, or the widow or widower of someone who was)", cr["senior"]), ("5b (deaf, blind, paralyzed or disabled)", cr["disabled"])) if on]
        out = [f"MI-1040CR, line 4: school district code {code}."]
        out += [f"MI-1040CR, line 5: check {' and '.join(checks)}."] if checks else []
        out += [f"MI-1040CR, line 6: check {'b, Married filing jointly' if joint else 'a, Single'}. Line 7: check a, Resident."]
        if cr["H"].get("46"):
            out.append("MI-1040CR, line 46: type the address of the home you moved from.")
        if kinds & {"regular", "mobile_home_lot"}:
            out.append("MI-1040CR, line 52: for each rental, type its address in column A, and the landlord's name and address in column B.")
        if kinds & {"subsidized", "service_fee"}:
            out.append(f"MI-1040CR, line 54: check {'b, Service Fee Housing' if 'service_fee' in kinds else 'a, Subsidized Housing'}. Line 58: type the name and address of the place.")
        out.append("MI-1040CR, page 3: type the direct deposit numbers here too, if you want direct deposit.")
        return out
