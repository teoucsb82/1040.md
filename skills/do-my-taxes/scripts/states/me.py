"""Maine, full-year residents: Form 1040ME with Schedules 1A, 1S, 2, A and PTFC/STFC, and the worksheets Maine wants with them.

It starts from federal adjusted gross income, so the federal deductions for tips, overtime, car loans and seniors never lower Maine tax.
"""
from datetime import date
from decimal import ROUND_HALF_UP
from decimal import Decimal as D

import engine
from common import InputError, Unsupported, by_status, day, dollars, flag, money
from credits import age_at_end
from names import anyone_ssn, couple, full_name, given, ssn, surname
from pdfkit import H1, SMALL, make_pdf, money_table, para
from states.base import State, line_sheets, part_of, percent, up_to

KEY = "maine"
KINDS = {"pension": "a pension or retirement plan from their own job, or from their late husband's or wife's", "military": "military retirement", "military_survivor": "a military survivor benefit annuity",
         "railroad": "railroad retirement (RRB-1099-R)", "mainepers": "Maine Public Employees Retirement System", "not_qualified": "a 457(f) plan, or a plan from someone else's work who wasn't their husband or wife"}
DEGREES = ("bachelor", "associate", "graduate")
HOME = "What did they pay in the year for the home they lived in? {\"property_tax\": 2400, \"rent\": 0, \"veteran_100_percent\": false}, or {} if they paid neither."
LABELS = {
    "Form 1040ME": {
        "13": "Personal exemptions", "13a": "Qualifying children and dependents", "14": "Federal adjusted gross income", "15a": "Additions", "15b": "Subtractions", "16": "Maine adjusted gross income", "17": "Standard or itemized deduction", "18": "Exemption",
        "19": "Taxable income", "20": "Income tax", "22": "Total tax", "23": "Nonrefundable credits", "24": "Net tax", "25a": "Maine tax withheld", "25b": "Estimated payments, extension payment and last year's credit", "25c": "Refundable credits",
        "25d": "Property tax fairness credit", "25e": "Sales tax fairness credit", "25f": "Total payments and credits", "27": "Payments and credits", "28": "Income tax overpaid", "29": "Income tax underpaid", "30": "Use tax", "33": "Net overpayment", "34b": "Refund", "35": "Total amount due"},
    "Schedule 1A": {"1": "Other states' bond interest", "3": "MainePERS contributions", "11": "Total additions"},
    "Schedule 1S": {"1": "US government interest", "2": "State tax refund", "3": "Social Security and railroad retirement", "4": "Pension income deduction", "5": "Military pay outside Maine", "6": "Military survivor annuity", "7": "MainePERS contributions already taxed",
                    "8": "College savings", "27": "Total subtractions"},
    "Pension Income Deduction Worksheet": {
        **{f"P{n}{' spouse' * at}": f"{label}, {who}" for at, who in enumerate(("taxpayer", "spouse")) for n, label in (
            (1, "Pension income"), (3, "Social Security and railroad benefits"), (4, "Limit less line P3"), (5, "Smaller of P1 and P4"), (7, "Phaseout"), (8, "Pension deduction"), (9, "Military retirement"), (10, "Total deduction"))}},
    "Schedule 2": {"1": "Federal itemized deductions", "2a": "Taxes paid", "2d": "Medical and dental", "2f": "Total of line 2", "3b": "Real estate taxes", "3c": "Personal property taxes", "3e": "Total of line 3", "4": "Line 1 less 2f plus 3e",
                   "6": "Line 4, up to Maine's limit", "7": "Maine itemized deductions"},
    "Deduction Phaseout Worksheet": {"1": "Maine adjusted gross income", "2": "Where the phaseout starts", "3": "Income over that", "4": "Phaseout range", "6": "Deduction before the phaseout", "7": "Phaseout", "8": "Deduction"},
    "Exemption Phaseout Worksheet": {"1": "Maine adjusted gross income", "2": "Where the phaseout starts", "3": "Income over that", "4": "Phaseout range", "6": "Exemption before the phaseout", "7": "Phaseout", "8": "Exemption"},
    "Schedule A": {"1": "Dependent exemption tax credit", "2": "Child care credit, refundable part", "3": "Adult dependent care credit, refundable part", "4": "Earned income tax credit", "5": "Student loan repayment tax credit", "9": "Total refundable credits",
                   "11": "Child care credit, the rest", "12": "Adult dependent care credit, the rest", "21": "Total nonrefundable credits", "22": "Maine income tax", "23": "Allowable nonrefundable credits"},
    "Dependent Exemption Tax Credit Worksheet": {"1": "Dependents 6 or older", "2": "Credit for them", "3": "Dependents under 6", "4": "Credit for them", "5": "Total", "6": "Maine adjusted gross income", "7": "Where the credit starts to shrink", "8": "Income over that, rounded up",
                                                 "9": "Line 8 in steps", "10": "Reduction", "11": "Credit"},
    "Child Care Credit Worksheet": {"1": "Child care costs", "1a": "Regular care", "1a star": "Star 5 care", "2": "Federal credit", "2a": "Federal credit for regular care", "2a star": "Federal credit for Star 5 care", "3": "Maine credit for regular care",
                                    "3 star": "Maine credit for Star 5 care", "4": "Maine credit", "5": "Refundable part", "6": "The rest"},
    "Adult Dependent Care Credit Worksheet": {"2": "Costs that count", "3": "Federal adjusted gross income", "5": "Line 2 times the percentage", "6": "Maine credit", "7": "Refundable part", "8": "The rest"},
    "Earned Income Tax Credit Worksheet": {"1": "Federal earned income credit", "2": "Credit with a qualifying child", "3": "Credit without a qualifying child"},
    "Pro forma EIC Worksheet A": {"1": "Earned income", "2": "Table amount for line 1", "3": "Federal adjusted gross income", "5": "Table amount for line 3", "6": "Federal credit they would have had"},
    "Pro forma EIC Worksheet B": {"1a": "Schedule SE, line 3", "1d": "Schedule SE, line 13", "1e": "Line 1a less line 1d", "2c": "Profit without a Schedule SE", "4a": "Wages", "4b": "Earned income", "7": "Table amount for line 4b", "8": "Federal adjusted gross income",
                                  "10": "Table amount for line 8", "11": "Federal credit they would have had"},
    "Student Loan Worksheet": {"1": "Earned income", "2": "Loan payments", "3": "Unused credit from earlier years", "4": "Lines 2 and 3", "5": "Credit"},
    "Spouse's Student Loan Worksheet": {"1": "Earned income", "2": "Loan payments", "3": "Unused credit from earlier years", "4": "Lines 2 and 3", "5": "Credit"},
    "Schedule PTFC/STFC": {
        "2a": "Federal total income", "2b": "Social Security and railroad benefits not in line 2a", "2c": "Tax-exempt interest", "2d": "Losses added back", "3": "Total income", "4": "Property tax", "5a": "Rent", "5c": "Heat, utilities and furniture in the rent",
        "5d": "Rent less line 5c", "5e": "Part of the rent that counts", "6": "Lines 4 and 5e", "8": "Most that counts", "9": "Benefit base", "10": "Part of income", "11": "Line 9 less line 10", "12": "Most they can get", "13": "Smaller of lines 11 and 12",
        "14a": "Extra for a disabled veteran", "15": "Lines 13 and 14a", "16": "Property tax fairness credit", "17": "Sales tax fairness credit"},
}
ALWAYS = {"Form 1040ME": ("13", "14", "16", "17", "18", "19", "20", "22", "24", "25f", "27"), "Schedule A": ("9", "22", "23"), "Schedule PTFC/STFC": ("2a", "3"), "Pro forma EIC Worksheet A": ("3",), "Pro forma EIC Worksheet B": ("8",), "Deduction Phaseout Worksheet": ("8",),
          "Exemption Phaseout Worksheet": ("8",)}


