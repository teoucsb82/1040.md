"""Illinois, full-year residents: Form IL-1040 with Schedules IL-E/EITC, IL-WIT, ICR and M."""
from datetime import date
from decimal import Decimal as D

from common import InputError, Unsupported, by_status, dollars, flag, money
from names import child_ssn, couple, given, ssn, surname
from pdfkit import lines
from states.base import FEDERAL_COPY, State

KEY = "illinois"
KINDS = {"INT": "I", "DIV": "D", "R": "R", "G": "G"}
SCHOOLS = {"public": "P", "nonpublic": "N", "home": "H"}


LABELS = {"1": "Federal adjusted gross income", "2": "Tax-exempt interest", "4": "Total income", "5": "Social Security and retirement income", "6": "Illinois refund in federal income",
          "7": "Other subtractions (Schedule M)", "8": "Total subtractions", "9": "Base income", "10a": "Exemptions for you and your spouse", "10b": "Exemptions for 65 or older",
          "10c": "Exemptions for blindness", "10d": "Exemptions for dependents", "10": "Exemption allowance", "11": "Net income", "12": "Tax", "14": "Income tax",
          "16": "Property tax and K-12 credits (Schedule ICR)", "18": "Nonrefundable credits", "19": "Tax after credits", "21": "Use tax", "23": "Total tax", "24": "Total tax",
          "25": "Illinois tax withheld", "26": "Estimated payments", "29": "Earned income credit", "30": "Child tax credit", "31": "Total payments", "32": "Overpaid", "33": "Underpaid",
          "37": "Overpayment", "38": "Refund", "41": "Amount you owe"}


def credits(state, q, tax, rich, data, notes):
    """Schedule ICR: 5% of property tax on the main home, and 25% of school costs."""
    home, students = q.get("property_tax"), q.get("school_costs")
    if not isinstance(home, dict):
        raise InputError(f"{KEY}.property_tax is missing. If they owned and lived in an Illinois home last year and paid its property tax this year, use "
                         "{\"paid\": 4000, \"business_part\": 0, \"places\": [{\"county\": \"Cook\"}]}. Use {} if not.")
    if not isinstance(students, list):
        raise InputError(f"{KEY}.school_costs is missing. Ask about tuition, book and lab fees at Illinois schools, kindergarten to 12th grade, paid for their children. Use [] if none.")
    if not home and not students:
        return None
    if rich:
        notes.append("Income is over the limit for Illinois's property tax and school credits.")
        return None
    I = {"1": tax, "2": 0, "3": tax, "places": [], "students": []}
    if home:
        I["4a"], I["4e"] = state.amount(home, "property_tax.paid", "It's the property tax paid this year."), state.amount(home, "property_tax.business_part", "It's the part deducted for a home office or rental.")
        if I["4e"] > I["4a"]:
            raise InputError(f"{KEY}.property_tax: business_part is more than the tax paid.")
        I["places"] = home.get("places") or []
        if not 1 <= len(I["places"]) <= 3 or not all(p.get("county") for p in I["places"]):
            raise InputError(f"{KEY}.property_tax.places needs a county for the home, and for up to two lots next to it.")
        I["4f"] = I["4a"] - I["4e"]
        I["4g"] = dollars(D(I["4f"]) * data["property_tax_percent"] / 100)
    I["5"] = min(I["3"], I.get("4g", 0))
    I["6"] = I["3"] - I["5"]
    if len(students) > 10:
        raise Unsupported("More than ten students needs an extra page with Schedule ICR.")
    for i, x in enumerate(students, 1):
        for k in ("name", "grade", "school", "city"):
            if not x.get(k):
                raise InputError(f"{KEY}.school_costs #{i}: {k} is missing.")
        if x.get("kind") not in SCHOOLS:
            raise InputError(f"{KEY}.school_costs #{i}: kind must be public, nonpublic or home.")
        I["students"].append(dict(x, cost=state.amount(x, f"school_costs #{i}.amount", "It's tuition, book and lab fees.")))
    if students:
        s = data["school"]
        I["15"] = I["7a"] = sum(x["cost"] for x in I["students"])
        I["7c"] = max(0, I["7a"] - s["first"])
        I["7d"] = min(s["most"], dollars(D(I["7c"]) * s["percent"] / 100))
    I["8"] = min(I["6"], I.get("7d", 0))
    I["9"] = I["12"] = I["6"] - I["8"]
    I["13"] = I["5"] + I["8"]
    return I if I["13"] else None


