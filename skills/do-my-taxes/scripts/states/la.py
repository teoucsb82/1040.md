"""Louisiana, full-year residents: Form IT-540 with its schedules and worksheets, and Form R-19000A."""
from datetime import date

from pypdf import PdfReader

import pdfkit
from common import InputError, Unsupported, day, dollars, flag, money
from names import anyone_ssn, full_name, given, provider_id, ssn, surname
from states.base import State, line_sheets, percent, up_to

KEY = "louisiana"
KINDS = {"lasers": ("02", "Louisiana State Employees' Retirement"), "teachers": ("03", "Louisiana State Teachers' Retirement"), "federal": ("04", "Federal Retirement Benefits"),
         "railroad": ("05", "Other Retirement Benefits"), "exempt_system": ("05", "Other Retirement Benefits"), "other": ("", "")}
CODES = {"01": "Interest and Dividends on U.S. Obligations", **{code: words for code, words in KINDS.values() if code}, "06": "Annual Retirement Income, 65 or Older", "07": "Taxable Amount of Social Security", "08": "Native American Income",
         "09": "START Savings Program Contribution", "10": "Military Pay Exclusion", "11": "Road Home", "13": "Recreation Volunteer", "14": "Volunteer Firefighter", "16": "Voluntary Retrofit Residential Structure",
         "17": "Elementary and Secondary School Tuition", "18": "Expenses for Home-Schooled Children", "19": "Expenses for Quality Public Education", "27": "COVID-19 Relief Benefits", "28": "START K12 Savings Program Contributions",
         "30": "Certain Adoptions", "31": "Louisiana Fortify Homes Program Grants", "49": "Other"}
SCHOOL = {"private": ("17", "1"), "home": ("18", "2"), "public": ("19", "3")}
COSTS = {"tuition_and_fees": "Tuition and fees", "uniforms": "School uniforms", "books": "Textbooks or other materials", "supplies": "Supplies"}
EXEMPTIONS = ("military_pay", "recreation_volunteers", "volunteer_firefighters", "total_disability_income", "home_adaptations", "storm_retrofit_cost", "foster_care_adoptions", "tribal_income", "road_home", "fortify_homes_grant", "covid_relief")
CREDITS = ("child_care_staff", "stillborn_certificates", "pregnancy_funeral_costs", "infant_adoptions", "firearm_safety_cost", "fortified_roof", "scholarship_donation", "foster_care_donation", "playground_donation", "maternal_wellness_donation", "roof_costs_are_separate")
C_CODES = {"150": "Qualified Playgrounds", "190": "Donations to Maternal Wellness Center"}
F_CODES = {"66": "School Readiness Directors and Staff", "76": "Stillborn Child", "77": "Funeral, Pregnancy-Related Death", "78": "Adoption of Unrelated Infant"}
J_CODES = {"466": "Louisiana Fortified Roof", "424": "Donation to School Tuition Organization", "464": "Donation to Foster Care Organization", "465": "Firearm Safety Devices"}
CARRIED = {"scholarship_donation": "424", "foster_care_donation": "464", "firearm_safety": "465"}
DONATIONS = {"military_family_fund": ("2", "MFAF"), "coastal_restoration": ("3", "CP&RF"), "start": ("4", "START"), "wildlife": ("5", "WH&NHTF"), "cancer_board": ("6", "LCAB"), "food_bank": ("7", "LFBA"), "make_a_wish": ("8", "MAWFTGC&L"),
             "red_cross": ("9", "ARC"), "honor_guard": ("10", "LNGHGMF"), "dreams_come_true": ("11", "DCT"), "sexual_trauma_center": ("12", "STAR"), "maddies_footprints": ("13", "MADFP")}
PROOF = {"05": "a copy of each 1099-R from a retirement system the state exempts", "08": "papers that show the income was earned on the reservation", "13": "the recreation department's letter about the volunteer hours", "27": "a list of the COVID-19 relief with where it came from, and a copy of the federal Form 1040",
         "30": "the letter from the Department of Children and Family Services about the adoption", "49": "a list of the other exempt income, with papers that prove it", "66": "Form R-10615 from the state's child care registry", "76": "a certified copy of the fetal death certificate",
         "77": "the death certificate, a list of the funeral costs and the receipts", "78": "the adoption order, and the letter from the agency or attorney with the date the child was placed", "150": "the receipt for the playground donation", "190": "Form R-90156, the receipt from the maternal wellness center",
         "424": "Form R-10604, the receipt from the school tuition organization", "464": "Form R-68009, the receipt from the foster care organization", "465": "the receipt for the gun safe or lock", "466": "the state's letter approving the fortified roof credit"}
NOW, READY = "Nonrefundable Child Care Credit Worksheet", "Nonrefundable School Readiness Credit Worksheet"
RETIRED = "Worksheet for Code 06E"
LABELS = {
    "Form IT-540": {"wages": "Wages and income, when no federal return is required", "7": "Louisiana adjusted gross income", "8": "Louisiana standard deduction", "9A": "Federal itemized deductions", "9B": "Federal medical deduction", "9C": "Federal standard deduction",
                    "9D": "Excess federal itemized deductions", "10": "Louisiana taxable income", "11": "Louisiana income tax", "12": "Nonrefundable priority 1 credits", "13": "Tax after those credits", "14": "Refundable child care credit",
                    "14A": "Care costs that count", "14B": "Smallest of care costs and earnings", "15": "Refundable school readiness credit", "16": "Louisiana earned income credit", "17": "Other refundable priority 2 credits", "18": "Refundable priority 2 credits",
                    "19": "Tax after those credits", "20": "Refundable credits left over", "21": "Nonrefundable priority 3 credits", "22": "Adjusted Louisiana income tax", "23A": "Consumer use tax", "23B": "Electric and hybrid vehicle fee",
                    "24": "Total tax and fees", "25": "Refundable credits left over", "27": "Louisiana tax withheld", "28": "Credit carried forward from last year", "29": "Estimated payments", "30": "Extension payment", "31": "Credits and payments",
                    "32": "Overpayment", "34": "Adjusted overpayment", "35": "Donations", "36": "Left after donations", "37": "Credited to next year", "38": "Refund", "39": "Amount owed", "47": "Balance due"},
    "Schedule C": {**C_CODES, "6": "Nonrefundable priority 1 credits"},
    "Schedule D": {"1": "Adjusted overpayment", "2": "Military Family Assistance Fund", "3": "Coastal Protection and Restoration Fund", "4": "START Program", "5": "Wildlife Habitat and Natural Heritage Trust Fund", "6": "Louisiana Cancer Advisory Board",
                   "7": "Louisiana Food Bank Association", "8": "Make-A-Wish Foundation", "9": "American Red Cross", "10": "National Guard Honor Guard", "11": "Dreams Come True", "12": "Sexual Trauma Awareness and Response", "13": "Maddie's Footprints", "14": "Donations"},
    "Schedule E": {"1": "Federal adjusted gross income", "2A": "Interest from other states' bonds", "2B": "START money taken back out", "2C": "START K12 money taken back out", "3": "Income with additions", **{f"{k}E": x for k, x in CODES.items()}, "4H": "Exempt income", "5": "Louisiana adjusted gross income"},
    RETIRED: {f"{n}{c}": f"{words}, {who}" for n, words in (("1", "Retirement income"), ("2", "Part exempt another way"), ("3", "The rest"), ("5", "Exempt at 65 or older")) for c, who in (("a", "taxpayer"), ("b", "spouse"))},
    "School Expense Deduction Worksheet": {"17E": "Private school", "18E": "Home school", "19E": "Public school"},
    "Schedule F": {**{f"{k}F": x for k, x in F_CODES.items()}, "9": "Other refundable priority 2 credits"},
    "Schedule J": {"1": "Federal child care credit", "2": "Nonrefundable child care credit", "3": "Child care credit from earlier years", "4": "Nonrefundable school readiness credit", "5": "School readiness credit from earlier years", **J_CODES, "16": "Nonrefundable priority 3 credits"},
    "Refundable Child Care Credit Worksheet": {"3": "Care costs that count", "4": "Your earned income", "5": "Your spouse's earned income, or yours", "6": "Smallest of lines 3, 4 and 5", "7": "Federal adjusted gross income", "9": "Line 6 times the rate", "11": "Refundable child care credit"},
    "Refundable School Readiness Credit Worksheet": {"1": "Refundable child care credit", "4": "Refundable school readiness credit"},
    NOW: {"1": "Federal child care credit", "2": "Part of it Louisiana gives", "2A": "The same, with high income", "3": "Louisiana tax left", "5": "Louisiana tax left", "6": "Credit from earlier years", "7": "Tax left after that", "8": "Earlier credit kept for next year",
          "10": "Tax left after that", "11": "This year's credit", "12": "Tax left after both", "15": "This year's credit kept for next year"},
    READY: {"1": "This year's child care credit", "4": "This year's school readiness credit", "5": "Louisiana tax left", "6": "Child care credits used", "7": "Tax left after those", "9": "Tax left after those", "10": "Credit from earlier years", "11": "Tax left after that",
            "12": "Earlier credit kept for next year", "14": "Tax left after that", "15": "This year's credit", "16": "Tax left after both", "19": "This year's credit kept for next year"},
    "Form R-19000A": {"Total": "Electric and hybrid vehicle fees"},
}
ALWAYS = {"Form IT-540": ("7", "10", "11", "13", "22", "24", "31"), "Schedule E": ("1", "3", "5"), "Refundable Child Care Credit Worksheet": ("7",)}

