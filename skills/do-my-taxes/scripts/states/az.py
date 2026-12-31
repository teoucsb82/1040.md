"""Arizona, full-year residents: Form 140, Schedule A, and Form 301 with the credits for gifts (321, 322, 323, 348 and 352)."""
import re
from decimal import Decimal as D

from common import InputError, Unsupported, by_status, day, dollars, flag, money
from names import anyone_ssn, full_name, given, ssn, surname
from states.base import SCHEDULE_A_COPY, State, line_sheets, part_of, percent, up_to

KEY = "arizona"
LABELS = {
    "Form 140": {
        "12": "Federal adjusted gross income", "14": "Modified federal adjusted gross income", "15": "Other states' bond interest", "19": "Income after additions", "20": "Net capital gain or loss", "21": "Short-term gain or loss", "22": "Long-term gain or loss",
        "23": "Long-term gain on things bought after 2011", "24": "25% of that gain", "28": "US government interest", "29a": "Government pensions", "29b": "Military retirement pay", "30": "Social Security and railroad retirement", "31": "Pay of tribal members on their reservation",
        "32": "Military pay", "34a": "529 college savings", "34b": "ABLE savings", "34c": "College and ABLE savings", "35": "Income after subtractions", "36": "Other subtractions", "37": "Income before exemptions", "38": "Age 65 or over", "39": "Blind",
        "41": "Parents and grandparents", "42": "Arizona adjusted gross income", "43": "Deduction", "44": "Increase for charity", "45": "Arizona taxable income", "46": "Tax", "48": "Tax before credits", "49": "Dependent tax credit", "50": "Family income tax credit",
        "51": "Credits from Form 301", "52": "Balance of tax", "53": "Arizona tax withheld", "54a": "Estimated payments and credit from last year", "54c": "Estimated payments", "55": "Extension payment", "56": "Increased excise tax credit", "59": "Payments and refundable credits",
        "60": "Tax due", "61": "Overpayment", "63": "Balance of overpayment", "79": "Refund", "80": "Amount you owe"},
    "Form 140, page 3": {"1C": "Cash gifts", "2C": "Donated goods", "4C": "All gifts", "5C": "Gifts that earned an Arizona credit", "6C": "Gifts that count", "7C": "34% of them"},
    "Form 140, page 6": {"E": "Fireplace conversion", "M": "Long-term care insurance", "S": "Airdrops", "V": "Tips, overtime, car loan interest and age 65 deductions", "W": "Other subtractions"},
    "Arizona Schedule A": {
        "1": "Medical and dental costs", "2": "Medical costs on the federal return", "3": "Medical costs to add", "6": "Gifts that earned an Arizona credit", "7": "State income tax adjustment", "9": "Added", "10": "Taken off", "11": "Federal itemized deductions",
        "12": "Added", "13": "Lines 11 and 12", "14": "Taken off", "15": "Arizona itemized deductions", "1A": "State income tax before the limit", "2A": "Part that earned a credit", "3A": "Line 1A less 2A", "4A": "Federal limit", "5A": "Smaller of 3A and 4A", "6A": "State income tax deducted", "7A": "Adjustment"},
}
CREDITS = {     # form: (answer, its line in part 1 of Form 301, its line in part 2, what it's for)
    "321": ("charities", "6", "39", "qualifying charities"), "322": ("public_schools", "7", "40", "public schools"), "323": ("private_schools", "8", "41", "private school tuition organizations"),
    "348": (None, "19", "52", "more to tuition organizations"), "352": ("foster_care", "20", "53", "foster care charities")}
LABELS["Form 301"] = {**{f"{line}{x}": f"Form {form}, {what}: {column}" for form, (_, line, _, what) in CREDITS.items() for x, column in (("a", "this year"), ("b", "left over"), ("c", "total"))}, "25": "Credits available", "26": "Tax", "31": "Tax", "32": "Family and dependent credits",
                      "33": "Most that can be used", **{line: f"Form {form} credit used" for form, (_, _, line, _) in CREDITS.items()}, "58": "Credits used", "60": "Total credits used"}
GIFT_LINES = {"4": "2025 gifts to others, page 3", "5": "2025 gifts", "9": "2026 gifts to others, page 3", "10": "2026 gifts used for 2025", "11": "All gifts", "12": "Most that can count", "13": "This year's credit", "19": "Credit left over", "20": "This year's credit", "21": "Credit left over", "22": "Total credit"}
LABELS.update({f"Form {form}": GIFT_LINES for form in ("321", "322", "352")})
LABELS["Form 323"] = {**GIFT_LINES, "23": "All gifts", "24": "Most on this form", "25": "Gifts left for Form 348"}
LABELS["Form 348"] = {"5": "2025 gifts to others, page 3", "6": "2025 gifts", "10": "2026 gifts to others, page 3", "11": "2026 gifts used for 2025", "12": "All gifts", "13": "Credit on Form 323", "14": "Gifts left over", "15": "Most that can count", "16": "This year's credit",
                      "22": "Credit left over", "23": "This year's credit", "24": "Credit left over", "25": "Total credit"}
COLUMNS = {     # what goes in each column of a list of gifts
    "321": ("date", "code", "name", "amount"), "352": ("date", "code", "name", "amount"), "322": ("date", "code", "name", "district", "amount"),
    "323": ("date", "name", "street", "city_state", "amount"), "348": ("date", "name", "street", "city_state", "amount")}
CODES = {"321": (r"\d{5}", "5 digits"), "352": (r"\d{5}", "5 digits"), "322": (r"\d\d-\d\d-\d\d-\d{3}", "9 digits with dashes, like 01-23-45-678")}
SUBTRACT_35 = ("24", "28", "29a", "29b", "30", "31", "32", "34c")

