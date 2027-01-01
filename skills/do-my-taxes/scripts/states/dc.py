"""District of Columbia: Form D-40 with Schedules S, H, I, U, ELC and HSR. Rules and pages are cited in references/states/dc.md and the data file's sources."""
from datetime import date
from decimal import Decimal as D
from xml.sax.saxutils import escape

import pdfkit
from common import InputError, Unsupported, by_status, dollars, flag, money
from credits import person
from names import anyone_ssn, couple, provider_id, surname
from states.base import State, line_sheets, percent, up_to

KEY = "district_of_columbia"
ZEROS = {("d-40", "24"), ("d-40", "25"), ("schedule-h", "1"), ("schedule-h", "5"), *(("schedule-hsr", str(n)) for n in range(13, 18))}       # lines that ask for a zero
TYPES = {"house": "H", "apartment": "A", "rooming house": "R", "condominium": "C", "cooperative": "O"}
LABELS = {
    "Form D-40": {
        "a": "Wages, unemployment and tips", "b": "Business income or loss", "c": "Capital gain or loss", "4": "Federal adjusted gross income", "6": "Additions", "7": "Income with additions", "9": "Taxable state tax refunds", "10": "Taxable Social Security",
        "12": "DC and federal survivor benefits", "13": "Unemployment", "14": "Other subtractions", "15": "Total subtractions", "16": "DC adjusted gross income", "18": "Deduction", "19": "DC taxable income", "20": "Tax", "21": "Child and dependent care credit",
        "23": "Credits that only lower tax", "24": "Tax after credits", "26": "Total tax", "27a": "Children for the earned income credit", "27b": "Earned income", "27c": "Federal earned income credit", "27d": "DC earned income credit, with children",
        "27e": "DC earned income credit, without children", "28": "Property tax credit", "29": "Schedule U refundable credits", "30": "Refundable credits", "31": "DC tax withheld", "32": "Estimated payments and last year's credit", "33": "Extension payment",
        "36": "Payments and refundable credits", "37": "Tax due", "38": "Overpaid", "42": "Total amount due", "43": "Net refund"},
    "Schedule S": {
        "a": "Basic standard deduction", "b": "You are 65 or older", "c": "You are blind", "d": "Spouse is 65 or older", "e": "Spouse is blind", "f": "Additions to the standard deduction", "g": "Additional standard deduction", "h": "Standard deduction", "i": "Dependents",
        **{f"J {k} {who}": f"{label}, {who}" for k, label in (("a", "Federal adjusted gross income"), ("b", "Additions"), ("c", "Income with additions"), ("d", "Subtractions"), ("e", "DC adjusted gross income"), ("f", "Deduction"), ("g", "Taxable income"), ("h", "Tax")) for who in ("you", "spouse")},
        "J i": "Tax for both"},
    "Calculation F": {
        "a": "Federal itemized deductions", "b": "State and local taxes deducted there", "c": "Without those taxes", "d": "Real estate tax", "f": "DC itemized deductions", "g": "Medical, investment interest and casualty losses", "h": "The part that can be limited",
        "i": "DC adjusted gross income", "j": "Income limit", "k": "Income over the limit", "l": "Reduction", "m": "What's left", "n": "DC itemized deductions after the limit"},
    "Schedule I": {
        "A7": "Interest from other states' bonds", "A9": "Total additions", "B1": "US government interest and dividends", "B6": "DC college savings", "B7a": "Exclusion for people who are disabled", "B7b": "Household income", "B8": "Teacher's classroom supplies", "B9": "Teacher's tuition and fees",
        "B13": "Railroad retirement", "B16": "Total subtractions"},
    "Schedule H": {"1": "Federal adjusted gross income", "2 rent": "Rent paid", "2": "The part of rent that counts as property tax", "3": "Property tax credit", "5": "Federal adjusted gross income", "6": "Real property tax bill", "7": "Property tax credit"},
    "Schedule ELC": {f"{line} child {i}": f"{label}, child {i}" for i in (1, 2, 3) for line, label in (("10", "Amount paid"), ("12", "Credit"))},
    "Schedule U": {"b2": "Keep Child Care Affordable credit", "b3": "Refundable credits"},
}
COUNTS = "bcdefi"
ADDRESS = {"street": "ADDRESS_1", "street2": "ADDRESS_2", "city": "CITY_1", "state": "STATE_1", "zip": "ZIP_1", "zip4": "ZIP plus 4"}
WHO = {"first": "FIRST_NAME", "mi": "MI", "last": "LAST_NAME", "ssn": "TAX ID_NUM_1", "dob": "Primary_DOB", "sp_first": "SPOUSE_FIRST_NAME", "sp_mi": "SPOUSE_MI", "sp_last": "SPOUSE_LAST_NAME", "sp_ssn": "TAX ID NUMBER_2", "sp_dob": "Spouse_DOB"}
MAPS = {
    "d-40": {
        **WHO, **ADDRESS, "first": "fIRST_NAME", "phone": "DAYTIME_PHONE", "email": "EMAIL ADDRESS",
        **{name: f"FS/{i}" for i, name in ((1, "single"), (2, "mfj"), (4, "claimed"), (5, "separate"), (8, "hoh"), (9, "qss"))}, "covered": "HSR Coverage/Choice1", "not_covered": "HSR Coverage/Choice2",
        "a": "WAGES_SALARY_TIPS", "b": "BUS_INCOME", "b_loss": "BUS_LOSS/Yes", "c": "LOSS_GAIN", "c_loss": "LOSS_GAIN_LOSS/Yes", "4": "HFED_ADJ_GORSS", "4_loss": "HFED_ADY_GROSS_LOSS/Yes",
        "6": "Other ADD from Sch I, Cal A", "7": "ADD-FEDAGI", "7_loss": "ADD_FEDAGI_MINUS/Yes", "9": "TAXABLE_RCO", "10": "TAXABLE_SOC", "12": "SURV_BNEFT", "13": "UI_BNEFT", "14": "OTH_FROM_B", "15": "SUB_L_8_14",
        "16": "ADJUSTED_GROSS_INCOME", "16_loss": "ASJUSTED_GROSS_INCOME_LOSS/Yes", "standard": "Deduction_Type/S", "itemized": "Deduction_Type/I", "18": "DED_AMT", "19": "DC TAXABLE INCOME", "19_loss": "TAX_INCOME_LOSS/Yes",
        "20": "D40_Line 20", "calculation_j": "MFS_Indicator/1", "21 federal": "CHILDCARCAL", "21": "Child Care Exp", "23": "TOTAL_NR_CREDIT", "24": "D40_Line_24", "25": "DC HSR", "26": "D40_Line_26",
        "27a": "QLFY_CHILD", "27b": "EARNED_INC_AMT", "27c": "FED_EIC", "27d": "D40_Line_26d", "27e": "D40_Line_26e", "28": "PROP_TX_CR", "29": "REFUNDABLECR", "30": "TOTALCR", "31": "DC_TAX_WITHHELD", "32": "EST_PMT", "33": "EXTEN",
        "36": "TOTAL_PAYMENT", "37": "TAX_DUE", "38": "OVERPAYMENT", "42": "TOTAL AMOUNT DUE", "43": "NET_REFUND", "in_us": "IAT_FLAG/NO", "deposit": "choice/1", "paper_check": "choice/3",
        "checking": "Direct Deposit/C", "savings": "Direct Deposit/S", "routing": "DD_ID_BANK", "account": "DD_ID_ACCT_ORIG"},
    "schedule-s": {
        "last": "LAST NAME", "ssn": "SSN", **{f"dep{i}_{k}": f"{name} #{i}" for i in range(1, 9) for k, name in (("first", "FIRST NAME"), ("mi", "M.I"), ("last", "LAST NAME"), ("ssn", "SSN"), ("relationship", "RELATIONSHIP"), ("dob", "DOB"))},
        "other_first": "HOH NON-DEP FIRST NAME", **{k: f"G1-{k}" for k in "abcdefghi"},
        **{f"{k} {who}": f"J-{k} {name}" for k in "abcdefgh" for who, name in (("you", "PRIMARY"), ("spouse", "SPOUSE"))}, "j_i": "J-i",
        "a you_loss": "GR_PROFIT_MINUS/Yes", "a spouse_loss": "NET_INCOM_MINUS/Yes", "c you_loss": "ORD_G_L_MINUS/Yes", "c spouse_loss": "N_I_DED_MINUS/Yes", "e you_loss": "OTHER_INC_MINUS/Yes", "e spouse_loss": "NM_INCOME_MINUS/Yes",
        "g you_loss": "Loss gYOU/Yes", "g spouse_loss": "A24__B24_MINUS/Yes"},
    "schedule-h": {
        "phone": "Phone_Number", "ssn": "SOC_SEC_NUM_1", "dob": "Primary_DOB", "sp_ssn": "SSN_ Secondary", "sp_dob": "Spouse_DOB", "first": "FirstName_Primary", "mi": "MI_Primary", "last": "LastName_Primary",
        "sp_first": "FirstName_Secondary", "sp_mi": "MI_Secondary", "sp_last": "LastName_Secondary", "street": "Address_Line1", "street2": "Address_Line2", "city": "Address_City", "state": "Address_State", "zip": "Address_ZIP", "zip4": "_ZIP plus 4", "email": "EMAIL ADDRESS",
        "home1": "Property_Address#1", "home2": "Property_Address#2", **{kind: f"Property_Type/{x}" for kind, x in TYPES.items()}, "1": "A_TOTAL_GI", "2 rent": "A_RENT_PAID", "2": "A_TOTAL_RENT_PAID", "3": "A_TAX_CREDIT_ALLOW",
        "landlord_name": "Landlord_Name", "landlord_street": "Landlord_Address1", "landlord_apt": "Landlord_Apt", "landlord_phone": "Landlord_Telephone", "landlord_city": "Landlord_City", "landlord_state": "Landlord_State", "landlord_zip": "Landlord_ZIP", "landlord_zip4": "Landlord_ZIP plus 4",
        "5": "B_TOTAL_GI", "6": "B_PROP_TAX_PAID", "7": "B-TAX-CREDIT", "square": "Square", "suffix": "Suffix", "lot": "Lot"},
    "schedule-i": {"last": "LAST NAME", "ssn": "TIN", "A7": "A_OTHER", "A9": "A_TOTAL ADD", "B1": "B_TAX INT", "B6": "B_COLLEGE SVGS", "B7a": "B_DC RES EXC", "B7b": "B_ANN AGI", "B8": "B_TEACHERS MATERIALS", "B9": "B_DC TEACH TUITION", "B13": "B_OTHER AMOUNT", "B16": "B_TOTAL SUB"},
    "schedule-u": {"last": "LAST NAME", "ssn": "SSN", "b2": "ELC", "b3": "TOTAL ST REF CRED"},
    "schedule-elc": {
        "first": "FirstName_Primary", "mi": "MI_Primary", "last": "LastName_Primary", "ssn": "TIN",
        **{f"{k}{i}": f"C{i}_{name}" for i in (1, 2, 3) for k, name in (
            ("no_subsidy", "1A/Choice2"), ("under4", "1B/Choice1"), ("first", "FN"), ("last", "LN"), ("ssn", "TIN"), ("dob", "DOB_af_date"), ("relationship", "REL"), ("facility", "CDF_LN1"), ("facility_more", "CDF_LN2"), ("license", "CDF LIC NO"),
            ("federal", "7YN/Choice1"), ("not_federal", "7YN/Choice2"), ("facility_id", "CDF TIN"), ("under3", "3YN/Choice1"), ("over3", "3YN/Choice2"), ("paid", "AMT PD"), ("credit", "LN 12"))}},
    "schedule-hsr": {**WHO, **ADDRESS, "phone": "DAYTIME_PHONE", "gap": "1/1", **{f"{n}_{x}": f"{n}/{to}" for n in "234" for x, to in (("yes", "Choice1"), ("no", "2"))}, **{str(n): f"Line {n}" for n in range(13, 18)}},
    "d-40p": {"amount": "PAYMENT_DUE", "first": "FIRST_NAME", "mi": "M.I", "last": "LAST_NAME", "sp_first": "SPOUSE_FIRST_NAME", "sp_mi": "SPOUSE_MI", "sp_last": "SPOUSE_LAST_NAME", "ssn": "TIN", "sp_ssn": "SPOUSE_TIN", "phone": "DAYTIME_PHONE",
              "street": "ADDRESS_1", "city": "CITY", "state": "STATE", "zip": "ZIP", "zip4": "PLUS 4"},
}


