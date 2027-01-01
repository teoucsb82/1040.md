"""Nebraska, full-year residents: Form 1040N with Schedule I, Form 2441N and Form PTC."""
from datetime import date
from decimal import ROUND_HALF_UP, Decimal as D
from io import BytesIO

from pypdf import PdfReader
from reportlab.pdfgen import canvas

import pdfkit
from common import InputError, Unsupported, dollars, flag, money
from names import anyone_ssn, given, provider_id, ssn, surname
from states.base import FEDERAL_COPY, State, line_sheets, part_of, percent, up_to

KEY = "nebraska"
ASK = "Ask the Department of Revenue before filing: 800-742-7474."
KINDS = ("military", "civil_service", "railroad", "other")
SUBTRACTIONS = {"employer_college_savings": "21", "tribal_income": "25", "nebraska_agricultural_bonds": "28", "nifa_bonds": "29", "build_america_bonds": "30", "first_responder_premiums": "36", "highway_bonds": "37",
                "medical_debt_relief_fund": "40", "national_guard": "41"}
CERTIFIED = {"family_caregiver": ("32", "Form 3165"), "child_care": ("48", "Form 7203"), "early_childhood_staff": ("49", "Form SR-3605"), "reverse_osmosis": ("50", "Form 1040N-OS"), "direct_support": ("51", "Form 3157-A")}
PROOF = {"25": "papers that show the income was earned in Indian country", "36": "proof of 20 years of full-time work as a police officer or firefighter, and the insurance premium notice", "40": "the State Treasurer's record of the gift to the Medical Debt Relief Fund",
         "41": "papers from the Nebraska National Guard that show the pay"}
LABELS = {
    "Form 1040N": {"4a": "Exemption for yourself", "4b": "Exemption for your spouse", "4c": "Exemptions for dependents", "4": "Nebraska personal exemptions", "5": "Federal adjusted gross income", "6": "Nebraska standard deduction",
                   "7": "Federal itemized deductions", "8": "State and local income taxes in them", "9": "Nebraska itemized deductions", "10": "Nebraska deduction", "11": "Income before adjustments", "12": "Adjustments that add income",
                   "13": "Adjustments that lower income", "14": "Nebraska taxable income", "15": "Nebraska income tax", "16b": "Federal tax on early retirement withdrawals", "16c": "Federal taxes that count", "16": "Nebraska other tax",
                   "17": "Nebraska tax before credits", "18": "Personal exemption credit", "23": "Child and dependent care credit", "32": "Family caregiver credit", "34": "Nonrefundable credits", "35": "Tax after those credits",
                   "36": "Nebraska tax withheld on W-2s", "37": "Nebraska tax withheld on 1099s", "40": "Nebraska tax paid ahead", "42": "Refundable child and dependent care credit", "97": "Children for the earned income credit",
                   "98": "Federal earned income credit", "44": "Nebraska earned income credit", "45": "Community college property tax credit", "46": "Volunteer emergency responder credit", "47": "Stillborn child credit",
                   "48": "Child care tax credit", "49": "School readiness credit for staff", "50": "Reverse osmosis system credit", "51": "Direct support professional credit", "53": "Payments and refundable credits",
                   "55": "Tax paid", "57": "Total tax", "91": "Purchases that owe state use tax", "92": "State use tax", "93": "Purchases that owe local use tax", "94": "Local use tax", "58": "Use tax", "59": "Amount due",
                   "60": "Overpayment", "61": "Applied to next year", "62": "Wildlife fund donation", "63": "Refund"},
    "Schedule I": {"1": "Tax-exempt interest", "2": "The part from Nebraska", "3": "Interest from other states' bonds", "13": "Total added", "14": "State tax refund in federal income", "15": "US government interest",
                   "16": "Fund dividends from US government bonds", "17": "US government income", "18": "Railroad retirement", "20": "College savings", "21": "Employer's college savings", "22": "Enable savings",
                   "25": "Tribal income", "28": "Nebraska agricultural bond interest", "29": "NIFA bond interest", "30": "Build America bond interest", "31": "Social Security", "32": "Military retirement",
                   "36": "Retired first responder's health insurance", "37": "Nebraska highway bond interest", "38": "Civil Service Retirement annuity", "40": "Medical Debt Relief Fund gifts",
                   "41": "Nebraska National Guard pay", "44": "Total taken out"},
    "Form 2441N": {"3": "Care costs that count", "4": "Your earned income", "5": "Your spouse's earned income, or yours", "6": "Smallest of lines 3, 4 and 5", "7": "Federal adjusted gross income", "8": "Federal rate, in hundredths",
                   "9": "Nebraska rate, in hundredths", "10": "Line 6 times the federal rate", "11": "Refundable care credit", "14": "Dependent care benefits", "15": "Carried over from last year", "16": "Forfeited or carried to next year",
                   "17": "Benefits that count", "18": "Care costs for the year", "19": "Smaller of lines 17 and 18", "20": "Your earned income", "21": "Your spouse's earned income, or yours", "22": "Smallest of lines 19 to 21",
                   "23": "Most that can be tax-free", "25": "Benefits not from your own business", "27": "Tax-free benefits", "28": "Taxable benefits", "29": "Most the credit allows", "30": "Tax-free benefits",
                   "31": "What's left", "32": "Care costs less the benefits", "33": "Smaller of lines 31 and 32"},
    "Form PTC": {"2a": "Community college property taxes paid", "1": "Community college property tax credit"},
}
ALWAYS = {"Form 1040N": ("5", "6", "10", "11", "14", "35", "58"), "Form 2441N": ("11",)}