def earned_income(ret, fd, data, notes):
    """Steps 3 to 5 of Schedule IL-E/EITC. Illinois also pays people the federal credit leaves out for their age."""
    import engine
    F, status, people = fd["f1040"], fd["status"], fd["people"]
    K = {"9": 0, "12": 0, "children": fd["eic"]["children"], "work": None}
    credit = F["27a"]
    if not credit:
        x, fed = data["eitc_expanded"], fd["data"]
        limit = by_status(x["earned_limit"], status)
        oldest = max(p["_born"] for p in people.values()) if len(people) == 1 else min(p["_born"] for p in people.values())
        if (fd["earned"] <= 0 or fd["earned"] >= limit or F["11a"] >= limit or fd["claimed"] or ret.get("married_but_lived_apart") or not ret["main_home_in_us_over_half_year"]
                or fd["investment"] + F["2a"] > fed["eitc"]["investment_income_limit"] or oldest > date.fromisoformat(x["youngest_born_by"])):
            return K
        if status != "mfj" and ret["eitc"]["qualifying_child_of_another"] or engine.eic_children(ret, fd["deps"], people, data["year"]):
            return K
        ses = list(fd["se"].values())
        W = {"1": F["1z"], "3": F["1z"], "5": F["1z"]}
        if ses:
            W["6"] = W["8"] = sum(s["3"] for s in ses)
            W["9"] = sum(s["13"] for s in ses)
            W["10"] = W["14"] = W["8"] - W["9"]
        elif fd["sc"]:
            W["12"] = W["14"] = sum(c["31"] for c in fd["sc"])
        W["15"] = W["17"] = W["5"] + W.get("14", 0)
        if W["15"] != fd["earned"]:
            raise Unsupported("The Illinois earned income credit worksheet doesn't match this return's earned income. Do it by hand with Schedule IL-E/EITC.")
        W["18"], W["19"] = engine.eic_table(W["15"], 0, status, fed), F["11a"]
        credit = W["18"]
        W["same"] = W["15"] == W["19"]
        if not W["same"]:
            W["low"] = W["19"] < by_status(fed["eitc"]["phaseout_starts"], status)[0]
            if not W["low"]:
                W["22"] = engine.eic_table(W["19"], 0, status, fed)
                credit = min(credit, W["22"])
        if not credit:
            return K
        W["23"] = credit
        K["work"] = W
        notes.append("Illinois pays its earned income credit at ages the federal credit leaves out, so it's on the state return only.")
    K["6"] = credit
    K["7"] = K["9"] = dollars(D(credit) * data["eitc_percent"] / 100)
    c = data["child_credit"]
    if any(d["_born"] > date.fromisoformat(c["born_after"]) and d["qualifying_child"] for d in fd["deps"]):
        K["12"] = dollars(D(K["9"]) * c["percent_of_eitc"] / 100)
    return K


# ---------------------------------------------------------------- forms

