"""Indiana Form IT-40 with its schedules, and the county tax on Schedule CT-40. The file is in_.py because "in" is a Python word."""
import re
from datetime import date
from decimal import Decimal as D

from common import InputError, Unsupported, by_status, day, dollars, flag, money
from names import child_ssn, couple
from pdfkit import lines
from states.base import State, line_sheets, percent, under

KEY = "indiana"
MAIN, WITHHOLDING, COUNTY = "Form IT-40", "Schedule IN-W", "Schedule CT-40"
NUMERALS = {"2ND": "II", "3RD": "III", "4TH": "IV", "5TH": "V"}

LABELS = {
    MAIN: {"1": "Federal adjusted gross income", "2": "Add-backs", "3": "Line 1 plus line 2", "4": "Deductions", "5": "Line 3 minus line 4", "6": "Exemptions", "7": "Indiana adjusted gross income",
           "8": "State tax", "9": "County tax", "10": "Other taxes", "11": "Total tax", "12": "Credits", "13": "Offset credits", "14": "Total credits", "15": "Total tax", "16": "Overpaid", "18": "Overpayment",
           "21": "Refund", "23": "Tax still due", "26": "Amount you owe"},
    "Schedule 1": {"3": "Interest from other states' bonds", "7": "Total add-backs"},
    "Schedule 2": {"1": "Renter's deduction", "2": "Homeowner's property tax deduction", "3": "State tax refund on the federal return", "4": "US government interest", "5": "Taxable Social Security",
                   "6": "Taxable railroad retirement", "7": "Active duty military pay", "8": "Private school or homeschool", "10": "Unemployment that isn't taxed", "11a": "Other deduction", "11b": "Other deduction",
                   "11c": "Other deduction", "12": "Total deductions"},
    "Schedule 3": {"1": "You and your spouse", "2": "Dependents", "3": "Dependent children", "4": "65 or older, or blind", "5": "65 or older, more", "6": "Adopted children", "7": "Total exemptions"},
    "Schedule 4": {"1": "Use tax", "4": "Total other taxes"},
    "Schedule 5": {"1": "Indiana state tax withheld", "2": "Indiana county tax withheld", "4": "Estimated tax paid", "5": "Unified tax credit for the elderly", "6": "Earned income credit", "7": "Lake County credit",
                   "13": "Total credits"},
    "Schedule 6": {"1": "Local taxes paid outside Indiana", "4": "College credit", "6a": "Other credit", "6b": "Other credit", "8": "Total offset credits"},
    COUNTY: {"1A": "Income", "2A": "County rate", "3A": "County tax", "4": "Total", "7": "County tax"},
}


# ---------------------------------------------------------------- worksheets

def untaxed_unemployment(paid, agi, status, data):
    """Unemployment Compensation Worksheet. paid is what the federal return taxed."""
    over = max(0, agi - by_status(data["unemployment_base"], status))
    return paid - min(paid, dollars(D(over) / 2))


def civil_service(annuity, benefits, data):
    return max(0, min(annuity, data["civil_service"]["most"]) - benefits)


def elderly_credit(agi, count, data):
    """count is how many of them are 65 or older."""
    return under(data["elderly"]["both" if count > 1 else "one"], agi, 0) if count else 0


def lake_county(agi, paid, data):
    """Worksheets A and B. agi is line 7 without the homeowner's deduction."""
    x = data["lake_county"]
    if agi >= x["under"]:
        return 0
    return min(paid, x["most"] if agi < x["full_under"] else dollars((x["under"] - agi) * D(x["rate"])))


def within(credits, limit):
    """The Combined Limitation: when credits are more than the tax, the last ones shrink."""
    out = []
    for x in credits:
        out.append(min(x, limit))
        limit -= out[-1]
    return out


# ---------------------------------------------------------------- forms

def _ssn(name="SSN"):
    return {"ssn_a": f"{name} 1", "ssn_b": f"{name} 2", "ssn_c": f"{name} 3"}


def _numbered(*keys, name="Line {}"):
    return {k: name.format(k) for k in keys}


