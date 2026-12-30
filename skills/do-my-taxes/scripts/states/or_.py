"""Oregon, full-year residents: Form OR-40 with Schedules OR-A, OR-ASC, OR-ADD-DEP and OR-WFHDC. The file is or_ because or is a word in Python."""
from datetime import date
from decimal import Decimal as D, ROUND_HALF_UP

from pypdf import PdfReader

import pdfkit
from common import InputError, Unsupported, by_status, dollars, flag, money
from names import anyone_ssn, provider_id, ssn, surname
from states.base import State

KEY = "oregon"
LABELS = {
    "Form OR-40": {"7": "Federal adjusted gross income", "8": "Additions", "9": "Income after additions", "10": "Federal tax", "11": "Social Security", "12": "Oregon tax refund", "13": "Subtractions", "14": "Total subtractions",
                   "15": "Income after subtractions", "16": "Itemized deductions", "17": "Standard deduction", "18": "Deduction used", "19": "Oregon taxable income", "20": "Tax", "24": "Tax before credits", "25": "Exemption credit",
                   "26": "Political contribution credit", "27": "Other standard credits", "28": "Standard credits", "29": "Tax minus standard credits", "31": "Tax after credits", "32": "Kicker", "33": "Oregon tax withheld",
                   "34": "Credit from last year", "35": "Estimated and extension payments", "37": "Earned income credit", "38": "Oregon Kids Credit", "39": "Other refundable credits", "40": "Payments and refundable credits",
                   "41": "Overpayment", "42": "Net tax", "46": "Amount you owe", "47": "Refund", "53": "Net refund"},
    "Schedule OR-A": {"1": "Medical and dental costs", "4": "Medical costs over the limit", "5": "Income tax, not Oregon's", "6": "Property tax", "7": "Personal property tax", "9": "Taxes, after the limit", "12": "Mortgage interest",
                      "14": "Points", "18": "Cash gifts", "19": "Donated goods", "23": "Itemized deductions"},
    "Schedule OR-WFHDC": {"10": "Care you paid for", "15": "Household size", "22": "Amount that counts", "23": "Percentage", "29": "Credit"},
}
CODES = {"158": "Other states' bond interest", "307": "Federal pension from before October 1991", "315": "US government interest", "319": "Military pay", "330": "Railroad retirement", "351": "Special Oregon medical",
         "390": "Tips", "391": "Overtime", "392": "Car loan interest", "807": "Oregon Cultural Trust", "811": "Retirement income credit", "895": "Working family dependent care credit", "896": "College savings credit", "897": "ABLE savings credit"}
RELATIONSHIPS = {
    "SD": "son daughter child", "SC": "stepson stepdaughter stepchild", "FC": "foster",
    "SB": "brother sister sibling half-brother half-sister half-sibling stepbrother stepsister stepsibling brother-in-law sister-in-law", "PT": "parent mother father stepparent stepmother stepfather mother-in-law father-in-law parent-in-law",
    "GP": "grandparent grandmother grandfather great-grandparent great-grandmother great-grandfather", "GC": "grandchild grandson granddaughter great-grandchild great-grandson great-granddaughter", "AU": "aunt uncle",
    "NN": "niece nephew", "OR": "cousin son-in-law daughter-in-law other", "NR": "none friend unrelated"}


def lines_on(page, lines, start=1):
    """{our line: box name} for boxes that Oregon numbered in order down a page."""
    return {line: f"{page}-{i}" for i, line in enumerate(lines.split(), start)}


def dependent(i, name, start):
    return {f"d{i}_{k}": name.format(start + n) + ("/Yes" if k == "disabled" else "") for n, k in enumerate(("first", "mi", "last", "dob", "ssn", "code", "disabled"))}


def cared_for(i, start):
    return {f"q{i}_{k}": f"or-wfhdc-p3_{start + n}" + ("/Yes" if k == "disabled" else "") for n, k in enumerate(("first", "mi", "last", "ssn", "code", "dob", "disabled", "h", "i", "j"))}