IL1040 = {
    "first": "step1-A-firstnamemi", "last": "step1-A-lastname", "dob": "Step1-A-dob", "ssn": "step1-A-ssn", "sp_first": "step1-A-spousefirstnamemi", "sp_last": "step1-A-spouselastname",
    "sp_dob": "step1-A-spousedob", "sp_ssn": "step1-A-spousessn", "street": "step1-A-mailingaddress", "apt": "step1-A-aptno", "city": "step1-A-city", "state": "step1-A-state", "zip": "step1-A-zip",
    "county": "step1-A-county", "email": "step1-A-email", "single": "filing_status/single", "mfj": "filing_status/married filing jointly", "qss": "filing_status/widowed",
    "hoh": "filing_status/head of household", "claimed_you": "dependent_you/you", "claimed_spouse": "dependent_status/spouse",
    "1": "Federally adjusted income", "2": "Federally tax-exempt interest", "4": "Total income", "5": "step3-5", "6": "step3-6", "7": "step3-7", "8": "Total of your subtractions", "9": "Illinois base income",
    "10a": "Exemption amount", "10b": "65 or older exemption amount", "10c": "Legally blind exemption amount", "10d": "Claiming dependents", "10": "Exemption allowance",
    "65_taxpayer": "over_65_you/you", "65_spouse": "over_65_spouse/spouse", "blind_taxpayer": "blind_you/you", "blind_spouse": "blind/spouse",
    "11": "Illinois net income from Schedule NR", "12": "Multiply residency rate", "14": "Income tax", "16": "Schedule ICR", "18": "Total of your credits", "19": "Tax after nonrefundable credits", "21": "Use tax",
    "23": "Total Tax", "24": "Total tax from Page 1", "25": "Illinois Income Tax withheld", "26": "Estimated payments", "29": "Earned Income Tax Credit from Schedule IL-E/EIC", "30": "IL-EITC",
    "31": "Total payments and refundable credit", "32": "If Line 31 is greater", "33": "If Line 24 is greater", "37": "Overpayment amount", "38": "Refunded to you", "41": "Amount you owe",
    "deposit": "refund/direct deposit", "check": "refund/paper check", "routing": "Routing number", "account": "Account number", "checking": "account_type/checking", "savings": "account_type/savings",
    "phone_area": "DaytimeAreaCode_1", "phone": "phone_number_1",
}
EITC = {"name": "Your name as shown on your Form IL1040", "ssn_a": "Your SSN3", "ssn_b": "Your SSN2", "ssn_c": "Your SSN4", "n": "X 2850", "1": "Mutiplied total number of dependents",
        "wages": "Wages - Salaries - Tips", "business": "Business income/loss", "no_statutory": "Statutory employee box marked/No", "5b": "Didn't qualify for federal EITC - Reason 2/Yes",
        "6": "Federal Earned Income Credit amount", "7": "Multiply L6", "8a": "Residents / Non-Residents rate - 1", "8b": "Residents / Non-Residents rate - 2", "9": "Multiply L7 - L8",
        "10": "One child is your dependent/Yes", "11": "Illinois Income Tax Credit", "12": "Mulitiply L11",
        "w1": "Federal Form 1040/1040-SR", "w3": "Subtract Line 2 from Line 1", "w5": "Add Lines 3 and 4", "w6": "Federal Schedule SE, Part I, Line 3", "w8": "Add Lines 6 and 7", "w9": "Federal Schedule SE, Part I, Line 13",
        "w10": "Subtract Line 9 from Line 8", "w12": "Net farm profit/loss - Schedule C", "w14": "Add Lines 10, 11, 12, and 13", "w15": "Add Lines 5 and 14",
        "w16": "p3/Yes_2", "w17": "Enter your total earned income from Part 4, Line 15",
        "w18": "Look up the amount on Line 17 in the 2025 federal Form 1040 Instructions for Line 27, EIC Table", "w19": "Enter the amount from federal Form 1040 or 1040-SR, Line 11a (AGI)",
        "same": "Are the amounts on Lines 17 and 19 the same?/yes", "different": "Are the amounts on Lines 17 and 19 the same?/no", "low": "qualifying_children/Yes", "high": "qualifying_children/no",
        "w22": " If Line 21 is", "w23": " Enter this amount on Page 2, Step 4, Line"}