# ------------------------------------------------ worksheets

def tax(income, status, data):
    """The tax table figures each $100 row at its middle, from the rate schedules. The booklet has no tax under $50."""
    t = data["tax"]
    if income < t["no_tax_under"]:
        return 0
    over = t["over_table"].get(status)
    if income >= t["table_below"] and over:
        start, base, rate = over
        return dollars(base + (income - start) * D(str(rate)) / 100)
    middle = D(income) if income >= t["table_below"] else income // t["step"] * t["step"] + D(t["step"]) / 2
    start, base, rate = [b for b in by_status(t["brackets"], status) if middle >= b[0]][-1]
    return dollars(base + (middle - start) * D(str(rate)) / 100)


def share(x, key, name, most, why):
    """Part of an amount that's already rounded, in dollars. The exact part can be some cents over it."""
    return min(most, dollars(part_of(x, key, name, most + D("0.99"), why)))


def ratio(top, bottom):
    """Four decimals, and never more than 1."""
    return min(D(1), D(top) / D(bottom)).quantize(D("0.0001"), ROUND_HALF_UP)


def phaseout(amount, income, status, r):
    """The worksheets for lines 17 and 18. {} when income isn't over the limit."""
    start, span = by_status(r["start"], status), r["range"] if isinstance(r["range"], int) else by_status(r["range"], status)
    if income <= start:
        return {}
    W = {"1": income, "2": start, "3": income - start, "4": span, "5": ratio(income - start, span), "6": amount}
    W["7"] = dollars(amount * W["5"])
    W["8"] = amount - W["7"]
    return W


def pension(eligible, benefits, military, agi, status, data):
    """One person's column of the Pension Income Deduction Worksheet. agi is the federal one."""
    r = data["pension"]
    P = {"P1": eligible, "P3": benefits, "P4": max(0, r["most"] - benefits)}
    P["P5"] = P["P8"] = min(P["P1"], P["P4"])
    over = agi - by_status(r["phaseout"]["start"], status)
    if over > 0 and P["P5"]:
        P["P6"] = ratio(over, r["phaseout"]["range"])
        P["P7"] = dollars(P["P5"] * P["P6"])
        P["P8"] = P["P5"] - P["P7"]
    P["P9"] = military
    P["P10"] = P["P8"] + P["P9"]
    return P