FORM_140 = {
    "extension": "Check Box 82F/Yes", "first": "Your First Name and Middle Initial", "last": "Your Last Name", "ssn": "Your SSN", "sp_first": "Spouse's First Name and Middle Initial", "sp_last": "Spouse's Last Name", "sp_ssn": "Spouse's SSN",
    "street": "Current Home Address - number and street, rural route", "apt": "Apartment Number", "phone": "Daytime Phone", "city": "City, Town, Post Office", "state": "State", "zip": "ZIP Code", "last_names_before": "Last Names 4 years",
    "mfj": "Filing Status/Married Filing Joint Return", "hoh": "Filing Status/Head of Household", "qss": "Filing Status/Head of Household", "single": "Filing Status/Single", "hoh_name": "Head of Household",
    "8": "Age 65 or over", "9": "Blind", "10a": "Dependents Under age of 17", "10b": "Dependents Age 17 and over", "11a": "Qualifying parents and grandparents", "more_dependents": "10a 10b check box/Yes", "more_parents": "11a check box/Yes",
    **{f"10{x}_{k}": name.format(f"10{x}") for x in "cdef" for k, name in (("first", "{} First"), ("last", "{} Last"), ("ssn", "{} SSN"), ("relationship", "{} Relationship"), ("months", "{} Mo in Home"), ("under", "{}_10a check box/Yes"), ("over", "{}_10b check box/Yes"))},
    **{f"11{x}_{k}": name.format(f"11{x}") for x in "bcde" for k, name in (("first", "{} First"), ("last", "{} Last"), ("ssn", "{} SSN"), ("relationship", "{} Relationship"), ("months", "{} Mo in Home"), ("65", "{} over 65/Yes"))},
    "12": "Federal adjusted gross income (from your federal return)", "14": "Modified federal adjusted gross income", "15": "Non-Arizona municipal interest", "19": "Subtotal:  Add lines 14 through 18 and enter the total", "20": "Total net capital gain or (loss)",
    "21": "Total net short-term capital gain or (loss)", "22": "Total net long-term capital gain or (loss)", "23": "Net long-term capital gain from assets acquired after December 31, 2011", "24": "Multiply line 23 by 25% (.25) and enter the result",
    "28": "Interest on U.S. obligations such as U.S. savings bonds and treasury bills", "29a": "Exclusion for federal, Arizona state or local government pensions (up to $2,500 per taxpayer)",
    "29b": "Exclusion for benefits, annuities and pensions for retired/retainer pay of the uniformed services", "30": "U.S. Social Security or Railroad Retirement Act benefits included as income on your federal return (taxable amount)",
    "31": "Certain wages of American Indians", "32": "Pay received for active service as a member of the reserves, national guard or the U.S. armed forces", "34a": "34a", "34b": "34b", "34c": "34c", "35": "Subtract lines 24 through 34c from line 19",
    "name": "1b", "top_ssn": "1c", "36": "Other Subtractions from Income.  Complete Other Subtraction from Arizona Gross Income schedule on page 6", "37": "Subtract line 36 from line 35.  Enter the difference",
    "38": "Age 65 or over:  Multiply the number in box 8 by $2,100", "39": "Blind:  Multiply the number in box 9 by $1,500", "41": "Qualifying parents and grandparents:  Multiply the number in box 11a by $10,000",
    "42": "Arizona adjusted gross income:  Subtract lines 38 through 41 from line 37.  If less than zero, enter “0”", "43": "Deductions:  Check box and enter amount", "itemized": "Itemized/Standard/Itemized", "standard": "Itemized/Standard/Standard",
    "44": "If you checked box 43S and claim charitable contributions, check 44C. Complete page 3", "charity": "44C checkbox/Yes", "45": "Arizona taxable income:  Subtract lines 43 and 44 from line 42.  If less than zero, enter “0”",
    "46": "Tax:  Multiply line 45 by 2.5% (.025).  Enter the result", "48": "Subtotal of tax:  Add lines 46 and 47.  Enter the total", "49": "Dependent Tax Credit.  See instructions", "50": "Family income tax credit (from the worksheet - see instructions)",
    "51": "Nonrefundable Credits from Arizona Form 301, Part 2, line 60", "52": "Balance of tax:  Subtract lines 49, 50 and 51 from line 48.  If the sum of lines 49, 50 and 51 is greater than line 48, enter “0”", "53": "2025 AZ income tax withheld",
    "54a": "54a", "54c": "54c Add 54a and 54b", "55": "2025 AZ extension payment (Form 204)", "56": "Increased Excise Tax Credit (from the worksheet - see instructions)", "59": "Total payments and refundable credits:  Add lines 53 through 58",
    "60": "TAX DUE:  If line 52 is larger than line 59, subtract line 59 from line 52.  Enter amount of tax due. Skip lines 61, 62 and 63", "61": "OVERPAYMENT:  If line 59 is larger than line 52, subtract line 52 from line 59.  Enter amount of overpayment",
    "63": "Balance of overpayment:  Subtract line 62 from line 61.  Enter the difference", "79": "REFUND: Subtract line 78 from line 63",
    "80": "AMOUNT OWED:  Add lines 60 and 78. Make check payable to Arizona Department of Revenue; write your SSN on payment; and include with your return",
    "checking": "Refund/Checking Account", "savings": "Refund/Savings Account", "routing": "Routing Number", "account": "Account Number", "occupation": "Your Occupation", "sp_occupation": "Spouse's Occupation",
    "1C": "2025 Gifts by cash or check", "2C": "2025 Other than by cash or check", "4C": "Add lines 1C through 3C and enter the total",
    "5C": "Total charitable contributions made in 2025 for which you are claiming a credit under Arizona law for the current (2025) or prior (2024) tax year", "6C": "Subtract line 5c from line 4c and enter the difference. If less than zero, enter 0",
    "7C": "Multiply line 6C by 34% (.34) and enter the result", "E": "Qualified Wood Stove, Wood Fireplace or Gas-Fired Fireplace", "M": "Long-Term Care Insurance Premiums", "S": "Value of Virtual Currency and Non-Fungible Tokens Recieved at the Time of the Airdrop",
    "V": "Other Adjustments .See instructions and MCTCP worksheet", "W": "Total Other Subtractions:  Add all amounts and enter the total here and on page 2, line 36",
}


def gift_form(form, top, names=None):
    """Each list of gifts has three rows on page 1 and seven on page 3. Rows and lines are named by their number, unless names says otherwise."""
    names, tail = names or {}, "e" if form == "348" else ""
    n = 1 if form == "348" else 0
    lists = [[f"{1 + n + i}" for i in range(3)] + [f"{4 + n}{x}" for x in "abcdefg"], [f"{6 + n + i}" for i in range(3)] + [f"{9 + n}{x}" for x in "abcdefg"]]
    m = {k: v for k, v in zip(("name", "ssn", "sp_name", "sp_ssn", "top_name", "top_ssn"), top)}
    m.update({f"{y}_{i}_{column}": f"{row}{letter}" for y, rows in zip(("2025", "2026"), lists) for i, row in enumerate(rows) for letter, column in zip("abcde", COLUMNS[form])})
    first, total = (17, 22) if form == "348" else (14, 19)
    m.update({f"{first + i}{x}": f"{first + i}{x}" for i in range(5) for x in "bcd"})
    straight = [*((f"{4 + n}", tail), (f"{5 + n}", tail)), *((str(x), "") for x in range(9 + n, 14 + 3 * n)), (str(total), ""), *((str(x), "") for x in range(total + 1, total + 4)), (f"{4 + n}h", ""), (f"{9 + n}h", "")]
    m.update({line: f"{line}{end}" for line, end in straight})
    m.update(names)
    return m


