"""Rhode Island, full-year residents: Form RI-1040 with its schedules W, E, M and U, the property tax relief claim, the health coverage form and the RI-1040V voucher.

It starts from federal adjusted gross income, so the federal deductions for tips, overtime, car loans and seniors don't lower Rhode Island tax.
There are no itemized deductions. Every amount box on the forms has a second small box for cents."""
import re
from datetime import date
from decimal import Decimal as D, ROUND_HALF_UP

from pypdf import PdfReader

from common import InputError, Unsupported, by_status, dollars, flag, money
from names import anyone_ssn, full_name
from states.base import State, line_sheets, percent, under

KEY = "rhode_island"
FORM, W_FORM, E_FORM, M_FORM, U_FORM = "Form RI-1040", "RI Schedule W", "RI Schedule E", "RI Schedule M", "RI Schedule U"
HOME, HEALTH, PENALTY, VOUCHER = "Form RI-1040H", "Form IND-HEALTH", "Shared Responsibility Worksheet", "Form RI-1040V"
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
CODES = ("A", "B", "C", "D", "E", "F", "G1", "H1", "H2", "N", "X", "RI", "")
KINDS = ("military", "railroad", "other")
GIFTS = {"drug_program": "30", "olympic": "31", "organ_transplant": "32", "arts": "33", "wildlife": "34", "childhood_disease": "35", "military_family": "36", "behavioral_health": "37"}
OTHERS = {"wages": "14", "interest_and_dividends": "15", "business": "18", "property_sales": "19", "pensions": "20", "unemployment": "23", "benefits": "24", "other": "25"}
STATUS = {"single": "S", "mfj": "J", "hoh": "H", "qss": "W"}
LETTERS = {"DIV": "D", "G": "G", "INT": "I", "R": "R"}

LABELS = {
    FORM: {
        "1": "Federal adjusted gross income", "2": "Net modifications, from Schedule M", "3": "Modified federal adjusted gross income", "4": "Standard deduction", "5": "Line 3 minus line 4", "6_count": "How many exemptions, from Schedule E",
        "6": "Exemption amount", "7": "Taxable income", "8": "Rhode Island income tax", "9a": "Child and dependent care credit, from Schedule I", "9d": "Total credits", "10a": "Tax after credits", "11": "Checkoff contributions", "12a": "Use tax, from Schedule U",
        "12b": "Individual mandate penalty", "13a": "Total tax and contributions", "13b": "Total tax and contributions, from line 13a", "14a": "Rhode Island tax withheld, from Schedule W", "14b": "Estimated tax paid, with last year's credit", "14c": "Property tax relief credit, from Form RI-1040H",
        "14d": "Earned income credit", "14f": "Other payments", "14g": "Total payments and credits", "14i": "Net payments", "15a": "Amount due", "15c": "Total amount due", "16": "Amount overpaid", "17": "Refund",
        "19": "Schedule I: Rhode Island income tax", "20": "Schedule I: federal credit for child and dependent care", "21": "Schedule I: tentative credit", "22": "Schedule I: maximum credit",
        "30": "Drug program account", "31": "Olympic contribution", "32": "Organ Transplant Fund", "33": "Council on the Arts", "34": "Nongame Wildlife Fund", "35": "Childhood Disease Victims' Fund", "36": "Military Family Relief Fund", "37": "Behavioral health fund", "38": "Total contributions",
        "39": "Federal earned income credit", "41": "Rhode Island earned income credit"},
    W_FORM: {"16": "Total Rhode Island income tax withheld", "17": "How many W-2s and 1099s show it"},
    E_FORM: {"3": "Boxes checked on lines 1a and 1b", "4a": "Children who lived with you", "4b": "Children who didn't live with you because of divorce or separation", "4c": "Other dependents", "5": "Total exemptions"},
    M_FORM: {
        "1a": "Income from US government obligations", "1d": "Railroad Retirement benefits", "1g": "Tuition Saving Program contributions", "1q": "Insurance for dependents and domestic partners", "1r": "Organ transplantation costs", "1s": "Taxable Social Security", "1t": "Taxable retirement income",
        "1v": "Military service pensions", "1y": "Total modifications decreasing income", "2a": "Other states' bond interest", "2m": "Total modifications increasing income", "Net 1": "Net modifications, line 1: total decreasing", "Net 2": "Net modifications, line 2: total increasing", "Net 3": "Net modifications, line 3"},
    U_FORM: {"1": "Price of purchases subject to use tax", "2": "Use tax due", "3": "Sales tax paid in other states", "4": "Net use tax due", "5": "Federal adjusted gross income", "6": "Use tax from the lookup table",
             "7a": "Purchase #1, tax due", "7b": "Purchase #2, tax due", "7c": "Purchase #3, tax due", "7d": "Purchase #4, tax due", "7e": "Net use tax on the big purchases", "8": "Use tax due"},
    HOME: {
        "1a": "Public assistance", "1b": "Household income", "1f": "People in the household", "1g": "Dependents under 18", "2": "Property tax", "3": "Percentage, homeowners", "4": "Line 1b times line 3", "5": "Tentative credit, homeowners", "6": "Property tax relief, homeowners", "7": "Rent paid",
        "8": "Part of the rent that counts as property tax", "9": "Percentage, renters", "10": "Line 1b times line 9", "11": "Tentative credit, renters", "12": "Property tax relief, renters", "13": "Property tax relief",
        "14": "Wages", "15": "Interest and dividends", "16": "Refunds of state and local income tax", "18": "Business income or loss", "19": "Sale of property", "20": "IRA distributions, pensions and annuities", "23": "Unemployment", "24": "Social Security and Railroad Retirement", "25": "Other income",
        "26": "Total income", "27": "Federal deductions from income", "28": "Adjusted income", "29": "Cash public assistance", "30": "Other income that isn't taxed", "31": "Losses added back", "32": "Total household income", "33": "Bank account withdrawals"},
    HEALTH: {**{f"Person {i}": f"Months without coverage or an exemption, person {i}" for i in range(1, 7)}, "6a": "Total months without coverage, adults", "6b": "Total months without coverage, children"},
    PENALTY: {"1a": "Months without coverage, adults", "1b": "Line 1a times the adult rate", "1c": "Months without coverage, children", "1d": "Line 1c times the child rate", "2": "Lines 1b and 1d", "3": "Flat dollar amount", "4": "Modified adjusted gross income", "5": "Federal standard deduction",
              "6": "Line 4 minus line 5", "7": "Income percentage amount", "8": "People in the household", "9": "Line 8 times 12", "10": "Months subject to the penalty", "11": "Line 10 divided by line 9", "12": "Line 11 times line 7", "13": "The greater of line 3 or line 12",
              "14a": "Months subject to the penalty", "14b": "Line 14a times the monthly plan cost", "14c": "Yearly plan cost for the household", "14d": "The smaller of line 14b or line 14c", "15": "Individual mandate penalty"},
    VOUCHER: {"Amount": "Amount enclosed"},
}
ALWAYS = {FORM: ("1", "2", "3", "4", "5", "6", "7", "8", "10a", "12a", "13a", "13b", "14g", "14i"), M_FORM: ("Net 3",), HOME: ("1a", "1b", "26", "28", "32"), HEALTH: ("6a", "6b"), PENALTY: tuple("1a 1b 1c 1d 2 3 4 5 6 7 8 9 10 11 12 13 14a 14b 14c 14d 15".split()), E_FORM: ("5",)}