BOXES = {"wages": "FEDWAG", "7": "FEDAGI", "8": "LASTDED", "9A": "FEDITM", "9B": "STDDED", "9C": "EXCESS", "9D": "FEDTAX", "10": "LATXBL", "11": "LATAX", "12": "ONRP1CRS", "13": "TLNRP1CRS", "14": "RFCCC", "14A": "QRFCCC", "14B": "RFCCCW6",
         "15": "RFSRCR", "16": "LAEIC", "17": "INSCRDREDUCED", "18": "ORP2CRS", "19": "TLRFP2CRS", "20": "OPARP2C", "21": "NRP3CRS", "22": "ADLATX", "23A": "USETAX", "23B": "E&HVRUFEE", "24": "INUSTX", "25": "OPORP2C", "27": "TAXWTH", "28": "AMTFWD",
         "29": "ESTPAY", "30": "EXTPAY", "31": "TTLCR&PAY", "32": "OPYMNT", "34": "ADJOPT", "35": "TOTALDONATIONS", "36": "SUBTOT", "37": "CRDFWD", "38": "REFUND", "39": "TAXDUE", "47": "TTLDUE"}
STAR_ROWS = (("5", "Five", "and multiply the number by 20            i_2", "6"), ("4", "Four", "ii_2", "7"), ("3", "Three", "iii_2", "8"), ("2", "Two", "and multiply the number by 50            iv_2", "9"))
MAPS = {
    "it-540": {
        **BOXES, "first": "PRMFN", "mi": "PRMMN", "last": "PRMLN", "suffix": "PRMSFX", "sp_first": "SPOFN", "sp_mi": "SPOMN", "sp_last": "SPOLN", "sp_suffix": "SPOSFX", "street": "STADDR", "unit_type": "UT", "unit": "UN", "city": "CITY", "state": "STATE", "zip": "ZIPCD",
        "ssn": "PRMSSN", "sp_ssn": "SPOSSN", "phone": "PHNNUM", "born": "YDOB", "sp_born": "SDOB", "status": "FILSTA", "hoh_person": "ND", "qss_person": "ND(2)", "65": "EXM65A/Yes", "sp_65": "EXMBA/Yes", "dependents": "EXMT6B", "letters": "LSTNAM", "name": "Your Name",
        **{f"dep{n}_{k}": f"{box}(6C).{n}" for n in range(8) for k, box in (("first", "FN"), ("last", "LN"), ("ssn", "SSN"), ("who", "Relationship"), ("born", "BD"))},
        "no_federal": "FEDNRQ/Yes", "used_e": "SDE/Yes", **{f"stars{n}": f"REF{n}ST" for n in "5432"}, "no_use_tax": "22A_USE_NO/no", "use_tax": "22A_USE_YS/Yes", "no_fee": "22B_USE_NO/no", "fee": "22B_USE_YS/Yes", "refund_by": "REFUNDOPT",
        "checking": "CHECKING/1", "savings": "SAVINGS/yes", "us_bank": "OUTSIDEUS.N/yes", "routing": "BKROUTING", "account": "BKACCT", "email": "Email Address",
        **{f"C{n}_{k}": f"SchC{box}{n + 4}" for n in range(1, 5) for k, box in (("what", "Descript"), ("code", "Code"), ("amount", "CrAmt"))}, "C6": "SchCTotalCredits",
        "D1": "ADJOVERPAY", **{f"D{line}": box for line, box in DONATIONS.values()}, "D14": "TTLDONATIONS",
        "below_zero": "NEGAGI/Yes", "E1": "SchEFedAGI", "E2A": "I&DOtherState", "E2B": "RecapSTART", "E2C": "SchETuitionOrg", "E3": "SchETtlIncome", "E4H": "ExIncFedTax", "E5": "LaAGI_IRC280C",
        **{f"E{n}_{k}": box for n, c in enumerate("ABCDEFG", 1) for k, box in (("what", f"SDED{n}"), ("code", f"SDEC{n}"), ("amount", f"SDE4{c}"))},
        **{f"{who}_{code}": f"{box} ({code}E)" for code in ("02", "03", "04", "05") for who, box in (("taxpayer", "TDR"), ("spouse", "SDR"))}, "system": "PNS (05E)", "payer": "PNS (06E)", "identify": "Identify (49E)",
        **{f"S{n}_{k}": f"{box}.{n}" for n in range(6) for k, box in (("child", "Name of Qualifying Dependent"), ("school", "Name of School"))}, **{f"S{n}_{c}": f"{c}{'ABCDEF'[n]}/{'1' if n == 0 else c}" for n in range(6) for c in "123"},
        **{f"S{n}_row{i}": f"Qualifying Expense({'ABCDEF'[n]}).{i}" for n in range(6) for i in range(6)}, "S17": "SchE_17E", "S18": "SchE_18E", "S19": "SchE_19E",
        **{f"F{n}_{k}": f"SchF{box}{n + 1}" for n in range(1, 6) for k, box in (("what", "Descript"), ("code", "Code"), ("amount", "CrAmt"))}, "F9": "SchFTotalCredits",
        "J1": "FEDCCC", "J2": "NRCCC", "J3": "CCCFWD", "J4": "NRSRCD", "J5": "NRSRFW", **{f"Jstars{n}": f"NR{n}STR" for n in "5432"}, **{f"J{n}_{k}": f"SchJ{box}{n + 5}" for n in range(1, 7) for k, box in (("what", "Descript"), ("code", "Code"), ("amount", "CrAmt"))},
        "J16": "SchJTotalCredits",
        **{f"p{n}_{k}": f"{box}Row{n}" for n in range(1, 6) for k, box in (("name", "Care providers name"), ("address", "Address number street apartment number city state and ZIP"), ("id", "Identifying number SSN or EIN"), ("paid", "Amount paid See instructions"))},
        **{f"q{n}_{k}": box for n in range(1, 6) for k, box in (("first", f"Qualifying persons name First LastRow{n}"), ("last", f"Qualifying persons name First LastRow{n}_2"), ("ssn", f"Qualifying persons Social Security NumberRow{n}"),
                                                                ("cost", f"Qualified expenses you incurred and paid in 2012 for the person listed in column ERow{n}"))},
        **{f"R{k}": box for k, box in (("3", "3"), ("4", "4"), ("5", "5"), ("6", "6"), ("7", "7_2"), ("8", "8"), ("9", "X 9"), ("11", "X 5011"))},
        "Q1": "1_3", "Q4": "4_2", "Q3": "Add lines i through iv and enter the result Be sure to include the decimal                       3", "Q3c": "undefined_10", **{f"Q{n}_{k}": box for n, word, whole, cents in STAR_ROWS for k, box in (("n", f"{word} Star Facility_2"), ("x", whole), ("c", f"undefined_{cents}"))},
        "eic1": "1_4", "eic3": "3_2",
        **{f"N{k}": "WS2" if k == "2" else f"WS.A.{k}" for k in [*LABELS[NOW], "1A"]}, **{f"W{k}": f"WS.B.{k}" for k in LABELS[READY]}, "W3": "WS.B.3A", "W3c": "WS.B.3B",
        **{f"W{n}_{k}": box for n, row in (("5", "i"), ("4", "ii"), ("3", "iii"), ("2", "iv")) for k, box in (("n", f"WS.B.2.{n}SF"), ("x", f"WS.B.2.5SF({row}).1"), ("c", f"WS.B.2.5SF({row}).2"))}},
    "r-19000a": {"name": "First and Last Name", "ssn": "Your Social Security Number", "total": "Total amount of fees due on this page",
                 **{f"{k}{n}": f"{box}{'_2' * (n == 2)}" for n in (1, 2) for k, box in (("make", "Make"), ("model", "Model"), ("year", "Year"), ("electric_fee", "Electric Vehicle 110 or prorated fee"), ("hybrid_fee", "Hybrid Vehicle 60 or prorated fee"), ("sold_on", "Transaction Date mmddyyyy"))},
                 **{f"{k}{n}": box for n in (1, 2) for k, box in (("all_year", f"VO{n} 1/yes"), ("obtained", f"VO{n} 2/{'Yes' if n == 1 else 'yes'}"), ("obtained_on", f"date {n}.1"), ("sold", f"VO{n} 3/yes"), ("sold_date", f"date {n}.2"), ("traded", f"VO{n} 4/yes"), ("traded_date", f"date {n}.3"),
                                                                  ("bus", f"VO{n} 6/yes"), ("electric", f"Vehicle Type {n}/Electric"), ("hybrid", f"Vehicle Type {n}/Hybrid"))}},
}


