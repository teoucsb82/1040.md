"""Ohio, full-year residents: Form IT 1040 with its schedules of Adjustments, Business Income, Credits, Dependents and Withholding."""
import unicodedata
from decimal import Decimal as D
from xml.sax.saxutils import escape

from reportlab.platypus import Spacer

from common import InputError, Unsupported, dollars, flag, money
from names import full_name, ssn, surname
from pdfkit import H1, H2, ROW, lines, make_pdf, money_table, para
from states.base import FEDERAL_COPY, State

KEY = "ohio"
# Why a pension or IRA was paid decides its line on the Schedule of Adjustments. Money from "retired" counts for the retirement credit instead.
REASONS = {"retired": None, "other": None, "military": "34", "disability": "42", "survivor": "43", "railroad": "17"}


FORM = {
    "ssn": ["TP_SSN", "TP_SSN1"], "sp_ssn": "SP_SSN", "district": "SD_NUM", "first": "TP_FN", "mi": "TP_MI", "last": "TP_LN", "sp_first": "SP_FN", "sp_mi": "SP_MI", "sp_last": "SP_LN",
    "street": "ADDRESS1", "apt": "ADDRESS2", "city": "CITY", "state": "STATE", "zip": "ZIP", "county": "COUNTY", "resident_you": "CHK_PRIM_RES/1", "resident_spouse": "CHK_SP_RES/1",
    **{status: "CHK_FILING_STATUS/1" for status in ("single", "hoh", "qss")}, "mfj": "CHK_FILING_STATUS/2", "extension": "CHK_FED_EXT_FILTER/1", "claimed": "CHK_CLAIM_DEP/1", "exemptions": "L4_EXEMPT",
    "1": "L1", "1-": "L1_NEG", "2a": "L2A", "2b": "L2B", "3": "L3", "3-": "L3_NEG", "7a": "L7a", "8a": "L8A", "8b": "L8B", "8c": "L8C", "phone": "PHONE_NUM",
    **{n: f"L{n}" for n in "4 5 6 7 9 10 12 13 14 15 17 19 20 22 23 26".split()},
    **{f"A{n}": f"SchedA_L{n}" for n in (1, 12, 13, 15, 16, 17, 20, 25, 26, 32, 34, 37, 39, 42, 43, 44, 47)},
    **{f"B{n}": f"SchedITBUS_L{n}" for n in (2, 10, 11, 12, 13, 14, 15, 16)}, "B2-": "SchedITBUS_L2_NEG", "B10-": "SchedITBUS_L10_NEG",
    **{f"b{i}_{k}": f"SchedITBUS_L{i}_{box}" for i in range(1, 6) for k, box in (("id", "FEIN_SSN"), ("you", "PRIM_PCT_INT"), ("spouse", "SP_PCT_INT"), ("name", "NAME"))},
    **{f"C{n}": f"SchedC_L{n}" for n in (1, 2, 4, 6, 8, 9, 10, 11, 12, 13, 14, 15, 16, 36, 37, 40)}, "C12_percent": "SchedC_L12_JFC",
    **{f"d{i}_{k}": f"SchedJ_L{i}_DEP_{box}" for i in range(1, 5) for k, box in (("ssn", "SSN"), ("dob", "DOB"), ("relationship", "RS"), ("first", "FN"), ("mi", "MI"), ("last", "LN"))},
    "WA": "SchedW_A",
    **{f"{part}{i}_{k}": f"SchedW_{part}_L{i}_{k}{'/Yes' if k == 'CHK' else ''}" for part, count, keys in (("B", 7, "PS EIN WAGE FITW OHID OHWAGE OHIT"), ("C", 4, "PS TIN GROSS CHK DIST OHID FITW OHTW"), ("F", 1, "PS TIN COMP FITW OHID OHTW"))
       for i in range(1, count + 1) for k in keys.split()},
    "pay_year": "UPC_TaxYear", "pay_first": "UPC_FName", "pay_mi": "40P_MI", "pay_last": "UPC_LName",
    "pay_street": "UPC_address1", "pay_city": "UPC_CityStateZip", "pay_three": "UPC_1st3LName", "pay_ssn": "UPC_Identifier", "pay_amount": "UPC_Payment",
}
# The bundle's pages, in the order Ohio wants them
PAGES = {"Form IT 1040": (0, 2), "Schedule of Adjustments": (2, 4), "Schedule of Business Income": (4, 6), "Schedule of Credits": (6, 8), "Schedule of Dependents": (8, 10), "Schedule of Ohio Withholding": (10, 12),
         "Ohio Universal Payment Coupon": (12, 13)}
