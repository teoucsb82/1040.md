"""Minnesota, full-year residents: Form M1 and its schedules."""
from datetime import date
from decimal import Decimal as D, ROUND_HALF_UP
from itertools import product
from xml.sax.saxutils import escape

from reportlab.platypus import Spacer

import pdfkit
from common import InputError, Unsupported, by_status, dollars, flag, money
from names import anyone_ssn, child_ssn, full_name, given, provider_id, surname
from states.base import FEDERAL_COPY, State, line_sheets, percent, under, up_to

KEY = "minnesota"
FIVE = D("0.00001")
COSTS = ("classes", "tutoring", "materials", "instrument", "transportation")       # Schedule M1ED lines 2 to 6
WHO_WAS_PAID = {"classes": "class", "tutoring": "tutor", "instrument": "instrument_kind", "transportation": "bus_company"}
LABELS = {
    "Form M1": {"1": "Federal adjusted gross income", "2": "Additions", "3": "Lines 1 and 2", "4": "Itemized or standard deduction", "5": "Exemptions", "6": "State tax refund", "7": "Subtractions", "8": "Total subtractions",
                "9": "Minnesota taxable income", "10": "Tax", "12": "Lines 10 and 11", "13": "Tax for full-year residents", "14b": "Child tax credit payments to pay back", "15": "Tax before credits", "16": "Nonrefundable credits", "17": "Tax after credits",
                "18": "Nongame Wildlife Fund", "19": "Total tax and gift", "20": "Minnesota tax withheld", "21": "Estimated and extension payments", "22": "Refundable credits", "23": "Total payments", "24": "Refund", "26": "Amount you owe"},
    "Schedule M1W": {"1": "Withheld on W-2s", "2": "Withheld on 1099s", "4": "Total withheld"},
    "Schedule M1M": {"1": "Other states' bond interest", "2": "Dividends from other states' bonds", "10": "Total additions", "11": "Charity gifts without itemizing", "12": "Social Security", "13": "K-12 school costs", "14": "US government interest",
                     "15": "529 plan contributions", "16": "Age 65 or disabled", "17": "Railroad retirement", "20": "Active duty military pay", "21": "National Guard and Reserve pay", "23": "Organ donor costs", "25": "Military retirement pay",
                     "29": "Public pension", "40": "Total subtractions"},
    "Schedule M1SA": {"1": "Medical and dental", "4": "Medical deduction", "5": "Real estate tax", "6": "Personal property tax", "8": "Property tax, up to the limit", "11": "Mortgage interest on Form 1098", "12": "Other mortgage interest and points",
                      "15": "Cash gifts to charity", "16": "Other gifts to charity", "18": "Gifts to charity", "20": "Job expenses", "23": "Job expenses that count", "25": "Total", "26": "Limit for high incomes", "27": "Minnesota itemized deductions"},
    "Schedule M1C": {"1": "Marriage credit", "2": "Long-term care insurance credit", "4": "Past military service credit", "7": "529 plan credit", "9": "Student loan credit", "19": "Total nonrefundable credits"},
    "Schedule M1REF": {"1": "Child and dependent care credit", "2": "Child and working family credits", "3": "K-12 education credit", "4": "Renter's credit", "14": "Total refundable credits"},
    "Schedule M1CWFC": {"2": "Earned income", "4": "Working family credit", "5": "Credit for older children", "8": "Child tax credit", "9": "Credits before the income limit", "14": "Taken off for income", "15": "Credits", "24": "Credit after the minimum",
                        "25": "Paid early", "26": "Credit left", "27": "To pay back"},
    "Schedule M1CD": {"1": "Care costs that count", "4": "Amount the credit is based on", "7": "Credit before the income limit", "8": "Most at this income", "9": "Credit"},
    "Schedule M1ED": {"8": "School costs", "9": "Computers and software", "10": "Total costs", "11": "75% of costs", "12": "Limit", "13": "Credit"},
    "Schedule M1RENT": {"5": "Income", "9": "Subtractions", "10": "Household income", "11": "Rent paid", "12": "17% of rent", "13": "Credit from the table", "14": "Paid by Medical Assistance", "17": "Credit"},
    "Schedule M1MA": {"5a": "Your income", "5b": "Spouse's income", "6": "The smaller one", "7": "Taxable income", "8": "Credit from the table", "19": "Credit"},
    "Schedule M1529": {"1": "Contributions", "2": "Withdrawals", "3": "Net contributions", "4": "Subtraction", "5": "Credit"},
    "Schedule M1LTI": {"1a": "Your premiums", "1b": "Spouse's premiums", "9": "Credit"},
    "Schedule M1R": {"3": "Starting amount", "7": "Benefits that aren't taxed", "9": "Income", "13": "Subtraction"},
    "Schedule M1QPEN": {"1": "Public pensions", "4": "Income", "9": "Taken off for income", "10": "Subtraction"},
    "Schedule M1SLC": {"5a": "Your payments over 10% of income", "5b": "Spouse's payments over 10% of income", "13a": "Your credit", "13b": "Spouse's credit", "15b": "Credit"},
}
SHEETS = {"Form M1": "L", "Schedule M1W": "W", "Schedule M1M": "M", "Schedule M1SA": "SA", "Schedule M1C": "C", "Schedule M1REF": "REF", "Schedule M1CWFC": "CWFC", "Schedule M1CD": "CD", "Schedule M1ED": "ED", "Schedule M1RENT": "RENT",
          "Schedule M1MA": "MA", "Schedule M1529": "E529", "Schedule M1LTI": "LTI", "Schedule M1R": "R", "Schedule M1QPEN": "QPEN", "Schedule M1SLC": "SLC"}


def boxes(names, prefix="", suffix=""):
    """{line: box} for boxes named after their line."""
    return {k: f"{prefix}{k}{suffix}" for k in names.split()}