MAPS = {
    "140": FORM_140,
    "a": {"name": "Name_TP.1", "ssn": "EIN_TP.1", "sp_name": "Name2", "sp_ssn": "SSN2", "top_name": "Name_TP.2", "top_ssn": "EIN_TP.2", **{k: k for k in ("1", "2", "3", "6", "7", "9", "10", "11", "12", "13", "14", "15", "1A", "2A", "3A", "4A", "5A", "6A", "7A")}},
    "301": {"name": "Your Name", "ssn": "Your SSN", "sp_name": "Spouse's Name", "sp_ssn": "Spouse's SSN", "top_name": "Tp_Name", "top_ssn": "Tp_SSN", **{f"{line}{x}": f"{line}{x}" for _, line, _, _ in CREDITS.values() for x in "abc"}, "25": "Total available nonrefundable tax credits",
            "26": "Tax from Form 140, line 46; or Form 140PY, line 56; or Form 140NR, line 56; or Form 140X, line 37", "31": "Subtotal: Add lines 26 and 30",
            "32": "Family Income Tax Credit from Form 140, line 50; or Form 140PY, line 60; or Form 140X, box 40a; plus Dependent Tax Credit from Form 140, line 49; or Form 140PY, line 59; or Form 140NR, line 59; or Form 140X, box 40b", "33": "Subtract line 32 from line 31",
            "39": "Credit for Contributions to Qualifying Charitable Organizations", "40": "Credit for Contributions Made or Fees Paid to Public Schools", "41": "Credit for Contributions to Private School Tuition Organizations",
            "52": "Credit for Contributions to Certified School Tuition Organizations(for contributions that exceed the maximum allowable credit on Arizona Form 323)", "53": "Credit for Contributions to Qualifying Foster Care Charitable Organizations",
            "58": "Tax credits used from Form 301: Add lines 34 through 56", "60": "Total Tax Credits Used: Add line 58 and 59. Enter this amount on Form 140, line 51; or Form 140PY, line 61; or Form 140NR, line 60; or Form 140X, line 41. Total credits used cannot be more than line 33"},
    "321": gift_form("321", ("Your Name", "Your SSN", "Spouse's Name", "Spouse's SSN", "TP_Name", "TP_SSN"), {"20": "Current year's credit", "21": "Available credit carryover from Part 2, line 6, column b", "22": "Total available credit", "16b": "16a"}),
    "322": gift_form("322", ("Taxpayer Name", "Taxpayer Social Security Number", "Spouse's Name", "Spouse's Social Security Number")),
    "323": gift_form("323", ("Your Name", "Your SSN", "Spouse's Name", "Spouse's SSN", "TP_Name", "TP_SSN"), {
        "4": "If you made contributions to more than three private school tuition organizations, enter the amount from line 4h of the Continuation Sheet, otherwise enter 0", "5": "Total contributions made to private school tuition organizations during 2025:  Add lines 1 through 4, column (e)",
        "9": "If you made contributions to more than three private school tuition organizations, enter the amount from line 9h of the Continuation Sheet, otherwise enter 0",
        "10": "Total contributions made to private school tuition organizations January 1, 2026 through April 15, 2026 for which you are claiming a credit on the 2025 tax return. Add lines 6 through 9, column (e)", "11": "Add lines 5 and 10",
        "12": "Single taxpayers or heads of household, enter $769.  Married taxpayers, enter $1,535",
        "13": "Total current year’s credit:  Enter the smaller of line 11 or 12.  In most cases, if you are married filing a separate return, enter one-half of the smaller of line 11 or 12", "19": "Total Available Carryover:  Add lines 14 through 18, column (d)",
        "20": "Current year’s credit:  Enter the amount from Part 1, line 13", "21": "Available credit carryover from Part 2, line 19, column (d)", "22": "Total Available Credit: Add line 20 and line 21", "23": "Total contributions made during the taxable year:",
        "24": "Maximum credit allowed on Form 323:", "25": "Excess contributions:  Subtract line 24 from line 23 and enter the difference", "4h": "Add all amounts in column (e) and enter the total.  Also, enter this amount on page 1, line 4",
        "9h": "Add all amounts in column (e) and enter the total.  Also, enter this amount on page 1, line 9"}),
    "348": gift_form("348", ("Your Name", "Your SSN", "Spouse's Name", "Spouse's SSN", ("Name_1.2",), ("SSN_1.2",)), {f"{x}_{a}": f"{x}/{a}" for x in ("1a", "1b", "1c") for a in ("Yes", "No")}),
    "352": gift_form("352", ("Tp_Name", "Tp_SSN", "Spouse_Name", "Spouse_SSN")),
}