_ID = "Social Security number or Individual Taxpayer Identification numberRow"
for _i in range(1, 5):
    EITC.update({f"d{_i}_first": f"Dependents first nameRow{_i}", f"d{_i}_last": f"Dependents last nameRow{_i}", f"d{_i}_ssn": f"{_ID}{_i}", f"d{_i}_rel": f"Dependents relationship to youRow{_i}",
                 f"d{_i}_dob": f"Dependents date of birth mmddyyyyRow{_i}", f"d{_i}_student": f"full_time_{_i}/Yes", f"d{_i}_disabled": f"disability_{_i}/Yes",
                 f"d{_i}_months": "Number of months living with you" + (f"_{_i}" if _i > 1 else ""), f"d{_i}_eitc": f"earned_c_{_i}/Yes"})
for _i in range(1, 4):
    EITC.update({f"c{_i}_first": f"Childs first nameRow{_i}", f"c{_i}_last": f"Childs last nameRow{_i}", f"c{_i}_ssn": f"{_ID}{_i}_2", f"c{_i}_rel": f"Childs relationship to youRow{_i}",
                 f"c{_i}_dob": f"Childs date of birth mmddyyyyRow{_i}", f"c{_i}_student": f"full_time_{_i + 11}/Yes", f"c{_i}_disabled": f"disability_{_i + 10}/Yes", f"c{_i}_months": f"Number of months living with you_{_i + 10}"})
WIT = {"name": "Your name", "ssn_a": "Your SSN-3", "ssn_b": "Your SSN-2", "ssn_c": "Your SSN-4", "sp_name": "Spouse's name", "sp_ssn_a": "Spouse's SSN-3", "sp_ssn_b": "Spouse's SSN-2", "sp_ssn_c": "Spouse's SSN-4", "11": "Total amount"}
for _i in range(1, 11):
    WIT.update({f"{_i}_{k}": f"{n} - {_i}" for k, n in (("kind", "Form type"), ("id", "EIN"), ("fed", "Federal wages"), ("il", "Illinois wages"), ("tax", "Illinois withheld"))})
ICR = {"name": "Your name", "ssn_a": "Your SSN3", "ssn_b": "Your SSN2", "ssn_c": "Your SSN4", "1": "Tax amount", "2": "Credit amount", "3": "Subtract L2 - L1", "4a": "Illinois Property Tax amt", "4e": "Deductible",
       "4f": "Subtract L4e - L4a", "4g": "Multiply L4f", "5": "Compare L3 - L4g", "6": "Subtract L5 - L3", "7a": "K-12 education", "7c": "Subtract L7b - L7a", "7d": "Multiply L7c", "8": "Compare L6 - L7d",
       "9": "Subtract Line 8 from Line 6", "12": "Subtract Line 11 from Line 9", "13": "Add Lines 5, 8, and 11", "15": "Tuition total"}
for _i in range(1, 11):
    _k = "School Type" if _i == 1 else "School type"
    ICR.update({f"s{_i}_name": f"Student's name - {_i}", f"s{_i}_grade": f"Grade - {_i}", f"s{_i}_school": f"School name - {_i}", f"s{_i}_city": f"School city - {_i}", f"s{_i}_cost": f"Total tuition - {_i}",
                f"s{_i}_a": f"SSN3 - {_i}", f"s{_i}_b": f"SSN2 - {_i}", f"s{_i}_c": f"SSN4 - {_i}",
                f"s{_i}_public": f"{_k} - {_i}/Public School", f"s{_i}_nonpublic": f"{_k} - {_i}/Non-public school", f"s{_i}_home": f"{_k} - {_i}/Home school"})
    if _i < 4:
        ICR.update({f"p{_i}_county": f"County - {_i}", f"p{_i}_number": f"Property number - {_i}"})
SCHEDULE_M = {"name": "Your name as shown on Form IL1040", "ssn_a": "Your SSN-3", "ssn_b": "Your SSN-2", "ssn_c": "Your SSN-4", "13a": "Total - Add Column B, Lines 1-10 and enter here",
              "13": "Enter the lesser amount from Page 1, Line 13a or $10,000 ($20,000 if married filing a joint return", "21": " Attach military W-2",
              "22": " agency interest from federal Form 1040 or 1040-SR",
              "25": "Recovery of items previously deducted on federal Form 1040 or 1040-SR, Schedule A (including refunds of", "32": "Add Lines 13 through 31 and enter the amount here",
              "33": "Enter the amount from Page 2, Line 32", "43": "Add Lines 33 through 41"}
