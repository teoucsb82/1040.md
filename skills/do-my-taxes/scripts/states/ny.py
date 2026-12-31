"""New York, full-year residents: Form IT-201 with New York City and Yonkers tax, and Forms IT-2, IT-1099-R, IT-196, IT-213, IT-215, IT-216, IT-270 and IT-272."""
import re
from decimal import Decimal as D

import credits
from common import InputError, Unsupported, by_status, dollars, flag, money
from names import child_ssn, couple, full_name, ssn, surname
from pdfkit import lines
from states.base import FEDERAL_COPY, State

KEY = "new_york"
STATUS = {"single": "Filing_status/1 Single", "mfj": "Filing_status/2 Married Filing Joint Return", "hoh": "Filing_status/Head of Household", "qss": "Filing_status/Qualifying widow(er)"}
CITY = ("NYC", "NEW YORK CITY", "NEW YORK", "NY CITY", "NY")
ADDRESS = re.compile(r"(.+?),\s*([^,]+),\s*([A-Z]{2})\s+(\d{5}(?:-\d{4})?)$")

LABELS = {"1": "Wages", "2": "Taxable interest", "3": "Ordinary dividends", "4": "Taxable state refund", "6": "Business income", "7": "Capital gain or loss", "9": "IRA withdrawals",
          "10": "Pensions", "14": "Unemployment", "15": "Taxable Social Security", "16": "Other income", "17": "Total income", "18": "Federal adjustments",
          "19": "Federal adjusted gross income", "20": "Other states' bond interest", "21": "Public employee retirement contributions", "22": "College savings withdrawals",
          "24": "Income with additions", "25": "Taxable state refund", "26": "Government pensions", "27": "Social Security", "28": "US government interest",
          "29": "Pension exclusion", "30": "College savings", "32": "Total subtractions", "33": "New York adjusted gross income", "34": "Deduction", "35": "After the deduction",
          "36": "Dependent exemptions", "37": "Taxable income", "38": "Taxable income", "39": "New York State tax", "40": "State household credit", "43": "State credits",
          "44": "State tax after credits", "46": "Total state tax", "47": "City taxable income", "47a": "New York City tax", "48": "City household credit",
          "49": "City tax after its household credit", "52": "City tax", "54": "City tax after credits", "55": "Yonkers tax", "58": "City and Yonkers tax", "59": "Sales or use tax",
          "61": "Total tax", "62": "Total tax", "63": "Empire State child credit", "64": "Child care credit", "65": "State earned income credit", "68": "College tuition credit",
          "69": "City school tax credit", "69a": "City school tax credit, rate reduction", "70": "City earned income credit", "70a": "City income tax elimination credit", "72": "State tax withheld", "73": "City tax withheld",
          "74": "Yonkers tax withheld", "75": "Estimated payments", "76": "Total payments", "77": "Overpaid", "78": "Refund", "78b": "Refund", "80": "Amount you owe"}


# ---------------------------------------------------------------- the math

def ratio(a, b=1):
    """New York rounds its ratios to four decimal places."""
    return round(min(D(1), D(a) / D(b)) + D("0.0000001"), 4)


def schedule(x, rows):
    over, base, percent = next(r for r in reversed(rows) if x >= r[0])
    return dollars(base + (x - over) * D(percent) / 100)