def dependent_credit(older, young, income, status, data):
    r = data["dependent_credit"]
    W = {"1": older, "2": older * r["older"], "3": young, "4": young * r["young"], "6": income, "7": by_status(r["start"], status)}
    W["5"] = W["2"] + W["4"]
    over = income - W["7"]
    if over > 0:
        W["9"] = -(-over // r["step"])
        W["8"] = W["9"] * r["step"]
        W["10"] = W["9"] * r["less"]
    W["11"] = max(0, W["5"] - W.get("10", 0))
    return W


def adult_care_credit(cost, people, agi, data):
    r = data["adult_care"]
    W = {"2": min(cost, r["one"] if people == 1 else r["two_or_more"]), "3": agi, "4": up_to(r["rows"], agi, r["above"])}
    W["5"] = percent(W["2"], W["4"])
    W["6"] = percent(W["5"], r["percent"])
    W["7"] = min(W["6"], r["refundable"])
    W["8"] = W["6"] - W["7"]
    return W


def benefit_base(kids, old, status, data):
    r = data["property_tax_credit"]
    return r["base_65"] if old else by_status(r["base"], status)[min(kids, 2)]


def property_tax_credit(income, home, kids, old, status, data):
    """Schedule PTFC/STFC, lines 4 to 16. home has tax, rent, utilities (None when the rent includes some and nobody knows how much) and veteran."""
    r, rent = data["property_tax_credit"], home["rent"]
    T = {"4": home["tax"], "5a": rent, "5c": percent(rent, r["utilities_percent"]) if home["utilities"] is None else home["utilities"]}
    T["5d"] = rent - T["5c"]
    T["5e"] = percent(T["5d"], r["rent_percent"])
    T["6"] = T["4"] + T["5e"]
    T["8"] = benefit_base(kids, old, status, data)
    T["9"] = min(T["6"], T["8"])
    T["10"] = percent(max(0, income), r["income_percent"])
    if T["9"] <= T["10"]:
        return dict(T, **{"16": 0})
    T["11"], T["12"] = T["9"] - T["10"], r["most_65"] if old else r["most"]
    T["13"] = min(T["11"], T["12"])
    T["14a"] = T["13"] if home["veteran"] else 0
    T["15"] = T["13"] + T["14a"]
    T["16"] = min(T["15"], T["6"])
    return T


def sales_tax_credit(income, kids, status, data):
    r = by_status(data["sales_tax_credit"], status)
    steps = -(-max(0, income - r["through"]) // r["step"])
    return max(0, r["full"][min(kids, len(r["full"]) - 1)] - steps * r["less"])


def both(name, spots):
    """A pension worksheet row: the taxpayer's box, then the spouse's."""
    return {name: spots[0], f"{name} spouse": spots[1]}


MAPS = {
    "1040me": {
        "first": "Form 1040ME Your First Name", "mi": "Form 1040ME Middle Initial", "last": "Form 1040ME Last name", "sp_first": "Form 1040ME Spouse's first name", "sp_mi": "Form 1040 S M I", "sp_last": "Form 1040ME Spouse's last name",
        "ssn": ("Form 1040ME Your social security number", "1040ME Your social security number again"), "sp_ssn": "Form 1040ME Spouse's social security number", "street": "Form 1040ME Current mailing address", "area": "Form 1040ME Home area code",
        "phone": "Form 1040ME Home phone number", "city": "Form 1040ME City or town", "state": "Form 1040ME State", "zip": "Form 1040ME Zip code", "clean": "Form 1040ME Maine clean election fund (you)/Yes", "sp_clean": "Form 1040ME Spouse/Yes",
        "farming": "Form 1040ME Check here if you were engaged in commercial farming or fishing during 2018/Yes", "single": "radStatus/Single", "mfj": "radStatus/Married filing jointly", "hoh": "radStatus/Qualifying widow(er)", "qss": "radStatus/Qualifying surviving spouse",
        "died": "FORM1040ME Year spouse died", "resident": "Residency status/Resident", "old": "65 or over/Yes", "sp_old": "Spouse 65 or over/Yes", "blind": "Blind/Yes", "sp_blind": "Spouse blind/Yes", "13": "1040ME Total number of exemptions",
        "13a": "1040ME Total qualifying children and dependents", "14": "1040ME Federal adjusted gross income", "15a": "1040ME Income modifications additions", "15b": "1040ME Income modifications subtractions", "16": "1040ME Maine adjusted gross income", "17": "1040ME Deduction",
        "standard": "Type of filing/Standard", "itemized": "Type of filing/Itemized", "17a": "Line 17a/Yes",
        # Page 2. The boxes' names come from an older form, so they're matched by where they are.
        "18": "1040ME Exemption", "19": "1040ME Taxable income", "20": "1040ME Income tax", "22": "1040ME Tax credits", "23": "1040ME Nonresident credit", "24": "1040ME Net tax", "25a": "1040ME Tax payments",
        "25b": "1040ME 2019 estimated payments and 2018 carry forwards, and real estate withholding payments", "25c": "1040ME Refunable tax credit", "25d": "1040ME Property tax fairness credit", "25e": "1040ME Sales tax fairness credit", "25f": "1040ME Total",
        "27": "1040ME Line 25f minus line 26", "28": "1040ME Income tax overpaid", "29": "1040ME Income tax underpaid", "30": "1040ME Use tax (sales tax)", "33": "Net overpayment", "34b": "1040ME Refund",
        "names": "1040ME First name last name", "routing": "Rounting Number", "account": "Account Number", "checking": "Checking/Yes", "savings": "Savings/Yes", "35": "Total amount due", "designee_no": "Do you want someone else to discuss with MRS/No",
        "job": "1040ME Your occupation", "sp_job": "1040ME Spouse's occupation", "email": "1040ME your email address"},
    "schedule-1a": {"names": "1040ME1 Names Shown on Form 1040ME", "ssn": "1040ME1 Your Social Security Number", "1": "1040ME1 Income from Municipal and State Bonds, other than Maine", "3": "1040ME1 MPERS Contributions", "11": "1040ME1 Total Additions"},
    "schedule-1s": {
        "names": "1040ME1 Names Shown on Form 1040ME", "ssn": "1040ME1 Your Social Security Number", "1": "1040ME1 Subtraction from Federal Adjusted Gross Income", "2": "1040ME1 State Income Tax Refund", "3": "1040ME1 Social Security and Railroad Retirement Benefits",
        "4": "1040ME1 Pension Income Deduction", "4_military": "1040ME1 Check here if amount includes Military Pay/Yes", "5": "1040ME1 Interest from Maine Municipal General Obligation", "6": "Military annuity payments", "7": "1040ME1 MPERS Pick-Up Contributions Paid During 2018",
        "8": "1040ME1 529 Plans", "27": "Total subtractions", **both("P1", ("1040ME1 Taxpayer Total Non-Military Pension", "1040ME1 Spouse Total Eligible Non Military Income")), **both("P3", ("1040ME1 Total SS", "1040ME1 Spouse Total")),
        **both("P4", ("1040ME1 Subtract Line 3 from 2", "1040ME1 Spouse")), **both("P5", ("1040ME1 Enter the Smaller of Line 1 or Line 4", "1040ME1 Spouse number")), **both("P7", ("1040ME1 Phaseout Amount", "1040ME1 Spouse Phaseout Amount")),
        **both("P8", ("1040ME1 Non-military Deduction Amount", "1040ME1 Spouse Non-military Deduction Amount")), **both("P9", ("1040ME1 Total Military Retirement Pay", "1040ME1 Spouse's Total Pay")), **both("P10", ("1040ME1 Add Line 8 and 9", "1040ME1 Spouse Add Line 8 and 9")),
        **{f"digit{i}": f"1040ME1 Dec {i}" for i in range(1, 11)}, "w1": "2025 FAGI", "w2": "2025 Filing Status", "w3": "2025 FS2", "w4": "PO 3", "w5": "1040ME1 Worksheet Phaseout Ratio"},
    "schedule-2": {
        "names": "1040ME2 Name", "ssn": "1040ME2 Social Security Number", "1": "1040ME2 Itemized Deductions", "2a": "1040ME2 Taxes Paid", "2d": "1040ME2 Medical and Dental Expenses", "2f": "1040ME2 Total of line 2a, 2b, 2c, 2d, and 2e",
        "3b": "1040ME State and local realestate taxes", "3c": "1040ME2 Personal property taxes", "3e": "1040ME2 Total of line 3a, 3b, 3c, and 3d", "4": "1040ME2 Line 1 minus line 2f plus line 3e", "6": "1040ME2 Enter Smaller of Line 4 or 5", "7": "1040ME2 Add line 2d and line 6"},
    "schedule-a": {
        "names": "1040MEA Name(s) as Shown on Form 1040ME", "ssn": "1040MEA Your Social Securtiy Number", "1": "1040MEA Refundable Dependent Exemption Tax Credit", "2": "1040MEA Child Care Credit", "3": "1040MEA Adult Dependent Care", "4": "1040MEA Earned Income Credit",
        "5": "1040MEA Credit for SLRTC", "9": "1040MEA Total Refundable Credits", "11": "1040MEA Child Care Credit Total", "12": "1040MEA Adult Dependent Care Credit2", "21": "1040MEA Total Nonrefundable Credits", "22": "1040MEA Maine Income Tax",
        "23": "1040MEA Allowable Nonrefundable Credits"},
    "schedule-ptfc": {
        "names": "Sched PTFC/STFC Name", "ssn": "Sched PTFC/STFC  ssn", "dob": "Sched PTFC/STFC dob", "sp_dob": "Sched PTFC/STFC spouse dob", "address": "Sched PTFC/STFC Location of Property line 2", **{k: f"Sched PTFC/STFC {k}" for k in ("2a", "2b", "2c", "2d", "3")},
        "4": "Sched PTFC/STFC4", "5a": "Sched PTFC STFC 5a", "5b_yes": "PTFC/STFC 5b/Choice1", "5b_no": "PTFC/STFC 5b/Choice2", **{k: f"Sched PTFC/STFC {k}" for k in ("5c", "5d", "5e")}, "landlord": "Sched PTFC/STFC 5f cont", "6": "Sched PTFC/STFC 6",
        "7_yes": "PTFC/STFC 11/Yes", "7_no": "PTFC/STFC 11/Choice2", "8": "Sched PTFC/STFC 9", "9": "Sched PTFC/STFC 8", "10": "Sched PTFC/STFC 10", "10a_yes": "PTFC/STFC 10a/Choice1", "10a_no": "PTFC/STFC 10a/Choice2",       # lines 8 and 9 have each other's names
        **{k: f"Sched PTFC/STFC {k}" for k in ("11", "12", "13", "14a", "15", "16", "17")}, "14_yes": "PTFC/STFC 9999/Yes", "14_no": "PTFC/STFC 9999/Choice2"},
    "dependent-credit": {
        "names": "DEC Your name", "ssn": "Social security number", **{f"d{i}_{k}": f"Dependent {f'{i} ' if i > 1 else ''}{box}" for i in range(1, 5) for k, box in (("first", "First name"), ("last", "Last name"), ("dob", "DOB"))},
        "1": "Line 1. Children or Dependents 6 yrs or Older", "2": "Line 2. Multiply Line 1 by $305", "3": "Line 3. Children or Dependents Under 6 yrs", "4": "Line 4. Multiply Line 3 by $610", "5": "Line 5. Add Line 2 and 4", "6": "Line 6. Enter ME AGI",
        "7": "Line 7. Filing Status", "8": "Line 8. Subtract Line 7 from Line 6", "9": "Line 9. Divide Line 8 by $500", "10": "Line 10. Multiply Line 9 by $20", "11": "Line 11. Subtract Line 10 from Line 5"},
    "child-care": {
        "names": "Child Care Your name", "ssn": "Child Care Social security number", "program": "1040MEA Child Care Program Name & Certificate Number", "1": "1040MEA Expenses Paid for Child Care Services Included on Federal Form 2441", "1a": "1040MEA Column A Regular Child Care",
        "1a star": "1040MEA Column B Regular Child Care Services", "1b": "1040MEA Percentage of Expenses Paid", "1b star": "1040MEA Column B", "2": "1040MEA Amount from Federal Form 1040", "2a": "1040MEA 2a Column A", "2a star": "1040MEA 2a Column B", "3": "1040MEA 3 Column A",
        "3 star": "1040MEA 3 Column B", "4": "1040MEA 4", "5": "1040MEA 5", "6": "1040MEA 6"},
    "adult-care": {
        "names": "ADCC Taxpayer nameA", "ssn": "ADCC SSN", "p1_first": "ADCC Taxpayer name", "p1_last": "ADCC Last name", "p1_ssn": "ADCC SSNa", "p1_cost": "ADCC Column CA", "p2_first": "ADCC Taxpayer namea", "p2_last": "ADCC Last nameb", "p2_ssn": "ADCC SSNb", "p2_cost": "ADCC Text2",
        **{k: f"ADCC {k}" for k in "2345678"}},
    "earned-income": {"names": "EIC Taxpayer name", "ssn": "EIC SSN", "dob": "EIC DOB", "sp_dob": "EIC Spouse DOB", "1": "EIC 1", "2": "EIC 2 Line 1 x .25", "3": "EIC 3"},
    "student-loan": {
        "name": "SLRTC Your name", "ssn": "SLRTC Social security number", "graduated": "SLRTC Year you graduated", "bachelor": "Group3/Bachelor's", "associate": "Group3/Associate", "graduate": "Group3/Graduate", "school_state": "SLRTC State where the college or university is located",
        "1": "SLRTC Enter amount of earned income included in fed gross income", "2": "SLRTC Eligible payments", "3": "SLRTC Enter the carryforward of unused EOTC", "4": "SLRTC Line 2 plus line 3", "5": "SLRTC If Box D is checked enter $3,500 if not $2,500"},
}
PAGES = {"1040me": 3, "schedule-ptfc": 2, "schedule-1a": 1, "schedule-1s": 2, "schedule-2": 1, "schedule-a": 2, "dependent-credit": 1, "child-care": 1, "adult-care": 1, "earned-income": 1, "student-loan": 1}      # without the instructions behind them


def in_cells(share):
    """The child care worksheet has a printed decimal point and a cell for each digit, all in one box. These gaps put the digits in the cells."""
    whole, decimals = str(share).split(".")
    return f"{whole}    {'  '.join(decimals)}" if share else ""


def capitals(values):
    """The booklet wants capital letters only."""
    return {k: x.upper() if isinstance(x, str) else x for k, x in values.items()}


class Maine(State):
    CODE, NAME, KEY = "ME", "Maine", KEY
    AGENCY = "Maine Revenue Services"
    MAPS = MAPS
    OPTIONAL = ("clean_election_fund", "commercial_farming_or_fishing")
    FULL_NAMES = True
    WANTS_EMPLOYER_IDS = False
    WRITE = str

    # ------------------------------------------------ the math

    def compute(self, ret, fd, q, data, notes):
        F, people, status = fd["f1040"], fd["people"], fd["status"]
        self.stop_on(q, other_adjustments="Maine adds something to their income, or takes something off, that this skill doesn't work out, such as bonus depreciation or student loan payments made by an employer (Schedules 1A and 1S).",
                     other_credits="They have a Maine credit that this skill doesn't work out, such as the one for tax paid to another state, or for a business (Schedule A).")
        if status == "qss" and ret.get("spouse_death_year") not in (data["year"] - 2, data["year"] - 1):
            raise InputError(f"spouse_death_year is missing. Maine asks when the spouse died, and it has to be {data['year'] - 2} or {data['year'] - 1}.")
        self.clean_election(q, people)

        # Income
        S1S, P = self.subtractions(ret, fd, q, data, notes)
        S1A = {"1": dollars(sum((x for *_, x in self.other_bonds(ret, "How much came from Maine and its cities and towns, or a US territory?")), D(0))),
               "3": self.amount(q, "mainepers_contributions", "It's what came out of their pay for the Maine Public Employees Retirement System. It's on a state, school or town W-2.")}
        S1A["11"] = S1A["1"] + S1A["3"]
        L = {"13": sum(not p["can_be_claimed_as_dependent"] for p in people.values()), "13a": len(fd["deps"]), "14": F["11a"], "15a": S1A["11"], "15b": S1S["27"]}
        L["16"] = L["14"] + L["15a"] - L["15b"]

        # Deduction, exemption and tax
        S2, itemized, whole = self.deduction(fd, data, notes)
        W17 = phaseout(whole, L["16"], status, data["deduction_phaseout"])
        L["17"] = W17.get("8", whole)
        exemption = L["13"] * data["exemption"]
        W18 = phaseout(exemption, L["16"], status, data["exemption_phaseout"]) if exemption else {}
        L["18"] = W18.get("8", exemption)
        L["19"] = max(0, L["16"] - L["17"] - L["18"])
        L["20"] = L["22"] = tax(L["19"], status, data)

        # Credits
        DC = self.dependents(fd, L["16"], data)
        CC = self.child_care(fd, q, data)
        AC = self.adult_care(ret, fd, q, data)
        E, pro_forma = self.earned_income(ret, fd, data, notes)
        SL = self.student_loans(fd, q, data, notes)
        A = {"1": DC.get("11", 0), "2": CC.get("5", 0), "3": AC.get("7", 0), "4": E.get("2", 0) + E.get("3", 0), "5": sum(x["5"] for x in SL.values()), "11": CC.get("6", 0), "12": AC.get("8", 0), "22": L["22"]}
        A["9"] = sum(A[k] for k in "12345")
        A["21"] = A["11"] + A["12"]
        A["23"] = min(A["21"], A["22"])
        T = self.fairness(ret, fd, q, L, data, notes)

        # Payments
        L["23"] = A["23"]
        L["24"] = L["22"] - L["23"]
        L["25a"] = dollars(sum(self.withheld(ret, fd).values(), D(0)))
        L["25b"] = self.estimated(ret) + self.extension(q) + self.last_years_credit(q, "It's line 34a of last year's Form 1040ME.")
        L["25c"], L["25d"], L["25e"] = A["9"], T.get("16", 0), T.get("17", 0)
        L["25f"] = L["27"] = sum(L[f"25{k}"] for k in "abcde")
        L["28"], L["29"] = max(0, L["27"] - L["24"]), max(0, L["24"] - L["27"])
        L["30"] = self.use_tax(q, max(0, L["16"]), data["use_tax"])
        if q["use_tax"] == "table":
            r = data["use_tax"]
            L["30"] += percent(self.amount(q, "big_purchases", f"It's what they paid for single items of ${r['big_purchase']:,} to ${r['separate_return_over']:,} without sales tax. Maine's estimate leaves those out."), r["big_purchase_percent"])
        L["33"] = L["34b"] = max(0, L["28"] - L["30"])
        L["35"] = max(0, L["29"] + L["30"] - L["28"])
        if L["24"] - L["25a"] - L["25c"] - L["25d"] - L["25e"] >= data["underpayment_over"]:
            notes.append(f"Maine may add a penalty for paying too little during the year, because ${data['underpayment_over']:,} or more wasn't covered by withholding and credits. Line 32 is left blank. Form 2210ME works it out and lists the exceptions.")
        if L["34b"] > data["direct_deposit_most"]:
            notes.append(f"Maine only deposits refunds of ${data['direct_deposit_most']:,} or less. This one comes as a check.")

        cover = [("Maine adjusted gross income (line 16)", L["16"]), ("Taxable income (line 19)", L["19"]), ("Tax (line 20)", L["20"])]
        cover += [(name, x) for name, x in (("Nonrefundable credits (line 23)", L["23"]), ("Tax withheld (line 25a)", L["25a"]), ("Other payments (line 25b)", L["25b"]), ("Refundable credits (line 25c)", L["25c"]), ("Property tax fairness credit (line 25d)", L["25d"]),
                                            ("Sales tax fairness credit (line 25e)", L["25e"]), ("Use tax (line 30)", L["30"])) if x]
        columns = {f"{k}{' spouse' * (who == 'spouse')}": x for who, p in P.items() for k, x in p.items() if k != "P6"}
        keep = lambda W: {k: x for k, x in W.items() if isinstance(x, int)}
        names = {"taxpayer": "Student Loan Worksheet", "spouse": "Spouse's Student Loan Worksheet"}
        business = "Pro forma EIC Worksheet B" if "11" in pro_forma else "Pro forma EIC Worksheet A"
        sheets = line_sheets(LABELS, {"Form 1040ME": L, "Schedule 1A": S1A, "Schedule 1S": S1S, "Pension Income Deduction Worksheet": columns, "Schedule 2": S2, "Deduction Phaseout Worksheet": keep(W17), "Exemption Phaseout Worksheet": keep(W18), "Schedule A": A,
                                      "Dependent Exemption Tax Credit Worksheet": DC, "Child Care Credit Worksheet": keep(CC), "Adult Dependent Care Credit Worksheet": {k: x for k, x in AC.items() if k in "235678"}, "Earned Income Tax Credit Worksheet": E, business: pro_forma,
                                      **{names[who]: x for who, x in SL.items()}, "Schedule PTFC/STFC": T}, ALWAYS)
        if not any(A[k] for k in ("9", "21")):
            sheets.pop("Schedule A", None)
        return {"refund": L["34b"], "owed": L["35"], "cover": cover, "sheets": sheets, "L": L, "S1A": S1A, "S1S": S1S, "P": P, "S2": S2, "A": A, "DC": DC, "CC": CC, "AC": AC, "E": E, "SL": SL, "T": T, "pro_forma": pro_forma, "itemized": itemized, "federal_itemized": bool(fd["itemized"])}

    def clean_election(self, q, people):
        """Who checked the box for the Clean Election Fund. It doesn't change the tax."""
        who = q.get("clean_election_fund") or []
        if not isinstance(who, list) or set(who) - set(people):
            raise InputError(f"{KEY}.clean_election_fund is a list of who wants the state to give to the Maine Clean Election Fund, like [\"taxpayer\"].")
        return who

    # ------------------------------------------------ income and deductions

    def subtractions(self, ret, fd, q, data, notes):
        """(Schedule 1S, {person: their column of the pension worksheet})"""
        F, s1, r, P = fd["f1040"], fd["s1"] or {}, data["pension"], {}
        S = {"1": self.government_interest(fd, q), "2": s1.get("1", 0), "3": F["6b"], "6": 0, "7": 0}
        taxed = {id(x): n for x, _, n in self.taxed_retirement(ret, F)}
        totals = {who: {"counts": 0, "military": 0, "benefits": D(0)} for who in fd["people"]}
        for i, x in enumerate(ret["retirement_income"], 1):
            name, code = f"retirement_income #{i}", str(x["code"]).upper()
            if code == "G" or x["kind"] == "ira" and id(x) not in taxed:
                continue
            kind, mine, n = x.get("maine_kind"), totals[x["owner"]], taxed.get(id(x), 0)
            if x["kind"] == "ira" and code != "4":
                kind = "pension"
            elif kind not in KINDS:
                raise InputError(f"{name}: maine_kind is missing. It's one of these: {'; '.join(f'{k} ({v})' for k, v in KINDS.items())}.")
            if kind == "railroad":
                S["3"] += n
                mine["benefits"] += money(x["box1"])
            elif kind == "military":
                mine["military"] += n
            elif kind == "military_survivor":
                S["6"] += n
            if kind == "mainepers" and n:
                already = share(x, "maine_already_taxed", name, n, "It's box 2a less box 16 of the 1099-R from MainePERS: their own contributions that Maine already taxed.")
                S["7"] += already
                n -= already
            if kind not in ("pension", "mainepers") or not n:
                continue
            if code == "1":
                notes.append(f"{name} pays the extra 10% federal tax for taking money out early, so Maine gives no pension deduction for it.")
                continue
            if fd["people"][x["owner"]]["_born"] > date(data["year"] - r["age"], 1, 1):
                n -= share(x, "maine_early", name, n, f"How much was paid before they turned {r['age']}, and wasn't one of a series of equal payments for life? Maine doesn't take that part off.")
            mine["counts"] += n
        for x in ret["ssa_1099"]:
            totals[x["owner"]]["benefits"] += money(x["box5"])
        for who, x in totals.items():
            if x["counts"] or x["military"]:
                P[who] = pension(x["counts"], max(0, dollars(x["benefits"])), x["military"], F["11a"], fd["status"], data)
        S["4"] = sum(p["P10"] for p in P.values())
        S["5"] = self.amount(q, "military_pay_outside_maine", "It's active duty pay for service outside Maine under written orders, if it's in W-2 box 1.")
        if S["5"] > dollars(sum((self.wages(fd, who) for who in fd["people"]), D(0))):
            raise InputError(f"{KEY}.military_pay_outside_maine is more than all the wages.")
        S["8"] = self.college_savings(q, F["11a"], fd["status"], data)
        S["27"] = sum(S.values())
        return S, P

    def college_savings(self, q, agi, status, data):
        r, saved = data["college_savings"], {}
        if agi > by_status(r["income"], status):
            return 0
        rows = q.get("college_savings")
        if not isinstance(rows, list):
            raise InputError(f"{KEY}.college_savings is missing. What did they put into 529 plans, in any state? [{{\"beneficiary\": \"Ana Sample\", \"amount\": 1000}}]. Use [] if nothing.")
        for x in rows:
            who = " ".join(str(x.get("beneficiary") or "").lower().split())
            if not who:
                raise InputError(f"{KEY}.college_savings: beneficiary is missing. Maine has a limit for each one.")
            saved[who] = saved.get(who, 0) + dollars(money(x.get("amount"), f"{KEY}.college_savings"))
        return sum(min(n, r["each"]) for n in saved.values())

    def deduction(self, fd, data, notes):
        """(Schedule 2, does Maine itemize, the deduction before the phaseout)"""
        status, sa = fd["status"], fd["sa"] or {}
        cutoff = date.fromisoformat(fd["data"]["born_before_for_65"])
        standard = by_status(data["standard_deduction"], status) + sum((p["_born"] < cutoff) + bool(p["blind"]) for p in fd["people"].values()) * by_status(data["extra_deduction"], status)
        if not sa.get("17"):
            return {}, False, standard
        S = {"1": sa["17"], "2a": sa.get("5e", 0), "2d": sa.get("4", 0), "3b": sa.get("5b", 0), "3c": sa.get("5c", 0), "5": data["itemized_most"]}
        S["2f"], S["3e"] = S["2a"] + S["2d"], S["3b"] + S["3c"]
        S["4"] = S["1"] - S["2f"] + S["3e"]
        S["6"] = min(S["4"], S["5"])
        S["7"] = S["2d"] + S["6"]
        if S["7"] <= standard:
            return {}, False, standard
        if not fd["itemized"]:
            notes.append(f"Maine only lets people itemize if they itemize on the federal return. Theirs takes the standard deduction, and so does Maine's: ${standard:,}. Itemizing would be ${S['7']:,} in Maine. It could be worth itemizing on both, so work out the total tax each way.")
            return {}, False, standard
        return S, True, S["7"]

    # ------------------------------------------------ Schedule A

    def dependents(self, fd, income, data):
        if not fd["deps"]:
            return {}
        young = sum(age_at_end(d["_born"], data["year"]) < data["dependent_credit"]["young_age"] for d in fd["deps"])
        W = dependent_credit(len(fd["deps"]) - young, young, income, fd["status"], data)
        return W if W["11"] else {}

    def child_care(self, fd, q, data):
        credit, r = (fd["s3"] or {}).get("2", 0), data["child_care"]
        if not credit:
            return {}
        cost = sum(p["expenses"] for p in fd["care"]["people"])
        x = q.get("star_5_child_care")
        if not isinstance(x, dict):
            raise InputError(f"{KEY}.star_5_child_care is missing. Did a child care program have Maine's Star 5 quality certificate? {{\"program\": \"Example Day Care\", \"certificate\": \"123\", \"expenses\": 2000}}, or {{}} if not.")
        star = 0
        if x:
            if not x.get("program") or not x.get("certificate"):
                raise InputError(f"{KEY}.star_5_child_care: program and certificate are needed. The program can say what its certificate number is.")
            star = share(x, "expenses", f"{KEY}.star_5_child_care", cost, "It's what they paid that program, out of the costs on federal Form 2441.")
        W = {"1": cost, "1a": cost - star, "1a star": star, "1b": ratio(cost - star, cost), "1b star": ratio(star, cost), "2": credit}
        W["2a"], W["2a star"] = dollars(credit * W["1b"]), dollars(credit * W["1b star"])
        W["3"], W["3 star"] = percent(W["2a"], r["percent"]), percent(W["2a star"], r["star_5_percent"])
        W["4"] = W["3"] + W["3 star"]
        W["5"] = min(W["4"], r["refundable"])
        W["6"] = W["4"] - W["5"]
        if star:
            W["program"] = f"{x['program']} {x['certificate']}"
        return W if W["4"] else {}

    def adult_care(self, ret, fd, q, data):
        rows, r = q.get("adult_care"), data["adult_care"]
        if not isinstance(rows, list):
            raise InputError(f"{KEY}.adult_care is missing. Did they pay for adult day care, hospice or respite care for a disabled adult who lived with them? [{{\"first\": \"Rosa\", \"last\": \"Sample\", \"expenses\": 2000}}]. Leave out what's on federal Form 2441. Use [] if none.")
        if len(rows) > 2:
            raise Unsupported("Maine's worksheet for adult dependent care has room for two people. More need a statement that this skill doesn't make.")
        out = []
        for i, x in enumerate(rows, 1):
            if not x.get("first") or not x.get("last"):
                raise InputError(f"{KEY}.adult_care #{i}: first and last are needed.")
            same = lambda p: [str(p[k]).lower().strip() for k in ("first", "last")] == [str(x[k]).lower().strip() for k in ("first", "last")]
            who = "spouse" if "spouse" in fd["people"] and same(fd["people"]["spouse"]) else next((f"dependent {n}" for n, d in enumerate(fd["deps"], 1) if same(d)), "")
            p = fd["people"]["spouse"] if who == "spouse" else fd["deps"][int(who.split()[1]) - 1] if who else None
            if p and age_at_end(p["_born"], data["year"]) < r["least_age"]:
                raise InputError(f"{KEY}.adult_care: {x['first']} isn't {r['least_age']} yet, so this credit doesn't count their care.")
            cost = dollars(money(x.get("expenses"), f"{KEY}.adult_care #{i} expenses"))
            if cost:
                out.append({"who": who, "first": x["first"], "last": x["last"], "cost": cost})
        if not out:
            return {}
        return dict(adult_care_credit(sum(x["cost"] for x in out), len(out), fd["f1040"]["11a"], data), people=out)

    def earned_income(self, ret, fd, data, notes):
        """(the worksheet, the pro forma federal one for workers under 25)"""
        r, credit = data["earned_income"], fd["f1040"]["27a"]
        if credit:
            children = bool(fd["eic"]["children"])
            return {"1": credit, "2" if children else "3": percent(credit, r["percent"] if children else r["no_children_percent"])}, {}
        W = self.without_the_age_rule(ret, fd, data)
        credit = W.get("11", W.get("6", 0))
        if not credit:
            return {}, {}
        ages = [age_at_end(p["_born"], data["year"]) for p in fd["people"].values()]
        if not any(r["least_age"] <= age < r["under_age"] for age in ages):
            if max(ages) >= r["under_age"]:
                notes.append(f"Maine's worksheet says its earned income credit is for people \"at least age 18\" without children, which would include someone over 64 (about ${percent(credit, r['no_children_percent']):,} here). The law (36 M.R.S. 5219-S) only adds people from 18 to 24, so it's left out. Ask Maine Revenue Services before claiming it.")
            return {}, {}
        return {"1": credit, "3": percent(credit, r["no_children_percent"])}, W

    def without_the_age_rule(self, ret, fd, data):
        """Federal EIC Worksheet A or B for people without children, as if their age didn't matter."""
        F, people, e, status = fd["f1040"], fd["people"], fd["data"]["eitc"], fd["status"]
        first, last = date.fromisoformat(e["childless_born_after"]), date.fromisoformat(e["childless_born_before"])
        earned, limit = fd["earned"], by_status(e["limits"], status)[0]
        if (any(first < p["_born"] < last for p in people.values()) or fd["investment"] > e["investment_income_limit"] or earned < 1 or max(F["11a"], earned) >= limit or not ret["main_home_in_us_over_half_year"]
                or ret.get("married_but_lived_apart") or status != "mfj" and (fd["claimed"] or ret["eitc"]["qualifying_child_of_another"]) or engine.eic_children(ret, fd["deps"], people, data["year"])):
            return {}
        table = engine.eic_table(earned, 0, status, fd["data"])
        again = engine.eic_table(F["11a"], 0, status, fd["data"]) if F["11a"] != earned and F["11a"] >= by_status(e["phaseout_starts"], status)[0] else None
        credit = table if again is None else min(table, again)
        if not fd["sc"]:
            return {"1": earned, "2": table, "3": F["11a"], **({} if again is None else {"5": again}), "6": credit}
        W = {"1a": sum(x["3"] for x in fd["se"].values()), "1d": sum(x["13"] for x in fd["se"].values()), "2c": sum(c["31"] for c in fd["sc"] if c["owner"] not in fd["se"])}
        W["1e"] = W["1a"] - W["1d"]
        W["4a"] = earned - W["1e"] - W["2c"]
        W.update({"4b": earned, "7": table, "8": F["11a"], **({} if again is None else {"10": again}), "11": credit})
        return W

    def earnings(self, fd, who):
        """One person's wages and profit, less half of the self-employment tax."""
        se = (fd["se"] or {}).get(who)
        return dollars(self.wages(fd, who)) + sum(c["31"] for c in fd["sc"] if c["owner"] == who) - (se["13"] if se else 0)

    def student_loans(self, fd, q, data, notes):
        """{person: their worksheet}"""
        r, out = data["student_loan"], {}
        earned = {who: self.earnings(fd, who) for who in fd["people"]}
        if max(earned.values()) < r["earned"]:
            return out
        why = ("Did they make payments on loans for their own college degree? {\"taxpayer\": {\"degree\": \"bachelor\", \"graduated\": \"2015-05-10\", \"school_state\": \"ME\", \"paid\": 3000, \"carried_in\": 0, \"credit_before\": 0, \"first_claim\": true}}.")
        for who, x in self.people_in(q, "student_loans", fd["people"], why).items():
            name = f"{KEY}.student_loans.{who}"
            if not x:
                continue
            if not isinstance(x, dict):
                raise InputError(f"{name}: {why}")
            if x.get("degree") not in DEGREES:
                raise InputError(f"{name}: degree is missing. It's one of these: {', '.join(DEGREES)}.")
            graduated = day(x.get("graduated"), f"{name}: graduated")
            if not r["degree_after"] < graduated.year <= data["year"]:
                raise InputError(f"{name}: graduated has to be after {r['degree_after']}, and no later than {data['year']}. A degree from before that doesn't count, so leave them out.")
            if len(str(x.get("school_state") or "")) != 2:
                raise InputError(f"{name}: school_state is missing. It's the two letters of the state or country the college is in.")
            flag(x, "first_claim", name)
            paid, carried, before = (self.amount(x, f"student_loans.{who}.{k}", say) for k, say in (("paid", "It's what they paid the lender themselves in the year."), ("carried_in", "It's the unused educational opportunity tax credit from 2015 to 2021."),
                                                                                                 ("credit_before", "It's all the student loan repayment credit they've had from Maine in earlier years.")))
            if earned[who] < r["earned"]:
                notes.append(f"The {who} earned less than ${r['earned']:,}, so Maine gives them no student loan credit for {data['year']}.")
                continue
            W = {"1": earned[who], "2": paid, "3": carried, "4": paid + carried}
            W["5"] = max(0, min(W["4"], r["most"], r["lifetime"] - before))
            if W["5"]:
                out[who] = dict(W, about=dict(x, _graduated=graduated))
        return out

    # ------------------------------------------------ Schedule PTFC/STFC

    def fairness(self, ret, fd, q, L, data, notes):
        F, status, people, kids, r = fd["f1040"], fd["status"], fd["people"], L["13a"], data["property_tax_credit"]
        cutoff = date.fromisoformat(r["born_by_65"])
        old = any(p["_born"] <= cutoff for p in people.values())
        railroad = sum((money(x["box1"]) - money(x.get("rolled_over")) for x in ret["retirement_income"] if x.get("maine_kind") == "railroad"), D(0))
        taxed = sum(n for x, _, n in self.taxed_retirement(ret, F) if x.get("maine_kind") == "railroad")
        T = {"2a": F["9"], "2b": F["6a"] - F["6b"] + max(0, dollars(railroad) - taxed), "2c": F["2a"], "2d": max(0, -F["7a"]) + max(0, -(fd["s1"] or {}).get("3", 0))}
        T["3"] = sum(T.values())
        base = benefit_base(kids, old, status, data)

        def helps(income):
            return percent(max(0, income), r["income_percent"]) < base, sales_tax_credit(income, kids, status, data) > 0 and L["13"] == len(people)
        if any(helps(T["3"])):
            ssi = self.amount(q, "ssi", "It's Supplemental Security Income they got in the year. It isn't on any tax form.")
            T["2b"], T["3"] = T["2b"] + ssi, T["3"] + ssi
        by_home, by_sales = helps(T["3"])
        if L["13"] < len(people) and sales_tax_credit(T["3"], kids, status, data) and status == "mfj":
            notes.append("One of them can be claimed as a dependent on someone else's return, and Maine's law (36 M.R.S. 5213-A) gives no sales tax fairness credit to someone who can be. The credit is left out.")
        if by_home:
            home = self.home(q)
            if home["tax"] or home["rent"]:
                T.update(property_tax_credit(T["3"], home, kids, old, status, data))
                if T["16"]:
                    T.update(old=old, home=home)
                    if not old and any(p["_born"] == date(cutoff.year + 1, 1, 1) for p in people.values()):
                        notes.append(f"Someone born on January 1, {cutoff.year + 1} is 65 for the deduction. Maine's property tax fairness credit asks for 65 \"during the tax year\", so they're counted as 64 there. The credit could be bigger, so ask Maine Revenue Services.")
                else:
                    T = {k: T[k] for k in ("2a", "2b", "2c", "2d", "3")}
        if by_sales:
            T["17"] = sales_tax_credit(T["3"], kids, status, data)
        return T if T.get("16") or T.get("17") else {}

    def home(self, q):
        x = q.get("home")
        if not isinstance(x, dict):
            raise InputError(f"{KEY}.home is missing. {HOME}")
        if not x:
            return {"tax": 0, "rent": 0, "utilities": 0, "veteran": False}
        out = {"tax": self.amount(x, "home.property_tax", HOME), "rent": self.amount(x, "home.rent", HOME), "utilities": 0, "included": False, "landlord": "", "address": x.get("address") or "",
               "veteran": flag(x, "veteran_100_percent", f"{KEY}.home")}
        if out["rent"]:
            out["included"] = flag(x, "rent_includes_utilities", f"{KEY}.home")
            if not x.get("landlord"):
                raise InputError(f"{KEY}.home.landlord is missing. Maine asks for the landlord's name and phone number.")
            out["landlord"] = x["landlord"]
            if out["included"]:
                if "utilities" not in x:
                    raise InputError(f"{KEY}.home.utilities is missing. How much of the rent was for heat, utilities and furniture? Use null if nobody knows.")
                out["utilities"] = None if x["utilities"] is None else self.amount(x, "home.utilities", "")
                if (out["utilities"] or 0) > out["rent"]:
                    raise InputError(f"{KEY}.home.utilities is more than the rent.")
        return out

    # ------------------------------------------------ the forms

    def forms(self, ret, fd, st, private, folder):
        L, S1S, P, A, CC, AC, E, T, people, a, data = (*(st[k] for k in ("L", "S1S", "P", "A", "CC", "AC", "E", "T")), fd["people"], ret["address"], st["data"])
        q, you, sp, names = ret[KEY], people["taxpayer"], people.get("spouse"), couple(people)
        digits = {who: anyone_ssn(who, private) for who in people}
        head = {"names": names, "ssn": digits["taxpayer"]}
        dates = {"dob": you["_born"].strftime("%m %d %Y"), "sp_dob": sp["_born"].strftime("%m %d %Y") if sp else ""}

        def lines(form, x):
            return {k: x[k] for k in LABELS[form] if x.get(k) or k in ALWAYS.get(form, ()) and k in x}

        def form(name, key, values):
            return name, self.fill(folder, st, key, capitals(values))[:PAGES[key]]

        cutoff, clean = date.fromisoformat(fd["data"]["born_before_for_65"]), self.clean_election(q, people)
        v = {**lines("Form 1040ME", L), **head, "first": you["first"], "mi": you.get("middle_initial"), "last": surname(you), "street": f"{a['street']} Apt {a['apt']}" if a.get("apt") else a["street"], "city": a["city"], "state": a["state"], "zip": a["zip"], fd["status"]: True,
             "resident": True, "died": str(ret["spouse_death_year"]) if fd["status"] == "qss" else "", "old": you["_born"] < cutoff, "blind": you["blind"], "standard": not st["itemized"], "itemized": st["itemized"], "17a": st["federal_itemized"], "clean": "taxpayer" in clean,
             "farming": bool(q.get("commercial_farming_or_fishing")), "designee_no": True, "job": you.get("occupation"), "email": you.get("email"), "13": str(L["13"]), "13a": str(L["13a"])}
        phone = "".join(c for c in str(you.get("phone") or "") if c.isdigit())[-10:]
        if len(phone) == 10:
            v.update(area=phone[:3], phone=f"{phone[3:6]}-{phone[6:]}")
        if sp:
            v.update({"sp_first": sp["first"], "sp_mi": sp.get("middle_initial"), "sp_last": surname(sp), "sp_ssn": digits["spouse"], "sp_old": sp["_born"] < cutoff, "sp_blind": sp["blind"], "sp_clean": "spouse" in clean, "sp_job": sp.get("occupation")})
        if 0 < st["refund"] <= data["direct_deposit_most"]:
            v.update({k: x for k, x in self.bank_values(private).items() if k != "deposit"})
        out = [form("Form 1040ME", "1040me", v)]
        if T:
            v = {**lines("Schedule PTFC/STFC", T), **head, **dates}
            if T.get("16"):
                home = T["home"]
                v.update({"address": home["address"], "landlord": home["landlord"], "7_yes": T["old"], "7_no": not T["old"], "10a_yes": True, "14_yes": home["veteran"], "14_no": not home["veteran"], "14a": T["14a"]})
                if home["rent"]:
                    v.update({"5b_yes": home["included"], "5b_no": not home["included"], "5c": T["5c"]})
            out.append(form("Schedule PTFC/STFC", "schedule-ptfc", v))
        if L["15a"]:
            out.append(form("Schedule 1A", "schedule-1a", {**lines("Schedule 1A", st["S1A"]), **head}))
        if L["15b"]:
            v = {**lines("Schedule 1S", S1S), **head, "4_military": any(p["P9"] for p in P.values())}
            for who, p in P.items():
                v.update({f"{k}{' spouse' * (who == 'spouse')}": x for k, x in p.items() if k != "P6"})
                if "P6" in p:
                    at = 6 if who == "spouse" else 1
                    v.update({f"digit{at + i}": c for i, c in enumerate(str(p["P6"]).replace(".", ""))})
                    r = data["pension"]["phaseout"]
                    start = by_status(r["start"], fd["status"])
                    v.update({"w1": str(L["14"]), "w2": str(start), "w3": str(L["14"] - start), "w4": str(r["range"]), "w5": str(p["P6"])})
            out.append(form("Schedule 1S", "schedule-1s", v))
        if st["itemized"]:
            out.append(form("Schedule 2", "schedule-2", {**lines("Schedule 2", st["S2"]), **head}))
        if A["9"] or A["21"]:
            out.append(form("Schedule A", "schedule-a", {**lines("Schedule A", A), **head}))
        if st["DC"]:
            v = {**lines("Dependent Exemption Tax Credit Worksheet", st["DC"]), **head}
            for i, d in enumerate(fd["deps"], 1):
                v.update({f"d{i}_first": d["first"], f"d{i}_last": surname(d), f"d{i}_dob": d["_born"].strftime("%m/%d/%Y")})
            out.append(form("Dependent Exemption Tax Credit Worksheet", "dependent-credit", v))
        if CC:
            v = {**lines("Child Care Credit Worksheet", CC), **head, "program": CC.get("program"), "1b": in_cells(CC["1b"]), "1b star": in_cells(CC["1b star"])}
            out.append(form("Child Care Credit Worksheet", "child-care", v))
        if AC:
            v = {**lines("Adult Dependent Care Credit Worksheet", AC), **head, "4": f".{AC['4']}"}
            for i, x in enumerate(AC["people"], 1):
                v.update({f"p{i}_first": x["first"], f"p{i}_last": x["last"], f"p{i}_cost": x["cost"], f"p{i}_ssn": anyone_ssn(x["who"], private) if x["who"] else ""})
            out.append(form("Adult Dependent Care Credit Worksheet", "adult-care", v))
        if E:
            out.append(form("Earned Income Tax Credit Worksheet", "earned-income", {**lines("Earned Income Tax Credit Worksheet", E), **head, **dates}))
        if st["pro_forma"]:
            letter = "B" if "11" in st["pro_forma"] else "A"
            rows = [(f"Line {k}. {label}", x) for k, (label, x) in st["sheets"][f"Pro forma EIC Worksheet {letter}"].items()]
            number = ssn(digits["taxpayer"]) or "______________________"
            out.append((f"pro forma EIC Worksheet {letter}", make_pdf([
                para(f"Pro forma federal Worksheet {letter}, {ret['tax_year']} EIC, line 27a", H1), para(f"{full_name(you)}{' and ' + full_name(sp) if sp else ''}. Social Security number: {number}"),
                para("For line 1 of Maine's Earned Income Tax Credit Worksheet. It's worked out as if the federal credit started at age 18 instead of 25. There are no qualifying children.", SMALL), money_table(rows)], "Enclose with Form 1040ME.")))
        for who, x in st["SL"].items():
            about = x["about"]
            v = {**lines("Student Loan Worksheet", x), "name": full_name(people[who]), "ssn": digits[who], "graduated": about["_graduated"].strftime("%m/%d/%Y"), "school_state": about["school_state"], about["degree"]: True}
            out.append(form(f"Student Loan Worksheet ({given(people[who])})", "student-loan", v))
        return out

    def filing(self, ret, fd, st, private):
        L, S1S, data = st["L"], st["S1S"], st["data"]
        write, attach = [], []
        if any(not x["who"] or not anyone_ssn(x["who"], private) for x in st["AC"].get("people", ())):
            write.append("Write each person's Social Security number on the Adult Dependent Care Credit Worksheet, line 1.")
        if L["25a"]:
            attach.append("Add a copy of every W-2 and 1099 that shows Maine tax withheld.")
        if S1S["4"] or S1S["7"]:
            attach.append("Add a copy of every 1099-R, because Maine takes that income off.")
        if any(x["about"]["first_claim"] for x in st["SL"].values()):
            attach.append("Add proof for the student loan credit, because it's the first time: the whole college transcript, papers that show what the loans were for, and proof of the payments.")
        if st["T"].get("14a"):
            attach.append("Add the VA Rating Decision Letter or VA Benefit Summary Letter that shows 100% permanent and total disability.")
        return {"print": "Use white letter paper, one side only, at full size. Maine doesn't take photocopies, so mail the pages you printed and keep a copy.", "sign": "Form 1040ME, page 3",
                "ssn_where": "Use digits only, no dashes. They go on page 1 of Form 1040ME for each of you, and at the top of page 3 and of every schedule and worksheet.", "bank_where": "on Form 1040ME, page 3" if 0 < st["refund"] <= data["direct_deposit_most"] else "",
                "write": write, "attach": attach, "stack": "Don't staple or tape anything.",
                "pay": "You can pay online at revenue.maine.gov. Or put a check or money order in the envelope, made out to \"Treasurer, State of Maine\", with your full name, address and phone number on it. Don't staple it, and don't send cash.",
                "address": data["mail"]["with_payment" if st["owed"] else "no_payment"], "online": "You can file this return online for free instead, in the Maine Tax Portal at revenue.maine.gov."}