def tax(income, data):
    """Line 11: a flat rate, to the nearest dollar."""
    return percent(income, data["tax_percent"])


def readiness(credit, stars, data):
    """(the school readiness credit, the total the worksheet multiplies by). stars is {rating: children}."""
    times = sum(data["stars"][n] * children for n, children in stars.items())
    return percent(credit, times), f"{times / 100:.2f}"


def spend(room, carried, credit, names):
    """The second half of both nonrefundable worksheets: older credit goes first. (used of this year's, used of the older, lines, left of this year's, left of the older)
    names are the worksheet's lines for: tax left, older credit, tax after it, older credit left, tax after it again, this year's, tax after both, this year's left."""
    if room <= 0:
        return 0, 0, {}, credit, carried
    W = dict(zip(names, (room, carried, room - carried)))
    if room <= carried:
        W[names[3]] = carried - room
        return 0, room, W, credit, carried - room
    room -= carried
    W.update(zip(names[4:], (room, credit, room - credit)))
    if credit > room:
        W[names[7]] = credit - room
    return min(credit, room), carried, W, max(0, credit - room), 0


def padded(n, boxes):
    """A number for a row of one-digit boxes. The last digit goes in the last box, next to the printed cents."""
    text = str(n)
    if len(text) > boxes:
        raise Unsupported(f"${n:,} doesn't fit in the {boxes} boxes Louisiana's form has for it.")
    return text.rjust(boxes)


def split(hundredths):
    whole, cents = f"{hundredths / 100:.2f}".split(".")
    return whole, cents