# On the forms, "or-40-p1-14" and "-15" are the last name and SSN on every page.
MAPS = {
    "or-40": {
        "extension": "or-40-p1-6/Yes", "first": "or-40-p1-11", "mi": "or-40-p1-12", "dob": "or-40-p1-13", "last": "or-40-p1-14", "ssn": "or-40-p1-15", "new_ssn": "or-40-p1-16/Yes",
        "sp_first": "or-40-p1-19", "sp_mi": "or-40-p1-20", "sp_dob": "or-40-p1-21", "sp_last": "or-40-p1-22", "sp_ssn": "or-40-p1-23", "sp_new_ssn": "or-40-p1-24/Yes",
        "street": "or-40-p1-27", "city": "or-40-p1-28", "state": "or-40-p1-29", "zip": "or-40-p1-30a", "zip4": "or-40-p1-30b", "country": "or-40-p1-31", "phone": "or-40-p1-32",
        "single": "or-40_p1_33/Choice1", "mfj": "or-40_p1_33/Choice2", "hoh": "or-40_p1_33/Choice4", "qss": "or-40_p1_33/Choice5",
        "6a": "or-40-p2-1", "6a_regular": "or-40-p2-2/Yes", "6a_severe": "or-40-p2-3/Yes", "6a_claimed": "or-40-p2-4/Yes", "6b": "or-40-p2-5", "6b_regular": "or-40-p2-6/Yes", "6b_severe": "or-40-p2-7/Yes", "6b_claimed": "or-40-p2-8/Yes",
        **dependent(1, "or-40-p2-{}", 11), **dependent(2, "or-40-p2-{}", 18), **dependent(3, "or-40-p2-{}", 25), **lines_on("or-40-p2", "6c 6d 6e", 32),
        **lines_on("or-40-p3", "7 8 9 10 11 12 13 14 15 16 17"), **{f"17{x}": f"or-40-p3-{i}/Yes" for i, x in enumerate("abcd", 12)}, **lines_on("or-40-p3", "18 19", 16),
        "20": "or-40-p4-1", **lines_on("or-40-p4", "21 22 23 24 25 26 27 28 29 30 31", 4), **lines_on("or-40-p5", "32 33 34 35 36 37 38 39 40 41 42 43 44"),
        "45": "or-40-p6-1a", "46": "or-40-p6-1b", **lines_on("or-40-p6", "47 48 49 50", 2), **lines_on("or-40-p6", "51 52 53", 8), "checking": "or-40-p6-12/Choice1", "savings": "or-40-p6-12/Choice2", "routing": "or-40-p6-14", "account": "or-40-p6-15"},
    "or-a": {"last": "or-a-p1-1", "ssn": "or-a-p1-2", **lines_on("or-a-p1", "1 2 3 4 5 6 7 9 10", 3), "11": "or-a-p1-13", **lines_on("or-a-p2", "12 13 14"), **lines_on("or-a-p2", "16 17 18 19 20 21 22", 5), "23": "or-a-p2-13"},
    "or-asc": {"last": "or-asc-p1-1a", "ssn": "or-asc-p1-1b", **lines_on("or-asc-p1", "A1_code A1 A2_code A2 A5 B1_code B1 B2_code B2 B3_code B3 B7"),
               **{f"D{i}{k}": f"or-asc-p2-{3 * i - 2 + n}" for i in range(1, 6) for n, k in ((0, "_code"), (2, ""))}, "D16": "or-asc-p2-16", **lines_on("or-asc-p3", "F1_code F1 F2_code F2 F3_code F3 F7")},
    "or-add-dep": {"last": "or-add-dep-p1-1", "ssn": "or-add-dep-p1-2", **{k: v for i in range(1, 6) for k, v in dependent(i, "or-add-dep-p1-{}", 7 * i - 4).items()}, "6": "or-add-dep-p1-38", "7": "or-add-dep-p1-39"},
    "or-wfhdc": {
        "first": "or-wfhdc-p1_1", "mi": "or-wfhdc-p1_2", "last": "or-wfhdc-p1_3", "ssn": "or-wfhdc-p1_4", "sp_first": "or-wfhdc-p1_7", "sp_mi": "or-wfhdc-p1_8", "sp_last": "or-wfhdc-p1_9", "sp_ssn": "or-wfhdc-p1_10",
        "p1_first": "or-wfhdc-p1_13", "p1_last": "or-wfhdc-p1_15", "p1_business": "or-wfhdc-p1_16", "p1_street": "or-wfhdc-p1_17", "p1_city": "or-wfhdc-p1_18", "p1_state": "or-wfhdc-p1_19", "p1_zip": "or-wfhdc-p1_20a", "p1_zip4": "or-wfhdc-p1_20b",
        "p1_ssn": "or-wfhdc-p1_21", "p1_ein": "or-21-RF-p1-22", "p1_phone": "or-wfhdc-p1_23", "p1_code": "or-wfhdc-p1_24", "p1_paid": "or-wfhdc-p1_25",
        "p2_first": "or-wfhdc-p2_1", "p2_last": "or-wfhdc-p2_3", "p2_business": "or-wfhdc-p2_4", "p2_street": "or-wfhdc-p2_5", "p2_city": "or-wfhdc-p2_6", "p2_state": "or-wfhdc-p2_7", "p2_zip": "or-wfhdc-p2_8a", "p2_zip4": "or-wfhdc-p2_8b",
        "p2_ssn": "or-wfhdc-p2_9", "p2_ein": "or-21-RF-p1-10", "p2_phone": "or-wfhdc-p2_12", "p2_code": "or-wfhdc-p2_13", "p2_paid": "or-wfhdc-p2_14",
        "p3_first": "or-wfhdc-p2_15", "p3_last": "or-wfhdc-p2_17", "p3_business": "or-wfhdc-p2_18", "p3_street": "or-wfhdc-p2_19", "p3_city": "or-wfhdc-p2_20", "p3_state": "or-wfhdc-p2_21", "p3_zip": "or-wfhdc-p2_22a", "p3_zip4": "or-wfhdc-p2_22b",
        "p3_ssn": "or-wfhdc-p2_23", "p3_ein": "or-21-RF-p2-24", "p3_phone": "or-wfhdc-p2_25", "p3_code": "or-wfhdc-p2_26", "p3_paid": "or-wfhdc-p2_27", "4": "or-wfhdc-p2_28", **cared_for(1, 1), **cared_for(2, 11), **cared_for(3, 21),
        **{str(i + 7): f"or-wfhdc-p4_{i}" for i in range(1, 9)}, **{str(i + 15): f"or-wfhdc-p5_{i}" for i in range(1, 8)}, "23_ones": "or-wfhdc-p5_8", "23": "or-wfhdc-p5_9", **{str(i + 14): f"or-wfhdc-p5_{i}" for i in range(10, 16)}},
}


def relationship(text, name):
    """The two-letter code on Oregon's forms."""
    word = str(text or "").lower().replace(" in law", "-in-law").replace("step ", "step").replace("half ", "half-").replace("great ", "great-").split()
    code = next((c for c, words in RELATIONSHIPS.items() if word and word[0] in words.split()), None)
    if not code:
        raise InputError(f"{name}: Oregon has a code for each relationship, and \"{text or ''}\" doesn't match one. Use a word like daughter, stepson, foster child, sister, mother, grandson, niece, cousin, other or none.")
    return code


def percent(amount, rate):
    return dollars(D(amount) * D(str(rate)) / 100)


def limit(rows, amount):
    """Tables that say "at least" and "but less than": the value in the first row the amount is under, or 0 past the end."""
    return next((value for under, value in rows if amount < under), 0)