def digits(text, most=10):
    return "".join(c for c in str(text or "") if c.isdigit())[-most:]


def tax(income, data):
    """The printed tables up to $100,000, and Calculation I from there. A table row has one tax for all of its 50 dollars, a little above the tax on its first dollar."""
    income = max(0, income)
    table, b = data["tax_table"], next((b for b in data["brackets"] if income > b["over"]), data["brackets"][-1])
    if income < table["below"]:
        income -= income % table["row"]
        if not income:
            return 0
        b = next(b for b in data["brackets"] if income >= b["over"])
        return dollars(b["base"] + D(income - b["over"]) * D(str(b["percent"])) / 100 + D(str(b["table_adds"])))
    return dollars(b["base"] + D(income - b["over"]) * D(str(b["percent"])) / 100)


def split(taxable, you, spouse):
    """The cheapest taxable income for each spouse, (you, spouse). They can divide the deduction any way they like, but nobody's taxable income can be more than their own income."""
    theirs = min(max(taxable // 2, taxable - you), spouse)
    return taxable - theirs, theirs


def itemized(sa, agi, data):
    """Calculation F, from federal Schedule A."""
    r = data["itemized"]
    C = {"a": sa["17"], "b": sa["7"], "c": sa["17"] - sa["7"], "d": sa["5b"], "e": sa.get("6", 0)}
    C["f"] = C["c"] + C["d"] + C["e"]
    if agi > r["limit_over"]:
        C["g"] = sa.get("4", 0) + sa.get("9", 0) + sa.get("15", 0)
        C["h"], C["i"], C["j"], C["k"] = C["f"] - C["g"], agi, r["limit_over"], agi - r["limit_over"]
        C["l"] = percent(C["k"], r["limit_percent"])
        C["m"] = max(0, C["h"] - C["l"])
        C["n"] = C["g"] + C["m"]
    return C


class Shares:
    """Splits a couple's income between them, for Calculation J. Something they own together is half each."""

    def __init__(self):
        self.you, self.spouse = D(0), D(0)

    def add(self, who, amount, name=""):
        amount = D(amount)
        if who == "joint":
            self.you, self.spouse = self.you + amount / 2, self.spouse + amount / 2
        elif who == "taxpayer":
            self.you += amount
        elif who == "spouse":
            self.spouse += amount
        elif amount:
            raise InputError(f"{name}: owner is missing. DC lets a couple work out their tax apart on one return, which can lower it. Use taxpayer, spouse, or joint if they own it together.")


def couples_income(ret, fd, q, taxed):
    """Each spouse's federal adjusted gross income."""
    from engine import sale_row
    F, s1, x = fd["f1040"], fd["s1"] or {}, Shares()
    benefits = F["1e"]
    for w in fd["w2s"]:
        x.add(w["owner"], money(w["box1"]))
        if benefits and money(w.get("box10")):
            x.add(w["owner"], benefits)
            benefits = 0
    for section, key in (("interest", "amount"), ("dividends", "ordinary"), ("digital_income", "amount")):
        for i, r in enumerate(ret[section], 1):
            x.add(r.get("owner"), money(r.get(key)), f"{section} #{i}")

    gains, left = Shares(), sum(dollars(money(ret["capital_loss_carryover"][k])) for k in ("short", "long"))
    for i, r in enumerate(ret["dividends"], 1):
        gains.add(r.get("owner"), dollars(money(r.get("capital_gain_distributions"))), f"dividends #{i}")
    for i, s in enumerate(ret["sales"], 1):
        _, row, proceeds, cost = sale_row(s, i, ret["tax_year"])
        gains.add(s.get("owner"), row["h"] if row else proceeds - cost, f"sales #{i}")
    if left and q.get("loss_carryover_owner") not in ("taxpayer", "spouse", "joint"):
        raise InputError(f"{KEY}.loss_carryover_owner is missing. Whose stock losses were left over from last year? Use taxpayer, spouse or joint.")
    gains.add(q.get("loss_carryover_owner"), -left)
    own, allowed = {"taxpayer": gains.you, "spouse": gains.spouse}, F["7a"]
    if sum(own.values()) < allowed:             # the yearly limit on losses belongs to whoever had them
        losses, room = -sum(v for v in own.values() if v < 0), allowed - sum(v for v in own.values() if v > 0)
        own = {who: room * -v / losses if v < 0 else v for who, v in own.items()}
    for who, amount in [*own.items(), *taxed.items(), *((c["owner"], c["31"]) for c in fd["sc"]), *((who, -se["13"]) for who, se in fd["se"].items()), *((who, h.get("16", 0) - h["13"]) for who, h in fd["hsa"].items())]:
        x.add(who, amount)

    asked = ret["adjustments"]
    for who, paid in (asked.get("educator_expenses") or {}).items():
        x.add(who, -min(money(paid), D(fd["data"]["educator_limit"])))
    if s1.get("20"):
        for who, p in asked["ira"].items():
            x.add(who, -money(p.get("traditional")))
    if s1.get("21"):
        if q.get("student_loan_owner") not in ("taxpayer", "spouse", "joint"):
            raise InputError(f"{KEY}.student_loan_owner is missing. Who paid the student loan interest? Use taxpayer, spouse or joint.")
        x.add(q["student_loan_owner"], -s1["21"])
    for r in ret["unemployment"]:
        x.add(r["owner"], money(r["amount"]) - money(r.get("repaid")))
    x.add("joint", s1.get("1", 0))
    for r in ret["ssa_1099"]:
        if F["6b"]:
            x.add(r["owner"], F["6b"] * money(r["box5"]) / sum(money(b["box5"]) for b in ret["ssa_1099"]))
    if abs(x.you + x.spouse - F["11a"]) > 10:
        raise Unsupported("Each spouse's income doesn't add up to the federal return, so DC's Calculation J can't be worked out.")
    return x


class DistrictOfColumbia(State):
    CODE, NAME, KEY, AGENCY = "DC", "District of Columbia", KEY, "DC Office of Tax and Revenue"
    TAXES_UNEMPLOYMENT, WANTS_EMPLOYER_IDS = False, False
    SAME_TAX = ("MD", "VA")
    MAPS = MAPS
    WRITE = str
    FULL_NAMES = True       # some boxes are called "M.I"
    OPTIONAL = ("extension_payment", "files_form_d30", "claimed_as_dependent", "household_income", "keep_child_care_affordable", "loss_carryover_owner", "student_loan_owner", "us_government_dividends_spouse")

    # ------------------------------------------------ income

    def subtractions(self, ret, fd, q, data, notes):
        """({D-40 or Schedule I line: Shares}, {person: taxed retirement}, statement rows, household income)"""
        F, s1, people, year = fd["f1040"], fd["s1"] or {}, fd["people"], ret["tax_year"]
        out, rows = {k: Shares() for k in ("9", "10", "12", "13", "B1", "B6", "B7a", "B8", "B9", "B13")}, {"B1": [], "B13": []}
        out["9"].add("joint", s1.get("1", 0))
        out["10"].add("joint", F["6b"])
        for x in ret["unemployment"]:
            out["13"].add(x["owner"], money(x["amount"]) - money(x.get("repaid")))

        taxed = {}
        for x, name, part in self.taxed_retirement(ret, F):
            taxed[x["owner"]] = taxed.get(x["owner"], 0) + part
            kind = x.get(f"{KEY}_kind")
            if kind not in ("survivor", "railroad", "other"):
                raise InputError(f"{name}: {KEY}_kind is missing. Say what it is: survivor for a benefit from the federal or DC government to someone whose spouse or parent earned it, railroad for railroad retirement, or other.")
            if kind == "railroad":
                out["B13"].add(x["owner"], part)
                rows["B13"].append((x["payer"], D(part)))
            elif kind == "survivor" and year - people[x["owner"]]["_born"].year >= data["survivor_age"]:
                out["12"].add(x["owner"], part)

        joint = "spouse" in people
        us = self.government_interest(fd, q)
        for i, x in enumerate(ret["interest"], 1):
            part = money(x.get("us_treasury"))
            out["B1"].add(x.get("owner") if joint else "taxpayer", part, f"interest #{i}")
            rows["B1"] += [(x["payer"], part)] * bool(part)
        funds = dollars(money(q.get("us_government_dividends"))) if ret["dividends"] else 0
        if funds:
            owners = {x.get("owner") for x in ret["dividends"]} if joint else {"taxpayer"}
            theirs = 0
            if len(owners) > 1:
                theirs = self.amount(q, "us_government_dividends_spouse", "The spouses own different funds. How much of us_government_dividends is the spouse's?")
                out["B1"].add("spouse", theirs)
            out["B1"].add("taxpayer" if len(owners) > 1 else owners.pop(), funds - theirs, "dividends")
            rows["B1"].append(("Fund dividends that came from US government bonds: " + ", ".join(dict.fromkeys(x["payer"] for x in ret["dividends"])), D(funds)))

        for who, paid in self.by_person(q, "college_savings", people, "What each person put into a DC College Savings Plan account they own, with anything left over from the last five years.").items():
            counts = min(paid, data["college_savings_each"])
            out["B6"].add(who, counts)
            if paid > counts:
                notes.append(f"DC takes off up to ${data['college_savings_each']:,} a year of college savings for each account owner. The {who}'s other ${paid - counts:,} can be used on later DC returns, for up to five years.")
        educators = ret["adjustments"].get("educator_expenses") or {}
        for line, key, limit, why in (("B8", "teacher_supplies", data["teacher"]["supplies"], "Classroom supplies bought by a teacher in a DC public or charter school."), ("B9", "teacher_tuition", data["teacher"]["tuition"], "Courses, licenses and tests paid for by a teacher in a DC public or charter school.")):
            for who, paid in self.by_person(q, key, people, why).items():
                there = dollars(min(money(educators.get(who)), D(fd["data"]["educator_limit"]))) if line == "B8" else 0
                counts = max(0, min(paid, limit) - there)
                out[line].add(who, counts)
                if min(limit, paid - there) > counts:
                    notes.append(f"The {who}'s teacher deduction here is ${counts:,}. DC's booklet lowers its limit by what the federal return took off for supplies. The law can be read to allow ${min(limit, paid - there):,}. Ask the Office of Tax and Revenue if they want the larger amount.")
        household = 0
        disabled = self.by_person(q, "disabled_income", people, "For someone Social Security says is permanently and totally disabled, who gets disability benefits: their own income that DC taxes.", data["disabled"]["each"])
        if disabled:
            household = self.amount(q, "household_income", "The income of everyone in the home for the year, even income that isn't taxed, but not of tenants with a lease.")
            for who, x in disabled.items():
                out["B7a"].add(who, x if household < data["disabled"]["household_under"] else 0)
        for k, x in (("B1", us),):
            if abs(out[k].you + out[k].spouse - x) > 1:
                raise RuntimeError("US government interest doesn't add up")
        return out, taxed, rows, household

    def check_business(self, fd, q, data):
        for who in fd["people"]:
            gross = sum(c["1"] - c["2"] + c["6"] for c in fd["sc"] if c["owner"] == who)
            if gross > data["business_over"]:
                if "files_form_d30" not in q:
                    raise InputError(f"{KEY}.files_form_d30 is missing. A business that took in more than ${data['business_over']:,} in DC files its own Form D-30, unless over 80% of the money is for the owner's personal services and equipment, stock or other capital isn't a main source of it. See references/states/dc.md.")
                if flag(q, "files_form_d30", KEY):
                    raise Unsupported("Their business has to file DC Form D-30 (Unincorporated Business Franchise Tax Return), and its income comes off the D-40. This skill doesn't do that form.")

    # ------------------------------------------------ credits

    def earned_income_credit(self, ret, fd, claimed, data):
        """{27a to 27e}"""
        from engine import eic_children
        F, r, people = fd["f1040"], data["eitc"], fd["people"]
        if claimed or fd["earned"] <= 0:
            return {}
        if F["27a"] and fd["eic"]["children"]:
            return {"27a": len(fd["eic"]["children"]), "27b": fd["earned"], "27c": F["27a"], "27d": percent(F["27a"], r["with_children_percent"])}
        c, income = r["childless"], max(fd["earned"], F["11a"])
        if income > c["most_income"] or fd["investment"] + F["2a"] > c["investment_income"] or ret.get("married_but_lived_apart"):
            return {}
        if eic_children(ret, fd["deps"], people, ret["tax_year"]) or not any(c["born_after"] < p["_born"].isoformat() < c["born_before"] for p in people.values()) or not ret["main_home_in_us_over_half_year"]:
            return {}
        if "spouse" not in people and (fd["claimed"] or flag(ret["eitc"], "qualifying_child_of_another", "eitc")):
            return {}
        credit = D(fd["earned"]) * D(str(c["percent"])) / 100 if fd["earned"] < c["full_from"] else D(c["most"])
        credit -= max(0, income - c["phaseout_from"]) * D(str(c["phaseout_percent"])) / 100
        return {"27b": fd["earned"], "27e": max(0, dollars(credit))}

    def property_tax_credit(self, ret, fd, q, claimed, data, notes):
        """Schedule H, or {} when they can't have it."""
        r, year = data["property_tax_credit"], ret["tax_year"]
        ages = [year - p["_born"].year for p in fd["people"].values()]
        older, agi = max(ages) >= r["age"], max(0, fd["f1040"]["11a"])
        if agi > r["agi_older" if older else "agi"] or claimed and max(ages) < r["dependent_age"]:
            return {}
        x = q.get("home")
        if not isinstance(x, dict):
            raise InputError(f"{KEY}.home is missing. Their income is low enough for DC's homeowner and renter credit, worth up to ${r['most']:,}. Use {{}} if they don't qualify. references/states/dc.md says who does and what to enter.")
        if not x:
            return {}
        if x.get("kind") not in ("rent", "own") or x.get("type") not in TYPES:
            raise InputError(f"{KEY}.home needs kind (rent or own) and type ({', '.join(TYPES)}).")
        if ret["address"]["state"] != "DC" and not (x.get("address") or {}).get("street"):
            raise InputError(f"{KEY}.home.address is missing. The return has an address outside DC, so give the home's own: {{\"street\": \"100 Example Street NW\", \"apt\": \"4B\"}}.")
        H, help = {}, 0
        if x["kind"] == "rent":
            help = self.amount(x, "home.rent_supplement", "Rent help they got in the year under title III of DC's Rental Housing Act of 1977. Use 0 if none.")
            who = x.get("landlord") or {}
            if any(not who.get(k) for k in ("name", "street", "city", "state", "zip")):
                raise InputError(f"{KEY}.home.landlord needs name, street, city, state and zip. Add phone too.")
            H["1"], H["2 rent"] = agi, self.amount(x, "home.rent_paid", "The rent they paid themselves in the year.")
            bill = H["2"] = percent(H["2 rent"], r["rent_percent"])
        else:
            H["5"], bill = agi, self.amount(x, "home.property_tax", "The DC real property tax bill for the year, without special assessments, interest or penalties.")
            H["6"] = bill
        share = r["percent_older"] if older else up_to(r["percent"], agi, None)
        credit = min(r["most"], max(0, dollars(bill - D(agi) * share / 100)))
        if help and credit:
            notes.append(f"DC law (47-1806.06) takes rent help under title III of the Rental Housing Act off the property tax credit. Schedule H has no line for it, so line 3 is ${max(0, credit - help):,}, not the ${credit:,} on its worksheet.")
        H["3" if x["kind"] == "rent" else "7"] = max(0, credit - help)
        return H

    def child_care(self, ret, fd, q, taxable, data, notes):
        """Schedule ELC: one entry for each child."""
        r, year = data["keep_child_care_affordable"], ret["tax_year"]
        last = date.fromisoformat(r["not_four_by"])
        young = {f"dependent {i}" for i, d in enumerate(fd["deps"], 1) if d["_born"] > last.replace(year=year - 4)}
        if not young or taxable > r["income"]:
            return []
        asked, out, seen = q.get("keep_child_care_affordable"), [], set()
        if not isinstance(asked, list):
            raise InputError(f"{KEY}.keep_child_care_affordable is missing. A child under 4 on {last:%B} {last.day} can bring up to ${r['each']:,} back for care at a licensed DC child care center or home. Use [] if none.")
        for i, x in enumerate(asked, 1):
            name = f"{KEY}.keep_child_care_affordable #{i}"
            child = person(x.get("child"), fd["people"], fd["deps"], name)
            if x["child"] not in young:
                raise InputError(f"{name}: {child['first']} turned 4 by {last:%B} {last.day}, {last.year}, so their care doesn't count.")
            if x["child"] in seen:
                raise Unsupported(f"{name}: Schedule ELC has room for one child care center for each child.")
            seen.add(x["child"])
            for k in ("facility", "license"):
                if not x.get(k) and not (k == "license" and x.get("federal_property")):
                    raise InputError(f"{name}: {k} is missing.")
            paid = dollars(money(x.get("paid"), f"{name} paid"))
            under3 = child["_born"] > last.replace(year=year - 3)
            if not under3:
                notes.append(f"{child['first']} was 3 by {last:%B} {last.day}, so DC's child care credit only counts care through August 31, {year}. Check that the amount leaves out later care.")
            out.append({"who": x["child"], "child": child, "facility": x["facility"], "license": x.get("license"), "federal": flag(x, "federal_property", name), "paid": paid, "under3": under3, "credit": min(paid, r["each"])})
        if len(out) > r["most_children"]:
            raise Unsupported("Schedule ELC only has room for three children.")
        more = min(sum(x["paid"] for x in out), len(out) * r["each"]) - sum(x["credit"] for x in out)
        if more > 0:
            notes.append(f"Schedule ELC limits DC's Keep Child Care Affordable credit for each child. The law (D.C. Code 47-1806.15) seems to limit it for all the children together, which could give ${more:,} more. The return uses the form. Ask the Office of Tax and Revenue before claiming the rest.")
        return out

    def mention_child_tax_credit(self, ret, fd, agi, data, notes):
        r = data["child_tax_credit"]
        n = min(r["most_children"], sum(d["qualifying_child"] and ret["tax_year"] - d["_born"].year < r["under_age"] for d in fd["deps"]))
        over = max(0, agi - by_status(r["income"], fd["status"]))
        credit = n * r["each"] - r["lose_each"] * -(-over // r["for_each"])
        if credit > 0:
            notes.append(f"DC's child tax credit isn't on this return. The Office of Tax and Revenue says it was repealed, and the D-40 has no line for it. But a later act undid the repeal for a while, and the published D.C. Code still lists it (47-1806.17). If it counts, it's worth ${credit:,} here. Ask the office. They usually have three years to amend.")

    def health(self, fd, q, data):
        """{Schedule HSR question: yes or no}, or None when everyone was covered all year."""
        if flag(q, "full_year_health_coverage", KEY):
            return None
        r, agi = data["health"], fd["f1040"]["11a"]
        answers = {"2": fd["claimed"], "3": agi < r["gross_income"][fd["status"]], "4": agi <= r["agi"]}
        if not any(answers.values()):
            raise Unsupported("Someone in the family went without health coverage for part of the year. DC may charge for that, unless an exemption applies (Schedule HSR). This skill doesn't work out the charge.")
        return answers

    # ------------------------------------------------ the return

    def compute(self, ret, fd, q, data, notes):
        F, people, status, s1 = fd["f1040"], fd["people"], fd["status"], fd["s1"] or {}
        joint, claimed = "spouse" in people, False
        self.stop_on(q, other_adjustments="Something they have needs a line of DC's Schedule I that this skill doesn't do yet.", other_credits="They have a DC credit that this skill doesn't do yet.")
        if fd["claimed"]:
            claimed = flag(q, "claimed_as_dependent", KEY)
            if claimed and status != "single":
                raise Unsupported("DC has a filing status for someone claimed as a dependent on another return. This skill only does it for single people.")
        self.check_business(fd, q, data)
        health = self.health(fd, q, data)

        bonds, bond_rows = Shares(), []
        for x, name, amount in self.other_bonds(ret, "It's the part from DC, DC Water, Metro (WMATA) or the DC Housing Finance Agency, or from a US territory such as Puerto Rico."):
            bonds.add(x.get("owner") if joint else "taxpayer", amount, name)
            bond_rows += [(x["payer"], amount)] * bool(amount)
        off, taxed, rows, household = self.subtractions(ret, fd, q, data, notes)
        whole = {k: dollars(x.you + x.spouse) for k, x in off.items()}
        L = {"a": F["1z"] + s1.get("7", 0), "b": s1.get("3", 0), "c": F["7a"], "4": F["11a"], "6": dollars(bonds.you + bonds.spouse)}
        L["7"] = L["4"] + L["6"]
        L.update({k: whole[k] for k in ("9", "10", "12", "13")})
        room = max(0, L["7"] - sum(x for k, x in whole.items() if k != "B7a"))
        if whole["B7a"] > room:
            raise InputError(f"{KEY}.disabled_income is more than all the income that DC taxes. Leave out Social Security and anything else DC doesn't tax.")
        I = {"A7": L["6"], "A9": L["6"], **{k: x for k, x in whole.items() if k[0] == "B"}, "B7b": household}
        I["B16"] = L["14"] = sum(x for k, x in whole.items() if k[0] == "B")
        L["15"] = sum(L[k] for k in ("9", "10", "12", "13", "14"))
        L["16"] = L["7"] - L["15"]

        G, C, extra = {}, {}, data["age_or_blind"]
        if fd["itemized"]:
            C = itemized(fd["sa"], L["16"], data)
            L["17"], L["18"] = "itemized", C.get("n", C["f"])
        else:
            G = {"a": data["standard_deduction"][status]}
            for who, (old, blind) in (("taxpayer", "bc"), ("spouse", "de")):
                if who in people:
                    G.update({old: int(people[who]["_born"].isoformat() < extra["born_before"]), blind: int(people[who]["blind"])})
            G["f"] = sum(G.get(k, 0) for k in "bcde")
            G["g"] = G["f"] * by_status(extra, status)
            G["h"] = G["a"] + G["g"]
            G = {k: x for k, x in G.items() if x}
            L["17"], L["18"] = "standard", G["h"]
        L["19"] = L["16"] - L["18"]
        L["20"], J = tax(L["19"], data), {}
        if joint and L["19"] > data["brackets"][-2]["over"]:
            J = self.apart(ret, fd, q, taxed, bonds, off, L, data)
            if J["i"] < L["20"]:
                L["20"] = J["i"]
            else:
                J = {}
        self.other_way(fd, C, L, data, notes)

        care = fd["care"]["lines"].get("9c", 0) if fd["care"] else 0
        L["21 federal"], L["21"] = care, percent(care, data["child_care_percent"])
        L["23"] = L["21"]
        L["24"] = max(0, L["20"] - L["23"])
        L["25"] = 0
        L["26"] = L["24"] + L["25"]
        L.update({k: 0 for k in ("27a", "27b", "27c", "27d", "27e")})
        L.update(self.earned_income_credit(ret, fd, claimed, data))
        H = self.property_tax_credit(ret, fd, q, claimed, data, notes)
        L["28"] = H.get("3", 0) + H.get("7", 0)
        elc = self.child_care(ret, fd, q, L["19"], data, notes)
        U = {"b2": sum(x["credit"] for x in elc)}
        U["b3"] = L["29"] = U["b2"]
        L["30"] = L["27d"] + L["27e"] + L["28"] + L["29"]
        self.mention_child_tax_credit(ret, fd, L["16"], data, notes)

        for employer, code in self.withheld_elsewhere(fd):
            notes.append(f"{employer} withheld {code} tax. {code} usually doesn't tax the wages of people who live in DC, and this return has no credit for it. File with {code} to get it back.")
        L["31"] = dollars(sum(self.withheld(ret, fd).values()))
        L["32"], L["33"] = self.estimated(ret) + self.last_years_credit(q, "It's on line 39 of the 2024 D-40."), self.extension(q)
        L["36"] = L["30"] + L["31"] + L["32"] + L["33"]
        L["37"], L["38"] = max(0, L["26"] - L["36"]), max(0, L["36"] - L["26"])
        L["42"], L["43"] = L["37"], L["38"]
        if L["37"] >= data["underpayment_note_from"]:
            notes.append("DC may add interest for paying too little during the year (Form D-2210). Line 40 is left blank, and the Office of Tax and Revenue will bill you if it applies.")
        if L["43"] and L["27d"] + L["27e"] >= data["eitc"]["monthly_from"]:
            notes.append("DC can pay its earned income credit in 12 monthly payments instead of all at once. This return asks for one payment. Monthly payments can cost someone their food benefits (SNAP), so ask first.")
        if H.get("5") is not None:
            notes.append("People who have owned and lived in their DC home for seven years or more should look at Schedule L, a separate credit for lower income homeowners whose tax went up by more than 5%. It's filed on its own by December 31, 2026, and isn't in this packet.")

        cover = [("DC adjusted gross income (line 16)", L["16"]), ("DC taxable income (line 19)", L["19"]), ("Tax (line 20)", L["20"])]
        cover += [(f"{name} (line {k})", L[k]) for name, k in (("Child and dependent care credit", "21"), ("DC earned income credit", "27d"), ("DC earned income credit", "27e"), ("Property tax credit", "28"), ("Keep Child Care Affordable credit", "29"), ("DC tax withheld", "31")) if L[k]]
        if L["32"] + L["33"]:
            cover.append(("Other payments (lines 32 and 33)", L["32"] + L["33"]))
        S = {**G, "i": len(fd["deps"]), **{f"J {k}": x for k, x in J.items()}}
        E = {f"{line} child {i}": x[k] for i, x in enumerate(elc, 1) for line, k in (("10", "paid"), ("12", "credit"))}
        sheets = line_sheets(LABELS, {"Form D-40": L, "Schedule S": S, "Calculation F": C, "Schedule I": I if I["A9"] or I["B16"] else {}, "Schedule H": H if L["28"] else {}, "Schedule ELC": E, "Schedule U": U})
        return {"refund": L["43"], "owed": L["42"], "cover": cover, "sheets": sheets, "L": L, "G": G, "C": C, "J": J, "I": I, "H": H, "U": U, "elc": elc, "health": health, "claimed": claimed, "rows": {**rows, "A7": bond_rows}}

    def apart(self, ret, fd, q, taxed, bonds, off, L, data):
        """Calculation J on Schedule S: each spouse's own income, taxed apart."""
        own = couples_income(ret, fd, q, taxed)
        theirs = {"a": dollars(own.spouse), "b": dollars(bonds.spouse)}
        # Social Security goes with the person it's paid to, so it cancels out here.
        benefits = sum(money(x["box5"]) for x in ret["ssa_1099"])
        security = fd["f1040"]["6b"] * sum(money(x["box5"]) for x in ret["ssa_1099"] if x["owner"] == "spouse") / benefits if benefits else 0
        theirs["d"] = dollars(sum((x.spouse for k, x in off.items() if k != "10"), D(security)))
        J = {}
        for k, line in (("a", "4"), ("b", "6"), ("d", "15")):
            J[f"{k} you"], J[f"{k} spouse"] = L[line] - theirs[k], theirs[k]
        for who in ("you", "spouse"):
            J[f"c {who}"] = J[f"a {who}"] + J[f"b {who}"]
            J[f"e {who}"] = J[f"c {who}"] - J[f"d {who}"]
        J["g you"], J["g spouse"] = split(L["19"], J["e you"], J["e spouse"])
        for who in ("you", "spouse"):
            J[f"f {who}"] = J[f"e {who}"] - J[f"g {who}"]
            J[f"h {who}"] = tax(J[f"g {who}"], data)
        J["i"] = J["h you"] + J["h spouse"]
        return J

    def other_way(self, fd, C, L, data, notes):
        """DC has to follow the federal choice to itemize, and its form leaves out some taxes."""
        fed, F, status = fd["data"], fd["f1040"], fd["status"]
        if not C:
            return
        sa = fd["sa"]
        lost = (sa["5a"] if sa["5a_sales"] else 0) + sa["5c"]
        if lost:
            notes.append(f"DC's Calculation F leaves out ${lost:,} of sales or personal property tax. The law (D.C. Code 47-1803.04) only rules out income taxes, so they might be allowed to deduct it. The return uses the form. Ask the Office of Tax and Revenue before claiming more.")
        count = sum((p["_born"].isoformat() < data["age_or_blind"]["born_before"]) + p["blind"] for p in fd["people"].values())
        standard = data["standard_deduction"][status] + count * by_status(data["age_or_blind"], status)
        gap = F["12e"] - fed["standard_deduction"][status] - count * fed["extra_standard_deduction"][status]
        saved = tax(L["19"], data) - tax(L["19"] - (standard - L["18"]), data)
        rate = max(rate for over, rate in fed["brackets"][status] if F["15"] >= over)
        if standard > L["18"] and not fd["claimed"] and saved > D(gap) * D(str(rate)) / 100:
            notes.append(f"DC makes people follow the federal choice between itemizing and the standard deduction. The federal return itemizes, because that's better there. The standard deduction on both would add ${gap:,} to federal taxable income and save up to ${saved:,} of DC tax, so it may cost less overall. Ask before changing it.")

    # ------------------------------------------------ paper

    def who(self, ret, fd, private):
        """Names, numbers and address in capital letters, without dashes."""
        a, v = ret["address"], {}
        for who, p in fd["people"].items():
            at = "sp_" if who == "spouse" else ""
            v.update({f"{at}first": p["first"], f"{at}mi": p.get("middle_initial"), f"{at}last": surname(p), f"{at}ssn": private.get(f"{who}_ssn"), f"{at}dob": p["_born"].strftime("%m%d%Y")})
        street, apt = a["street"], f"Apt {a['apt']}" if a.get("apt") else ""
        zipcode = digits(a["zip"], 9)
        v.update({"street": street, "street2": apt, "city": a["city"], "state": a["state"], "zip": zipcode[:5], "zip4": zipcode[5:], "phone": digits(fd["people"]["taxpayer"].get("phone")), "email": fd["people"]["taxpayer"].get("email")})
        if len(f"{street} {apt}") <= 30:
            v.update(street=f"{street} {apt}".strip(), street2="")
        return v

    def fill(self, folder, st, form, values):
        """Capital letters, no commas or cents, blank for zero unless the line asks for one, filled ovals, and an oval instead of a minus sign for a loss."""
        fields, text = self.MAPS[form], {}
        for k, x in values.items():
            if isinstance(x, int) and not isinstance(x, bool):
                if x < 0:
                    if f"{k}_loss" not in fields:
                        raise RuntimeError(f"{form}: {k} can't be negative")
                    text[f"{k}_loss"] = True
                text[k] = abs(x) if x or (form, k) in ZEROS else None
            else:
                text[k] = x.upper() if isinstance(x, str) else x
        return pdfkit.fill(self.blank(folder, st, form), fields, text, self.FULL_NAMES, write=str, ovals=fields)

    def forms(self, ret, fd, st, private, folder):
        L, G, J, H, deps, data, q = st["L"], st["G"], st["J"], st["H"], fd["deps"], st["data"], ret[KEY]
        me = self.who(ret, fd, private)
        top = {k: me.get(k) for k in ("last", "ssn")}
        v = {**me, **{k: x for k, x in L.items() if k in MAPS["d-40"]}, "claimed" if st["claimed"] else "separate" if J else fd["status"]: True, L["17"]: True, "24": L["24"] if L["20"] else None, "calculation_j": bool(J), "covered": st["health"] is None, "not_covered": st["health"] is not None}
        if L["43"]:
            bank = self.bank_values(private)
            v.update(bank or {"paper_check": True}, in_us=True)
        out = [("Form D-40", self.fill(folder, st, "d-40", v))]

        other = ret.get("qualifying_person_name") if fd["status"] in ("hoh", "qss") else None
        if G or deps or J or other:
            v = {**top, **{k: x for k, x in {**G, **J}.items() if k != "i"}, "i": len(deps), "j_i": J.get("i"), "other_first": other}
            for i, d in enumerate(deps, 1):
                v.update({f"dep{i}_first": d["first"], f"dep{i}_mi": d.get("middle_initial"), f"dep{i}_last": surname(d), f"dep{i}_ssn": anyone_ssn(f"dependent {i}", private), f"dep{i}_relationship": d["relationship"], f"dep{i}_dob": d["_born"].strftime("%m%d%Y")})
            out.append(("Schedule S", self.fill(folder, st, "schedule-s", v)))
        if L["28"]:
            x = q["home"]
            v = {**me, **H, x["type"]: True}
            place = x.get("address") or {}
            v.update(home1=place.get("street"), home2=f"Apt {place['apt']}" if place.get("apt") else "")
            if x["kind"] == "rent":
                who, zipcode = x["landlord"], digits(x["landlord"]["zip"], 9)
                v.update({f"landlord_{k}": who.get(k) for k in ("name", "street", "apt", "city", "state")}, landlord_phone=digits(who.get("phone")), landlord_zip=zipcode[:5], landlord_zip4=zipcode[5:])
            else:
                v.update({k: str(x.get(k) or "") for k in ("square", "suffix", "lot")})
            out.append(("Schedule H", self.fill(folder, st, "schedule-h", v)))
        if st["I"]["A9"] or st["I"]["B16"]:
            out.append(("Schedule I", self.fill(folder, st, "schedule-i", {**top, **st["I"]})))
        if L["29"]:
            out.append(("Schedule U", self.fill(folder, st, "schedule-u", {**top, **st["U"]})))
            v = {k: me.get(k) for k in ("first", "mi", "last", "ssn")}
            for i, x in enumerate(st["elc"], 1):
                name, split_at = x["facility"], 0
                if len(name) > 20:                  # two short rows
                    split_at = name.rfind(" ", 0, 21)
                v.update({f"no_subsidy{i}": True, f"under4{i}": True, f"first{i}": x["child"]["first"], f"last{i}": surname(x["child"]), f"ssn{i}": anyone_ssn(x["who"], private), f"dob{i}": x["child"]["_born"].strftime("%m%d%Y"), f"relationship{i}": x["child"]["relationship"],
                          f"facility{i}": name[:split_at] if split_at > 0 else name, f"facility_more{i}": name[split_at + 1:] if split_at > 0 else "", f"license{i}": str(x["license"] or ""), f"federal{i}": x["federal"], f"not_federal{i}": not x["federal"],
                          f"facility_id{i}": self.facility_id(ret, x["facility"], private), f"under3{i}": x["under3"], f"over3{i}": not x["under3"], f"paid{i}": x["paid"], f"credit{i}": x["credit"]})
            out.append(("Schedule ELC", self.fill(folder, st, "schedule-elc", v)))
        if st["health"]:
            v = {**{k: x for k, x in me.items() if k in MAPS["schedule-hsr"]}, "gap": True, **{f"{k}_{'yes' if x else 'no'}": True for k, x in st["health"].items()}, **{str(n): 0 for n in range(13, 18)}}
            out.append(("Schedule HSR", self.fill(folder, st, "schedule-hsr", v)))
        out += self.statement(ret, fd, st, me)
        if st["owed"]:
            v = {k: x for k, x in me.items() if k in MAPS["d-40p"]}
            v["street"] = " ".join(x for x in (me["street"], me["street2"]) if x)
            out.append(("D-40P (payment voucher)", self.fill(folder, st, "d-40p", {**v, "amount": st["owed"]})[:1]))
        return out

    def facility_id(self, ret, name, private):
        """The center's tax number, when it's also one of the care providers on the federal return."""
        same = [i for i, p in enumerate((ret.get("care") or {}).get("providers") or []) if p["name"].strip().lower() == name.strip().lower()]
        number = provider_id(ret["care"]["providers"][same[0]], same[0], private) if len(same) == 1 else ""
        return digits(number, 9)

    def statement(self, ret, fd, st, me):
        parts = (("A7", "Calculation A, Line 7 Statement", "Interest from the bonds of other states and their cities and counties. It isn't in federal income."),
                 ("B1", "Calculation B, Line 1 Statement", "Interest and dividends from US government debt that are in federal income."),
                 ("B13", "Calculation B, Line 13 Statement", "Railroad retirement benefits that are in federal income. No state or DC tax applies to them (45 USC 231m)."))
        story = []
        for line, title, why in parts:
            if st["I"].get(line):
                story += [pdfkit.para(title, pdfkit.H2), pdfkit.para(why, pdfkit.ROW)] + [pdfkit.para(f"{escape(payer)}: ${amount:,.2f}", pdfkit.ROW) for payer, amount in st["rows"][line]] + [pdfkit.para(f"<b>Total, rounded: ${st['I'][line]:,}</b>", pdfkit.ROW)]
        if not story:
            return []
        number = me.get("ssn") or "_______________"
        return [("Statement for Schedule I", pdfkit.make_pdf([pdfkit.para(f"{ret['tax_year']} DC Schedule I", pdfkit.H1), pdfkit.para(f"{escape(couple(fd['people']))}, taxpayer identification number {number}", pdfkit.ROW)] + story, "Mail this page with your DC return."))]

    def filing(self, ret, fd, st, private):
        L, year, people = st["L"], ret["tax_year"], fd["people"]
        write, attach = [], []
        if L["43"] and not private.get("routing"):
            write.append("The refund is set to come as a paper check. For direct deposit, get a clean copy of page 3 instead, and don't mark both. DC sends a paper check anyway the first time someone asks for direct deposit.")
        if fd["status"] in ("hoh", "qss") and ret.get("qualifying_person_name"):
            write.append("On Schedule S, page 1, at the bottom, write the last name, Social Security number and birth date of the person who qualifies you for your filing status.")
        if any(not self.facility_id(ret, x["facility"], private) for x in st["elc"]):
            write.append("On Schedule ELC, line 8, write each child care center's taxpayer identification number. The center has to give it to you.")
        if L["28"] and ret[KEY]["home"]["kind"] == "rent" and not digits(ret[KEY]["home"]["landlord"].get("phone")):
            write.append("On Schedule H, write your landlord's phone number.")
        if L["31"]:
            attach.append("Staple a copy of every W-2 and 1099 that shows DC tax withheld to the front of Form D-40, where it says so on the left edge. Don't cover the bar code.")
        pay = (f"Pay online at MyTax.DC.gov. Or make a check or money order out to \"DC Treasurer\". Write your Social Security number, daytime phone number, \"{year}\" and \"Form D-40\" on it. Cut out one of the two D-40P vouchers, staple the payment to it, "
               "and put it in the envelope without attaching it to the return.")
        over = st["data"]["federal_copy_over"]
        warning = f"Don't mail a copy of your federal return. DC doesn't want one on paper. If gross income, before any expenses, was over ${over['single']:,} (${over['mfj']:,} for a couple), DC sends a letter about uploading a copy at MyTax.DC.gov."
        where = "They go at the top of all three pages of Form D-40, and at the top of each schedule." + (" The children's numbers go on Schedule S." if fd["deps"] else "") + " Write them without dashes."
        return {"warning": warning, "sign": "Form D-40, page 3", "ssn_where": where, "bank_where": "on Form D-40, page 3" if st["refund"] else "", "write": write, "attach": attach,
                "print": "Use plain white letter paper and black ink, one side only, at full size.", "stack": "Staple the schedules behind Form D-40, in the upper left corner. The voucher stays loose." if st["owed"] else "Staple the schedules behind Form D-40, in the upper left corner.",
                "pay": pay, "address": st["data"]["mail"]["payment" if st["owed"] else "refund"]}