ASSETS = "During 2025, did you receive, sell, exchange, gift, or otherwise dispose of a digital asset or a financial interest in a digital asset?"
FOREIGN = "Is the taxpayer claiming any benefits or tax credits from a business that is, or is owned in whole or part, by a foreign adversarial company? (See instructions)"
NAMES = {"first": "Your First Name and Middle Initial", "last": "Last Name", "sp_first": "If a Joint Return Spouses First Name and Middle Initial", "sp_last": "Last Name_2", "street": "Current Mailing Address Number and Street or PO Box"}
PARCEL = {"year": "Property Tax Year For most this will be 2024Row", "county": "Nebraska County Number Do not enter county numbers from license platesRow", "tax": "Nebraska Community College Property Taxes You PaidRow"}
MAPS = {
    "1040n": {**NAMES, "city": "City", "state": "State", "zip": "ZIP Code", "district": "High School District Code", "assets_yes": f"{ASSETS}/yes", "assets_no": f"{ASSETS}/no", "foreign_no": f"{FOREIGN}/no",
              "farmer": "Farmer/Rancher/On", "active_military": "Active Military/On", "single": "Single/Choice1", "mfj": "Married, filing jointly/Choice2", "hoh": "Head of Household/Choice4", "qss": "Qualifying surviving spouse (QSS)/Choice5",
              "65": "2a_65 or older/Choice6", "blind": "2a_Blind/Choice7", "sp_65": "2a_Spouse_65 or older/Choice8", "sp_blind": "2a_Spouse_Blind/Choice9", "claimed": "2b_You/Choice10", "sp_claimed": "2b_Spouse/Choice11",
              "resident": "3_Resident/Choice12", **{f"ssn{n}": f"Your Social Security Number{'' if n == 1 else n - 1}" for n in (1, 2, 3)}, **{f"sp_ssn{n}": f"Spouses Social Security Number{'' if n == 1 else n - 1}" for n in (1, 2, 3)},
              **{f"dep{n}_ssn": f"Dependent SSN {n}" for n in (1, 2, 3)}, **{f"dep{n}": f"Dependents First and Last Name {n}" for n in (1, 2, 3)}, "capped": "If entereing federal tax, check box/Yes",
              **{f"certificate{line}": f"Enter Certificate Number from {form}" for line, form in CERTIFIED.values()}, "local_rate": "Local Rate", "local_code": "Local Code", "routing": "64a", "type": "64b", "account": "64c", "phone": "Daytime Phone",
              **{k: k for k in LABELS["Form 1040N"]}},
    "schedules": {"name": "Name on Form 1040N", "ssn1": "SSN1", "ssn2": "SSN2", "ssn3": "SSN3", "1a": "1 Interest income from all state and local obligations exempt from federal tax", "1b": "1b Amount", "2a": "a List type", "2b": "b Amount",
                  "15a": "a List type_2", "15b": "b Amount_2", "16a": "16a_schI", "16b": "16b_schI", "16c": "16c_schI", "16d": "16d_schI", "18a": "a List type_3", "18b": "b Amount_3", "22b": "b Amount_4",
                  **{k: k for k in LABELS["Schedule I"]}},
    "2441n": {"name": "Name on Form 1040N", "ssn1": "Social", "ssn2": "Security", "ssn3": "Number", "back_name": "Name as Shown on Form 1040N", "back_ssn1": "Social 5", "back_ssn2": "Security 5", "back_ssn3": "Number 5",
              **{f"p{n}_{k}": f"{box}Row{n}" for n in (1, 2, 3) for k, box in (("name", "A Care Providers Name 1"), ("id", "C Identifying Number SSN or EIN"), ("paid", "D Amount Paid See Federal Form 2441 instructions"))},
              **{f"p{n}_{k}": f"B Address Number Street Apt No City State and ZIP CodeRow{2 * n - 1 + i}" for n in (1, 2, 3) for i, k in enumerate(("street", "city"))},
              **{f"q{n}_{k}": f"{box}Row{n}" for n in (1, 2, 3) for k, box in (("first", "First"), ("last", "Last"), ("cost", "C Qualified Expenses You Incurred and Paid in 2025 for the Person Listed in Column A"))},
              **{f"q{n}_ssn{i}": f"{part} {n + 1}" for n in (1, 2, 3) for i, part in enumerate(("Social", "Security", "Number"), 1)},
              **{k: {"8": "Qualified expense 8", "9": "Qualified expense 9", "27": "Excluded benefits"}.get(k, k) for k in LABELS["Form 2441N"]}, "24": "24"},
    "ptc": {"name": "Name on Tax Return", "ssn": "Social Security Number or Nebraska ID Number", "1040n": "1040N/On", "1": "1", "2a": "2a", **{f"{k}{n}": f"{box}{n}" for n in range(1, 22) for k, box in PARCEL.items()}},
    "1040n-v": {**NAMES, "city": "City State ZIP Code", **{f"ssn{n}": f"SSN{n}" for n in (1, 2, 3)}, **{f"sp_ssn{n}": f"SSN{n + 3}" for n in (1, 2, 3)}, "phone": "Daytime Phone Number", "amount": "Amount Remitted"},
}