def _maps():
    m = {"m1": {
        "first": "yourfirstnameandinitial", "last": "LastName", "ssn": "YourSocialSecurityNumber", "dob": "YourDateofBirth", "sp_first": "SpousesFirstNameandInitial", "sp_last": "Spouseslastname", "sp_ssn": "SpousesSocialSecurityNumber", "sp_dob": "spousesdateofbirth",
        "street": "CurrentHomeAddress", "moved": "checkhereifanewaddress/Yes", "city": "city", "state": "state", "zip": "zipcode", "county": "county", "single": "checkifsingle/Yes", "mfj": "checkifmarriedfilingjoint/Yes", "hoh": "checkifheadofhousehold/Yes",
        "qss": "checkifqualifyingwidower/Yes", "party": "Yourcode", "sp_party": "Spousecode", "A": "wages, salaries, tips", "B": "irapensionsannuities", "C": "unemployment", "D": "FAGI", "E": "SS benefits", "F": "taxabke SS benefits",
        **boxes("1 2 3 4 5 6 7 8 9 10 11 12 13 14a 14b 15 16 17 18 19 20 21 22 23 24 26 27", "m1line"), "checking": "checkifchecking/Yes", "savings": "checkifsavings/Yes", "routing": "Routingnumber", "account": "AccountNumber",
        "phone": "Taxpayersdaytimephone", "email": "Youremailaddress"}}
    m["m1w"] = {"first": "Your First Name and Initial", "last": "Last Name", "ssn": "Your Social Security Number", "sp_first": "If a Joint Return Spouses First Name and Initial", "sp_last": "Spouses Last Name", "sp_ssn": "Spouses Social Security Number", "1": "1", "2": "2", "4": "4"}
    for kind, end in (("w", ""), ("p", "_2")):
        m["m1w"].update({f"{kind}{i}_{k}": f"{c}{i}{end}" for i in range(1, 6) for k, c in (("who", "a"), ("id", "b"), ("wages", "c"), ("tax", "d"))})
    m["m1m"] = {"first": "YourFirstNameandInitial", "last": "LastName", "ssn": "YourSocialSecurityNumber", "pupils": "nameandgradeofeachchild", **boxes("1 2 10 11 12 13 14 15 16 17 20 21 23 25 29 40", "M1Mline")}
    m["m1sa"] = {"first": "YourFirstNameandInitial", "last": "LastName", "ssn": "YourSocialSecurityNumber", **boxes("1 2 3 4 5 6 7 8 10 11 12 14 15 16 18 20 21 22 23 25 26 27", "M1SAline")}
    m["m1c"] = {"first": "YourFirstNameandInitial", "last": "yourlastname", "ssn": "YourSocialSecurityNumber", **boxes("1 2 4 7 9 19", "m1cline")}
    m["m1ref"] = {"first": "YourFirstNameandInitial", "last": "Lastname", "ssn": "SSN", **boxes("1 1a 2 2a 2b 3 3a 4 14", "M1REFline")}
    m["m1dqc"] = {"first": "Your First Name and Initial", "last": "Last Name", "ssn": "Social Security Number"}
    for c in "abc":
        m["m1dqc"].update({f"{c}{n}": f"{c}{n}" + ("/On" if n in (6, 8, 9, 10, 11) else "") for n in range(1, 12)})
    m["m1dqc"]["a11"] = "Check the box if they are a qualifying older child a11/On"
    m["m1cwfc"] = {"first": "Your First Name and Initial", "last": "Last Name", "ssn": "Your Social Security Number", "got_advance": "reconciliation/Yes", "A": "a", "B": "b", "C": "c", **boxes(" ".join(map(str, range(1, 28))))}
    del m["m1cwfc"]["16"]
    m["m1cd"] = {"first": "YourFirstNameandInitial", "last": "LastName", "ssn": "SocialSecurityNumber", "newborn": "claimingcreditforchildborn2025/Yes", "newborns": "claimingcreditmorethanonechild/Yes", **boxes("1 2 3 4 5 6 7 8 9", "m1cdline"), **boxes(" ".join(map(str, range(14, 33))), "m1cdline")}
    for i in (1, 2):
        m["m1cd"].update({f"p{i}_name": f"Name{i}", f"p{i}_address": f"provideraddress{i}", f"p{i}_id": f"SSN{i}", f"p{i}_paid": f"amountpaid{i}", f"q{i}_name": f"qualifyingperson{i}", f"q{i}_born": f"birthdate{i}", f"q{i}_ssn": f"SSNorFEIN{i}", f"q{i}_paid": f"expenses{i}"})
    m["m1ed"] = {"first": "firstnameandinitial", "last": "lastname", "ssn": "SocialSecuritynumber", "children": "numberofqualifyingchildren", "1": "m1edline1", **boxes("8 9 10 11 12 13", "m1edline"),
                 "a_name": "1stchild'sname", "b_name": "2ndchildname", "c_name": "3rdchildname", "class": "line8organization", "tutor": "line9instructornamesandtypeofclass", "instrument_kind": "line11typeandcostofinstrument", "bus_company": "line12transportationprovider"}
    for c, nth in (("a", "1st"), ("b", "2nd"), ("c", "3rd")):
        m["m1ed"].update({f"{c}_ssn": f"{nth}childSocialSecuritynumber", f"{c}_grade": f"{nth}childgrade", f"{c}_born": f"{nth}childDOB", f"{c}_school": f"{nth}childtypeofschool"})
        for line, name in (("2", "m1edline7{}"), ("3", "m1edline8{}"), ("4", "m1edline 9{}"), ("5", "m1edline 10{}"), ("6", "m1edline 11{}"), ("7", "m1edline12{}")):       # the names are five lines off, and some have a space
            m["m1ed"][f"{line}{c}"] = name.format(f"{nth}child")
    m["m1ed"].update({"3c": "m1edline 83rdchild", "4b": "m1edline92ndchild", "5b": "m1edline102ndchild", "5c": "m1edline103rdchild", "6b": "m1edline112ndchild", "6c": "m1edline113rdchild"})
    m["m1rent"] = {"first": "Your First Name and Initial", "last": "Last Name", "ssn": "Your Social Security Number", "medical": "amount on line a/Yes", "over_income": "total rent greater than line 1/Yes", "older": "65 or older/Yes", "disabled": "disabled/Yes",
                   **{f"other{i}": f"a{i}" for i in (1, 2, 3)}, **{f"other{i}_amount": f"b{i}" for i in (1, 2, 3)}, **boxes("1 3 5 6 7 9 10 11 12 13 14 15 16 17")}
    m["m1ma"] = {"first": "YourFirstNameandInitial", "last": "LastName", "ssn": "SocialSecurityNumber", "sp_first": "SpousesFirstNameandInitial", "sp_last": "LastName2", "sp_ssn": "SocialSecurityNumber2",
                 **boxes("1a 1b 2a 2b 3a 3b 4a 4b 5a 5b 7 8 9 11 12 13 14 15 16 17 18 19", "M1MAline"), "6": "M1MAline6b"}
    m["m1529"] = {"first": "yourfirstname", "last": "yourlastname", "ssn": "socialsecuritynumber", "rest": "Totalamountofcontributionsfromseparatesheetifany", **boxes("1 2 3 4 5", "M1529line")}
    for i in range(1, 6):
        end = f"_{i}" if i > 1 else ""
        m["m1529"].update({f"plan{i}": f"Trustee{end}", f"amount{i}": f"Amount{end}"})
    m["m1lti"] = {"first": "Your first name and initial", "last": "Last name", "ssn": "Social Security number", "insured1": "name of insured 1", "company1": "insurance co", "insured2": "name of insured 2", "company2": "insurance co 2", **boxes("1a 1b 2a 2b 3a 3b 4a 4b 5a 5b 6a 6b 8a 8b 9")}
    m["m1r"] = {"first": "YourFirstNameandInitial", "last": "LastName", "ssn": "SocialSecurityNumber", **boxes("1 2 3 5a 5b 5 6a 6b 6 7 8 9a 9b 9 10 11 12 13", "M1Rline")}
    m["m1qpen"] = {"first": "Your First Name and Initial", "last": "Last Name", "ssn": "Social Security Number", "payer": "Your Pension Administrator", "qualified": "Qualified pension plan/Yes", "basic": "basic member/Yes", "converted": "basic to coordinated/Yes",
                   **boxes("1 2 3 4 5 6 7 9 10"), "8_whole": "8a", "8": "8b"}
    m["m1slc"] = {"first": "YourFirstNameandInitial", "last": "LastName", "ssn": "SocialSecurityNumber", "sp_first": "SpousesFirstNameandInitial", "sp_last": "LastName_2", "sp_ssn": "SocialSecurityNumber_2",
                  **boxes("1a 1b 2a 2b 3a 3b 4a 4b 5a 5b 6a 6b 7a 8a 8b 9a 9b 10a 10b 11a 11b 13a 13b 14a 14b 15b", "M1SLCline"), "7b": "M1SLCline7n"}
    m["m1ue"] = {"first": "yourfirstnameandinitial", "last": "lastname", "ssn": "yourssn", "4": "M1UEline4", "6": "M1UEline6a", "8": "M1UEline8a", "9": "M1UEline9a", "10": "M1UEline10"}
    return m


MAPS = _maps()


# ---------------------------------------------------------------- worksheets

def schedule_tax(income, status, data):
    """The rate schedules. Exact."""
    return next(D(b["base"]) + (D(income) - b["over"]) * D(b["percent"]) / 100 for b in reversed(data["brackets"]["mfj" if status == "qss" else status]) if income > b["over"])


