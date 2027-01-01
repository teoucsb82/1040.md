"""Kansas, full-year residents: Form K-40 with Schedule S, Kansas Schedule A, Schedule K-91 and the K-40V voucher.

The state wants its own preprinted forms, or ones from software it has approved, and no copies (booklet, page 4). The PDFs on its site are marked as samples.
So the packet lists what to write on each line."""
from datetime import date
from decimal import Decimal as D

from common import InputError, by_status, dollars, flag, money
from states.base import FEDERAL_COPY, State, line_sheets, part_of, percent

KEY = "kansas"
FORM, S_FORM, A_FORM, TEACHER, VOUCHER = "Form K-40", "Kansas Schedule S", "Kansas Schedule A", "Schedule K-91", "Form K-40V"
KINDS = {"federal": "A14", "railroad": "A14", "kansas_public": "A14", "kpers_rollover": "A11", "kpers_withdrawn": "A25", "federal_rollover": None, "other": None}
PART = {"kpers_rollover": "It's the part that came from a KPERS lump sum they rolled over, with what it earned.", "kpers_withdrawn": "It's the part that was their own KPERS contributions."}
STATUS = {"single": "Single", "mfj": "Married filing joint", "hoh": "Head of household", "qss": "Head of household. Kansas has no box for a qualifying surviving spouse, and its booklet says to check this one"}
PHONE = "785-368-8222"

LABELS = {
    FORM: {
        "Couple": "Page 1, exemptions: married filing joint, how many", "Couple amount": "Page 1, exemptions: married filing joint, amount", "One": "Page 1, exemptions: single or head of household, how many",
        "One amount": "Page 1, exemptions: single or head of household, amount", "Head amount": "Page 1, exemptions: extra amount for head of household", "Family": "Page 1, exemptions: dependents, how many",
        "Family amount": "Page 1, exemptions: dependents, amount", "Newborns": "Page 1, exemptions: children born this tax year, how many", "Newborns amount": "Page 1, exemptions: children born this tax year, amount",
        "Stillborn": "Page 1, exemptions: stillborn children, how many", "Stillborn amount": "Page 1, exemptions: stillborn children, amount", "Veterans": "Page 1, exemptions: disabled veterans, how many",
        "Veterans amount": "Page 1, exemptions: disabled veterans, amount", "Total": "Page 1: Total Kansas Exemptions", "Total amount": "Page 1: Total Kansas Exemption Amount",
        "1": "Federal adjusted gross income", "2": "Modifications, from Schedule S, line A27", "3": "Kansas adjusted gross income", "4": "Standard or itemized deductions", "5": "Exemption allowance, from page 1", "6": "Total deductions",
        "7": "Taxable income", "8": "Tax", "12": "Total income tax", "14": "Credit for child and dependent care", "15": "Other credits, from Schedule K-91", "16": "Line 12 minus lines 14 and 15", "17": "Earned income tax credit", "18": "Total tax balance",
        "19": "Kansas income tax withheld", "20": "Estimated tax paid, with last year's credit", "21": "Paid with Kansas extension", "22": "Refundable part of the earned income tax credit", "27": "Total refundable credits", "28": "Underpayment",
        "32": "Amount you owe", "33": "Overpayment", "34": "Credit forward to next year", "43": "Refund"},
    S_FORM: {"A1": "Other states' bond interest", "A2": "Contributions to KPERS", "A9": "Total additions", "A10": "Social Security benefits", "A11": "KPERS lump sum that was rolled over", "A12": "Interest on US government obligations",
             "A13": "State or local income tax refund", "A14": "Retirement benefits Kansas doesn't tax", "A16": "Contributions to a 529 plan", "A17": "Armed forces recruitment, sign-up or retention bonus", "A21": "Contributions to an ABLE account",
             "A25": "Other subtractions: KPERS contributions taken out", "A26": "Total subtractions", "A27": "Net modification"},
    A_FORM: {"1": "Medical and dental expenses", "2": "Federal adjusted gross income", "3": "Line 2 times 7.5%", "4": "Medical and dental expenses allowed", "5": "Real estate taxes", "6": "Personal property taxes", "7": "Total taxes",
             "8a": "Mortgage interest and points on Form 1098", "8c": "Points not on Form 1098", "9": "Total interest", "10": "Gifts by cash or check", "11": "Gifts other than by cash or check", "13": "Total gifts", "14": "Total Kansas itemized deductions"},
    TEACHER: {"1": "What you spent on supplies", "2": "Your credit", "3": "What your spouse spent on supplies", "4": "Your spouse's credit", "5": "Total credit available", "6": "Tax left after every other credit", "7": "Credit allowed"},
    VOUCHER: {"Amount": "Payment amount"},
}
ALWAYS = {FORM: ("1", "3", "4", "5", "6", "7", "8", "12", "16", "18", "27"), S_FORM: ("A27",)}       # written even when they're zero