for _i in range(1, 11):
    SCHEDULE_M.update({f"a{_i}": f"Column B  Contribution Amount{_i}", f"g{_i}": f"gift_{_i}/Yes"})
VOUCHER = {"ssn_a": "PrimarySSN1", "ssn_b": "PrimarySSN2", "ssn_c": "PrimarySSN3", "sp_ssn_a": "SpouseSSN1", "sp_ssn_b": "SpouseSSN2", "sp_ssn_c": "SpouseSSN3", "first": "FirstName", "sp_first": "SpouseFirstName", "last": "LastName",
           "street": "Address", "city": "City", "state": "State", "zip": "ZIP", "dollars": "PaymentAmount", "cents": "PaymentAmountCents"}


def split(number, name="ssn"):
    """Illinois gives each part of a Social Security number its own box."""
    return {f"{name}_a": number[:3], f"{name}_b": number[3:5], f"{name}_c": number[5:]} if number else {}


def us(d):
    return d.strftime("%m/%d/%Y")


def eitc_values(ret, fd, st, private, head):
    K, F, deps, v = st["kids"], fd["f1040"], fd["deps"], dict(head)
    numbers = private.get("dependent_ssns") or []

    def row(tag, c, number):
        v.update({f"{tag}_first": c["first"], f"{tag}_last": c["last"], f"{tag}_rel": c["relationship"], f"{tag}_dob": us(c["_born"]), f"{tag}_ssn": ssn(number),
                  f"{tag}_student": c.get("full_time_student"), f"{tag}_disabled": c.get("disabled"), f"{tag}_months": str(c["months_lived_with_you"])})
    for i, d in enumerate(deps, 1):
        row(f"d{i}", d, numbers[i - 1] if i <= len(numbers) else "")
        v[f"d{i}_eitc"] = any(c is d for c in K["children"])
    if st["L"]["10d"]:
        v.update({"n": str(len(deps)), "1": st["L"]["10d"]})
    if not K["9"]:
        return v
    for i, c in enumerate((c for c in K["children"] if not any(c is d for d in deps)), 1):
        row(f"c{i}", c, child_ssn(c, ret, fd, private))
    v.update({"wages": F["1z"], "business": (fd["s1"] or {}).get("3") or None, "no_statutory": True, "6": K["6"], "7": K["7"], "8a": "1", "8b": "0", "9": K["9"]})
    if K["12"]:
        v.update({"10": True, "11": K["9"], "12": K["12"]})
    if K["work"]:
        W = K["work"]
        v.update({"5b": True, "w16": True, "same": W["same"], "different": not W["same"], "low": W.get("low") is True, "high": W.get("low") is False})
        v.update({f"w{k}": W[k] for k in W if k.isdigit()})
    return v