IT40 = {
    "ssn_a": "SSN 1", "ssn_b": "SSN 2", "ssn_c": "SSN 3", "sp_ssn_a": "Spouse SSN 1", "sp_ssn_b": "Spouse SSN 2", "sp_ssn_c": "Spouse SSN 3",
    "first": "Your First Name", "middle": "Your Middle Initial", "last": "Your Last Name", "suffix": "Your Suffix",
    "sp_first": "Spouse First Name", "sp_middle": "Spouse Middle Initial", "sp_last": "Spouse Last Name", "sp_suffix": "Spouse Suffix",
    "street": "Present Address", "city": "Present City", "state": "Present State", "zip": "Present ZIP",
    "lived_taxpayer": "County You Lived", "worked_taxpayer": "County You Worked", "lived_spouse": "County Spouse Lived", "worked_spouse": "County Spouse Worked",
    **_numbered("1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "18", "21", "23", "26"),
    "routing": "Routing Number", "account": "Account Number", "checking": "Account Type/0", "savings": "Account Type/1",
}
HEAD = {"name": "Name", **_ssn()}
SCHEDULE_1 = {**HEAD, **_numbered("3", "7")}
SCHEDULE_2 = {**HEAD, "rent_address": "Address Where Rented", "landlord": "Landlord Name and Address", "rent_months": "Months Rented", "rent_paid": "Rent Paid",
              "home_address": "Homeowner Address", "home_months": "Months Lived", "home_paid": "Property Tax Paid", **_numbered("1", "2", "3", "4", "5", "6", "7", "8", "10", "11a", "11b", "11c", "12"),
              **{f"{k}_{i}": f"Deduction {n} {i}" for i in (1, 2, 3) for k, n in (("name", "Name"), ("code", "Code"))}}
SCHEDULE_3 = {**HEAD, **_numbered("1", "2", "3", "4", "5", "6", "7"), "box5": "IN-DEP Box 5", "box6": "IN-DEP Box 6", "older_taxpayer": "You 65 1/Yes", "older_spouse": "Spouse 65 1/Yes",
              "blind_taxpayer": "You Blind/Yes", "blind_spouse": "Spouse Blind/Yes", "boxes4": "X Box 1", "line1": "IT-40 Line 1", "more_taxpayer": "You 65 2/Yes", "more_spouse": "Spouse 65 2/Yes",
              "boxes5": "X Box 2", "adopted": "IN-DEP-A Box 6"}


def _person(i, kind):
    out = {"first": f"First Name {kind} {i}", "last": f"Last Name {kind} {i}"}
    for x in ("SSN", "DOB"):
        out.update({f"{x.lower()}_{c}": f"{x} {n} {kind} {i}" for n, c in enumerate("abc", 1)})
    return out


# The boxes for "additional exemption" on Schedule IN-DEP are numbered 5 to 8, one for each dependent, and so are the ones for "first time".
IN_DEP = {"name": "Name", **_ssn("Your SSN"), "count": "Box 8", "boxes": "Box 7"}
IN_DEP_A = {"name": "Name", **_ssn("Your SSN"), "count": "Box 6"}
IN_EIC = {**HEAD, "1": "Federal EIC", "2": "Earned Income", "3": "Indiana EIC"}
for _i in range(1, 5):
    IN_DEP.update({f"{_i}_{k}": v for k, v in _person(_i, "Dependent").items()})
    IN_DEP.update({f"{_i}_child": f"Additional Exemption {_i + 4}/Yes", f"{_i}_new": f"First Time {_i + 4}/Yes"})
    IN_DEP_A.update({f"{_i}_{k}": v for k, v in _person(_i, "Adopted Dependent").items()})
    IN_DEP_A.update({f"{_i}_taxpayer": f"Taxpayer Adoptive Parent {_i}/Yes", f"{_i}_spouse": f"Spouse Adoptive Parent {_i}/Yes"})
for _i in range(1, 4):
    IN_EIC.update({f"{_i}_first": f"First Name {_i}", f"{_i}_last": f"Last Name {_i}", f"{_i}_ssn_a": f"SSN 1 Child {_i}", f"{_i}_ssn_b": f"SSN 2 Child {_i}", f"{_i}_ssn_c": f"SSN 3 Child {_i}",
                   f"{_i}_who": f"Relationship {_i}", f"{_i}_age": f"Age {_i}", f"{_i}_where": f"Location {_i}"})
SCHEDULE_4 = {**HEAD, **_numbered("1", "4")}
SCHEDULE_5 = {**HEAD, **_numbered("1", "2", "4", "5", "6", "7", "13", name="Line 1.{}")}
SCHEDULE_6 = {**HEAD, **_numbered("1", "4", "6a", "6b", "8"), **{f"{k}_{i}": f"Credit {n} 6.{i}" for i in (1, 2) for k, n in (("name", "Name"), ("code", "Code"))}}
SCHEDULE_7 = {**HEAD, "filing": "Federal Filing/0", "state_taxpayer": "State You Worked", "pay_taxpayer": "Your Income", "state_spouse": "State Spouse Worked", "pay_spouse": "Spouse Income",
              "federal": "Form 4868/Yes", "indiana": "Form IT-9/Yes", "phone": "Taxpayer Telephone", "email": "Taxpayer Email"}
CT40 = {**HEAD, "street": "Principal residence address", "city": "Present City ", "state": "Present State ", "zip": "Present ZIP ",
        "sp_street": "Spouse principal residence address ", "sp_city": "Present City 2", "sp_state": "Present State 2", "sp_zip": "Present ZIP 2", **_numbered("1A", "3A", "4", "7"), "2A": "Line 2B 2"}
IN_529 = {**HEAD, **_numbered("10", "11", "12", "13", "14", "15", "16")}
for _i in range(1, 10):
    IN_529.update({f"{_i}_not_yours": f"Column A {_i}/Yes", f"{_i}_college": f"Column C {_i}", f"{_i}_school": f"Column D {_i}"})
CC40 = {"name": "Name 1", **_ssn(), "individual": "Type of Return/0"}
for _i in range(1, 6):
    CC40.update({f"{_i}_college": f"College University Name {_i}", f"{_i}_code": f"Code Number {_i}", f"{_i}_date": f"Date of Contribution {_i}", f"{_i}_amount": "Amount of Contribution" + (f" {_i}" if _i > 1 else "")})
for _c in "AB":
    CC40.update({f"{k}{_c}": f"Line {k} {_c}" for k in "12456"})
IN_W = {"name": "Name", **_ssn("Your SSN"), "26": "Total State Tax Withheld", "27": "Total Local Tax Withheld"}
for _i in range(1, 26):
    IN_W.update({f"{_i}_{k}": f"{n} {_i}" for k, n in (("ssn", "SSN"), ("form", "Form Code"), ("id", "Employer Payer ID"), ("income", "State Income"), ("tax", "State Tax Withheld"),
                                                      ("local_income", "Local Income"), ("local_tax", "Local Tax Withheld"), ("place", "Locality Code"))})


def split(number, name="ssn"):
    """Indiana gives each part of a Social Security number its own box."""
    return {f"{name}_a": number[:3], f"{name}_b": number[3:5], f"{name}_c": number[5:]} if number else {}


def plain(text):
    """Capitals, and no apostrophes."""
    return re.sub("['\u2019`]", "", str(text or "")).upper()


def suffix(p):
    x = plain(p.get("suffix")).replace(".", "").strip()
    return NUMERALS.get(x, x)


def names(people):
    return " & ".join(" ".join(x for x in (plain(p["first"]), plain(p.get("middle_initial")), plain(p["last"]), suffix(p)) if x) for p in people.values())


def street(a):
    return plain(" ".join(x for x in (a["street"], a.get("apt")) if x))


def in_full(a):
    return ", ".join((" ".join(x for x in (a["street"], a.get("apt")) if x), a["city"], f"{a['state']} {a['zip']}"))


def is_box(a):
    return bool(re.search(r"\bP\.?\s*O\.?\s*BOX\b|\bPOST OFFICE BOX\b", str(a["street"]).upper()))


def eic_letters(c, year):
    """The letters on Schedule IN-EIC for a child's relationship, age and location."""
    word, age = c["relationship"].lower(), year - c["_born"].year
    if "foster" in word:
        who = "D"
    elif re.search(r"\bgrand ?(son|daughter|child)\b", word):
        who = "B"
    elif re.search(r"\bstep-? ?(son|daughter|child)\b", word):
        who = "C"
    else:
        who = "A" if re.search(r"\b(son|daughter|child)\b", word) else "E"
    return who, "A" if age < 18 else "B" if age == 18 else "C" if c.get("full_time_student") and age < 24 else "D", "B" if age == 0 else "A"


class Indiana(State):
    CODE, NAME, KEY, AGENCY = "IN", "Indiana", KEY, "Indiana Department of Revenue"
    SAME_TAX = ("KY", "MI", "OH", "PA", "WI")
    WRITE = staticmethod(str)
    FULL_NAMES = True       # Schedule 5's boxes are called "Line 1.1" and so on
    MAPS = {"it-40": IT40, "schedule-1": SCHEDULE_1, "schedule-2": SCHEDULE_2, "schedule-3": SCHEDULE_3, "in-dep": IN_DEP, "in-dep-a": IN_DEP_A, "schedule-4": SCHEDULE_4, "schedule-5": SCHEDULE_5,
            "schedule-6": SCHEDULE_6, "schedule-7": SCHEDULE_7, "ct-40": CT40, "in-eic": IN_EIC, "in-529": IN_529, "cc-40": CC40, "in-w": IN_W}

    # ------------------------------------------------ the answers

    def counties(self, q, people, data):
        """The county code for the tax, after checking everyone's."""
        out = {}
        for key, more, why in (("county_lived", ("00",), "It's the two-digit code, in quotes, of the county where each person lived on January 1, 2025, like \"49\" for Marion."),
                               ("county_worked", ("00", *data["states"].values()), "It's the two-digit code, in quotes, of the county where each person's main job was on January 1, 2025. Use the county they lived in for anyone retired or without a job.")):
            why = why.replace("2025", str(data["year"]))
            x = self.people_in(q, key, people, why + " {}")
            for who in people:
                if x.get(who) not in (*data["counties"], *more):
                    raise InputError(f"{KEY}.{key}.{who} is missing, or isn't a code on the chart. {why} data/{data['year']}/{KEY}.json lists them.")
            out[key] = x
        lived = set(out["county_lived"].values())
        if "00" in lived:
            raise Unsupported("Someone lived outside Indiana on January 1. That's part-year residence, or military service with its own county rules, and this skill doesn't do either.")
        if len(lived) > 1:
            raise Unsupported("They lived in different counties on January 1, so each person's income and exemptions go in a separate column of Schedule CT-40. This skill doesn't do that yet.")
        return lived.pop(), out

    def homes(self, ret, q, people):
        """Where each person lived on January 1. Schedule CT-40 doesn't take a post office box."""
        moved = self.people_in(q, "address_on_january_1", people, "It's for anyone whose home address on January 1 of the tax year isn't the address on the return: {\"taxpayer\": {\"street\": ..., \"city\": ..., \"state\": \"IN\", \"zip\": ...}}, or {} if it's the same.")
        out = {}
        for who in people:
            a = moved.get(who) or ret["address"]
            if not isinstance(a, dict) or any(not a.get(k) for k in ("street", "city", "state", "zip")):
                raise InputError(f"{KEY}.address_on_january_1.{who} needs a street, city, state and zip.")
            if is_box(a) or a["state"] != "IN":
                raise InputError(f"{KEY}.address_on_january_1.{who} has to be the street address in Indiana where they lived on January 1. Schedule CT-40 doesn't take a post office box or another state.")
            out[who] = a
        return out

    def entries(self, q, key, why):
        x = q.get(key)
        if not isinstance(x, list):
            raise InputError(f"{KEY}.{key} is missing. {why} Use [] if none.")
        return x

    def rent(self, q):
        rows = self.entries(q, "rent", "List each place they rented as their main home, if the owner pays Indiana property tax on it: {\"paid\": 9600, \"months\": 12, \"landlord\": \"name and address\", \"address\": \"\"}.")
        for i, x in enumerate(rows, 1):
            for k in ("paid", "months", "landlord"):
                if not x.get(k):
                    raise InputError(f"{KEY}.rent #{i}: {k} is missing.")
        return rows, dollars(sum((money(x["paid"], f"{KEY}.rent") for x in rows), D(0)))

    def property_tax(self, q, data):
        rows = self.entries(q, "home_property_tax", "List the Indiana property tax paid in the year on their main home: {\"county\": \"49\", \"paid\": 1900, \"months\": 12}.")
        for i, x in enumerate(rows, 1):
            if x.get("county") not in data["counties"]:
                raise InputError(f"{KEY}.home_property_tax #{i}: county has to be the two-digit code, in quotes, of the county that was paid.")
            for k in ("paid", "months"):
                if not x.get(k):
                    raise InputError(f"{KEY}.home_property_tax #{i}: {k} is missing.")
        lake = [money(x["paid"]) for x in rows if x["county"] == data["lake_county"]["code"]]
        return rows, dollars(sum((money(x["paid"], f"{KEY}.home_property_tax") for x in rows), D(0))), dollars(sum(lake, D(0)))

    def children(self, deps, people, data):
        """[(gets the $1,500, first year, whose adopted child)] for each dependent."""
        out = []
        for i, d in enumerate(deps, 1):
            age, name = data["year"] - d["_born"].year, f"dependent {i} ({d['first']})"
            if not (age < data["child_under"] or d["full_time_student"] and age < data["student_under"]):
                out.append((False, False, []))
                continue
            if not isinstance(d.get("indiana_child"), bool):
                raise InputError(f"{name}: indiana_child is missing. Is this their own child, a stepchild, an adopted child, a foster child who lived with them all year, or a child they're the legal guardian of?")
            if not d["indiana_child"]:
                out.append((False, False, []))
                continue
            new = age == 0
            if not new:
                if not isinstance(d.get("indiana_first_year"), bool):
                    raise InputError(f"{name}: indiana_first_year is missing. Is this the first year anyone could claim this child? It's almost always false, unless the child was adopted or came to them this year.")
                new = d["indiana_first_year"]
            adopted = d.get("indiana_adopted_by")
            if not isinstance(adopted, list) or set(adopted) - set(people):
                raise InputError(f"{name}: indiana_adopted_by is missing. List who on this return adopted this child, by the end of the year: [], [\"taxpayer\"], [\"spouse\"] or both.")
            out.append((True, new, adopted))
        return out

    def work_elsewhere(self, fd, q, people, data):
        """{person: (state, dollars)} for pay earned in the states next door, and the local tax paid there."""
        x = self.people_in(q, "other_state_work", people, "It's pay earned in Illinois, Kentucky, Michigan, Ohio, Pennsylvania or Wisconsin, like {\"taxpayer\": {\"state\": \"KY\", \"wages\": 50000}}, or {} if none.")
        out = {}
        for who, a in x.items():
            if not isinstance(a, dict) or a.get("state") not in data["states"]:
                raise InputError(f"{KEY}.other_state_work.{who} needs one state, out of {', '.join(data['states'])}, and wages.")
            if a["state"] == "IL":
                raise Unsupported("Illinois taxes pay earned there, so the return needs Indiana's credit for tax paid to another state. This skill doesn't do that yet.")
            out[who] = (a["state"], self.amount(a, f"other_state_work.{who}.wages", "It's the pay earned in that state."))
        for i, w in enumerate(fd["w2s"], 1):
            for r in w.get("state") or []:
                if r.get("state") in self.SAME_TAX and money(r.get("wages")) and out.get(w["owner"], ("",))[0] != r["state"]:
                    raise InputError(f"W-2 #{i} shows pay from {r['state']}, but {KEY}.other_state_work doesn't have it. Schedule 7 has room for one state for each person.")
        rows = self.entries(q, "local_tax_elsewhere", "List income tax that a city or county outside Indiana kept: {\"place\": \"Louisville, KY\", \"income\": 50000, \"tax\": 1100}.")
        if len(rows) > 1:
            raise Unsupported("Local income tax paid to more than one place outside Indiana needs a separate worksheet for each. This skill doesn't do that.")
        if not rows and any(r.get("state") in self.SAME_TAX and money(r.get("local_tax")) for w in fd["w2s"] for r in w.get("state") or []):
            raise InputError(f"A W-2 shows local tax paid outside Indiana, but {KEY}.local_tax_elsewhere is empty. It can lower the county tax.")
        local = None
        if rows:
            if not rows[0].get("place"):
                raise InputError(f"{KEY}.local_tax_elsewhere: place is missing.")
            local = {k: self.amount(rows[0], f"local_tax_elsewhere.{k}", "It's from the W-2 or that place's own tax return.") for k in ("income", "tax")}
        return out, local

    def withheld_rows(self, ret, fd, data):
        """The rows of Schedule IN-W: [(whose, form code, state income, state tax, local income, local tax, county)], and the W-2 each came from."""
        rows, sources, people = [], [], fd["people"]

        def place(x, tax, key, name):
            if not tax:
                return ""
            if x.get(key) not in data["counties"]:
                raise InputError(f"{name}: {key} is missing, or isn't a code on Indiana's county chart. It's the two-digit code, in quotes, of the county the local tax went to.")
            return x[key]
        self.w2s(fd)                                    # stops for other states
        for i, w in enumerate(fd["w2s"], 1):
            name = f"W-2 #{i} ({w['employer']})"
            for r in (r for r in w.get("state") or [] if r.get("state") == "IN"):
                if r.get("local_tax") is None:
                    raise InputError(f"{name}: local_tax is missing. It's the county tax in box 19. Enter 0 if it's blank.")
                state, local = dollars(money(r.get("tax"), f"{name} tax")), dollars(money(r["local_tax"], f"{name} local_tax"))
                if local and r.get("local_wages") is None:
                    raise InputError(f"{name}: local_wages is missing. It's box 18.")
                county = place(r, local, "locality", name)
                if state or local:
                    rows.append((w["owner"], "W", dollars(money(r.get("wages"))), state, dollars(money(r["local_wages"])) if local else 0, local, county))
                    sources.append(w)
        self.payers(ret, people)                        # checks whose each one is
        for section, code, box in (("interest", "", "amount"), ("dividends", "", "ordinary"), ("retirement_income", "R", "box1"), ("unemployment", "U", "amount")):
            for i, x in enumerate(ret.get(section) or [], 1):
                name = f"{section} #{i}"
                state, local = (dollars(money(x.get(k), f"{name} {k}")) for k in ("indiana_withheld", "indiana_county_withheld"))
                if not state and not local:
                    continue
                who = x.get("owner") or ("taxpayer" if len(people) == 1 else None)
                if who not in people:
                    raise InputError(f"{name}: owner is missing. Indiana wants to know whose withholding it is: taxpayer or spouse.")
                income = dollars(money(x.get(box)))
                county = place(x, local, "indiana_county", name)
                rows.append((who, code, income if state else 0, state, income if local else 0, local, county))
                sources.append(None)
        if len(rows) > data["most_withholding_rows"]:
            raise Unsupported("More than 25 lines of Indiana withholding needs a second Schedule IN-W.")
        return rows, sources

    def pensions(self, ret, F, q, people, data):
        """(military, civil service, railroad) that Indiana leaves out."""
        if not F["5b"]:
            return 0, 0, 0
        military = self.by_person(q, "military_retirement", people, "It's taxable military retirement pay and survivor's benefits on a 1099-R.")
        railroad = self.by_person(q, "railroad_retirement", people, "It's the taxable part of a pension from the Railroad Retirement Board (the green form 1099-R, called RRB-1099-R).")
        annuity = self.people_in(q, "federal_annuity", people, "It's a federal civil service pension (form CSA 1099-R or CSF 1099-R): {\"taxpayer\": {\"taxable\": 21900, \"surviving_spouse\": false}}, or {} if none.")
        civil = whole = 0
        for who, x in annuity.items():
            taxable = self.amount(x, f"federal_annuity.{who}.taxable", "It's box 2a.")
            whole += taxable
            if not flag(x, "surviving_spouse", f"{KEY}.federal_annuity.{who}") and data["year"] - people[who]["_born"].year < data["civil_service"]["age"]:
                continue
            if railroad.get(who):
                raise Unsupported("Someone has both a civil service pension and railroad retirement, and Indiana takes everything the railroad board paid off the civil service deduction. Do that one by hand.")
            benefits = sum((money(s["box5"]) for s in ret["ssa_1099"] if (s.get("owner") or "taxpayer") == who), D(0))
            civil += civil_service(taxable, dollars(benefits), data)
        if sum(military.values()) + sum(railroad.values()) + whole > F["5b"]:
            raise InputError(f"{KEY}: military_retirement, federal_annuity and railroad_retirement add up to more than the pensions taxed on the federal return.")
        return sum(military.values()), civil, sum(railroad.values())

    def service_pay(self, fd, q, people):
        """Active duty pay, and Guard and Reserve pay."""
        active = self.by_person(q, "military_pay", people, "It's active duty pay from the armed forces in box 1 of a W-2.")
        guard = self.by_person(q, "guard_or_reserve_pay", people, "It's pay from the National Guard or a reserve unit in box 1 of a W-2.")
        for who in people:
            if active.get(who, 0) + guard.get(who, 0) > dollars(self.wages(fd, who)):
                raise InputError(f"{KEY}: military_pay and guard_or_reserve_pay for the {who} are more than their wages.")
        return sum(active.values()), sum(guard.values())

    def college_gifts(self, q, data):
        rows = self.entries(q, "college_gifts", "List gifts to Indiana colleges: {\"college\": \"Butler University\", \"code\": \"4900\", \"date\": \"2025-05-01\", \"amount\": 100}.")
        if len(rows) > 5:
            raise Unsupported("Schedule CC-40 has room for five gifts to colleges.")
        out = []
        for i, x in enumerate(rows, 1):
            name = f"{KEY}.college_gifts #{i}"
            if not x.get("college"):
                raise InputError(f"{name}: college is missing.")
            if x.get("code") not in data["college_codes"]:
                raise InputError(f"{name}: {x.get('code')} isn't a code on the back of Schedule CC-40. Only the colleges listed there count.")
            when = day(x.get("date"), f"{name}: date")
            if when.year != data["year"]:
                raise InputError(f"{name}: the date has to be in {data['year']}.")
            out.append((x["college"], x["code"], when, self.amount(x, "college_gifts.amount", "It's what they gave.")))
        return out

    def college_savings(self, q):
        rows = self.entries(q, "college_savings", "List what went into Indiana529 accounts: {\"yours\": true, \"college\": 1200, \"school\": 0}.")
        if len(rows) > 9:
            raise Unsupported("More than nine Indiana529 accounts needs an extra page with Schedule IN-529.")
        why = "It's what they put in for that kind of cost."
        return [(flag(x, "yours", f"{KEY}.college_savings"), self.amount(x, "college_savings.college", why), self.amount(x, "college_savings.school", why)) for x in rows]

    def elderly(self, ret, q, agi, older, status, data):
        count = sum(older.values())
        if not count or agi >= data["elderly"]["under"]:
            return 0
        if ret.get("married_but_lived_apart"):
            raise Unsupported("Indiana's credit for people 65 or older has its own rules for someone who's married and files alone. This skill doesn't do that.")
        if flag(q, "long_prison_stay", KEY):
            if status == "mfj":
                raise Unsupported("One of them was in prison for 180 days or more, which changes Indiana's credit for people 65 or older. This skill doesn't do that.")
            return 0
        return elderly_credit(agi, count, data)

    # ------------------------------------------------ the math

    def compute(self, ret, fd, q, data, notes):
        F, s1, status, people, deps = fd["f1040"], fd["s1"] or {}, fd["status"], fd["people"], fd["deps"]
        agi = F["11a"]
        self.stop_on(q, other_addbacks="Something has to be added back on Indiana's Schedule 1 that this skill doesn't do.",
                     other_deductions="Indiana has a deduction for them on Schedule 2 that this skill doesn't do. Leaving it out would cost them money.",
                     other_credits="They have an Indiana credit that this skill doesn't do. Leaving it out would cost them money.",
                     other_taxes="They owe one of the taxes on lines 2 and 3 of Indiana's Schedule 4, which this skill doesn't do.")
        county, codes = self.counties(q, people, data)
        homes = self.homes(ret, q, people)
        rate = data["counties"][county][1]
        elsewhere, local = self.work_elsewhere(fd, q, people, data)
        in_kentucky = data["states"]["KY"]
        if county == data["perry_county"] and (in_kentucky in codes["county_worked"].values() or any(state == "KY" for state, _ in elsewhere.values())):
            raise Unsupported("Perry County residents who work in Kentucky can have a different county tax (Schedule CT-40, lines 5 and 6). This skill doesn't do that.")
        for employer, code in self.withheld_elsewhere(fd):
            notes.append(f"{employer} withheld {code} tax, but only Indiana taxes that pay. File with {code} to get it back.")
        rows, sources = self.withheld_rows(ret, fd, data)

        # What Indiana adds and leaves out
        bonds = dollars(sum((x for *_, x in self.other_bonds(ret, "It's the part from Indiana, a US territory, or another state's bonds that they've had since before 2012.")), D(0)))
        rents, paid_rent = self.rent(q)
        houses, paid_tax, lake_tax = self.property_tax(q, data)
        military, civil, railroad = self.pensions(ret, F, q, people, data)
        active, guard = self.service_pay(fd, q, people)
        school = []
        if deps:
            school = self.entries(q, "private_school_children", "List the first names of dependent children who went to an Indiana private school or homeschool, from kindergarten to grade 12, and cost them something for it.")
            for name in school:
                if [d["first"] for d in deps].count(name) != 1 or school.count(name) != 1:
                    raise InputError(f"{KEY}.private_school_children: {name} isn't the first name of one dependent.")
        more = [x for x in (("601", "CIVIL SERVICE ANNUITY", civil), ("621", "NATIONAL GUARD AND RESERVE", guard), ("632", "MILITARY RETIREMENT", military)) if x[2]]
        two = {"1": min(paid_rent, data["rent_limit"]), "2": 0, "3": s1.get("1", 0), "4": self.government_interest(fd, q), "5": F["6b"], "6": railroad, "7": active, "8": data["private_school"] * len(school),
               "10": untaxed_unemployment(s1.get("7", 0), agi, status, data)}
        two.update({f"11{k}": x[2] for k, x in zip("abc", more)})

        # Exemptions
        older = {who: p["_born"] < date.fromisoformat(data["born_before_for_65"]) for who, p in people.items()}
        kids = self.children(deps, people, data)
        three = {"1": data["exemption"] * len(people), "2": data["exemption"] * len(deps), "box6": sum(child + new for child, new, _ in kids),
                 "boxes4": sum(older.values()) + sum(p["blind"] for p in people.values()), "boxes5": sum(older.values()) if agi < data["older_exemption_under"] else 0, "adopted": sum(bool(a) for *_, a in kids)}
        three.update({"3": data["child_exemption"] * three["box6"], "4": data["exemption"] * three["boxes4"], "5": data["older_exemption"] * three["boxes5"], "6": data["adopted_exemption"] * three["adopted"]})
        three["7"] = sum(three[k] for k in "123456")

        # Credits
        gifts, savings = self.college_gifts(q, data), self.college_savings(q)
        g = data["college_gifts"]
        college = min(percent(sum(x for *_, x in gifts), g["percent"]), by_status(g["most"], status))
        plan = min(percent(sum(a + b for _, a, b in savings), data["savings_plan"]["percent"]), data["savings_plan"]["most"])
        teachers = sum(self.by_person(q, "educator_supplies", people, "It's what someone who works in an Indiana public school, from kindergarten to grade 12, spent on classroom supplies and wasn't paid back for.", data["educator_most"]).values())
        five = {"1": sum(r[3] for r in rows), "2": sum(r[5] for r in rows), "4": self.estimated(ret) + self.extension(q) + self.last_years_credit(q), "5": self.elderly(ret, q, agi, older, status, data),
                "6": percent(F["27a"], data["eic_percent"]) if agi < data["eic_income_under"] else 0}
        if q.get("use_tax") == "table":
            raise InputError(f"{KEY}.use_tax: Indiana doesn't have a table for estimating it. Enter 7% of what they bought without paying sales tax.")
        use_tax = self.use_tax(q, agi, None)
        extension = q.get("extension")
        if extension not in ("none", "federal", "indiana", "both"):
            raise InputError(f"{KEY}.extension is missing. Did they ask for more time to file? Answer \"none\", \"federal\", \"indiana\" or \"both\".")

        def figure(home, lake):
            """The rest of the return, with the homeowner's deduction or the Lake County credit."""
            S = {"1": {"3": bonds, "7": bonds}, "2": dict(two, **{"2": home}), "3": three, "4": {"1": use_tax, "4": use_tax}, "5": dict(five, **{"7": lake})}
            S["2"]["12"] = sum(S["2"].values())
            L = {"1": agi, "2": bonds, "4": S["2"]["12"], "6": three["7"], "10": use_tax}
            L["3"] = L["1"] + L["2"]
            L["5"] = L["3"] - L["4"]
            L["7"] = L["5"] - L["6"]
            L["8"] = percent(max(0, L["7"]), data["rate"])
            L["9"] = dollars(max(0, L["7"]) * D(rate))
            L["11"] = L["15"] = L["8"] + L["9"] + L["10"]
            S["5"]["13"] = L["12"] = sum(S["5"].values())
            S["6"] = {"1": min(local["tax"], dollars(local["income"] * D(rate)), L["9"]) if local else 0}
            S["6"]["4"], saved, taught = within([college, plan, teachers], L["8"])
            credits = [x for x in (("837", "INDIANA529 SAVINGS PLAN", saved), ("861", "PUBLIC SCHOOL EDUCATOR", taught)) if x[2]]
            S["6"].update({f"6{k}": x[2] for k, x in zip("ab", credits)})
            S["6"]["8"] = L["13"] = sum(S["6"].values())
            L["14"] = L["12"] + L["13"]
            L["16"] = L["18"] = L["21"] = max(0, L["14"] - L["15"])
            L["23"] = L["26"] = max(0, L["15"] - L["14"])
            return L, S, {"2": more, "6": credits}
        home = min(paid_tax, data["home_tax_limit"])
        L, S, listed = figure(home, 0)
        if lake_tax:
            x = figure(0, lake_county(figure(0, 0)[0]["7"], lake_tax, data))
            if x[0]["14"] - x[0]["15"] > L["14"] - L["15"]:
                L, S, listed = x
                notes.append("Indiana gives homeowners in Lake County a choice of a credit or the property tax deduction. The credit saves more, so the return uses it.")

        if L["15"] - L["14"] >= data["underpayment_note_from"]:
            notes.append("Indiana may add a penalty for paying too little during the year. Line 20 is left blank, and the state will work it out and send a bill if one applies. Schedule IT-2210 shows the exceptions.")
        if agi < 0:
            notes.append("Income is below zero, so there may be an Indiana loss to use in later years. That takes Schedule IT-40NOL, which this skill doesn't do.")
        if fd["s1a"]:
            notes.append("Indiana doesn't have the federal deductions for tips, overtime, car loan interest or people 65 and older on 2025 returns, so they only lower the federal tax.")

        cover = [("Indiana adjusted gross income (line 7)", L["7"]), ("State tax (line 8)", L["8"]), (f"{data['counties'][county][0]} County tax (line 9)", L["9"]), ("Total tax (line 11)", L["11"])]
        cover += [(n, x) for n, x in (("State tax withheld", S["5"]["1"]), ("County tax withheld", S["5"]["2"]), ("Estimated payments", S["5"]["4"]), ("Earned income credit", S["5"]["6"]),
                                      ("Other refundable credits", S["5"]["5"] + S["5"]["7"]), ("Other credits (line 13)", L["13"])) if x]
        C = {"1A": L["7"], "2A": rate, "3A": L["9"], "4": L["9"], "7": L["9"]}
        sheets = line_sheets(LABELS, {MAIN: L, COUNTY: C, **{f"Schedule {k}": x for k, x in S.items()}}, {MAIN: ("7", "11")})
        return {"refund": L["21"], "owed": L["26"], "cover": cover, "sheets": sheets, "L": L, "S": S, "C": C, "codes": listed, "rows": rows, "sources": sources, "counties": codes, "homes": homes, "rents": rents,
                "houses": houses, "paid": (paid_rent, paid_tax), "kids": kids, "older": older, "elsewhere": elsewhere, "gifts": gifts, "savings": savings, "extension": extension, "local": local, "school": school}

    # ------------------------------------------------ the forms

    def forms(self, ret, fd, st, private, folder):
        L, S, people, deps, year = st["L"], st["S"], fd["people"], fd["deps"], ret["tax_year"]
        head = {"name": names(people), **split(private.get("taxpayer_ssn") or "")}
        out = []

        def add(name, form, values):
            out.append((name, self.fill(folder, st, form, values)))

        a = ret["address"]
        v = {**lines(L), "street": street(a), "city": plain(a["city"]), "state": a["state"], "zip": str(a["zip"]).replace("-", "")}
        for who, tag in (("taxpayer", ""), ("spouse", "sp_")):
            if who in people:
                p = people[who]
                v.update({f"{tag}first": plain(p["first"]), f"{tag}middle": plain(p.get("middle_initial"))[:1], f"{tag}last": plain(p["last"]), f"{tag}suffix": suffix(p),
                          f"lived_{who}": st["counties"]["county_lived"][who], f"worked_{who}": st["counties"]["county_worked"][who], **split(private.get(f"{who}_ssn") or "", f"{tag}ssn")})
        if L["21"]:
            v.update({k: x for k, x in self.bank_values(private).items() if k != "deposit"})
        add(MAIN, "it-40", v)

        if S["1"]["7"]:
            add("Schedule 1", "schedule-1", {**head, **lines(S["1"])})
        if S["2"]["12"]:
            v = {**head, **lines(S["2"])}
            if S["2"]["1"]:
                x = st["rents"][0]
                v.update({"rent_address": plain(x.get("address")), "landlord": plain(x["landlord"]), "rent_months": str(x["months"]), "rent_paid": st["paid"][0]})
            if S["2"]["2"]:
                x = st["houses"][0]
                v.update({"home_address": plain(x.get("address")), "home_months": str(x["months"]), "home_paid": st["paid"][1]})
            for i, (code, name, _) in enumerate(st["codes"]["2"], 1):
                v.update({f"name_{i}": name, f"code_{i}": code})
            add("Schedule 2", "schedule-2", v)
        v = {**head, **lines({k: S["3"][k] for k in "1234567"}), **{k: str(S["3"][k]) for k in ("box6", "boxes4", "boxes5", "adopted") if S["3"][k]}, "box5": str(len(deps)) if deps else ""}
        for who, p in people.items():
            v.update({f"older_{who}": st["older"][who], f"blind_{who}": p["blind"], f"more_{who}": st["older"][who] and bool(S["3"]["boxes5"])})
        if S["3"]["boxes5"]:
            v["line1"] = L["1"]
        add("Schedule 3", "schedule-3", v)

        numbers = private.get("dependent_ssns") or []

        def person(i, at):
            d = deps[at]
            return {f"{i}_first": plain(d["first"]), f"{i}_last": plain(d["last"]), **{f"{i}_{k}": x for k, x in split(numbers[at] if at < len(numbers) else "").items()},
                    f"{i}_dob_a": f"{d['_born']:%m}", f"{i}_dob_b": f"{d['_born']:%d}", f"{i}_dob_c": f"{d['_born']:%Y}"}
        if deps:
            v = {**head, "count": str(len(deps)), "boxes": str(S["3"]["box6"] or "")}
            for i, (child, new, _) in enumerate(st["kids"], 1):
                v.update({**person(i, i - 1), f"{i}_child": child, f"{i}_new": new})
            add("Schedule IN-DEP", "in-dep", v)
        adopted = [(at, who) for at, (*_, who) in enumerate(st["kids"]) if who]
        if adopted:
            v = {**head, "count": str(len(adopted))}
            for i, (at, parents) in enumerate(adopted, 1):
                v.update({**person(i, at), **{f"{i}_{who}": True for who in parents}})
            add("Schedule IN-DEP-A", "in-dep-a", v)
        if S["4"]["4"]:
            add("Schedule 4", "schedule-4", {**head, **lines(S["4"])})
        if S["5"]["13"]:
            add("Schedule 5", "schedule-5", {**head, **lines(S["5"])})
        if S["6"]["8"]:
            v = {**head, **lines(S["6"])}
            for i, (code, name, _) in enumerate(st["codes"]["6"], 1):
                v.update({f"name_{i}": name, f"code_{i}": code})
            add("Schedule 6", "schedule-6", v)

        x = self.person_values(ret, fd, private)
        v = {**head, "filing": True, "federal": st["extension"] in ("federal", "both"), "indiana": st["extension"] in ("indiana", "both"), "email": x.get("email"),
             "phone": f"{x['phone_area']}-{x['phone']}" if x.get("phone") else ""}
        for who, (state, pay) in st["elsewhere"].items():
            v.update({f"state_{who}": st["data"]["states"][state], f"pay_{who}": pay})
        add("Schedule 7", "schedule-7", v)
        v = {**head, **lines({k: x for k, x in st["C"].items() if k != "2A"}), "2A": st["C"]["2A"].lstrip(".")}
        for who, tag in (("taxpayer", ""), ("spouse", "sp_")):
            if who in people:
                a = st["homes"][who]
                v.update({f"{tag}street": street(a), f"{tag}city": plain(a["city"]), f"{tag}state": a["state"], f"{tag}zip": str(a["zip"]).replace("-", "")})
        add(COUNTY, "ct-40", v)

        if S["5"]["6"]:
            v = {**head, "1": fd["f1040"]["27a"], "2": fd["earned"], "3": S["5"]["6"]}
            for i, c in enumerate(fd["eic"]["children"][:3], 1):
                who, age, where = eic_letters(c, year)
                v.update({f"{i}_first": plain(c["first"]), f"{i}_last": plain(c["last"]), f"{i}_who": who, f"{i}_age": age, f"{i}_where": where,
                          **{f"{i}_{k}": x for k, x in split(child_ssn(c, ret, fd, private)).items()}})
            add("Schedule IN-EIC", "in-eic", v)
        saved = next((x for code, _, x in st["codes"]["6"] if code == "837"), 0)
        if saved:
            rules = st["data"]["savings_plan"]
            v = {"10": sum(x for _, x, _ in st["savings"]), "11": sum(x for *_, x in st["savings"])}
            v["12"] = v["10"] + v["11"]
            v["13"] = percent(v["12"], rules["percent"])
            v["14"], v["15"] = min(v["13"], rules["most"]), L["8"]
            v["16"] = min(v["14"], v["15"])
            v = {**head, **lines(v)}
            for i, (yours, college, school) in enumerate(st["savings"], 1):
                v.update({f"{i}_not_yours": not yours, f"{i}_college": college or "", f"{i}_school": school or ""})
            add("Schedule IN-529", "in-529", v)
        if S["6"]["4"]:
            rules, col = st["data"]["college_gifts"], "B" if fd["status"] == "mfj" else "A"
            given = sum(x for *_, x in st["gifts"])
            half = percent(given, rules["percent"])
            v = {**head, "individual": True, f"1{col}": given, f"2{col}": half, f"4{col}": min(half, by_status(rules["most"], fd["status"])), f"5{col}": L["8"], f"6{col}": S["6"]["4"]}
            for i, (college, code, when, x) in enumerate(st["gifts"], 1):
                v.update({f"{i}_college": plain(college), f"{i}_code": code, f"{i}_date": f"{when:%m/%d/%Y}", f"{i}_amount": x})
            add("Schedule CC-40", "cc-40", v)
        if st["rows"]:
            v = {**head, "26": S["5"]["1"] or "", "27": S["5"]["2"] or ""}
            for i, ((who, code, income, tax, local_income, local_tax, place), w) in enumerate(zip(st["rows"], st["sources"]), 1):
                v.update({f"{i}_ssn": private.get(f"{who}_ssn") or "", f"{i}_form": code, f"{i}_id": self.employer_id(fd, private, w) if w else "", f"{i}_income": income or "", f"{i}_tax": tax or "",
                          f"{i}_local_income": local_income or "", f"{i}_local_tax": local_tax or "", f"{i}_place": place})
            add(WITHHOLDING, "in-w", v)
        return out

    def filing(self, ret, fd, st, private):
        L, S, data = st["L"], st["S"], st["data"]
        write, attach = [], []
        if st["rows"]:
            if any(not w or not self.employer_id(fd, private, w) for w in st["sources"]):
                write.append("Write in each employer's or payer's tax number on Schedule IN-W, column C. It's box b on a W-2.")
            attach.append("Add every W-2 and 1099 that shows Indiana state or county tax withheld.")
        if (fd["s1"] or {}).get("7"):
            attach.append("Add the 1099-G for unemployment.")
        if S["2"]["7"]:
            attach.append("Add the military W-2.")
        if any(code == "632" for code, *_ in st["codes"]["2"]):
            attach.append("Add the military retirement or survivor's benefit statement.")
        if S["6"]["1"]:
            attach.append("Add a copy of the W-2 that shows the local tax paid outside Indiana, or that place's tax return.")
        if any(code == "837" for code, *_ in st["codes"]["6"]):
            write.append("Write in each Indiana529 account number on Schedule IN-529, column B.")
        for rows, line, words in ((st["rents"], "1", "rent"), (st["houses"], "2", "property tax")):
            if len(rows) > 1 and S["2"][line]:
                more = "; ".join(", ".join(str(x) for x in (r.get("address") or in_full(ret["address"]), r.get("landlord"), f"{r['months']} months", f"${dollars(money(r['paid'])):,}") if x) for r in rows[1:])
                attach.append(f"Add a sheet with your name and Social Security number that lists the other {words} on Schedule 2, line {line}: {more}. The amount on the form is for all of them.")
        return {"sign": "Form IT-40, page 2, after you read the authorization on Schedule 7", "write": write, "attach": attach,
                "ssn_where": "They go at the top of Form IT-40 and every schedule, beside each child on Schedules IN-DEP, IN-DEP-A and IN-EIC, and in column A of Schedule IN-W. Your packet only has the ones you need.",
                "bank_where": "on Form IT-40 page 2, line 22" if L["21"] else "",
                "stack": "They're in the order of the sequence numbers in their top right corners. Don't staple or paper clip anything.",
                "pay": "The easiest way is intime.dor.in.gov, where paying from a bank account is free. To pay by check, make it out to \"Indiana Department of Revenue\" and put it in the envelope without staples.",
                "address": data["mail"]["with_payment" if L["26"] else "no_payment"],
                "online": "Indiana also has free e-filing for many people, through INfreefile at in.gov/dor." + (" A refund on paper can take 12 weeks." if L["21"] else "")}