def on(page, cents=(), **names):
    """{our name: the box's whole name}. The names in cents are amounts, and get a second box for "00"."""
    out = {k.strip("_"): f"topmostSubform[0].Page{page}[0].{v}" + ("" if "[" in v else "[0]") for k, v in names.items()}
    out.update({f"{k} cents": out[k].rsplit("[", 1)[0] + "-00[" + out[k].rsplit("[", 1)[1] for k in cents})
    return out


def amounts(page, **names):
    return on(page, [k.strip("_") for k in names], **names)


def heads(*pages):
    return {k: [f"topmostSubform[0].Page{p}[0].{v}[0]" for p in pages] for k, v in (("last", "PrimLastName"), ("first", "PrimFirstName"), ("ssn", "PrimTaxpayerSSN"))}


MAPS = {
    FORM: {
        **heads(1, 2, 3, 4, 5),
        **on(1, mi="PrimMidInitial", suffix="Suffix[0]", sp_ssn="SecTaxpayerSSN", sp_first="SecFirstName", sp_mi="SecMidInitial", sp_last="SecLastName", sp_suffix="Suffix[1]", street="AddressLine1", city="City", state="State", zip="ZipCode", town="CityTownLegalResidence",
             electoral="ElectoralContribution[0]/X", S="StateFilingStatus_S[0]/X", J="StateFilingStatus_J[0]/X", H="StateFilingStatus_H[0]/X", W="StateFilingStatus_W[0]/X", _6_count="NumFedExemptions", covered="IndMandate[0]/X"),
        **amounts(1, _1="AGI", _2="NetMods", _3="ModifiedFedAGI", _4="RIStandardDeduction", _5="FedAGIAfterDed", _6="RIExemptionAmount", _7="RITaxableIncome", _8="RIIncomeTax", _9a="RIFederalCredit", _9d="TotalRICredits", _10a="RIIncomeTaxAfterCredit", _11="RIContributions",
                  _12a="UseSalesTaxDue", _12b="MandatePenalty", _13a="TotalRITax"),
        **on(2, phone="PhoneNumberP", _13b="TotalRITax"), "13b cents": "topmostSubform[0].Page2[0].RIIncomeTax-00[0]",
        **amounts(2, _14a="RIWithholding", _14b="EstimatedTaxPayments", _14c="PropertyTaxReliefCredit", _14d="RIEarnedIncomeCredit", _14f="OtherPayments", _14g="TotalPaymentsAndCredits", _14i="NetPayments", _15a="AmountDue", _15c="TotalAmountDue", _16="AmountOverpaid", _17="AmountToBeRefunded"),
        **amounts(3, _19="RIIncomeTax", _20="CreditChildDep", _21="TentativeAllowFedCredits", _22="MaxCredit", _30="DrugPrgCont", _31="OlympicCont", _32="OrganTranCont", _33="CouncilArtCont", _34="RIWildlifeCont", _35="DiseaseVictimsCont", _36="RIMilFamCont", _37="BehavioralHealth",
                  _38="RICheckoffAmt", _39="FedEarnedIncCrdts", _41="RIEIC"),
        **{f"w{i}_{k}": f"topmostSubform[0].Page4[0].{v}" for i in range(1, 16) for k, v in {"spouse": f"Spouse{i}[0]", "code": f"Code{i}[0]", "payer": f"EmpPayerName-{i}[0]", "tax": f"RIIncWthld-{i}[0]", "tax_cents": f"RIIncWthld-{i}[1]"}.items()},
        **on(4, held="TotalRIIncWthld-1[0]", held_cents="TotalRIIncWthld-1[1]", held_count="NumW21099"),
        **on(5, you="CheckBox_Yourself[0]/1", spouse="CheckBox_Spouse[0]/1", e3="SummaryLine3", e4a="SummaryLine4a", e4b="SummaryLine4b", e4c="SummaryLine4c", e5="SummaryLine5"),
        **{f"d{i}_{k}": f"topmostSubform[0].Page5[0].{v}-{i}[0]" for i in range(1, 5) for k, v in {"name": "Name", "ssn": "SSN", "dob": "DOB", "relation": "Relationship"}.items()},
    },
    M_FORM: {
        **heads(1, 2),
        **on(1, dob="PrimaryDOB[0]", sp_dob="SpouseDOB[0]", pension_dob="PrimaryDOB[1]", pension_sp_dob="SpouseDOB[1]"),
        **amounts(1, _1a="ObligationsUSGov", _1d="RailroadRetirement", _1g="TuitionSavingProgram", _1q="InsuranceBenefits", _1r="OrganTransplantion", _1s="TaxableSS", _1t="TaxableRetirementIncome", _1v="MilitaryPensions", _1y="NetDecreasing"),
        **{k.replace("Net_", "Net "): v for k, v in amounts(2, _2a="ObligationsotherState", _2m="NetIncreasing", Net_1="DecreasingMod", Net_2="IncreasingMod", Net_3="NetModFedAGI").items()},
    },
    U_FORM: {
        **heads(1),
        **amounts(1, _1="TotalPurchasePrice", _2="TaxDue", _3="TaxPaid", _4="NetTaxDue", _5="FedAGI", _6="UseTaxDue", _7a="Purchase1Due", _7b="Purchase2Due", _7c="Purchase3Due", _7d="Purchase4Due", _7e="NetPurchases", _8="TotalUseTax"),
        **{f"{row}_{k}": f"topmostSubform[0].Page1[0].{column}7{row}[0]" for row in "abcd" for k, column in (("item", "A"), ("price", "B"), ("tax", "C"), ("paid", "D"))},
        **{f"{row}_{k} cents": f"topmostSubform[0].Page1[0].{column}7{row}-00[0]" for row in "abcd" for k, column in (("price", "B"), ("tax", "C"), ("paid", "D"))},
    },
    HOME: {
        **heads(1, 2),
        **on(1, mi="PrimMidInitial", suffix="PrimSuffix", sp_first="SecFirstName", sp_mi="SecMidInitial", sp_last="SecLastName", sp_suffix="SecSuffix", sp_ssn="SecTaxpayerSSN", street="AddressLine1[0]", apt="AddressLine2", phone="DayTimePhoneNumber", city="City", state="State", zip="ZipCode",
             town="CityTownLegalResidence", email="AddressLine1[1]", A="Domociled-Y[0]/X", B="PropertyTax-Y[0]/X", C="CurrentTaxes-Y[0]/X", D="Age65-Y[0]/X", E="income30000-Y[0]/X", dob="PrimaryDOB", sp_dob="SpouseDOB", disabled="Disabled-Y[0]/X", not_disabled="Disabled-N[0]/X",
             _1f="PersonsInHousehold", _1g="Dependents", _3="IncomePct[0]", _9="IncomePct[1]", landlord="LandlordName", landlord_address="LandlordAddress", landlord_phone="LandlordPhone"),
        **amounts(1, _1a="PublicAssistance", _1b="TotalHouseholdIncome", _2="PropertyTaxes", _4="HomeownerCalc", _5="TentativeCredit", _6="HomeownerCredit", _7="Rent", _8="RenterCalc", _10="RenterCalcB", _11="RentTentativeCredit", _12="RenterCredit", _13="PropTaxReliefCredit"),
        **amounts(2, _14="Wages", _15="Interest", _16="TaxableRefunds", _18="BusinessIncome", _19="SaleProperty", _20="IRAPensions", _23="Unemployment", _24="SocialSecurity", _25="OtherIncome", _26="TotalIncome", _27="Deductions", _28="AdjustedIncome", _29="PublicAssistance",
                  _30="OtherNontaxableIncome", _31="Addback", _32="TotalHouseholdIncome[0]", _33="TotalHouseholdIncome[1]"),
        **on(2, sign_phone="TPPhone"),
    },
    HEALTH: {
        **on(1, name="Name", ssn="SSN", _6a="TotalAdult", _6b="TotalChild"),
        **{f"p{i}_{k}": f"topmostSubform[0].Page1[0].{v}" for i in range(1, 6) for k, v in {"name": f"Name{i}[0]", "ssn": f"SSN{i}[0]", "child": f"Checkbox{i}[0]/X", "months": f"TotalExempt{i}[0]", **{m: f"{m}{i}[0]" for m in MONTHS}}.items()},
        "p3_Jan": "topmostSubform[0].Page1[0].Jan[0]",
    },
    PENALTY: {},        # the state's worksheet has no boxes, so the packet has it blank, and the mailing page says what to write
    VOUCHER: on(1, first="PrimFirstName", last="PrimLastName", sp_first="SecFirstName", sp_last="SecLastName", street="AddressLine1", city="City", state="State", zip="ZipCode", ssn="PrimTaxpayerSSN", sp_ssn="SecTaxpayerSSN", Amount="AmountEnclosed"),
}