class Illinois(State):
    CODE, NAME, KEY, AGENCY = "IL", "Illinois", KEY, "Illinois Department of Revenue"
    SAME_TAX = ("IA", "KY", "MI", "WI")
    MAPS = {"il-1040": IL1040, "schedule-il-wit": WIT, "schedule-m": SCHEDULE_M, "schedule-icr": ICR, "schedule-il-e-eitc": EITC, "il-1040-v": VOUCHER}

    def compute(self, ret, fd, q, data, notes):
        F, s1, status, people, deps = fd["f1040"], fd["s1"] or {}, fd["status"], fd["people"], fd["deps"]
        agi, year = F["11a"], data["year"]
        if flag(q, "other_additions", KEY):
            raise Unsupported("Illinois adds back some income, such as a withdrawal from another state's college savings plan (Schedule M, lines 1 to 11). This skill doesn't do that yet.")
        if flag(q, "other_credits", KEY):
            raise Unsupported("Illinois credits other than property tax, school costs, earned income and children aren't supported.")

        # Withholding, one row for each W-2 or 1099
        rows = {who: [] for who in people}
        for w, wages, tax in self.w2s(fd):
            if any(r.get("state") in self.SAME_TAX and money(r.get("tax")) for r in w.get("state") or []):
                notes.append(f"{w['employer']} withheld another state's tax, but only Illinois taxes that pay. File with the other state to get it back.")
            if tax:
                rows[w["owner"]].append(("W", dollars(money(w["box1"])), dollars(wages), dollars(tax), w))
        for kind, who, payer, income, held in self.payers(ret, people):
            rows[who].append((KINDS[kind], income, income, dollars(held), None))
        if any(len(x) > 5 for x in rows.values()):
            raise Unsupported("More than five forms with Illinois withholding for one person needs a second Schedule IL-WIT.")

        # Income and what Illinois doesn't tax
        retirement = F["4b"] + F["5b"]
        if retirement and not flag(q, "retirement_plans_qualify", KEY):
            raise Unsupported("Illinois only leaves out retirement income from qualified plans, IRAs and government plans. Work out the rest with Publication 120.")
        refund = s1.get("1", 0)
        own_refund = self.amount(q, "illinois_refund_in_income", "Part of the taxable state refund on the federal return came from Illinois, or all of it.") if refund else 0
        if own_refund > refund:
            raise InputError(f"{KEY}.illinois_refund_in_income can't be more than the ${refund:,} on Schedule 1, line 1.")
        M = {"21": self.amount(q, "military_pay", "Illinois doesn't tax military pay that's in W-2 box 1.")}
        if M["21"] > F["1a"]:
            raise InputError(f"{KEY}.military_pay is more than all the wages on the return.")
        M["22"] = self.government_interest(fd, q)
        M["25"] = refund - own_refund
        saved = q.get("college_savings")
        if not isinstance(saved, list):
            raise InputError(f"{KEY}.college_savings is missing. List what went into Bright Start, Bright Directions or College Illinois: [{{\"amount\": 1000, \"gift\": false}}]. Use [] if none.")
        if len(saved) > 10:
            raise Unsupported("More than ten college savings accounts needs an extra page with Schedule M.")
        M["rows"] = [(dollars(money(x.get("amount"), f"{KEY}.college_savings")), flag(x, "gift", f"{KEY}.college_savings")) for x in saved]
        M["13a"] = sum(x for x, _ in M["rows"])
        M["13"] = min(M["13a"], by_status(data["college_savings_limit"], status))
        M["32"] = M["33"] = M["43"] = M["13"] + M["21"] + M["22"] + M["25"]

        L = {"1": agi, "2": F["2a"], "3": 0}
        L["4"] = L["1"] + L["2"]
        L["5"], L["6"], L["7"] = retirement + F["6b"], own_refund, M["43"]
        L["8"] = L["5"] + L["6"] + L["7"]
        L["9"] = max(0, L["4"] - L["8"])

        # Exemptions. None at all above the income limit.
        rich = agi > by_status(data["high_income"], status)
        one, claimed = data["exemption"], sum(p["can_be_claimed_as_dependent"] for p in people.values())
        L["10a"] = 0 if rich else one * len(people)
        if claimed and L["9"] > one * claimed:
            L["10a"] = max(0, L["10a"] - one * claimed)
        older = {who: p["_born"] < date.fromisoformat(data["born_before_for_65"]) for who, p in people.items()}
        extra = 0 if rich else data["age_or_blind_exemption"]
        L["10b"], L["10c"] = extra * sum(older.values()), extra * sum(p["blind"] for p in people.values())
        L["10d"] = 0 if rich else one * len(deps)
        L["10"] = L["10a"] + L["10b"] + L["10c"] + L["10d"]
        L["11"] = max(0, L["9"] - L["10"])
        L["12"] = L["14"] = dollars(D(L["11"]) * data["rate"] / 100)

        icr = credits(self, q, L["14"], rich, data, notes)
        L["16"] = L["18"] = icr["13"] if icr else 0
        L["19"] = L["14"] - L["18"]
        L["21"] = self.use_tax(q, agi, data["use_tax_table"])
        if L["21"] > by_status(data["use_tax_limit"], status):
            raise Unsupported("That much Illinois use tax has to be paid with Form ST-44 instead.")
        L["23"] = L["24"] = L["19"] + L["21"]
        L["25"] = sum(r[3] for x in rows.values() for r in x)
        L["26"] = self.estimated(ret)
        kids = earned_income(ret, fd, data, notes)
        if any(d.get("months_lived_with_you") is None for d in deps):
            raise InputError("Illinois asks how many months each dependent lived with them. Add months_lived_with_you, 0 to 12, to every dependent.")
        L["29"], L["30"] = kids["9"], kids["12"]
        L["31"] = L["25"] + L["26"] + L["29"] + L["30"]
        L["32"], L["33"] = max(0, L["31"] - L["24"]), max(0, L["24"] - L["31"])
        L["37"] = L["38"] = L["32"]
        L["41"] = L["33"]
        by_check = bool(L["38"]) and not flag(q, "filed_illinois_before", KEY)
        if by_check:
            notes.append("Illinois sends a paper check the first year someone files there, even if they ask for direct deposit.")
        if L["33"] > data["underpayment_note_over"]:
            notes.append("Illinois may add a penalty for paying too little during the year. Line 34 is left blank, and the state will bill you if one applies.")

        cover = [("Illinois base income (line 9)", L["9"]), ("Exemptions (line 10)", L["10"]), ("Net income (line 11)", L["11"]), ("Tax (line 14)", L["14"])]
        cover += [(n, L[k]) for n, k in (("Property tax and school credits (line 16)", "16"), ("Use tax (line 21)", "21"), ("Total tax (line 24)", "24"), ("Tax withheld (line 25)", "25"), ("Estimated payments (line 26)", "26"),
                                         ("Illinois earned income credit (line 29)", "29"), ("Illinois child tax credit (line 30)", "30")) if L[k] or k == "24"]
        sheets = {"Form IL-1040": {k: (LABELS[k], v) for k, v in L.items() if v}}
        if M["43"]:
            sheets["Schedule M"] = {k: (n, M[k]) for k, n in (("13", "College savings"), ("21", "Military pay"), ("22", "US government interest"), ("25", "Other states' refunds"), ("43", "Total subtractions")) if M[k]}
        return {"refund": L["38"], "owed": L["41"], "cover": cover, "sheets": sheets, "L": L, "M": M, "rows": rows, "icr": icr, "kids": kids, "older": older, "by_check": by_check}

    def forms(self, ret, fd, st, private, folder):
        L, M, people, deps, addr = st["L"], st["M"], fd["people"], fd["deps"], ret["address"]
        you, sp = people["taxpayer"], people.get("spouse")
        mine, theirs = private.get("taxpayer_ssn") or "", private.get("spouse_ssn") or ""
        head = {"name": couple(people), **split(mine)}
        v = lines(L, ("1", "4", "9", "10", "11", "12", "14", "19", "21", "23", "24", "31"))
        v.update(self.person_values(ret, fd, private))
        v["claimed_you"] = you["can_be_claimed_as_dependent"]
        if sp:
            v["claimed_spouse"] = sp["can_be_claimed_as_dependent"]
        for who, p in people.items():
            v.update({f"65_{who}": st["older"][who], f"blind_{who}": p["blind"]})
        if L["38"]:
            v.update({"check": True} if st["by_check"] else self.bank_values(private))
        out = [("Form IL-1040", self.fill(folder, st, "il-1040", v))]
        if L["25"]:
            w = {**head, "name": " ".join((given(you), surname(you))), "11": L["25"]}
            if sp:
                w.update({"sp_name": " ".join((given(sp), surname(sp))), **split(theirs, "sp_ssn")})
            for who, start in (("taxpayer", 1), ("spouse", 6)):
                for i, (kind, federal, state, tax, w2) in enumerate(st["rows"].get(who, ()), start):
                    w.update({f"{i}_kind": kind, f"{i}_fed": federal, f"{i}_il": state, f"{i}_tax": tax})
                    if w2:
                        w[f"{i}_id"] = self.employer_id(fd, private, w2)
            out.append(("Schedule IL-WIT", self.fill(folder, st, "schedule-il-wit", w)))
        if M["43"]:
            m = {**lines({k: x for k, x in M.items() if k != "rows"}), **head}
            for i, (x, gift) in enumerate(M["rows"], 1):
                m.update({f"a{i}": x, f"g{i}": gift})
            out.append(("Schedule M", self.fill(folder, st, "schedule-m", m)))
        if st["icr"]:
            x = {**lines({k: n for k, n in st["icr"].items() if k not in ("places", "students")}, ("2", "8", "9", "12")), **head}
            for i, p in enumerate(st["icr"]["places"], 1):
                x.update({f"p{i}_county": p["county"], f"p{i}_number": p.get("number")})
            for i, s in enumerate(st["icr"]["students"], 1):
                x.update({f"s{i}_name": s["name"], f"s{i}_grade": str(s["grade"]), f"s{i}_school": s["school"], f"s{i}_city": s["city"], f"s{i}_cost": s["cost"], f"s{i}_{s['kind']}": True})
            out.append(("Schedule ICR", self.fill(folder, st, "schedule-icr", x)))
        if deps or st["kids"]["9"]:
            out.append(("Schedule IL-E/EITC", self.fill(folder, st, "schedule-il-e-eitc", eitc_values(ret, fd, st, private, head))))
        if L["41"]:
            x = {"first": given(you), "last": surname(you), "street": " ".join(t for t in (addr["street"], addr.get("apt")) if t), "city": addr["city"], "state": addr["state"], "zip": addr["zip"],
                 "dollars": L["41"], "cents": "00", **split(mine)}
            if sp:
                x.update({"sp_first": given(sp), **split(theirs, "sp_ssn")})
            out.append(("Form IL-1040-V", self.fill(folder, st, "il-1040-v", x)))
        if L["5"] or L["6"] or M["22"] or M["25"] or st["kids"]["9"]:
            out.append((FEDERAL_COPY, None))
        return out

    def filing(self, ret, fd, st, private):
        L, M, data = st["L"], st["M"], st["data"]
        attach, write = [], []
        if L["25"]:
            attach.append("Staple every W-2 and 1099 that shows Illinois tax withheld to the return.")
            if any(r[0] != "W" for x in st["rows"].values() for r in x) or len([n for n in private.get("employer_ids") or [] if n]) < len(fd["w2s"]):
                write.append("Write in each employer's or payer's tax number on Schedule IL-WIT, column B. It's box b on a W-2.")
        if L["5"]:
            attach.append("Add your 1099-R and SSA-1099 forms, because Illinois isn't taxing that income.")
        if M["21"]:
            attach.append("Add the W-2 that shows your military pay.")
        if M["rows"]:
            write.append("Write in each college savings account number on Schedule M, line 13.")
        if st["icr"] and any(not p.get("number") for p in st["icr"]["places"]):
            write.append("Write in the property number on Schedule ICR, line 4b. It's on the property tax bill.")
        if st["icr"] and st["icr"]["students"]:
            attach.append("Add the receipts from each student's school.")
            write.append("Write in each student's Social Security number on Schedule ICR, page 3.")
        return {"write": write, "attach": attach, "sign": "Form IL-1040, page 2",
                "ssn_where": "They go at the top of Form IL-1040 and each schedule, and beside each dependent on Schedule IL-E/EITC.",
                "bank_where": "on Form IL-1040 page 2, line 39" if L["38"] and not st["by_check"] else "",
                "pay": f"The easiest way is mytax.illinois.gov, and then you leave out Form IL-1040-V. To pay by check, make it out to \"Illinois Department of Revenue\", write your Social Security number on it, "
                       "and staple it and Form IL-1040-V to the front of the return.",
                "address": data["mail"]["with_payment" if L["41"] else "no_payment"],
                "online": "Illinois also has its own free e-filing at mytax.illinois.gov. It uses the numbers in this packet."}