LABELS = {
    "Form IT 1040": {"1": "Federal adjusted gross income", "2a": "Additions", "2b": "Deductions", "3": "Ohio adjusted gross income", "4": "Exemptions", "5": "Taxable income", "6": "Taxable business income", "7": "Other taxable income",
                     "8a": "Tax on other income", "8b": "Tax on business income", "8c": "Tax before credits", "9": "Nonrefundable credits", "10": "Tax after credits", "12": "Use tax", "13": "Total tax", "14": "Ohio tax withheld",
                     "15": "Estimated and extension payments and last year's credit", "17": "Total payments", "19": "Total payments", "20": "Tax due", "22": "Amount you owe", "23": "Overpayment", "26": "Refund"},
    "Schedule of Adjustments": {"1": "Other states' bond interest", "12": "Total additions", "13": "Business income deduction", "15": "State and city tax refunds", "16": "Social Security", "17": "Railroad benefits",
                                "20": "STABLE account contributions", "25": "Pregnancy resource center gifts", "26": "US government interest", "32": "Military pay outside Ohio", "34": "Uniformed services retirement", "37": "529 plan contributions",
                                "39": "Educator expenses", "42": "Disability benefits", "43": "Survivor benefits", "44": "Medical and health care costs", "47": "Total deductions"},
    "Schedule of Business Income": {"2": "Schedule C profit or loss", "10": "Total business income", "11": "Business income that counts", "12": "Most that can be deducted", "13": "Business income deduction", "14": "Business income left",
                                    "15": "Taxable business income", "16": "Tax at the flat rate"},
    "Schedule of Credits": {"1": "Tax before credits", "2": "Retirement income credit", "4": "Senior citizen credit", "6": "Child care credit", "8": "Campaign gift credit", "9": "Exemption credit", "10": "Total of lines 2 to 9",
                            "11": "Tax after those credits", "12": "Joint filing credit", "13": "Earned income credit", "14": "Home school credit", "15": "Scholarship gift credit", "16": "Private school tuition credit",
                            "36": "Total of lines 12 to 35", "37": "Tax after all credits", "40": "Total credits"},
}
TYPED = "Ohio's scanners don't pick up handwriting on a return filled out by computer, so"


def plain(text, keep="' -", most=99):
    """Ohio's scanners want capital letters, without accents or most punctuation."""
    text = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode().upper()
    return " ".join("".join(c for c in text if c.isalnum() or c in keep).split())[:most].strip()


def address(text, most=35):
    return plain(text, "-&/ ", most)


def tax(income, data):
    for b in data["brackets"]:
        if income > b["over"]:
            return dollars(D(b["base"]) + (income - b["over"]) * D(b["percent"]) / 100)
    return 0


def exemption(magi, data):
    """Each person's exemption."""
    return next((x["each"] for x in data["exemptions"] if magi <= x["up_to"]), 0)


def by_person(q, key, people, why, limit=None):
    """{person: dollars} from an answer like {"taxpayer": 400}. {} means nobody."""
    x = q.get(key)
    if not isinstance(x, dict):
        raise InputError(f"{KEY}.{key} is missing. {why} Use {{\"taxpayer\": 400}}, or {{}} if none.")
    if set(x) - set(people):
        raise InputError(f"{KEY}.{key} is by person: {' or '.join(people)}.")
    out = {who: dollars(money(v, f"{KEY}.{key}")) for who, v in x.items()}
    return {who: v if limit is None else min(v, limit) for who, v in out.items() if v}


def savings(q, key, plan, limit, notes):
    """What went into a 529 or ABLE plan, up to a limit for each person it's for. The rest carries over."""
    asked, each = q.get(key), {}
    if not isinstance(asked, list):
        raise InputError(f"{KEY}.{key} is missing. List what went into {plan}, with anything left over from earlier years: [{{\"beneficiary\": \"Ana Sample\", \"amount\": 1200}}]. Use [] if none.")
    for i, x in enumerate(asked, 1):
        if not x.get("beneficiary"):
            raise InputError(f"{KEY}.{key} #{i}: beneficiary is missing. The limit is for each person the account is for.")
        if x.get("amount") is None:
            raise InputError(f"{KEY}.{key} #{i}: amount is missing.")
        name = " ".join(x["beneficiary"].split())
        shown, so_far = each.get(name.lower(), (name, D(0)))
        each[name.lower()] = shown, so_far + money(x.get("amount"), f"{KEY}.{key} #{i} amount")
    left = [f"${dollars(paid) - limit:,} for {name}" for name, paid in each.values() if dollars(paid) > limit]
    if left:
        notes.append(f"Ohio takes off up to ${limit:,} a year for each person in {plan}. Left for next year's Ohio return: {', '.join(left)}.")
    return sum(min(dollars(paid), limit) for _, paid in each.values())