def tax(income, status, data):
    """Line 15. Each row of the printed table has the tax on its middle. Past the end, it's the tax there and a percentage of the rest."""
    r = data["tax_table"]
    if income <= r["from"]:
        return 0
    if income > r["to"]:
        return dollars(r["tax_at_end"][status] + (income - r["to"]) * D(str(r["top_percent"])) / 100)
    middle = income - 1 - (income - 1 - r["from"]) % r["step"] + D(r["step"]) / 2
    total, start = D(0), 0
    for top, rate in r["brackets"][status] + [[r["to"], r["top_percent"]]]:
        total += max(0, min(middle, top) - start) * D(str(rate)) / 100
        start = top
    return dollars(total)


def standard_deduction(boxes, status, data):
    """The chart for line 6. boxes is how many are checked on line 2a."""
    base, each = data["standard_deduction"][status]
    return base + boxes * each


def care_credit(costs, agi, data):
    """Lines 7 to 11 of Form 2441N. costs is line 6."""
    r = data["care"]
    L = {"7": agi, "8": up_to(r["federal_percent"], agi, 0), "9": up_to(r["state_percent"], agi, 0)}
    L["10"] = percent(costs, L["8"])
    L["11"] = percent(L["10"], L["9"])
    return L


class Written(int):
    """A number with its own way of being written."""
    def __new__(cls, n, text):
        x = super().__new__(cls, n)
        x.text = text
        return x


def before_cents(n):
    """Form 2441N's boxes run under the column for cents, so dollars stay to the left of it."""
    return n.text if isinstance(n, Written) else pdfkit.amount(n) + " " * 6


def digits(number):
    """{1: three digits, 2: two, 3: four}, for a Social Security number that has a box for each part."""
    n = "".join(c for c in str(number or "") if c.isdigit())
    return {1: n[:3], 2: n[3:5], 3: n[5:]}


