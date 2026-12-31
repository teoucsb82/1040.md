"""South Carolina, full-year residents: Form SC1040 with SC1040TC, TC-32, TC-44, TC-60, I-319, I-335, I-360 and I-361.

The blank forms aren't locked, but they have no boxes to fill in. So the packet lists what to write on each line of the state's own forms.
South Carolina follows federal law as it was on December 31, 2024. Line e adds back what the federal law of July 2025 took off."""
from decimal import Decimal as D

from common import InputError, Unsupported, day, dollars, flag, money
from states.base import FEDERAL_COPY, State, line_sheets, percent

KEY = "south_carolina"
OWN, DISABILITY, MILITARY, RAILROAD, LATE, LATE_MILITARY, INHERITED, NOT_QUALIFIED = KINDS = ("own", "disability", "military", "railroad", "late_spouse", "military_late_spouse", "inherited_other", "not_qualified")
VOLUNTEERS = {"firefighter": "Volunteer firefighter", "rescue_squad": "Rescue squad worker", "hazmat": "HAZMAT team member", "reserve_police": "Reserve police officer", "dnr_deputy": "DNR deputy enforcement officer",
              "state_guard": "State Guard member", "constable": "State constable"}
STATUS = {"single": "(1) Single", "mfj": "(2) Married filing jointly", "hoh": "(4) Head of household", "qss": "(5) Qualifying surviving spouse"}
TERMS = ("spring", "summer", "fall", "interim")
FORM, CREDITS, PREMARITAL, INSURANCE, EITC = "SC1040", "SC1040TC", "TC-32", "TC-44", "TC-60"
TUITION, BUSINESS_1, BUSINESS, TEACHER, PARENTAL = "I-319", "I-335 Worksheet 1", "I-335", "I-360", "I-361"
LINE_E, LINE_V = "Explanation of line e", "Explanation of line v"

SUBTRACTIONS = ("f", "g", "i", "j", "k", "l", "m", "n", "o", "p-1", "p-2", "p-3", "p-4", "p-5", "p-6", "q-1", "q-2", "r", "s", "t", "u", "v", "w")
LABELS = {
    FORM: {
        "1": "Federal taxable income", "a": "State tax addback", "d": "Interest from other states' bonds", "e": "Other additions to income", "2": "Total additions", "3": "Lines 1 and 2",
        "f": "State tax refund", "g": "Total and permanent disability retirement income", "i": "44% of net capital gains", "j": "Volunteer deduction", "k": "Future Scholar or Tuition Prepayment Program", "l": "Active trade or business income, from I-335",
        "m": "US government interest", "n": "National Guard or Reserve pay", "o": "Social Security and railroad retirement", "p-1": "Retirement deduction, taxpayer", "p-2": "Retirement deduction, spouse", "p-3": "Retirement deduction, surviving spouse",
        "p-4": "Military retirement, taxpayer", "p-5": "Military retirement, spouse", "p-6": "Military retirement, surviving spouse", "q-1": "Age 65 and older deduction, taxpayer", "q-2": "Age 65 and older deduction, spouse",
        "r": "Negative amount of federal taxable income", "s": "Subsistence allowance", "t": "Dependents under age 6", "u": "Consumer protection services", "v": "Other subtractions", "w": "South Carolina dependent exemption",
        "4": "Total subtractions", "5": "South Carolina income subject to tax", "6": "Tax", "8": "Tax on active trade or business income", "10": "Total South Carolina tax", "11": "Child and dependent care credit", "12": "Two wage earner credit",
        "13": "Other nonrefundable credits, from SC1040TC", "14": "Total nonrefundable credits", "15": "Line 10 minus line 14", "16": "South Carolina tax withheld on W-2s", "17": "2025 estimated tax payments and last year's credit",
        "18": "Paid with an extension", "20": "South Carolina tax withheld on 1099s", "21": "Tuition tax credit", "22c": "Classroom teacher expenses", "22d": "Parental refundable credit", "22": "Total other refundable credits", "23": "Total payments",
        "24": "Overpayment", "25": "Amount due", "26": "Use tax", "29": "Line 26, plus lines 27 and 28 if you use them", "30": "Refund", "31": "Tax due", "34": "Balance due"},
    LINE_E: {"1": "Federal standard deduction above the amount in South Carolina's law", "2": "State and local taxes deducted above the limit in South Carolina's law", "3": "Federal deductions from Schedule 1-A (tips, overtime, car loan, seniors)",
             "4": "Federal qualified business income deduction", "5": "Total for line e"},
    LINE_V: {"1": "Military retirement for Guard or Reserve service", "2": "Palmetto ABLE contributions", "3": "Adopted children with special needs", "4": "Total for line v"},
    CREDITS: {"3": "Excess insurance premium credit, code 044", "6": "SC earned income tax credit, code 060", "7": "Nursing home credit, code 102", "8": "Premarital preparation course credit, code 032", "16": "Total credits", "17": "South Carolina tax, from SC1040, line 10",
              "18": "Line 16 or line 17, whichever is less"},
    PREMARITAL: {"Credit": "Premarital course credit"},
    INSURANCE: {"1": "Premium paid", "2": "Federal adjusted gross income", "3": "5% of line 2", "4": "Line 1 minus line 3", "5": "Most the credit can be (already printed)", "6": "Line 4 or line 5, whichever is less", "7": "Carried forward from earlier years", "8": "Lines 6 and 7",
                "9": "Tax left after all other credits", "10": "Credit for this year", "11": "Left to carry forward"},
    EITC: {"1": "Federal earned income tax credit", "3": "125% of line 1"},
    TUITION: {"2 Spring": "Tuition paid, spring term", "2 Summer": "Tuition paid, summer term", "2 Fall": "Tuition paid, fall term", "2 Interim": "Tuition paid, interim term", "2 Total": "Tuition paid, total", "3": "Tuition limit for an independent college",
              "4": "Line 2 total or line 3, whichever is less", "5": "Scholarships and grants", "6": "Line 4 minus line 5", "7": "50% of line 6", "8": "Credit limit (already printed)", "9": "Tuition tax credit"},
    BUSINESS_1: {"1": "Net profit from all Schedules C", "2": "Deductible part of self-employment tax", "3": "Line 1 minus line 2"},
    BUSINESS: {"1a": "From Worksheet 1, line 3", "1c": "Lines 1a and 1b", "3": "Lines 1c and 2c", "4": "Amount related to personal services", "5": "Active trade or business income deduction", "7": "Line 5 minus line 6", "9": "Tax at 3%"},
    TEACHER: {"3": "Spent on supplies since July 1, 2025", "4": "Most the credit can be (already printed)", "5": "Credit"},
    PARENTAL: {"1": "Tuition paid in 2025", "2": "Most the credit can be (already printed)", "3": "Line 1 or line 2, whichever is less", "4": "Exceptional SC grants", "5": "Line 3 minus line 4", "6": "Amount the state approved", "7": "Parental refundable credit"},
}
ALWAYS = ("1", "2", "3", "4", "5", "6", "10", "14", "15", "23", "29")     # written even when they're zero


