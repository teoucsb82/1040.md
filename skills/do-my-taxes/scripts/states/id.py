"""Idaho, full-year residents: Form 40, Form 39R and Form CG.

Idaho starts from federal adjusted gross income and follows the federal deductions, new ones included. State income tax comes back out of itemized deductions.
When the federal return itemizes, Idaho's is worked out both ways and the cheaper one is kept: insurance premiums count for more with the standard deduction.
For a relative they support at home, there's a deduction or a refundable credit. This always takes the credit, because the deduction saves about half as much."""
from datetime import date
from decimal import Decimal as D

from common import InputError, Unsupported, dollars, flag, money
from names import anyone_ssn, couple, ssn
from states.base import FEDERAL_COPY, State, line_sheets, percent

KEY = "idaho"
PHONE = "800-972-7660"
FORM, R_FORM, CG, CARE, INSURANCE = "Form 40", "Form 39R", "Form CG", "Child care worksheet", "Insurance worksheet"
KINDS = (MILITARY, CIVIL, FIRE, POLICE, RAILROAD, OTHER) = ("military", "civil_service", "firefighter", "city_police", "railroad", "other")
FUNDS = {"nongame_wildlife": "33", "childrens_trust": "34", "special_olympics": "35", "guard_and_reserve": "36", "red_cross": "37", "veterans_support": "38", "food_bank": "39", "opportunity_scholarship": "40"}
NRF = "NRF"             # "Not Required to File", what the booklet says to write

LABELS = {
    FORM: {"6a": "Yourself", "6b": "Spouse", "6c": "Dependents", "6d": "Total household", "7": "Federal adjusted gross income", "8": "Additions, from Form 39R", "9": "Line 7 plus line 8", "10": "Subtractions, from Form 39R", "11": "Total adjusted income", "13": "Itemized deductions, from federal Schedule A",
           "14": "State and local income or sales tax in line 13", "15": "Itemized deductions for Idaho", "16": "Standard deduction", "17": "Line 11 minus the deduction", "18": "Business income and Schedule 1-A deductions", "19": "Idaho taxable income", "20": "Tax",
           "22": "Credits from Form 39R, Part D", "24": "Idaho child tax credit", "25": "Total credits", "26": "Tax after credits", "28": "Use tax", "31": "Permanent building fund tax", "32": "Total tax",
           **{line: "Donation: " + name.replace("_", " ") for name, line in FUNDS.items()}, "41": "Total tax plus donations", "42": "Parental choice tax credit", "43": "Food tax credit", "44": "Credit for maintaining a home for a family member", "46": "Idaho tax withheld",
           "47": "Form 51 payments and last year's overpayment", "50": "Total payments and other credits", "51": "Tax due", "54": "Total due", "55": "Overpaid", "56": "Refund"},
    R_FORM: {"A3": "Interest from other states' bonds", "A7": "Total additions", "B2": "State income tax refund", "B3": "Interest from US government debt", "B4": "Energy efficiency upgrades", "B5a": "Energy devices from 2025", "B5b": "Energy devices from 2024", "B5c": "Energy devices from 2023",
             "B5d": "Energy devices from 2022", "B5e": "Alternative energy device deduction", "B6": "Child and dependent care", "B7": "Social Security and railroad benefits", "B8a": "Most that can be deducted", "B8b": "Railroad retirement received", "B8c": "Social Security received",
             "B8d": "Line 8a minus lines 8b and 8c", "B8e": "Qualifying retirement benefits", "B8f": "Retirement benefits deduction", "B10": "Idaho capital gains deduction", "B11": "Active-duty military pay earned outside Idaho", "B12": "Adoption expenses",
             "B13": "Idaho medical savings account", "B14": "Idaho college savings program", "B18": "Health insurance premiums", "B19": "Long-term care insurance premiums", "B22": "First-time home buyer savings account", "B24": "Total subtractions",
             "D1": "Credit for gifts to Idaho schools and similar groups", "D2": "Credit for gifts to youth and rehabilitation facilities", "D3": "Credit for live organ donation expenses", "D4": "Total credits", "E4": "Credit for maintaining a home"},
    CG: {"6": "Total of qualifying gains and losses", "7": "Qualifying loss carryover", "8": "Net gain or loss", "9": "Idaho's percentage of line 8", "10": "Capital gain in federal income", "11": "Capital gains deduction"},
    CARE: {"1": "Qualified expenses", "2": "Most allowed", "3": "Benefits from work that weren't taxed", "4": "Line 2 minus line 3", "5": "Earned income", "6": "Spouse's earned income", "7": "Child care deduction"},
    INSURANCE: {"1": "Health insurance in federal medical expenses", "2": "Long-term care insurance in federal medical expenses", "3": "Other medical expenses", "4": "Total medical expenses", "5": "Percentage of federal income", "6": "Medical deduction on Schedule A", "7": "Health insurance paid",
                "8": "Health insurance already deducted", "10": "Health insurance deduction", "11": "Long-term care insurance paid", "12": "Medical deduction left after health insurance", "13": "Long-term care insurance already deducted", "15": "Long-term care insurance deduction"},
}
ALWAYS = {FORM: ("6a", "6c", "6d", "7", "9", "11", "17", "19", "20", "25", "26", "32", "41", "50"), R_FORM: ("B8d",)}