def tax(income, status, data):
    """The printed table under $50,000, which works out the tax at the middle of each row. The rate charts from there."""
    table = data["tax_table"]
    if income >= table["under"]:
        rows, at = by_status(data["tax_chart"], status), D(income)
        b = next((b for b in rows if income > b["over"]), rows[-1])
    else:
        first = table["first_rows"]
        low, high = next(((a, b) for a, b in zip(first, first[1:]) if a <= income < b), (income // table["row"] * table["row"], (income // table["row"] + 1) * table["row"]))
        at = D(low + high) / 2
        b = next(b for b in by_status(table, status) if at > b["over"])
    return dollars(b["base"] + (at - b["over"]) * D(str(b["percent"])) / 100)


def federal_tax(F, s2, premium_credit, status, data):
    """The federal tax liability subtraction worksheet. The earned income credit doesn't lower it, and self-employment and Medicare taxes don't count."""
    before = max(0, F["22"] - s2.get("1a", 0)) + s2.get("8", 0) + s2.get("17c", 0)
    return min(max(0, before - F["29"] - premium_credit), limit(by_status(data["federal_tax"], status), F["11a"]))


def standard_deduction(status, boxes, earned, data):
    """earned is None unless someone else can claim them. boxes counts age 65 and blindness."""
    base, r = data["standard_deduction"][status], data["dependent_deduction"]
    if earned is not None:
        base = min(base, max(earned + r["add"], r["least"]))
    return base + boxes * by_status(data["age_or_blind"], status)


def itemized(sa, agi, other_tax, credited_gifts, data):
    """Schedule OR-A from the federal amounts. other_tax is income tax that didn't go to Oregon."""
    r, A = data["itemized"], {"1": sa["1"], "5": other_tax, "6": sa["5b"], "7": sa["5c"], "12": sa["8a"], "14": sa["8c"], "18": max(0, sa["11"] - credited_gifts), "19": sa["12"]}
    A["2"], A["3"] = (agi, percent(max(0, agi), r["medical_floor_percent"])) if A["1"] else (0, 0)
    A["4"] = max(0, A["1"] - A["3"])
    A["9"] = A["11"] = min(A["5"] + A["6"] + A["7"], r["tax_cap"])
    A["17"], A["21"] = A["12"] + A["14"], A["18"] + A["19"]
    A["23"] = A["4"] + A["11"] + A["17"] + A["21"]
    return A


def older_medical(own, A, agi, status, data):
    """The special Oregon medical subtraction. A is Schedule OR-A, if medical costs are on it. Then only the part under its income floor counts."""
    most, total = limit(by_status(data["medical_subtraction"], status), agi), 0
    for paid in own.values():
        if A:
            paid = dollars((D(paid) / A["1"]).quantize(D("0.001"), ROUND_HALF_UP) * min(A["1"], A["3"]))
        total += min(paid, most)
    return total


def kicker(returns, data):
    """The kicker worksheet, once for each 2024 return that someone on this return was on. share is for a joint return with someone else."""
    total = 0
    for x in returns:
        one = percent(max(0, x["tax_before_credits"] - x["other_state_credit"]), data["kicker_percent"])
        if x.get("share"):
            one = dollars(one * (D(x["share"]["own"]) / x["share"]["joint"]).quantize(D("0.01"), ROUND_HALF_UP))
        total += one
    return total


def kids_credit(children, income, data):
    r = data["kids"]
    if income >= r["end"]:
        return 0
    whole = min(children, r["most"]) * r["each"]
    return whole - dollars(whole * (D(max(0, income - r["from"])) / r["over"]).quantize(D("0.01"), ROUND_HALF_UP))


def savings_credit(paid, agi, status, data):
    r = data["savings"]
    return min(percent(paid, next((p for most, p in r["percent"] if agi <= most), r["above"])), by_status(r["most"], status))


def retirement_credit(pension, benefits, household, status, data):
    r = data["retirement"]
    most, income = by_status(r["social_security"], status), by_status(r["income"], status)
    if household >= income or benefits >= most or household + benefits >= income:
        return 0
    return percent(min(pension, max(0, most - benefits - max(0, household - by_status(r["base"], status)))), r["percent"])


def care_percent(size, agi, age, data):
    """Publication OR-WFHDC-TB. Each row ends at a multiple of a step for the household's size. age is the youngest person's on January 1."""
    r = data["care"]
    if size < 2:
        return 0
    step = r["step"][str(min(size, max(map(int, r["step"]))))]
    column = r["percent"]["under 3" if age < 3 else "3 to 5" if age < 6 else "6 to 17" if age < 18 else "18 or older"]
    return next((p for n, p in zip(r["rows"], column) if agi <= n * step), 0)


def by_person(q, key, people, why):
    """{person: answer}. {} means nobody."""
    x = q.get(key)
    if not isinstance(x, dict) or set(x) - set(people):
        raise InputError(f"{KEY}.{key} is missing, or has a name other than {' or '.join(people)}. {why} Use {{}} if none.")
    return x


def names_of(q, key, choices, why):
    x = q.get(key)
    if not isinstance(x, list) or set(x) - set(choices):
        raise InputError(f"{KEY}.{key} is missing, or has a name that isn't one of these: {', '.join(choices) or 'nobody'}. {why} Use [] if none.")
    return x


def retirement(ret, F):
    """({person: what the federal return taxes}, {code: {person: subtraction}})."""
    taxed, off = {}, {"307": {}, "330": {}}
    for i, x in enumerate(ret["retirement_income"], 1):
        name, moved = f"retirement_income #{i}", dollars(money(x.get("rolled_over"))) + dollars(money(x.get("charity_direct")))
        part = 0 if str(x.get("code")).upper() in ("G", "Q") else dollars(money(x["box1"] if x["kind"] == "ira" else x["box2a"])) - moved
        if not part:
            continue
        who, kind = x["owner"], x.get("oregon_kind")
        taxed[who] = taxed.get(who, 0) + part
        if kind not in ("federal", "railroad", "other"):
            raise InputError(f"{name}: oregon_kind is missing. Say what it is: federal for a US government or military pension, or a Thrift Savings Plan paid to someone who has retired, railroad for railroad retirement, or other.")
        if kind == "federal":
            before, months = x.get("months_before_october_1991"), x.get("months")
            if type(before) is not int or type(months) is not int or not 0 <= before <= months or not months:
                raise InputError(f"{name}: Oregon doesn't tax the part of a federal pension earned before October 1991. Give months_before_october_1991 and months, the total months of service. Points work too.")
            off["307"][who] = off["307"].get(who, 0) + dollars(part * (D(before) / months).quantize(D("0.001"), ROUND_HALF_UP))
        elif kind == "railroad":
            off["330"][who] = off["330"].get(who, 0) + part
    if sum(taxed.values()) != F["4b"] + F["5b"]:
        raise Unsupported("The 1099-Rs don't add up to the retirement income on the federal return, so Oregon's part can't be worked out.")
    return taxed, off


def military_pay(q, fd, data):
    why = "Pay in W-2 box 1 from the armed forces, like {\"taxpayer\": {\"away\": 8000, \"other\": 2500}}."
    total = 0
    for who, x in by_person(q, "military_pay", fd["people"], why).items():
        if not isinstance(x, dict) or set(x) != {"away", "other"}:
            raise InputError(f"{KEY}.military_pay needs away and other for the {who}. {why}")
        away, other = (dollars(money(x[k], f"{KEY}.military_pay")) for k in ("away", "other"))
        if away + other > dollars(sum((money(w["box1"]) for w in fd["w2s"] if w["owner"] == who), D(0))):
            raise InputError(f"{KEY}.military_pay is more than the {who}'s wages.")
        total += away + min(other, data["other_military_pay"])
    return total


class Oregon(State):
    CODE, NAME, KEY, AGENCY = "OR", "Oregon", KEY, "Oregon Department of Revenue"
    MAPS = MAPS
    WANTS_EMPLOYER_IDS = False
    OPTIONAL = ("extension_payment", "refund_from_oregon", "older_medical", "household_income", "care", "transit_district", "metro_or_multnomah", "new_ssn", "extension_filed")

    def codes(self, ret, fd, q, data, notes):
        """({code: additions}, {code: subtractions}, {person: retirement income Oregon taxes}). The older people's medical subtraction depends on the deduction, so it isn't here."""
        F, s1a = fd["f1040"], fd["s1a"] or {}
        if flag(q, "other_adjustments", KEY):
            raise Unsupported("Something they have needs a line of Oregon's Schedule OR-ASC that this skill doesn't do yet.")
        bonds = 0
        for i, x in enumerate(ret["tax_exempt_interest"], 1):
            name, whole = f"tax_exempt_interest #{i}", dollars(money(x.get("amount")))
            if x.get("oregon_exempt") is None:
                raise InputError(f"{name}: oregon_exempt is missing. It's the part from Oregon and its cities, counties and districts, or from Puerto Rico, Guam or another US territory. Oregon taxes the rest. Enter 0 if none.")
            part = dollars(money(x["oregon_exempt"], f"{name} oregon_exempt"))
            if part > whole:
                raise InputError(f"{name}: oregon_exempt is more than the whole amount.")
            bonds += whole - part
        taxed, off = retirement(ret, F)
        subtract = {"307": sum(off["307"].values()), "315": self.government_interest(fd, q), "319": military_pay(q, fd, data), "330": sum(off["330"].values()), "390": s1a.get("13", 0), "391": s1a.get("21", 0), "392": s1a.get("30", 0)}
        if s1a.get("37"):
            notes.append("The federal deduction for people 65 or older doesn't lower Oregon income. Oregon gives its own larger standard deduction instead.")
        return {"158": bonds}, subtract, {who: x - off["307"].get(who, 0) - off["330"].get(who, 0) for who, x in taxed.items()}

    def exemptions(self, fd, q, data):
        people, deps, year = fd["people"], fd["deps"], fd["data"]["year"]
        severe = names_of(q, "severe_disability", list(people), "It's for the taxpayer or spouse, if a doctor would confirm a lasting disability such as blindness, or one that keeps them from earning a living.")
        children = names_of(q, "disabled_children", [d["first"] for d in deps], "It's for dependent children, 21 or younger, who qualify for special education or early intervention.")
        for d in deps:
            if d["first"] in children and year - d["_born"].year > data["exemption"]["child_age"]:
                raise InputError(f"{KEY}.disabled_children: {d['first']} is too old. The child has to be {data['exemption']['child_age']} or younger.")
        E = {"6a": 0, "6b": 0, "6c": len(deps), "6d": len(children), "severe": severe, "children": children}
        for who, p in people.items():
            E["6a" if who == "taxpayer" else "6b"] = (not p["can_be_claimed_as_dependent"]) + (who in severe)
        E["6e"] = E["6a"] + E["6b"] + E["6c"] + E["6d"]
        E["regular"] = sum(not p["can_be_claimed_as_dependent"] for p in people.values()) + len(deps)
        return E

    def older_medical(self, fd, q, data):
        """{person: medical costs} for people of 66 and up, if income is low enough to matter."""
        r, people = data["medical_subtraction"], fd["people"]
        old = [who for who, p in people.items() if fd["data"]["year"] - p["_born"].year >= r["age"]]
        x = q.get("older_medical")
        if x is None and (not old or not limit(by_status(r, fd["status"]), fd["f1040"]["11a"])):
            return {}
        x = by_person(q, "older_medical", old, f"It's what each person who was {r['age']} or older paid for their own medical and dental care and insurance, like {{\"taxpayer\": 1600}}. Leave out anyone younger.")
        own = {who: dollars(money(v, f"{KEY}.older_medical")) for who, v in x.items()}
        if fd["sa"]["1"] and sum(own.values()) > fd["sa"]["1"]:
            raise InputError(f"{KEY}.older_medical is more than itemized_deductions.medical_expenses, which should have everyone's medical costs.")
        return own

    def kicker_returns(self, q, year):
        x = q.get("kicker")
        if not isinstance(x, list):
            raise InputError(f"{KEY}.kicker is missing. List the {year - 1} Oregon returns that anyone here filed: [{{\"tax_before_credits\": 4200, \"other_state_credit\": 0}}]. Use [] if none.")
        out = []
        for i, r in enumerate(x, 1):
            name = f"{KEY}.kicker #{i}"
            one = {k: self.amount(r, f"kicker.{k}", why) for k, why in (("tax_before_credits", f"It's on the {year - 1} return: line 24 of Form OR-40, line 50 of OR-40-N or line 49 of OR-40-P."),
                                                                        ("other_state_credit", "It's any credit for tax paid to another state, code 802 or 815."))}
            if one["other_state_credit"] > one["tax_before_credits"]:
                raise InputError(f"{name}: other_state_credit is more than the tax.")
            if r.get("share"):
                own, joint = (dollars(money((r["share"] or {}).get(k), f"{name} share")) for k in ("own", "joint"))
                if not joint or own > joint:
                    raise InputError(f"{name}: share needs own and joint, the {year - 1} Oregon income of the person here and of the whole joint return.")
                one["share"] = {"own": own, "joint": joint}
            out.append(one)
        return out

    def care(self, ret, fd, q, E, data):
        """Schedule OR-WFHDC. None when income is over the limit, or nobody paid for care."""
        x, r, year, agi, deps = fd["care"], data["care"], fd["data"]["year"], fd["f1040"]["11a"], fd["deps"]
        if not x or not x["people"] or agi > r["rows"][-1] * max(r["step"].values()):
            return None
        a = q.get("care")
        if not isinstance(a, dict):
            raise InputError(f"{KEY}.care is missing. They paid for care, and Oregon has its own credit for it: {{\"student\": false, \"released_children\": 0, \"paid_by_others\": {{}}}}.")
        released, others = a.get("released_children"), a.get("paid_by_others")
        who = {p["who"]: p["first"] for p in x["people"]}
        if type(released) is not int or released < 0:
            raise InputError(f"{KEY}.care.released_children is how many children lived with them whose exemption went to the other parent. Enter 0 if none.")
        if not isinstance(others, dict) or set(others) - set(who.values()):
            raise InputError(f"{KEY}.care.paid_by_others is what a program or another person paid for each one's care, by first name, like {{\"Leo\": 1000}}. Use {{}} if none.")
        cared = [(p["who"], p["_born"], p["cannot_care_for_self"]) for p in x["people"]]
        W = {"11": E["regular"], "12": sum(p["can_be_claimed_as_dependent"] for p in fd["people"].values()) + released}
        W["13"] = W["11"] + W["12"]
        W["14"] = sum(not d["lived_with_you_over_half_year"] or (relationship(d["relationship"], d["first"]) == "NR" and f"dependent {i}" not in who) for i, d in enumerate(deps, 1))
        W["15"] = W["13"] - W["14"]
        youngest = max([b for _, b, _ in cared] + [d["_born"] for d in deps if d["lived_with_you_over_half_year"] and year - d["_born"].year < 13])
        age = year - youngest.year - ((youngest.month, youngest.day) > (1, 1))
        W["23"] = care_percent(W["15"], agi, age, data)
        if not W["23"]:
            return None
        if flag(a, "student", f"{KEY}.care") or x.get("deemed"):
            raise Unsupported("Someone was a student or disabled while they paid for care, so Oregon's care credit needs Schedule OR-WFHDC-ST or a closer look.")
        W["people"] = []
        for asked, p in zip(ret["care"]["people"], x["people"]):
            own, other = dollars(money(asked["expenses"])), dollars(money(others.get(p["first"]), f"{KEY}.care.paid_by_others"))
            W["people"].append({**p, "h": own + other, "i": other, "j": own})
        W["people"].sort(key=lambda p: p["_born"], reverse=True)
        W["providers"] = [self.provider(p, i) for i, p in enumerate(x["providers"], 1)]
        W["4"] = sum(p["paid"] for p in x["providers"])
        W["8"], W["9"], W["10"] = (sum(p[k] for p in W["people"]) for k in "hij")
        W["16"], W["17"] = r["most"]["two" if len(cared) > 1 else "one"], x["lines"].get("28", 0)
        W["18"], W["19"], W["20"], W["21"] = max(0, W["16"] - W["17"]), W["10"], x["lines"]["4"], x["lines"]["5"]
        W["22"] = min(W[k] for k in ("18", "19", "20", "21"))
        W["24"] = W["26"] = W["27"] = W["29"] = percent(W["22"], W["23"])
        return W if W["29"] else None

    def provider(self, p, i):
        """A provider's name and address in the pieces Schedule OR-WFHDC wants."""
        name = f"care provider #{i}"
        for k, why in (("phone", "phone number"), ("oregon_relationship", "provider's relationship to the child or adult they care for, like grandmother, or none")):
            if not p.get(k):
                raise InputError(f"{name}: {k} is missing. Oregon wants the {why}.")
        if p.get("kind") not in ("person", "organization"):
            raise InputError(f"{name}: kind must be person or organization.")
        parts = [x.strip() for x in p["address"].split(",")]
        end = parts[-1].split()
        if len(parts) < 3 or len(end) != 2 or len(end[0]) != 2 or len(end[1].replace("-", "")) not in (5, 9):
            raise InputError(f"{name}: address has to be like \"88 Example Road, Salem, OR 97301\", because Oregon has a box for each part.")
        out = {"street": ", ".join(parts[:-2]), "city": parts[-2], "state": end[0], "zip": end[1][:5], "zip4": end[1][5:].strip("-"), "phone": p["phone"], "code": relationship(p["oregon_relationship"], name), "paid": p["paid"]}
        if p["kind"] == "person":
            first, _, last = p["name"].strip().rpartition(" ")
            return {**out, "first": first, "last": last}
        return {**out, "business": p["name"]}

    def compute(self, ret, fd, q, data, notes):
        F, people, deps, status, s1, year = fd["f1040"], fd["people"], fd["deps"], fd["status"], fd["s1"] or {}, ret["tax_year"]
        agi, sa = F["11a"], fd["sa"]
        if flag(q, "other_credits", KEY):
            raise Unsupported("They have an Oregon credit that this skill doesn't do yet.")
        if flag(q, "noncitizen_without_green_card", KEY):
            raise Unsupported("Oregon's booklet gives no standard deduction, and no joint return, to someone who isn't a US citizen or permanent resident. The law (ORS 316.695) only says that about a \"nonresident noncitizen\", which may not mean "
                              "someone living here on a work visa. It can change the tax a lot, so ask the Oregon Department of Revenue first, at 503-378-4988.")
        for d in deps:
            relationship(d["relationship"], d["first"])
        add, fixed, pensions = self.codes(ret, fd, q, data, notes)
        E, own_medical = self.exemptions(fd, q, data), self.older_medical(fd, q, data)
        if s1.get("1") and not isinstance(q.get("refund_from_oregon"), bool):
            raise InputError(f"{KEY}.refund_from_oregon is missing. The federal return taxes a state refund. Was it Oregon's? Oregon doesn't tax its own, but taxes other states'.")
        trust = min(self.amount(q, "cultural_trust", "It's what they gave to the Oregon Cultural Trust, after giving at least as much to an Oregon cultural nonprofit."), by_status(data["cultural_trust"], status))
        local = self.amount(q, "local_income_tax", "It's income tax they paid in the year to a city, a county, Metro or another state, but not to Oregon.")
        A = itemized(sa, agi, 0 if fd["itemized"] and sa["5a_sales"] else local, trust, data)
        boxes = {who: (p["_born"].isoformat() <= data["age_or_blind"]["born_by"], p["blind"]) for who, p in people.items()}
        standard = standard_deduction(status, sum(map(sum, boxes.values())), max(0, fd["earned"]) if fd["claimed"] else None, data)

        L = {"6a": E["6a"], "6b": E["6b"], "6c": E["6c"], "6d": E["6d"], "6e": E["6e"], "7": agi, "8": sum(add.values()), "10": federal_tax(F, fd["s2"] or {}, (fd["s8962"] or {}).get("24", 0), status, data), "11": F["6b"],
             "12": s1.get("1", 0) if q.get("refund_from_oregon") else 0, "17": standard}
        L["9"] = L["7"] + L["8"]
        # Medical costs on Schedule OR-A shrink the subtraction for older people, so the two choices are compared with it included.
        medical = {False: older_medical(own_medical, None, agi, status, data), True: older_medical(own_medical, A if A["1"] else None, agi, status, data)}
        itemize = A["23"] + medical[True] > standard + medical[False]
        if itemize:
            L["16"] = A["23"]
            if not fd["itemized"]:
                notes.append("The Oregon return itemizes even though the federal one takes the standard deduction. Oregon lets people choose separately, and this lowers the tax.")
        else:
            L["16"] = 0
            if A["23"] > standard:
                notes.append("The Oregon return takes the standard deduction, though itemizing is a little more, because it leaves more of the special Oregon medical subtraction.")
        subtract = {**fixed, "351": medical[itemize]}
        L["13"] = sum(subtract.values())
        L["14"] = L["10"] + L["11"] + L["12"] + L["13"]
        L["15"] = L["9"] - L["14"]
        L["18"] = L["16"] if itemize else L["17"]
        L["19"] = max(0, L["15"] - L["18"])
        L["20"] = L["24"] = tax(L["19"], status, data)

        x = data["exemption"]
        L["25"] = x["each"] * ((E["regular"] if agi <= by_status(x["agi"], status) else 0) + (E["6e"] - E["regular"] if agi <= x["extra_agi"] else 0))
        x, gave = data["political"], self.amount(q, "political_contributions", "It's cash they gave to political parties, candidates in Oregon elections, or Oregon political action committees.")
        L["26"] = min(gave, by_status(x["most"], status)) if agi <= by_status(x["agi"], status) else 0
        standard_credits = {"807": trust, "811": self.retirement_credit(ret, fd, q, pensions, data)}
        L["27"] = sum(standard_credits.values())
        L["28"] = L["25"] + L["26"] + L["27"]
        L["29"] = L["31"] = max(0, L["24"] - L["28"])

        L["32"] = kicker(self.kicker_returns(q, year), data)
        if not q["kicker"]:
            notes.append(f"No kicker is claimed. It's {data['kicker_percent']}% of last year's Oregon tax, for anyone who filed a {year - 1} Oregon return and had tax before credits. If they still have to file for {year - 1}, do that first.")
        L["33"] = dollars(sum((t for _, _, t in self.w2s(fd)), D(0)) + sum((x[4] for x in self.payers(ret, people)), D(0)))
        L["34"] = self.amount(q, "credit_from_last_year", "It's the part of last year's Oregon refund they left for this year.")
        L["35"] = self.estimated(ret) + dollars(money(q.get("extension_payment"), f"{KEY}.extension_payment"))
        x = data["eic_percent"]
        L["37"] = percent(F["27a"], x["young" if any(year - d["_born"].year < x["under_age"] for d in deps) else "other"])
        x = data["kids"]
        losses = max(0, -F["7a"]) + max(0, -s1.get("3", 0))
        children = sum(year - d["_born"].year <= x["oldest"] and d["lived_with_you_over_half_year"] for d in deps)
        L["38"] = kids_credit(children, L["15"] + sum(subtract[k] for k in ("390", "391", "392")) + max(0, losses - x["losses"]), data)
        if any(year - date.fromisoformat(c["birth_date"]).year <= x["oldest"] for c in (ret.get("eitc") or {}).get("other_children") or []):
            notes.append("A child of 5 or younger lives there but is someone else's dependent. If they're the custodial parent, they may still get the Oregon Kids Credit for that child, which this return doesn't claim. Call the Oregon Department of Revenue at 503-378-4988.")
        W = self.care(ret, fd, q, E, data)
        refundable = {"895": W["29"] if W else 0}
        for code, key, plan in (("896", "college_savings", "an Oregon college savings (Embark or MFS 529) account"), ("897", "able_savings", "an Oregon ABLE account")):
            refundable[code] = savings_credit(self.amount(q, key, f"It's what they put into {plan} for the year."), agi, status, data)
        L["39"] = sum(refundable.values())
        L["40"] = sum(L[k] for k in ("32", "33", "34", "35", "37", "38", "39"))
        L["41"] = L["47"] = L["53"] = max(0, L["40"] - L["31"])
        L["42"] = L["46"] = max(0, L["31"] - L["40"])
        self.warnings(fd, q, L, data, notes)

        C = {letter: [(code, x) for code, x in sorted(rows.items()) if x] for letter, rows in (("A", add), ("B", subtract), ("D", standard_credits), ("F", refundable))}
        cover = [("Income after subtractions (line 15)", L["15"]), ("Oregon taxable income (line 19)", L["19"]), ("Tax (line 20)", L["20"]), ("Tax after credits (line 31)", L["31"])]
        cover += [(name, x) for name, x in (("Kicker (line 32)", L["32"]), ("Oregon tax withheld (line 33)", L["33"]), ("Other payments (lines 34 and 35)", L["34"] + L["35"]), ("Refundable credits (lines 37 to 39)", L["37"] + L["38"] + L["39"])) if x]
        sheets = {form: {k: (name, x[k]) for k, name in LABELS[form].items() if x.get(k)} for form, x in (("Form OR-40", L), ("Schedule OR-A", A if itemize else {}), ("Schedule OR-WFHDC", W or {}))}
        sheets["Schedule OR-ASC"] = {f"code {code}": (CODES[code], x) for rows in C.values() for code, x in rows}
        return {"refund": L["47"], "owed": L["46"], "cover": cover, "sheets": {k: x for k, x in sheets.items() if x}, "L": L, "A": A if itemize else None, "C": C, "W": W, "E": E, "boxes": boxes}

    def retirement_credit(self, ret, fd, q, pensions, data):
        """Schedule OR-ASC code 811. Household income includes money that isn't on a return, so it's only asked for when the rest could qualify."""
        r, F, status = data["retirement"], fd["f1040"], fd["status"]
        pension = sum(x for who, x in pensions.items() if fd["data"]["year"] - fd["people"][who]["_born"].year >= r["age"])
        benefits = F["6a"]
        known = max(0, F["11a"] - F["6b"] - (fd["s1"] or {}).get("1", 0))
        if pension <= 0 or not retirement_credit(pension, benefits, known, status, data):
            return 0
        household = self.amount(q, "household_income", "They may get the retirement income credit. It's all the household's money for the year, taxed or not, without Social Security or state refunds. references/states/or.md has the list.")
        return retirement_credit(pension, benefits, household, status, data)

    def warnings(self, fd, q, L, data, notes):
        """Other Oregon taxes with forms of their own."""
        people, r = fd["people"], data["transit"]
        for who, wages in by_person(q, "wages_without_transit_tax", people, "It's W-2 pay from an employer outside Oregon that didn't take out the statewide transit tax, by person, like {\"taxpayer\": 30000}.").items():
            wages = dollars(money(wages, f"{KEY}.wages_without_transit_tax"))
            if wages:
                notes.append(f"The {who} owes about ${percent(wages, r['statewide_percent']):,} of Oregon statewide transit tax on ${wages:,} of pay. File Form OR-STI by the same due date, online at oregon.gov/dor or by mail. It isn't in this packet.")
        earners = {who: se["3"] for who, se in fd["se"].items() if se["3"] > r["earnings_over"]}
        if earners:
            places = by_person(q, "transit_district", people, "Did they do business in the TriMet district (the Portland area) or the Lane Transit District (Eugene and Springfield)? Use {\"taxpayer\": \"TriMet\"} or \"Lane\".")
            if set(places.values()) - {"TriMet", "Lane"}:
                raise InputError(f"{KEY}.transit_district has to be \"TriMet\" or \"Lane\" for each person. Leave out anyone who did no business in either.")
            for who, place in places.items():
                if who in earners:
                    form, rate = r[place]
                    notes.append(f"The {who} owes {place} transit self-employment tax: about ${percent(earners[who] - r['earnings_over'], rate):,} if all the business was in the district. File {form} by the same due date, by itself, not with Form OR-40. It isn't in this packet.")
        if L["19"] > by_status(data["portland_area_over"], fd["status"]):
            if not isinstance(q.get("metro_or_multnomah"), bool):
                raise InputError(f"{KEY}.metro_or_multnomah is missing. With this much income, people who live or work in the Portland area (Metro) or Multnomah County file local income tax returns too. Did they? Use true or false.")
            if q["metro_or_multnomah"]:
                notes.append("They may owe the Metro Supportive Housing tax, the Multnomah County Preschool for All tax, or both. Portland collects those on separate returns, which aren't in this packet: portland.gov/revenue/personal-tax.")
        if L["31"] - L["32"] - L["37"] - L["38"] - L["39"] - L["33"] >= data["underpayment_over"]:
            notes.append(f"Oregon may charge interest for paying too little during the year, because ${data['underpayment_over']:,} or more wasn't withheld. Line 44 is left blank. Form OR-10 works it out and lists the exceptions, such as no Oregon tax the year before.")

    # ------------------------------------------------ the forms

    def person(self, at, p, number):
        """Name, birth date and number, for any box group whose names start with at."""
        return {f"{at}first": p["first"], f"{at}mi": p.get("middle_initial"), f"{at}last": surname(p), f"{at}dob": p["_born"].strftime("%m %d %Y"), f"{at}ssn": ssn(number)}

    def dependents(self, fd, st, private):
        """Everything the two lists of dependents want, from youngest to oldest."""
        out = [{**self.person("", d, anyone_ssn(f"dependent {i}", private)), "code": relationship(d["relationship"], d["first"]), "disabled": d["first"] in st["E"]["children"], "born": d["_born"]} for i, d in enumerate(fd["deps"], 1)]
        return sorted(out, key=lambda d: d["born"], reverse=True)

    def forms(self, ret, fd, st, private, folder):
        from packet import federal_forms
        L, E, C, A, W, people, a, q = st["L"], st["E"], st["C"], st["A"], st["W"], fd["people"], ret["address"], ret[KEY]
        top = {"last": surname(people["taxpayer"]), "ssn": ssn(private.get("taxpayer_ssn"))}
        always = ("6a", "6c", "6d", "6e", "7", "9", "14", "15", "16", "17", "18", "19", "20", "24", "28", "29", "31", "40")
        v = {k: x for k, x in L.items() if x or k in always}
        phone = "".join(c for c in str(people["taxpayer"].get("phone") or "") if c.isdigit())[-10:]
        v.update({"street": f"{a['street']}, Apt {a['apt']}" if a.get("apt") else a["street"], "city": a["city"], "state": a["state"], "zip": a["zip"][:5], "zip4": a["zip"][5:].strip("-"),
                  "phone": f"{phone[:3]} {phone[3:6]} {phone[6:]}" if len(phone) == 10 else "", fd["status"]: True, "extension": bool(q.get("extension_filed"))})
        for who, p in people.items():
            at, line, (old, blind) = ("sp_", "6b", "cd") if who == "spouse" else ("", "6a", "ab")
            claimed = p["can_be_claimed_as_dependent"]
            v.update(self.person(at, p, private.get(f"{who}_ssn")))
            v.update({line: L[line], f"{line}_regular": not claimed, f"{line}_claimed": claimed, f"{line}_severe": who in E["severe"], f"17{old}": st["boxes"][who][0], f"17{blind}": st["boxes"][who][1], f"{at}new_ssn": who in (q.get("new_ssn") or [])})
        deps = self.dependents(fd, st, private)
        for i, d in enumerate(deps[:3], 1):
            v.update({f"d{i}_{k}": x for k, x in d.items() if k != "born"})
        if st["refund"]:
            v.update({k: x for k, x in self.bank_values(private).items() if k != "deposit"})
        if not st["refund"] and not st["owed"]:
            v["46"] = 0
        out = [("Form OR-40", self.fill(folder, st, "or-40", v))]
        if A:
            out.append(("Schedule OR-A", self.fill(folder, st, "or-a", {**top, **{k: x for k, x in A.items() if x}})))
        out += [("Schedule OR-ASC", self.fill(folder, st, "or-asc", {**top, **x})) for x in self.adjustment_pages(L, C)]
        if len(deps) > 3:
            v = {**top, "6": len(deps) - 3, "7": sum(d["disabled"] for d in deps[3:])}
            for i, d in enumerate(deps[3:], 1):
                v.update({f"d{i}_{k}": x for k, x in d.items() if k != "born"})
            out.append(("Schedule OR-ADD-DEP", self.fill(folder, st, "or-add-dep", v)))
        if W:
            out.append(("Schedule OR-WFHDC", self.fill(folder, st, "or-wfhdc", self.care_values(fd, W, private))))
        wanted = [(name, sheets) for name, sheets in federal_forms(ret, fd, private) if name in ("Form 1040", "Schedule 1", "Schedule 1-A", "Schedule 2", "Schedule 3")]
        numbers = [name.split()[-1] for name, _ in wanted[1:]]
        listed = f" with Schedule{'s' * (len(numbers) > 1)} {' and '.join([', '.join(numbers[:-1])] * (len(numbers) > 1) + numbers[-1:])}" if numbers else ""
        return out + [(f"a copy of federal Form 1040{listed}", [p for _, sheets in wanted for p in sheets])]

    def adjustment_pages(self, L, C):
        """Schedule OR-ASC, and a second one when there are more codes than lines. The totals go on the first."""
        room, totals = {"A": 2, "B": 3, "D": 5, "F": 3}, {"A": ("A5", "8"), "B": ("B7", "13"), "D": ("D16", "27"), "F": ("F7", "39")}
        sheets = [{} for _ in range(max(-(-len(C[k]) // n) for k, n in room.items()))]
        for letter, rows in C.items():
            for i, (code, x) in enumerate(rows):
                sheet, line = divmod(i, room[letter])
                sheets[sheet].update({f"{letter}{line + 1}_code": code, f"{letter}{line + 1}": x})
            if rows:
                box, line = totals[letter]
                sheets[0][box] = L[line]
        return sheets

    def care_values(self, fd, W, private):
        v = {k: x for k, x in W.items() if k.isdigit()}
        v.update({"23_ones": "0", "23": f"{W['23']:02d}", "25": 0, "28": 0})
        for who, p in fd["people"].items():
            at = "sp_" if who == "spouse" else ""
            v.update({k: x for k, x in self.person(at, p, private.get(f"{who}_ssn")).items() if not k.endswith("dob")})
        for i, (p, asked) in enumerate(zip(W["providers"], fd["care"]["providers"]), 1):
            number = "" if asked.get("tax_exempt") else provider_id(asked, i - 1, private)
            digits = "".join(c for c in str(p["phone"]) if c.isdigit())[-10:]
            v.update({f"p{i}_{k}": x for k, x in p.items() if k != "phone"})
            v.update({f"p{i}_phone": f"{digits[:3]} {digits[3:6]} {digits[6:]}", f"p{i}_ein" if "business" in p else f"p{i}_ssn": number and (f"{number[:2]} {number[2:]}" if "business" in p else ssn(number))})
        for i, p in enumerate(W["people"], 1):
            n = int(p["who"].split()[1]) if p["who"] != "spouse" else 0
            code = relationship(fd["deps"][n - 1]["relationship"], p["first"]) if n else "SP"
            v.update({f"q{i}_{k}": x for k, x in {**self.person("", fd["deps"][n - 1] if n else fd["people"]["spouse"], anyone_ssn(p["who"], private)), "code": code, "disabled": p["cannot_care_for_self"], "h": p["h"], "i": p["i"], "j": p["j"]}.items()})
        return v

    def fill(self, folder, st, form, values):
        """Capital letters, and numbers at the right end of the digit boxes. The commas, dashes and slashes are printed in between, so each takes a space."""
        path, fields, text = folder / st["data"]["forms"][form]["url"].rsplit("/", 1)[-1], self.MAPS[form], {}
        size = {name: int(most) for page in PdfReader(str(path)).pages for name, _, _, most, flags in pdfkit.widgets(page) if flags & pdfkit.COMB and most}
        for k, x in values.items():
            if x is None or isinstance(x, bool):
                text[k] = x
                continue
            room, x = size.get(fields[k]), f"{x:,}".replace(",", " ") if isinstance(x, int) else str(x).upper()
            if room:
                if x.startswith("-"):
                    x = ("\u2013 " if len(x) % 4 == 0 else "\u2013") + x[1:]          # not on top of a printed comma, and pdfkit drops a plain hyphen
                x = x.replace("-", " ")
                if len(x) > room:
                    raise RuntimeError(f"{path.name}: {x} doesn't fit in {k}")
                x = x.rjust(room) if isinstance(values[k], int) else x
            text[k] = x
        return pdfkit.fill(path, fields, text)

    def filing(self, ret, fd, st, private):
        L, W, data, year = st["L"], st["W"], st["data"], ret["tax_year"]
        write, attach = [], []
        if ret[KEY].get("new_ssn"):
            write.append("Write the old identification number on the first line of the box on Form OR-40, page 8, because this is the first Oregon return with a new Social Security number.")
        if W:
            providers = fd["care"]["providers"]
            if any(not p.get("tax_exempt") and not provider_id(p, i, private) for i, p in enumerate(providers)):
                write.append(("Write in each care provider's tax number", "on Schedule OR-WFHDC, section 1. Form W-10 or the year-end statement has it."))
        if L["33"]:
            attach.append("Put a copy of every W-2 and 1099 that shows Oregon tax on top of Form OR-40.")
        if W and any(p.get("tax_exempt") for p in providers):
            attach.append("Ask the tax-exempt care provider to fill out federal Form W-10, and add it behind Schedule OR-WFHDC.")
        if st["owed"] < data["no_payment_under"]:
            pay = f"Oregon doesn't ask for a payment of less than ${data['no_payment_under']}."
        else:
            pay = (f"Pay from a bank account at oregon.gov/dor. It's free. A card costs extra. Or make a check out to \"Oregon Department of Revenue\", write \"{year} Form OR-40\", your daytime phone number and the last four digits of your Social Security number on it "
                   f"in blue or black ballpoint, and lay it on top of everything. No voucher is needed with the return. To mail a check by itself, use Form OR-40-V and write 01/01/{year} and 12/31/{year} as its tax year.")
        online = "You can file this return online for free with Direct File Oregon, at oregon.gov/dor."
        if st["refund"]:
            online += " Paper refunds take longer: the state said they would start in April."
        return {"sign": "Form OR-40, page 7", "ssn_where": "They go at the top of all 8 pages of Form OR-40, beside each dependent on page 2, and on each Oregon schedule and the federal copy.", "bank_where": "on Form OR-40 page 6, line 54" if st["refund"] else "", "write": write, "attach": attach,
                "print": "Use plain white letter paper and black ink, one side only. In the print window choose \"Actual size\" or 100%, not \"Fit to page\". Mail these printed pages, not photocopies of them. If anything on Form OR-40 changes later, print page 1 again too.",
                "stack": "Don't use staples, paper clips or tape. Use an envelope of at least 4 by 9\u00bd inches.", "pay": pay, "address": data["mail"]["payment" if st["owed"] else "refund"], "online": online}