def tax(income, status, data):
    """The printed table, worked out at the middle of each row, and the rate schedules above it."""
    t = data["tax_table"]
    if income <= 0:
        return 0
    if income >= t["below"]:
        return dollars(schedule_tax(income, status, data))
    first = under(t["first_rows"], income, None)
    return first if first is not None else dollars(schedule_tax(income // t["step"] * t["step"] + D(t["step"]) / 2, status, data))


def income_cut(amount, agi, data):
    """What high incomes lose from their deductions."""
    r = data["deduction_limit"]
    if agi <= r["over"]:
        return 0
    if agi > r["most_over"]:
        return percent(amount, r["most_percent"])
    cut = percent(min(agi, r["second_over"]) - r["over"], r["percent"]) + percent(max(0, agi - r["second_over"]), r["second_percent"])
    return min(cut, percent(amount, r["most_percent"]))


def standard_deduction(status, boxes, agi, earned, data):
    """earned is for someone who can be claimed as a dependent, and None for everyone else."""
    r, extra = data["dependent_deduction"], boxes * by_status(data["age_or_blind"], "mfj" if status == "qss" else status)
    whole = data["standard_deduction"]["mfj" if status == "qss" else status] + extra
    if earned is not None:
        whole = min(earned + r["add"] if earned > r["earned_over"] else r["least"], r["most"] + extra)
    return whole - income_cut(whole, agi, data)


def exemptions(dependents, agi, status, data):
    r = data["exemption"]
    whole, over = dependents * r["each"], agi - r["over"]["mfj" if status == "qss" else status]
    if over > r["gone_after"]:
        return 0
    return whole - percent(whole, r["percent"] * -(-max(0, over) // r["step"]))


def itemized(sa, job, agi, data):
    """Schedule M1SA, from the federal schedule's lines and what each job cost them."""
    r, base = data["itemized"], max(0, agi)
    A = {"1": sa["1"], "2": base, "3": percent(base, r["medical_floor_percent"]), "5": sa["5b"], "6": sa["5c"], "11": sa["8a"], "12": sa["8c"], "15": min(sa["11"], percent(base, r["cash_gifts_percent"])), "16": sa["12"], "20": job, "21": base,
         "22": percent(base, r["job_floor_percent"])}
    A["4"], A["7"] = max(0, A["1"] - A["3"]), A["5"] + A["6"]
    A["8"] = A["10"] = min(A["7"], r["property_tax_cap"])
    A["14"], A["18"], A["23"] = A["11"] + A["12"], A["15"] + A["16"], max(0, A["20"] - A["22"])
    A["25"] = A["4"] + A["10"] + A["14"] + A["18"] + A["23"]
    A["26"] = income_cut(A["25"] - A["4"], agi, data)
    A["27"] = A["25"] - A["26"]
    return A


def social_security(F, agi, adjustments, status, railroad, data):
    """The worksheet for Schedule M1M line 12. adjustments is Schedule 1 line 26 less line 21. railroad is the part of line 6b already taken off on line 17."""
    r, joint = data["social_security"], "mfj" if status == "qss" else status
    over = agi - by_status(r["full_below"], joint)
    if over <= 0:
        return F["6b"]
    simple = F["6b"] - percent(F["6b"], min(-(-over // r["step"]), r["most_steps"]) * r["percent"])
    income = max(0, F["9"] - F["6b"] + dollars(D(F["6a"]) / 2) + F["2a"] - max(0, adjustments))
    other = max(0, by_status(r["other_most"], joint) - percent(max(0, income - by_status(r["other_over"], joint)), r["other_percent"]))
    return max(min(other, max(0, F["6b"] - railroad)), simple - railroad, 0)


def public_pension(paid, agi, status, data):
    """Schedule M1QPEN from line 1."""
    r, joint = data["public_pension"], "mfj" if status == "qss" else status
    L = {"1": paid, "2": by_status(r["most"], joint), "4": agi, "5": by_status(r["over"], joint)}
    L["3"], cut = min(L["1"], L["2"]), 0
    if agi > L["5"]:
        L["6"] = agi - L["5"]
        L["7"] = -(-L["6"] // r["step"])
        cut = L["7"] * r["percent"]
        L["8"], L["9"] = cut, percent(L["3"], cut)
    L["10"] = max(0, L["3"] - percent(L["3"], cut))
    return L


def age_subtraction(status, qualified, older, disability_pay, agi, benefits, taxed, railroad_benefits, railroad_pension, data, railroad_taxed=0):
    """Schedule M1R, or {} when they don't qualify. qualified is how many are 65 or disabled, and older how many are 65."""
    r, joint = data["age_subtraction"], status == "mfj"
    who = "one" if not joint else "joint_both" if qualified == 2 else "joint_one"
    L = {"1": by_status(r["base"], status), "2": 0 if older else disability_pay, "5a": benefits, "5b": taxed, "5": benefits - taxed, "6a": railroad_benefits, "6b": railroad_pension, "6": railroad_benefits + railroad_pension, "9a": agi, "9b": railroad_taxed}
    L["3"] = L["1"] if older else min(L["1"], L["2"])
    L["7"], L["9"], L["10"] = L["5"] + L["6"], L["9a"] - L["9b"], r["income_over"][who]
    L["8"] = L["3"] - L["7"]
    if not qualified or L["9"] >= r["income_below"][who] or L["7"] >= by_status(r["benefits_below"], status) or L["8"] <= 0:
        return {}
    L["11"] = max(0, L["9"] - L["10"])
    L["12"] = percent(L["11"], r["percent"])
    L["13"] = max(0, L["8"] - L["12"])
    return L


def college_credit(saved, agi, status, data):
    """The worksheet for Schedule M1529 line 5. saved is line 3."""
    r = data["college_savings"]
    _, start, over, rate = next(x for x in by_status(r["credit"], status) if x[0] is None or agi <= x[0])
    return max(0, min(percent(saved, r["credit_percent"]), start - percent(agi - over, rate) if rate else start))


def marriage_credit(smaller, taxable, line10, data):
    """Schedule M1MA lines 8 to 19. credit is the answer."""
    r = data["marriage_credit"]
    if smaller < r["income_from"] or taxable < r["taxable_from"]:
        return {"credit": 0}
    if smaller < r["table_below"]:
        row = next(x for x in reversed(r["rows"]) if smaller >= x[0])[1:]
        found = row[min((taxable - r["columns_from"]) // r["column_width"], len(row) - 1)]
        return {"8": found, "credit": found}
    L = {"9": smaller, "11": smaller - r["half_deduction"], "13": taxable}
    L["12"], L["14"], L["15"] = dollars(schedule_tax(L["11"], "single", data)), L["11"], L["13"] - L["11"]
    if L["15"] <= 0:
        return {"credit": 0}
    L["16"], L["17"] = dollars(schedule_tax(L["15"], "single", data)), line10
    L["18"] = L["12"] + L["16"]
    L["19"] = L["credit"] = max(0, min(L["17"] - L["18"], r["most"]))
    return L


def renters_table(income, rent, data):
    """Schedule M1RENT line 13. income is line 10 and rent line 12. The printed table is this at the middle of each cell, and there's a worksheet for more rent."""
    r = data["renters_credit"]
    if income >= r["income_rows"][-1]:
        return 0
    share, rate, most = next(x[1:] for x in r["rates"] if income < x[0])
    if rent >= r["table_below"]:
        return max(0, min(percent(rent - percent(income, share), rate), most))
    i = next(i for i, x in enumerate(r["income_rows"]) if x > income)
    own = D(r["income_rows"][i - 1] + r["income_rows"][i]) / 2 * D(share) / 100
    return max(0, min(percent(rent // r["rent_step"] * r["rent_step"] + D(r["rent_step"]) / 2 - own, rate), most))


def care_rate(agi, data):
    r = data["care_credit"]["rates"]
    return max(r["least"], r["percent"] - max(0, -(-(agi - r["over"]) // r["step"])))


def school_subtraction(children, computer, used, left, credit_computer, data):
    """The most that fits under each child's limit. children is [(grade, costs that could go to the credit, tuition)]. used is computer costs the credit took,
    and left is what the credit didn't use, or None when there's no credit."""
    r = data["school_subtraction"]
    room, tuition, costs = 0, 0, 0
    for grade, cost, tuition_paid in children:
        limit = r["grade_6"] if grade <= 6 else r["grade_12"]
        first = min(limit, tuition_paid)
        tuition, room, costs = tuition + first, room + limit - first, costs + min(limit - first, cost)
    if left is None:
        return tuition + costs + min(r["computer"], computer, room - costs)
    from_children = min(left, costs)
    return tuition + from_children + min(min(left - from_children, credit_computer) + min(r["computer"], computer - used), room - from_children)


def capitals(values):
    """The booklet wants capital letters, no dashes in numbers, and nothing at all where a line is zero."""
    out = {}
    for k, x in values.items():
        if x is None or x == "" or (type(x) is int and x == 0):
            continue
        out[k] = "".join(c for c in x if c.isdigit()) if isinstance(x, str) and k.endswith("ssn") else x.upper() if isinstance(x, str) else x
    return out


def statement(title, who, rows, number):
    """A page for what doesn't fit on a schedule. rows is [(text, amount)]."""
    return pdfkit.make_pdf([pdfkit.para(escape(title), pdfkit.H1), pdfkit.para(escape(who) + (f", {number}" if number else ""), pdfkit.ROW), Spacer(1, 8), pdfkit.money_table([(escape(text), x) for text, x in rows])], "Mail this page with your Minnesota return.")


class Minnesota(State):
    CODE, NAME, KEY, AGENCY = "MN", "Minnesota", KEY, "Minnesota Department of Revenue"
    SAME_TAX = ("MI", "ND")
    MAPS = MAPS
    WRITE = str
    WANTS_EMPLOYER_IDS = False      # it wants the employer's Minnesota number
    OPTIONAL = ("extension_payment", "own_newborn", "us_government_dividends")

    # ------------------------------------------------ income

    def bonds(self, ret):
        """Schedule M1M lines 1 and 2: (bonds, funds). A fund counts in full unless nearly all of it is from Minnesota."""
        direct = funds = D(0)
        for x, name, taxed in self.other_bonds(ret, "It's the part from Minnesota and its cities, counties and schools, or from a US territory."):
            whole = money(x["amount"])
            if flag(x, "minnesota_fund", name):
                funds += taxed if whole - taxed >= whole * D("0.95") else whole
            else:
                direct += taxed
        return dollars(direct), dollars(funds)

    def retirement(self, ret, F):
        """({kind: dollars}, {person: taxed, without the railroad}, [public pensions])"""
        kinds, taxed, public = {"military": 0, "railroad": 0}, {}, []
        for x, name, part in self.taxed_retirement(ret, F):
            kind = x.get("minnesota_kind")
            if kind not in ("military", "railroad", "public", "other"):
                raise InputError(f"{name}: minnesota_kind is missing. Say what it is: military for US military retirement or a survivor benefit from it, railroad for railroad retirement, public for a government pension, or other.")
            if kind != "railroad":
                taxed[x["owner"]] = taxed.get(x["owner"], 0) + part
            if kind in kinds:
                kinds[kind] += part
            if kind == "public":
                member = x.get("minnesota_member")
                if member not in ("basic", "coordinated", "converted"):
                    raise InputError(f"{name}: minnesota_member is missing. It's basic if no Social Security tax was paid on that job, coordinated if it was, or converted if they switched from basic to coordinated along the way.")
                if member == "converted":
                    months = x.get("minnesota_member_months")
                    if not isinstance(months, list) or len(months) != 2 or any(type(n) is not int for n in months) or not 0 <= months[0] <= months[1] or not months[1]:
                        raise InputError(f"{name}: minnesota_member_months is missing. Give the months as a basic member and the months in all, like [48, 384]. The pension plan has them.")
                    part = dollars(part * (D(months[0]) / months[1]).quantize(FIVE, ROUND_HALF_UP))
                if member != "coordinated" and part:
                    public.append((x["payer"], member, part))
        return kinds, taxed, public

    def benefits(self, ret, F, ask):
        """({person: Social Security}, railroad benefits), from box 5. ask is whether it matters which is which."""
        own, railroad = {}, D(0)
        for i, x in enumerate(ret["ssa_1099"], 1):
            if flag(x, "minnesota_railroad", f"ssa_1099 #{i}") if ask or "minnesota_railroad" in x else False:
                railroad += money(x["box5"])
            else:
                own[x["owner"]] = own.get(x["owner"], D(0)) + money(x["box5"])
        return own, railroad

    def earnings(self, fd, who, form_se=False):
        """Wages plus self-employment, less half the self-employment tax. With form_se, self-employment only counts from Schedule SE."""
        se = fd["se"].get(who, {})
        own = se.get("3", 0) if form_se else sum(c["31"] for c in fd["sc"] if c["owner"] == who)
        return dollars(self.wages(fd, who)), own - se.get("13", 0)

    # ------------------------------------------------ children

    def children(self, ret, fd):
        """(rows for Schedule M1DQC, the ones who count for the credits)"""
        from engine import eic_children
        year, asked = ret["tax_year"], ret.get("eitc")
        kids = eic_children(ret if isinstance(asked, dict) else {"eitc": {"other_children": []}}, fd["deps"], fd["people"], year)
        rows = []
        for c in fd["deps"] + [k for k in kids if not any(k is d for d in fd["deps"])]:
            counts, months = any(c is k for k in kids), c.get("months_lived_with_you")
            if type(months) is not int or not 0 <= months <= 12 or (counts and months < 7):
                raise InputError(f"{c['first']}: months_lived_with_you is missing. Minnesota asks how many months of {year} each person lived with them, from 0 to 12. More than half the year but under 7 months counts as 7, and a baby born in {year} is 12.")
            young = year - c["_born"].year < 18
            rows.append({"who": c, "dependent": any(c is d for d in fd["deps"]), "months": months, "child": counts and young, "older": counts and not young, "student": counts and not young and c["_student_rule"], "disabled": counts and c["disabled"]})
        return rows, [r for r in rows if r["child"] or r["older"]]

    def family_credit(self, ret, fd, q, kids, data):
        """Schedule M1CWFC, or {} when there's nothing to claim or settle."""
        r, F, people, status = data["family_credit"], fd["f1040"], fd["people"], fd["status"]
        L, agi, earned, start = {}, F["11a"], max(0, fd["earned"]), by_status(r["over"], fd["status"])
        claimed = fd["claimed"] and status != "mfj"         # section 32 doesn't ask a joint return
        advance = q.get("advance_payments")
        if not isinstance(advance, dict):
            raise InputError(f"{KEY}.advance_payments is missing. Did they get part of their 2025 child tax credit early, in payments during 2025? Use {{}} if not. The state's Summary Letter has the numbers.")
        most = r["older"][-1] + (len(fd["deps"]) + 3) * r["child"] + percent(r["earned_most"], r["earned_percent"])
        if not isinstance(ret.get("eitc"), dict) and not claimed and max(agi, earned) - start < D(most) * 100 / r["percent"]:
            raise InputError("eitc is missing. Minnesota's child and working family credits need the same answers as the federal earned income credit: qualifying_child_of_another, and other_children for children who lived with them but aren't dependents here.")
        asked = ret.get("eitc") or {}
        may = not claimed and fd["investment"] + F["2a"] <= r["investment_most"] and isinstance(ret.get("eitc"), dict) and (status == "mfj" or not flag(asked, "qualifying_child_of_another", "eitc"))
        if may and not kids:
            first, last = date.fromisoformat(r["childless_born_after"]), date.fromisoformat(r["childless_born_before"])
            may = ret["main_home_in_us_over_half_year"] and any(first < p["_born"] < last for p in people.values())
        if may:
            older, young = sum(k["older"] for k in kids), sum(k["child"] for k in kids)
            L = {"1": agi, "2": earned, "3": min(earned, r["earned_most"]), "5": r["older"][min(older, len(r["older"]) - 1)], "7": young, "8": young * r["child"], "10": max(agi, earned), "11": start}
            L["4"] = percent(L["3"], r["earned_percent"])
            L["6"] = L["4"] + L["5"]
            L["9"] = L["15"] = L["6"] + L["8"]
            if L["10"] >= start:
                rate = r["percent_older_only"] if L["5"] and not L["8"] else r["percent"]
                L["12"], L["13"] = L["10"] - start, f"0.{rate:02d}"
                L["14"] = percent(L["12"], rate)
                L["15"] = max(0, L["9"] - L["14"])
        if advance:
            got, base, before = (self.amount(advance, f"advance_payments.{k}", why) for k, why in (("received", "It's the total they were paid early, on the state's Summary Letter."), ("minimum_base", "It's line B on the Summary Letter, from last year's Schedule M1CWFC."),
                                                                                                  ("children_last_year", "It's how many children were on line 7 of last year's Schedule M1CWFC.")))
            if not base or not before:
                raise InputError(f"{KEY}.advance_payments: minimum_base and children_last_year can't be 0 for someone who got early payments. The state's Summary Letter has both.")
            L = L or {"15": 0, "7": 0}
            share = (D(L.get("8", 0)) / L["9"]).quantize(FIVE, ROUND_HALF_UP) if L.get("9") else D(0)
            L.update({"A": got, "B": base, "C": before, "17": f"{share:.5f}" if share else "", "18": dollars(L["15"] * share)})
            L["19"], L["20"] = L["15"] - L["18"], base if L["15"] else 0
            same = min(D(1), (D(L["7"]) / before).quantize(FIVE, ROUND_HALF_UP))
            L["21"], L["22"] = f"{same:.5f}" if same else "", dollars(L["20"] * same)
            L["23"] = max(L["18"], L["22"]) if L["20"] else 0
            L["24"], L["25"] = L["19"] + L["23"], got
            L["26"], L["27"] = max(0, L["24"] - got), max(0, got - L["24"])
        elif not L.get("15"):
            return {}
        L["credit"] = L.get("26", L["15"])
        return L

    def care_credit(self, ret, fd, q, data):
        """Schedule M1CD, or {}. A baby born in the year counts as cared for, even if nobody was paid."""
        r, agi, care, people = data["care_credit"], fd["f1040"]["11a"], fd["care"], fd["people"]
        if agi >= r["income_below"][1]:
            return {}
        babies = [d for d in fd["deps"] if d["_born"].year == ret["tax_year"] and d["qualifying_child"] and d["lived_with_you_over_half_year"]]
        if babies and not flag(q, "own_newborn", KEY):
            babies = []
        own = care["lines"] if care else {}
        cared = [p for p in care["people"]] if care else []
        extra = [b for b in babies if not any(p["who"] == f"dependent {fd['deps'].index(b) + 1}" for p in cared)]
        ours = {f"dependent {fd['deps'].index(b) + 1}" for b in babies}
        count = len(cared) + (0 if "12" in own else len(extra))
        if not count or agi >= r["income_below"][min(count, 2) - 1]:
            return {}
        n = min(count, 2) - 1
        L = {"1": own.get("3", 0), "5": agi}
        if care:
            L["2"], L["3"] = own["4"], own["5"]
        else:
            each = {who: max(0, sum(self.earnings(fd, who))) for who in people}
            L["2"] = each["taxpayer"]
            L["3"] = each.get("spouse", L["2"])
        L["4"], people_shown = min(L["1"], L["2"], L["3"]), list(cared)
        if babies and "12" not in own:
            most = r["newborn"] if len(babies) == 1 else r["newborns"]
            paid = sum(p["expenses"] for p in cared if p["who"] in ours)
            if paid < r["newborn"] * len(babies) or min(L["2"], L["3"]) < r["newborn"]:
                both = L["2"] + (L["3"] if "spouse" in people else 0)
                rest = min(sum(p["expenses"] for p in cared if p["who"] not in ours), L["2"], L["3"])
                with_baby = min(min(both, most) + rest, r["newborns"])
                if with_baby > L["4"]:
                    L["4"], L["newborns" if len(babies) > 1 else "newborn"] = with_baby, True
        rate = care_rate(agi, data)
        L["6"], L["7"] = f"0.{rate}", percent(L["4"], rate)
        L["9"] = L["7"]
        if agi > r["limit_over"]:
            L["8"] = max(0, r["limit"][n] - percent(agi - r["limit_over"], r["limit_percent"]))
            L["9"] = min(L["7"], L["8"])
        if not L["9"]:
            return {}
        if "12" in own:
            L.update({str(int(k) + 2): own[k] for k in ("12", "13", "15", "16", "17", "18", "19", "20", "21")})
            L.update({"16": -own["14"], "25": own["23"], "26": 0, "27": own["25"], "28": own["27"], "29": own["28"], "30": own["29"], "31": own["30"], "32": own["31"]})
        L.update(count=count, people=people_shown + ([{"who": f"dependent {fd['deps'].index(b) + 1}", "first": b["first"], "last": b["last"], "_born": b["_born"], "expenses": 0} for b in extra] if "12" not in own else []))
        return L

    def school(self, fd, q, kids, data):
        """(Schedule M1ED or {}, the subtraction, the children)"""
        x, agi = q.get("school"), fd["f1040"]["11a"]
        if not isinstance(x, dict):
            raise InputError(f"{KEY}.school is missing. Ask what they spent on school for children in kindergarten to grade 12: supplies, tutoring, music lessons, instruments, buses, tuition, computers. Use {{}} if nothing.")
        if not x:
            return {}, 0, []
        r, pupils, seen = data["school_credit"], [], set()
        for i, c in enumerate(x.get("children") or [], 1):
            name = f"{KEY}.school child #{i}"
            at = next((n for n in range(len(fd["deps"])) if c.get("who") == f"dependent {n + 1}"), None)
            if at is None or at in seen:
                raise InputError(f"{name}: who must be dependent 1 (the first one in dependents), and each child is listed once.")
            seen.add(at)
            grade = 0 if str(c.get("grade")).upper() == "K" else int(c["grade"]) if str(c.get("grade")).isdigit() else None
            if grade is None or grade > 12:
                raise InputError(f"{name}: grade must be \"K\" or \"1\" to \"12\", the grade the costs were for.")
            if c.get("school") not in ("public", "private", "home"):
                raise InputError(f"{name}: school must be public, private or home.")
            paid = {k: self.amount(c, f"school child #{i}.{k}", "Ask about each kind of school cost.") for k in (*COSTS, "tuition")}
            for k, text in WHO_WAS_PAID.items():
                if paid[k] and not c.get(text):
                    raise InputError(f"{name}: {text} is missing. Schedule M1ED asks who was paid, or what it was, for {k}.")
            who = fd["deps"][at]
            if any(paid.values()) and not (who["qualifying_child"] and who["lived_with_you_over_half_year"]):
                raise Unsupported(f"{who['first']} isn't their child or didn't live with them for more than half the year, so Minnesota's school breaks need a closer look.")
            pupils.append({**c, "at": at, "level": grade, "paid": paid, "cost": sum(paid[k] for k in COSTS), "_who": who, "counts": any(k["who"] is who for k in kids)})
        for n, d in enumerate(fd["deps"]):
            if n not in seen and d["qualifying_child"] and 7 <= fd["data"]["year"] - d["_born"].year <= 16:
                raise InputError(f"{KEY}.school: {d['first']} isn't listed. Include every child in kindergarten to grade 12, with zeros if nothing was spent, because the limits depend on how many there are.")
        computer = self.amount(x, "school.computer", "It's for home computers and educational software, for the whole family.")
        mine = [p for p in pupils if p["counts"]]
        number, E = len(mine), {}
        limits = r["income_below"]
        limit = limits[min(number, len(limits)) - 1] + max(0, number - len(limits)) * r["income_each_more"] if number else 0
        costs = [(p["level"], p["cost"], p["paid"]["tuition"]) for p in pupils]
        if number and agi < limit:
            E = {"1": agi, "8": sum(p["cost"] for p in mine), "9": min(computer, r["computer"]), "12": number * r["each"], "children": number}
            if agi > r["limit_over"]:
                E["12"] -= percent(agi - r["limit_over"], r["limit_percent_one"] if number == 1 else r["limit_percent_more"])
            E["10"] = E["8"] + E["9"]
            E["11"] = percent(E["10"], r["percent"])
            E["13"] = max(0, min(E["11"], E["12"]))
        if not E.get("13"):
            return {}, school_subtraction(costs, computer, 0, None, 0, data), pupils
        left = max(0, E["10"] - dollars(E["13"] * D(data["school_subtraction"]["credit_factor"]))) if E["12"] < E["11"] else 0
        return E, school_subtraction(costs, computer, E["9"], left, E["9"], data), pupils

    # ------------------------------------------------ other credits

    def rent(self, fd, q, data, older):
        """Schedule M1RENT, or {}."""
        x, F, r = q.get("rent"), fd["f1040"], data["renters_credit"]
        if not isinstance(x, dict):
            raise InputError(f"{KEY}.rent is missing. Did they rent their home in 2025? The landlord gives each renter a Certificate of Rent Paid (CRP). Use {{}} if they didn't rent.")
        if not x or fd["claimed"]:
            return {}
        if flag(x, "unusual", f"{KEY}.rent"):
            raise Unsupported("Renter's credit: their situation needs a closer look at the Schedule M1RENT instructions, so this skill stops.")
        papers = x.get("certificates") or []
        if not papers:
            raise InputError(f"{KEY}.rent.certificates is missing. It needs one entry for each Certificate of Rent Paid.")
        disabled = flag(x, "disabled", f"{KEY}.rent") or any(p["blind"] for p in fd["people"].values())
        paid = sum(self.amount(c, "rent.certificates.rent", "It's line 3 of the Certificate of Rent Paid.") for c in papers)
        medical = sum(self.amount(c, "rent.certificates.medical_assistance", "It's line A of the Certificate of Rent Paid.") for c in papers)
        L = {"1": F["11a"], "3": F["11a"], "5": F["11a"], "6": r["older_or_disabled"] if older or disabled else 0, "7": up_to(list(enumerate(r["dependents"])), len(fd["deps"]), r["dependents"][-1]), "11": paid, "older": bool(older), "disabled": disabled}
        L["9"] = L["6"] + L["7"]
        L["10"], L["12"] = max(0, L["5"] - L["9"]), percent(paid, r["rent_percent"])
        L["13"] = L["credit"] = renters_table(L["10"], L["12"], data) if paid else 0
        if not L["13"]:
            return {}
        if medical:
            if L["5"] < 0:
                raise Unsupported("Renter's credit: Medical Assistance paid part of the rent and income is below zero, which the form can't work out.")
            share = (D(L["5"]) / (L["5"] + medical)).quantize(FIVE, ROUND_HALF_UP)
            L.update({"medical": True, "14": medical, "15": L["5"] + medical, "16": f"{share:.5f}"})
            L["17"] = L["credit"] = dollars(L["13"] * share)
        if paid > F["11a"]:
            other = x.get("other_income")
            if not isinstance(other, list) or not other or any(not o.get("kind") for o in other):
                raise InputError(f"{KEY}.rent.other_income is missing. The rent is more than their income, so Minnesota asks what else paid for it: [{{\"kind\": \"Untaxed Social Security\", \"amount\": 9000}}].")
            if len(other) > 3:
                raise InputError(f"{KEY}.rent.other_income: the form has room for three kinds. Combine some.")
            L["over_income"] = True
            for i, o in enumerate(other, 1):
                L[f"other{i}"], L[f"other{i}_amount"] = o["kind"], self.amount(o, "rent.other_income.amount", "It's how much there was.")
        return L

    def savings(self, fd, q, data):
        """Schedule M1529 lines 1 to 3, or {}."""
        x = q.get("college_savings")
        if not isinstance(x, dict):
            raise InputError(f"{KEY}.college_savings is missing. Did they put money in a 529 plan, in any state? List the plans and what was withdrawn. Use {{}} if not.")
        if not x:
            return {}
        plans = x.get("plans") or []
        if not plans or any(not p.get("institution") for p in plans):
            raise InputError(f"{KEY}.college_savings.plans needs an institution and amount for each 529 plan.")
        L = {"plans": [(p["institution"], self.amount(p, "college_savings.plans.amount", "It's what they put in this year.")) for p in plans], "2": self.amount(x, "college_savings.withdrawn", "It's everything taken out this year from plans they own or paid into, without rollovers.")}
        L["1"] = sum(a for _, a in L["plans"])
        L["3"] = L["1"] - L["2"]
        return L if L["3"] > 0 else {}

    def long_term_care(self, q, people, A, data):
        """Schedule M1LTI, or {}. A is Schedule M1SA when they itemize."""
        x, r, L = self.people_in(q, "long_term_care", people, "Long-term care insurance with a lifetime benefit of $100,000 or more, like {\"taxpayer\": {\"company\": \"Example Mutual\", \"premiums\": 900, \"in_medical_expenses\": 900}}."), data["long_term_care"], {}
        for c, who in (("a", "taxpayer"), ("b", "spouse")):
            if who not in x:
                continue
            p = x[who]
            if not p.get("company"):
                raise InputError(f"{KEY}.long_term_care: company is missing for the {who}.")
            L[f"1{c}"] = self.amount(p, "long_term_care.premiums", "It's what they paid this year.")
            inside = self.amount(p, "long_term_care.in_medical_expenses", "It's the part of the premiums that's also in itemized_deductions.medical_expenses.")
            if A:
                L[f"2{c}"], L[f"3{c}"] = inside, dollars(D(A["4"]) / len(x))
                L[f"4{c}"] = min(L[f"2{c}"], L[f"3{c}"])
            L[f"5{c}"] = max(0, L[f"1{c}"] - L.get(f"4{c}", 0))
            L[f"6{c}"] = percent(L[f"5{c}"], r["percent"])
            L[f"8{c}"] = min(L[f"6{c}"], r["most"])
            L[f"company_{c}"] = p["company"]
        L["9"] = L.get("8a", 0) + L.get("8b", 0)
        return L if L["9"] else {}

    def student_loans(self, fd, q, data):
        """Schedule M1SLC, or {}."""
        people, r, agi = fd["people"], data["student_loan"], fd["f1040"]["11a"]
        x, L = self.people_in(q, "student_loans", people, "Payments on loans for their own college, like {\"taxpayer\": {\"paid\": 3000, \"interest\": 700, \"borrowed\": 25000}}."), {}
        if not x:
            return {}
        earned = {who: sum(self.earnings(fd, who, form_se=True)) for who in people}
        for c, who in (("a", "taxpayer"), ("b", "spouse")):
            if who not in x:
                continue
            why = "Payments an employer paid back tax-free don't count."
            L[f"1{c}"] = self.amount(x[who], "student_loans.paid", why)
            total = sum(earned.values())
            share = min(D(1), max(D(0), D(earned[who]) / total)) if total > 0 else D(0)
            L[f"2{c}"] = agi if len(people) == 1 else dollars(agi * share)
            L[f"3{c}"] = max(0, L[f"2{c}"] - r["income_over"])
            L[f"4{c}"] = percent(L[f"3{c}"], r["percent"])
            L[f"5{c}"], L[f"6{c}"] = max(0, L[f"1{c}"] - L[f"4{c}"]), max(0, earned[who])
            loan, L[f"9{c}"] = self.amount(x[who], "student_loans.borrowed", "It's the original amount of all their own college loans."), self.amount(x[who], "student_loans.interest", "It's box 1 of Form 1098-E.")
            if not L[f"5{c}"] or not L[f"6{c}"]:
                continue
            L[f"7{c}"] = min(loan, r["loan_most"])
            L[f"8{c}"] = percent(L[f"7{c}"], r["loan_percent"])
            L[f"10{c}"] = L[f"8{c}"] + L[f"9{c}"]
            L[f"11{c}"] = min(L[f"5{c}"], L[f"6{c}"], L[f"10{c}"])
            L[f"13{c}"] = L[f"14{c}"] = min(L[f"11{c}"], r["most"])
        L["15b"] = L.get("14a", 0) + L.get("14b", 0)
        return L if L["15b"] else {}

    # ------------------------------------------------ the return

    def compute(self, ret, fd, q, data, notes):
        F, people, status, s1 = fd["f1040"], fd["people"], fd["status"], fd["s1"] or {}
        agi, claimed, joint = F["11a"], fd["claimed"], status == "mfj"
        if not (q.get("county") or ret["address"].get("county")):
            raise InputError("address.county is missing. Form M1 asks which county they live in.")
        flag(q, "new_address", KEY)
        self.stop_on(q, other_adjustments="Something they have needs a line of Schedule M1M, M1MB or M1NC that this skill doesn't do yet.", other_credits="They have a Minnesota credit that this skill doesn't do yet.",
                     other_itemized_deductions="They have a deduction on Schedule M1SA that this skill doesn't do yet.")
        party = self.people_in(q, "campaign_fund", people, "$5 for political campaigns, which costs them nothing. The codes are in the reference page, like {\"taxpayer\": \"99\"}.")
        if any(str(x) not in data["campaign_codes"] for x in party.values()):
            raise InputError(f"{KEY}.campaign_fund must be one of {', '.join(data['campaign_codes'])}.")
        year = ret["tax_year"]
        older = sum(p["_born"] < date.fromisoformat(data["born_before_for_65"]) for p in people.values())
        blind = sum(p["blind"] for p in people.values())
        rows, kids = self.children(ret, fd)

        # what comes off income
        kinds, pensions, public = self.retirement(ret, F)
        pay = {who: self.wages(fd, who) for who in people}
        active = self.by_person(q, "active_duty_pay", people, "Federal active duty military pay in W-2 box 1, earned while living in Minnesota.")
        guard = self.by_person(q, "guard_pay", people, "Pay in W-2 box 1 from the Minnesota National Guard or the Reserves, for training or state active service.")
        disability = self.by_person(q, "disability_pay", people, "Taxed disability pay on a W-2 or 1099-R, for someone permanently and totally disabled.")
        for who in people:
            if active.get(who, 0) + guard.get(who, 0) <= dollars(pay[who]):
                continue
            if sum(money(q[k].get(who)) for k in ("active_duty_pay", "guard_pay")) <= pay[who]:
                guard[who] = dollars(pay[who]) - active[who]            # each was rounded up
            else:
                raise InputError(f"{KEY}: active_duty_pay and guard_pay add up to more than the {who}'s wages. The same pay only counts once.")
        ss_limit = by_status(data["social_security"]["full_below"], "mfj" if status == "qss" else status)
        qualified = [who for who, p in people.items() if p["_born"] < date.fromisoformat(data["born_before_for_65"]) or disability.get(who)]
        split = bool(ret["ssa_1099"]) and bool(agi > ss_limit or qualified and agi < max(data["age_subtraction"]["income_below"].values()))
        security, railroad = self.benefits(ret, F, split)
        total = sum(security.values()) + railroad
        rail_taxed = dollars(F["6b"] * railroad / total) if total else 0
        base = {"14": self.government_interest(fd, q), "20": sum(active.values()), "21": sum(guard.values()), "23": min(self.amount(q, "donor_costs", "It's travel, lodging and lost pay for a living organ donor in the family."), data["donor_limit"])}
        base["17"] = kinds["railroad"] + (rail_taxed if agi > ss_limit else 0)
        base["12"] = social_security(F, agi, s1.get("26", 0) - s1.get("21", 0), status, rail_taxed, data) if F["6b"] else 0
        R = age_subtraction(status, len(qualified), older, sum(disability.values()), agi, F["6a"] - dollars(railroad), F["6b"] - rail_taxed, dollars(railroad), kinds["railroad"], data, rail_taxed)
        base["16"] = R.get("13", 0)
        QPEN = public_pension(sum(x for *_, x in public), agi, status, data) if public else {}
        base["29"] = QPEN.get("10", 0)
        ED, base["13"], pupils = self.school(fd, q, kids, data)
        direct, funds = self.bonds(ret)
        add = {"1": direct, "2": funds, "10": direct + funds}

        # credits that don't depend on the tax
        CWFC, CD, RENT = self.family_credit(ret, fd, q, kids, data), self.care_credit(ret, fd, q, data), self.rent(fd, q, data, older)
        SLC, saved = self.student_loans(fd, q, data), self.savings(fd, q, data)
        served = q.get("past_military_service")
        if not isinstance(served, list) or set(served) - set(people) or len(set(served)) != len(served):
            raise InputError(f"{KEY}.past_military_service is missing. List who qualifies, like [\"taxpayer\"], or [].")
        r = data["past_service"]
        service = len(served) * max(0, r["each"] - percent(max(0, agi - r["over"]), r["percent"])) if agi < r["up_to"] else 0
        jobs = self.by_person(q, "job_expenses", people, "What they paid for work as an employee and weren't paid back for, like union dues, tools or uniforms.")
        REF = {"1": CD.get("9", 0), "1a": CD.get("count", 0), "2": CWFC.get("credit", 0), "3": ED.get("13", 0), "3a": ED.get("children", 0), "4": RENT.get("credit", 0)}
        if REF["2"]:
            REF.update({"2a": sum(k["child"] for k in kids), "2b": sum(k["older"] for k in kids)})
        REF["14"] = sum(REF[k] for k in "1234")
        saving = {"most": by_status(data["college_savings"]["most"], status)}
        MA = self.spouses(fd, active, guard, pensions, security, F["6b"] - rail_taxed) if joint else {}
        standard = standard_deduction(status, older + blind, agi, fd["earned"] if claimed else None, data)

        def attempt(itemize, save_credit, serve):
            """The tax for one set of choices."""
            A = itemized(fd["sa"], sum(jobs.values()), agi, data) if itemize else {}
            M = {**add, **base, "25": 0 if serve else kinds["military"]}
            if not itemize:
                g = data["gifts_without_itemizing"]
                M["11"] = percent(max(0, fd["sa"]["11"] + fd["sa"]["12"] - g["over"]), g["percent"])
            E = dict(saved)
            if saved and save_credit:
                E["5"] = college_credit(saved["3"], agi, status, data)
            elif saved:
                E["4"] = M["15"] = min(saved["3"], saving["most"])
            M["40"] = sum(M.get(k, 0) for k in ("11", "12", "13", "14", "15", "16", "17", "20", "21", "23", "25", "29"))
            L = {"1": agi, "2": M["10"], "3": agi + M["10"], "4": A["27"] if A else standard, "5": 0 if claimed else exemptions(len(fd["deps"]), agi, status, data), "6": s1.get("1", 0), "7": M["40"]}
            L["8"] = L["4"] + L["5"] + L["6"] + L["7"]
            L["9"] = max(0, L["3"] - L["8"])
            L["10"] = tax(L["9"], status, data)
            married = {**MA, "7": L["9"], **marriage_credit(MA["6"], L["9"], L["10"], data)} if MA else {}
            LTI = self.long_term_care(q, people, A, data)
            C = {"1": married.get("credit", 0), "2": LTI.get("9", 0), "4": service if serve else 0, "7": E.get("5", 0), "9": SLC.get("15b", 0)}
            C["19"] = sum(C.values())
            L["12"] = L["13"] = L["10"]
            L["14b"] = CWFC.get("27", 0)
            L["15"] = L["13"] + L["14b"]
            L["16"] = C["19"]
            L["17"] = max(0, L["15"] - L["16"])
            minimum = max(0, self.minimum_tax(ret, L, M, A, status, data) - L["10"])
            return {"L": L, "M": M, "SA": A, "E529": E if E.get("4") or E.get("5") else {}, "MA": married if C["1"] else {}, "LTI": LTI, "C": C if C["19"] else {}, "minimum": minimum, "cost": max(0, L["15"] + minimum - L["16"])}

        tries = [attempt(*x) for x in product((False, True), (False, True) if saved and not claimed else (False,), (False, True) if service else (False,))]
        best = min(tries, key=lambda x: x["cost"])
        if best["minimum"]:
            raise Unsupported("They owe Minnesota's alternative minimum tax (Schedule M1MT), which this skill doesn't fill in. It happens with high income and big mortgage interest or many dependents.")
        L = best["L"]
        L.update({"A": F["1z"], "B": F["4b"] + F["5b"], "C": s1.get("7", 0), "D": F["15"], "E": F["6a"], "F": F["6b"], "18": self.amount(q, "wildlife_gift", "It's a gift to the Nongame Wildlife Fund, out of the refund or on top of the tax."), "22": REF["14"]})
        L["19"] = L["17"] + L["18"]
        W = self.withholding(ret, fd)
        L["20"], L["21"] = W.get("4", 0), self.estimated(ret) + self.last_years_credit(q) + self.extension(q)
        L["23"] = L["20"] + L["21"] + L["22"]
        L["24"], L["26"] = max(0, L["23"] - L["19"]), max(0, L["19"] - L["23"])
        self.remarks(fd, q, best, tries, kinds, data, notes, year)
        out = {**best, "W": W, "CWFC": CWFC, "CD": CD, "ED": ED, "RENT": RENT, "R": R if R.get("13") else {}, "QPEN": QPEN if QPEN.get("10") else {}, "SLC": SLC, "REF": REF if REF["14"] else {}, "public": public, "pupils": pupils, "rows": rows, "jobs": jobs if best["SA"].get("20") else {}}
        for k in ("minimum", "cost"):
            del out[k]
        if not (out["M"]["10"] or out["M"]["40"]):
            out["M"] = {}
        out["M"] = {k: x for k, x in out["M"].items() if x}
        out = {k: x for k, x in out.items() if x or k not in SHEETS.values()}
        cover = [("Federal adjusted gross income (line 1)", L["1"]), ("Minnesota taxable income (line 9)", L["9"]), ("Tax (line 13)", L["13"])]
        cover += [(name, x) for name, x in (("Child tax credit payments to pay back (line 14b)", L["14b"]), ("Nonrefundable credits (line 16)", L["16"]), ("Wildlife gift (line 18)", L["18"]), ("Minnesota tax withheld (line 20)", L["20"]), ("Other payments (line 21)", L["21"]), ("Refundable credits (line 22)", L["22"])) if x]
        sheets = line_sheets(LABELS, {form: {k: x for k, x in out[key].items() if type(x) is int} for form, key in SHEETS.items() if key in out})
        return {**out, "refund": L["24"], "owed": L["26"], "cover": cover, "sheets": sheets}

    def spouses(self, fd, active, guard, pensions, security, taxed):
        """Schedule M1MA lines 1 to 6."""
        L, total = {}, sum(security.values())
        for c, who in (("a", "taxpayer"), ("b", "spouse")):
            wages, own = self.earnings(fd, who, form_se=True)
            L[f"1{c}"], L[f"2{c}"], L[f"3{c}"] = wages - active.get(who, 0) - guard.get(who, 0), own, pensions.get(who, 0)
            L[f"4{c}"] = dollars(taxed * security.get(who, D(0)) / total) if total else 0
        if total:
            L["4b"] = taxed - L["4a"]
        for c in "ab":
            L[f"5{c}"] = sum(L[f"{n}{c}"] for n in range(1, 5))
        L["6"] = max(0, min(L["5a"], L["5b"]))
        return L

    def minimum_tax(self, ret, L, M, A, status, data):
        """Schedule M1MT line 27, only to see whether it's more than the regular tax."""
        r, joint = data["minimum_tax"], "mfj" if status == "qss" else status
        private = dollars(sum((money(x.get("private_activity")) for x in ret["tax_exempt_interest"]), D(0)))
        income = L["1"] + max(private, M["10"]) - sum(A.get(k, 0) for k in ("4", "18", "23")) - L["6"] - sum(M.get(k, 0) for k in ("11", "12", "14", "17", "20", "21", "23", "25", "29"))
        kept = max(0, by_status(r["exemption"], joint) - percent(max(0, income - by_status(r["over"], joint)), r["exemption_percent"]))
        return percent(max(0, income - kept), r["percent"])

    def withholding(self, ret, fd):
        """Schedule M1W. Each row is rounded, and the totals add up the rows."""
        W = {"w": [(w["owner"], w["employer"], dollars(wages), dollars(held)) for w, wages, held in self.w2s(fd) if dollars(held)],
             "p": [(who, payer, income, dollars(held)) for _, who, payer, income, held in self.payers(ret, fd["people"]) if dollars(held)]}
        W["1"], W["2"] = (sum(x[3] for x in W[k]) for k in "wp")
        W["4"] = W["1"] + W["2"]
        return W if W["4"] else {}

    def remarks(self, fd, q, best, tries, kinds, data, notes, year):
        for employer, code in self.withheld_elsewhere(fd):
            notes.append(f"{employer} withheld {code} tax. {code} doesn't tax wages of people who live in Minnesota. File with {code} to get it back.")
        if best["SA"] and not fd["itemized"]:
            notes.append("The Minnesota return itemizes, though the federal one takes the standard deduction. Minnesota allows that, and it costs less.")
        if best["C"].get("7"):
            notes.append("The 529 plan contributions are claimed as a credit, because it's worth more than taking them off income.")
        if best["C"].get("4") and kinds["military"]:
            notes.append("The past military service credit is claimed instead of taking the military pension off income. Only one is allowed, and the credit is worth more here.")
        if best["L"]["26"] >= data["underpayment_note_from"]:
            notes.append("Minnesota may add a penalty for paying too little during the year (Schedule M15). Line 27 is left blank, so the state will bill it if it applies.")
        notes.append(f"Two Minnesota forms are separate from this return. Homeowners, and people who own a mobile home on a rented lot, may get a property tax refund with Form M1PR. "
                     f"Anyone who bought more than ${data['use_tax_note_over']:,} of taxable things in {year} without paying sales tax files Form UT1.")

    # ------------------------------------------------ the forms

    def forms(self, ret, fd, st, private, folder):
        L, people, q, year = st["L"], fd["people"], ret[KEY], ret["tax_year"]
        who = self.person_values(ret, fd, private)
        name, me, out, extra = " and ".join(full_name(p) for p in people.values()), private.get("taxpayer_ssn"), [], []

        def add(title, form, values, most=1):
            box = MAPS[form]
            low = {"m1ed": "1", "m1cd": "5"}.get(form)      # these two want a loss in parentheses
            if low and values[low] < 0:
                values = {**values, low: f"({-values[low]})"}
            v = {**{k: x for k, x in who.items() if k in box and k in ("first", "last", "ssn", "sp_first", "sp_last", "sp_ssn")}, **{k: x for k, x in values.items() if k in box}}
            made = self.fill(folder, st, form, capitals(v))[:most]
            if out and out[-1][0] == title:
                out[-1][1].extend(made)
            else:
                out.append((title, made))

        a, party = ret["address"], q["campaign_fund"]
        phone = "".join(c for c in str(people["taxpayer"].get("phone") or "") if c.isdigit())
        add("Form M1", "m1", {**who, **L, "street": " ".join(x for x in (a["street"], a.get("apt") and (a["apt"] if not str(a["apt"])[0].isdigit() else f"Apt {a['apt']}")) if x), "moved": q["new_address"], "phone": phone if len(phone) == 10 else "",
                              "party": str(party.get("taxpayer") or ""), "sp_party": str(party.get("spouse") or ""), **({k: x for k, x in self.bank_values(private).items() if k != "deposit"} if st["refund"] else {})}, 2)
        if "W" in st:
            v = dict(st["W"])
            for kind in "wp":
                for i, (owner, _, income, held) in enumerate(v[kind][:5], 1):
                    v.update({f"{kind}{i}_who": "2" if owner == "spouse" else "1", f"{kind}{i}_wages": income, f"{kind}{i}_tax": held})
                if v[kind][5:]:
                    line = "1" if kind == "w" else "2"
                    extra.append((f"{year} Schedule M1W, line {line}: more Minnesota withholding", [(f"{payer}, for {'the spouse' if owner == 'spouse' else 'the taxpayer'}, state income {income:,}, Minnesota tax ID: ______________", held) for owner, payer, income, held in v[kind][5:]]))
            add("Schedule M1W", "m1w", v)
        if "M" in st:
            pupils = [p for p in st["pupils"] if p["cost"] or p["paid"]["tuition"]] or st["pupils"]
            add("Schedule M1M", "m1m", {**st["M"], "pupils": ", ".join(f"{p['_who']['first']} {p['grade']}" for p in pupils) if st["M"].get("13") else ""}, 2)
        if "SA" in st:
            add("Schedule M1SA", "m1sa", st["SA"])
            for owner, x in st["jobs"].items():
                if x:
                    p = people[owner]
                    add("Schedule M1UE", "m1ue", {"first": given(p), "last": surname(p), "ssn": private.get(f"{owner}_ssn"), **dict.fromkeys(("4", "6", "8", "9", "10"), x)}, 2)
        for title, key, form in (("Schedule M1C", "C", "m1c"), ("Schedule M1REF", "REF", "m1ref")):
            if key in st:
                add(title, form, st[key])
        for at in range(0, len(st["rows"]), 3):
            v = {}
            for c, x in zip("abc", st["rows"][at:at + 3]):
                p = x["who"]
                v.update({f"{c}1": given(p), f"{c}2": surname(p), f"{c}3": "".join(d for d in child_ssn(p, ret, fd, private) if d.isdigit()), f"{c}4": p["_born"].strftime("%m/%d/%Y"), f"{c}5": p.get("relationship"), f"{c}6": x["dependent"], f"{c}7": str(x["months"]),
                          f"{c}8": x["student"], f"{c}9": x["disabled"], f"{c}10": x["child"], f"{c}11": x["older"]})
            add("Schedule M1DQC", "m1dqc", v)
        if "CWFC" in st:
            add("Schedule M1CWFC", "m1cwfc", {**st["CWFC"], "got_advance": "A" in st["CWFC"]}, 2)
        if "CD" in st:
            add("Schedule M1CD", "m1cd", self.care_boxes(st["CD"], fd, private, year, extra), 2)
        if "ED" in st:
            v, mine = dict(st["ED"], children=str(st["ED"]["children"])), [p for p in st["pupils"] if p["counts"]]
            for text in WHO_WAS_PAID.values():
                v[text] = ", ".join(dict.fromkeys(str(p[text]) for p in mine if p.get(text)))
            for c, p in zip("abc", mine):
                child = p["_who"]
                v.update({f"{c}_name": full_name(child), f"{c}_ssn": child_ssn(child, ret, fd, private), f"{c}_grade": str(p["grade"]), f"{c}_born": child["_born"].strftime("%m/%d/%Y"), f"{c}_school": p["school"], f"7{c}": p["cost"]})
                v.update({f"{n}{c}": p["paid"][k] for n, k in enumerate(COSTS, 2)})
            if mine[3:]:
                extra.append((f"{year} Schedule M1ED: more children", [(f"{full_name(p['_who'])}, born {p['_who']['_born']:%m/%d/%Y}, grade {p['grade']}, {p['school']} school, line {n}", x) for p in mine[3:] for n, x in [*enumerate((p["paid"][k] for k in COSTS), 2), (7, p["cost"])] if x or n == 7]))
            add("Schedule M1ED", "m1ed", v)
        for title, key, form in (("Schedule M1RENT", "RENT", "m1rent"), ("Schedule M1MA", "MA", "m1ma")):
            if key in st:
                add(title, form, st[key])
        if "E529" in st:
            v = dict(st["E529"])
            for i, (plan, x) in enumerate(v["plans"][:5], 1):
                v.update({f"plan{i}": plan, f"amount{i}": x})
            if v["plans"][5:]:
                v["rest"] = sum(x for _, x in v["plans"][5:])
                extra.append((f"{year} Schedule M1529, line 1: more 529 plans", [(f"{plan}, account number: ______________", x) for plan, x in v["plans"][5:]]))
            add("Schedule M1529", "m1529", v)
        if "LTI" in st:
            v = dict(st["LTI"])
            for i, (c, owner) in enumerate((("a", "taxpayer"), ("b", "spouse")), 1):
                if f"company_{c}" in v:
                    v.update({f"insured{i}": full_name(people[owner]), f"company{i}": v[f"company_{c}"]})
            add("Schedule M1LTI", "m1lti", v)
        if "R" in st:
            add("Schedule M1R", "m1r", st["R"])
        if "QPEN" in st:
            v, kinds = dict(st["QPEN"]), {kind for _, kind, _ in st["public"]}
            v.update({"payer": st["public"][0][0], "qualified": True, "basic": "basic" in kinds, "converted": "converted" in kinds})
            if v.get("8"):
                v.update({"8_whole": "0", "8": f"{v['8']:02d}"})
            if st["public"][1:]:
                v["payer"] = "See statement"
                extra.append((f"{year} Schedule M1QPEN, line 1: public pensions", [(f"{payer}, payer TIN: ______________", x) for payer, _, x in st["public"]]))
            add("Schedule M1QPEN", "m1qpen", v)
        if "SLC" in st:
            add("Schedule M1SLC", "m1slc", st["SLC"])
        for title, rows in extra:
            out.append(("Statement for Minnesota", statement(title, name, rows, me)))
        return [*out, (FEDERAL_COPY, None)]

    def care_boxes(self, CD, fd, private, year, extra):
        """Schedule M1CD has room for two providers and two people."""
        v, providers = dict(CD), (fd["care"] or {}).get("providers") or []
        numbers = ["".join(c for c in x if c.isdigit()) or ("Exempt" if p.get("tax_exempt") else "") for p, x in ((p, provider_id(p, i, private)) for i, p in enumerate(providers))]
        for i, (p, number) in enumerate(list(zip(providers, numbers))[:2], 1):
            v.update({f"p{i}_name": p["name"], f"p{i}_address": p["address"], f"p{i}_id": number, f"p{i}_paid": p["paid"]})
        for i, p in enumerate(CD["people"][:2], 1):
            v.update({f"q{i}_name": f"{p['first']} {p['last']}", f"q{i}_born": p["_born"].strftime("%m/%d/%Y"), f"q{i}_ssn": anyone_ssn(p["who"], private), f"q{i}_paid": p["expenses"]})
        rows = [(f"Provider: {p['name']}, {p['address']}, number {n or '______________'}", p["paid"]) for p, n in list(zip(providers, numbers))[2:]]
        rows += [(f"Person cared for: {p['first']} {p['last']}, born {p['_born']:%m/%d/%Y}, Social Security number {anyone_ssn(p['who'], private) or '______________'}", p["expenses"]) for p in CD["people"][2:]]
        if rows:
            extra.append((f"{year} Schedule M1CD: more providers and people", rows))
        return v

    # ------------------------------------------------ what the packet says

    def filing(self, ret, fd, st, private):
        write, attach = [], []
        if "W" in st:
            write.append(("Write each employer's or payer's Minnesota tax ID", "in column B of Schedule M1W. It's the 7-digit number in box 15 of the W-2, or next to the state tax on the 1099."))
        if "E529" in st:
            write.append(("Write each 529 plan's account number", "on Schedule M1529, line 1."))
        if "LTI" in st:
            write.append(("Write each policy number", "on Schedule M1LTI."))
        if "QPEN" in st:
            write.append(("Write the payer TIN", "from the 1099-R " + ("next to each pension on the statement." if st["public"][1:] else "on Schedule M1QPEN.")))
        if "RENT" in st:
            attach.append(("Add a copy of every Certificate of Rent Paid.", "The state wants them for the renter's credit."))
        if "QPEN" in st and any(kind == "converted" for _, kind, _ in st["public"]):
            attach.append(("Check the date their pension joined Social Security.", "If it isn't the date in the table in the Schedule M1QPEN instructions, add a letter from the pension plan that gives the date."))
        attach.append(("Don't send your W-2s or 1099s.", "Keep them with your copy."))
        year = ret["tax_year"]
        return {"sign": "Form M1, page 2", "ssn_where": "They go at the top of Form M1 and of each schedule." + (" The children's numbers go on Schedule M1DQC." if st["rows"] else ""), "bank_where": "on Form M1, line 25" if st["refund"] else "", "write": write, "attach": attach,
                "print": "Use plain white letter paper and black ink.", "stack": "Don't use staples or tape. A paperclip is fine.",
                "pay": f"Pay from a bank account at revenue.state.mn.us, under \"Make a Payment\". It's free. To pay by check instead, print a {year} individual income tax return payment voucher from that site, and mail it with the check, apart from the return.",
                "address": st["data"]["mail"]["payment" if st["owed"] else "refund"],
                "online": "The state may send a paper return back if the federal copy is missing, so keep it in the envelope."}