def retirement(ret, F):
    """({line: deduction}, what counts for the retirement credit, {person: what Ohio still taxes})."""
    out, counts, total, left = {}, 0, 0, {}
    for i, x in enumerate(ret["retirement_income"], 1):
        name, code = f"retirement_income #{i}", str(x.get("code")).upper()
        moved = dollars(money(x.get("rolled_over"))) + dollars(money(x.get("charity_direct")))
        taxed = 0 if code in ("G", "Q") else dollars(money(x["box1"] if x["kind"] == "ira" else x["box2a"])) - moved
        total += taxed
        if not taxed:
            continue
        why = x.get("ohio_reason")
        if why not in REASONS:
            raise InputError(f"{name}: ohio_reason is missing. Say why it was paid: retired, military, disability, survivor, railroad, or other for money taken out before retiring or from an inherited account.")
        if why == "retired" and code == "1":
            raise InputError(f"{name}: ohio_reason can't be retired, because code 1 means an early withdrawal. Use other.")
        part = taxed
        if why == "military" and x.get("military_part") is not None:
            part = dollars(money(x["military_part"], f"{name} military_part"))
            if part > taxed:
                raise InputError(f"{name}: military_part is more than the ${taxed:,} that's taxed.")
            counts += taxed - part
        if REASONS[why]:
            out[REASONS[why]] = out.get(REASONS[why], 0) + part
            taxed -= part
        elif why == "retired":
            counts += taxed
        left[x["owner"]] = left.get(x["owner"], 0) + taxed
    if total != F["4b"] + F["5b"]:
        raise Unsupported("The 1099-Rs don't add up to the retirement income on the federal return, so Ohio's part can't be worked out.")
    return out, counts, left


MEDICAL = {"own_premiums": "What they paid for health, dental and vision insurance in months when nobody could get Medicare or a plan paid for by an employer.",
           "long_term_care_premiums": "What they paid for long-term care insurance.",
           "other_premiums": "What they paid for any other health insurance, such as Medicare.",
           "care": "Doctors, hospitals, prescriptions and other medical costs they paid themselves."}


def medical_worksheet(state, q, agi, percent):
    x = q.get("medical")
    if not isinstance(x, dict):
        raise InputError(f"{KEY}.medical is missing. Ohio takes off some health insurance and medical costs, even without itemizing. Use {{}} if they paid none after tax, or give {', '.join(MEDICAL)}.")
    if not x:
        return None
    m = {str(i): state.amount(x, f"medical.{k}", why) for i, (k, why) in enumerate(MEDICAL.items(), 1)}
    m["5"], m["6"] = m["3"] + m["4"], max(0, agi)
    m["7"] = dollars(m["6"] * D(percent) / 100)
    m["8"] = max(0, m["5"] - m["7"])
    m["9"] = m["1"] + m["2"] + m["8"]
    return m


def schedule_of_business(profit, agi, data):
    """Parts 1 and 2. Part 3 needs the tax base first."""
    b = {"2": profit, "10": profit, "11": max(0, min(profit, agi))}
    if b["11"]:
        b["12"] = data["business"]["deduction"]
        b["13"] = min(b["11"], b["12"])
    return b


def retirement_credit(income, data):
    return next((credit for top, credit in data["retirement_credit"] if income <= top), data["retirement_credit_most"])


def care_credit(magi, form, data):
    c = data["care_credit"]
    if magi >= c["under"]:
        return 0
    return form["9c"] if magi < c["whole_under"] else dollars(D(form["11"]) * c["percent"] / 100)


def joint_percent(income, data):
    return next((p for top, p in data["joint_credit"]["rows"] if income <= top), data["joint_credit"]["percent_above"])