def table_tax(x, table):
    """The printed tax table under $65,000, and the rate schedule from there. The table uses the middle of each row."""
    rows = table["rates"]
    if x >= table["table_under"]:
        return schedule(x, rows)
    if x < table["table_starts"]:
        return 0
    low, high = (x // 50 * 50, x // 50 * 50 + 50) if x >= 50 else (25, 50) if x >= 25 else (table["table_starts"], 25)
    middle = D(low + high) / 2
    over, base, percent, *cents = next(r for r in reversed(rows) if middle >= r[0])
    return dollars((cents[0] if cents else base) + (middle - over) * D(percent) / 100)      # one bracket starts at an amount with cents


def state_tax(x, agi, status, data):
    """Line 39. Above the income limit, the lower brackets are taken back bit by bit."""
    rows, h = data["rates"][status], data["high_income"]
    if agi <= h["over"]:
        return table_tax(x, dict(data, rates=rows))
    tax = schedule(x, rows)
    step = next((s for s in reversed(h["steps"][status]) if x > s[0] and agi > s[0]), None)
    if step:
        return tax + step[1] + dollars(step[2] * ratio(min(agi - step[0], h["phase_in"]), h["phase_in"]))
    flat = dollars(x * D(by_status(h["flat"], status)) / 100)
    if agi >= h["over"] + h["phase_in"]:
        return flat
    return tax + dollars(max(0, flat - tax) * ratio(agi - h["over"], h["phase_in"]))


def household_credit(agi, status, count, table):
    if status == "single":
        return next((c for top, c in table["single"] if agi <= top), 0)
    return next((first + more * (count - 1) for top, first, more in table["other"] if agi <= top), 0)


def child_credit(F, status, deps, data):
    """Form IT-213"""
    c, year = data["child_credit"], data["year"]
    kids = [d for d in deps if d["qualifying_child"] and d["lived_with_you_over_half_year"] and year - d["_born"].year < 17]
    young = sum(year - d["_born"].year < 4 for d in kids)
    I = {"1": young, "2": young * c["under_4"], "3": len(kids) - young, "4": (len(kids) - young) * c["under_17"], "6": max(0, F["11a"]) // 1000 * 1000, "kids": kids}
    I["5"] = I["2"] + I["4"]
    I["7"] = max(0, I["6"] - by_status(c["starts"], status))
    I["8"] = dollars(I["7"] * D(c["percent"]) / 100)
    I["9"] = max(0, I["5"] - I["8"])
    if len(kids) > 6:
        raise Unsupported("More than six children needs an extra page with Form IT-213.")
    return I if I["9"] else None


def care_credit(fd, agi, city, data):
    """Form IT-216. It starts from the federal numbers, but the limits are higher."""
    x, c, n, F = fd["care"], data["child_care"], data["nyc"]["child_care"], fd["f1040"]
    if not x or not x["people"]:
        return None
    f, people, year = x["lines"], sorted(x["people"], key=lambda p: p["_born"], reverse=True), data["year"]
    most = c["most"][len(people) - 1]
    I = {"people": people, "providers": x["providers"], "3": len(people), "3a": sum(p["expenses"] for p in people), "6": f["4"], "7": f["5"], "9": F["11a"], "13_agi": agi}
    least = [I["3a"], most, I["6"], I["7"]]
    if f.get("15"):
        if f["13"]:
            raise Unsupported("Dependent care money carried in from last year needs its own worksheet for New York's Form IT-216.")
        I["3b"] = min(max(0, most - min(f["20"], c["benefits_limit"])), I["3a"])
        least.append(I["3b"])
    I["5"], I["8"] = min([I["3a"], most] + least[4:]), max(0, min(least))
    r = c["federal_rate"]
    percent = max(r["least"], r["most"] - max(0, -(-(F["11a"] - r["starts"]) // r["step"])))
    I["10"] = f"{D(percent) / 100:.2f}"
    I["11"] = I["12"] = dollars(I["8"] * D(I["10"]))
    I["13"] = next((v for top, v in c["table"] if agi <= top), c["above"])
    I["14"] = dollars(I["12"] * D(I["13"]))
    I["24"] = 0
    young = sum(p["expenses"] for p in people if year - p["_born"].year < n["under_age"])
    if city and young and F["11a"] <= n["income_limit"]:
        I["23"] = young
        rate = next(v for top, v in n["table"] if F["11a"] <= top)
        I["24"] = dollars(dollars(I["14"] * ratio(young, I["3a"])) * D(rate))
    I["25"] = I["14"] + I["24"]
    return I if I["25"] else None


def elimination_credit(F, investment, status, count, city_tax, care, eic, c):
    """Form IT-270. It pays back what's left of New York City's income tax when income is low and there's a dependent."""
    if not count or city_tax <= 0 or investment > c["investment_limit"]:
        return None
    table = c["joint" if status in ("mfj", "qss") else "other"]
    I = {"1": F["11a"], "2": table[min(count, len(table)) - 1]}
    I["3"] = max(0, I["1"] - I["2"])
    if I["3"] > c["phase_out"]:
        return None
    I["4"] = c["phase_out"] - I["3"]
    share = ratio(I["4"], c["phase_out"])
    I["5"], I["6"], I["7"], I["8"], I["9"] = f"{share:.4f}", city_tax, care, eic, care + eic
    I["10"] = I["6"] - I["9"]
    I["11"] = dollars(max(0, I["10"]) * share)
    return I if I["11"] else None


def tuition(q, ret, fd, data):
    """Form IT-272, up to line 3."""
    rows, most = q.get("college_tuition"), data["tuition"]["most"]
    if not isinstance(rows, list):
        raise InputError(f"{KEY}.college_tuition is missing. List undergraduate tuition they paid, or [] if none: "
                         "[{\"who\": \"dependent 1\", \"college\": \"Example College\", \"tuition\": 9000}]. Take off scholarships first.")
    if len(rows) > 3:
        raise Unsupported("More than three college students needs an extra page with Form IT-272.")
    if not rows or fd["claimed"] and flag(q, "listed_as_dependent", KEY):
        return None
    out = []
    for i, x in enumerate(rows, 1):
        name = f"{KEY}.college_tuition #{i}"
        if not x.get("college"):
            raise InputError(f"{name}: college is missing.")
        cost = dollars(money(x.get("tuition"), f"{name} tuition"))
        out.append(dict(x, person=credits.person(x.get("who"), fd["people"], fd["deps"], name), cost=cost, counted=min(cost, most)))
    total = sum(x["counted"] for x in out)
    return {"students": out, "3": total} if total else None


def cut(amount, agi, status, rules):
    """Form IT-196, line 46: what high income takes off itemized deductions."""
    quarter = dollars(D(amount) * rules["cut_percent"] / 100)
    if agi > rules["half_over"]:
        return dollars(D(amount) / 2)
    if agi > rules["second_cut_over"]:
        return quarter + dollars(quarter * ratio(agi - rules["second_cut_over"], rules["cut_phase_in"]))
    return dollars(quarter * ratio(max(0, min(agi - rules["cut_over"][status], rules["cut_phase_in"])), rules["cut_phase_in"]))


def itemize(q, fd, agi, status, data):
    """Form IT-196. New York kept the 2017 rules: no cap on property tax, and no deduction for income tax."""
    sa, fed, r = fd["sa"], fd["f1040"]["11a"], data["itemized"]
    I = {"1": sa["1"]}
    if I["1"]:
        I["2"], I["3"] = fed, dollars(D(max(0, fed)) * r["medical_percent"] / 100)
        I["4"] = max(0, I["1"] - I["3"])
    I["5"], I["6"], I["7"] = sa["5a"], sa["5b"], sa["5c"]
    I["9"] = I["5"] + I["6"] + I["7"]
    I["10"], I["12"] = sa["8a"] + dollars(money(q.get("home_equity_interest"), f"{KEY}.home_equity_interest")), sa["8c"]
    I["15"] = I["10"] + I["12"]
    I["16"], I["17"] = sa["11"], sa["12"]
    I["19"] = I["16"] + I["17"]
    dues = dollars(money(q.get("union_dues"), f"{KEY}.union_dues"))
    if dues:
        I["21"] = I["25"] = dues
        I["26"], I["27"] = fed, dollars(D(max(0, fed)) * r["misc_percent"] / 100)
        I["28"] = max(0, I["25"] - I["27"])
        I["44"] = dues - I["28"]                                    # what the 2% floor took away comes back
    total = I.get("4", 0) + I["9"] + I["15"] + I["19"] + I.get("28", 0)
    limited, less = total - I.get("4", 0), 0
    if fed > r["limit"][status] and limited > 0:
        less = min(dollars(D(limited) * r["limit_most"] / 100), dollars(D(fed - r["limit"][status]) * r["limit_rate"] / 100))
    I["40"] = total - less
    I["41"] = I["5"] - dollars(I["5"] * ratio(less, limited)) if less else I["5"]
    I["42"] = I["40"] - I["41"]
    I["45"] = I["42"] + I.get("44", 0)
    I["46"] = cut(I["45"], agi, status, r)
    I["47"] = I["45"] - I["46"]
    return I


def tuition_deduction(T, I, agi, status, rules):
    """Worksheet 1 of the IT-272 instructions"""
    if agi <= rules["cut_over"][status]:
        return T["3"]
    return dollars(T["3"] * ratio(I["47"], I["45"])) if I["47"] else T["3"] - cut(T["3"], agi, status, rules)


def split_address(text):
    m = ADDRESS.match(str(text or "").strip())
    return m.groups() if m else None


# ---------------------------------------------------------------- forms

IT201 = {"first": "TP_first_name", "mi": "TP_MI", "last": "TP_last_name", "dob": "TP_DOB", "ssn": "TP_SSN", "sp_first": "Spouse_first_name", "sp_mi": "Spouse_MI", "sp_last": "Spouse_last_name",
         "sp_dob": "Spouse_DOB", "sp_ssn": "Spouse_SSN", "street": "TP_mail_address", "apt": "TP_mail_apt", "county": "NYS_county_residence", "city": "TP_mail_city", "state": "TP_mail_state",
         "zip": "TP_mail_zip", "school": "SD_name", "school_code": "SD_code", **STATUS, "name": "Name_as_page1", "phone_area": "day_ac", "phone": "day_phone", "email": "sign_email",
         "job": "TP_occupation", "sp_job": "Spouse_occupation", "itemized_yes": "Itemized/yes", "itemized_no": "Itemized/no", "dependent_yes": "Dependent/yes", "dependent_no": "Dependent/no",
         "foreign_no": "Foreign_account/no", "yonkers_yes": "yonkers_freeze_credit/yes", "yonkers_no": "yonkers_freeze_credit/no", "yonkers_months": "D1_Yonkers", "yonkers_sp_months": "D3_Yonkers",
         "yonkers_work_no": "D4/no", "nyc_home_yes": "E1/yes", "nyc_home_no": "E1/no", "nyc_days": "E2", "nyc_months": "F1_NYC", "nyc_sp_months": "F2_NYC",
         "16_what": "15_identify", "18_what": "18_identify", "standard": "34Deduction/Standard", "itemized": "34Deduction/Itemized", "78b": "Line78b",
         "deposit": "Line78_refund/direct deposit", "check": "Line78_refund/check", "checking": "Line83a_account/personal checking", "savings": "Line83a_account/personal savings",
         "routing": "Line83b_routing", "account": "Line83c_account_num", "third_no": "3rd_party_box/no"}
IT201.update({_k: f"Line{_k}" for _k in LABELS})
for _i in range(1, 8):
    IT201.update({f"d{_i}_first": f"H_first{_i}", f"d{_i}_mi": f"H_middle{_i}", f"d{_i}_last": f"H_last{_i}", f"d{_i}_rel": f"H_relationship{_i}", f"d{_i}_ssn": f"H_dependent_ssn{_i}",
                  f"d{_i}_dob": f"H_dependent_dob{_i}"})
IT2 = {}
for _i, _p in ((1, ""), (2, "2_")):
    IT2.update({f"{_i}_{k}": _p + n for k, n in (("ssn", "Box_a"), ("ein", "Box_b"), ("employer", "Box_c1"), ("street", "Box_c2"), ("city", "Box_c3_city"), ("state", "Box_c3_state"),
                ("zip", "Box_c3_zip"), ("1", "Box_1"), ("8", "Box_8"), ("10", "Box_10"), ("11", "Box_11"), ("wages", "Box_16a"), ("tax", "Box_17a"))})
    for _x in "abcd":
        IT2.update({f"{_i}_12{_x}": f"{_p}Box_12{_x}", f"{_i}_12{_x}_code": f"{_p}12{_x}_code", f"{_i}_14{_x}": f"{_p}Box_14{_x}", f"{_i}_14{_x}_what": f"{_p}14{_x}_description"})
    for _x in "ab":
        IT2.update({f"{_i}_18{_x}": f"{_p}Box_18{_x}", f"{_i}_19{_x}": f"{_p}Box_19{_x}", f"{_i}_20{_x}": f"{_p}Box_20{_x}"})
    IT2.update({f"{_i}_statutory": f"{_p[:-1]}{' ' if _p else ''}Box_13a/Yes", f"{_i}_plan": f"{_p[:-1]}{' ' if _p else ''}Box_13b/Yes", f"{_i}_sick": f"{_p[:-1]}{' ' if _p else ''}Box_13c/Yes"})
IT1099R = {}                    # this PDF names boxes 14 and 16 "Box 12a" and "Box 14"
for _i, _s in ((1, ""), (2, "2"), (3, "3")):
    IT1099R.update({f"{_i}_ssn": f"Recipient's ID{_s}", f"{_i}_payer": "Payer's Name & Addr-1" + _s, f"{_i}_ein": f"Payer's FIN{_s}", f"{_i}_1": f"Box 1 Dollar{_s}",
                    f"{_i}_2a": f"Box 2a Dollar{_s}", f"{_i}_code": f"Dist-Code{_s}", f"{_i}_tax": f"Box 12a Dollar{_s}", f"{_i}_here": f"Box 14 Dollar{_s}"})
IT1099R.update({"name": "Recipent's Name", "ssn": "Recipient's SSN"})
IT196 = {"name": "Name", "ssn": "SSN", "5_income": "Line5ab/Income", "5_sales": "Line5ab/General", "over_no": "Over_line19/No", "over_yes": "Over_line19/Yes"}
IT196.update({str(_n): f"Line{_n}" for _n in (*range(1, 8), 9, 10, 12, *range(15, 18), 19, 21, *range(25, 29), *range(40, 43), *range(44, 50))})
_Z = "Page 1 Zone "
IT213 = {"name": _Z + "6", "ssn": _Z + "8", "1": _Z + "12", "2": _Z + "15", "3": _Z + "19", "4": _Z + "22", "5": _Z + "26", "6": _Z + "30", "7": _Z + "39", "8": _Z + "43", "9": _Z + "47"}
for _i in range(1, 7):
    IT213.update({f"c{_i}_{k}": f"{_Z}{n + _i}" for k, n in (("first", 50), ("mi", 56), ("last", 62), ("suffix", 68), ("ssn", 74), ("dob", 80))})
IT215 = {"name": "Your last name", "ssn": "Your SSN", "1_yes": "Line 1/Yes", "2_no": "Line 1a/No", "3_no": "Line 2/No", "4_yes": "Line 3/Yes", "4_no": "Line 3/No", "5_no": "Line 5/No",
         "8_ein": "8 ein15", "b1": "Worksheet B 1 dollars15", "b5": "Worksheet B 5 dollars15"}
IT215.update({str(_n): f"{_n} dollars15" for _n in (6, 8, 9, 10, 12, 13, 14, 15, 16, 27)})
for _i in range(1, 4):
    IT215.update({f"c{_i}_first": f"ln34fn{_i}", f"c{_i}_mi": f"ln34mi{_i}", f"c{_i}_last": f"ln34ln{_i}", f"c{_i}_suffix": f"ln34suf{_i}", f"c{_i}_rel": f"ln34real{_i}", f"c{_i}_months": f"month{_i}",
                  f"c{_i}_student": f"ln34student{_i}/Yes", f"c{_i}_disabled": f"ln34disability{_i}/Yes", f"c{_i}_ssn": f"ln34ssn{_i}", f"c{_i}_dob": f"ln34birth{_i}"})
IT216 = {"name": "Your last name", "ssn": "Your SSN", "1_no": "Already Filed/No", "3": "3 total qualifying persons", "4_yes": "line 4/Yes", "4_no": "line 4/No", "10": "line 10",
         "13": "13 first number16", "13_agi": "13 IT201 filers dollars16", "3a": "3a dollars16", "3b": "3b dollars16"}
IT216.update({str(_n): f"{_n} dollars16" for _n in (5, 6, 7, 8, 9, 11, 12, 14, 23, 24, 25)})
for _i in (1, 2):
    IT216.update({f"p{_i}_{k}": f"2_{_i}_{n}" for k, n in (("name", "a"), ("id", "c"), ("paid", "d"), ("street", "b_street"), ("city", "b_city"), ("state", "state"), ("zip", "ZIP"))})
for _i in range(1, 4):
    IT216.update({f"q{_i}_{k}": f"3 {n} {_i}16" for k, n in (("first", "first name"), ("mi", "MI"), ("last", "last name"), ("suffix", "Suf"), ("cost", "qualified expenses"))})
    IT216.update({f"q{_i}_disabled": f"disability {_i}16/Yes", f"q{_i}_ssn": ("3 social security number16", "3 social security 216", "3 social security number316")[_i - 1],
                  f"q{_i}_dob": ("3 Year of Birth16", "3 Year of Birth 216", "3 Year of Birth316")[_i - 1]})
IT270 = {"name": "NameReturn", "ssn": "SSN", "a_yes": "LineA/Yes", **{f"{_x.lower()}_no": f"Line{_x}/No" for _x in "BCDE"}, **{str(_n): f"Line{_n}" for _n in range(1, 12)}}
IT272 = {"name": "name as shown on return", "ssn": "your ssn", "sp_name": "spouses as shown on return", "sp_ssn": "spouses ssn", "1_no": "Line 1/No", "2_yes": "Line 2/Yes", "3": "line 3 dollars27",
         "5": "line 5 dollars", "6": "line 6 dollars", "7": "line 7 dollars27", "8": "line 8/Yes"}
for _i in range(1, 4):
    IT272.update({f"s{_i}_{k}": f"S{_i}_{n}" for k, n in (("first", "first_name"), ("mi", "MI"), ("last", "last_name"), ("suffix", "suffix"), ("ssn", "SSN"), ("dob", "DOB"), ("college", "Uni name"),
                  ("cost", "expenses"), ("counted", "lesser"), ("dep_yes", "dependent/Yes"), ("dep_no", "dependent/No"), ("under_yes", "undergrad/Yes"))})
VOUCHER = {"year": "taxyear", "first": "first1", "last": "last1", "ssn": "ss1", "sp_first": "first2", "sp_last": "last2", "sp_ssn": "ss2", "street": "address", "apt": "apt", "city": "city",
           "state": "state", "zip": "zip", "email": "email", "owed": "amount"}


def us(d):
    return d.strftime("%m%d%Y")


def person_row(tag, p, number):
    return {f"{tag}_first": p["first"], f"{tag}_mi": p.get("middle_initial"), f"{tag}_last": p["last"], f"{tag}_suffix": p.get("suffix"), f"{tag}_ssn": ssn(number), f"{tag}_dob": us(p["_born"])}


def number_of(who, private):
    if who in ("taxpayer", "spouse"):
        return private.get(f"{who}_ssn") or ""
    numbers, n = private.get("dependent_ssns") or [], int(who.split()[1])
    return numbers[n - 1] if n <= len(numbers) else ""


class NewYork(State):
    WRITE = staticmethod(str)       # no commas, and a minus sign for a loss
    CODE, NAME, KEY, AGENCY = "NY", "New York", KEY, "New York State Department of Taxation and Finance"
    MAPS = {"it-201": IT201, "it-2": IT2, "it-1099-r": IT1099R, "it-196": IT196, "it-213": IT213, "it-215": IT215, "it-216": IT216, "it-270": IT270, "it-272": IT272, "it-201-v": VOUCHER}
    OPTIONAL = ("union_dues", "home_equity_interest", "pensions")

    def compute(self, ret, fd, q, data, notes):
        F, s1, status, people, deps = fd["f1040"], fd["s1"] or {}, fd["status"], fd["people"], fd["deps"]
        self.stop_on(q, other_additions="New York adds back some income on Form IT-225, and this skill doesn't do that yet.",
                     other_subtractions="Those subtractions go on Form IT-225, and this skill doesn't do that yet.",
                     other_credits="Those credits need Form IT-201-ATT or a form of their own, and this skill doesn't do that yet.")
        if len(deps) > 7:
            raise Unsupported("More than seven dependents needs an extra page with Form IT-201.")

        # Where they lived
        home, claimed = q.get("city"), fd["claimed"]
        if home not in ("new_york_city", "yonkers", "neither"):
            raise InputError(f"{KEY}.city must be new_york_city, yonkers or neither: where they lived all year. The city adds its own income tax.")
        if flag(q, "moved_in_or_out_of_city", KEY):
            raise Unsupported("Living in New York City or Yonkers for only part of the year, or only one spouse living there, needs Form IT-360.1.")
        n = data["nyc"]
        nyc, yonkers = home == "new_york_city", home == "yonkers"
        if not yonkers and flag(q, "worked_in_yonkers", KEY):
            raise Unsupported("Working in Yonkers without living there needs Form Y-203.")
        second_home = not nyc and flag(q, "nyc_living_quarters", KEY)
        days = q.get("nyc_days", 0) if second_home else 0
        if second_home and not (isinstance(days, int) and 0 < days <= 366):
            raise InputError(f"{KEY}.nyc_days is missing. Count every day either of them was in New York City, even for part of a day.")
        if days >= n["resident_days"]:
            raise Unsupported(f"With a home in New York City and {n['resident_days']} days or more there, the city may count them as residents. Get advice before filing.")
        school = q.get("school_district") or {}
        if not school.get("name") or not re.fullmatch(r"\d{3}", str(school.get("code") or "")):
            raise InputError(f"{KEY}.school_district needs a name and three-digit code, such as {{\"name\": \"Manhattan\", \"code\": \"369\"}}. They're listed by county at www.tax.ny.gov/pit/file/school_district.")
        county = ret[KEY].get("county") or ret["address"].get("county")
        if not county:
            raise InputError(f"{KEY}.county is missing.")
        m = data["mctmt"]
        if any(x["3"] > m["over"] for x in fd["se"].values()) and (nyc or any(county.lower().startswith(c.lower()) for c in (*m["counties"], "Brooklyn", "Manhattan", "Staten"))):
            raise Unsupported(f"Self-employment income over ${m['over']:,} around New York City also owes the commuter transportation tax (MCTMT). This skill doesn't do that yet.")

        # Withholding
        forms, held, city_held, yonkers_held = [], 0, 0, 0
        for i, (w, wages, tax) in enumerate(self.w2s(fd), 1):
            if not split_address(w.get("employer_address")):
                raise InputError(f"W-2 #{i}: New York needs employer_address, written like \"1 Example Plaza, Albany, NY 12207\". It's in box c.")
            local = [r for r in w.get("state") or [] if r.get("locality")]
            if len(local) > 2:
                raise Unsupported(f"W-2 #{i} has more than two localities, so it needs a second Form IT-2.")
            for r in local:
                name = str(r["locality"]).upper().strip()
                tax_here = dollars(money(r.get("local_tax"), f"W-2 #{i} local_tax"))
                if name.startswith("YONK"):
                    yonkers_held += tax_here
                elif name in CITY:
                    city_held += tax_here
                elif tax_here:
                    raise InputError(f"W-2 #{i}: {r['locality']} isn't a New York place with an income tax. Use NYC or Yonkers.")
            held += dollars(tax)
            forms.append((w, dollars(wages), dollars(tax), local))
        payers = self.payers(ret, people)
        held += sum(dollars(x[4]) for x in payers)
        if any(money(x.get(k)) for x in ret.get("retirement_income") or [] for k in ("nyc_withheld", "yonkers_withheld")):
            raise Unsupported("New York City or Yonkers tax held from a pension (Form 1099-R, box 17) goes on Form IT-1099-R, and this skill doesn't do that yet.")

        # Income
        L = {"1": F["1z"], "2": F["2b"], "3": F["3b"], "4": s1.get("1", 0), "6": s1.get("3", 0), "7": F["7a"], "9": F["4b"], "10": F["5b"], "14": s1.get("7", 0), "15": F["6b"], "18": F["10"], "19": F["11a"]}
        L["16"] = F["8"] - L["4"] - L["6"] - L["14"]
        L["17"] = sum(L[k] for k in ("1", "2", "3", "4", "6", "7", "9", "10", "14", "15", "16"))
        if L["17"] - L["18"] != L["19"]:
            raise RuntimeError("Form IT-201 lines 1 to 19 don't add up to the federal return.")
        exempt = self.amount(q, "other_states_bond_interest", "It's tax-exempt interest from states other than New York.") if F["2a"] else 0
        if exempt > F["2a"]:
            raise InputError(f"{KEY}.other_states_bond_interest is more than all the tax-exempt interest.")
        L["20"], L["21"] = exempt, self.amount(q, "public_retirement_contributions", "It's 414(h) money in W-2 box 14, for public employees.")
        L["22"] = self.amount(q, "college_savings_taken_back", "It's money taken from a New York 529 plan for something other than college.")
        if L["22"]:
            raise Unsupported("Money taken from a New York 529 plan for something else needs the line 22 worksheet and their past contributions.")
        L["24"] = L["19"] + L["20"] + L["21"]
        L["25"], L["27"], L["28"] = L["4"], L["15"], self.government_interest(fd, q)
        L["26"] = L["29"] = 0
        if L["9"] + L["10"]:
            if self.amount(q, "railroad_pension", "It's the taxable part of railroad retirement on a green Form RRB-1099-R."):
                raise Unsupported("Federal law doesn't let states tax railroad retirement (45 USC 231m), and New York's booklet doesn't say which line takes a railroad pension out. Ask the Tax Department.")
            plans = q.get("pensions")
            if not isinstance(plans, dict) or not plans or set(plans) - set(people):
                raise InputError(f"{KEY}.pensions is missing. For each person, split the taxable retirement money: {{\"taxpayer\": {{\"government\": 0, \"other\": 12000}}}}. "
                                 "government is a New York or US government pension. other is only what came after age 59 and a half.")
            for who, x in plans.items():
                L["26"] += self.amount(x, f"pensions.{who}.government", "It's from New York State, its local governments or the US government.")
                other = self.amount(x, f"pensions.{who}.other", "It's other pensions, 401(k)s and IRAs, after age 59 and a half.")
                if other and (data["year"] - people[who]["_born"].year, -people[who]["_born"].month) < (59, -6) :
                    raise InputError(f"{KEY}.pensions.{who}.other must be 0, because they weren't 59 and a half yet.")
                L["29"] += min(other, data["pension_exclusion"])
            over = L["26"] + L["29"] - L["9"] - L["10"]
            if 0 < over <= len(ret["retirement_income"]):           # each part was rounded on its own
                less = min(over, L["29"])
                L["29"], L["26"] = L["29"] - less, L["26"] - (over - less)
            elif over > 0:
                raise InputError(f"{KEY}.pensions adds up to more than the taxable retirement money on the federal return.")
        L["30"] = min(self.amount(q, "college_savings", "It's what they put in New York's 529 plan."), by_status(data["college_savings_limit"], status))
        L["32"] = sum(L[k] for k in ("25", "26", "27", "28", "29", "30"))
        L["33"] = agi = L["24"] - L["32"]

        # What doesn't depend on the deduction
        count = len(people) + len(deps)
        use_tax, paid = self.use_tax(q, F["11a"], data["use_tax_table"]), self.estimated(ret)
        kids, care, T = child_credit(F, status, deps, data), care_credit(fd, agi, nyc, data), tuition(q, ret, fd, data)
        eic = None
        if F["27a"]:
            if any(c.get("months_lived_with_you") is None for c in fd["eic"]["children"]):
                raise InputError("New York's earned income credit asks how many months each child lived with them. Add months_lived_with_you, 1 to 12.")
            eic = {"6": F["1z"], "8": fd["earned"] - F["1z"], "9": F["11a"], "10": F["27a"], "12": dollars(D(F["27a"]) * data["eitc_percent"] / 100), "27": 0}
            if nyc:
                row = next((r for r in n["eitc"] if agi < r[0]), None)
                rate = D(n["eitc_least"]) if row is None else D(row[1]) - (D(n["eitc_step"]) * (agi - row[2]) if len(row) > 2 else 0)
                eic["27"] = dollars(F["27a"] * ratio(rate))
        standard = data["standard_deduction_dependent"] if claimed and status == "single" else by_status(data["standard_deduction"], status)
        items = itemize(q, fd, agi, status, data)

        def finish(deduction, tuition_credit):
            """The return from line 34 down, for one choice of deduction."""
            X = dict(L)
            X["34"] = deduction
            X["35"] = max(0, agi - deduction)
            X["36"] = len(deps) * data["dependent_exemption"]
            X["37"] = X["38"] = max(0, X["35"] - X["36"])
            X["39"] = state_tax(X["38"], agi, status, data)
            X["40"] = 0 if claimed else household_credit(F["11a"], status, count, data["household_credit"])
            X["43"] = X["40"]
            X["44"] = X["46"] = max(0, X["39"] - X["43"])
            E = None
            if eic:
                E = dict(eic, **{"13": X["39"], "14": X["40"]})
                E["15"] = min(E["13"], E["14"])
                E["16"] = max(0, E["12"] - E["15"])
            X["63"], X["64"], X["65"], X["68"] = kids["9"] if kids else 0, care["25"] if care else 0, E["16"] if E else 0, tuition_credit
            X["69"] = X["69a"] = X["70"] = X["70a"] = 0
            Z = None
            if nyc:
                X["47"] = X["38"]
                X["47a"] = table_tax(X["47"], dict(n, rates=n["rates"][status]))
                X["48"] = 0 if claimed else household_credit(F["11a"], status, count, n["household_credit"])
                X["49"] = X["52"] = X["54"] = max(0, X["47a"] - X["48"])
                income, c, r = F["11a"] - F["4b"], n["school_credit"], n["school_rate_credit"]
                if not claimed and income <= c["income_limit"]:
                    X["69"] = by_status(c, status)
                if not claimed and income <= r["income_limit"] and X["47"] <= r["income_limit"]:
                    top, base = r[status]
                    X["69a"] = dollars(X["47"] * D(r["percent"][0]) / 100) if X["47"] <= top else base + dollars((X["47"] - top) * D(r["percent"][1]) / 100)
                X["70"] = eic["27"] if eic else 0
                Z = elimination_credit(F, fd["investment"] + F["2a"], status, len(deps), X["54"], care["24"] if care else 0, X["70"], data["nyc_elimination_credit"])
                X["70a"] = Z["11"] if Z else 0
            if yonkers:
                less = X["63"] + (care["14"] if care else 0) + X["65"] + X["68"]
                X["55"] = dollars(max(0, X["46"] - less) * D(data["yonkers_percent"]) / 100)
            X["58"] = X.get("54", 0) + X.get("55", 0)
            X["59"] = use_tax
            X["61"] = X["62"] = X["46"] + X["58"] + X["59"]
            X["72"], X["73"], X["74"], X["75"] = held, city_held, yonkers_held, paid
            X["76"] = sum(X[k] for k in ("63", "64", "65", "68", "69", "69a", "70", "70a", "72", "73", "74", "75"))
            X["77"] = X["78"] = X["78b"] = max(0, X["76"] - X["62"])
            X["80"] = max(0, X["62"] - X["76"])
            return X, E, Z

        # Standard or itemized, and a tuition credit or deduction, whichever leaves them the most
        credit, t = 0, data["tuition"]
        if T:
            credit = min(T["3"], t["flat"]) if T["3"] < t["flat_under"] else dollars(D(T["3"]) * t["percent"] / 100)
            T["5" if T["3"] < t["flat_under"] else "7"] = credit
            if T["3"] >= t["flat_under"]:
                T["6"] = T["3"]
        choices = [("standard", 0, *finish(standard, credit)), ("itemized", 0, *finish(items["47"], credit))]
        if T:
            extra = tuition_deduction(T, items, agi, status, data["itemized"])
            choices.append(("itemized", extra, *finish(items["47"] + extra, 0)))
        choice, extra, L, E, Z = max(choices, key=lambda c: (c[2]["76"] - c[2]["62"], c[2]["34"]))
        if choice == "itemized":
            items["48"], items["49"] = extra, items["47"] + extra
        if extra:
            T["8"] = True
        if fd["itemized"] != (choice == "itemized"):
            notes.append(f"New York uses the {choice} deduction even though the federal return doesn't. It has its own amounts, and picks don't have to match.")
        if L["80"] >= data["underpayment_note_from"]:
            notes.append("New York may add a penalty for paying too little during the year. Line 81 is left blank, and the state will bill you if one applies.")
        if F["11a"] <= data["property_tax_credit_income"] and not claimed:
            notes.append("With income this low, New York may also pay a property tax or rent credit. Look at Form IT-214.")

        cover = [("New York adjusted gross income (line 33)", L["33"]), (f"{choice.capitalize()} deduction (line 34)", L["34"]), ("Taxable income (line 37)", L["37"])]
        cover += [(name, L[k]) for name, k in (("State tax (line 46)", "46"), ("New York City tax (line 54)", "54"), ("Yonkers tax (line 55)", "55"), ("Sales or use tax (line 59)", "59"),
                  ("Total tax (line 62)", "62"), ("Child credit (line 63)", "63"), ("Child care credit (line 64)", "64"), ("Earned income credit (line 65)", "65"), ("Tuition credit (line 68)", "68"),
                  ("City earned income credit (line 70)", "70"), ("City income tax elimination credit (line 70a)", "70a")) if L.get(k) or k in ("46", "62")]
        if L["69"] + L["69a"]:
            cover.append(("City school tax credit (lines 69 and 69a)", L["69"] + L["69a"]))
        cover.append(("Tax withheld and paid (lines 72 to 75)", held + city_held + yonkers_held + paid))
        sheets = {"Form IT-201": {k: (LABELS[k], L[k]) for k in LABELS if L.get(k)}}
        if choice == "itemized":
            names = {"4": "Medical", "9": "Taxes", "15": "Mortgage interest", "19": "Charity", "40": "Total before adjustments", "41": "Income or sales tax taken out", "44": "Union dues put back",
                     "46": "Cut for high income", "48": "College tuition", "49": "Itemized deduction"}
            sheets["Form IT-196"] = {k: (name, items[k]) for k, name in names.items() if items.get(k)}
        return {"refund": L["78"], "owed": L["80"], "cover": cover, "sheets": sheets, "L": L, "items": items if choice == "itemized" else None, "kids": kids, "care": care, "eic": E, "elimination": Z,
                "tuition": T, "w2": forms, "payers": payers, "home": home, "days": days, "second_home": second_home, "county": county, "school": school}

    # ------------------------------------------------ paper

    def head(self, fd, private):
        return {"name": couple(fd["people"]), "ssn": ssn(private.get("taxpayer_ssn"))}

    def main_form(self, ret, fd, st, private):
        L, people, home = st["L"], fd["people"], st["home"]
        you, sp, s1 = people["taxpayer"], people.get("spouse"), fd["s1"] or {}
        zeros = ("19", "33", "34", "37", "38", "39", "44", "46", "58", "59", "61", "62", "76")
        v = lines({k: x for k, x in L.items() if k not in ("49", "52", "54") or st["home"] == "new_york_city"}, zeros)
        v.update({k: x for k, x in self.person_values(ret, fd, private).items() if k in IT201})
        v.update({"first": you["first"], "mi": you.get("middle_initial"), "dob": us(you["_born"]), "county": st["county"], "job": you.get("occupation"), "school": st["school"]["name"],
                  "school_code": str(st["school"]["code"]), "name": couple(people), "itemized_yes": fd["itemized"], "itemized_no": not fd["itemized"], "dependent_yes": fd["claimed"],
                  "dependent_no": not fd["claimed"], "foreign_no": True, "yonkers_yes": home == "yonkers", "yonkers_no": home != "yonkers", "yonkers_work_no": home != "yonkers",
                  "nyc_home_yes": st["second_home"], "nyc_home_no": home != "new_york_city" and not st["second_home"], "nyc_days": str(st["days"] or ""),
                  "standard": not st["items"], "itemized": bool(st["items"]), "third_no": True})
        months = {"new_york_city": "nyc", "yonkers": "yonkers"}.get(home)
        if months:
            v[f"{months}_months"] = "12"
        if sp:
            v.update({"sp_first": sp["first"], "sp_mi": sp.get("middle_initial"), "sp_dob": us(sp["_born"]), "sp_job": sp.get("occupation")})
            if months:
                v[f"{months}_sp_months"] = "12"
        if L["16"]:
            v["16_what"] = "Crypto rewards" if s1.get("8v") == L["16"] else "Health savings account" if s1.get("8f") == L["16"] else "Crypto rewards, health savings account"
        if L["18"]:
            v["18_what"] = ", ".join(n for k, n in (("11", "Educator"), ("13", "HSA"), ("15", "Half SE tax"), ("20", "IRA"), ("21", "Student loan")) if s1.get(k))
        for i, d in enumerate(fd["deps"], 1):
            row = person_row(f"d{i}", d, number_of(f"dependent {i}", private))
            v.update({k: x for k, x in row.items() if k in IT201}, **{f"d{i}_last": surname(d), f"d{i}_rel": d["relationship"]})
        if L["78"]:
            v.update(self.bank_values(private) or {"check": True})
        return v

    def forms(self, ret, fd, st, private, folder):
        L, people, addr, head = st["L"], fd["people"], ret["address"], self.head(fd, private)
        out = []

        def add(name, form, values):
            out.append((name, self.fill(folder, st, form, values)))
        if L["80"]:
            v = {k: x for k, x in self.person_values(ret, fd, private).items() if k in VOUCHER}
            add("Form IT-201-V", "it-201-v", {**v, "year": str(st["data"]["year"]), "owed": L["80"]})
            out[-1] = (out[-1][0], out[-1][1][:1])
        add("Form IT-201", "it-201", self.main_form(ret, fd, st, private))
        if st["items"]:
            I = st["items"]
            over = fd["f1040"]["11a"] > st["data"]["itemized"]["limit_question"]
            add("Form IT-196", "it-196", {**lines(I, ("40", "42", "47", "49")), **head, "5_income": bool(I["5"]) and not fd["sa"]["5a_sales"], "5_sales": bool(I["5"]) and fd["sa"]["5a_sales"],
                                          "over_yes": over, "over_no": not over})
        if st["kids"]:
            v = {**lines({k: x for k, x in st["kids"].items() if k != "kids"}, ("6",)), **head}
            for i, d in enumerate(st["kids"]["kids"], 1):
                v.update(person_row(f"c{i}", d, child_ssn(d, ret, fd, private)))
            add("Form IT-213", "it-213", v)
        if st["eic"]:
            E, kids = st["eic"], fd["eic"]["children"]
            v = {**lines(E, ("6", "9", "13", "15", "16")), **head, "1_yes": True, "2_no": True, "3_no": True, "4_yes": bool(kids), "4_no": not kids, "5_no": True, "b1": L["39"], "b5": L["39"]}
            if E["8"]:
                v["8_ein"] = head["ssn"]
            for i, c in enumerate(kids[:3], 1):
                v.update(person_row(f"c{i}", c, child_ssn(c, ret, fd, private)), **{f"c{i}_rel": c["relationship"], f"c{i}_months": str(c["months_lived_with_you"]),
                         f"c{i}_student": c.get("full_time_student"), f"c{i}_disabled": c.get("disabled")})
            add("Form IT-215", "it-215", v)
        if st["care"]:
            C = st["care"]
            v = {**lines({k: x for k, x in C.items() if k not in ("people", "providers", "3")}, ("5", "8", "14", "25")), **head, "1_no": True, "3": str(C["3"]), "4_yes": True}
            numbers = private.get("care_provider_ids") or []
            for i, p in enumerate(C["providers"][:2], 1):
                street, city, state, code = split_address(p["address"]) or (p["address"], "", "", "")
                v.update({f"p{i}_name": p["name"], f"p{i}_paid": p["paid"], f"p{i}_street": street, f"p{i}_city": city, f"p{i}_state": state, f"p{i}_zip": code,
                          f"p{i}_id": "TAXEXEMPT" if p.get("tax_exempt") else numbers[i - 1] if i <= len(numbers) else ""})
            for i, p in enumerate(C["people"], 1):
                whole = credits.person(p["who"], people, fd["deps"], "care")
                v.update(person_row(f"q{i}", whole, number_of(p["who"], private)), **{f"q{i}_cost": p["expenses"], f"q{i}_disabled": p["cannot_care_for_self"]})
            add("Form IT-216", "it-216", v)
        if st["elimination"]:
            add("Form IT-270", "it-270", {**lines(st["elimination"], ("3", "4", "7", "8", "9")), **head, "a_yes": True, "b_no": True, "c_no": True, "d_no": True, "e_no": True})
        if st["tuition"]:
            T = st["tuition"]
            v = {**lines({k: x for k, x in T.items() if k != "students"}), **head, "name": full_name(people["taxpayer"]), "1_no": True, "2_yes": True}
            if "spouse" in people:
                v.update({"sp_name": full_name(people["spouse"]), "sp_ssn": ssn(private.get("spouse_ssn"))})
            for i, x in enumerate(T["students"], 1):
                v.update(person_row(f"s{i}", x["person"], number_of(x["who"], private)), **{f"s{i}_college": x["college"], f"s{i}_cost": x["cost"], f"s{i}_counted": x["counted"], f"s{i}_under_yes": True,
                         f"s{i}_dep_yes": x["who"].startswith("dep"), f"s{i}_dep_no": not x["who"].startswith("dep")})
            add("Form IT-272", "it-272", v)
        for at in range(0, len(st["w2"]), 2):
            v = {}
            for i, (w, wages, tax, local) in enumerate(st["w2"][at:at + 2], 1):
                street, city, state, code = split_address(w["employer_address"])
                v.update({f"{i}_ssn": ssn(private.get(f"{w['owner']}_ssn")), f"{i}_ein": self.employer_id(fd, private, w), f"{i}_employer": w["employer"], f"{i}_street": street, f"{i}_city": city,
                          f"{i}_state": state, f"{i}_zip": code, f"{i}_wages": wages, f"{i}_tax": tax, f"{i}_statutory": w.get("statutory_employee"), f"{i}_plan": w.get("retirement_plan")})
                v.update({f"{i}_{b}": dollars(money(w.get(f"box{b}"))) or None for b in ("1", "8", "10", "11")})
                for x, (letter, value) in zip("abcd", (w.get("box12") or {}).items()):
                    v.update({f"{i}_12{x}": dollars(money(value)), f"{i}_12{x}_code": letter})
                other = [(r.get("what"), r.get("amount")) for r in w.get("box14") or []] or [("NYSDI", r["disability_insurance"]) for r in w.get("state") or [] if money(r.get("disability_insurance"))]
                for x, (what, value) in zip("abcd", other):
                    v.update({f"{i}_14{x}": dollars(money(value)), f"{i}_14{x}_what": what})
                for x, r in zip("ab", local):
                    v.update({f"{i}_18{x}": dollars(money(r.get("local_wages"))), f"{i}_19{x}": dollars(money(r.get("local_tax"))), f"{i}_20{x}": r["locality"]})
            add("Form IT-2", "it-2", v)
            out[-1] = ("Form IT-2", out[-1][1][:1])
        for who in people:
            rows = [x for x in st["payers"] if x[0] == "R" and x[1] == who]
            for at in range(0, len(rows), 3):
                v = {"name": full_name(people[who]), "ssn": ssn(private.get(f"{who}_ssn"))}
                for i, (_, _, payer, income, tax) in enumerate(rows[at:at + 3], 1):
                    source = next(x for x in ret["retirement_income"] if x["payer"] == payer and dollars(money(x["box1"])) == income and dollars(money(x.get(f"{KEY}_withheld"))) == dollars(tax))
                    v.update({f"{i}_ssn": v["ssn"], f"{i}_here": income, f"{i}_payer": payer, f"{i}_1": income, f"{i}_2a": dollars(money(source.get("box2a"))) or None, f"{i}_code": str(source["code"]), f"{i}_tax": dollars(tax)})
                add("Form IT-1099-R", "it-1099-r", v)
                if len(rows[at:at + 3]) < 3:                    # page 2 is only for a third form
                    out[-1] = (out[-1][0], out[-1][1][:1])
        if fd["sc"] or fd["sd"]:
            out.append((FEDERAL_COPY, None))
        return out

    def filing(self, ret, fd, st, private):
        L, attach, write = st["L"], [], []
        if len([n for n in private.get("employer_ids") or [] if n]) < len(st["w2"]):
            write.append("Write in each employer's tax number on Form IT-2, box b. It's box b on the W-2 too.")
        if any(x[0] == "R" for x in st["payers"]):
            write.append("Write in each payer's address and tax number on Form IT-1099-R.")
        if any(x[0] != "R" for x in st["payers"]):
            attach.append("Add a copy of each other 1099 that shows New York tax withheld.")
        if st["tuition"]:
            write.append("Write in the college's tax number (EIN) on Form IT-272. It's on Form 1098-T.")
        if st["care"] and len(private.get("care_provider_ids") or []) < sum(not p.get("tax_exempt") for p in st["care"]["providers"]):
            write.append("Write in each care provider's tax number on Form IT-216, line 2.")
        if st["care"] and len(st["care"]["providers"]) > 2:
            write.append(f"Form IT-216 has room for two care providers. On a separate sheet, write your name, Social Security number, and the same details for {st['care']['providers'][2]['name']}.")
        if st["eic"] and st["eic"]["8"]:
            write.append("If the business has its own tax number (EIN), write it on Form IT-215 under line 8 in place of the Social Security number.")
        if st["items"] and st["items"].get("44"):
            write.append(f"On a separate sheet, write \"Itemized deduction schedule-addition adjustments\", your names and Social Security numbers, and \"K: {st['items']['44']}\". Mail it with Form IT-196.")
        write.append("If your permanent home isn't your mailing address, write it in the boxes near the top of Form IT-201, page 1.")
        attach.append("Don't send your W-2s or 1099-Rs. New York wants Form IT-2 instead, and it's in this packet.")
        return {"write": write, "attach": attach, "sign": "Form IT-201, page 4",
                "ssn_where": "They go at the top of every page of Form IT-201 and each other form, and beside each dependent.",
                "bank_where": "on Form IT-201 page 4, line 83" if L["78"] else "",
                "pay": "You can pay at www.tax.ny.gov, and then you leave out Form IT-201-V. To pay by check, make it out to \"New York State Income Tax\", and write the last four digits of your "
                       f"Social Security number and \"{st['data']['year']} Income Tax\" on it. Don't staple anything.",
                "address": st["data"]["mail"]["with_payment" if L["80"] else "no_payment"],
                "warning": "New York says anyone whose tax software can e-file has to. This skill can't, so mailing is fine. The state also has free e-filing for many people at www.tax.ny.gov."}