def cut(modified, data):
    """The part of the standard deduction and the exemptions that's left at higher incomes, in percent."""
    r = data["phase_out"]
    over = modified - r["over"]
    if over <= 0:
        return 100
    if over > r["none_over"]:
        return 0
    return r["percents"][-(-over // r["step"]) - 1]


def income_tax(taxable, data):
    """The printed table taxes the middle of each row, apart from the first one, which has no tax. From $100,000 there's a worksheet."""
    t = data["tax"]["table"]
    x = D(taxable)
    if taxable < t["below"]:
        if taxable < t["row"]:
            return 0
        x = D(taxable // t["row"] * t["row"]) + D(t["row"]) / 2
    rate, less = next((rate, less) for top, rate, less in data["tax"]["brackets"] if top is None or x <= top)
    return dollars(x * D(str(rate)) / 100 - D(str(less)))


def ratio(a, b):
    return (D(a) / D(b)).quantize(D("0.0001"), ROUND_HALF_UP)


class RhodeIsland(State):
    CODE, NAME, KEY, AGENCY = "RI", "Rhode Island", KEY, "Rhode Island Division of Taxation"
    MAPS = MAPS
    FULL_NAMES = True
    WRITE = staticmethod("{:,}".format)         # Schedule M asks for a negative amount, and has no parentheses
    WANTS_EMPLOYER_IDS = False                  # it wants the state's number from box 15
    OPTIONAL = ("extension_payment", "contributions", "electoral_fund")

    # ------------------------------------------------ Schedule M

    def retirement(self, ret, fd, data, notes):
        """Lines 1d, 1s, 1t and 1v. Age and income limits are for Social Security and ordinary pensions, not for railroad or military ones."""
        F, r, M = fd["f1040"], data["retirement"], {}
        limit, agi = by_status(r["income_below"], fd["status"]), F["11a"]
        old = {who for who, p in fd["people"].items() if p["_born"] <= date.fromisoformat(r["born_by"])}
        railroad, military, pension = 0, 0, dict.fromkeys(fd["people"], 0)
        for x, name, taxed in self.taxed_retirement(ret, F):
            if x["kind"] == "ira":
                continue
            kind = x.get("rhode_island_kind")
            if kind not in KINDS:
                raise InputError(f"{name}: rhode_island_kind must be military, railroad or other. Military is a pension for service in the armed forces, or a survivor's. Railroad is from the Railroad Retirement Board.")
            if kind == "railroad":
                railroad += taxed
            elif kind == "military":
                military += taxed
            else:
                pension[x["owner"]] += taxed
        benefits = 0
        if F["6b"]:
            got, board = dict.fromkeys(fd["people"], D(0)), D(0)
            for i, x in enumerate(ret["ssa_1099"], 1):
                if flag(x, "rhode_island_railroad", f"ssa_1099 #{i}"):
                    board += money(x["box5"])
                else:
                    got[x["owner"]] += money(x["box5"])
            everyone = sum(got.values())
            from_board = dollars(F["6b"] * board / (everyone + board))
            railroad += from_board
            if old and agi < limit and everyone:
                share = D(1) if old == set(fd["people"]) else ratio(sum(got[who] for who in old), everyone)
                benefits = dollars((F["6b"] - from_board) * share)
        M["1d"], M["1v"], M["1s"] = railroad, military, benefits
        M["1t"] = sum(min(pension[who], r["pension_limit"]) for who in old) if agi < limit else 0
        if agi == limit and any(pension[who] for who in old):
            notes.append(f"Rhode Island: their federal income is exactly ${limit:,}. The booklet allows the pension modification at that amount, but the law (44-30-12(c)(9)) says it has to be less, so this return leaves it out.")
        return M

    def schedule_m(self, ret, fd, q, data, notes):
        M, agi = dict.fromkeys(LABELS[M_FORM], 0), fd["f1040"]["11a"]
        M["1a"] = self.government_interest(fd, q)
        M.update(self.retirement(ret, fd, data, notes))
        saved = self.amount(q, "college_savings", "It's what they put in a Rhode Island 529 plan (CollegeBound) that they own, with anything from earlier years that was over the limit and never subtracted.")
        M["1g"] = min(saved, by_status(data["college_savings_limit"], fd["status"]), max(0, agi))
        M["1q"] = self.amount(q, "partner_insurance", "It's the value of health insurance for a domestic partner or a dependent that an employer added to their pay in box 1 of the W-2.")
        if M["1q"] > fd["f1040"]["1a"]:
            raise InputError(f"{KEY}.partner_insurance is more than all the wages.")
        M["1r"] = sum(self.by_person(q, "organ_donor_costs", fd["people"], "It's travel, lodging and lost wages that nobody paid back, for someone who gave an organ or bone marrow. It counts once in a lifetime.", data["organ_donor_limit"]).values())
        M["2a"] = dollars(sum((x for *_, x in self.other_bonds(ret, "It's the part from Rhode Island and its cities and towns, or from Puerto Rico, Guam or the US Virgin Islands.")), D(0)))
        less = sum(M[k] for k in ("1a", "1d", "1g", "1q", "1r", "1s", "1t", "1v"))
        M["1y"] = M["Net 1"] = -less
        M["2m"] = M["Net 2"] = M["2a"]
        M["Net 3"] = M["2a"] - less
        return M

    # ------------------------------------------------ Schedule U

    def purchases(self, q, agi, data):
        r, x, U = data["use_tax"], q.get("use_tax"), {}
        if x is None or isinstance(x, (str, bool)) or x == {} or not isinstance(x, dict) and x != 0:
            raise InputError(f"{KEY}.use_tax is missing. It's tax on things bought without sales tax. Enter 0 if none, {{\"purchases\": 800, \"tax_paid\": 0}} if they know the total, or {{\"table\": true, \"big_purchases\": []}} to use the state's table.")
        if x == 0:
            return {}, []
        if not x.get("table"):
            U["1"], U["3"] = self.amount(x, "use_tax.purchases", "It's the total price."), self.amount(x, "use_tax.tax_paid", "It's sales tax they paid to other states on the same things.")
            U["2"] = percent(U["1"], r["percent"])
            U["4"] = max(0, U["2"] - U["3"])
            return U, []
        big, rows = x.get("big_purchases"), []
        if not isinstance(big, list) or not all(isinstance(b, dict) for b in big):
            raise InputError(f"{KEY}.use_tax.big_purchases must be a list of each thing that cost ${r['big_purchase']:,} or more, like [{{\"item\": \"Sofa\", \"price\": 1500, \"tax_paid\": 0}}], or [] if none.")
        if len(big) > r["big_purchase_rows"]:
            raise Unsupported(f"Schedule U has room for {r['big_purchase_rows']} big purchases. Use the total of everything they bought instead of the table.")
        U["5"], U["6"], U["7e"] = agi, under(r["table"], agi, percent(max(0, agi), r["percent_above"])), 0
        for row, (letter, b) in enumerate(zip("abcd", big), 1):
            price, paid = self.amount(b, "use_tax.big_purchases.price", "It's what the thing cost."), self.amount(b, "use_tax.big_purchases.tax_paid", "It's sales tax they paid to another state on it.")
            if not b.get("item") or price < r["big_purchase"]:
                raise InputError(f"{KEY}.use_tax.big_purchases #{row} needs item, and a price of ${r['big_purchase']:,} or more. The table covers anything smaller.")
            due = percent(price, r["percent"])
            U[f"7{letter}"] = max(0, due - paid)
            U["7e"] += U[f"7{letter}"]
            rows.append((letter, str(b["item"]), price, due, paid))
        U["8"] = U["6"] + U["7e"]
        return U, rows

    # ------------------------------------------------ Form RI-1040H

    def relief(self, ret, fd, q, data, notes):
        """The property tax relief claim, or {}. Only asked about when their own income is low enough, and they're old enough or get Social Security, which can be for a disability."""
        r, F, s1, people = data["property_tax_relief"], fd["f1040"], fd["s1"] or {}, fd["people"]
        H = {"14": F["1z"], "15": F["2a"] + F["2b"] + F["3b"], "16": s1.get("1", 0), "18": s1.get("3", 0), "19": F["7a"], "20": F.get("4a", F["4b"]) + F.get("5a", F["5b"]), "23": s1.get("7", 0), "24": F["6a"], "25": s1.get("9", 0)}
        own = sum(H.values()) - F["10"] - sum(min(0, H[k]) for k in ("18", "19", "25"))
        old = any(p["_born"] <= date.fromisoformat(r["born_by"]) for p in people.values())
        where, x = f"{KEY}.property_tax_relief", q.get("property_tax_relief")
        if isinstance(x, dict) and x.get("disability_benefits") and not ret["ssa_1099"]:
            raise InputError(f"{where} says they got Social Security disability, but there's no ssa_1099. Add it, because it counts as household income.")
        if own > r["income"] or not (old or ret["ssa_1099"]):
            return {}
        if x is False:
            return {}
        if not isinstance(x, dict):
            raise InputError(f"{where} is missing. The state pays back up to ${r['most']} of property tax or rent to people who are 65 or older, or get Social Security disability, with household income up to ${r['income']:,}. Fill it in as references/states/ri.md shows, or enter false if they don't want to claim it.")
        disabled = flag(x, "disability_benefits", where)
        tests = [(old or disabled, "nobody is old enough or gets Social Security disability"), (flag(x, "home_is_taxed", where), "their home isn't subject to property tax"), (flag(x, "payments_are_current", where), "property tax or rent is overdue"),
                 (flag(x, "arrives_by_deadline", where), f"the claim has to reach the state by {r['deadline']}, even with an extension")]
        if any(p["can_be_claimed_as_dependent"] for p in people.values()):
            tests.append((not flag(x, "claimed_by_someone", where), "someone claims them as a dependent"))
        why = next((text for ok, text in tests if not ok), None)
        if why:
            notes.append(f"Rhode Island: no property tax relief credit, because {why}.")
            return {}
        count, young = x.get("people"), x.get("children")
        for name, n, least in (("people", count, len(people)), ("children", young, 0)):
            if isinstance(n, bool) or not isinstance(n, int) or n < least:
                raise InputError(f"{where}.{name} must be a number, {least} or more. It's how many {'people live in the home' if name == 'people' else 'of them are dependents under 18'}.")
        if young > count - len(people):
            raise InputError(f"{where}.children can't be more than the other people in the home.")
        others = x.get("others_income")
        if not isinstance(others, dict) or set(others) - set(OTHERS):
            raise InputError(f"{where}.others_income is the year's income of everyone else in the home, by kind ({', '.join(OTHERS)}), or {{}} if none.")
        for kind, n in others.items():
            H[OTHERS[kind]] += dollars(money(n, f"{where}.others_income.{kind}"))
        H["26"], H["27"] = sum(H.values()), F["10"]
        H["28"] = H["26"] - H["27"]
        H["29"] = H["1a"] = self.amount(x, "property_tax_relief.cash_assistance", "It's cash welfare, like RI Works, for anyone in the home.")
        H["30"] = self.amount(x, "property_tax_relief.untaxed_income", "It's child support, workers' compensation, VA disability pay, money gifts and other income that isn't taxed, for everyone in the home.")
        H["31"] = -sum(min(0, H[k]) for k in ("18", "19", "25"))
        H["32"] = H["1b"] = H["28"] + H["29"] + H["30"] + H["31"]
        H["33"] = self.amount(x, "property_tax_relief.bank_withdrawals", "It's what they took out of savings for rent, property tax or living costs. It isn't counted as income.")
        H["1f"], H["1g"] = count, young
        if H["32"] > r["income"]:
            notes.append(f"Rhode Island: no property tax relief credit, because household income is ${H['32']:,} and the limit is ${r['income']:,}.")
            return {}
        if ("rent" in x) == ("property_tax" in x):
            raise InputError(f"{where} needs rent or property_tax, and not both. If they rented and owned in the same year, use the one that gives more.")
        rate = next(one if count == 1 else more for top, one, more in r["percents"] if top is None or H["32"] < top)
        base = percent(max(0, H["32"]), rate)
        if "rent" in x:
            H["7"] = self.amount(x, "property_tax_relief.rent", "It's rent for the home alone, without heat, power or furniture, or any part paid with cash welfare.")
            H["8"], H["9"], H["10"] = percent(H["7"], r["rent_percent"]), rate, base
            H["11"] = max(0, H["8"] - base)
            H["12"] = H["13"] = min(H["11"], r["most"])
            lord = x.get("landlord")
            if not isinstance(lord, dict) or not all(lord.get(k) for k in ("name", "address", "phone")):
                raise InputError(f"{where}.landlord needs name, address and phone. The state won't take a renter's claim without them.")
        else:
            H["2"], H["3"], H["4"] = self.amount(x, "property_tax_relief.property_tax", "It's their share of the 2025 property tax, without any part paid with cash welfare."), rate, base
            H["5"] = max(0, H["2"] - base)
            H["6"] = H["13"] = min(H["5"], r["most"])
        if "4a" in F or "5a" in F:                       # the federal form leaves them blank when all of it is taxed
            notes.append("Rhode Island: line 20 of the property tax relief claim uses the whole pension or IRA payment, as the form says. If part of it only moved to another account, ask the state at 401-574-8829 if it counts. Leaving it out could raise the credit.")
        return dict(H, disabled=disabled, landlord=x.get("landlord") if "rent" in x else None) if H["13"] else {}

    # ------------------------------------------------ health coverage

    def months(self, who, person, answer, rules, notes):
        """Twelve codes for one person. Fills in H1 before a baby counts, and B for a short first gap that started this year."""
        name = f"{KEY}.health_coverage: {who}"
        out = ["X"] * 12 if answer == "all_year" else answer
        if not isinstance(out, list) or len(out) != 12 or any(c not in CODES for c in out):
            raise InputError(f"{name} must be \"all_year\", or a list of 12 codes from January to December: X for a month with coverage, \"\" for one without, or an exemption code from references/states/ri.md.")
        out = list(out)
        if "N" in out and who in ("taxpayer", "spouse"):
            raise Unsupported(f"{name} says they lived in another state for part of the year, so they need the part-year return.")
        if person["_born"].year == rules["year"]:
            out[:person["_born"].month] = ["H1"] * person["_born"].month
        gap = next((i for i, c in enumerate(out) if c in ("", "B")), None)
        if gap is None:
            return out
        end = next((i for i in range(gap, 12) if out[i] not in ("", "B")), 12)
        short = end - gap <= rules["short_gap"]
        if "B" in out[end:] or "B" in out and (not short or "" in out[gap:end]):
            raise InputError(f"{name}: B is only for the first gap of the year, for every month of it, and only if it's shorter than three months.")
        if short and out[gap] == "":
            if gap:
                out[gap:end] = ["B"] * (end - gap)
            else:
                notes.append(f"Rhode Island: {person['first']} had no health coverage in January. If the gap was shorter than three months, counting months before January, use code B for it. That lowers the penalty.")
        return out

    def coverage(self, fd, q, agi, exempt_interest, data, notes):
        """(did everyone have coverage all year, Form IND-HEALTH, the worksheet)"""
        r, x, people = dict(data["health_coverage"], year=data["year"]), q.get("health_coverage"), fd["people"]
        if x == "all_year":
            return True, {}, {}
        members = [*people.items(), *((f"dependent {i}", d) for i, d in enumerate(fd["deps"], 1))]
        if not isinstance(x, dict) or set(x) - {"dependents_income"} != {who for who, _ in members}:
            raise InputError(f"{KEY}.health_coverage must be \"all_year\" if everyone on the return had health insurance every month, or an answer for each person: {', '.join(who for who, _ in members)}. The state charges a penalty for months without it.")
        if any(p["can_be_claimed_as_dependent"] for p in people.values()):
            if len(people) > 1:
                raise Unsupported("Someone else can claim one of the spouses, and not everyone had health coverage all year. The state's instructions don't say how a couple's penalty works then.")
            notes.append("Rhode Island: someone else can claim them, so they don't fill in the health coverage form. Any penalty goes on the return of the person who claims them.")
            return False, {}, {}
        income = agi + exempt_interest + (self.amount(x, "health_coverage.dependents_income", "It's the income of any dependent who had to file a tax return.") if fd["deps"] else 0)
        if all(x[who] == "all_year" for who, _ in members):
            return True, {}, {}
        exempt = income < data["standard_deduction"][fd["status"]] + data["exemption"] * len(members)       # below the filing threshold
        rows = [(who, p, self.months(who, p, x[who], r, [] if exempt else notes), p["_born"].isoformat() > r["child_born_after"]) for who, p in members]
        if all(c in ("X", "H1") for *_, codes, _ in rows for c in codes):
            return True, {}, {}
        if exempt:
            rows = [(who, p, ["NC"] * 12, child) for who, p, _, child in rows]
        gone = {child: [sum(codes[m] == "" for *_, codes, young in rows if young == child) for m in range(12)] for child in (False, True)}
        I = {"rows": rows, **{f"Person {i}": codes.count("") for i, (_, _, codes, _) in enumerate(rows, 1)}, "6a": sum(gone[False]), "6b": sum(gone[True])}
        rate = {k: D(str(r[k])) for k in ("adult_month", "child_month", "adult_year", "child_year")}
        P = {"1a": I["6a"], "1c": I["6b"], "4": income, "5": r["federal_standard_deduction"][fd["status"]], "8": len(rows), "9": len(rows) * 12}
        P["1b"], P["1d"] = P["1a"] * rate["adult_month"], P["1c"] * rate["child_month"]
        P["2"] = P["1b"] + P["1d"]
        P["3"] = min(P["2"], sum(min(a * rate["adult_year"] + c * rate["child_year"], D(r["flat_most"])) for a, c in zip(gone[False], gone[True])) / 12)
        P["6"] = max(0, P["4"] - P["5"])
        P["7"] = P["6"] * D(str(r["income_percent"])) / 100
        P["10"] = P["14a"] = P["1a"] + P["1c"]
        P["11"] = ratio(P["10"], P["9"])
        P["12"] = P["11"] * P["7"]
        P["13"] = max(P["3"], P["12"])
        P["14b"], P["14c"] = P["14a"] * r["plan_month"], min(P["8"], r["plan_people"]) * r["plan_year"]
        P["14d"] = min(P["14b"], P["14c"])
        P["15"] = min(P["13"], P["14d"])
        P = {k: f"{v:.4f}" if k == "11" else dollars(v) for k, v in P.items()}        # rounded once, after the last step
        if P["15"]:
            notes.append(f"Rhode Island: the penalty for months without health coverage is ${P['15']:,}. An exemption could lower it, for a hardship, or if the cheapest plan cost more than {r['unaffordable_percent']}% of their income. The codes are in references/states/ri.md.")
        return False, I, P

    # ------------------------------------------------ Form RI-1040

    def gifts(self, q, status, data):
        x = q.get("contributions") or {}
        if not isinstance(x, dict) or set(x) - set(GIFTS):
            raise InputError(f"{KEY}.contributions can have: {', '.join(GIFTS)}.")
        out = {GIFTS[k]: dollars(money(n, f"{KEY}.contributions.{k}")) for k, n in x.items()}
        if out.get("31") not in (None, 0, by_status(data["olympic_gift"], status)):
            raise InputError(f"{KEY}.contributions.olympic can only be ${by_status(data['olympic_gift'], status)}.")
        return out

    def schedule_e(self, fd):
        E = {"3": sum(not p["can_be_claimed_as_dependent"] for p in fd["people"].values()), "4a": 0, "4b": 0, "4c": 0}
        for d in fd["deps"]:
            child, home = re.search(r"\b(step)?(son|daughter|child)\b", d["relationship"].lower()), d["lived_with_you_over_half_year"]
            E["4a" if home and (child or d["qualifying_child"]) else "4b" if d["qualifying_child"] and not home else "4c"] += 1
        E["5"] = sum(E.values())
        return E

    def compute(self, ret, fd, q, data, notes):
        F, status = fd["f1040"], fd["status"]
        self.stop_on(q, taxed_by_another_state="Another state taxed some of their income, so the return needs Schedule II and a signed copy of that state's return. This skill doesn't do that yet.",
                     other_adjustments="Something they have needs a line of Rhode Island Schedule M that this skill doesn't do yet.",
                     lead_paint_costs="They may qualify for the residential lead paint credit on Form RI-6238, which is paid out even with no tax. It needs certificates from the work, and this skill doesn't do it yet.",
                     other_credits="They have a Rhode Island credit, or one to pay back, that this skill doesn't do yet.")
        if not isinstance(q.get("town"), str) or not q["town"].strip():
            raise InputError(f"{KEY}.town is missing. It's the city or town they live in, which can differ from the mailing address. Wakefield is in South Kingstown.")
        L = dict.fromkeys(LABELS[FORM], 0)
        M, E = self.schedule_m(ret, fd, q, data, notes), self.schedule_e(fd)
        L["1"], L["2"] = F["11a"], M["Net 3"]
        L["3"] = L["1"] + L["2"]
        left = cut(L["3"], data)
        L["4"] = percent(data["standard_deduction"][status], left)
        L["5"] = max(0, L["3"] - L["4"])
        L["6_count"], L["6"] = E["5"], percent(E["5"] * data["exemption"], left)
        L["7"] = max(0, L["5"] - L["6"])
        L["8"] = income_tax(L["7"], data)
        care = (fd["s3"] or {}).get("2", 0)
        if care:
            L["19"], L["20"], L["21"] = L["8"], care, percent(care, data["child_care_percent"])
            L["22"] = L["9a"] = L["9d"] = min(L["19"], L["21"])
        L["10a"] = L["8"] - L["9d"]
        L.update(self.gifts(q, status, data))
        L["38"] = L["11"] = sum(L[k] for k in GIFTS.values())
        U, big = self.purchases(q, F["11a"], data)
        L["12a"] = U.get("8", U.get("4", 0))
        covered, I, P = self.coverage(fd, q, F["11a"], F["2a"], data, notes)
        L["12b"] = P.get("15", 0)
        L["13a"] = L["13b"] = L["10a"] + L["11"] + L["12a"] + L["12b"]

        slips = [("", w["owner"], w["employer"], tax) for w, _, tax in self.w2s(fd) if tax] + [(LETTERS[kind], who, payer, tax) for kind, who, payer, _, tax in self.payers(ret, fd["people"])]
        if len(slips) > data["withholding_rows"]:
            raise Unsupported(f"Schedule W has room for {data['withholding_rows']} W-2s and 1099s with Rhode Island tax withheld, and they have more.")
        held = sum((tax for *_, tax in slips), D(0))
        L["14a"] = dollars(held)
        L["14b"], L["14f"] = self.estimated(ret) + self.last_years_credit(q, "It's line 18 of last year's Form RI-1040."), self.extension(q)
        H = self.relief(ret, fd, q, data, notes)
        L["14c"] = H.get("13", 0)
        if F["27a"]:
            L["39"], L["41"] = F["27a"], percent(F["27a"], data["earned_income_credit_percent"])
            L["14d"] = L["41"]
        L["14g"] = L["14i"] = L["14a"] + L["14b"] + L["14c"] + L["14d"] + L["14f"]
        L["15a"] = L["15c"] = max(0, L["13b"] - L["14i"])
        L["16"] = L["17"] = max(0, L["14i"] - L["13b"])

        small, u = data["smallest_payment"], data["underpayment"]
        if 0 < L["17"] < small:
            notes.append(f"Rhode Island doesn't send a refund of less than ${small} unless they ask for it. Put a note with the return if they want it.")
        tax = max(0, L["10a"] - L["14d"])
        if tax - L["14a"] > u["over"] and (L["14a"] + L["14b"]) * 100 < tax * u["paid_percent"]:
            notes.append("Rhode Island may charge interest for paying too little during the year. Line 15b is left out, and the state sends a bill if there's any. There's none if what they paid is at least last year's tax. Form RI-2210 works it out.")

        V = {"Amount": L["15c"]} if L["15c"] >= small else {}
        W = {"16": L["14a"], "17": len(slips)} if slips else {}
        values = {FORM: L, W_FORM: W, E_FORM: E, M_FORM: M if M["1y"] or M["2m"] else {}, U_FORM: U, HOME: H, HEALTH: I, PENALTY: P, VOUCHER: V}
        cover = [("Federal adjusted gross income (line 1)", L["1"])]
        cover += [("Rhode Island additions and subtractions (line 2)", L["2"])] if L["2"] else []
        cover += [("Standard deduction (line 4)", L["4"]), ("Exemptions (line 6)", L["6"]), ("Taxable income (line 7)", L["7"]), ("Tax (line 8)", L["8"])]
        cover += [(name, x) for name, x in (("Child care credit (line 9a)", -L["9a"]), ("Contributions (line 11)", L["11"]), ("Use tax (line 12a)", L["12a"]), ("Penalty for months without health coverage (line 12b)", L["12b"]), ("Rhode Island tax withheld (line 14a)", L["14a"]),
                                            ("Other payments (lines 14b and 14f)", L["14b"] + L["14f"]), ("Property tax relief credit (line 14c)", L["14c"]), ("Earned income credit (line 14d)", L["14d"])) if x]
        return {"refund": L["17"], "owed": L["15c"], "cover": cover, "sheets": line_sheets(LABELS, values, ALWAYS), "L": L, "M": M, "E": E, "U": U, "H": H, "I": I, "P": P, "V": V, "big": big, "slips": slips, "held": held, "covered": covered,
                "electoral": flag(q, "electoral_fund", KEY) if "electoral_fund" in q else False}

    # ------------------------------------------------ paper

    def forms(self, ret, fd, st, private, folder):
        people, a, L = fd["people"], ret["address"], st["L"]
        you, sp, phone = people["taxpayer"], people.get("spouse"), "".join(c for c in str(people["taxpayer"].get("phone") or "") if c.isdigit())[-10:]
        plain = lambda who: anyone_ssn(who, private)                                # noqa: E731  nine digits, because the boxes are too short for dashes
        head = {"first": you["first"], "last": you["last"], "ssn": plain("taxpayer")}
        named = {"mi": you.get("middle_initial"), "suffix": you.get("suffix")}
        if sp:
            named.update({"sp_first": sp["first"], "sp_mi": sp.get("middle_initial"), "sp_last": sp["last"], "sp_suffix": sp.get("suffix"), "sp_ssn": plain("spouse")})
        home = {"city": a["city"], "state": a["state"], "zip": a["zip"][:5]}
        street = f"{a['street']}, Apt {a['apt']}" if a.get("apt") else a["street"]
        slashed = lambda p: p["_born"].strftime("%m     %d     %Y")                 # noqa: E731  the slashes are already printed

        def lines(form, x):
            """What's in a schedule, with 00 in the box for cents beside each amount."""
            v = {k: x[k] for k in LABELS[form] if k in MAPS[form] and (x.get(k) or k in ALWAYS.get(form, ()) and k in x)}
            return {**v, **{f"{k} cents": "00" for k in v if f"{k} cents" in MAPS[form]}}

        def form(name, values):
            return self.fill(folder, st, name, values)

        v = {**lines(FORM, L), **head, **named, **home, "street": street, "town": ret[KEY]["town"], "phone": phone, STATUS[fd["status"]]: True, "electoral": st["electoral"], "covered": st["covered"], "6_count": str(L["6_count"]),
             "you": not you["can_be_claimed_as_dependent"], "spouse": bool(sp) and not sp["can_be_claimed_as_dependent"], **{f"e{k}": str(n) for k, n in st["E"].items()}}
        for i, (code, who, payer, tax) in enumerate(st["slips"], 1):
            v.update({f"w{i}_spouse": "S" if who == "spouse" else "", f"w{i}_code": code, f"w{i}_payer": payer, f"w{i}_tax": int(tax), f"w{i}_tax_cents": f"{tax:.2f}"[-2:]})
        if st["slips"]:
            v.update({"held": int(st["held"]), "held_cents": f"{st['held']:.2f}"[-2:], "held_count": str(len(st["slips"]))})
        for i, d in enumerate(fd["deps"], 1):
            v.update({f"d{i}_name": full_name(d), f"d{i}_ssn": plain(f"dependent {i}"), f"d{i}_dob": d["_born"].strftime("%m%d%Y"), f"d{i}_relation": d["relationship"]})
        pages = form(FORM, v)
        out = [(FORM, pages[:3])] + ([(W_FORM, pages[3:4])] if st["slips"] else []) + [(E_FORM, pages[4:5])]
        if M_FORM in st["sheets"]:
            v = {**lines(M_FORM, st["M"]), **head}
            for line, at in (("1s", ""), ("1t", "pension_")):
                if st["M"][line]:
                    v.update({f"{at}dob": slashed(you), f"{at}sp_dob": slashed(sp) if sp else ""})
            out.append((M_FORM, form(M_FORM, v)))
        if st["U"]:
            v = {**lines(U_FORM, st["U"]), **head}
            for letter, item, price, due, paid in st["big"]:
                v.update({f"{letter}_item": item, f"{letter}_price": price, f"{letter}_tax": due, f"{letter}_paid": paid, **{f"{letter}_{k} cents": "00" for k in ("price", "tax", "paid")}})
            out.append((U_FORM, form(U_FORM, v)))
        if st["I"]:
            rows = st["I"]["rows"]
            for start in range(0, len(rows), 5):
                v = {"name": " & ".join(full_name(p) for p in people.values()), "ssn": plain("taxpayer")}
                if not start:
                    v.update({"6a": str(st["I"]["6a"]), "6b": str(st["I"]["6b"])})
                for i, (who, p, codes, child) in enumerate(rows[start:start + 5], 1):
                    v.update({f"p{i}_name": full_name(p), f"p{i}_ssn": plain(who), f"p{i}_child": child, f"p{i}_months": str(codes.count("")), **{f"p{i}_{m}": c for m, c in zip(MONTHS, codes)}})
                out.append((HEALTH + (", second copy" if start else ""), form(HEALTH, v)))
            out.append((PENALTY, list(PdfReader(str(self.blank(folder, st, PENALTY))).pages)))
        if st["H"]:
            H = st["H"]
            v = {**lines(HOME, H), **head, **named, **home, "street": a["street"], "apt": f"Apt {a['apt']}" if a.get("apt") else "", "town": ret[KEY]["town"], "phone": phone, "sign_phone": phone, "email": you.get("email"), **dict.fromkeys("ABCDE", True), "dob": slashed(you),
                 "sp_dob": slashed(sp) if sp else "", "disabled": H["disabled"], "not_disabled": not H["disabled"], "1f": str(H["1f"]), "1g": str(H["1g"])}
            if H["landlord"]:
                v.update({"landlord": H["landlord"]["name"], "landlord_address": H["landlord"]["address"], "landlord_phone": "".join(c for c in str(H["landlord"]["phone"]) if c.isdigit())[-10:]})
            out.append((HOME, form(HOME, v)[:2]))               # its third page is instructions
        if st["V"]:
            v = {**head, "street": street, **home, "Amount": st["V"]["Amount"], **({k: named[k] for k in ("sp_first", "sp_last", "sp_ssn")} if sp else {})}
            out.append((VOUCHER, form(VOUCHER, v)[:1]))
        return out

    def filing(self, ret, fd, st, private):
        M, H, r = st["M"], st["H"], st["data"]
        write = [("Check the box beside line 9b on page 1,", "if the use tax on line 12a is right, even if it's zero. State law wants you to check it yourself.")]
        if st["slips"]:
            write.append("On Schedule W, column D, write each employer's Rhode Island number, from box 15 of the W-2. For a 1099, write the payer's federal number. Use nine digits, and leave off a 00 at the end.")
        if st["P"]:
            write.append(("Fill in the Shared Responsibility Worksheet by hand.", "It has no boxes to type in. Put your name and Social Security number at the top. " + ", ".join(f"Line {k}: {x if isinstance(x, str) else format(x, ',')}" for k, (_, x) in st["sheets"][PENALTY].items()) + "."))
            if any("RI" in codes for *_, codes, _ in st["I"]["rows"]):
                write.append("On Form IND-HEALTH, write the exemption number from HealthSource RI under the person's name.")
        attach = [("Paper clip your W-2s and 1099s", "that show Rhode Island tax to the front of Form RI-1040. Send the state copies.")] if st["slips"] else []
        proof = [text for line, text in (("1a", "a list of each source of US government interest and its amount, with the 1099s"), ("1d", "the Railroad Retirement Board's 1099s"), ("1g", "the 529 plan's yearly statement"), ("1q", "the W-2 or a letter from the employer about the insurance"),
                                         ("1r", "receipts for the organ donation"), ("1s", "the SSA-1099s"), ("1t", "the 1099-Rs"), ("1v", "the military 1099-R")) if M[line]]
        if proof:
            attach.append(f"Add proof for Schedule M: {', '.join(proof)}.")
        if st["L"]["14f"]:
            attach.append("Add a copy of Form RI-4868, for the extension payment.")
        if H:
            attach.append("Add copies for Form RI-1040H: " + ("the 2025 lease or three rent receipts" if H["landlord"] else "the 2025 property tax bill") + ", and the 2025 Social Security letter or SSA-1099. If the housing is subsidized, add the HUD statement.")
        return {
            "sign": "Form RI-1040, page 2" + (", and Form RI-1040H, page 2" if H else ""), "ssn_where": "They go at the top of each page. Schedule E" + (" and Form IND-HEALTH have" if st["I"] else " has") + " a space for each dependent's.",
            "write": write, "attach": attach, "stack": "Don't staple anything." + (" Cut off the top part of Form RI-1040V, and put it in the envelope loose with the check." if st["V"] else ""),
            "warning": f"The state has to receive Form RI-1040H by {r['property_tax_relief']['deadline']}. An extension doesn't help, and a late claim gets nothing." if H else "",
            "pay": (f"A balance of less than ${r['smallest_payment']} doesn't have to be paid. " if not st["V"] else "") + "You can pay at taxportal.ri.gov, and then leave out Form RI-1040V. To pay by mail, make the check out to \"R.I. Division of Taxation\". "
                   "Write \"Form RI-1040V\", your daytime phone number and your Social Security number on it.",
            "address": r["mail"]["with_payment" if st["V"] else "no_payment"],
            "online": "" if st["owed"] else "The form has no place for a bank account, so a refund on paper comes as a check.",
        }