class Nebraska(State):
    CODE, NAME, KEY, AGENCY = "NE", "Nebraska", KEY, "Nebraska Department of Revenue"
    MAPS = MAPS
    OPTIONAL = ("active_military", "farmer_rancher", "stillborn_certificates", "extension_payment", "apply_to_next_year", "wildlife_donation")

    def compute(self, ret, fd, q, data, notes):
        self.stop_on(q, other_adjustments="They have income that Nebraska adds or takes out in its own way, on Schedule I. This skill can't work it out yet.",
                     other_credits="They have a Nebraska credit that this skill can't work out yet, so the return would leave out money.",
                     foreign_adversarial_company="They have a benefit or credit from a business tied to a foreign adversarial company. Nebraska takes some of those away, and this skill can't check which.")
        if str(q.get("high_school_district")) not in data["school_districts"]:
            raise InputError(f"{KEY}.high_school_district has to be one of Nebraska's seven-digit codes, like \"5555001\". Find their county and high school district in the list: see references/states/ne.md.")
        F, deps, status, people, s2 = fd["f1040"], fd["deps"], fd["status"], fd["people"], fd["s2"] or {}
        w2_tax = dollars(sum((tax for *_, tax in self.w2s(fd)), D(0)))
        born = date.fromisoformat(data["born_before_for_65"])
        boxes = {who: (p["_born"] < born, bool(p["blind"])) for who, p in people.items()}
        S, detail = self.schedule_i(ret, fd, q, data, notes)
        L = {"4a": int(not people["taxpayer"]["can_be_claimed_as_dependent"]), "4b": int("spouse" in people and not people["spouse"]["can_be_claimed_as_dependent"]), "4c": len(deps), "5": F["11a"]}
        L["4"] = L["4a"] + L["4b"] + L["4c"]
        if L["4a"] + L["4b"] < len(people):
            notes.append(f"Nebraska: no ${data['exemption_credit']} exemption credit for someone who can be claimed by somebody else. That's what the form says. Page 12 of the booklet says it only matters if they are claimed, so if nobody did, they can ask the state.")
        count = sum(map(sum, boxes.values()))
        L["6"] = standard_deduction(count, status, data)
        if fd["claimed"]:
            federal = fd["data"]
            L["6"] = min(L["6"], min(fd["dependent_deduction_base"], federal["standard_deduction"][status]) + count * federal["extra_standard_deduction"][status])
        if fd["itemized"]:
            L["7"], L["8"] = fd["sa"]["17"], 0 if fd["sa"]["5a_sales"] else fd["sa"]["5a"]
            L["9"] = L["7"] - L["8"]
        L["10"] = max(L["6"], L.get("9", 0))
        L["11"] = L["5"] - L["10"]
        L["12"], L["13"] = S["13"], S["44"]
        L["14"] = max(0, L["11"] + L["12"] - L["13"])
        L["15"] = tax(L["14"], status, data)
        L["16b"] = L["16c"] = s2.get("8", 0)
        L["16"] = percent(L["16c"], data["other_tax_percent"])
        L["17"] = L["15"] + L["16"]

        K = self.care(fd, L["5"], data)
        L["18"] = L["4"] * data["exemption_credit"]
        L["23"] = 0 if L["5"] <= data["care"]["refundable_agi"] else percent((fd["s3"] or {}).get("2", 0), data["care"]["nonrefundable_percent"])
        certified = self.certified(q, L["5"], data)
        L.update({line: x["amount"] for line, x in certified.items()})
        L["34"] = L["18"] + L["23"] + L.get("32", 0)
        L["35"] = max(0, L["17"] - L["34"])
        if deps and not fd["s8812"]["12_yes"] and L["35"] != max(0, L["17"] - L["34"] + L["4c"] * data["exemption_credit"]):
            raise Unsupported(f"Their income is too high for the federal child or dependent credit. Nebraska's form still gives an exemption for each dependent, and its law only for each federal credit they took. {ASK}")
        limit, capped = F["16"] + s2.get("2", 0) + s2.get("8", 0), False
        if L["12"] - L["13"] < data["tax_limit_adjustments"] and limit < L["35"]:
            if L["12"] >= data["tax_limit_adjustments"]:
                raise Unsupported("Nebraska's tax can't be more than the federal tax before credits, unless their adjustments are large. The booklet counts what's added less what's taken out, and the law only what's added. "
                                  f"Here that changes the tax. {ASK}")
            L["35"], capped = limit, True

        L["36"], L["37"] = w2_tax, dollars(sum((held for *_, held in self.payers(ret, people)), D(0)))
        L["40"] = self.estimated(ret) + self.extension(q) + self.last_years_credit(q)
        L["42"] = K.get("11", 0)
        if F["27a"]:
            L["97"], L["98"] = len(fd["eic"]["children"]), F["27a"]
            L["44"] = percent(F["27a"], data["earned_income_percent"])
        parcels = self.parcels(ret, q, data)
        L["45"] = sum(x["tax"] for x in parcels)
        L["46"] = len(self.volunteers(q, people)) * data["volunteer_credit"]
        L["47"] = self.stillborn(q) * data["stillborn_credit"]
        L["53"] = L["55"] = sum(L.get(k, 0) for k in ("36", "37", "40", "42", "44", "45", "46", "47", "48", "49", "50", "51"))
        L["57"] = L["35"]
        local = self.bought_without_tax(q, L, data)
        due = L["57"] + L["58"]
        L["59"], L["60"] = max(0, due - L["55"]), max(0, L["55"] - due)
        L["61"], L["62"] = (dollars(money(q.get(k), f"{KEY}.{k}")) for k in ("apply_to_next_year", "wildlife_donation"))
        L["63"] = L["60"] - L["61"] - L["62"]
        if L["63"] < 0:
            raise InputError(f"{KEY}.apply_to_next_year and {KEY}.wildlife_donation come to more than the refund of ${L['60']:,}.")
        self.say(L, data, notes)
        small = data["smallest_payment"]
        cover = [("Nebraska taxable income", L["14"]), ("Nebraska tax before credits", L["17"]), ("Nebraska tax after nonrefundable credits", L["35"])] + [("Use tax", L["58"])] * bool(L["58"]) + [("Nebraska payments and refundable credits", L["55"])]
        T = {"2a": L["45"], "1": L["45"]}
        return {"refund": L["63"] if L["63"] >= small else 0, "owed": L["59"] if L["59"] >= small else 0, "cover": cover, "L": L, "S": S, "K": K, "T": T, "capped": capped, "boxes": boxes, "detail": detail,
                "sheets": line_sheets(LABELS, {"Form 1040N": L, "Schedule I": S, "Form 2441N": K, "Form PTC": T}, ALWAYS), "parcels": parcels, "certified": certified, "local": local}

    # ------------------------------------------------ Schedule I

    def schedule_i(self, ret, fd, q, data, notes):
        """({line: amount}, {line: [(name, amount)]}) for the lines that also want a list."""
        F, S, detail = fd["f1040"], dict.fromkeys(LABELS["Schedule I"], 0), {}
        bonds = self.other_bonds(ret, "It's the part from Nebraska and its cities, counties and districts, or from a US territory.")
        S["1"] = dollars(sum((money(x["amount"]) for x, *_ in bonds), D(0)))
        S["2"] = dollars(sum((money(x["amount"]) - taxed for x, _, taxed in bonds), D(0)))
        S["3"] = S["13"] = S["1"] - S["2"]
        detail["1"] = [(x["payer"], dollars(money(x["amount"]))) for x, *_ in bonds]
        detail["2"] = [(x["payer"], dollars(money(x["amount"]) - taxed)) for x, _, taxed in bonds if money(x["amount"]) > taxed]
        S["14"] = (fd["s1"] or {}).get("1", 0)
        S["15"] = dollars(sum((money(x.get("us_treasury")) for x in fd["interest"]), D(0)))
        detail["15"] = [(x["payer"], dollars(money(x["us_treasury"]))) for x in fd["interest"] if money(x.get("us_treasury"))]
        detail["16"] = []
        for i, x in enumerate(fd["dividends"], 1):
            whole = money(x.get("ordinary"))
            part = part_of(x, "nebraska_us_government", f"dividends #{i}", whole, "It's the part of the ordinary dividends that came from US government bonds. The fund's yearly tax notice says how much.")
            if dollars(part):
                detail["16"].append((x["payer"], dollars(part), dollars(whole), (part * 100 / whole).quantize(D("0.01"), ROUND_HALF_UP)))
        S["16"] = sum(x[1] for x in detail["16"])
        S["17"] = S["15"] + S["16"]
        self.retirement(ret, F, S, detail)
        self.savings(q, S, data, notes)
        self.other_subtractions(fd, q, S, data, notes)
        S["44"] = S["14"] + sum(S[k] for k in ("17", "18", "20", "21", "22", "25", "28", "29", "30", "31", "32", "36", "37", "38", "40", "41"))
        return S, detail

    def retirement(self, ret, F, S, detail):
        """Lines 18, 31, 32 and 38."""
        railroad = []
        for x, name, taxed in self.taxed_retirement(ret, F):
            kind = x.get("nebraska_kind")
            if kind not in KINDS:
                raise InputError(f"{name}: nebraska_kind is missing. Say what it is: military for retired pay from the uniformed services, civil_service for a CSRS annuity, railroad for railroad retirement, or other.")
            if x.get("nebraska_part") is not None and kind != "other":
                taxed = dollars(part_of(x, "nebraska_part", name, D(taxed), "It's the taxable part that comes from the military or CSRS."))
            if kind == "railroad":
                railroad.append(("Railroad retirement pension", taxed))
            elif kind != "other":
                S["32" if kind == "military" else "38"] += taxed
        if F["6b"]:
            blue = sum((money(x["box5"]) for i, x in enumerate(ret["ssa_1099"], 1) if flag(x, "nebraska_railroad", f"ssa_1099 #{i}")), D(0))
            share = (D(dollars(blue)) / F["6a"]).quantize(D("0.000001"), ROUND_HALF_UP).quantize(D("0.00001"), ROUND_HALF_UP)      # six places, then five, as the booklet says
            tier_1 = min(F["6b"], dollars(share * F["6b"]))
            if tier_1:
                railroad.append(("Railroad retirement, Tier 1", tier_1))
            S["31"] = F["6b"] - tier_1
        S["18"], detail["18"] = sum(x for _, x in railroad), railroad

    def savings(self, q, S, data, notes):
        """Lines 20 and 22. The booklet gives each its own limit, and the law one for both."""
        most = data["savings_limit"]
        school = min(most, self.amount(q, "college_savings", "It's what they put into a Nebraska 529 account they own (NEST, Bloomwell or State Farm)."))
        able = min(most, self.amount(q, "enable_savings", "It's what they put into a Nebraska Enable account."))
        S["20"], S["22"] = school, min(able, most - school)
        if able > S["22"]:
            notes.append(f"Nebraska's booklet gives college savings and Enable savings a ${most:,} limit each. The law reads like one ${most:,} limit for both (section 77-2716(8)(b)), so this return leaves out ${able - S['22']:,} of the Enable savings. "
                         "The Department of Revenue can say if it counts: 800-742-7474.")

    def other_subtractions(self, fd, q, S, data, notes):
        x = q.get("other_subtractions")
        if not isinstance(x, dict):
            raise InputError(f"{KEY}.other_subtractions is missing. It's for a few kinds of income Nebraska doesn't tax: {', '.join(SUBTRACTIONS)}. Use {{}} if none.")
        if set(x) - set(SUBTRACTIONS):
            raise InputError(f"{KEY}.other_subtractions has something it can't use: {', '.join(sorted(set(x) - set(SUBTRACTIONS)))}. It takes {', '.join(SUBTRACTIONS)}.")
        for key in x:
            S[SUBTRACTIONS[key]] = self.amount(x, f"other_subtractions.{key}", "Leave it out if none.")
        S["21"] = min(S["21"], data["savings_limit"])
        if S["36"]:
            age = data["first_responder_age"]
            if not any(data["year"] - p["_born"].year >= age for p in fd["people"].values()):
                raise InputError(f"{KEY}.other_subtractions.first_responder_premiums is for a retired police officer or firefighter who was at least {age} at the end of the year.")
            used = min(S["36"], fd["sa"].get("4", 0)) if fd["itemized"] else 0
            if used:
                S["36"] -= used
                notes.append(f"Nebraska lets retired police officers and firefighters take out health insurance they didn't already deduct. Their federal medical deduction may include it, so Schedule I line 36 leaves out ${used:,}. If those premiums aren't in it, "
                             "they can claim more.")

    # ------------------------------------------------ credits

    def care(self, fd, agi, data):
        """Form 2441N, for the refundable credit. Its back repeats Part III of the federal form, two line numbers later."""
        c = fd["care"]
        if not c or not c["people"] or agi > data["care"]["refundable_agi"] or not c["lines"].get("6"):
            return {}
        f = c["lines"]
        K = {k: f[k] for k in ("3", "4", "5", "6")}
        K.update(care_credit(K["6"], agi, data))
        if f.get("12"):
            K.update({str(int(k) + 2): f[k] for k in ("12", "13", "14", "15", "16", "17", "18", "19", "20", "21", "23", "25", "26", "27", "28", "29", "30", "31")})
        return K

    def certified(self, q, agi, data):
        """{line: {amount, certificate}} for the credits people have to apply for first."""
        x = q.get("certified_credits")
        if not isinstance(x, dict):
            raise InputError(f"{KEY}.certified_credits is missing. It's for credits the state approved after an application: {', '.join(CERTIFIED)}. Use {{}} if none.")
        out = {}
        for key, c in x.items():
            if key not in CERTIFIED or not isinstance(c, dict):
                raise InputError(f"{KEY}.certified_credits has something it can't use: {key}. It takes {', '.join(CERTIFIED)}, each like {{\"amount\": 500, \"certificate\": \"\"}}.")
            out[CERTIFIED[key][0]] = {"amount": self.amount(c, f"certified_credits.{key}.amount", "It's the amount on the approved application."), "certificate": str(c.get("certificate") or "")}
        if out.get("48", {}).get("amount") and agi > data["child_care_credit_agi"]:
            raise InputError(f"{KEY}.certified_credits.child_care can't be claimed with federal income over ${data['child_care_credit_agi']:,}.")
        return {k: c for k, c in out.items() if c["amount"]}

    def parcels(self, ret, q, data):
        """The rows of Form PTC."""
        x, rows = q.get("property_tax_parcels"), []
        if not isinstance(x, list):
            raise InputError(f"{KEY}.property_tax_parcels is missing. It's for community college property tax they paid in {data['year']}. Look up the amount at revenue.nebraska.gov. Use [] if none.")
        for i, p in enumerate(x, 1):
            name, year, county = f"property_tax_parcels[{i}]", p.get("tax_year"), str(p.get("county") or "")
            if isinstance(year, bool) or not isinstance(year, int) or not data["year"] - 6 <= year <= data["year"]:
                raise InputError(f"{KEY}.{name}: tax_year is the year the tax was for, usually {data['year'] - 1}.")
            if not county.isdigit() or not 1 <= int(county) <= 93:
                raise InputError(f"{KEY}.{name}: county is Nebraska's number for the county, from 1 to 93. The state's look-up tool shows it.")
            rows.append({"year": str(year), "county": county, "tax": self.amount(p, f"{name}.community_college_tax", "It's the community college tax from the state's look-up tool.")})
        if len(rows) > 21:
            raise Unsupported("Form PTC has 21 rows, and they have more properties than that. This skill can't add a page yet.")
        return rows

    def volunteers(self, q, people):
        x = q.get("volunteer_responders")
        if not isinstance(x, list) or len(set(x)) != len(x) or set(x) - set(people):
            raise InputError(f"{KEY}.volunteer_responders is a list with {' and '.join(people)} in it, for anyone who was a certified volunteer firefighter, rescue squad member or emergency responder for at least two years. Use [] if none.")
        return x

    def stillborn(self, q):
        n = q.get("stillborn_certificates") or 0
        if isinstance(n, bool) or not isinstance(n, int) or n < 0:
            raise InputError(f"{KEY}.stillborn_certificates is a number of certificates.")
        return n

    def bought_without_tax(self, q, L, data):
        """Lines 91 to 94 and 58. Returns what goes in the two local boxes."""
        x, r, why = q.get("use_tax"), data["use_tax"], f"{KEY}.use_tax is for things bought without sales tax. Use 0 if none, or {{\"purchases\": 1500, \"local_purchases\": 1500, \"local_code\": \"432\"}}."
        L["58"] = 0
        if x == 0 and not isinstance(x, bool):
            return {}
        if not isinstance(x, dict):
            raise InputError(why)
        L["91"] = self.amount(x, "use_tax.purchases", "It's what they bought without Nebraska's sales tax.")
        L["92"] = percent(L["91"], r["percent"])
        L["93"] = self.amount(x, "use_tax.local_purchases", "It's what they bought without their town's sales tax.")
        local = {}
        if L["93"]:
            code = str(x.get("local_code") or "")
            if code not in r["local"]:
                raise InputError(f"{KEY}.use_tax.local_code isn't in the state's list of towns, on page 50 of the booklet. It's three digits. Set local_purchases to 0 if their town has no sales tax.")
            rate = r["local"][code]
            if code in r["two_rates_in_year"]:
                if x.get("local_rate") is None:
                    raise InputError(f"{r['two_rates_in_year'][code]}'s sales tax changed during {data['year']}. Look up the rate for the day they bought it, on page 50 of the booklet, and add {KEY}.use_tax.local_rate, like \"1.5\". If they bought things under both, "
                                     "they have to use Form 3 instead.")
                rate = money(x["local_rate"], f"{KEY}.use_tax.local_rate")
                if rate not in [v for v in r["local"].values() if v is not None]:
                    raise InputError(f"{KEY}.use_tax.local_rate isn't one of Nebraska's local rates.")
            L["94"], local = percent(L["93"], rate), {"local_code": code, "local_rate": f"{D(str(rate)):f}"}
        L["58"] = L["92"] + L.get("94", 0)
        return local

    def say(self, L, data, notes):
        r, small = data["penalty"], data["smallest_payment"]
        paid = L["55"] - L["40"]
        if L["35"] - paid >= r["from"] and L["55"] * 100 < L["35"] * r["paid_percent"]:
            notes.append(f"Nebraska may charge a penalty, because less than {r['paid_percent']}% of the tax was paid during the year. This skill doesn't work it out. Form 2210N does, and it goes with the return if they owe one. People who paid at least last year's tax, or a little more with a high income, usually don't.")
        if 0 < L["59"] < small:
            notes.append(f"They owe Nebraska less than ${small}, and the state says that doesn't need to be paid.")
        if 0 < L["63"] < small:
            notes.append(f"Nebraska doesn't send refunds under ${small}. They can put it toward next year with {KEY}.apply_to_next_year.")

    # ------------------------------------------------ paper

    def forms(self, ret, fd, st, private, folder):
        L, S, K, people, a, q = st["L"], st["S"], st["K"], fd["people"], ret["address"], ret[KEY]
        you, sp = people["taxpayer"], people.get("spouse")
        name = f"{given(you)} {surname(you)}" + (f" and {given(sp)} {surname(sp)}" if sp else "")
        mine, theirs = digits(private.get("taxpayer_ssn")), digits(private.get("spouse_ssn")) if sp else {}
        numbers = {f"ssn{n}": x for n, x in mine.items()}
        both = {**numbers, **{f"sp_ssn{n}": x for n, x in theirs.items()}}
        unit = str(a.get("apt") or "")
        home = {"first": given(you), "last": surname(you), "street": a["street"] + (f" {unit if unit[0] == '#' else 'Apt ' + unit}" if unit else ""), "phone": you.get("phone"),
                **({"sp_first": given(sp), "sp_last": surname(sp)} if sp else {})}
        v = {**home, **both, "city": a["city"], "state": a["state"], "zip": a["zip"], "district": str(q["high_school_district"]), "assets_yes": ret["digital_assets"], "assets_no": not ret["digital_assets"], "foreign_no": True,
             "farmer": bool(q.get("farmer_rancher")), "active_military": bool(q.get("active_military")), fd["status"]: True, "resident": True, "capped": st["capped"], **st["local"]}
        for who, (old, blind) in st["boxes"].items():
            start = "sp_" if who == "spouse" else ""
            v.update({start + "65": old, start + "blind": blind, start + "claimed": bool(people[who]["can_be_claimed_as_dependent"])})
        v.update({k: x for k, x in L.items() if x or k in ALWAYS["Form 1040N"]})
        if L.get("98"):
            v["97"] = L["97"]           # 0 counts as an answer here
        v.update({f"certificate{line}": c["certificate"] for line, c in st["certified"].items()})
        for n, d in enumerate(fd["deps"][:3], 1):
            v[f"dep{n}_ssn"] = ssn(anyone_ssn(f"dependent {n}", private))
        if st["refund"] and private.get("routing"):
            v.update({"routing": private["routing"], "account": private["account"], "type": "    " + ("1" if private["account_type"] == "checking" else "2")})        # a box ruled for ten characters that takes one
        pages = self.fill(folder, st, "1040n", v)
        self.dependents(self.blank(folder, st, "1040n"), pages, fd["deps"][:3])
        out = [("Form 1040N", pages)]
        lists = self.lists(fd, st, private)
        if S["1"] or S["44"]:
            v = {"name": name, **numbers, **{k: x for k, x in S.items() if x}}
            for line, words in (("1", "State and local bonds"), ("2", "Nebraska or US territory bonds"), ("15", "US Treasury interest"), ("18", "Railroad retirement")):
                rows = st["detail"][line]
                if S[line]:
                    v.update({f"{line}a": words if line == "15" or len(rows) == 1 else "See attached list", f"{line}b": S[line]})
            if len(st["detail"]["16"]) == 1:
                fund, part, whole, share = st["detail"]["16"][0]
                v.update({"16a": fund, "16b": whole, "16c": f"{share.normalize():f}", "16d": part})
            elif S["16"]:
                v.update({"16a": "See attached list", "16d": S["16"]})
            if S["22"]:
                v["22b"] = S["22"]
            out.append(("Schedule I", self.fill(folder, st, "schedules", v)[:1]))
        if lists:
            story = [pdfkit.para("Lists for Form 1040N", pdfkit.H1), pdfkit.para(f"Tax year {ret['tax_year']}. {pdfkit.escape(name)}. Social Security number {ssn(private.get('taxpayer_ssn')) or '____-___-_____'}")]
            for title, rows in lists:
                story += [pdfkit.para(title, pdfkit.H2)] + ([pdfkit.para(pdfkit.escape(x)) for x in rows] if isinstance(rows[0], str) else [pdfkit.money_table([(pdfkit.escape(k), x) for k, x in rows])])
            out.append(("Lists for Form 1040N", pdfkit.make_pdf(story, "Attached to Nebraska Form 1040N")))
        if K:
            v = {"name": name, **numbers, **{k: x for k, x in K.items() if x}, "7": Written(K["7"], pdfkit.amount(K["7"])),
                 "8": Written(K["8"], str(K["8"])), "9": Written(K["9"], "1     00" if K["9"] == 100 else str(K["9"]))}
            if "14" in K:
                v.update({"back_name": name, "24": 0, **{f"back_{k}": x for k, x in numbers.items()}})
            for n, p in enumerate(fd["care"]["providers"], 1):
                street, _, town = p["address"].partition(",")
                v.update({f"p{n}_name": p["name"], f"p{n}_street": street.strip(), f"p{n}_city": town.strip(), f"p{n}_id": provider_id(p, n - 1, private), f"p{n}_paid": p["paid"]})
            for n, p in enumerate(fd["care"]["people"], 1):
                v.update({f"q{n}_first": p["first"], f"q{n}_last": p["last"], f"q{n}_cost": p["expenses"], **{f"q{n}_ssn{i}": x for i, x in digits(anyone_ssn(p["who"], private)).items()}})
            out.append(("Form 2441N", pdfkit.fill(self.blank(folder, st, "2441n"), self.MAPS["2441n"], v, False, before_cents)[:2 if "14" in K else 1]))
        if L["45"]:
            v = {"name": name, "ssn": ssn(private.get("taxpayer_ssn")), "1040n": True, "1": L["45"], "2a": L["45"]}
            for n, p in enumerate(st["parcels"], 1):
                v.update({f"{k}{n}": p[k] for k in PARCEL})
            out.append(("Form PTC", self.fill(folder, st, "ptc", v)[:1]))
        out.append((FEDERAL_COPY, None))
        if st["owed"]:
            out.append(("Form 1040N-V", self.fill(folder, st, "1040n-v", {**home, **both, "city": f"{a['city']}, {a['state']} {a['zip']}", "amount": st["owed"]})))
        return out

    def dependents(self, blank, pages, deps):
        """The form's boxes for a dependent's first and last names have the same name, so these go on by place."""
        for page, old in zip(pages, PdfReader(str(blank)).pages):
            spots = {n: sorted(rect for name, rect, *_ in pdfkit.widgets(old) if name == self.MAPS["1040n"][f"dep{n}"]) for n in range(1, len(deps) + 1)}
            if not any(spots.values()):
                continue
            buf = BytesIO()
            c = canvas.Canvas(buf, pagesize=(float(page.mediabox.width), float(page.mediabox.height)))
            for n, d in enumerate(deps, 1):
                for rect, text in zip(spots[n], (given(d), surname(d))):
                    pdfkit.draw_text(c, rect, text, None, 0, False)
            c.showPage()
            c.save()
            page.merge_page(PdfReader(BytesIO(buf.getvalue())).pages[0])
            return
        if deps:
            raise RuntimeError("Form 1040N: no place for the dependents")

    def lists(self, fd, st, private):
        """What doesn't fit on the forms: [(title, rows)]."""
        out = []
        if len(fd["deps"]) > 3:
            out.append(("Line 4c, more dependents: first name, last name, Social Security number",
                        [f"{given(d)}, {surname(d)}, {ssn(anyone_ssn(f'dependent {n}', private)) or '____-___-_____'}" for n, d in enumerate(fd["deps"][3:], 4)]))
        titles = {"1": "Schedule I, line 1: tax-exempt interest", "2": "Schedule I, line 2: the part from Nebraska or US territory bonds", "18": "Schedule I, line 18: railroad benefits"}
        out += [(title, st["detail"][line]) for line, title in titles.items() if len(st["detail"][line]) > 1]
        if len(st["detail"]["16"]) > 1:
            out.append(("Schedule I, line 16: dividends from US government bonds", [(f"{fund}: {share.normalize():f}% of ${whole:,}", part) for fund, part, whole, share in st["detail"]["16"]]))
        return out

    def filing(self, ret, fd, st, private):
        L, S, year, attach, write = st["L"], st["S"], ret["tax_year"], [], []
        kinds = {x.get("nebraska_kind") for x, *_ in self.taxed_retirement(ret, fd["f1040"])}
        slips = [name for name, on in (("every W-2 that shows Nebraska tax", L["36"]), ("every 1099 that shows Nebraska tax", L["37"]), ("every form from the Railroad Retirement Board", S["18"]),
                                       ("the CSA-1099-R, and the Notice of Annuity Adjustment if only part of it is from CSRS", "civil_service" in kinds),
                                       ("the government's papers that show how much is military, if the 1099-R came from the Office of Personnel Management", "military" in kinds),
                                       ("each stillbirth certificate", L["47"])) if on] + [words for line, words in PROOF.items() if S[line]]
        if slips:
            attach.append(("Attach copies of these:", "; ".join(slips) + "."))
        if L["45"]:
            write.append(("Write in each parcel ID", "on Form PTC. It's on the property tax statement. Lancaster County's have dashes."))
        if S["22"]:
            write.append(("Write in the Enable account number", "on Schedule I, line 22a."))
        for line, form in CERTIFIED.values():
            if line in st["certified"] and not st["certified"][line]["certificate"]:
                write.append((f"Write in the certificate number from {form}", f"on Form 1040N, line {line}."))
        if st["K"] and not all(provider_id(p, i, private) for i, p in enumerate(fd["care"]["providers"])):
            write.append(("Write in each care provider's tax number", "on Form 2441N, line 1, column C."))
        places = ["at the top of Form 1040N"] + (["on line 4c for each dependent"] if fd["deps"] else []) + \
                 ([f"at the top of {' and '.join(x for x, on in (('Schedule I', S['1'] or S['44']), ('Form 2441N', st['K']), ('Form PTC', L['45'])) if on)}"] if S["1"] or S["44"] or st["K"] or L["45"] else []) + \
                 (["on Form 2441N, line 2, for each person cared for"] if st["K"] else []) + (["on the list of dependents"] if len(fd["deps"]) > 3 else []) + (["on the payment voucher"] if st["owed"] else [])
        mail = st["data"]["mail"]
        return {"sign": "Form 1040N, page 3", "ssn_where": f"They go {', '.join(places)}.", "bank_where": "on Form 1040N, line 64" if st["refund"] else "", "write": write, "attach": attach,
                "stack": "Nebraska wants a copy of the whole federal return behind its own forms." + (" The voucher doesn't go in this envelope." if st["owed"] else ""),
                "pay": "Pay online at revenue.nebraska.gov, and leave out Form 1040N-V. Or make a check out to \"Nebraska Department of Revenue\". Mail it with Form 1040N-V, in its own envelope, to " + ", ".join(mail["payment"]) + ".",
                "address": mail["refund" if L["63"] else "no_refund"],
                "online": f"Most people can file this return online for free with NebFile, at revenue.nebraska.gov. Nebraska says it usually sends refunds from paper returns by July 15, {year + 1}, if they're filed by April 15."}