class Ohio(State):
    CODE, NAME, KEY, AGENCY = "OH", "Ohio", KEY, "Ohio Department of Taxation"
    SAME_TAX = ("IN", "KY", "MI", "PA", "WV")
    MAPS = {"it-1040": FORM}
    OPTIONAL = ("extension_payment", "federal_extension", "lump_sum_credit_before")
    WRITE = staticmethod(lambda n: str(abs(n)))     # a loss gets a "-" in a box of its own

    def adjustments(self, ret, fd, q, data, notes):
        """Schedule of Adjustments, except the business income deduction. Also the medical worksheet, and what the credits need to know."""
        F, people = fd["f1040"], fd["people"]
        if flag(q, "other_adjustments", KEY):
            raise Unsupported("Something they have needs a line of Ohio's Schedule of Adjustments that this skill doesn't do yet.")
        A = {"1": 0}
        for i, x in enumerate(ret["tax_exempt_interest"], 1):
            name, whole = f"tax_exempt_interest #{i}", dollars(money(x.get("amount")))
            if x.get("ohio_exempt") is None:
                raise InputError(f"{name}: ohio_exempt is missing. It's the part from Ohio's own bonds, or from its towns and schools. Ohio taxes the rest. Enter 0 if none.")
            part = dollars(money(x["ohio_exempt"], f"{name} ohio_exempt"))
            if part > whole:
                raise InputError(f"{name}: ohio_exempt is more than the whole amount.")
            A["1"] += whole - part
        A["12"] = A["1"]

        A["15"], A["16"] = (fd["s1"] or {}).get("1", 0), F["6b"]
        lines, counts, left = retirement(ret, F)
        A.update(lines)
        A["37"] = savings(q, "college_savings", "a 529 plan", data["savings_limit"], notes)
        A["20"] = savings(q, "able_savings", "STABLE, Ohio's ABLE plan", data["savings_limit"], notes)
        A["25"] = sum(by_person(q, "pregnancy_center_gifts", people, "Gifts to a pregnancy resource center from September 30 to December 31.", data["pregnancy_center_limit"]).values())
        A["26"] = self.government_interest(fd, q)
        away = by_person(q, "military_pay", people, "Active duty pay in W-2 box 1, earned while stationed outside Ohio.")
        for who, x in away.items():
            if x > dollars(sum((money(w["box1"]) for w in fd["w2s"] if w["owner"] == who), D(0))):
                raise InputError(f"{KEY}.military_pay is more than the {who}'s wages.")
        A["32"] = sum(away.values())
        spent = by_person(q, "educator_expenses", people, "Everything a K-12 teacher, counselor, principal or aide spent on their classroom, before any federal deduction.")
        taken = ret["adjustments"].get("educator_expenses") or {}
        limit = fd["data"]["educator_limit"]
        A["39"] = sum(min(data["educator_limit"], max(0, x - min(dollars(money(taken.get(who))), limit))) for who, x in spent.items())
        medical = medical_worksheet(self, q, F["11a"], data["medical_floor_percent"])
        A["44"] = medical["9"] if medical else 0
        return A, medical, counts, away, left

    def joint_credit(self, ret, fd, B, L, room, data, notes, away, pensions):
        """(percent, credit, {person: qualifying income}). Each spouse needs $500 that isn't from interest, dividends, sales, or income Ohio leaves out."""
        rule = data["joint_credit"]
        if len(fd["people"]) == 1 or L["magi"] >= rule["under"] or not room:
            return 0, 0, {}
        own = {}
        for who in fd["people"]:
            pay = sum((money(w["box1"]) for w in fd["w2s"] if w["owner"] == who), D(0))
            jobless = sum((money(x.get("amount")) - money(x.get("repaid")) for x in ret["unemployment"] if x["owner"] == who), D(0))
            own[who] = dollars(pay + jobless) - away.get(who, 0)
        owners = {b["owner"] for b in ret["businesses"]}
        if len(owners) == 1:
            own[min(owners)] += B.get("14", 0)
        percent = joint_percent(L["less_exemptions"], data)
        credit = min(rule["most"], dollars(D(room) * percent / 100))
        short = [who for who, x in own.items() if x < rule["each_at_least"]]
        if not short:
            return percent, credit, own
        if B.get("14") and len(owners) > 1:
            raise Unsupported("They both have a business, and together it's more than Ohio leaves out. That decides whether they get the joint filing credit. Ohio's instructions don't say how to split it between spouses.")
        if all(own[who] + pensions.get(who, 0) >= rule["each_at_least"] for who in short):
            notes.append(f"Ohio's joint filing credit isn't claimed. It would be ${credit:,}. Both spouses need $500 of income that isn't dividends or distributions, and the instructions don't say if a pension or IRA counts. "
                         "The Ohio Department of Taxation can say: 1-800-282-1780.")
        return 0, 0, {}

    def credits(self, ret, fd, q, L, A, B, retired, away, pensions, data, notes):
        """Schedule of Credits, and each spouse's income for the joint filing credit's statement."""
        F, people = fd["f1040"], fd["people"]
        if flag(q, "other_credits", KEY):
            raise Unsupported("They have a credit on Ohio's Schedule of Credits that this skill doesn't do yet.")
        campaign = min(self.amount(q, "campaign_gifts", "Gifts to people running for governor, other statewide office, the state Board of Education or the General Assembly."), data["campaign_limit"] * len(people))
        gifts = sum(by_person(q, "scholarship_gifts", people, "Gifts to an Ohio scholarship granting organization.", data["scholarship_limit"]).values())
        tuition = self.amount(q, "private_school_tuition", "Tuition paid to a nonchartered, nonpublic K-12 school on Ohio's list.")
        home = q.get("home_school")
        if not isinstance(home, dict):
            raise InputError(f"{KEY}.home_school is missing. If they home school, use {{\"students\": 1, \"costs\": 250}}. Use {{}} if not.")
        if home and (type(home.get("students")) is not int or home["students"] < 1):
            raise InputError(f"{KEY}.home_school.students must be how many children they home school.")
        costs = self.amount(home, "home_school.costs", "Books, supplies and software for home schooling, but not computers.") if home else 0
        if not L["8c"]:
            return {}, {}

        C = {"1": L["8c"]}
        if L["less_exemptions"] < data["older_credits_under"]:
            C["2"] = retirement_credit(retired, data)
            C["4"] = data["senior_credit"] if any(p["_born"].isoformat() <= data["born_by_for_65"] for p in people.values()) else 0
            if (C["2"] or C["4"]) and flag(q, "lump_sum_credit_before", KEY):
                raise Unsupported("Taking an Ohio lump sum credit in an earlier year rules out the retirement credit or the senior credit. This skill doesn't sort out which.")
        if fd["care"]:
            C["6"] = care_credit(L["magi"], fd["care"]["lines"], data)
        C["8"] = campaign
        if L["less_exemptions"] < data["exemption_credit"]["under"]:
            C["9"] = L["exemptions"] * data["exemption_credit"]["each"]
        C["10"] = sum(v for k, v in C.items() if k != "1")
        C["11"] = max(0, C["1"] - C["10"])
        C["12_percent"], C["12"], own = self.joint_credit(ret, fd, B, L, C["11"], data, notes, away, pensions)
        C["13"] = dollars(D(F["27a"]) * data["eitc_percent"] / 100)
        C["14"] = min(costs, data["home_school_limit"] * home["students"]) if home else 0
        C["15"] = gifts
        school = data["private_school"]
        C["16"] = min(tuition, school["most"] if F["11a"] < school["agi_under"] else school["most_above"])
        C["36"] = sum(C[k] for k in ("12", "13", "14", "15", "16"))
        C["37"] = max(0, C["11"] - C["36"])
        C["40"] = C["10"] + C["36"]
        return (C if C["40"] else {}), own

    def withholding(self, ret, fd, notes):
        """{part of the Schedule of Withholding: [row]}, only for statements that show Ohio tax."""
        W2, R, G = [], [], []

        def number(x, key, name):
            if x.get(key) is None:
                raise InputError(f"{name}: {key} is missing. Ohio's Schedule of Withholding asks for it. Use \"\" if the form leaves it blank.")
            return "".join(c for c in str(x[key]) if c.isdigit())

        for i, (w, wages, held) in enumerate(self.w2s(fd), 1):
            rows = w.get("state") or []
            if any(r.get("state") in self.SAME_TAX and money(r.get("tax")) for r in rows):
                notes.append(f"{w['employer']} withheld another state's tax, but only Ohio taxes that pay. File with the other state to get it back.")
            if held:
                ids = [number(r, "id", f"W-2 #{i} state") for r in rows if r.get("state") == self.CODE]
                W2.append({"PS": w["owner"][0].upper().replace("T", "P"), "WAGE": dollars(money(w["box1"])), "FITW": dollars(money(w.get("box2"))), "OHID": ids[0][:8], "OHWAGE": dollars(wages), "OHIT": dollars(held), "w2": w})
        self.payers(ret, fd["people"])
        for section, to in (("interest", None), ("dividends", None), ("retirement_income", R), ("unemployment", G)):
            for i, x in enumerate(ret.get(section) or [], 1):
                held, name = money(x.get(f"{KEY}_withheld")), f"{section} #{i}"
                if not held:
                    continue
                if to is None:
                    raise Unsupported(f"{name}: the Schedule of Ohio Withholding has no place for tax taken out of interest or dividends.")
                row = {"PS": "S" if x["owner"] == "spouse" else "P", "TIN": number(x, "payer_id", name), "OHID": number(x, "ohio_payer_id", name)[:8], "FITW": dollars(money(x.get("federal_withheld"))), "OHTW": dollars(held)}
                if section == "unemployment":
                    row["COMP"] = dollars(money(x["amount"]))
                else:
                    row.update(GROSS=dollars(money(x["box1"])), DIST=str(x["code"]).upper(), CHK=flag(x, "total_distribution", name))
                to.append(row)
        for rows, most, what in ((W2, 7, "seven W-2s"), (R, 4, "four 1099-Rs"), (G, 1, "one 1099-G")):
            if len(rows) > most:
                raise Unsupported(f"More than {what} with Ohio tax needs another copy of the Schedule of Ohio Withholding.")
        return {"B": W2, "C": R, "F": G}

    def county(self, ret, data):
        name = " ".join(str(ret["address"].get("county") or "").split())
        name = name[:-7] if name.lower().endswith(" county") else name
        for c in data["use_tax_percent"]:
            if c.lower() == name.lower():
                return c
        raise InputError("address.county is missing or isn't one of Ohio's 88 counties.")

    def own_use_tax(self, q, county, data):
        x, rates = q.get("use_tax"), data["use_tax_percent"]
        if not isinstance(x, dict):
            if x is None or x == "table":
                raise InputError(f"{KEY}.use_tax is missing. It's tax on things bought without sales tax. Enter the tax, 0 if none, or {{\"purchases\": 200}} to work it out from what they spent. Ohio has no table by income.")
            return dollars(money(x, f"{KEY}.use_tax"))
        spent = self.amount(x, "use_tax.purchases", "What they spent on things bought without sales tax.")
        other = next((c for c in rates if c.startswith(f"{county} (")), None)
        if other and flag(x, "transit_area", f"{KEY}.use_tax"):
            county = other
        return dollars(D(spent) * D(str(rates[county])) / 100)

    def district(self, q, data, notes):
        number = q.get("school_district")
        row = data["school_districts"].get(number) if isinstance(number, str) else None
        if not row:
            raise InputError(f"{KEY}.school_district must be the four-digit number, in quotes, of the public school district where they lived the longest, like \"2503\". Look up the address at tax.ohio.gov/Finder.")
        d = {"number": number, "name": row[0], "percent": row[1] if len(row) > 1 else ""}
        if d["percent"]:
            notes.append(f"{d['name']} (district {number}) has its own {d['percent']}% income tax. That's a separate return, Form SD 100, and it isn't in this packet.")
        return d

    def compute(self, ret, fd, q, data, notes):
        F, people, deps = fd["f1040"], fd["people"], fd["deps"]
        agi = F["11a"]
        A, medical, retired, away, pensions = self.adjustments(ret, fd, q, data, notes)
        B = schedule_of_business(fd["s1"]["3"], agi, data) if fd["sc"] else {}
        A["13"] = B.get("13", 0)
        A["47"] = sum(v for k, v in A.items() if int(k) > 12)

        L = {"1": agi, "2a": A["12"], "2b": A["47"]}
        L["3"] = L["1"] + L["2a"] - L["2b"]
        L["magi"] = magi = L["3"] + A["13"]
        L["exemptions"] = len(deps) + sum(not p["can_be_claimed_as_dependent"] for p in people.values())
        L["4"] = L["exemptions"] * exemption(magi, data)
        L["less_exemptions"] = magi - L["4"]
        L["5"] = max(0, L["3"] - L["4"])
        if B.get("11") and L["5"]:
            B["14"] = B["11"] - B["13"]
            B["15"] = min(B["14"], L["5"])
            B["16"] = dollars(B["15"] * D(data["business"]["percent"]) / 100)
        L["6"] = B.get("15", 0)
        L["7"] = L["7a"] = max(0, L["5"] - L["6"])
        L["8a"], L["8b"] = tax(L["7a"], data), B.get("16", 0)
        L["8c"] = L["8a"] + L["8b"]
        C, own = self.credits(ret, fd, q, L, A, B, retired, away, pensions, data, notes)
        L["9"] = C.get("40", 0)
        L["10"] = max(0, L["8c"] - L["9"])
        county = self.county(ret, data)
        L["12"] = self.own_use_tax(q, county, data)
        L["13"] = L["10"] + L["12"]
        W = self.withholding(ret, fd, notes)
        L["14"] = sum(r.get("OHIT", 0) + r.get("OHTW", 0) for rows in W.values() for r in rows)
        L["15"] = self.estimated(ret) + self.amount(q, "credit_from_last_year", "It's the part of the 2024 Ohio refund they left for 2025.") + dollars(money(q.get("extension_payment"), f"{KEY}.extension_payment"))
        L["16"] = 0
        L["17"] = L["19"] = L["14"] + L["15"] + L["16"]
        L["20"] = L["22"] = max(0, L["13"] - L["19"])
        L["23"] = L["26"] = max(0, L["19"] - L["13"])
        if L["22"] > data["underpayment_note_over"]:
            notes.append("Ohio may add an interest penalty for paying too little during the year (Form IT/SD 2210). Line 11 is left blank, and the state will bill you if one applies.")
        cover = [("Ohio adjusted gross income (line 3)", L["3"]), ("Exemptions (line 4)", L["4"]), ("Taxable income (line 5)", L["5"]), ("Tax before credits (line 8c)", L["8c"])]
        cover += [(f"{name} (line {k})", L[k]) for name, k in (("Credits", "9"), ("Use tax", "12"), ("Total tax", "13"), ("Ohio tax withheld", "14"), ("Other payments", "15")) if L[k] or k == "13"]
        sheets = {form: {k: (LABELS[form][k], x) for k, x in sorted(values.items(), key=lambda item: (int(item[0].rstrip("abc")), item[0])) if x and k in LABELS[form]}
                  for form, values in zip(LABELS, ({k: x for k, x in L.items() if k not in ("exemptions", "magi", "less_exemptions")}, A, B, {k: x for k, x in C.items() if k != "12_percent"}))}
        small = data["no_payment_up_to"]
        return {"refund": L["26"] if L["26"] > small else 0, "owed": L["22"] if L["22"] > small else 0, "cover": cover, "sheets": {k: x for k, x in sheets.items() if x}, "L": L, "A": A, "B": B, "C": C, "W": W,
                "medical": medical, "own": own if C.get("12") else {}, "county": county, "district": self.district(q, data, notes)}

    def forms(self, ret, fd, st, private, folder):
        L, A, B, C, W, people, deps, a = st["L"], st["A"], st["B"], st["C"], st["W"], fd["people"], fd["deps"], ret["address"]
        shown = {k: x for k, x in L.items() if k not in ("magi", "less_exemptions")}
        v = {**lines(shown, ("1", "2a", "2b", "3", "4", "5", "7", "7a", "8a", "8c", "10", "13", "17", "19")), "exemptions": str(L["exemptions"])}
        if not L["20"]:
            v.pop("20", None)
        v.update({"ssn": private.get("taxpayer_ssn"), "district": st["district"]["number"], "street": address(a["street"]), "apt": address(a.get("apt")), "city": address(a["city"], 20), "state": a["state"],
                  "zip": str(a["zip"])[:5], "county": st["county"].replace(" ", "")[:4].upper(), fd["status"]: True, "extension": bool(ret[KEY].get("federal_extension")), "resident_you": True,
                  "claimed": any(p["can_be_claimed_as_dependent"] for p in people.values()), "phone": "".join(c for c in str(people["taxpayer"].get("phone") or "") if c.isdigit())[-10:]})
        for who, p in people.items():
            at = "sp_" if who == "spouse" else ""
            v.update({f"{at}first": plain(p["first"], most=15), f"{at}mi": plain(p.get("middle_initial"), most=1), f"{at}last": plain(surname(p), most=22)})
        if "spouse" in people:
            v.update(sp_ssn=private.get("spouse_ssn"), resident_spouse=True)

        used = ["Form IT 1040"]
        if A["12"] or A["47"]:
            used.append("Schedule of Adjustments")
            v.update({f"A{k}": x for k, x in A.items() if x})
        if B:
            used.append("Schedule of Business Income")
            v.update({f"B{k}": x for k, x in B.items() if x or k in ("10", "11", "14")})
            for i, b in enumerate(ret["businesses"], 1):
                spouse = b["owner"] == "spouse"
                v.update({f"b{i}_id": private.get(f"{b['owner']}_ssn"), f"b{i}_{'spouse' if spouse else 'you'}": "100.00", f"b{i}_name": plain(b.get("name") or full_name(people[b["owner"]]), "'-& ", 40)})
        if C:
            used.append("Schedule of Credits")
            v.update({f"C{k}": x for k, x in C.items() if x or k in ("11", "37")})
            v["C12_percent"] = str(C["12_percent"]) if C["12"] else None
        if deps:
            used.append("Schedule of Dependents")
            numbers = private.get("dependent_ssns") or []
            for i, d in enumerate(deps, 1):
                v.update({f"d{i}_ssn": numbers[i - 1] if i <= len(numbers) else "", f"d{i}_dob": d["_born"].strftime("%m-%d-%Y"), f"d{i}_relationship": plain(d["relationship"], most=15),
                          f"d{i}_first": plain(d["first"], most=15), f"d{i}_mi": plain(d.get("middle_initial"), most=1), f"d{i}_last": plain(surname(d), most=20)})
        if L["14"]:
            used.append("Schedule of Ohio Withholding")
            v["WA"] = L["14"]
            for part, rows in W.items():
                for i, row in enumerate(rows, 1):
                    v.update({f"{part}{i}_{k}": x for k, x in row.items() if k != "w2"})
                    if "w2" in row:
                        v[f"{part}{i}_EIN"] = self.employer_id(fd, private, row["w2"]).replace("-", "")
        if st["owed"]:
            used.append("Ohio Universal Payment Coupon")
            you = people["taxpayer"]
            v.update({"pay_year": str(ret["tax_year"]), "pay_first": v["first"], "pay_mi": v["mi"], "pay_last": v["last"][:14], "pay_three": plain(you["last"], "")[:3],
                      "pay_street": address(" ".join(str(x) for x in (a["street"], a.get("apt")) if x), 34), "pay_city": f"{v['city']}, {a['state']} {v['zip']}", "pay_ssn": private.get("taxpayer_ssn"), "pay_amount": f"{st['owed']}.00"})
        v.update({f"{k}-": "-" for k, x in v.items() if f"{k}-" in FORM and x and x < 0})
        pages = self.fill(folder, st, "it-1040", {k: x for k, x in v.items() if x is not None and x is not False and x != ""})
        out = [(name, pages[PAGES[name][0]:PAGES[name][1]]) for name in used]
        extra = [(n, p) for n, p in (("Statement for Ohio", self.statement(ret, fd, st, private)), (FEDERAL_COPY, None)) if p or (n == FEDERAL_COPY and L["1"] <= 0)]
        at = len(out) - bool(st["owed"])
        return out[:at] + extra + out[at:]

    def statement(self, ret, fd, st, private):
        """The worksheets and lists Ohio asks people to include, on one page of our own."""
        C, m, story = st["C"], st["medical"], []
        if m and m["9"]:
            names = {"1": "Premiums while not eligible for Medicare or an employer's plan", "2": "Long-term care insurance premiums", "3": "Other health insurance premiums", "4": "Medical care", "5": "Lines 3 and 4",
                     "6": "Federal adjusted gross income", "7": f"Line 6 times {st['data']['medical_floor_percent']}%", "8": "Line 5 minus line 7", "9": "Lines 1, 2 and 8. To the Schedule of Adjustments, line 44"}
            story += [para("Unreimbursed medical care expenses worksheet", H2), money_table([(f"{k}. {names[k]}", x) for k, x in m.items()])]
        if C.get("6"):
            c = fd["care"]["lines"]
            story += [para("Child care and dependent care credit", H2), money_table([("Modified adjusted gross income", st["L"]["magi"]), ("Federal Form 2441, line 9c", c["9c"]), ("Federal Form 2441, line 11", c["11"]),
                                                                                    ("Ohio credit. To the Schedule of Credits, line 6", C["6"])])]
        if st["own"]:
            story += [para("Qualifying income for the joint filing credit", H2), money_table([(f"{escape(full_name(fd['people'][who]))}: pay, unemployment and business income", x) for who, x in st["own"].items()])]
        if not story:
            return None
        who = " and ".join(escape(full_name(p)) for p in fd["people"].values())
        return make_pdf([para(f"{ret['tax_year']} Ohio IT 1040: worksheets and statements", H1), para(who + (f", {ssn(private['taxpayer_ssn'])}" if private.get("taxpayer_ssn") else ""), ROW), Spacer(1, 6)] + story, "Mail this page with your Ohio return.")

    def filing(self, ret, fd, st, private):
        L, A, C, W, data, q, d = st["L"], st["A"], st["C"], st["W"], st["data"], ret[KEY], st["district"]
        year, write, attach = ret["tax_year"], [], []
        if any(not self.employer_id(fd, private, r["w2"]) for r in W["B"]):
            write.append(("Have each employer's tax number typed in.", f"{TYPED} give the numbers from box b of the W-2s and make this packet again."))
        if L["14"]:
            attach.append("Add the state copy of every W-2 and 1099 that shows Ohio tax withheld, behind the forms.")
        if C.get("2") or any(A.get(k) for k in ("17", "34", "42", "43")):
            attach.append("Add a copy of each 1099-R.")
        if C.get("14"):
            attach.append("Add the letter from the school superintendent about home schooling, and the receipts.")
        if C.get("15"):
            attach.append("Add the receipt from the scholarship granting organization.")
        if C.get("16"):
            attach.append("Add the receipts for private school tuition.")
        warning = "This packet has only the state income tax return. Many Ohio cities have their own income tax and return, so check with the city where you live and the city where you work. "
        warning += (f"{d['name']} (district {d['number']}) also has its own {d['percent']}% income tax. You need Form SD 100 for it, which isn't in this packet, and it goes in a separate envelope." if d["percent"]
                    else f"{d['name']} (district {d['number']}) has no income tax. If you lived in another school district during {year}, look it up at tax.ohio.gov/Finder. Some districts need a separate return, Form SD 100.")
        return {"write": write, "attach": attach, "sign": "Form IT 1040, page 2", "warning": warning,
                "ssn_where": ("Have the Social Security numbers typed in.", f"{TYPED} make this packet again with the numbers. They stay on your computer."),
                "stack": "Don't staple or paper clip anything.",
                "pay": f"The easiest way is tax.ohio.gov/pay. Then leave out the payment coupon, and mail the return to {', '.join(data['mail']['no_payment'][1:])}. To pay by check, make it out to \"Ohio Treasurer of State\". "
                       f"Write \"{year} IT 1040\" and the last four digits of your Social Security number on the memo line. Cut out the coupon, put both in the envelope, and use the address below, not the one on the coupon.",
                "address": data["mail"]["with_payment" if st["owed"] else "no_payment"],
                "online": "Ohio also has its own free e-filing, called eServices, at tax.ohio.gov. It uses the numbers in this packet. " + ("Ohio sends a paper check when you file by mail, in about 8 to 10 weeks. E-file for direct deposit." if st["refund"] else "")}