def dependent_credit(under, over, agi, status, data):
    """5% less for each $1,000, or part of it, over the limit. The booklet's table gives nothing past 19 of them."""
    r = data["dependent_credit"]
    steps = max(0, -(-(agi - by_status(r["from"], status)) // r["step"]))
    return 0 if steps > r["steps"] else percent(under * r["under"] + over * r["over"], 100 - steps * r["percent_each"])


def family_credit(claimed, residents, income, status, data):
    """claimed is every dependent, for the income limit. The law only pays for the ones who live in Arizona."""
    r = data["family_credit"]
    limits = r["income"][status]
    if income > limits[min(claimed, len(limits) - 1)]:
        return 0
    return min((residents + (2 if status == "mfj" else 1)) * r["each"], by_status(r["most"], status))


def use_credits(available, expiring, limit):
    """{form: amount used}. What can't be used after this year goes first, then the forms in order."""
    used = dict.fromkeys(available, 0)
    for most in (expiring, available):
        for form in available:
            x = max(0, min(most.get(form, 0) - used[form], limit))
            used[form], limit = used[form] + x, limit - x
    return used


class Arizona(State):
    CODE, NAME, KEY, AGENCY = "AZ", "Arizona", KEY, "Arizona Department of Revenue"
    MAPS = MAPS
    FULL_NAMES = True
    WANTS_EMPLOYER_IDS = False
    OPTIONAL = ("extension_payment", "extension_filed", "credited_gifts_deducted", "excise_credit", "dependents_outside_arizona", "property_tax_credit", "claimed_by_someone", "tips_and_overtime_already_out", "long_loss_after_2011")

    # ------------------------------------------------ income

    def gains(self, ret, fd, q, data, notes):
        """Lines 20 to 24. A quarter of the long-term gain comes off, for things bought after 2011."""
        sd, funds, r = fd["sd"], 0, data["gain"]
        L = {"20": fd["f1040"]["7a"], "21": sd["7"] if sd else 0, "22": sd["15"] if sd else fd["f1040"]["7a"]}
        for i, x in enumerate(ret.get("dividends") or [], 1):
            whole = money(x.get("capital_gain_distributions"))
            if whole:
                funds += part_of(x, "arizona_after_2011", f"dividends #{i}", whole, "It's the part of the capital gain distributions that the fund says came from things it bought after 2011. If the fund gives no dates, it's 0.")
        newer = dollars(funds)
        from engine import sale_row
        for i, s in enumerate(ret["sales"], 1):
            term, row, proceeds, cost = sale_row(s, i, ret["tax_year"])
            if term != "long":
                continue
            if row and row["b"] not in ("", "VARIOUS", "INHERITED"):
                after = s["acquired"] > r["acquired_after"]
            else:
                after = s.get("arizona_after_2011")
                if not isinstance(after, bool):
                    raise InputError(f"sales #{i}: arizona_after_2011 is missing. Was it bought after December 31, 2011? For a gift or inheritance, use the day the giver or the person who died got it. Answer false if nobody knows. If the entry has some of each, split it in two.")
            newer += (row["h"] if row else proceeds - cost) if after else 0
        if sd and sd["14"] and newer > 0:
            lost = self.amount(q, "long_loss_after_2011", "It's how much of last year's leftover long-term loss came from things bought after 2011.")
            if lost > sd["14"]:
                raise InputError(f"{KEY}.long_loss_after_2011 is more than the long-term loss left over from last year.")
            newer -= lost
        L["23"] = max(0, min(newer, L["22"], L["20"]))
        L["24"] = percent(L["23"], r["percent"])
        if newer > L["23"] > 0:
            notes.append(f"Arizona leaves out 25% of long-term gains on things bought after 2011. Other losses mean only ${L['23']:,} of the ${newer:,} gain is in federal income, so Form 140, line 23 uses ${L['23']:,}. "
                         "The instructions don't say what to do when losses cut the gain, and this is the careful reading of the law (A.R.S. 43-1022).")
        return L

    def pensions(self, ret, fd, data):
        """Lines 29a, 29b, and the railroad part of 30."""
        own, military, railroad = {}, 0, 0
        for x, name, taxed in self.taxed_retirement(ret, fd["f1040"]):
            kind = x.get("arizona_kind")
            if kind == "government":
                own[x["owner"]] = own.get(x["owner"], 0) + taxed
            elif kind == "uniformed":
                military += taxed
            elif kind == "railroad":
                railroad += taxed
            elif kind != "other":
                raise InputError(f"{name}: arizona_kind is missing. Say what it is: government for a pension from the US government, Arizona, or an Arizona city, county or school, uniformed for military retirement pay, railroad for railroad retirement, or other. Another state's pension is other.")
        return sum(min(x, data["government_pension"]) for x in own.values()), military, railroad

    def pay_left_out(self, q, fd):
        """(tribal members' wages, military pay)."""
        people = fd["people"]
        tribal = self.by_person(q, "tribal_wages", people, "It's wages an enrolled member of a tribe earned while living and working on that tribe's reservation.")
        military = self.by_person(q, "military_pay", people, "It's pay in W-2 box 1 for active service in the armed forces, the reserves or the National Guard, including weekend drills.")
        for who in people:
            wages = self.wages(fd, who)
            if tribal.get(who, 0) + military.get(who, 0) <= dollars(wages):
                continue
            if sum(money(q[k].get(who)) for k in ("tribal_wages", "military_pay")) <= wages:
                military[who] = dollars(wages) - tribal[who]            # each was rounded up
            else:
                raise InputError(f"{KEY}: tribal_wages and military_pay are more than the {who}'s wages.")
        return sum(tribal.values()), sum(military.values())

    def savings(self, q, key, plan, status, data):
        x, by = q.get(key), {}
        if not isinstance(x, list):
            raise InputError(f"{KEY}.{key} is missing. List what they put into {plan} in the year, in any state's plan: [{{\"beneficiary\": \"Ana\", \"amount\": 1200}}]. Leave out rollovers. Use [] if none.")
        for i, one in enumerate(x, 1):
            if not one.get("beneficiary"):
                raise InputError(f"{KEY}.{key} #{i}: beneficiary is missing.")
            who = " ".join(one["beneficiary"].lower().split())
            by[who] = by.get(who, 0) + self.amount(one, f"{key} #{i}.amount", "It's what they put in.")
        return sum(min(n, by_status(data["savings"], status)) for n in by.values())

    def airdrops(self, ret):
        total = D(0)
        for i, x in enumerate(ret["digital_income"], 1):
            if flag(x, "arizona_airdrop", f"digital_income #{i}"):
                total += money(x.get("amount"))
        return dollars(total)

    # ------------------------------------------------ people

    def household(self, fd, q, data):
        """The numbers in boxes 8 to 11a, and who is in which."""
        people, deps, year = fd["people"], fd["deps"], fd["data"]["year"]
        claimed = []
        if fd["claimed"]:
            claimed = q.get("claimed_by_someone")
            if isinstance(claimed, bool) and not (claimed and len(people) > 1):
                claimed = ["taxpayer"] if claimed else []
            if not isinstance(claimed, list) or set(claimed) - set(people):
                raise InputError(f"{KEY}.claimed_by_someone is who another person's return really lists as a dependent: {' or '.join(people)}, or [].")
        parents = q.get("qualifying_parents")
        if not isinstance(parents, list) or set(parents) - {d["first"] for d in deps}:
            raise InputError(f"{KEY}.qualifying_parents is missing, or has a name that isn't a dependent's. List the first names of parents and grandparents of 65 or older who lived with them all year, got over half their support from them, and needed help with daily living. Use [] if none.")
        P = {"parents": [], "under": [], "over": [], "claimed": claimed}
        for d in deps:
            months = d.get("months_lived_with_you")
            if type(months) is not int or not 0 <= months <= 12:
                raise InputError(f"{d['first']}: months_lived_with_you is missing. Arizona's form asks for it, from 0 to 12.")
            if d["first"] in parents:
                if d["_born"].isoformat() > data["born_by_for_65"]:
                    raise InputError(f"{KEY}.qualifying_parents: {d['first']} wasn't 65 by the end of {year}.")
                if months < 12:
                    raise InputError(f"{KEY}.qualifying_parents: {d['first']} has to live with them all year. If they died during the year, count the months before as all of it.")
                P["parents"].append(d)
            else:
                P["under" if year - d["_born"].year < data["dependent_credit"]["age"] else "over"].append(d)
        P["old"] = sum(p["_born"].isoformat() <= data["born_by_for_65"] for who, p in people.items() if who not in claimed)
        P["blind"] = sum(p["blind"] for p in people.values())
        return P

    def outside(self, q, names):
        """How many dependents don't live in Arizona. The family and excise credits leave them out."""
        away = q.get("dependents_outside_arizona")
        if names and (not isinstance(away, list) or set(away) - set(names)):
            raise InputError(f"{KEY}.dependents_outside_arizona is the first names of dependents who aren't Arizona residents, or []. The credits for low income leave them out.")
        return len(set(away)) if names else 0

    def excise(self, fd, q, P, data):
        """It's paid out even when there's no tax."""
        r, status, people, names = data["excise_credit"], fd["status"], fd["people"], [d["first"] for d in fd["deps"]]
        if fd["f1040"]["11a"] > by_status(r["income"], status) or set(P["claimed"]) == set(people):
            return 0
        x = q.get("excise_credit")
        if not isinstance(x, dict):
            raise InputError(f"{KEY}.excise_credit is missing. With this income Arizona pays up to ${r['most']}: {{\"in_prison_60_days\": [], \"claimed_by_others_at_home\": 0}}.")
        jailed = x.get("in_prison_60_days")
        if not isinstance(jailed, list) or set(jailed) - set(people):
            raise InputError(f"{KEY}.excise_credit.in_prison_60_days is who was sentenced to 60 days or more of the year in jail or prison: {' or '.join(people)}, or [].")
        others = self.amount(x, "excise_credit.claimed_by_others_at_home", "It's how much of this credit other people in their home are claiming on their own returns.")
        if "taxpayer" in jailed and "spouse" in people and "spouse" not in jailed:
            raise Unsupported("The taxpayer was sentenced to 60 days or more in jail or prison, but the spouse wasn't. Arizona's instructions for the increased excise tax credit don't cover that. Ask the state, or list the spouse first.")
        if "taxpayer" in jailed:
            return 0
        count = len(names) - self.outside(q, names) + len(people) - len(set(jailed) | set(P["claimed"]))
        return max(0, min(count * r["each"], r["most"] - others))

    # ------------------------------------------------ gifts and credits

    def gift_list(self, q, form, year, data):
        """{"2025": [...], "2026": [...]} for one form. Gifts made by April 15 can count for the year before."""
        key = CREDITS[form][0]
        given_, out = (q.get("credit_gifts") or {}).get(key), {str(year): [], str(year + 1): []}
        if not isinstance(given_, list):
            raise InputError(f"{KEY}.credit_gifts.{key} is missing. List gifts they want Arizona's credit for, or [] if none.")
        for i, g in enumerate(given_, 1):
            name = f"{KEY}.credit_gifts.{key} #{i}"
            for k in COLUMNS[form][:-1]:
                if not g.get(k):
                    raise InputError(f"{name}: {k} is missing.")
            made = day(g["date"], f"{name}: date")
            if made.year != year and not (made.year == year + 1 and g["date"] <= data["credits"]["gifts_until"]):
                raise InputError(f"{name}: the date has to be in {year}, or by April 15, {year + 1}.")
            if form in CODES and not re.fullmatch(CODES[form][0], str(g["code"])):
                raise InputError(f"{name}: code has to be {CODES[form][1]}, in quotes. It's on the receipt or the list at azdor.gov/tax-credits.")
            out[str(made.year)].append({**g, "date": made.strftime("%m%d"), "code": str(g.get("code") or "").replace("-", ""), "amount": self.amount(g, f"credit_gifts.{key} #{i}.amount", "It's what they gave.")})
        if any(len(rows) > 10 for rows in out.values()):
            raise Unsupported(f"Form {form} has room for 10 gifts in each year. Add up the gifts to the same place, with the last date.")
        return out

    def left_over(self, q, form, data):
        """Rows 2020 to 2024 of a credit form: [(year, credit then, used, left)]."""
        x, years = q.get("credit_carryovers"), data["credits"]["years"]
        if not isinstance(x, dict) or set(x) - set(CREDITS):
            raise InputError(f"{KEY}.credit_carryovers is missing, or has a form that isn't one of these: {', '.join(CREDITS)}. It's credit left over from earlier years: {{\"321\": {{\"2023\": {{\"original\": 400, \"used\": 100}}}}}}. Use {{}} if none.")
        mine = x.get(form) or {}
        if set(mine) - set(map(str, years)):
            raise InputError(f"{KEY}.credit_carryovers.{form}: the years have to be {years[0]} to {years[-1]}. Older credits have run out.")
        out = []
        for y in map(str, years):
            if y in mine:
                was, used = (self.amount(mine[y], f"credit_carryovers.{form}.{y}.{k}", f"It's on last year's Form {form}.") for k in ("original", "used"))
                if used > was:
                    raise InputError(f"{KEY}.credit_carryovers.{form}.{y}: more was used than there was.")
                out.append((y, was, used, was - used))
        return out

    def credit_forms(self, q, status, year, data):
        """The credit forms, before anyone knows how much can be used."""
        C, most = {}, {f: by_status(x, status) for f, x in data["credits"]["most"].items()}
        for form in CREDITS:
            gifts, left = (C.get("323", {}).get("gifts") if form == "348" else self.gift_list(q, form, year, data)), self.left_over(q, form, data)
            sums = [sum(g["amount"] for g in rows) for rows in (gifts or {}).values()] or [0, 0]
            n, F = (1 if form == "348" else 0), {}
            total = sum(sums)
            if form == "348" and total <= most["323"]:
                gifts, total = None, 0
            if total:
                F = {str(5 + n): sums[0], str(10 + n): sums[1], str(11 + n): total}
                for line, rows in zip((4 + n, 9 + n), gifts.values()):
                    F[f"{line}h"] = F[str(line)] = sum(g["amount"] for g in rows[3:])
                if form == "348":
                    F.update({"13": most["323"], "14": total - most["323"], "15": most["348"]})
                    F["16"] = min(F["14"], F["15"])
                else:
                    F.update({"12": most[form], "13": min(total, most[form])})
                if form == "323":
                    F.update({"23": total, "24": most[form], "25": max(0, total - most[form])})
            if not total and not left:
                continue
            first, end = (17, 22) if form == "348" else (14, 19)
            for y, was, used, rest in left:
                row = first + int(y) - data["credits"]["years"][0]
                F.update({f"{row}b": was, f"{row}c": used, f"{row}d": rest})
            F[str(end)] = F[str(end + 2)] = sum(rest for *_, rest in left)
            F[str(end + 1)] = F.get("16" if form == "348" else "13", 0)
            F[str(end + 3)] = F[str(end + 1)] + F[str(end + 2)]
            C[form] = {**F, "gifts": gifts if total else None, "a": F[str(end + 1)], "b": F[str(end + 2)], "expiring": sum(rest for y, *_, rest in left if y == str(data["credits"]["years"][0]))}
        return C

    def credited(self, q, C, year):
        """The part of this year's gifts that earns a credit, now or on last year's return. Nobody can deduct it too."""
        total = self.amount(q, "gifts_on_2024_return", f"It's gifts they made from January 1 to April 15, {year} that earned a credit on their {year - 1} Arizona return.")
        for form, others in (("321", ()), ("322", ()), ("323", ("348",)), ("352", ())):
            if form in C and C[form]["gifts"]:
                total += min(C[form]["5"], C[form]["13"] + sum(C[f]["16"] for f in others if f in C and C[f]["gifts"]))
        return total

    def deductions(self, fd, q, C, year, care, data):
        """(Schedule A, the worksheet on page 3, whether to itemize)."""
        sa, status = fd["sa"], fd["status"]
        earned, part = self.credited(q, C, year), {"charity": 0, "state_tax": 0}
        if earned:
            x = q.get("credited_gifts_deducted")
            if not isinstance(x, dict):
                raise InputError(f"{KEY}.credited_gifts_deducted is missing. Some gifts earn an Arizona credit, so they can't be deducted too. How much of them is in itemized_deductions.charity_cash, and in other_state_income_tax? {{\"charity\": 0, \"state_tax\": 0}}.")
            part = {k: self.amount(x, f"credited_gifts_deducted.{k}", "It's the part of the gifts with an Arizona credit that's in the itemized deductions.") for k in part}
            over = sum(part.values()) - earned
            slack = D(sum(len(rows) for rows in q["credit_gifts"].values())) / 2               # each gift was rounded on its own
            if over > 0 and part["charity"] >= over and sum(money(x[k]) for k in part) <= earned + slack:
                part["charity"] -= over
            if sum(part.values()) > earned or part["charity"] > sa["11"] or part["state_tax"] > sa["5a"]:
                raise InputError(f"{KEY}.credited_gifts_deducted is more than the {year} gifts that earned a credit (${earned:,}), or more than what was deducted.")
        A = {"1": sa["1"], "2": sa.get("4", 0), "6": part["charity"], "11": sa["17"]}
        A["3"] = A["9"] = A["12"] = A["1"] - A["2"]
        if part["state_tax"] and not sa["5a_sales"]:
            if sa["5d"] > data["state_tax_limit"]:
                raise Unsupported("Some gifts with an Arizona credit were deducted as state income tax, and the federal limit on state taxes applies too. Arizona's worksheet doesn't say how to split the limit.")
            A.update({"1A": sa["5a"], "2A": part["state_tax"], "3A": sa["5a"] - part["state_tax"], "4A": data["state_tax_limit"], "6A": sa["5a"]})
            A["5A"] = min(A["3A"], A["4A"])
            A["7"] = A["7A"] = A["6A"] - A["5A"]
        A["10"] = A["14"] = A["6"] + A.get("7", 0)
        A["13"] = A["11"] + A["12"]
        A["15"] = max(0, A["13"] - A["14"])
        W = {"1C": sa["11"] + earned - part["charity"], "2C": sa["12"], "5C": earned}
        W["4C"] = W["1C"] + W["2C"]
        W["6C"] = max(0, W["4C"] - W["5C"])
        W["7C"] = percent(W["6C"], data["charity_percent"])
        return A, W, A["15"] > data["standard_deduction"][status] + W["7C"] + care

    # ------------------------------------------------ the return

    def compute(self, ret, fd, q, data, notes):
        F, status, s1, s1a, year = fd["f1040"], fd["status"], fd["s1"] or {}, fd["s1a"] or {}, ret["tax_year"]
        self.stop_on(q, other_exemptions="They may get a $2,300 exemption for paying for the care of someone 65 or older, or for a stillborn child, or $10,000 for a parent or grandparent who isn't a dependent. Or they have a student they didn't claim so the student could take an education credit. "
                                         "This skill doesn't do those yet.",
                     other_adjustments="Something they have needs a line of Arizona's Form 140 that this skill doesn't do yet.", other_credits="They have an Arizona credit that this skill doesn't do yet.")
        if not isinstance(q.get("last_names_before"), str):
            raise InputError(f"{KEY}.last_names_before is missing. It's any other last name they filed under in the last four years. Use \"\" if none.")
        agi = F["11a"]
        P = self.household(fd, q, data)
        government, uniformed, railroad = self.pensions(ret, fd, data)
        tribal, military = self.pay_left_out(q, fd)
        L = {"12": agi, "14": agi, "15": dollars(sum(x for *_, x in self.other_bonds(ret, "It's the part from Arizona and its cities, counties and districts, or from Puerto Rico, Guam or another US territory."))), **self.gains(ret, fd, q, data, notes),
             "28": self.government_interest(fd, q), "29a": government, "29b": uniformed, "30": F["6b"] + railroad, "31": tribal, "32": military,
             "34a": self.savings(q, "college_savings", "529 college savings plans", status, data), "34b": self.savings(q, "able_savings", "ABLE accounts", status, data)}
        L["19"], L["34c"] = L["14"] + L["15"], L["34a"] + L["34b"]
        L["35"] = L["19"] - sum(L[k] for k in SUBTRACT_35)

        C = self.credit_forms(q, status, year, data)
        care = self.amount(q, "long_term_care_premiums", "It's all they paid for long-term care insurance, even if it's in medical_expenses too.")
        A, W, itemize = self.deductions(fd, q, C, year, care, data)
        L.update({"E": min(data["fireplace"], self.amount(q, "fireplace_conversion", "It's what it cost to turn a fireplace at their Arizona property into a clean-burning wood stove, wood fireplace or gas fireplace.")), "M": 0 if itemize else care, "S": self.airdrops(ret),
                  "V": sum(s1a.get(k, 0) for k in ("13", "21", "30", "37"))})
        extra = s1a.get("13", 0) + s1a.get("21", 0)
        if extra and tribal + military:
            already = self.amount(q, "tips_and_overtime_already_out", "It's how much of the federal deductions for tips and overtime came from the pay in tribal_wages or military_pay. It can't come off twice.")
            if already > min(extra, tribal + military):
                raise InputError(f"{KEY}.tips_and_overtime_already_out is more than the deductions for tips and overtime, or more than the pay that came off.")
            L["V"] -= already
        L["36"] = L["W"] = L["E"] + L["M"] + L["S"] + L["V"]
        L["37"] = L["35"] - L["36"]
        L["8"], L["9"], L["10a"], L["10b"], L["11a"] = P["old"], P["blind"], len(P["under"]), len(P["over"]), len(P["parents"])
        e = data["exemptions"]
        L["38"], L["39"], L["41"] = L["8"] * e["65"], L["9"] * e["blind"], L["11a"] * e["parent"]
        L["42"] = max(0, L["37"] - L["38"] - L["39"] - L["41"])
        L["43"], L["44"] = (A["15"], 0) if itemize else (data["standard_deduction"][status], W["7C"])
        L["45"] = max(0, L["42"] - L["43"] - L["44"])
        L["46"] = L["48"] = percent(L["45"], data["tax_percent"])

        self.property_tax(q, L, s1, data)
        L["56"] = self.excise(fd, q, P, data)
        L["49"] = dependent_credit(L["10a"], L["10b"], agi, status, data)
        names, low = [d["first"] for d in fd["deps"]], L["42"] + L["38"] + L["39"] + L["41"]
        L["50"] = family_credit(len(names), len(names), low, status, data)
        if L["50"]:
            L["50"] = family_credit(len(names), len(names) - self.outside(q, names), low, status, data)
        if C:
            C["301"], C["left"] = self.summary(C, L)
        L["51"] = C["301"]["60"] if C else 0
        L["52"] = max(0, L["48"] - L["49"] - L["50"] - L["51"])
        L["53"] = dollars(sum(self.withheld(ret, fd).values()))
        L["54a"] = L["54c"] = self.estimated(ret) + self.last_years_credit(q, "It's line 62 of the 2024 Form 140.")
        L["55"] = self.extension(q)
        L["59"] = L["53"] + L["54c"] + L["55"] + L["56"]
        L["60"] = L["80"] = max(0, L["52"] - L["59"])
        L["61"] = L["63"] = L["79"] = max(0, L["59"] - L["52"])
        self.advice(fd, L, C, A, itemize, data, notes)

        adjusted = itemize and any(A.get(k) for k in ("3", "6", "7"))
        gifts = not itemize and W["7C"]
        amounts = {"Form 140": L, "Form 140, page 3": W if gifts else {}, "Form 140, page 6": L if L["W"] else {}, "Arizona Schedule A": A if adjusted else {}, "Form 301": C.get("301", {}), **{f"Form {f}": C.get(f, {}) for f in CREDITS}}
        return {"L": L, "A": A, "W": W, "C": C, "P": P, "itemized": itemize, "adjusted": adjusted, "gifts": gifts, "refund": L["79"], "owed": L["80"],
                "cover": [("Arizona adjusted gross income", L["42"]), ("Deductions", L["43"] + L["44"]), ("Arizona taxable income", L["45"]), ("Tax", L["48"]), ("Credits used", L["48"] - L["52"]), ("Payments and refundable credits", L["59"])],
                "sheets": line_sheets(LABELS, amounts, {"Form 140": ("12", "19", "35", "42", "43", "45", "46", "52", "59")})}

    def property_tax(self, q, L, s1, data):
        """Form 140PTC pays people 65 or older, or on SSI, whose household has very little income. Only asked when their own income could be low enough."""
        own = L["12"] - L["30"] - s1.get("7", 0)
        x = q.get("property_tax_credit")
        if x is None:
            if own >= data["property_tax_credit"]["income_under"]:
                return
            raise InputError(f"{KEY}.property_tax_credit is missing. Arizona pays up to ${data['property_tax_credit']['most']} of property tax or rent back to people who are 65 or older, or get Supplemental Security Income, if their whole household had under ${data['property_tax_credit']['income_under']:,} of income, not counting Social Security. "
                             "See references/states/az.md, then answer true or false.")
        if flag(q, "property_tax_credit", KEY):
            raise Unsupported(f"They may get up to ${data['property_tax_credit']['most']} back for property tax or rent, on Arizona Form 140PTC. This skill doesn't fill that form yet. File it with Form 140, or alone if they don't have to file one. It was due April 15, 2026, or October 15, 2026 with an extension.")

    def summary(self, C, L):
        """Form 301, and what's left for next year."""
        S, forms = {"26": L["46"], "31": L["46"], "32": L["49"] + L["50"]}, list(C)
        S["33"] = max(0, S["31"] - S["32"])
        have = {f: C[f]["a"] + C[f]["b"] for f in forms}
        used = use_credits(have, {f: C[f]["expiring"] for f in forms}, S["33"])
        for f in forms:
            _, line, use, _ = CREDITS[f]
            S.update({f"{line}a": C[f]["a"], f"{line}b": C[f]["b"], f"{line}c": have[f], use: used[f]})
        S["25"], S["58"] = sum(have.values()), sum(used.values())
        S["60"] = S["58"]
        # A credit from the oldest year is gone if it isn't used now.
        left = {f: have[f] - max(used[f], C[f]["expiring"]) for f in forms}
        return S, {f: x for f, x in left.items() if x}

    def advice(self, fd, L, C, A, itemize, data, notes):
        status, year = fd["status"], data["year"]
        if itemize != fd["itemized"]:
            notes.append(f"The Arizona return {'itemizes even though the federal one takes the standard deduction' if itemize else 'takes the standard deduction even though the federal one itemizes'}. Arizona lets people choose separately, and this lowers the tax.")
        for form, x in C.get("left", {}).items():
            notes.append(f"Arizona credit left over from Form {form}: ${x:,}. Keep the form, and use it on the {year + 1} return. Each year's credit lasts five years.")
        if any((C[f]["gifts"] or {}).get(str(year + 1)) for f in CREDITS if f in C):
            notes.append(f"Some gifts made in {year + 1} earn their Arizona credit on this return. Don't claim them again for {year + 1}, and take them out of Arizona's deductions that year.")
        if A["6"] and fd["itemized"]:
            notes.append("The federal Schedule A deducts gifts that earned an Arizona credit. The IRS usually wants a gift reduced by the state credit it earned. Check \"state or local tax credit\" in Publication 526, and lower itemized_deductions.charity_cash if that fits.")
        r = data["estimated_payments"]
        if L["12"] > by_status(r["income_over"], status) and L["52"] - L["53"] - L["56"] >= r["tax_from"]:
            notes.append(f"Arizona may charge a penalty for paying too little during the year, because income was over ${by_status(r['income_over'], status):,}. Line 76 is left blank, and the state will send a bill if one applies. Form 221 works it out. Nothing is due if income was under that the year before.")

    # ------------------------------------------------ the forms

    def forms(self, ret, fd, st, private, folder):
        L, P, C, people, q, status = st["L"], st["P"], st["C"], fd["people"], ret[KEY], fd["status"]
        you, sp = people["taxpayer"], people.get("spouse")
        always = ("12", "14", "19", "20", "21", "22", "23", "35", "37", "42", "43", "45", "46", "48", "52", "59")
        person = self.person_values(ret, fd, private)
        v = {k: x for k, x in person.items() if k in FORM_140}
        v["phone"] = f"{person['phone_area']}-{person['phone']}" if "phone" in person else ""
        v.update({k: x for k, x in L.items() if k in FORM_140 and (x or k in always)})
        v.update({"name": full_name(you), "top_ssn": ssn(private.get("taxpayer_ssn")), "last_names_before": q["last_names_before"], "extension": bool(q.get("extension_filed")), "itemized": st["itemized"], "standard": not st["itemized"], "charity": bool(st["gifts"]),
                  "occupation": you.get("occupation"), "sp_occupation": (sp or {}).get("occupation")})
        v.update({k: x for k, x in (st["W"] if st["gifts"] else {}).items() if x})
        if status in ("hoh", "qss"):
            v["hoh_name"] = self.head_name(ret, fd)
        for letters, box, rows in (("cdef", "10", P["under"] + P["over"]), ("bcde", "11", P["parents"])):
            for x, d in zip(letters, rows):
                at = next(i for i, one in enumerate(fd["deps"], 1) if one is d)
                v.update({f"{box}{x}_first": given(d), f"{box}{x}_last": surname(d), f"{box}{x}_ssn": ssn(anyone_ssn(f"dependent {at}", private)), f"{box}{x}_relationship": d["relationship"], f"{box}{x}_months": str(d["months_lived_with_you"])})
                v.update({f"{box}{x}_65": True} if box == "11" else {f"{box}{x}_{'under' if d in P['under'] else 'over'}": True})
        more = {"more_dependents": len(P["under"] + P["over"]) > 3, "more_parents": len(P["parents"]) > 2}
        v.update(more)
        if st["refund"]:
            v.update({k: x for k, x in self.bank_values(private).items() if k != "deposit"})
        if not st["refund"] and not st["owed"]:
            v["79"] = 0
        pages = self.fill(folder, st, "140", v)
        out = [("Form 140 pages 1 and 2", pages[:2])]
        out += [(f"Form 140 page {n}", [pages[n - 1]]) for n, wanted in ((3, st["gifts"]), (4, any(more.values())), (6, L["W"])) if wanted]
        top = {"name": full_name(you), "ssn": ssn(private.get("taxpayer_ssn")), "top_name": full_name(you), "top_ssn": ssn(private.get("taxpayer_ssn"))}
        if sp:
            top.update({"sp_name": full_name(sp), "sp_ssn": ssn(private.get("spouse_ssn"))})
        if C:
            shown = {k: x for k, x in C["301"].items() if x or k in ("25", "26", "31", "33", "58", "60")}
            out.append(("Form 301", self.fill(folder, st, "301", {**top, **shown})))
            out += [(f"Form {f}", self.gift_pages(folder, st, f, C, top)) for f in CREDITS if f in C]
        if st["itemized"]:
            out.append((SCHEDULE_A_COPY, None))
        if st["adjusted"]:
            out.append(("Arizona Schedule A", self.fill(folder, st, "a", {**top, **{k: x for k, x in st["A"].items() if x or k in ("9", "10", "11", "13", "15")}})))
        return out

    def head_name(self, ret, fd):
        child = next((d for d in fd["deps"] if d["qualifying_child"]), None) or next(iter(fd["deps"]), None)
        return ret.get("qualifying_person_name") or (full_name(child) if child else "")

    def gift_pages(self, folder, st, form, C, top):
        """Page 3 is only for more than three gifts in a year."""
        x, v = C[form], {k: t for k, t in top.items() if k in MAPS[form]}
        lists = x["gifts"] or {}
        v.update({k: n for k, n in x.items() if k in MAPS[form] and n})
        for year, rows in lists.items():
            v.update({f"{year}_{i}_{column}": g[column] for i, g in enumerate(rows) for column in COLUMNS[form]})
        if form == "348":
            now = bool(C.get("323", {}).get("gifts"))
            v.update({"1a_Yes": now, "1a_No": not now, "1b_Yes": bool(lists), "1b_No": now and not lists, "1c_Yes": not lists, "1c_No": bool(lists)})
        pages = self.fill(folder, st, form, v)
        return pages if any(len(rows) > 3 for rows in lists.values()) else pages[:2]

    def filing(self, ret, fd, st, private):
        L, data, year = st["L"], st["data"], ret["tax_year"]
        write, attach = [], []
        if fd["status"] in ("hoh", "qss") and not self.head_name(ret, fd):
            write.append("Write the qualifying child's name on Form 140, page 1, beside box 5.")
        if L["53"]:
            attach.append("Put a copy of every W-2 and 1099 that shows Arizona tax behind the forms. Leave out the ones that don't.")
        return {"sign": "Form 140, page 2", "ssn_where": "They go at the top of every Arizona page, and beside each dependent on Form 140.", "bank_where": "on Form 140 page 2, line 79" if st["refund"] else "", "write": write, "attach": attach,
                "print": "Use white paper and black ink.", "stack": "Don't staple anything, not even a check.",
                "pay": f"Pay from a bank account at AZTaxes.gov. It's free. A card costs extra. Or make a check out to \"Arizona Department of Revenue\", write your Social Security number and \"Form 140, {year}\" on it, and lay it in with the return.",
                "address": data["mail"]["payment" if st["owed"] else "refund"], "online": "Paper returns are slow in Arizona. The state says a refund takes at least 8 to 10 weeks." if st["refund"] else ""}