def income_tax(taxable, status, data):
    """Line 8. The printed table taxes the middle of each row at the exact rates. The worksheet above it rounds the amount it takes away."""
    t = data["tax"]["table"]
    if taxable > t["to"]:
        w = by_status(data["tax"]["worksheet"], status)
        return dollars(D(taxable) * D(str(w["percent"])) / 100 - w["less"])
    if taxable < t["starts_at"]:
        return 0
    low = t["starts_at"] if taxable <= t["row"] else (taxable - 1) // t["row"] * t["row"] + 1
    middle, r = D(low + -(-taxable // t["row"]) * t["row"]) / 2, by_status(t, status)
    if taxable <= r["low_to"]:
        return percent(middle, r["low_percent"])
    return dollars(middle * D(str(r["high_percent"])) / 100 - D(str(r["less"])))


class Kansas(State):
    CODE, NAME, KEY, AGENCY = "KS", "Kansas", KEY, "Kansas Department of Revenue"
    PRINTS = False
    BY_HAND = True
    WHY_NO_FORMS = "Kansas only takes its own preprinted forms or ones from software it has approved"
    WANTS_EMPLOYER_IDS = False
    OPTIONAL = ("extension_payment", "stillborn_certificates")

    # ------------------------------------------------ page 1

    def exemptions(self, fd, q, status, data, notes):
        r, X = data["exemption"], {}
        veterans, still = q.get("disabled_veterans"), q.get("stillborn_certificates") or 0
        if not isinstance(veterans, list) or set(veterans) - set(fd["people"]) or len(set(veterans)) < len(veterans):
            raise InputError(f"{KEY}.disabled_veterans must be a list of who has 100% permanent disability pay from the VA for active service, with an honorable discharge: [\"taxpayer\"], [\"spouse\"], both, or [] if none.")
        if isinstance(still, bool) or not isinstance(still, int) or still < 0:
            raise InputError(f"{KEY}.stillborn_certificates must be a number.")
        if status == "mfj":
            X["Couple"], X["Couple amount"] = 2, r["mfj"]
        else:
            X["One"], X["One amount"] = 1, r["other"]
        if status == "hoh":
            X["Head amount"] = r["each_more"]
        if status == "qss":
            notes.append(f"Kansas: the form gives ${r['each_more']:,} more to anyone who checks Head of Household. Its booklet tells a qualifying surviving spouse to check that box, but the law (K.S.A. 79-32,121) only gives the extra to a federal head of household. "
                         f"This return leaves it out. Ask the state at {PHONE} if they'd like to claim it.")
        for name, n in (("Family", len(fd["deps"])), ("Newborns", sum(d["_born"].year == data["year"] for d in fd["deps"])), ("Stillborn", still), ("Veterans", len(veterans))):
            X[name], X[f"{name} amount"] = n, n * r["each_more"]
        X["Total"] = sum(x for k, x in X.items() if not k.endswith("amount"))
        X["Total amount"] = sum(x for k, x in X.items() if k.endswith("amount"))
        return X

    # ------------------------------------------------ Schedule S

    def retirement(self, ret, F, notes):
        S = {"A11": 0, "A14": 0, "A25": 0}
        for x, name, taxed in self.taxed_retirement(ret, F):
            kind = x.get("kansas_kind")
            if kind not in KINDS:
                raise InputError(f"{name}: kansas_kind must be one of {', '.join(KINDS)}. references/states/ks.md says which.")
            if kind in PART:
                S[KINDS[kind]] += dollars(part_of(x, "kansas_part", name, taxed, PART[kind]))
            elif KINDS[kind]:
                S[KINDS[kind]] += taxed
            if kind == "federal_rollover":
                notes.append(f"Kansas: ${taxed:,} came from an account that holds rolled-over federal retirement money. Kansas doesn't tax federal retirement benefits, but its booklet doesn't say if that's still true after a rollover, so this return taxes it. "
                             f"Ask the state at {PHONE}. If it's exempt, they can file an amended return.")
        return S

    def benefits(self, ret, F):
        """(Social Security, railroad retirement) out of what the federal return taxes. Kansas taxes neither, but they go on different lines."""
        if not F["6b"]:
            return 0, 0
        got = {True: D(0), False: D(0)}
        for i, x in enumerate(ret["ssa_1099"], 1):
            got[flag(x, "kansas_railroad", f"ssa_1099 #{i}")] += money(x["box5"])
        railroad = dollars(F["6b"] * got[True] / (got[True] + got[False]))
        return F["6b"] - railroad, railroad

    def savings(self, q, status, data, notes):
        """Lines A16 and A21. The limit is for each beneficiary."""
        limit, totals = by_status(data["savings_limit"], status), {}
        for key, what in (("college_savings", "a 529 plan"), ("able_savings", "an ABLE account")):
            rows = q.get(key)
            if not isinstance(rows, list) or not all(isinstance(x, dict) for x in rows):
                raise InputError(f"{KEY}.{key} must be a list of what they put in {what}, like [{{\"beneficiary\": \"Ana\", \"amount\": 1200}}], or [] if none.")
            totals[key] = {}
            for i, x in enumerate(rows, 1):
                who = " ".join(str(x.get("beneficiary") or "").lower().split())
                if not who or x.get("amount") is None:
                    raise InputError(f"{KEY}.{key} #{i} needs beneficiary and amount.")
                totals[key][who] = totals[key].get(who, D(0)) + money(x["amount"], f"{KEY}.{key} #{i} amount")
        college = {who: min(x, limit) for who, x in totals["college_savings"].items()}
        able = {who: min(x, limit - college.get(who, 0)) for who, x in totals["able_savings"].items()}
        if any(able[who] < min(x, limit) for who, x in totals["able_savings"].items()):
            notes.append(f"Kansas: someone has both a 529 plan and an ABLE account. The law can be read as one limit of ${limit:,} for both together, so this return stops there. Ask the state at {PHONE} if each account gets its own limit.")
        return dollars(sum(college.values(), D(0))), dollars(sum(able.values(), D(0)))

    def schedule_s(self, ret, fd, q, status, data, notes):
        F, S = fd["f1040"], dict.fromkeys(LABELS[S_FORM], 0)
        S["A1"] = dollars(sum((x for *_, x in self.other_bonds(ret, "It's the part from Kansas and its cities, counties and schools, or from Puerto Rico, Guam or the US Virgin Islands.")), D(0)))
        S["A2"] = sum(self.by_person(q, "public_pension_contributions", fd["people"], "It's what came out of their pay for KPERS, the Kansas police and firemen's plan or the judges' plan, usually in box 14 of the W-2.").values())
        S["A9"] = S["A1"] + S["A2"]
        S.update(self.retirement(ret, F, notes))
        S["A10"], railroad = self.benefits(ret, F)
        S["A14"] += railroad
        S["A12"] = self.government_interest(fd, q)
        S["A13"] = (fd["s1"] or {}).get("1", 0)
        S["A16"], S["A21"] = self.savings(q, status, data, notes)
        S["A17"] = self.amount(q, "military_bonus", "It's a bonus for joining or staying in the armed forces, or student loans they repaid, if it's in box 1 of the W-2.")
        if S["A17"] > F["1a"]:
            raise InputError(f"{KEY}.military_bonus is more than all the wages.")
        S["A26"] = sum(S[k] for k in ("A10", "A11", "A12", "A13", "A14", "A16", "A17", "A21", "A25"))
        S["A27"] = S["A9"] - S["A26"]
        if not S["A2"] and any(here > money(w["box1"]) for w, here, _ in self.w2s(fd)):
            notes.append("Kansas: a W-2 shows more Kansas wages than federal wages. That often means KPERS contributions, which Kansas taxes. Check box 14.")
        return S

    # ------------------------------------------------ deductions

    def standard_deduction(self, fd, status, data):
        boxes = sum((p["_born"] < date.fromisoformat(fd["data"]["born_before_for_65"])) + bool(p.get("blind")) for p in fd["people"].values())
        return data["standard_deduction"][status] + boxes * data["extra_standard_deduction"][status]

    def schedule_a(self, fd, q, data):
        """No limit on property tax, and no income or sales tax."""
        if not flag(q, "all_deductions_listed", KEY):
            raise InputError(f"{KEY}.all_deductions_listed is false. Kansas's standard deduction is small, so many people itemize there when they don't on the federal return. Add every medical bill, property tax, mortgage interest and gift to itemized_deductions first.")
        f, agi = fd["sa"], fd["f1040"]["11a"]
        A = {"1": f["1"], "5": f["5b"], "6": f["5c"], "8a": f["8a"], "8c": f["8c"], "10": f["11"], "11": f["12"]}
        A["2"], A["3"] = (agi, percent(max(0, agi), data["medical_floor_percent"])) if A["1"] else (0, 0)
        A["4"] = max(0, A["1"] - A["3"])
        A["7"], A["9"], A["13"] = A["5"] + A["6"], A["8a"] + A["8c"], A["10"] + A["11"]
        A["14"] = A["4"] + A["7"] + A["9"] + A["13"]
        return A

    # ------------------------------------------------ credits

    def teachers(self, fd, q, data, left, eic, notes):
        """Schedule K-91. left is the tax after child care, eic the earned income credit that still has to come off."""
        spent = self.by_person(q, "teacher_supplies", fd["people"], "It's what a public or private school teacher who lives in Kansas spent on school and classroom supplies this year.")
        if not spent:
            return {}
        K, most = {"1": spent.get("taxpayer", 0), "3": spent.get("spouse", 0)}, data["teacher_supplies_limit"]
        K["2"], K["4"] = min(K["1"], most), min(K["3"], most)
        K["5"], K["6"] = K["2"] + K["4"], max(0, left - eic)
        K["7"] = min(K["5"], K["6"])
        if K["7"] < min(K["5"], left):
            notes.append("Kansas: Schedule K-91 limits the teacher credit to the tax left after every other credit. This return counts the earned income credit as one of them, which makes the teacher credit smaller.")
        return K

    def property_tax_refunds(self, fd, q, agi, data, notes):
        """Three claims that aren't part of the K-40. Household income can only be the same as Kansas income or more, so this rules out nobody who fits."""
        r = data["property_tax_refunds"]
        if agi > r["senior_or_veteran"]["income"]:
            return
        x = q.get("owned_home")
        if not isinstance(x, bool):
            raise InputError(f"{KEY}.owned_home must be true or false. Did they own the home they lived in and live in Kansas all year? Kansas has property tax refunds that are separate from this return.")
        if not x:
            return
        claims, born = [], min(p["_born"] for p in fd["people"].values()).isoformat()
        h, low, sr = r["homestead"], r["low_income_senior"], r["senior_or_veteran"]
        if agi <= h["income"]:
            claims.append(f"Form K-40H: up to ${h['most']}, for household income up to ${h['income']:,}. They must have been born before {h['born_before'][:4]}, or blind, disabled or a disabled veteran all year, or have a dependent child under {h['child_under']} who lived there all year.")
        if agi <= low["income"] and born < low["born_before"]:
            claims.append(f"Form K-40PT: {low['percent']}% of the property tax, for people 65 or older with household income up to ${low['income']:,}.")
        claims.append(f"Form K-40SVR: the rise in property tax since their first year in the program, for household income up to ${sr['income']:,}. It's for people who were 65 or older all year, disabled veterans, and some surviving spouses.")
        notes.append(f"Kansas may also refund part of their property tax. That's a separate claim, this skill doesn't work it out, and a household can only file one claim. The home can't be worth more than ${r['home_value']:,}. The ones that could fit: "
                     + " ".join(claims) + f" The claim was due {r['due']}. Kansas may take a late one for up to {r['late_years']} years if there's good cause, like illness. Enclose an explanation. Homestead WebFile on ksrevenue.gov is free.")

    # ------------------------------------------------ Form K-40

    def compute(self, ret, fd, q, data, notes):
        F, status = fd["f1040"], fd["status"]
        self.stop_on(q, taxed_by_another_state="Another state or a city outside Kansas taxed some of their income, so the return needs line 13 and a copy of that return. This skill doesn't do that yet.",
                     moved_to_rural_zone="They may qualify for the Rural Opportunity Zone credit, which can take away the whole Kansas tax. It has to be filed electronically with Schedule K-89, and this skill doesn't do that.",
                     other_adjustments="Something they have needs a line of Kansas Schedule S that this skill doesn't do yet.",
                     other_credits="They have a Kansas credit that this skill doesn't do yet.")
        L = dict.fromkeys(LABELS[FORM], 0)
        X, S, A = self.exemptions(fd, q, status, data, notes), self.schedule_s(ret, fd, q, status, data, notes), self.schedule_a(fd, q, data)
        L.update(X)
        L["1"], L["2"] = F["11a"], S["A27"]
        L["3"] = L["1"] + L["2"]
        standard = self.standard_deduction(fd, status, data)
        if A["14"] <= standard:
            A = {}
        L["4"], L["5"] = A.get("14", standard), X["Total amount"]
        L["6"] = L["4"] + L["5"]
        L["7"] = max(0, L["3"] - L["6"])
        L["8"] = L["12"] = income_tax(L["7"], status, data)
        L["14"] = min(L["12"], percent((fd["s3"] or {}).get("2", 0), data["child_care_percent"]))
        left, eic = L["12"] - L["14"], percent(F["27a"], data["earned_income_credit_percent"])
        K = self.teachers(fd, q, data, left, eic, notes)
        L["15"] = K.get("7", 0)
        L["16"] = left - L["15"]
        L["17"] = min(eic, L["16"])
        L["22"], L["18"] = eic - L["17"], L["16"] - L["17"]
        L["19"] = dollars(sum(self.withheld(ret, fd).values()))
        L["20"], L["21"] = self.estimated(ret) + self.last_years_credit(q, "It's line 34 of last year's Form K-40."), self.extension(q)
        L["27"] = L["19"] + L["20"] + L["21"] + L["22"]
        L["28"] = L["32"] = max(0, L["18"] - L["27"])
        L["33"] = max(0, L["27"] - L["18"])
        small = data["smallest_payment"]
        if L["33"] < small:
            L["34"] = L["33"]
        L["43"] = L["33"] - L["34"]
        if L["34"]:
            notes.append(f"Kansas doesn't refund less than ${small}, so the ${L['34']} they overpaid goes on line 34. Remember to claim it on next year's Kansas return.")

        if bool(A) != bool(fd["itemized"]):
            notes.append("Kansas: they itemize there and take the standard deduction on the federal return. That's allowed." if A else "Kansas: they itemize on the federal return and take the standard deduction there. That's allowed.")
        r = data["underpayment"]
        if L["18"] - L["19"] - L["22"] >= r["from"] and (L["19"] + L["20"]) * 100 < L["18"] * r["paid_percent"]:
            notes.append("Kansas may charge a penalty for paying too little during the year. Line 31 is left out, and the state sends a bill if there's any. There's none if what they paid is at least last year's tax. Schedule K-210 works it out.")
        notes.append("Kansas: tax on things bought without sales tax has no line on the K-40. If they owe any, it goes on Form CT-10U, on ksrevenue.gov.")
        self.property_tax_refunds(fd, q, L["3"], data, notes)

        V = {"Amount": L["32"]} if L["32"] >= small else {}
        values = {FORM: L, S_FORM: S if S["A9"] or S["A26"] else {}, A_FORM: A, TEACHER: K if K.get("7") else {}, VOUCHER: V}
        cover = [("Federal adjusted gross income (line 1)", L["1"])]
        cover += [("Kansas additions and subtractions (line 2)", L["2"])] if L["2"] else []
        cover += [("Kansas adjusted gross income (line 3)", L["3"]), ("Deductions and exemptions (line 6)", L["6"]), ("Tax (line 8)", L["8"])]
        cover += [(name, x) for name, x in (("Child care credit (line 14)", -L["14"]), ("Teacher supplies credit (line 15)", -L["15"]), ("Earned income tax credit (lines 17 and 22)", -(L["17"] + L["22"])), ("Kansas tax withheld (line 19)", L["19"]),
                                            ("Other payments (lines 20 and 21)", L["20"] + L["21"]), ("Carried to next year (line 34)", L["34"])) if x]
        st = {"refund": L["43"], "owed": L["32"], "cover": cover, "sheets": line_sheets(LABELS, values, ALWAYS), "L": L, "S": S, "A": A, "K91": K,
              "pay_note": f"A balance of less than ${small} doesn't have to be paid. " if 0 < L["32"] < small else ""}
        return dict(st, fill_in=self.fill_in(ret, fd, st))

    # ------------------------------------------------ paper

    def forms(self, ret, fd, st, private, folder):
        """Page 10: only a return with an address outside Kansas needs the federal one."""
        return [] if ret["address"]["state"] == self.CODE else [(FEDERAL_COPY, None)]

    def fill_in(self, ret, fd, st):
        year, sheets, people = ret["tax_year"], st["sheets"], fd["people"]
        four = " and ".join("".join(c for c in p["last"].upper() if c.isalpha())[:4] for p in people.values())
        out = [("Write in whole dollars.", "Next to a number below zero, shade the box with the minus sign."),
               f"Every form: your names, and the first four letters of each last name in capitals ({four}). Write the Social Security numbers by hand.",
               f"Form K-40, top of page 1: your address and phone, plus the school district number and county abbreviation for where you lived on December 31, {year}. The list is at ksrevenue.gov/pdf/SchoolDistricts.pdf.",
               f"Form K-40, page 1, filing status: {STATUS[fd['status']]}.",
               "Form K-40, page 1, residency status: Resident."]
        out += [f"Form K-40, page 1, dependents: {d['first']} {d['last']}, {d['_born'].strftime('%m%d%Y')}, {d['relationship']}, and the Social Security number." for d in fd["deps"]]
        if A_FORM in sheets and fd["itemized"]:
            out.append("Kansas Schedule A: check the box that says you itemized on your federal return.")
        if TEACHER in sheets:
            out.append(f"Schedule K-91: the tax year is January 1 to December 31, {year}. Write the name of the school where each teacher taught.")
        return out

    def filing(self, ret, fd, st, private):
        owed, vouch = st["owed"], VOUCHER in st["sheets"]
        return {
            "sign": "Form K-40, page 2", "ssn_where": "They go on every form.", "fill_in": st["fill_in"],
            "warning": f"Kansas wants its own preprinted forms, not a copy. Order them now, at {PHONE}, because they come by mail.",
            "forms_step": ("Order the forms from the state.", f"Call {PHONE}. The ones on its website are only good for practice, apart from Schedule K-91, which you can print."),
            "write": [("Use black ink.", "Write clearly and stay inside the boxes.")],
            "attach": [("Don't send W-2s or 1099s.", "Keep them, because the state may ask."),
                       ("Send a copy of your federal return,", "because your address isn't in Kansas.") if ret["address"]["state"] != self.CODE else ("Don't send your federal return.", "Kansas only wants it when the address is outside Kansas.")],
            "stack": "Don't staple or clip anything. Put the pages in the envelope loose." + (" The check and Form K-40V go in loose too." if vouch else ""),
            "pay": st["pay_note"] + (f"You can pay online at ksrevenue.gov, or call {PHONE}. To pay by mail, make a check out to \"Kansas Income Tax\". Write the last four digits of your Social Security number and your phone number on it, and send it with Form K-40V. "
                                     "After the due date the state adds interest and a penalty of 1% a month. Lines 29 and 30 are for those, and this packet leaves them out."),
            "address": st["data"]["mail"],
            "online": "WebFile is easier than paper. It's the state's free site, at ksrevenue.gov, for people who filed a Kansas return in the last three years. You can type these same numbers there, and it can pay a refund into your bank account. "
                      "A paper return gets a check, and takes about 16 weeks.",
        }