ROWS = range(1, 7)
MAPS = {
    FORM: {
        "first": "FirstName1", "mi": "Initial1", "last": "LastName1", "suffix": "Suffix1", "ssn": "SSN", "sp_first": "FirstName2", "sp_mi": "MiddleInitial2", "sp_last": "LastName2", "sp_suffix": "Suffix2", "sp_ssn": "SpouseSSN",
        "street": "CurrentMailing", "city": "City", "state": "StateAbbrv", "zip": "ZIPcode", "single": "FilingStatusSingle/Yes", "mfj": "FilingStatusMarriedJoint/Yes", "hoh": "FilingStatusHead/Yes", "qss": "SpouseDeceased/Yes",
        "6a": "6aYourself", "6b": "6bSpouse", "6c": "6cDependents", "6d": "6dTotalHousehold",
        **{f"d{i}_{k}": f"6cDependent{i}{n}" for i in range(1, 5) for k, n in (("first", "First"), ("last", "Last"), ("ssn", "SSN"), ("dob", "Birthdate"))},
        **{n: f"IncomeL{n}" for n in ("7", "8", "9", "10", "11", "19")}, **{n: f"TxCompL{n}" for n in ("13", "14", "15", "16", "17", "18", "20")}, **{n: f"CreditsL{n}" for n in ("22", "24", "25", "26")},
        "12a": "L12aYourself /Yes", "12a_sp": "L12aSpouse/Yes", "12b": "L12bYourself/Yes", "12b_sp": "L12bSpouse/Yes", "12c": "L12cDependent/Yes", "28": "OtherTaxesL28", "31_box": "OtherTaxesL31Check/Yes", "32": "OtherTaxesL32",
        **{n: f"DonationsL{n}" for n in (*FUNDS.values(), "41")}, "42": "FoodCreditL42 Amount 2", "43_box": "FoodCreditL43-1 Amount 1", "43": "PymntOtherCredit Donate L43-4 Amount 4", "44": "PymntOtherCreditL44", "46": "PymntOtherCreditL46", "47": "PymntOtherCreditL47",
        "50": "PymntOtherCreditL50 Total 3", "51": "TxDueRefundL51", "54": "TxDueRefundL54", "55": "TxDueRefundL55", "56": "RefundedL56-1", "checking": "DirectDepositCheckingL57-2 2/Yes", "savings": "DirectDepositSavingsL57-3  2/Yes",
        **{f"routing{i}": f"DirectDepositL57Route {i + 1}" for i in range(1, 10)}, **{f"account{i}": f"DirectDepositL57Acct{i + 1}" for i in range(1, 18)}, "phone": "TaxpayerPhoneNo 2"},
    R_FORM: {
        "names": "Names", "ssn": "SSN", **{f"A{n}": f"AL{n}" for n in (3, 7)}, **{f"B{n}": f"BL{n}" for n in (2, 3, 4, 6, 7, "8a", "8b", "8c", "8d", "8e", "8f", 10, 11, 12, 14, 18, 19, 24)}, "upgrades": "BL4Type",
        **{f"{at}_{k}": f"B{'L' + at[1:]}.{n}" for at in ("B5a", "B5b", "B5c", "B5d") for k, n in (("what", "Device"), ("cost", "Cost"))}, **{at: f"BL{at[1:]}.Total" for at in ("B5a", "B5b", "B5c", "B5d")}, "B5e": "BL5eTotal",
        "msa_in": "BL13Contr", "msa_interest": "BL13Inter", "msa_bank": "BL13FinInstn", "B13": "BL13Total", "home_in": "BL22Contr", "home_interest": "BL22Intr", "home_bank": "BL22FinInst", "home_box": "BL22Check/Yes", "B22": "BL22Total",
        **{f"D{n}": f"DL{n}" for n in range(1, 5)}, "E1_yes": "EL1-Yes/Yes", "E1_no": "EL1-No 2/Yes", "E2_yes": "EL2-Yes 2/Yes", "E2_no": "EL2-No 2/Yes",
        **{f"e{i}_{k}": f"EL3R{i}{n}" for i in range(1, 4) for k, n in (("first", "FirstName"), ("last", "LastName"), ("ssn", "SSN"), ("relation", "Relationship"), ("dob", "Birthdate"), ("disabled", "Disabled/Yes"))}, "E4": "EL4"},
    CG: {"names": "NamesOnReturn", "ssn": "SSN", **{f"g{i}{k}": f"L1Col{k}Row{i}Description" if k == "a" else f"L1Col{k}R{i}{n}" for i in ROWS for k, n in (("a", ""), ("b", "DateAcquired"), ("c", "DateSold"), ("d", "SalePrice"), ("e", "Cost"), ("f", "GainLoss"))},
         **{n: f"L{n}" for n in ("6", "7", "8", "9", "10", "11")}},
}


def income_tax(taxable, status, data):
    """The worksheet for line 20."""
    return percent(max(0, taxable - data["tax"]["not_taxed"][status]), data["tax"]["percent"])


def born_by(p, day):
    return p["_born"] <= date.fromisoformat(day)


def entries(q, key, needs, why):
    """A list of what they paid for, each with the same answers."""
    rows = q.get(key)
    if not isinstance(rows, list):
        raise InputError(f"{KEY}.{key} is missing. {why} Use [] if none.")
    for i, x in enumerate(rows, 1):
        for k in needs:
            if not isinstance(x, dict) or x.get(k) in (None, ""):
                raise InputError(f"{KEY}.{key} #{i}: {k} is missing.")
    return rows


def months(x, name):
    n = x.get("months")
    if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 12:
        raise InputError(f"{name}: months must be a whole number from 1 to 12.")
    return n