def income_tax(taxable, data):
    """The printed table taxes the middle of each row. From $100,000 there's a formula instead."""
    x = D(taxable)
    if taxable < data["table_below"]:
        step = 100 if taxable >= data["table_rows_of_100_from"] else 50
        x = D(taxable // step * step) + D(step) / 2
    if x <= data["no_tax_up_to"]:
        return 0
    if x <= data["top_rate_from"]:
        return dollars((x - data["no_tax_up_to"]) * data["low_rate_percent"] / 100)
    return dollars(x * data["top_rate_percent"] / 100 - data["top_rate_subtract"])


def page_names(form, names):
    """One form for each person: "I-319, Ana Sample". Two people can have the same name."""
    out = []
    for n in names:
        name, i = f"{form}, {n}", 2
        while name in out:
            name, i = f"{form}, {n} ({i})", i + 1
        out.append(name)
    return out


class SouthCarolina(State):
    CODE, NAME, KEY, AGENCY = "SC", "South Carolina", KEY, "South Carolina Department of Revenue"
    PRINTS = False
    BY_HAND = True
    SHEETS_TO_MAIL = (LINE_E, LINE_V)
    WHY_NO_FORMS = "the state's forms have no boxes to type in"
    OPTIONAL = ("extension_payment",)
    WANTS_EMPLOYER_IDS = False

    # ------------------------------------------------ additions

    def law_differences(self, fd, data, notes):
        """Line a, and the explanation of line e."""
        F, status = fd["f1040"], fd["status"]
        base, old = fd["dependent_deduction_base"], data["standard_deduction_in_state_law"][status]
        new = fd["data"]["standard_deduction"][status]
        extra = new - old if base is None else min(base, new) - min(base, old)
        E = {"3": F["13b"], "4": F["13a"]}
        if not fd["itemized"]:
            E["1"], a = extra, 0
        else:
            A, cap = fd["sa"], data["salt_cap_in_state_law"]
            E["2"] = max(0, A["5e"] - cap)
            boxes = sum((p["_born"].isoformat() < fd["data"]["born_before_for_65"]) + bool(p.get("blind")) for p in fd["people"].values())
            standard = (old if base is None else min(base, old)) + boxes * fd["data"]["extra_standard_deduction"][status]
            over = A["17"] - E["2"] - standard
            a = max(0, min(over, A["5a"], cap - A["5b"] - A["5c"]))
            if over < 0:
                notes.append(f"Itemizing on the federal return leaves them a South Carolina deduction ${-over:,} below the standard one, because South Carolina only allows ${cap:,} of state and local taxes. The state goes by the federal choice. Taking the federal standard deduction could cost more federal tax and save some state tax.")
            if E["2"] and a:
                notes.append("South Carolina's worksheet for line a prints the new federal limit on state and local taxes. The state's own letter (Information Letter 26-4) and its law use the old one, so lines a and e here do too. Both lines go together: don't redo line a alone.")
        E["5"] = sum(E.values())
        return a, E

    # ------------------------------------------------ retirement

    def retirement(self, ret, fd, data, notes):
        """Lines g, o (the railroad's part), p-1 to p-6, q-1 and q-2, and the Guard and Reserve part for line v. Also the late spouses, for the statement."""
        year, r, people = ret["tax_year"], data["retirement_deduction"], list(fd["people"])
        got = {k: dict.fromkeys(people, 0) for k in KINDS}
        inactive, late, late_military = dict.fromkeys(people, D(0)), {}, set()
        for x, name, taxed in self.taxed_retirement(ret, fd["f1040"]):
            kind, code, who = x.get(f"{KEY}_kind"), str(x.get("code")).upper(), x.get("owner") or "taxpayer"
            if kind not in KINDS:
                raise InputError(f"{name}: {KEY}_kind must be one of {', '.join(KINDS)}. references/states/sc.md says which.")
            if code == "4" and kind in (OWN, DISABILITY, MILITARY):
                raise InputError(f"{name}: code 4 means it came from someone who died, so {KEY}_kind can't be {kind}. Use {LATE}, {LATE_MILITARY} or {INHERITED}.")
            if code == "1" and kind == DISABILITY:
                raise InputError(f"{name}: code 1 is an early withdrawal, so {KEY}_kind can't be {DISABILITY}. Check the 1099-R.")
            if kind in (LATE, LATE_MILITARY):
                born = day(x.get("late_spouse_birth_date"), f"{name}: late_spouse_birth_date")
            if code == "1" and kind != RAILROAD:
                kind = NOT_QUALIFIED             # money with the federal early withdrawal penalty gets no deduction
            if kind == LATE:
                late[who, born] = late.get((who, born), 0) + taxed
            if kind == LATE_MILITARY:
                late_military.add((who, born))
            if kind == MILITARY:
                months = [x.get(k) for k in ("guard_reserve_months", "total_service_months")]
                if not all(isinstance(m, int) and not isinstance(m, bool) and m >= 0 for m in months) or not months[1] or months[0] > months[1]:
                    raise InputError(f"{name}: needs guard_reserve_months (inactive time in the Guard or Reserves, 0 if none) and total_service_months (all military time). South Carolina takes off that part on a different line.")
                inactive[who] += D(taxed) * months[0] / months[1]
            got[kind][who] += taxed
        L, share = {}, {who: dollars(x) for who, x in inactive.items()}
        L["g"], L["o"] = sum(got[DISABILITY].values()), sum(got[RAILROAD].values())
        for n, who in enumerate(people, 1):
            born = fd["people"][who]["_born"]
            old = born.year <= year - 65
            military = L[f"p-{n + 3}"] = got[MILITARY][who] - share[who]
            L[f"p-{n}"] = min(got[OWN][who], max(0, r["65_or_older" if old else "under_65"] - military))
            L[f"q-{n}"] = max(0, data["age_65_deduction"] - L[f"p-{n}"] - military) if old else 0
            if (born.year, born.month, born.day) == (year - 64, 1, 1):
                notes.append(f"{fd['people'][who]['first']} turned 65 on January 1, {year + 1}. The IRS counts that as 65 in {year}. South Carolina asks who is 65 as of December 31, {year}, and doesn't say if that counts, so this return leaves out its deduction for people 65 and older. Ask the state at 1-844-898-8542.")
        people_lost = [(who, born, amount, min(amount, r["65_or_older" if born.year <= year - 65 else "under_65"])) for (who, born), amount in late.items()]
        L["p-3"], L["p-6"] = sum(x[-1] for x in people_lost), sum(got[LATE_MILITARY].values())
        return L, sum(share.values()), people_lost, sorted(born for _, born in late_military)

    # ------------------------------------------------ other subtractions

    def subtractions(self, ret, fd, q, data, notes):
        F, people, deps, year = fd["f1040"], list(fd["people"]), fd["deps"], ret["tax_year"]
        L, guard, lost, lost_military = self.retirement(ret, fd, data, notes)
        L["f"] = (fd["s1"] or {}).get("1", 0)
        sd = fd["sd"]
        gain = max(0, min(sd["15"], sd["16"])) if sd else F["7a"]           # with no Schedule D it's all capital gain distributions
        L["i"] = percent(gain, data["capital_gain_percent"])
        kinds = self.people_in(q, "volunteer", people, f'What kind of volunteer, with the state\'s certificate: {", ".join(VOLUNTEERS)}. Like {{"taxpayer": "firefighter"}}.')
        if set(map(str, kinds.values())) - set(VOLUNTEERS):
            raise InputError(f"{KEY}.volunteer must be one of {', '.join(VOLUNTEERS)}.")
        L["j"] = len(kinds) * data["volunteer_deduction"]
        L["k"] = self.amount(q, "college_savings", f"It's what they put in South Carolina's 529 plan (Future Scholar) from January 1, {year} to April 15, {year + 1}, and in the Tuition Prepayment Program during {year}. Leave out what they already took off last year.")
        L["m"] = self.government_interest(fd, q)
        pay = self.by_person(q, "guard_reserve_pay", people, "It's Guard or Reserve pay for weekend drills and yearly training, if it's in box 1 of a W-2.")
        for who, x in pay.items():
            if x > dollars(self.wages(fd, who)):
                raise InputError(f"{KEY}.guard_reserve_pay for the {who} is more than their wages.")
        L["n"] = sum(pay.values())
        L["o"] += F["6b"]
        L["r"] = max(0, F["14"] - F["11b"])
        days = 0
        for who, x in self.people_in(q, "subsistence", people, 'It\'s the regular workdays of a police officer, full-time firefighter or full-time emergency medical worker. Like {"taxpayer": {"days": 230}}.').items():
            n = x.get("days") if isinstance(x, dict) else None
            if isinstance(n, bool) or not isinstance(n, int) or not 0 <= n <= 366:
                raise InputError(f"{KEY}.subsistence.{who}.days must be a number of days.")
            days += n
        L["s"] = days * data["subsistence_per_day"]
        L["t"] = sum(d["_born"].year >= year - 5 for d in deps) * data["dependent_exemption"]
        L["w"] = len(deps) * data["dependent_exemption"]
        cost = self.amount(q, "identity_protection", "It's what they paid for identity theft protection, if they filed a South Carolina return for a year from 1998 to 2012 or their details were on someone else's. Leave out anything taken off as a business cost.")
        L["u"] = min(cost, data["identity_protection"]["joint_or_dependents" if fd["status"] == "mfj" or deps else "one"])
        children = 0
        if deps:
            children = q.get("special_needs_adopted_children")
            if isinstance(children, bool) or not isinstance(children, int) or not 0 <= children <= len(deps):
                raise InputError(f"{KEY}.special_needs_adopted_children must be how many of the dependents were adopted with a special needs letter from the state's Department of Social Services. Enter 0 if none.")
        V = {"1": guard, "2": self.amount(q, "able_savings", f"It's what they put in a Palmetto ABLE account during {year}."), "3": children * data["special_needs_adoption"]}
        L["v"] = V["4"] = sum(V.values())
        return L, V, pay, {"days": days, "kinds": kinds, "lost": lost, "lost_military": lost_military}

    # ------------------------------------------------ the flat rate on business income

    def active_business(self, fd, q, data, notes):
        """The I-335, up to line 9. {} when there's nothing for it."""
        profits = [c["31"] for c in fd["sc"] or []]
        if sum(profits) <= 0:
            return {}, {}
        choice, r = q.get("active_business"), data["active_business"]
        if choice is None or choice is True or isinstance(choice, str) and choice != "safe_harbor":
            raise InputError(f"{KEY}.active_business is missing. South Carolina can tax business profit at a lower flat rate, apart from pay for their own work. Use \"safe_harbor\" to count half as pay, a dollar amount if they worked out the pay part themselves, or false to skip it.")
        if choice is False:
            return {}, {}
        half = sum(se["13"] for se in fd["se"].values())
        W = {"1": sum(profits), "2": half, "3": sum(profits) - half}
        if choice == "safe_harbor":
            if W["1"] > r["safe_harbor_income"]:
                notes.append(f"Their business profit is over ${r['safe_harbor_income']:,}, so South Carolina's safe harbor for the flat rate on Form I-335 isn't open to them. If they work out how much of the profit is pay for their own work (SC Revenue Ruling 08-2), put that in {KEY}.active_business. It could save tax.")
                return {}, {}
            pay = percent(sum(x for x in profits if x > 0) - half, r["safe_harbor_percent"])
        else:
            pay = dollars(money(choice, f"{KEY}.active_business"))
        B = {"1a": W["3"], "1c": W["3"], "3": W["3"], "4": pay, "5": W["3"] - pay}
        B["7"], B["9"] = B["5"], percent(B["5"], r["rate_percent"])
        return (W, B) if B["5"] > 0 else ({}, {})

    # ------------------------------------------------ credits

    def two_earners(self, ret, fd, pay, data, notes):
        """Line 12. Each spouse's pay and business, less the adjustments that belong to it."""
        if fd["status"] != "mfj":
            return 0
        earned = {}
        for who in fd["people"]:
            ira = dollars(money(((ret["adjustments"].get("ira") or {}).get(who) or {}).get("traditional")))        # the federal part stops unless all of it is deductible
            earned[who] = dollars(self.wages(fd, who)) - pay.get(who, 0) + sum(c["31"] for c in fd["sc"] or [] if c["owner"] == who) - fd["se"].get(who, {}).get("13", 0) - ira
        r = data["two_earners"]
        if fd["care"] and fd["care"]["taxable"]:
            notes.append("South Carolina's two wage earner credit here leaves out the taxed child care benefits. Counting them could add a few dollars.")
        return percent(min(r["most_income"], max(0, min(earned.values()))), r["percent"])

    def tuition(self, q, data, notes):
        """{form: lines} for each student, and what to write in the other boxes."""
        rows, r, out, facts = q.get("tuition"), data["tuition"], {}, {}
        if not isinstance(rows, list):
            raise InputError(f"{KEY}.tuition is missing. It's a list of students who finished high school and paid tuition at a South Carolina college, with one entry each. Use [] if none. references/states/sc.md shows it.")
        for i, x in enumerate(rows, 1):
            name = f"{KEY}.tuition #{i}"
            if not isinstance(x, dict) or not x.get("student") or not x.get("college"):
                raise InputError(f"{name} needs the student's name (student) and the college.")
        for form, (i, x) in zip(page_names(TUITION, [x["student"] for x in rows]), enumerate(rows, 1)):
            name = f"{KEY}.tuition #{i}"
            if not flag(x, "eligible", name):
                continue
            one, independent, aid = flag(x, "one_semester", name), flag(x, "independent_college", name), x.get("life_or_palmetto")
            if not isinstance(aid, list) or set(aid) - {"spring", "fall"}:
                raise InputError(f"{name}: life_or_palmetto is a list of the terms with a LIFE or Palmetto Fellows Scholarship: \"spring\", \"fall\", or [] if none.")
            paid = x.get("paid") if isinstance(x.get("paid"), dict) else {}
            if not paid or set(paid) - set(TERMS):
                raise InputError(f"{name}: paid is the tuition by term, like {{\"spring\": 3000, \"fall\": 3000}}. The terms are {', '.join(TERMS)}.")
            amounts = {t: dollars(money(paid.get(t), f"{name} paid.{t}")) for t in TERMS if t not in aid}
            T = {f"2 {t.title()}": n for t, n in amounts.items()}
            T["2 Total"] = sum(amounts.values())
            own = next((h for k, h in r["own_hours"].items() if k in str(x["college"]).lower()), None)
            hours = r["year_hours"]
            if one and own:
                hours = own["semester"] + (own["interim"] if amounts.get("interim") else 0)
            elif one or aid:
                hours = r["semester_hours"]
            if independent:
                T["3"] = dollars(D(r["independent_limit"]) * hours / r["year_hours"])
            T["4"] = min(T["2 Total"], T["3"]) if independent else T["2 Total"]
            T["5"] = dollars(money(self.needed(x, "scholarships", name, "It's scholarships and grants that paid for this tuition. Loans, a 529 plan, veterans' benefits and an employer's help don't count.")))
            T["6"] = max(0, T["4"] - T["5"])
            T["7"], T["8"] = percent(T["6"], r["percent"]), r["most"]
            others = money(self.needed(x, "paid_by_others", name, "It's the part of the tuition that somebody not on this return paid, such as the student."))
            whole = min(T["7"], T["8"])
            if others > T["2 Total"] + 1:
                raise InputError(f"{name}: paid_by_others is more than the tuition.")
            T["9"] = dollars(whole * max(D(0), T["2 Total"] - others) / T["2 Total"]) if T["2 Total"] else 0
            if aid and independent:
                notes.append(f"{x['student']}: the tuition limit for an independent college is cut in half here, because one term had a LIFE or Palmetto Fellows Scholarship. The state's form doesn't say how to do that.")
            if T["9"]:
                out[form], facts[form] = T, {**x, "share": T["9"] < whole}
        return out, facts

    def needed(self, x, key, name, why):
        if x.get(key) is None:
            raise InputError(f"{name}: {key} is missing. {why} Enter 0 if none.")
        return x[key]

    def refundable(self, fd, q, data, notes):
        """The I-360 for each teacher and the I-361 for each student."""
        out, most, late = {}, data["teacher_supplies"], day(data["teacher_claim_by"], "teacher_claim_by")
        spent = self.by_person(q, "teacher_supplies", list(fd["people"]), "It's what a South Carolina classroom teacher spent on supplies from July 1 to December 31, 2025. Leave out a teacher the school or state would pay back.")
        if spent and flag(q, "teacher_claim_in_time", KEY):
            for form, n in zip(page_names(TEACHER, [f"{fd['people'][who]['first']} {fd['people'][who]['last']}" for who in spent]), spent.values()):
                out[form] = {"3": n, "4": most, "5": min(n, most)}
        elif spent:
            notes.append(f"South Carolina's credit for teacher supplies had to be claimed by {late:%B} {late.day}, {late.year}, so this return leaves it out.")
        rows = q.get("parental_credit")
        if not isinstance(rows, list):
            raise InputError(f"{KEY}.parental_credit is missing. It's for parents with a Parental Refundable Credit Approval Notice from the state, one entry for each student. Use [] if none.")
        if any(not isinstance(x, dict) or not x.get("student") for x in rows):
            raise InputError(f"{KEY}.parental_credit: each entry needs the student's name (student).")
        for form, (i, x) in zip(page_names(PARENTAL, [x["student"] for x in rows]), enumerate(rows, 1)):
            name = f"{KEY}.parental_credit #{i}"
            why = {"tuition": "It's what they paid in 2025.", "grants": "It's grants from Exceptional SC for this student.", "approved": "It's the amount on the approval notice."}
            P = {line: dollars(money(self.needed(x, k, name, why[k]), f"{name} {k}")) for line, k in (("1", "tuition"), ("4", "grants"), ("6", "approved"))}
            P["2"] = data["parental_credit"]
            P["3"] = min(P["1"], P["2"])
            P["5"] = max(0, P["3"] - P["4"])
            P["7"] = min(P["5"], P["6"])
            if P["7"]:
                out[form] = P
        return out

    def other_credits(self, fd, q, L, data, notes):
        """SC1040TC and its schedules. All of these only lower the tax to zero."""
        F, status, r = fd["f1040"], fd["status"], data["home_insurance"]
        federal = fd["eic"]["27a"]
        nursing = percent(self.amount(q, "nursing_home", "It's what they paid for nursing care that a doctor certified, for themselves or someone else, in a home or in the community. Leave out what Medicaid or the VA paid."), data["nursing_home"]["percent"])
        course = flag(q, "premarital_course", KEY)
        N = {"1": self.amount(q, "home_insurance", "It's what they paid in 2025 to insure the home they live in."), "2": F["11a"], "5": r["most"],
             "7": self.amount(q, "home_insurance_carried_in", "It's line 11 of last year's Schedule TC-44. The state calls it the excess insurance premium credit.")}
        N["3"] = percent(max(0, N["2"]), r["percent_of_agi"])
        N["4"] = max(0, N["1"] - N["3"])
        N["6"] = min(N["4"], N["5"])
        N["8"] = N["6"] + N["7"]
        E = {"1": federal, "3": percent(federal, data["earned_income_percent"])}
        C = {"6": E["3"], "7": min(nursing, data["nursing_home"]["most"]), "8": data["premarital_course_each"] * (2 if status == "mfj" else 1) if course else 0}
        N["9"] = max(0, L["10"] - L["11"] - L["12"] - sum(C.values()))
        C["3"] = N["10"] = min(N["8"], N["9"])
        N["11"] = N["8"] - N["10"]
        if N["11"]:
            notes.append(f"${N['11']:,} of South Carolina's excess insurance premium credit is left over. They can use it in the next five years, so keep Schedule TC-44.")
        if not L["10"] or not sum(C.values()):
            return {}, {}, {}, N if N["8"] else {}
        C["16"], C["17"] = sum(C.values()), L["10"]
        C["18"] = min(C["16"], C["17"])
        return C, {"Credit": C["8"]} if C["8"] else {}, E if federal else {}, N if N["8"] else {}

    # ------------------------------------------------ SC1040

    def tax(self, L, B, data):
        """Lines 4 to 10, with the I-335 or without it."""
        T = dict(L, l=B.get("5", 0), **{"8": B.get("9", 0)})
        T["4"] = sum(T.get(k, 0) for k in SUBTRACTIONS)
        T["5"] = max(0, T["3"] - T["4"])
        T["6"] = income_tax(T["5"], data)
        T["10"] = T["6"] + T["8"]
        return T

    def compute(self, ret, fd, q, data, notes):
        F, status, year = fd["f1040"], fd["status"], ret["tax_year"]
        if str(q.get("county") or "").replace(" County", "") not in data["county_codes"]:
            raise InputError(f"{KEY}.county must be the South Carolina county they live in, like \"Richland\". The return asks for its code.")
        self.stop_on(q, taxed_by_another_state="Another state taxed some of their income, or they have a business or property in another state. The return needs lines this skill doesn't do yet.",
                     other_adjustments="Something they have needs an addition or subtraction on the South Carolina return that this skill doesn't do yet.",
                     other_credits="They have a South Carolina credit that this skill doesn't do yet.")
        a, E = self.law_differences(fd, data, notes)
        S, V, pay, facts = self.subtractions(ret, fd, q, data, notes)
        L = {**S, "1": max(0, F["15"]), "a": a, "e": E["5"]}
        L["d"] = dollars(sum((x for *_, x in self.other_bonds(ret, "It's the part from South Carolina and its towns, or from Puerto Rico, Guam and other US territories.")), D(0)))
        L["2"] = L["a"] + L["d"] + L["e"]
        L["3"] = L["1"] + L["2"]
        W, B = self.active_business(fd, q, data, notes)
        plain, flat = self.tax(L, {}, data), self.tax(L, B, data)
        if flat["10"] < plain["10"]:
            L = flat
        else:
            L, W, B = plain, {}, {}

        care, r = fd["care"], data["child_care"]
        if care:
            L["11"] = min(percent(care["lines"].get("6", 0), r["percent"]), r["one" if len(care["people"]) == 1 else "two_or_more"])
        L["11"], L["12"] = L.get("11", 0), self.two_earners(ret, fd, pay, data, notes)
        C, P, eitc, N = self.other_credits(fd, q, L, data, notes)
        L["13"] = C.get("18", 0)
        L["14"] = L["11"] + L["12"] + L["13"]
        L["15"] = max(0, L["10"] - L["14"])

        L["16"] = dollars(sum((tax for *_, tax in self.w2s(fd)), D(0)))
        L["20"] = self.withheld_on_1099s(ret)
        L["17"], L["18"] = self.estimated(ret) + self.last_years_credit(q, "It's line 27 of last year's SC1040."), self.extension(q)
        students, facts["students"] = self.tuition(q, data, notes)
        forms = self.refundable(fd, q, data, notes)
        L["21"] = sum(x["9"] for x in students.values())
        L["22c"] = sum(x["5"] for f, x in forms.items() if f.startswith(TEACHER))
        L["22d"] = sum(x["7"] for f, x in forms.items() if f.startswith(PARENTAL))
        L["22"] = L["22c"] + L["22d"]
        L["23"] = sum(L[k] for k in ("16", "17", "18", "20", "21", "22"))
        L["24"], L["25"] = max(0, L["23"] - L["15"]), max(0, L["15"] - L["23"])
        if q.get("use_tax") == "table":
            raise InputError(f"{KEY}.use_tax must be an amount. South Carolina has no table to estimate it. It's the state and county sales tax rate where they live, times what they bought without paying sales tax.")
        L["26"] = L["29"] = self.use_tax(q, 0, None)
        L["30"] = max(0, L["24"] - L["29"])
        L["31"] = L["34"] = max(0, L["25"] + L["29"] - L["24"])

        self.say(fd, L, data, year, notes)
        sheets = {FORM: L, LINE_E: E if E["5"] else {}, LINE_V: V if V["4"] else {}, CREDITS: C, PREMARITAL: P, INSURANCE: N, EITC: eitc, BUSINESS_1: W, BUSINESS: B, **students, **forms}
        labels = {f: LABELS[f.partition(", ")[0]] for f in sheets}
        always = {FORM: ALWAYS, INSURANCE: ("9", "10"), CREDITS: ("16", "17", "18")}
        # Forms with a page for each person need a link of their own, next to the others.
        links = data["blank_forms"]
        data["blank_forms"] = {name: url for form, url in links.items() for name in [f for f in sheets if f.partition(", ")[0] == form] or [form]}
        cover = [("Federal taxable income (line 1)", L["1"])]
        cover += [(name, x) for name, x in (("Additions (line 2)", L["2"]), ("Subtractions (line 4)", -L["4"])) if x]
        cover += [("South Carolina income subject to tax (line 5)", L["5"]), ("South Carolina tax (line 10)", L["10"])]
        cover += [(name, x) for name, x in (("Credits (line 14)", -min(L["10"], L["14"])), ("South Carolina tax withheld (lines 16 and 20)", L["16"] + L["20"]), ("Other payments (lines 17 and 18)", L["17"] + L["18"]),
                                            ("Refundable credits (lines 21 and 22)", L["21"] + L["22"]), ("Use tax (line 26)", L["26"])) if x]
        return {"refund": L["30"], "owed": L["34"], "cover": cover, "sheets": line_sheets(labels, sheets, always), "L": L, "facts": facts}

    def withheld_on_1099s(self, ret):
        """The return has one line for both spouses, so a joint account is fine here."""
        if any(money(x.get(f"{KEY}_withheld")) for x in ret["ssa_1099"]):
            raise InputError(f"South Carolina tax isn't withheld from Social Security. Check {KEY}_withheld on the SSA-1099.")
        return dollars(sum((money(x.get(f"{KEY}_withheld"), f"{section} #{i} {KEY}_withheld") for section in ("interest", "dividends", "retirement_income", "unemployment") for i, x in enumerate(ret[section], 1)), D(0)))

    def say(self, fd, L, data, year, notes):
        if L["15"] - L["16"] - L["20"] >= data["underpayment_note_from"]:
            notes.append(f"South Carolina may charge a penalty for paying too little during {year}. Line 33 is left out, and the state can send a bill. Form SC2210 works it out.")
        if 0 < L["30"] < data["no_refund_under"]:
            notes.append(f"South Carolina doesn't send a refund under ${data['no_refund_under']} unless they ask for it.")
        if fd["hsa"]:
            notes.append(f"South Carolina doesn't follow the {year} federal law that lets a health plan with free telehealth go with an HSA. If their plan paid for telehealth before the deductible in {year}, ask the state about the HSA deduction.")

    # ------------------------------------------------ paper

    def fill_in(self, ret, fd, st):
        L, sheets, facts, people, q = st["L"], st["sheets"], st["facts"], fd["people"], ret[KEY]
        county, year = str(q["county"]).replace(" County", ""), ret["tax_year"]
        out = ["Write in whole dollars. The cents are already printed as 00.",
               "Write the Social Security number at the top of pages 2 and 3, and on every other form.",
               f"Page 1, county code: {st['data']['county_codes'][county]} ({county}).",
               f"Page 1, filing status: {STATUS[fd['status']]}."]
        if L["18"]:
            out.append("Page 1: check the Extension box.")
        old = sum(p["_born"].year <= year - 65 for p in people.values())
        young = sum(d["_born"].year >= year - 5 for d in fd["deps"])
        out.append(f"Page 1, the three counts: dependents: {len(fd['deps'])}. Under age 6: {young}. Taxpayers 65 or older: {old}.")
        out += [f"Page 1, dependent {i}: {d['first']} {d['last']}, {d['relationship']}, {d['_born']:%m/%d/%Y}, and the Social Security number." for i, d in enumerate(fd["deps"], 1)]
        for form, line in ((LINE_E, "e"), (LINE_V, "v")):
            if form in sheets:
                out.append(f"Line {line} needs a sheet to mail with the return. Write: \"Line {line}: " + "; ".join(f"{label} ${n:,}" for label, n in list(sheets[form].values())[:-1]) + f". Total ${L[line]:,}.\"")
        if L["j"]:
            out.append("Line j, type: " + ", ".join(dict.fromkeys(VOLUNTEERS[k] for k in facts["kinds"].values())) + ".")
        for n, (who, p) in enumerate(people.items(), 1):
            for line in (f"p-{n}", f"p-{n + 3}", f"q-{n}"):
                if L[line]:
                    out.append(f"Line {line}, date of birth: {p['_born']:%m/%d/%Y}.")
        if facts["lost"]:
            out.append("Line p-3, date of birth of the deceased spouse: " + ", ".join(f"{born:%m/%d/%Y}" for _, born, *_ in facts["lost"]) + ".")
        if len(facts["lost"]) > 1:
            out.append("Line p-3 has more than one late spouse, so add a sheet: " + "; ".join(f"born {born:%m/%d/%Y}, received ${got:,}, deduction ${off:,}" for _, born, got, off in facts["lost"]) + ".")
        if facts["lost_military"]:
            out.append("Line p-6, date of birth of the deceased spouse: " + ", ".join(f"{born:%m/%d/%Y}" for born in facts["lost_military"]) + ".")
        if L["s"]:
            out.append(f"Line s: {facts['days']} days.")
        if not L["26"]:
            out.append("Line 26: check the box that says no use tax is due.")
        if CREDITS in sheets:
            out.append("SC1040TC, lines 6 to 8: write the credit's name and its code. Both are in the list below.")
        undated = [f for f in (PREMARITAL, INSURANCE, EITC) if f in sheets]
        if undated:
            out.append(f"{', '.join(undated)}: write {year} for the year at the top.")
        if BUSINESS in sheets and q.get("active_business") == "safe_harbor":
            out.append("I-335, line 4: check the Safe Harbor box.")
        if PREMARITAL in sheets:
            out.append("TC-32, questions 1 to 6: Yes. If one of them is No, they can't take this credit.")
        if EITC in sheets:
            out.append("TC-60, questions A and B: Yes.")
        if any(f.startswith(TEACHER) for f in sheets):
            out.append("I-360, question 1: Yes. Question 2: No.")
        for form, x in facts["students"].items():
            out.append(f"{form}: answer the eligibility questions, and fill in the high school, {x['college']}, the dates and the credit hours for each term on line 1. Did you pay the tuition: Yes." +
                       (" Line 9 is your share of the credit, because someone else paid part of the tuition. Write that next to it." if x["share"] else ""))
        return out

    def forms(self, ret, fd, st, private, folder):
        """The state wants the whole federal return with Schedules A, C and D, and with these forms of its own."""
        sheets = st["sheets"]
        return [(FEDERAL_COPY, None)] if fd["itemized"] or fd["sc"] or fd["sd"] or CREDITS in sheets or BUSINESS in sheets or any(f.startswith(TUITION) for f in sheets) else []

    def filing(self, ret, fd, st, private):
        L, sheets, facts, owed, data, year = st["L"], st["sheets"], st["facts"], st["owed"], st["data"], ret["tax_year"]
        write = [("Write by hand in black ink.", "Fill in every page of the SC1040, even one with little on it.")]
        if st["refund"]:
            write.append(("For the refund, page 3, line 35:", "check Direct Deposit and fill in line 37, or check Paper Check."))
        attach = [("Attach every W-2 and 1099 that shows South Carolina tax", "to the front of the return.")]
        extra = [(LINE_E in sheets, "the sheet for line e"), (LINE_V in sheets, "the sheet for line v"),
                 (L["g"], "the doctor's statement about the disability"), (set(facts["kinds"].values()) & {"reserve_police", "dnr_deputy", "state_guard"}, "Form I-332 for the volunteer deduction"),
                 (set(facts["kinds"].values()) & {"firefighter", "rescue_squad", "hazmat", "constable"}, "the volunteer certificate or training record"),
                 (ret[KEY].get("special_needs_adopted_children") and fd["deps"], "the special needs letter from the Department of Social Services"), (len(facts["lost"]) > 1, "the sheet for line p-3")]
        extra = [text for yes, text in extra if yes]
        if extra:
            attach.append(("Also attach", "; ".join(extra) + ". The list of numbers says what to write on the sheets. Put your name and Social Security number on each one."))
        out = {
            "sign": "Form SC1040, page 3", "ssn_where": "They go on every page.", "fill_in": self.fill_in(ret, fd, st), "write": write, "attach": attach,
            "stack": "The W-2s go on the front." + (" So does the check." if owed else ""),
            "pay": f"Pay at dor.sc.gov/pay, or make a check out to SCDOR and write your name, Social Security number and \"{year} SC1040\" on it. Payment is due April 15, {year + 1}, even though everyone has until October 15, {year + 1} to file. After April 15 it adds interest and penalties. "
                   "Line 32 is for those, and this packet leaves it out.",
            "address": data["mail"]["payment" if owed else "refund"],
        }
        if owed >= data["must_pay_online_from"]:
            out["warning"] = f"South Carolina makes people who owe ${data['must_pay_online_from']:,} or more file and pay electronically. Don't mail this return. Use the numbers to file online, and pay at dor.sc.gov/pay."
        return out