class Louisiana(State):
    CODE, NAME, KEY, AGENCY = "LA", "Louisiana", KEY, "Louisiana Department of Revenue"
    MAPS = MAPS
    FULL_NAMES = True
    WANTS_EMPLOYER_IDS = False
    OPTIONAL = ("extension_payment", "apply_to_next_year", "donations")

    # ------------------------------------------------ the math

    def compute(self, ret, fd, q, data, notes):
        self.stop_on(q, other_adjustments="They have something on Louisiana's Schedule E that this skill can't work out, such as bonus depreciation, a pass-through entity's tax election, a digital nomad's pay or the sale of a business.",
                     other_credits="They have a Louisiana credit that this skill can't work out, such as the one for tax paid to another state, or a business credit. Without it the return would leave out money.")
        F, status, people = fd["f1040"], fd["status"], fd["people"]
        held = dollars(sum(self.withheld(ret, fd).values()))
        first = flag(q, "filed_before", KEY) is False
        required = self.required(fd, q, data)
        L, E, exempt, P, school, C, detail = {}, {}, [], {}, [], [], {"dates": {}, "systems": [], "payers": [], "other": []}
        credits = self.answers(q, "credits", CREDITS, "It's for credits this skill can work out.")
        self.one_benefit(q, credits)
        if required:
            E, exempt, P, school = self.schedule_e(ret, fd, q, data, notes, detail)
            L["7"] = E["5"] if E else max(0, F["11b"])
            L["8"] = data["standard_deduction"][status]
            if fd["itemized"]:
                L["9A"], L["9B"], L["9C"] = fd["sa"]["17"], fd["sa"].get("4", 0), data["federal_standard_deduction"][status]
                L["9D"] = max(0, L["9B"] - L["9C"])
            L["10"] = max(0, L["7"] - L["8"] - L.get("9D", 0))
            L["11"] = tax(L["10"], data)
            C = self.schedule_c(credits, L["11"], data)
            if C:
                L["12"] = sum(n for *_, n in C)
            L["13"] = max(0, L["11"] - L.get("12", 0))
            if L["13"] and F["11b"] < self.threshold(fd) and not self.has_to_file(fd) and not fd["claimed"]:
                notes.append(f"Louisiana charges no income tax when the IRS doesn't require a federal return. Their income is low enough that it might not be required. Check the filing chart in the Form 1040 instructions, and set {KEY}.must_file_federal to false if so. It would save ${L['13']:,}.")
        else:
            L["wages"], L["13"] = max(0, F["9"]), 0

        # Refundable credits
        R, stars = self.care(fd, q, data, notes)
        if R.get("11"):
            L["14"], L["14A"], L["14B"] = R["11"], R["3"], R["6"]
        Q = {}
        if R.get("11") and stars:
            Q["1"] = R["11"]
            Q["4"], Q["times"] = readiness(R["11"], stars, data)
            L["15"] = Q["4"]
        if F["27a"]:
            L["16"] = percent(F["27a"], data["earned_income_percent"])
        SF = self.schedule_f(credits, fd, data)
        if SF:
            L["17"] = sum(n for *_, n in SF)
        L["18"] = sum(L.get(k, 0) for k in ("14", "15", "16", "17"))
        L["19"], L["20"] = max(0, L["13"] - L["18"]), max(0, L["18"] - L["13"])

        # Nonrefundable credits that come after those
        J, other_j, N, W, times = self.schedule_j(fd, q, credits, L["19"], stars, data, notes)
        if J:
            L["21"] = J["16"]
        L["22"] = L["19"] - L.get("21", 0)
        L["23A"] = percent(self.amount(q, "untaxed_purchases", "It's what they bought for their home without sales tax, such as online or out of state."), data["use_tax_percent"])
        cars = self.vehicles(q, data)
        L["23B"] = sum(c["fee"] for c in cars)
        L["24"] = L["22"] + L["23A"] + L["23B"]

        # Payments
        L["25"], L["27"], L["28"], L["29"], L["30"] = L["20"], held, self.last_years_credit(q, "It's line 36 of last year's Form IT-540."), self.estimated(ret), self.extension(q)
        L["31"] = sum(L[k] for k in ("25", "27", "28", "29", "30"))
        over, D = max(0, L["31"] - L["24"]), self.donations(q)
        L["32"] = L["34"] = over
        L["35"] = sum(D.values())
        L["36"] = over - L["35"]
        L["37"] = dollars(money(q.get("apply_to_next_year"), f"{KEY}.apply_to_next_year"))
        L["38"] = L["36"] - L["37"]
        if L["38"] < 0:
            raise InputError(f"{KEY}.apply_to_next_year and {KEY}.donations come to more than the overpayment of ${over:,}.")
        if L["31"] <= L["24"]:
            L["39"] = L["47"] = L["24"] - L["31"]
        if D:
            D.update({"1": over, "14": L["35"]})
        if L["22"] - L["25"] - L["27"] - L["28"] - L["29"] > data["underpayment_over"][status]:
            notes.append(f"Louisiana may add a penalty, because more than ${data['underpayment_over'][status]:,} of the tax wasn't paid during the year. Lines 33 and 46 are left blank. Form R-210R works it out and lists the exceptions, such as having paid as much as last year's tax.")

        cover = [("Louisiana adjusted gross income (line 7)", L["7"]), ("Taxable income (line 10)", L["10"]), ("Tax (line 11)", L["11"])] if required else [("Louisiana tax, because no federal return is required", 0)]
        cover += [(name, L[k]) for name, k in (("Refundable credits (line 18)", "18"), ("Nonrefundable credits (line 21)", "21"), ("Use tax (line 23A)", "23A"), ("Electric and hybrid vehicle fee (line 23B)", "23B"), ("Tax withheld (line 27)", "27")) if L.get(k)]
        by = lambda rows, letter: {f"{code}{letter}": n for code, _, n in rows}
        sheets = line_sheets(LABELS, {
            "Form IT-540": L, "Schedule C": {**by(C, ""), "6": L.get("12", 0)}, "Schedule D": D, "Schedule E": {**E, **by(exempt, "E")}, RETIRED: P, "School Expense Deduction Worksheet": {f"{SCHOOL[k][0]}E": sum(x["deduction"] for x in school if x["kind"] == k) for k in SCHOOL},
            "Schedule F": {**by(SF, "F"), "9": L.get("17", 0)}, "Schedule J": {**J, **by(other_j, "")}, "Refundable Child Care Credit Worksheet": R if R.get("11") else {}, "Refundable School Readiness Credit Worksheet": Q, NOW: N, READY: W, "Form R-19000A": {"Total": L["23B"]}}, ALWAYS)
        return {"refund": L["38"], "owed": L.get("39", 0), "cover": cover, "sheets": sheets, "L": L, "E": E, "exempt": exempt, "P": P, "school": school, "C": C, "D": D, "F": SF, "J": J, "other_j": other_j, "R": R, "Q": Q, "N": N, "W": W, "times": times,
                "stars": stars, "cars": cars, "first": first, "detail": detail, "required": required}

    def answers(self, q, key, allowed, why):
        x = q.get(key)
        if not isinstance(x, dict) or set(x) - set(allowed):
            extra = ", ".join(sorted(set(x) - set(allowed))) if isinstance(x, dict) else ""
            raise InputError(f"{KEY}.{key} {f'has something it does not take: {extra}' if extra else 'is missing'}. {why} It takes {', '.join(allowed)}. Use {{}} if none.")
        return x

    # ------------------------------------------------ is a federal return required

    def threshold(self, fd):
        """The IRS filing chart: the standard deduction, with the extra for each person 65 or older."""
        x, status = fd["data"], fd["status"]
        old = sum(p["_born"] < date.fromisoformat(x["born_before_for_65"]) for p in fd["people"].values())
        return x["standard_deduction"][status] + old * x["extra_standard_deduction"][status]

    def has_to_file(self, fd):
        return bool(fd["s2"] or fd["s8962"] or fd["se"])

    def required(self, fd, q, data):
        required = flag(q, "must_file_federal", KEY)
        if not required and (fd["f1040"]["11b"] >= self.threshold(fd) or self.has_to_file(fd)):
            raise InputError(f"{KEY}.must_file_federal is false, but this return has enough income, or a tax or insurance credit, that makes the IRS require one. Set it to true.")
        return required

    # ------------------------------------------------ Schedule E

    def schedule_e(self, ret, fd, q, data, notes, detail):
        """(lines, [(code, words, amount)], the worksheet for people 65 or older, the school worksheet's columns)"""
        F, more = fd["f1040"], self.answers(q, "additions", ("start_refund", "start_k12_refund"), "It's money that came back out of a START account and wasn't used for school, if they left it out of income when they put it in.")
        E = {"1": F["11b"], "2A": dollars(sum(x for *_, x in self.other_bonds(ret, "It's the part from Louisiana and its parishes, cities and agencies, from a US territory, or from another state's bonds they have owned since before 1980."))),
             **{line: self.amount(more, f"additions.{key}", "") if key in more else 0 for line, key in (("2B", "start_refund"), ("2C", "start_k12_refund"))}}
        E["3"] = max(0, sum(E.values()))
        X = {"01": self.government_interest(fd, q), "07": F["6b"]}
        P = self.retirement(ret, fd, data, notes, X, detail)
        for code, key in (("09", "start"), ("28", "start_k12")):
            X[code] = self.start(q, f"{key}_savings", data[key][fd["status"]])
        school = self.school(q, fd, data)
        for x in school:
            X[SCHOOL[x["kind"]][0]] = X.get(SCHOOL[x["kind"]][0], 0) + x["deduction"]
        self.other(fd, q, data, notes, X, detail)
        exempt = [(code, CODES[code], X[code]) for code in sorted(X) if X[code]]
        if len(exempt) > 7:
            raise Unsupported("Louisiana's Schedule E has room for seven kinds of exempt income, and they have more. LaTAP, the state's free website, can take them.")
        E["4H"] = sum(n for *_, n in exempt)
        E["5"] = max(0, E["3"] - E["4H"])
        return E if exempt or E["2A"] or E["2B"] or E["2C"] else {}, exempt, P, school

    def retirement(self, ret, fd, data, notes, X, detail):
        P = {f"{n}{c}": 0 for n in "123" for c in "ab"}
        columns, r = {"taxpayer": "a", "spouse": "b"}, data["retirement"]
        for x, name, taxed in self.taxed_retirement(ret, fd["f1040"]):
            kind, who = x.get("louisiana_kind"), x.get("owner") or "taxpayer"
            if kind not in KINDS:
                raise InputError(f"{name}: louisiana_kind is missing. It's lasers for the State Employees' Retirement System, teachers for the Teachers' Retirement System, federal for a federal or military pension, railroad for railroad retirement, "
                                 "exempt_system for another Louisiana public system on the state's list, or other.")
            code = KINDS[kind][0]
            P[f"1{columns[who]}"] += taxed
            if code:
                P[f"2{columns[who]}"] += taxed
                X[code] = X.get(code, 0) + taxed
                self.when_retired(x, name, detail["dates"].setdefault(code, {}), who)
                if code == "05":
                    system = "Railroad Retirement, R.S. 47:44.2" if kind == "railroad" else str(x.get("louisiana_system") or "")
                    if not system:
                        raise InputError(f"{name}: louisiana_system is missing. Louisiana wants the retirement system's name. Use one from the state's list, in references/states/la.md.")
                    detail["systems"].append(system)
            else:
                P[f"3{columns[who]}"] += taxed
        for who, c in columns.items():
            born = fd["people"][who]["_born"] if who in fd["people"] else None
            if born and P[f"3{c}"] and born == date.fromisoformat(r["born_by_65"]).replace(year=data["year"] - 64, month=1, day=1):
                notes.append(f"Someone born on January 1, {born.year} is 65 at the end of {data['year']} for the IRS. Louisiana doesn't say if it counts that way, so the 65 or older exemption isn't taken. The Department of Revenue can say: 855-307-3893.")
            if born and born <= date.fromisoformat(r["born_by_65"]):
                P[f"5{c}"] = min(P[f"3{c}"], r["most"])
        X["06"] = P.get("5a", 0) + P.get("5b", 0)
        detail["payers"] = list(dict.fromkeys(x.get("payer") or "" for x, *_ in self.taxed_retirement(ret, fd["f1040"]) if x["louisiana_kind"] == "other" and P.get(f"5{columns[x.get('owner') or 'taxpayer']}")))
        return P if X["06"] else {}

    def when_retired(self, x, name, dates, who):
        when = x.get("louisiana_retired")
        if when:
            d = day(f"{when}-01", f"{name} louisiana_retired, as a year and month like 2015-06,")
            dates.setdefault(who, f"{d:%m%Y}")

    def start(self, q, key, limit):
        rows, paid, room = q.get(key), {}, {}
        if not isinstance(rows, list):
            raise InputError(f"{KEY}.{key} is missing. What did they put into {'START K12' if 'k12' in key else 'START'} accounts they own? [{{\"beneficiary\": \"Ana Sample\", \"contributed\": 500, \"unused_from_earlier_years\": 0}}]. Use [] if nothing.")
        for i, x in enumerate(rows, 1):
            who = " ".join(str(x.get("beneficiary") or "").lower().split())
            if not who:
                raise InputError(f"{KEY}.{key}[{i}]: beneficiary is missing. Louisiana has a limit for each one.")
            paid[who] = paid.get(who, 0) + self.amount(x, f"{key}[{i}].contributed", "It's what they put in during the year.")
            room[who] = room.get(who, limit) + self.amount(x, f"{key}[{i}].unused_from_earlier_years", "It's the part of earlier years' limits they never used since opening the account.")
        return sum(min(n, room[who]) for who, n in paid.items())

    def school(self, q, fd, data):
        rows, r, used, out = q.get("school_costs"), data["school"], {}, []
        if not isinstance(rows, list):
            raise InputError(f"{KEY}.school_costs is missing. What did they pay a school, or for home school, from kindergarten to grade 12? Use [] if nothing. See references/states/la.md.")
        children = {f"dependent {n}": d for n, d in enumerate(fd["deps"], 1)}
        for i, x in enumerate(rows, 1):
            name, who, kind = f"{KEY}.school_costs[{i}]", x.get("who"), x.get("kind")
            if who not in children or kind not in SCHOOL:
                raise InputError(f"{name}: who is one of their dependents, like \"dependent 1\", and kind is private, home or public.")
            costs = [self.amount(x, f"school_costs[{i}].{k}", "It's what they paid for things the school requires.") for k in COSTS]
            if kind == "home":
                wrong = [k for k, n in zip(COSTS, costs) if n and k != "books"]
                if wrong:
                    raise InputError(f"{name}: {' and '.join(wrong)} must be 0. For home school, the law only names textbooks and curricula, and those go in books.")
            whole = sum(costs)
            if whole:
                deduction = min(whole if kind == "private" else percent(whole, r["half_percent"]), r["most"] - used.get(who, 0))
                used[who] = used.get(who, 0) + deduction
                out.append({"kind": kind, "child": full_name(children[who]), "school": "home-schooled" if kind == "home" else str(x.get("school") or ""), "costs": costs, "whole": whole, "deduction": deduction})
                if not out[-1]["school"]:
                    raise InputError(f"{name}: school is missing. It's the school's name.")
        if len(out) > 6:
            raise Unsupported("Louisiana's School Expense Deduction Worksheet has six columns, and they have more students than that.")
        return out

    def other(self, fd, q, data, notes, X, detail):
        """The exemptions few people have."""
        x, people = self.answers(q, "other_exemptions", EXEMPTIONS, "It's for a few kinds of income Louisiana doesn't tax."), fd["people"]
        if "military_pay" in x:
            pay = self.by_person(x, "military_pay", people, "It's active duty pay for service outside Louisiana.")
            for who, n in pay.items():
                if n > dollars(self.wages(fd, who)):
                    raise InputError(f"{KEY}.other_exemptions.military_pay is more than the {who}'s wages.")
            X["10"] = sum(min(n, data["military_pay_most"]) for n in pay.values())
        helpers = {code: self.listed(x, key, people) for code, key in (("13", "recreation_volunteers"), ("14", "volunteer_firefighters"))}
        X["14"] = len(helpers["14"]) * data["volunteer"]
        X["13"] = len([who for who in helpers["13"] if who not in helpers["14"]]) * data["volunteer"]
        if set(helpers["13"]) & set(helpers["14"]):
            notes.append("Someone was both a recreation volunteer and a volunteer firefighter. The law reads like one deduction for each person, so this return takes one.")
        X["30"] = len(self.listed(x, "foster_care_adoptions", [f"dependent {n}" for n in range(1, len(fd["deps"]) + 1)])) * data["foster_care_adoption"]
        for code, key in (("08", "tribal_income"), ("11", "road_home"), ("31", "fortify_homes_grant"), ("27", "covid_relief")):
            X[code] = self.amount(x, f"other_exemptions.{key}", "") if key in x else 0
        if "storm_retrofit_cost" in x:
            r = data["retrofit"]
            half = percent(self.amount(x, "other_exemptions.storm_retrofit_cost", ""), r["percent"])
            X["16"] = min(half, r["most"])
            if half > r["most"]:
                notes.append(f"Louisiana's form stops the storm retrofit deduction at ${r['most']:,}. That's the limit for {data['year']}. A higher one starts with 2026.")
        disability = sum(self.by_person(x, "total_disability_income", people, "It's pay for a permanent, total disability.", data["total_disability_most"]).values()) if "total_disability_income" in x else 0
        home = 0
        if "home_adaptations" in x:
            r = data["home_adaptations"]
            home = min(self.amount(x, "other_exemptions.home_adaptations", ""), r["most"])
            if fd["f1040"]["9"] > r["income"]:
                home = 0
                notes.append(f"The deduction for adapting a home for a disability is only for families with income of ${r['income']:,} or less, so it's left out.")
        detail["other"] = [words for words, n in (("Disability income, R.S. 47:44.1(B)", disability), ("Home adaptations, R.S. 47:59.1", home)) if n]
        X["49"] = disability + home

    def one_benefit(self, q, credits):
        """Stop when the same roof or the same child is in two places."""
        x = self.answers(q, "other_exemptions", EXEMPTIONS, "It's for a few kinds of income Louisiana doesn't tax.")
        twice = set(map(str, credits.get("infant_adoptions") or [])) & set(map(str, x.get("foster_care_adoptions") or []))
        if twice:
            raise InputError(f"{KEY}: {' and '.join(sorted(twice))} is in both infant_adoptions and foster_care_adoptions. Each child only counts once: infant_adoptions for a private adoption, and foster_care_adoptions for one from foster care.")
        if self.asked(credits, "fortified_roof"):
            if money(x.get("fortify_homes_grant")):
                raise InputError(f"{KEY}: they can't have both the fortified roof credit and a Fortify Homes grant. Take fortified_roof out.")
            if money(x.get("storm_retrofit_cost")) and not flag(credits, "roof_costs_are_separate", f"{KEY}.credits"):
                raise InputError(f"{KEY}: the fortified roof credit and the storm retrofit deduction can't be for the same costs. Take the roof out of storm_retrofit_cost, then answer true to roof_costs_are_separate.")

    def listed(self, x, key, allowed):
        who = x.get(key, [])
        if not isinstance(who, list) or len(set(map(str, who))) != len(who) or set(map(str, who)) - set(allowed):
            raise InputError(f"{KEY}: {key} is a list of people. It takes {' and '.join(allowed) or 'nobody on this return'}.")
        return who

    # ------------------------------------------------ credits

    def schedule_c(self, x, owed, data):
        out = []
        if x.get("playground_donation"):
            r = data["playground"]
            out.append(("150", min(percent(self.amount(x, "credits.playground_donation", ""), r["percent"]), r["most"])))
        if x.get("maternal_wellness_donation"):
            r = data["maternal_wellness"]
            out.append(("190", min(percent(self.amount(x, "credits.maternal_wellness_donation", ""), r["percent"]), owed * r["tax_percent"] // 100)))
        return [(code, C_CODES[code], n) for code, n in out if n]

    def schedule_f(self, x, fd, data):
        staff = self.people_in(x, "child_care_staff", fd["people"], "It's their level in the state's child care registry, 1 to 4.") if "child_care_staff" in x else {}
        if any(str(n) not in data["child_care_staff"] for n in staff.values()):
            raise InputError(f"{KEY}.credits.child_care_staff is each person's level, 1 to 4. It's on Form R-10615.")
        births = x.get("stillborn_certificates") or 0
        if isinstance(births, bool) or not isinstance(births, int) or births < 0:
            raise InputError(f"{KEY}.credits.stillborn_certificates is a number of certificates.")
        funeral = self.amount(x, "credits.pregnancy_funeral_costs", "") if "pregnancy_funeral_costs" in x else 0
        adopted = self.listed(x, "infant_adoptions", [f"dependent {n}" for n in range(1, len(fd["deps"]) + 1)])
        rows = (("66", sum(data["child_care_staff"][str(n)] for n in staff.values())), ("76", births * data["stillborn"]), ("77", min(funeral, data["pregnancy_funeral_most"])), ("78", len(adopted) * data["infant_adoption"]))
        return [(code, F_CODES[code], n) for code, n in rows if n]

    def care(self, fd, q, data, notes):
        """The refundable worksheet, and {star rating: children under 6}. The worksheet is empty with too much income."""
        c, r = fd["care"], data["care"]
        kids = [p for p in c["people"] if p["who"] != "spouse" and not p["over_12"]] if c else []
        if not kids:
            return {}, {}
        x, stars = self.people_in(q, "child_care_stars", [p["who"] for p in kids], "It's the Quality Start rating of each child's day care, 1 to 5, from Form R-10614, like {\"dependent 1\": 4}. Leave out children 6 or older all year, and places without a rating."), {}
        for p in kids:
            n = x.get(p["who"])
            if n is None:
                continue
            if str(n) not in data["stars"]:
                raise InputError(f"{KEY}.child_care_stars is a rating from 1 to 5.")
            if p["_born"] <= date(data["year"] - data["stars_age"], 1, 1):
                raise InputError(f"{KEY}.child_care_stars is only for children under {data['stars_age']}. Leave {p['first']} out.")
            if p["_born"].year == data["year"] - data["stars_age"]:
                notes.append(f"{p['first']} turned {data['stars_age']} in {data['year']}. The school readiness credit only counts a day care they went to before that birthday.")
            if data["stars"][str(n)]:
                stars[str(n)] = stars.get(str(n), 0) + 1
        agi, f = fd["f1040"]["11b"], c["lines"]
        if agi > r["refundable_agi"]:
            return {}, stars
        if len(kids) < len(c["people"]):
            notes.append("Louisiana's refundable child care worksheet is only for children under 13, so the care for an older person is left out.")
        most = (r["one"] if len(kids) == 1 else r["two_or_more"]) - f.get("28", 0)
        R = {"3": max(0, min(most, sum(p["expenses"] for p in kids))), "4": f["4"], "5": f["5"], "7": agi, "8": up_to(r["rows"], agi, 0)}
        R["6"] = min(R["3"], R["4"], R["5"])
        R["9"] = percent(R["6"], R["8"])
        R["11"] = percent(R["9"], r["refundable_percent"])
        return R, stars

    def schedule_j(self, fd, q, x, room, stars, data, notes):
        """(lines 1 to 5 and 16, the other rows, both worksheets, what the stars multiply by)"""
        r, agi, federal = data["care"], fd["f1040"]["11b"], (fd["s3"] or {}).get("2", 0)
        old = self.answers(q, "credit_carryforwards", ("child_care", "school_readiness", *CARRIED), "It's credit from earlier Louisiana returns that hasn't been used or run out.")
        old = {k: self.amount(old, f"credit_carryforwards.{k}", "") for k in old}
        J, N, W, left, mine, bonus, times = {}, {}, {}, {}, 0, 0, ""
        if agi > r["refundable_agi"] and federal:
            rate = up_to(r["nonrefundable"], agi, r["above_percent"])
            N = {"1": federal, "2": percent(federal, rate)}
            mine = N["2"]
            if agi > r["nonrefundable"][-1][0]:
                mine = N["2A"] = min(mine, r["above_most"])
            N["rate"] = f"{rate}"
        if mine or old.get("child_care"):
            N["3"] = room
            J["2"], J["3"], lines, *rest = spend(room, old.get("child_care", 0), mine, ("5", "6", "7", "8", "10", "11", "12", "15"))
            N.update(lines)
            left["child care credit"] = sum(rest)
        if mine and stars:
            bonus, times = readiness(mine, stars, data)
        if bonus or old.get("school_readiness"):
            if bonus:
                W.update({"1": mine, "4": bonus})
            W.update({"5": room, "6": J.get("2", 0) + J.get("3", 0)})
            W["7"] = W["5"] - W["6"]
            J["4"], J["5"], lines, *rest = spend(W["7"], old.get("school_readiness", 0), bonus, ("9", "10", "11", "12", "14", "15", "16", "19"))
            W.update(lines)
            left["school readiness credit"] = sum(rest)
        if federal and J:
            J["1"] = federal
        room -= sum(J.get(k, 0) for k in "2345")
        new = {"466": min(self.asked(x, "fortified_roof"), data["fortified_roof_most"]), "424": self.asked(x, "scholarship_donation"), "464": min(self.asked(x, "foster_care_donation"), data["foster_care_donation_most"]), "465": min(self.asked(x, "firearm_safety_cost"), data["firearm_safety_most"])}
        before, rows = {CARRIED[k]: n for k, n in old.items() if k in CARRIED}, []
        for code, words in J_CODES.items():             # in the order they run out
            whole = new[code] + before.get(code, 0)
            used = min(whole, room)
            room -= used
            left[f"credit {code}"] = whole - used
            if used:
                rows.append((code, words, used))
        if new["464"] or new["465"]:
            notes.append("Louisiana only gives out so much each year for the firearm safety and foster care donation credits, first come, first served. File early. The state can turn the credit down if the money is gone.")
        kept = {k: n for k, n in left.items() if n}
        if kept:
            notes.append("Louisiana credit that couldn't be used, to keep for next year: " + ", ".join(f"${n:,} of {k}" for k, n in kept.items()) + ".")
        total = sum(J.get(k, 0) for k in "2345") + sum(n for *_, n in rows)
        return ({**J, "16": total} if total or J else {}), rows, N, W, times

    def asked(self, x, key):
        return self.amount(x, f"credits.{key}", "") if key in x else 0

    # ------------------------------------------------ the rest

    def vehicles(self, q, data):
        rows, year, out = q.get("vehicles"), data["year"], []
        if not isinstance(rows, list):
            raise InputError(f"{KEY}.vehicles is missing. Did they own or lease an electric or hybrid car registered in Louisiana? The state charges a yearly fee. [{{\"kind\": \"hybrid\", \"make\": \"\", \"model\": \"\", \"model_year\": \"2020\"}}]. Use [] if none, or if they paid the fee on Form R-19000.")
        for i, x in enumerate(rows, 1):
            name = f"{KEY}.vehicles[{i}]"
            if x.get("kind") not in data["road_fee"] or not x.get("make") or not x.get("model") or not x.get("model_year"):
                raise InputError(f"{name}: kind is electric or hybrid, and make, model and model_year are needed.")
            got, gone = (day(x[k], f"{name}.{k}") if x.get(k) else None for k in ("obtained", "sold"))
            if gone and gone.year < year or got and got.year > year or got and gone and gone < got:
                raise InputError(f"{name}: they didn't have it in {year}. Leave it out, or check the dates.")
            got, gone = got if got and got.year == year else None, gone if gone and gone.year == year else None
            months = (gone.month if gone else 12) - (got.month if got else 1) + 1
            out.append({"kind": x["kind"], "make": str(x["make"]), "model": str(x["model"]), "year": str(x["model_year"]), "got": got, "gone": gone, "dealer": bool(x.get("sold_to_dealer")), "bus": bool(x.get("school_bus")),
                        "fee": 0 if x.get("school_bus") else data["road_fee"][x["kind"]][months - 1]})
        return out

    def donations(self, q):
        x = q.get("donations") or {}
        if not isinstance(x, dict) or set(x) - set(DONATIONS):
            raise InputError(f"{KEY}.donations takes amounts for {', '.join(DONATIONS)}.")
        return {DONATIONS[k][0]: n for k in x for n in [self.amount(x, f"donations.{k}", "")] if n}

    # ------------------------------------------------ paper

    def fill(self, folder, st, form, values):
        """Most amounts go in rows of one-digit boxes, so each number needs to end in the last one."""
        path, sizes = self.blank(folder, st, form), {}
        for page in PdfReader(str(path)).pages:
            sizes.update({name: int(most) for name, _, _, most, flags in pdfkit.widgets(page, True) if most and flags & pdfkit.COMB})
        ready = {k: padded(x, sizes[self.MAPS[form][k]]) if isinstance(x, int) and not isinstance(x, bool) and self.MAPS[form][k] in sizes else x for k, x in values.items()}
        return pdfkit.fill(path, self.MAPS[form], ready, True)

    def forms(self, ret, fd, st, private, folder):
        L, E, J, people, a = st["L"], st["E"], st["J"], fd["people"], ret["address"]
        plain = lambda text: "".join(c for c in str(text or "") if c.isdigit())
        old = date.fromisoformat(st["data"]["retirement"]["federal_65_before"])
        v = {"street": a["street"], "unit_type": "APT" if a.get("apt") else "", "unit": a.get("apt"), "city": a["city"], "state": a["state"], "zip": a["zip"], "phone": plain(people["taxpayer"].get("phone")), "email": people["taxpayer"].get("email"),
             "status": {"single": "1", "mfj": "2", "hoh": "4", "qss": "5"}[fd["status"]], f"{fd['status']}_person" if fd["status"] in ("hoh", "qss") else "hoh_person": ret.get("qualifying_person_name"), "name": full_name(people["taxpayer"]),
             "letters": "".join(c for c in people["taxpayer"]["last"].upper() if c.isalnum())[:4], "dependents": str(len(fd["deps"])).rjust(2) if fd["deps"] else ""}
        for who, p in people.items():
            s = "sp_" * (who == "spouse")
            v.update({f"{s}first": p["first"], f"{s}mi": str(p.get("middle_initial") or "")[:1], f"{s}last": p["last"], f"{s}suffix": p.get("suffix"), f"{s}born": f"{p['_born']:%m%d%Y}", f"{s}65": p["_born"] < old, f"{s}ssn": plain(private.get(f"{who}_ssn"))})
        for n, d in enumerate(fd["deps"][:8]):
            v.update({f"dep{n}_first": given(d), f"dep{n}_last": surname(d), f"dep{n}_ssn": ssn(anyone_ssn(f"dependent {n + 1}", private)), f"dep{n}_who": d["relationship"], f"dep{n}_born": f"{d['_born']:%m/%d/%Y}"})
        zero = {"7", "9B", "9D", "10", "11", "13", "19", "20", "22", "24", "31", "32", "34", "35", "36", "37", "38", "39", "47"} - ({"35", "37"} if L["32"] else set())
        v.update({k: x for k, x in L.items() if x or k in zero})
        v.update({"no_federal": not st["required"], "used_e": bool(E), "no_use_tax": not L["23A"], "use_tax": bool(L["23A"]), "no_fee": not L["23B"], "fee": bool(L["23B"])})
        if L["38"]:
            bank = bool(private.get("routing")) and not st["first"]
            v["refund_by"] = "3" if bank else "2"
            if bank:
                v.update({"routing": private["routing"], "account": private["account"], private["account_type"]: True, "us_bank": True})
        extra = self.schedules(ret, fd, st, private, v)
        pages = self.fill(folder, st, "it-540", v)
        out = [("Form IT-540", pages[1:5])] + [(name, [pages[n] for n in at]) for name, at in extra]
        if st["cars"]:
            out.append(("Form R-19000A", [self.fill(folder, st, "r-19000a", self.cars(st["cars"][i:i + 2], v))[1] for i in range(0, len(st["cars"]), 2)]))
        if len(fd["deps"]) > 8:
            story = [pdfkit.para("Form IT-540, line 6B: more dependents", pdfkit.H1), pdfkit.para(f"Tax year {ret['tax_year']}. {pdfkit.escape(full_name(people['taxpayer']))}. Social Security number {ssn(private.get('taxpayer_ssn')) or '____-___-_____'}")]
            story += [pdfkit.para(pdfkit.escape(f"{full_name(d)}, {ssn(anyone_ssn(f'dependent {n}', private)) or '____-___-_____'}, {d['relationship']}, born {d['_born']:%m/%d/%Y}")) for n, d in enumerate(fd["deps"][8:], 9)]
            out.append(("List of more dependents", pdfkit.make_pdf(story, "Attached to Louisiana Form IT-540")))
        return out

    def schedules(self, ret, fd, st, private, v):
        """Adds the schedules' values to v, and says which pages of the PDF go in the envelope."""
        L, E, J, detail, extra = st["L"], st["E"], st["J"], st["detail"], []

        def rows(letter, items):
            for n, (code, words, amount) in enumerate(items, 1):
                v.update({f"{letter}{n}_what": words, f"{letter}{n}_code": code, f"{letter}{n}_amount": amount})
        if st["C"]:
            rows("C", st["C"])
            v["C6"] = L["12"]
            extra.append(("Schedule C", [5]))
        if st["D"]:
            v.update({f"D{k}": x for k, x in st["D"].items()})
            extra.append(("Schedule D", [6]))
        if E:
            v.update({f"E{k}": x for k, x in E.items() if x or k in ("3", "5")})
            v.update({"E1": abs(E["1"]), "below_zero": E["1"] < 0})
            rows("E", st["exempt"])
            v.update({f"{who}_{code}": when for code, dates in detail["dates"].items() for who, when in dates.items()})
            v.update({"system": "; ".join(dict.fromkeys(detail["systems"])), "payer": "; ".join(detail["payers"]), "identify": "; ".join(detail["other"])})
            extra.append(("Schedule E", [7]))
        if st["school"]:
            for n, x in enumerate(st["school"]):
                v.update({f"S{n}_child": x["child"], f"S{n}_school": x["school"], f"S{n}_{SCHOOL[x['kind']][1]}": True, **{f"S{n}_row{i}": c for i, c in enumerate(x["costs"]) if c}, f"S{n}_row4": x["whole"], f"S{n}_row5": x["deduction"]})
            v.update({f"S{code}": sum(x["deduction"] for x in st["school"] if x["kind"] == kind) or None for kind, (code, _) in SCHOOL.items()})
            extra.append(("School Expense Deduction Worksheet", [8]))
        if st["F"]:
            rows("F", st["F"])
            v["F9"] = L["17"]
            extra.append(("Schedule F", [9]))
        if J:
            v.update({f"J{k}": x for k, x in J.items() if x or k == "16"})
            rows("J", st["other_j"])
            if J.get("4"):
                v.update({f"Jstars{n}": str(x) for n, x in st["stars"].items()})
            extra.append(("Schedule J", [11, 12]))
        if L.get("14"):
            R, care = st["R"], fd["care"]
            v.update({f"R{k}": f"{x}" if k == "8" else x for k, x in R.items()})
            for n, p in enumerate(care["providers"], 1):
                v.update({f"p{n}_name": p["name"], f"p{n}_address": p["address"], f"p{n}_id": provider_id(p, n - 1, private), f"p{n}_paid": p["paid"]})
            for n, p in enumerate([p for p in care["people"] if p["who"] != "spouse" and not p["over_12"]], 1):
                v.update({f"q{n}_first": p["first"], f"q{n}_last": p["last"], f"q{n}_ssn": ssn(anyone_ssn(p["who"], private)), f"q{n}_cost": p["expenses"]})
            extra.append(("Refundable Child Care Credit Worksheet", [13]))

        def ratings(letter, times):
            for n, children in st["stars"].items():
                whole, cents = split(children * st["data"]["stars"][n])
                v.update({f"{letter}{n}_n": str(children), f"{letter}{n}_x": whole, f"{letter}{n}_c": cents})
            v[f"{letter}3"], v[f"{letter}3c"] = times.split(".")
        if L.get("15"):
            v.update({f"stars{n}": str(x) for n, x in st["stars"].items()})
            v.update({"Q1": st["Q"]["1"], "Q4": st["Q"]["4"]})
            ratings("Q", st["Q"]["times"])
        if L.get("16"):
            v.update({"eic1": fd["f1040"]["27a"], "eic3": L["16"]})
        if L.get("15") or L.get("16"):
            extra.append(("School Readiness and Earned Income Credit Worksheets", [14]))
        if st["N"]:
            v.update({f"N{k}": x for k, x in st["N"].items() if k != "rate"})
            v["N1A"] = st["N"].get("rate")
            extra.append((NOW, [15]))
        if st["W"]:
            v.update({f"W{k}": x for k, x in st["W"].items()})
            if st["times"]:
                ratings("W", st["times"])
            extra.append((READY, [16]))
        return extra

    def cars(self, cars, v):
        x = {"name": v["name"], "ssn": ssn(v["ssn"]), "total": sum(c["fee"] for c in cars)}
        for n, c in enumerate(cars, 1):
            x.update({f"make{n}": c["make"], f"model{n}": c["model"], f"year{n}": c["year"], f"{c['kind']}{n}": True, f"{c['kind']}_fee{n}": c["fee"], f"all_year{n}": not c["got"] and not c["gone"], f"obtained{n}": bool(c["got"]), f"bus{n}": c["bus"]})
            if c["got"]:
                x[f"obtained_on{n}"] = f"{c['got']:%m/%d/%Y}"
            if c["gone"]:
                kind = "traded" if c["dealer"] else "sold"
                x.update({f"{kind}{n}": True, f"{kind}_date{n}": f"{c['gone']:%m/%d/%Y}", f"sold_on{n}": f"{c['gone']:%m/%d/%Y}"})
        return x

    def filing(self, ret, fd, st, private):
        L, data, write, year = st["L"], st["data"], [], ret["tax_year"]
        rows = [code for code, *_ in st["exempt"] + st["C"] + st["F"] + st["other_j"]]
        attach = [("Attach copies", f"of every W-2 and 1099 that shows {self.NAME} tax.")] if L["27"] else []
        proof = [PROOF[code] for code in rows if code in PROOF] + ["Form R-10614 from each child's day care"] * bool(L.get("15") or st["J"].get("4"))
        if proof:
            attach.append(("Attach these too:", "; ".join(proof) + "."))
        undated = [f"{code}E" for code, dates in st["detail"]["dates"].items() if not dates]
        if undated:
            write.append(("Write in the month and year they retired", f"at the bottom of Schedule E, next to {' and '.join(undated)}."))
        if "66" in rows:
            write.append(("Write in the day care's license number", "on Schedule F, line 5A. It's on Form R-10615."))
        if L.get("15"):
            write.append(("Write in the day care's license number", "on the Refundable Child Care Credit Worksheet, column D. It's on Form R-10614."))
        if L.get("14") and not all(provider_id(p, i, private) for i, p in enumerate(fd["care"]["providers"])):
            write.append(("Write in each care provider's tax number", "on the Refundable Child Care Credit Worksheet, column C."))
        if st["cars"]:
            write.append(("Write in each vehicle's VIN and license plate", "on Form R-19000A. For one they sold, add the new owner's name and address."))
        bank = L["38"] and not st["first"]
        mail = data["mail"]["payment" if st["owed"] else "no_payment"]
        out = {"sign": "Form IT-540, page 4", "ssn_where": "They go at the top of Form IT-540 and of every page behind it" + (", and next to each dependent on page 1." if fd["deps"] else "."), "bank_where": "on Form IT-540, page 3, line 38" if bank else "", "write": write, "attach": attach,
               "stack": "All four pages of Form IT-540 go first, then the schedules, then the W-2s. Send all four pages, even one with little on it. Use a paper clip. Louisiana says not to staple. Mail this printout itself and not a photocopy." + " It doesn't need the federal return." * ("27" not in rows),
               "address": mail,
               "pay": "Pay online at latap.revenue.louisiana.gov by May 15, or make a check out to \"Louisiana Department of Revenue\". Write the last four digits of the Social Security number on it, and put it in with the return.",
               "online": f"Filing this return online is free at latap.revenue.louisiana.gov, and Louisiana says it's faster. If they type it into the state's own form in Adobe Reader instead, a barcode appears on page 4. This printout has no barcode, the same as one filled in by hand. More time to file is automatic, until November 16, {year + 1}. More time to pay isn't."}
        if L["38"] and st["first"]:
            out["warning"] = "Louisiana doesn't deposit the refund on someone's first return there. It comes as a paper check."
        return out