class Idaho(State):
    CODE, NAME, KEY, AGENCY = "ID", "Idaho", KEY, "Idaho State Tax Commission"
    MAPS = MAPS
    FULL_NAMES = True
    WANTS_EMPLOYER_IDS = False
    OPTIONAL = ("extension_payment", "donations")

    # ------------------------------------------------ who has to file

    def gross_income(self, ret, fd):
        """(everything received, the part from work). Losses and business costs don't lower it."""
        F, s1 = fd["f1040"], fd["s1"] or {}
        work = F["1z"] + sum(max(0, c["7"]) for c in fd["sc"])
        gains = sum((max(D(0), money(x["proceeds"]) - money(x["cost"] if x.get("correct_cost") is None else x["correct_cost"]) + money(x.get("wash_sale_loss"))) for x in ret["sales"]), D(0))
        gains += sum((money(x.get("capital_gain_distributions")) for x in fd["dividends"]), D(0))
        return work + F["2b"] + F["3b"] + F["4b"] + F["5b"] + F["6b"] + s1.get("1", 0) + s1.get("7", 0) + max(0, s1.get("9", 0)) + dollars(gains), work

    def must_file(self, ret, fd, data):
        r, status, people = data["must_file"], fd["status"], fd["people"].values()
        old = [born_by(p, fd["data"]["born_before_for_65"]) for p in people]
        gross, work = self.gross_income(ret, fd)
        limit = r["gross_income"][status] + r["more_at_65"][status] * sum(old)
        if not fd["claimed"]:
            return gross >= limit
        d = r["dependent"]
        more = d["more_at_65_or_blind"][status] * sum(born_by(p, fd["data"]["born_before_for_65"]) + p["blind"] for p in people if p["can_be_claimed_as_dependent"])
        passed = gross - work > d["unearned_over"] + more or work > d["earned_over"] + more or gross > max(d["unearned_over"], work + d["added_to_earned"]) + more
        if status == "mfj" and passed and gross < limit:
            raise Unsupported(f"Someone else can claim one of them, and their income is under the usual limit for a joint return. Idaho's booklet doesn't say if they have to file, which decides the ${data['building_fund_tax']} building fund tax. Ask the state at {PHONE}.")
        return passed

    # ------------------------------------------------ Form 39R

    def retirement(self, ret, fd, q, data, notes):
        """(lines 8a to 8f, the taxed railroad pension)"""
        r, people, status = data["retirement"], fd["people"], fd["status"]
        taxed, railroad, received, counted = {id(x): n for x, _, n in self.taxed_retirement(ret, fd["f1040"])}, 0, 0, 0
        R = {"8b": 0, "8c": 0}
        for i, x in enumerate(ret["ssa_1099"], 1):
            R["8b" if flag(x, "idaho_railroad", f"ssa_1099 #{i}") else "8c"] += money(x["box5"])
        for i, x in enumerate(ret["retirement_income"], 1):
            if x["kind"] != "pension" or str(x["code"]).upper() == "G":
                continue
            name, kind, n, who = f"retirement_income #{i}", x.get("idaho_kind"), taxed.get(id(x), 0), x.get("owner") or "taxpayer"
            if kind not in KINDS:
                raise InputError(f"{name}: idaho_kind must be one of {', '.join(KINDS)}. references/states/id.md says which.")
            if kind == RAILROAD:
                railroad, received = railroad + n, received + money(x["box1"])
            elif kind != OTHER and n and self.old_enough(fd, q, data, who, kind, name, notes):
                counted += n
        R["8b"], R["8c"] = dollars(R["8b"] + received), dollars(R["8c"])
        if counted and status == "hoh" and ret.get("married_but_lived_apart"):
            notes.append("Idaho: they're still married, so the law doesn't allow the retirement benefits deduction without a joint return.")
            counted = 0
        if not counted:
            return {}, railroad
        R["8a"], R["8e"] = r["most"][status], counted
        R["8d"] = max(0, R["8a"] - R["8b"] - R["8c"])
        R["8f"] = min(R["8d"], R["8e"])
        return R, railroad

    def old_enough(self, fd, q, data, who, kind, name, notes):
        """Part One of the instructions for line 8e. Military retirees have their own rules since 2025."""
        r, m, p = data["retirement"], data["must_file"], fd["people"][who]
        ages = [r["age_62_born_by"]] if kind == MILITARY else [r["age_65_born_by"]]
        if born_by(p, ages[0]):
            return True
        if kind == MILITARY:
            limit = m["gross_income"][fd["status"]] + m["more_at_65"][fd["status"]] * sum(born_by(x, fd["data"]["born_before_for_65"]) for x in fd["people"].values())
            if self.wages(fd, who) >= limit:
                return True
        if kind == MILITARY or born_by(p, r["age_62_born_by"]):
            if flag(self.people_in(q, "disabled_retirees", fd["people"], "For each person with one of these pensions who isn't old enough: true if they count as disabled. references/states/id.md says who does. {\"taxpayer\": false}"), who, f"{KEY}.disabled_retirees"):
                return True
        why = "They're under 62, aren't disabled, and their pay from a job is under the federal filing limit." if kind == MILITARY else "It starts at 65, or at 62 for someone disabled."
        notes.append(f"Idaho: {name} doesn't count for the retirement benefits deduction. {why}")
        return False

    def child_care(self, fd, data, notes):
        care = fd["care"]
        if not care:
            return {}
        L = care["lines"]
        W = {"1": sum(p["expenses"] for p in care["people"]), "2": data["child_care_most"], "3": L.get("25", 0), "5": L["4"], "6": L["5"]}
        W["4"] = max(0, W["2"] - W["3"])
        W["7"] = min(W["1"], W["4"], W["5"], W["6"])
        if W["7"] and not L.get("11"):
            notes.append(f"Idaho: they paid for child care but get no federal credit for it. The booklet only allows Idaho's deduction with the federal credit. The law doesn't say that, so they may be able to deduct ${W['7']:,}. Ask the state at {PHONE}.")
            return {}
        return W if W["7"] else {}

    def energy(self, q, data):
        """{line: (devices, cost, dollars)}, one line for each year."""
        r, out = data["energy_device"], {}
        rows = entries(q, "energy_devices", ("what", "year", "cost"), "It's what they paid in 2022 to 2025 for solar panels, a geothermal heat pump or another device on the list in references/states/id.md.")
        for i, x in enumerate(rows, 1):
            if x["year"] not in r["percent"]:
                raise InputError(f"{KEY}.energy_devices #{i}: year must be one of {', '.join(r['percent'])}, in quotes. Older ones are used up.")
        for line, year in zip(("B5a", "B5b", "B5c", "B5d"), r["percent"]):
            mine = [x for x in rows if x["year"] == year]
            cost = sum((money(x["cost"], f"{KEY}.energy_devices cost") for x in mine), D(0))
            if cost:
                out[line] = (", ".join(x["what"] for x in mine), dollars(cost), percent(cost, r["percent"][year]))
        return out

    def savings(self, fd, q, data, notes):
        """Lines 13 and 22: the two savings accounts. The bank's name goes on the form, and the account number is written by hand."""
        out = {}
        rows = self.people_in(q, "medical_savings", fd["people"], "It's an Idaho medical savings account, which isn't a federal HSA. {} if nobody has one. references/states/id.md shows what goes in it.")
        for who, x in rows.items():
            at = f"medical_savings.{who}"
            if not isinstance(x, dict) or not x.get("bank"):
                raise InputError(f"{KEY}.{at} needs bank, contributions, interest and other_withdrawals.")
            if flag(x, "other_withdrawals", f"{KEY}.{at}"):
                raise Unsupported("Money came out of an Idaho medical savings account for something other than medical costs. It's taxed, and there may be a 10% penalty. This skill doesn't do that yet.")
            m = out.setdefault("msa", {"bank": [], "in": 0, "interest": 0})
            m["bank"] += [x["bank"]]
            m["in"] += min(self.amount(x, f"{at}.contributions", "It's what they put in this year."), data["medical_savings_most"])
            m["interest"] += self.amount(x, f"{at}.interest", "It's interest the account earned, if it's on the federal return.")
        x = q.get("homebuyer_savings")
        if not isinstance(x, dict):
            raise InputError(f"{KEY}.homebuyer_savings is missing. It's an Idaho first-time home buyer savings account. {{}} if they don't have one.")
        if x:
            if not x.get("bank"):
                raise InputError(f"{KEY}.homebuyer_savings needs bank, contributions, interest, other_withdrawals and first_time_buyer.")
            if flag(x, "other_withdrawals", f"{KEY}.homebuyer_savings"):
                raise Unsupported("Money came out of an Idaho first-time home buyer savings account for something other than buying a home. It's taxed, and this skill doesn't do that yet.")
            if flag(x, "first_time_buyer", f"{KEY}.homebuyer_savings"):
                most = data["homebuyer_savings_most"][fd["status"]]
                h = {"bank": [x["bank"]], "in": min(self.amount(x, "homebuyer_savings.contributions", "It's what they put in this year."), most), "interest": self.amount(x, "homebuyer_savings.interest", "It's interest the account earned, if it's on the federal return.")}
                if h["in"] + h["interest"] > most:
                    notes.append(f"Idaho: the law stops the home buyer savings deduction at ${most:,}, interest included. The booklet can be read to allow the interest on top. This return uses ${most:,}.")
                    h["interest"] = most - h["in"]
                out["home"] = h
        return out

    def insurance(self, ret, fd, q):
        """(premiums paid, and the parts of them in federal medical expenses)"""
        paid = [self.amount(q, "health_insurance_premiums", "It's what they paid for health, dental, vision and Medicare insurance with money that was already taxed. Leave out what came from a paycheck before tax, a health or medical savings account, or a premium tax credit."),
                self.amount(q, "long_term_care_premiums", "It's what they paid for long-term care insurance, with the same exceptions.")]
        inside = [0, 0]
        if fd["itemized"] and fd["sa"]["1"] and any(paid):
            x = q.get("premiums_in_medical_expenses")
            if not isinstance(x, dict):
                raise InputError(f'{KEY}.premiums_in_medical_expenses is missing. It\'s the part of itemized_deductions.medical_expenses that was insurance: {{"health": 0, "long_term_care": 0}}.')
            inside = [self.amount(x, f"premiums_in_medical_expenses.{k}", "It's the part of their medical expenses that was this insurance.") for k in ("health", "long_term_care")]
            if sum((money(x[k]) for k in ("health", "long_term_care")), D(0)) > money(ret["itemized_deductions"]["medical_expenses"]):
                raise InputError(f"{KEY}.premiums_in_medical_expenses is more than all of their medical expenses.")
        return paid, inside

    def property_sales(self, ret, fd, q, data):
        """Form CG. The broker sales on a 1099-B are stocks and funds, which never count."""
        rows = []
        for i, x in enumerate(ret["sales"], 1):
            if x["on_1099b"] or x.get("digital") or not flag(x, "idaho_property", f"sales #{i}"):
                continue
            if x["term"] != "long" or x.get("see_statement"):
                raise InputError(f"sales #{i}: Idaho property has to be listed by itself, and only counts if it was held more than a year.")
            when = lambda d: d if d in ("VARIOUS", "INHERITED") else date.fromisoformat(d).strftime("%m/%d/%Y")        # noqa: E731
            price, cost = dollars(money(x["proceeds"])), dollars(money(x["cost"] if x.get("correct_cost") is None else x["correct_cost"]))
            rows.append({"a": x["description"], "b": when(x["acquired"]), "c": when(x["sold"]), "d": price, "e": cost, "f": price - cost})
        if not rows:
            return {}
        if len(rows) > len(ROWS):
            raise Unsupported(f"Form CG has room for {len(ROWS)} sales of Idaho property, and they have more.")
        G = {"rows": rows, "6": sum(x["f"] for x in rows), "7": 0, "10": max(0, fd["f1040"]["7a"])}
        if any(money(n) for n in ret["capital_loss_carryover"].values()):
            G["7"] = self.amount(q, "property_loss_carryover", "It's the part of last year's leftover losses that came from selling Idaho land, buildings or other property that counts for Form CG.")
        G["8"] = G["6"] - G["7"]
        G["9"] = percent(max(0, G["8"]), data["capital_gains_percent"])
        G["11"] = min(G["9"], G["10"])
        return G if G["11"] else {}

    def family_home(self, ret, fd, q, data):
        """Part E: a credit for up to three people."""
        r, out = data["family_home"], []
        for i, x in enumerate(entries(q, "home_for_family", ("months",), "It's each family member who is 65 or older or has a developmental disability, lives with them, and gets more than half of their support from them."), 1):
            name, who = f"{KEY}.home_for_family #{i}", x.get("who")
            disabled = flag(x, "developmentally_disabled", name)
            p = {**x, "months": months(x, name), "who": who, "disabled": disabled}
            if who:
                deps = {f"dependent {n}": d for n, d in enumerate(fd["deps"], 1)}
                if who not in fd["people"] and who not in deps:
                    raise InputError(f"{name}: who must be taxpayer, spouse or a dependent, like dependent 1. For anyone else, give first, last, relationship and birth_date.")
                found = fd["people"].get(who) or deps[who]
                p.update(first=found["first"], last=found["last"], _born=found["_born"], relationship={"taxpayer": "Self", "spouse": "Spouse"}.get(who) or found["relationship"])
            else:
                for k in ("first", "last", "relationship", "birth_date"):
                    if not x.get(k):
                        raise InputError(f"{name}: {k} is missing.")
                try:
                    p["_born"] = date.fromisoformat(x["birth_date"])
                except (TypeError, ValueError):
                    raise InputError(f"{name}: birth_date must look like 1950-01-31.") from None
            p["old"] = who not in fd["people"] and born_by(p, r["age_65_born_by"])
            if not p["old"] and not disabled:
                raise InputError(f"{name}: they're under 65 and don't have a developmental disability, so they don't count. For the taxpayer or spouse, only a disability counts. Take them out.")
            out.append(p)
        seen = [(p["first"], p["last"], p["_born"]) for p in out]
        if len(set(seen)) < len(seen):
            raise InputError(f"{KEY}.home_for_family lists the same person twice.")
        out = sorted(out, key=lambda p: -p["months"])[:r["people"]]
        return {"people": out, "credit": dollars(sum((D(r["credit"]) if p["months"] == 12 else p["months"] * D(str(r["credit_month"])) for p in out), D(0)))} if out else {}

    def adjustments(self, ret, fd, q, data, notes):
        """Form 39R, Parts A and B, except the lines that depend on a choice."""
        F, status, R = fd["f1040"], fd["status"], dict.fromkeys(LABELS[R_FORM], 0)
        R["A3"] = R["A7"] = dollars(sum((x for *_, x in self.other_bonds(ret, "It's the part from Idaho and its cities, counties and schools, or from Puerto Rico, Guam or the US Virgin Islands.")), D(0)))
        R["B2"], R["B3"] = (fd["s1"] or {}).get("1", 0), self.government_interest(fd, q)
        upgrades = entries(q, "energy_upgrades", ("what", "cost"), "It's what they paid to insulate or seal an Idaho home that was there by the start of 2002, or for better windows.")
        R["B4"] = dollars(sum((money(x["cost"], f"{KEY}.energy_upgrades cost") for x in upgrades), D(0)))
        devices = self.energy(q, data)
        R.update({line: n for line, (*_, n) in devices.items()})
        R["B5e"] = min(sum(n for *_, n in devices.values()), data["energy_device"]["most"])
        care = self.child_care(fd, data, notes)
        R["B6"] = care.get("7", 0)
        pension, railroad = self.retirement(ret, fd, q, data, notes)
        R["B7"] = F["6b"] + railroad
        R.update({f"B{k}": n for k, n in pension.items()})
        gains = self.property_sales(ret, fd, q, data)
        R["B10"] = gains.get("11", 0)
        duty = self.by_person(q, "active_duty_pay_outside_idaho", fd["people"], "It's active-duty military pay in box 1 of the W-2 for service outside Idaho, by someone on active duty 120 days or more in a row.")
        for who, pay in duty.items():
            if pay > dollars(self.wages(fd, who)):
                raise InputError(f"{KEY}.active_duty_pay_outside_idaho: the {who}'s is more than all of their wages.")
        R["B11"] = sum(duty.values())
        for i, x in enumerate(entries(q, "adoption_expenses", ("paid", "deducted_before"), "It's legal and medical costs of adopting a child, one entry for each child."), 1):
            paid, before = (money(x[k], f"{KEY}.adoption_expenses #{i} {k}") for k in ("paid", "deducted_before"))
            R["B12"] += dollars(min(paid, max(D(0), data["adoption_most"] - before)))
        savings = self.savings(fd, q, data, notes)
        R["B13"], R["B22"] = (savings[k]["in"] + savings[k]["interest"] if k in savings else 0 for k in ("msa", "home"))
        R["B14"] = min(self.amount(q, "college_savings", "It's what they put in Idaho's own 529 plan (IDeal) this year. Other states' plans don't count."), data["college_savings_most"][status])
        return R, {"upgrades": upgrades, "devices": devices, "care": care, "savings": savings, "gains": gains}

    # ------------------------------------------------ Form 40

    def food_credit(self, ret, fd, q, data, notes):
        """(line 43, whether it's from receipts)"""
        r = data["food_credit"]
        people = [*fd["people"], *(f"dependent {i}" for i in range(1, len(fd["deps"]) + 1))]
        lost = {}
        for i, x in enumerate(entries(q, "food_credit_lost", ("who", "months"), "It's each person who got food stamps (SNAP), was in jail, was in the US illegally or didn't live in Idaho for any part of a month in 2025, with the number of those months."), 1):
            if x["who"] not in people or x["who"] in lost:
                raise InputError(f"{KEY}.food_credit_lost #{i}: who must be one of {', '.join(people)}, once each.")
            lost[x["who"]] = months(x, f"{KEY}.food_credit_lost #{i}")
        receipts = money(q.get("food_tax_receipts") if q.get("food_tax_receipts") is not None else self.amount(q, "food_tax_receipts", "It's the Idaho sales tax on their 2025 grocery receipts, if they kept them and want to send copies. It only helps when it's more than the usual credit."), f"{KEY}.food_tax_receipts")
        if fd["claimed"]:
            if len(fd["people"]) > 1:
                notes.append(f"Idaho: someone else can claim one of them, so this return leaves out the food tax credit for both, as Form 40 line 12c says. One of them may still qualify. Ask the state at {PHONE}.")
            return 0, False
        flat = dollars(sum((D(r["year"]) if who not in lost else (12 - lost[who]) * D(str(r["month"])) for who in people), D(0)))
        actual = min(dollars(receipts), r["most_with_receipts"] * len(people))
        if actual > flat and lost:
            notes.append(f"Idaho: this return uses the usual food tax credit, not their receipts. The law doesn't allow receipts after a month on food stamps. If their months were left out for another reason, they may get up to ${actual:,}. Ask the state at {PHONE}.")
            return flat, False
        return (actual, True) if actual > flat else (flat, False)

    def tax_credits(self, fd, q, tax, data, notes):
        """Form 39R Part D, then the child tax credit. Each one can only use up what's left of the tax."""
        C, left, status = {}, tax, fd["status"]
        for line, key, why in (("D1", "school_gifts", "gifts_to_schools"), ("D2", "youth_gifts", "gifts_to_youth_facilities")):
            r = data[key]
            C[line] = min(percent(money(q[why]), r["percent"]), percent(tax, r["tax_percent"]), r["most"][status], left)
            left -= C[line]
        x = q["organ_donation"]
        organ = min(self.amount(x, "organ_donation.expenses", "It's travel, lodging and lost pay for donating an organ this year."), data["organ_donation_most"]) + self.amount(x, "organ_donation.carried_over", "It's the part of an earlier year's credit that's left.") if x else 0
        C["D3"] = min(organ, left)
        left -= C["D3"]
        if organ > C["D3"]:
            notes.append(f"Idaho: ${organ - C['D3']:,} of the organ donation credit is left over. It can be used for up to five years after the year it came from.")
        C["24"] = min(data["child_credit"] * sum(d.get("_credit") == "child" for d in fd["deps"]), left)
        return C

    def compute(self, ret, fd, q, data, notes):
        F, sa, status, people = fd["f1040"], fd["sa"], fd["status"], fd["people"]
        self.stop_on(q, taxed_by_another_state="Another state taxed some of their income, so the return needs Idaho's credit for tax paid to other states. This skill doesn't do that yet.",
                     other_adjustments="Something they have needs a line of Idaho Form 39R that this skill doesn't do yet.",
                     other_credits="They have an Idaho credit, or one to pay back, that this skill doesn't do yet.")
        if any(money(n) for n in ret["capital_loss_carryover"].values()) and flag(q, "losses_from_outside_idaho", KEY):
            raise Unsupported("Some of their leftover stock losses are from before they lived in Idaho. Idaho adds those back (Form 39R, Part A, line 2), and this skill doesn't do that yet.")
        for key, why in (("gifts_to_schools", "It's money given to Idaho schools, colleges, libraries, museums and the other groups in references/states/id.md. It counts even if they don't itemize."),
                         ("gifts_to_youth_facilities", "It's gifts to the Idaho youth, rehabilitation and independent living groups in references/states/id.md.")):
            self.amount(q, key, why)
        if not isinstance(q.get("organ_donation"), dict):
            raise InputError(f"{KEY}.organ_donation is missing. It's for someone who gave a kidney, bone marrow or part of another organ. {{}} if nobody did.")
        needed = self.must_file(ret, fd, data)
        fixed, more = self.adjustments(ret, fd, q, data, notes)
        paid, inside = self.insurance(ret, fd, q)
        home = self.family_home(ret, fd, q, data)
        food, by_receipts = self.food_credit(ret, fd, q, data, notes)
        aid = flag(q, "public_assistance", KEY)

        L = dict.fromkeys(LABELS[FORM], 0)
        L["6a"] = int(not people["taxpayer"]["can_be_claimed_as_dependent"])
        L["6b"] = int("spouse" in people and not people["spouse"]["can_be_claimed_as_dependent"])
        L["6c"] = len(fd["deps"])
        L["6d"] = L["6a"] + L["6b"] + L["6c"]
        L["7"], L["8"], L["18"] = F["11a"], fixed["A7"], F["13a"] + F["13b"]
        L["9"] = L["7"] + L["8"]
        L["16"] = self.standard_deduction(fd)
        L["28"] = percent(self.exact(q, "untaxed_purchases", "It's what they paid for things bought without Idaho sales tax, such as online or in another state. Idaho wants 6% of it."), data["use_tax_percent"])
        exempt = aid or any(p["blind"] for p in people.values())
        L["31"] = data["building_fund_tax"] if needed and not exempt else 0
        gifts = q.get("donations") or {}
        if not isinstance(gifts, dict) or set(gifts) - set(FUNDS):
            raise InputError(f"{KEY}.donations can have: {', '.join(FUNDS)}.")
        L.update({FUNDS[k]: dollars(money(n, f"{KEY}.donations.{k}")) for k, n in gifts.items()})
        x = q.get("parental_choice")
        if not isinstance(x, dict):
            raise InputError(f"{KEY}.parental_choice is missing. Idaho paid for private or home school costs for families who applied and were approved in 2026. {{}} if they weren't.")
        if x:
            L["42"] = min(self.amount(x, "parental_choice.approved", "It's the credit the state approved for 2025, not an advance payment."), self.amount(x, "parental_choice.expenses", "It's what they paid in 2025 for costs that count."))
        L["43"] = food
        L["46"] = dollars(sum(self.withheld(ret, fd).values(), D(0)))
        L["47"] = self.estimated(ret) + self.extension(q) + self.last_years_credit(q, "It's the second amount on line 56 of last year's Form 40.")

        def finish(itemize):
            """The rest of the return, with either deduction."""
            A, R, said = dict(L), dict(fixed), []
            I = self.premiums(paid, inside, sa, itemize)
            R["B18"], R["B19"] = I["10"], I["15"]
            R["E4"] = A["44"] = home.get("credit", 0)
            R["B24"] = A["10"] = sum(R[k] for k in ("B2", "B3", "B4", "B5e", "B6", "B7", "B8f", "B10", "B11", "B12", "B13", "B14", "B18", "B19", "B22"))
            A["11"] = A["9"] - A["10"]
            if itemize:
                A["13"] = sa["17"]
                A["14"] = sa["5a"] if sa["5d"] == sa["5e"] else max(0, sa["5e"] - sa["5b"] - sa["5c"])
                A["15"] = max(0, A["13"] - A["14"])
            A["17"] = max(0, A["11"] - (A["15"] if itemize else A["16"]))
            A["19"] = max(0, A["17"] - A["18"])
            A["20"] = income_tax(A["19"], status, data)
            C = self.tax_credits(fd, q, A["20"], data, said)
            R.update({k: C[k] for k in ("D1", "D2", "D3")})
            R["D4"] = A["22"] = C["D1"] + C["D2"] + C["D3"]
            A["24"] = C["24"]
            A["25"] = A["22"] + A["24"]
            A["26"] = A["20"] - A["25"]
            A["32"] = A["26"] + A["28"] + A["31"]
            A["41"] = A["32"] + sum(A[k] for k in FUNDS.values())
            A["50"] = sum(A[k] for k in ("42", "43", "44", "46", "47"))
            A["51"] = A["54"] = max(0, A["41"] - A["50"])
            A["55"] = A["56"] = max(0, A["50"] - A["41"])
            return A["56"] - A["54"], A, R, I if I["1"] or I["2"] else {}, said

        _, L, R, I, said = max((finish(itemize) for itemize in ((True, False) if fd["itemized"] else (False,))), key=lambda x: x[0])          # the first, if they tie
        if fd["itemized"] and not L["13"] and sa["17"] - (sa["5a"] if sa["5d"] == sa["5e"] else max(0, sa["5e"] - sa["5b"] - sa["5c"])) > L["16"]:
            notes.append("Idaho: this return takes the standard deduction even though the itemized one is larger. All of their insurance premiums count on Form 39R that way, so the tax is lower.")
        notes += said
        if L["11"] < 0:
            notes.append("Idaho: total adjusted income is below zero. If that's from a business loss, some of it may lower another year's Idaho tax. Form 56 works that out, and this skill doesn't.")
        if not needed and L["20"]:
            raise Unsupported(f"Their income is too low to have to file, but Idaho's own additions leave something to tax. The booklet doesn't cover that. Ask the state at {PHONE}.")
        born = [p["_born"] for p in people.values()]
        for day, age in ((data["retirement"]["age_65_born_by"], 65), (data["retirement"]["age_62_born_by"], 62)):
            if any((b - date.fromisoformat(day)).days == 1 for b in born) and any(x.get("idaho_kind") in (MILITARY, CIVIL, FIRE, POLICE) for x in ret["retirement_income"]):
                notes.append(f"Idaho: someone turned {age} on January 1, {ret['tax_year'] + 1}. Idaho doesn't say if that counts as {age} for the retirement benefits deduction, so this return says no. Ask the state at {PHONE}.")

        food_only = not needed and not any(L[k] for k in ("20", "28", "42", "46", "47", *FUNDS.values()))
        shown = {k: n for k, n in L.items() if k in ("43", "44", "50", "55", "56", "6a", "6b", "6c", "6d")} if food_only else L if needed else {k: n for k, n in L.items() if k != "20"}
        if food_only:
            R = {k: R[k] for k in ("E4",)}
        values = {FORM: shown, R_FORM: {k: n for k, n in R.items() if k != "B8d" or R["B8e"]} if any(R.values()) else {}, CG: {} if food_only else more["gains"], CARE: {} if food_only else more["care"], INSURANCE: {} if food_only else I}
        cover = [("Federal adjusted gross income (line 7)", L["7"])]
        cover += [(name, n) for name, n in (("Additions (line 8)", L["8"]), ("Subtractions (line 10)", -L["10"])) if n]
        cover += [("Itemized deductions (line 15)" if L["13"] else "Standard deduction (line 16)", -(L["15"] if L["13"] else L["16"])), ("Idaho taxable income (line 19)", L["19"]), ("Tax (line 20)", L["20"])]
        cover += [(name, n) for name, n in (("Credits (line 25)", -L["25"]), ("Use tax (line 28)", L["28"]), ("Building fund tax (line 31)", L["31"]), ("Donations", sum(L[k] for k in FUNDS.values())), ("Parental choice tax credit (line 42)", L["42"]), ("Food tax credit (line 43)", L["43"]),
                                            ("Credit for maintaining a home (line 44)", L["44"]), ("Idaho tax withheld (line 46)", L["46"]), ("Other payments (line 47)", L["47"])) if n]
        return {"refund": L["56"], "owed": L["54"], "cover": cover, "sheets": line_sheets(LABELS, values, ALWAYS), "L": L, "R": R, "I": I, **more, "home": home, "needed": needed, "food_only": food_only, "aid": aid, "by_receipts": by_receipts}

    def exact(self, q, key, why):
        self.amount(q, key, why)
        return money(q[key])

    def standard_deduction(self, fd):
        """The federal one, worked out again because the federal return may itemize."""
        fed, base = fd["data"], fd["dependent_deduction_base"]
        most = fed["standard_deduction"][fd["status"]]
        boxes = sum((p["_born"] < date.fromisoformat(fed["born_before_for_65"])) + p["blind"] for p in fd["people"].values())
        return (most if base is None else min(base, most)) + boxes * fed["extra_standard_deduction"][fd["status"]]

    def premiums(self, paid, inside, sa, itemize):
        """The worksheet on page 35. Someone who isn't itemizing for Idaho skips lines 1 to 6."""
        I = dict.fromkeys(LABELS[INSURANCE], 0)
        I["7"], I["11"] = paid
        if itemize:
            I["1"], I["2"] = inside
            I["4"], I["5"], I["6"] = sa["1"], sa.get("3", 0), sa.get("4", 0)
            I["3"] = I["4"] - I["1"] - I["2"]
            I["8"], I["12"] = min(I["1"], I["6"]), max(0, I["6"] - I["1"])
            I["13"] = min(I["2"], I["12"])
        I["10"], I["15"] = max(0, I["7"] - I["8"]), max(0, I["11"] - I["13"])
        return I

    # ------------------------------------------------ paper

    def forms(self, ret, fd, st, private, folder):
        people, a, L, R = fd["people"], ret["address"], st["L"], st["R"]
        you, sp = people["taxpayer"], people.get("spouse")
        number = lambda who: ssn(anyone_ssn(who, private))              # noqa: E731
        short = lambda p: p["_born"].strftime("%m/%d/%Y")               # noqa: E731
        head = {"names": couple(people), "ssn": number("taxpayer")}
        shown = lambda form: {k: n for k, (_, n) in st["sheets"].get(form, {}).items() if k in MAPS[form]}     # noqa: E731

        v = {**shown(FORM), "first": you["first"], "mi": you.get("middle_initial"), "last": you["last"], "suffix": you.get("suffix"), "ssn": head["ssn"], "street": f"{a['street']}, Apt {a['apt']}" if a.get("apt") else a["street"],
             "city": a["city"], "state": a["state"], "zip": a["zip"], fd["status"]: True, "phone": you.get("phone")}
        v.update({k: str(L[k]) for k in ("6a", "6b", "6c", "6d")})
        for k, n in (("6a", L["6a"]), ("6b", L["6b"])):
            v[k] = "1" if n else ""
        if sp:
            v.update({"sp_first": sp["first"], "sp_mi": sp.get("middle_initial"), "sp_last": sp["last"], "sp_suffix": sp.get("suffix"), "sp_ssn": number("spouse")})
        for i, d in enumerate(fd["deps"], 1):
            v.update({f"d{i}_first": d["first"], f"d{i}_last": d["last"], f"d{i}_ssn": number(f"dependent {i}"), f"d{i}_dob": short(d)})
        cutoff = date.fromisoformat(fd["data"]["born_before_for_65"])
        v.update({"12a": you["_born"] < cutoff, "12a_sp": bool(sp) and sp["_born"] < cutoff})
        if st["food_only"]:
            v["7"] = NRF
        else:
            v.update({"12b": you["blind"], "12b_sp": bool(sp) and sp["blind"], "12c": fd["claimed"], "31_box": st["aid"]})
            if not st["needed"]:
                v["20"] = NRF
        if L["43"]:
            v["43_box"] = L["43"]
        if st["refund"] and private.get("routing"):
            v.update({f"routing{i}": c for i, c in enumerate(private["routing"], 1)})
            v.update({f"account{i}": c for i, c in enumerate(str(private["account"]), 1)})
            v[private["account_type"]] = True
        out = [(FORM, self.fill(folder, st, FORM, v)[:3])]                  # the rest is instructions

        if R_FORM in st["sheets"]:
            v = {**shown(R_FORM), **head}
            if not st["food_only"]:
                v["upgrades"] = ", ".join(x["what"] for x in st["upgrades"])
                for line, (what, cost, _) in st["devices"].items():
                    v.update({f"{line}_what": what, f"{line}_cost": cost})
                for k, x in st["savings"].items():
                    v.update({f"{k}_in": x["in"], f"{k}_interest": x["interest"], f"{k}_bank": ", ".join(x["bank"])})
                v["home_box"] = "home" in st["savings"]
            if R.get("E4"):
                mine = st["home"]["people"]
                old, disabled = any(p["old"] for p in mine), any(p["disabled"] for p in mine)
                v.update({"E1_yes": old, "E1_no": not old, "E2_yes": disabled, "E2_no": not disabled})
                for i, p in enumerate(mine, 1):
                    v.update({f"e{i}_first": p["first"], f"e{i}_last": p["last"], f"e{i}_relation": p["relationship"], f"e{i}_dob": short(p), f"e{i}_disabled": p["disabled"], f"e{i}_ssn": number(p["who"]) if p["who"] else ""})
            out.append((R_FORM, self.fill(folder, st, R_FORM, v)[:2]))
        if CG in st["sheets"]:
            v = {**shown(CG), **head}
            for i, x in enumerate(st["gains"]["rows"], 1):
                v.update({f"g{i}{k}": n for k, n in x.items()})
            out.append((CG, self.fill(folder, st, CG, v)[:1]))
        return out if st["food_only"] else out + [(FEDERAL_COPY, None)]

    def filing(self, ret, fd, st, private):
        L, R, data, fund = st["L"], st["R"], st["data"], st["data"]["building_fund_tax"]
        write, attach = [], []
        if not L["31"]:
            why = "Their income was too low to have to file, so also write NRF beside it. It means not required to file." if not st["needed"] else "You don't owe it" + (" because of public assistance." if st["aid"] else " because someone on the return is blind.")
            write.append((f"Draw a line through the printed ${fund} on line 31, page 2.", why.replace("Their income", "Your income")))
        for k, name, line in (("msa", "medical savings", 13), ("home", "home buyer savings", 22)):
            if k in st["savings"] and R_FORM in st["sheets"]:
                write.append(f"On Form 39R, Part B, line {line}, write the account number of your Idaho {name} account.")
        if R.get("E4") and any(not p["who"] for p in st["home"]["people"]):
            write.append("On Form 39R, Part E, write the Social Security number of each family member whose box is blank.")
        if L["46"]:
            attach.append(("Put your W-2s and 1099s that show Idaho tax", "on top of Form 40. The copies have to be easy to read."))
        if st["by_receipts"]:
            attach.append(("Add copies of your grocery receipts.", "They have to show the Idaho sales tax you claimed, on food that counts. Keep the originals."))
        if not st["food_only"]:
            attach.append(("Include the whole copy of your federal return,", "with every schedule. Idaho requires it. It goes last."))
            if any(x.get("idaho_railroad") for x in ret["ssa_1099"]) or any(x.get("idaho_kind") == RAILROAD for x in ret["retirement_income"]):
                attach.append("Add your forms from the Railroad Retirement Board (RRB-1099 and RRB-1099-R).")
            if R.get("B11"):
                attach.append("Add a sheet that shows how you worked out the military pay you earned outside Idaho.")
        return {
            "sign": "Form 40, page 3", "ssn_where": "They go at the top of each Idaho form, and beside each dependent's name on Form 40, page 1.", "bank_where": "on Form 40, page 3, line 57" if st["refund"] else "", "write": write, "attach": attach, "stack": "Don't staple anything.",
            "pay": "You can pay from a bank account for free at tax.idaho.gov/epay. To pay by check, make it out to \"Idaho State Tax Commission\", write your Social Security number on it, and put it in the envelope loose.",
            "address": data["mail"]["with_payment" if st["owed"] else "no_payment"],
            "online": "E-filing is faster: Idaho says about 7 to 8 weeks for a refund, and 10 to 11 weeks on paper. Some people can e-file for free. See tax.idaho.gov, under E-filing Your Income Taxes for Free.",
        }
