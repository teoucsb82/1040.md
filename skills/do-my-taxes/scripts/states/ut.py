"""Utah, full-year residents: Form TC-40 with TC-40A and TC-40W."""
from datetime import date
from decimal import Decimal as D

from common import InputError, Unsupported, by_status, dollars, flag, money
from names import given, surname
from states.base import State, line_sheets, percent

KEY = "utah"
STATUS = {"single": "1", "mfj": "2", "hoh": "4", "qss": "5"}
KINDS = ("military", "railroad", "other")
LABELS = {
    "Form TC-40": {"2a": "Dependents 16 or younger", "2b": "Other dependents", "2c": "Dependents born this year", "2d": "Dependents that count", "4": "Federal adjusted gross income", "5": "Additions to income", "6": "Total income",
                   "7": "State tax refund in federal income", "8": "Subtractions from income", "9": "Utah taxable income", "10": "Utah tax before credits", "11": "Utah personal exemption", "12": "Federal standard or itemized deductions",
                   "13": "Exemption and deductions", "14": "State income tax in itemized deductions", "15": "Exemption and deductions that count", "16": "Taxpayer credit before phase-out", "17": "Where the phase-out starts",
                   "18": "Income over that", "19": "Phase-out", "20": "Taxpayer tax credit", "22": "Utah income tax", "23": "Utah income tax", "24": "Credits from TC-40A, Part 3", "25": "Tax after those credits",
                   "26": "Credits from TC-40A, Part 4", "27": "Tax after all credits", "31": "Use tax", "32": "Total tax", "33": "Utah tax withheld", "34": "Utah tax paid ahead", "38": "Total payments", "39": "Tax due",
                   "41": "Amount you owe", "42": "Refund"},
    "Form TC-40A": {"57": "Interest from other states' bonds", "71": "US government interest", "78": "Railroad retirement", "18": "Retirement credit", "20": "my529 credit", "23": "Health benefit plan credit",
                    "AH": "Social Security benefits credit", "AJ": "Military retirement credit", "AM": "Earned income tax credit", "AT": "Child tax credit", "01": "At-home parent credit", "63": "ABLE program credit"},
}
ALWAYS = ("4", "6", "9", "10", "12", "13", "15", "16", "17", "18", "19", "20", "22", "23", "25", "27", "32")      # the booklet says to enter 0 on these, not to leave them blank

MAPS = {
    "tc-40": {"ssn": "40 Your SSN", "first": "40 Your first name", "last": "40 Your last name", "resident": "40 Residency 1", "sp_ssn": "40 Spouse SSN", "sp_first": "40 Spouse first name", "sp_last": "40 Spouse last name",
              "sp_resident": "40 Residency 2", "street": "40 Address 1", "phone": "40 Telephone number", "city": "40 City", "state": "40 State", "zip": "40 Zip code", "status": "40 Filing status", "2a": "40 Exemption a", "2b": "40 Exemption b",
              "2c": "40 Exemption total c", "2d": "40 Exemption total d", "fund": "40 election you", "sp_fund": "40 election spouse", "exempt": "40 Line 21 Check box/Yes", "routing": "40 Line 45 routing", "account": "40 Line 45 Account number",
              "checking": "40 Line 45 Checking/Yes", "savings": "40 Line 45 Savings/Yes", **{str(n): f"40 Line {n}" for n in (*range(4, 21), *range(22, 28), 31, 32, 33, 34, 38, 39, 41, 42)}},
    "tc-40a": {"ssn": "40A Your SSN", "last": "40A Your last name", **{f"{who}{x}": f"40A pt 3 {box} {x}" for who, box in (("", "TP"), ("sp_", "SP")) for x in ("MM", "DD", "YY")},
               **{f"{part}{n}_code": f"40A Part {part} Line {n} {'Code' if part == '1' else 'code'}" for part in "1234" for n in range(1, 6)},
               **{f"{part}{n}": f"40A Part {part} Line {n} amount" for part in "1234" for n in range(1, 7)}},
    "tc-40w": {"ssn": "40W Your SSN", "last": "40W Your last name", "total": "40W Total UT withheld",
               **{f"{n}_{k}": f"40W {name} {box}" for n, name in enumerate(("One", "Two", "Three", "Four"))
                  for k, box in {"ein": "Employer ID Line 1", "id": "UT withhold ID Line 2", "ssn": "Employee SSN line 5", "1099": "line 4/Yes", "income": "line 6", "tax": "line 7",
                                 **{f"row{i}": f"Employer name and address Line 3-{i}" for i in (1, 2, 3, 4)}}.items()}},
    "tc-547": {"year": "Period 2", "name": "Primary 2", "ssn": "primary_SSN 2", "sp_name": "secondary 2", "sp_ssn": "Secondary_SSN 2", "street": "Address 2", "city": "City 2", "state": "State 2", "zip": "ZIP 2", "amount": "Amount"},
}


def over(income, start):
    return max(0, income - start)


def taxpayer_credit(deductions, income, status, data):
    """Lines 16 to 20. deductions is line 15 and income is line 9."""
    r = data["taxpayer_credit"]
    L = {"16": percent(deductions, r["percent"]), "17": r["from"][status]}
    L["18"] = over(income, L["17"])
    L["19"] = percent(L["18"], r["phase_out_percent"])
    L["20"] = max(0, L["16"] - L["19"])
    return L


def phased_out(most, income, status, r):
    return max(0, most - percent(over(income, by_status(r["from"], status)), r["phase_out_percent"]))


def retirement_credit(people, income, status, data):
    """Code 18, for the people who were born early enough."""
    r = data["retirement_credit"]
    return phased_out(people * r["each"], income, status, r)


def social_security_credit(benefits, income, status, data):
    """Code AH. benefits is the part the federal return taxes."""
    r = data["social_security_credit"]
    return phased_out(percent(benefits, r["percent"]), income, status, r)


def child_credit(children, income, status, data):
    """Code AT."""
    r = data["child_credit"]
    return phased_out(children * r["each"], income, status, r)


def health_credit(paid, status, dependents, data):
    """Code 23. paid is line 7 of the worksheet."""
    r = data["health_credit"]
    return min(percent(paid, r["percent"]), r["most_with_dependents"] if dependents else by_status(r["most"], status))


class Utah(State):
    CODE, NAME, KEY, AGENCY = "UT", "Utah", KEY, "Utah State Tax Commission"
    MAPS = MAPS
    WRITE = staticmethod(str)
    OPTIONAL = ("extension_payment", "election_fund", "at_home_parent")

    def income(self, ret, fd, q, data):
        """TC-40A, Parts 1 and 2, and the retirement income that has its own credit: ({code: amount}, {code: amount}, taxed Social Security, {person: military pay})."""
        F, railroad, military = fd["f1040"], 0, {}
        for x, name, taxed in self.taxed_retirement(ret, F):
            kind = x.get("utah_kind")
            if kind not in KINDS:
                raise InputError(f"{name}: utah_kind is missing. Say what it is: military for retired pay from the armed forces, or a survivor's part of it, railroad for railroad retirement, or other.")
            railroad += taxed if kind == "railroad" else 0
            if kind == "military":
                who = x.get("owner") or "taxpayer"
                military[who] = military.get(who, 0) + taxed
        benefits = F["6b"]
        if benefits:
            blue = {flag(x, "utah_railroad", f"ssa_1099 #{i}") for i, x in enumerate(ret["ssa_1099"], 1)}
            if len(blue) > 1:
                raise Unsupported("Utah treats railroad retirement and Social Security differently, and they have both. This skill can't split the taxable part between them yet.")
            if blue == {True}:
                railroad, benefits = railroad + benefits, 0
        bonds = self.other_bonds(ret, "It's the part from Utah and its cities, counties and districts, a US territory, or a state with no income tax or one that doesn't tax Utah's bonds, and from any bond bought before 2003.")
        added = {"57": dollars(sum((x for *_, x in bonds), D(0)))}
        taken = {"71": self.government_interest(fd, q), "78": railroad}
        return {k: x for k, x in added.items() if x}, {k: x for k, x in taken.items() if x}, benefits, military

    def health(self, fd, q, data):
        """The premiums that count for code 23."""
        h = q.get("health_insurance")
        if not isinstance(h, dict):
            raise InputError(f"{KEY}.health_insurance is missing. If they paid for their own health insurance or Medicare, and neither spouse could get it through a job or an old job, use "
                             "{\"paid\": 5000, \"claimed_last_year\": false}. Use {} if not.")
        if not h:
            return 0
        paid = self.amount(h, "health_insurance.paid", "It's what they paid for health insurance themselves, after tax.")
        if flag(h, "claimed_last_year", f"{KEY}.health_insurance"):
            paid += self.amount(h, "health_insurance.repaid_last_year", "It's line 2 of last year's federal Schedule 2.")
            paid -= self.amount(h, "health_insurance.credit_last_year", "It's line 9 of last year's federal Schedule 3.")
        deducted = fd["sa"].get("4", 0) if fd["itemized"] else 0
        if deducted:
            inside = self.amount(h, "health_insurance.in_medical_expenses", "It's the part of those premiums that's also in medical_expenses. Utah doesn't count what the federal return deducts.")
            paid -= min(inside, deducted)
        return max(0, paid)

    def part_3(self, ret, fd, q, L, A, benefits, military, data, notes):
        """The credits that come off first: ({code: amount}, who claims code 18)."""
        F, deps, status, C = fd["f1040"], fd["deps"], fd["status"], {}
        own = -A["1"].get("57", 0) + F["2a"]          # the worksheets take out code 57 and put back all tax-exempt interest
        C["20"] = self.amount(q, "my529_credit", "It's the credit printed on Form TC-675H from my529: box 1A, or box 1B on a joint return.")
        C["23"] = health_credit(self.health(fd, q, data), status, len(deps), data)
        wages = dollars(sum((wages for _, wages, _ in self.w2s(fd)), D(0)))
        C["AM"] = min(percent(F["27a"], data["earned_income_percent"]), wages)
        small = [d for d in deps if ret["tax_year"] - d["_born"].year <= data["child_credit"]["oldest"]]
        children = sum(d["_credit"] == "child" for d in small)
        C["AT"] = child_credit(children, L["6"] + own, status, data)
        if child_credit(len(small), L["6"] + own, status, data) != C["AT"]:
            raise Unsupported("They have a dependent 5 or younger who doesn't get the federal child tax credit. Utah's booklet and its law don't clearly agree on whether that child gets Utah's credit. The Tax Commission can say: 801-297-2200.")
        benefit = {"AH": social_security_credit(benefits, L["9"] + own, status, data), "AJ": sum(percent(x, data["military_percent"]) for x in military.values())}
        early = [who for who, p in fd["people"].items() if p["_born"] <= date.fromisoformat(data["retirement_credit"]["born_by"])]
        older = retirement_credit(len(early), L["6"] + own, status, data)
        left = max(0, L["22"] - sum(C.values()))
        if older and (min(older, left) > min(sum(benefit.values()), left) or not any(benefit.values())):
            C["18"] = older
        else:
            C.update(benefit)
        if older and any(benefit.values()):
            notes.append(f"Utah gives people born in {data['retirement_credit']['born_by'][:4]} or earlier a retirement credit, or the credits for Social Security and military pensions, but not both. "
                         f"This return uses {'the retirement credit' if '18' in C else 'the others'}, which costs them the least.")
        C = {k: C[k] for k in LABELS["Form TC-40A"] if C.get(k)}
        if len(C) > 5:
            raise Unsupported("They can claim more than five credits in Part 3 of Form TC-40A, and it has five lines. This skill can't use a second page yet.")
        return C, early if "18" in C else []

    def part_4(self, ret, fd, q, L, data, notes):
        """The credits that come off next."""
        C, r = {"63": percent(self.amount(q, "able_contributions", "It's what they put into a Utah resident's ABLE account."), data["able_percent"])}, data["at_home_parent"]
        pay = {who: self.wages(fd, who) + sum(c["7"] for c in fd["sc"] or [] if c["owner"] == who) for who in fd["people"]}
        if L["4"] <= r["agi"] and any(x <= r["own_pay"] for x in pay.values()) and L["25"]:
            babies = [d for d in fd["deps"] if d["_born"] >= date.fromisoformat(r["born_from"])]
            unclear = [d["first"] for d in fd["deps"] if date.fromisoformat(r["unclear_from"]) <= d["_born"] < date.fromisoformat(r["born_from"])]
            if babies and flag(q, "at_home_parent", KEY):
                C["01"] = len(babies) * r["each"]
            if unclear:
                notes.append(f"Utah's at-home parent credit is ${r['each']} for a child 12 months or younger at the end of the year. The booklet doesn't say if {' and '.join(unclear)}, who turned one that December, still counts, so it isn't on this return. "
                             "If a parent with little pay of their own took care of the child at home full time, ask the Tax Commission: 801-297-2200.")
        return {k: C[k] for k in LABELS["Form TC-40A"] if C.get(k)}

    def tax(self, fd, L, out, dependents, status, data):
        """Lines 11 to 22, with this much state income tax taken out of the deductions."""
        x = {"11": dependents * data["exemption"]["each"], "12": fd["f1040"]["12e"], "14": out}
        x["13"] = x["11"] + x["12"]
        x["15"] = x["13"] - out
        x.update(taxpayer_credit(x["15"], L["9"], status, data))
        x["22"] = max(0, L["10"] - x["20"])
        return x

    def compute(self, ret, fd, q, data, notes):
        F, deps, status, people = fd["f1040"], fd["deps"], fd["status"], fd["people"]
        self.stop_on(q, other_adjustments="They have income that Utah adds or takes out in its own way, on Form TC-40A. This skill can't work it out yet.",
                     other_credits="They have a Utah credit that this skill can't work out yet, so the return would leave out money.")
        slips = self.withholding(ret, fd)
        added, taken, benefits, military = self.income(ret, fd, q, data)
        A = {"1": added, "2": taken}
        young = [d for d in deps if ret["tax_year"] - d["_born"].year <= data["exemption"]["young_age"]]
        L = {"2a": len(young), "2b": len(deps) - len(young), "2c": sum(d["_born"].year == ret["tax_year"] for d in young), "4": F["11a"], "5": sum(added.values()), "7": (fd["s1"] or {}).get("1", 0), "8": sum(taken.values())}
        L["2d"] = L["2a"] + L["2b"] + L["2c"]
        L["6"] = L["4"] + L["5"]
        L["9"] = L["6"] - L["7"] - L["8"]
        L["10"] = max(0, percent(L["9"], data["rate_percent"]))
        standard = data["no_tax_under"][status]
        if fd["claimed"]:
            standard = min(standard, fd["dependent_deduction_base"])
        exempt = L["4"] - standard - (fd["s1a"] or {}).get("37", 0) <= 0
        sa = fd["sa"] if fd["itemized"] and not fd["sa"]["5a_sales"] else None
        L.update(self.tax(fd, L, max(0, sa["5e"] - sa["5b"] - sa["5c"]) if sa else 0, L["2d"], status, data))
        if exempt:
            L["22"] = 0
        elif sa and self.tax(fd, L, min(sa["5a"], data["taxpayer_credit"]["income_tax_in_law"]), L["2d"], status, data)["22"] != L["22"]:
            raise Unsupported(f"They itemize, and Utah's 2025 law and its form disagree about how much state income tax to take out of the deductions. The law stops at ${data['taxpayer_credit']['income_tax_in_law']:,} and the form uses what the federal return "
                              "deducted. Here that changes the tax. Ask the Tax Commission before filing: 801-297-2200.")
        elif deps and not fd["s8812"]["12_yes"] and self.tax(fd, L, L["14"], 0, status, data)["22"] != L["22"]:
            raise Unsupported("Utah's exemption is for dependents who get a federal child or dependent credit, and their income is too high for that credit. Utah's booklet doesn't say what to do then.")
        L["23"] = L["22"]
        A["3"], claiming = self.part_3(ret, fd, q, L, A, benefits, military, data, notes) if L["22"] else ({}, [])
        L["24"] = sum(A["3"].values())
        L["25"] = max(0, L["23"] - L["24"])
        A["4"] = self.part_4(ret, fd, q, L, data, notes) if L["22"] else {}
        L["26"] = sum(A["4"].values())
        L["27"] = max(0, L["25"] - L["26"])
        L["31"] = self.bought_without_tax(q)
        L["32"] = L["27"] + L["31"]
        L["33"] = sum(x["tax"] for x in slips)
        L["34"] = self.estimated(ret) + self.extension(q) + self.last_years_credit(q)
        L["38"] = L["33"] + L["34"]
        L["39"] = L["41"] = max(0, L["32"] - L["38"])
        L["42"] = max(0, L["38"] - L["32"])
        self.renters(ret, fd, data, notes)
        cover = [("Utah taxable income", L["9"]), ("Utah tax before other credits", L["22"]), ("Other Utah credits", L["22"] - L["27"])] + [("Use tax", L["31"])] * bool(L["31"]) + [("Utah tax withheld and paid ahead", L["38"])]
        sheets = line_sheets(LABELS, {"Form TC-40": L, "Form TC-40A": {k: x for part in A.values() for k, x in part.items()}}, {"Form TC-40": ALWAYS})
        return {"refund": L["42"], "owed": L["41"], "cover": cover, "sheets": sheets, "L": L, "A": A, "exempt": exempt, "claiming_18": claiming, "slips": slips, "fund": self.election_fund(q, people, L, status, data)}

    def bought_without_tax(self, q):
        """Utah has no table to estimate it from."""
        if q.get("use_tax") in (None, "table"):
            raise InputError(f"{KEY}.use_tax is missing. It's tax on things bought without sales tax. Utah has no estimate for people without records, so work it out with them: see references/states/ut.md. Enter 0 if none.")
        return dollars(money(q["use_tax"], f"{KEY}.use_tax"))

    def election_fund(self, q, people, L, status, data):
        r = data["election_fund"]
        chosen = {who: str(x).upper() for who, x in self.people_in(dict({"election_fund": {}}, **q), "election_fund", people, "It's the letter of a party, or N for none.").items()}
        if set(chosen.values()) - set(r["parties"]):
            raise InputError(f"{KEY}.election_fund is the letter of a party, or N for none: {', '.join(r['parties'])}.")
        return {who: chosen.get(who, "N") if L["27"] >= by_status(r["from"], status) else "N" for who in people}

    def renters(self, ret, fd, data, notes):
        """The renter refund is a separate application, so say it's there."""
        r, F = data["renter_refund"], fd["f1040"]
        if (fd["status"] == "qss" or any(ret["tax_year"] - p["_born"].year >= r["age"] for p in fd["people"].values())) and F["11a"] - F["6b"] + F["6a"] + F["2a"] <= r["income"]:
            notes.append(f"Utah may pay back part of their rent. It's for people {r['age']} or older, and widows and widowers of any age, who rented in Utah all year with household income of ${r['income']:,} or less. It isn't part of this return. "
                         f"They apply on Form TC-90CB by {r['apply_by']}. Homeowners ask their county for Form TC-90H instead, by September 1.")

    def withholding(self, ret, fd):
        """Each W-2 and 1099 with Utah tax on it, for Form TC-40W. Tax is rounded on each one, because the form adds them up."""
        out = []
        for w, wages, tax in self.w2s(fd):
            if dollars(tax):
                number = next((r.get("utah_withholding_id") for r in w["state"] if r.get("state") == self.CODE and r.get("utah_withholding_id")), "")
                out.append({"w2": w, "who": w["owner"], "name": w["employer"], "address": w.get("employer_address"), "id": number, "income": dollars(wages), "tax": dollars(tax)})
        sections = {"INT": "interest", "DIV": "dividends", "R": "retirement_income", "G": "unemployment"}
        entries = {kind: [x for x in ret.get(section) or [] if money(x.get(f"{KEY}_withheld"))] for kind, section in sections.items()}
        for kind, who, payer, income, held in self.payers(ret, fd["people"]):
            x = entries[kind].pop(0)
            if dollars(held):
                out.append({"w2": None, "who": who, "name": payer, "address": x.get("payer_address"), "id": x.get("utah_withholding_id") or "", "income": income, "tax": dollars(held)})
        return out

    # ------------------------------------------------ paper

    def forms(self, ret, fd, st, private, folder):
        L, A, people, a = st["L"], st["A"], fd["people"], ret["address"]
        you, sp = people["taxpayer"], people.get("spouse")
        top = {"ssn": private.get("taxpayer_ssn"), "last": surname(you)}
        home = {"street": f"{a['street']} {a['apt'] if str(a['apt'])[0] == '#' else 'Apt ' + str(a['apt'])}" if a.get("apt") else a["street"], "city": a["city"], "state": a["state"], "zip": a["zip"].replace("-", "")}
        v = {**top, **home, **{k: x for k, x in L.items() if x or k in ALWAYS}, "first": given(you), "resident": "Y", "phone": "".join(c for c in str(you.get("phone") or "") if c.isdigit())[-10:], "status": STATUS[fd["status"]],
             "exempt": st["exempt"], "fund": st["fund"]["taxpayer"]}
        if sp:
            v.update({"sp_ssn": private.get("spouse_ssn"), "sp_first": given(sp), "sp_last": surname(sp), "sp_resident": "Y", "sp_fund": st["fund"]["spouse"]})
        if st["refund"]:
            v.update({k: x for k, x in self.bank_values(private).items() if k != "deposit"})
        out = [("Form TC-40", self.fill(folder, st, "tc-40", v)[:2])]           # Utah says to leave out page 3 when it's blank
        if any(A.values()):
            v = dict(top)
            for part, rows in A.items():
                for n, (code, x) in enumerate(rows.items(), 1):
                    v.update({f"{part}{n}_code": code, f"{part}{n}": x})
                if rows:
                    v[f"{part}6"] = sum(rows.values())
            for who in st["claiming_18"]:
                v.update({("sp_" if who == "spouse" else "") + k: people[who]["_born"].strftime(f) for k, f in (("MM", "%m"), ("DD", "%d"), ("YY", "%y"))})
            out.append(("Form TC-40A", self.fill(folder, st, "tc-40a", v)[:1]))
        for at in range(0, len(st["slips"]), 4):
            v = dict(top, total=None if at else L["33"])
            for n, x in enumerate(st["slips"][at:at + 4]):
                street, _, city = str(x["address"] or "").partition(",")
                v.update({f"{n}_ein": self.employer_id(fd, private, x["w2"]).replace("-", "") if x["w2"] else "", f"{n}_id": x["id"], f"{n}_row1": x["name"], f"{n}_row2": street.strip(), f"{n}_row3": city.strip(),
                          f"{n}_1099": not x["w2"], f"{n}_ssn": private.get(f"{x['who']}_ssn"), f"{n}_income": x["income"], f"{n}_tax": x["tax"]})
            out.append(("Form TC-40W", self.fill(folder, st, "tc-40w", v)[:1]))
        if st["owed"]:
            v = {**top, **home, "year": f"12/31/{ret['tax_year']}", "name": f"{given(you)} {surname(you)}", "amount": st["owed"]}
            del v["last"]
            if sp:
                v.update({"sp_name": f"{given(sp)} {surname(sp)}", "sp_ssn": private.get("spouse_ssn")})
            out.append(("Form TC-547", self.fill(folder, st, "tc-547", v)))
        return out

    def filing(self, ret, fd, st, private):
        write, slips = [], st["slips"]
        for need, words in ((lambda x: not (x["w2"] and self.employer_id(fd, private, x["w2"])), "federal tax number on line 1 of Form TC-40W. It's box b on a W-2."),
                            (lambda x: not x["id"], "Utah withholding number on line 2 of Form TC-40W. It's box 15 on a W-2: 11 digits and then WTH. If it isn't there, ask them for it, because Utah may not count the tax without it."),
                            (lambda x: not x["address"], "address on line 3 of Form TC-40W.")):
            if any(need(x) for x in slips):
                write.append(("Write in each employer's or payer's", words))
        used = [name for name, on in (("Form TC-40A", any(st["A"].values())), ("Form TC-40W", bool(slips))) if on]
        places = f"at the top of both pages of Form TC-40{'' if not used else ' and of ' + ' and '.join(used)}" + (", and on line 5 for each employer or payer" if slips else "") + (", and on the coupon" if st["owed"] else "")
        return {"sign": "Form TC-40, page 2", "ssn_where": f"They go {places}. Write only the digits, without dashes.", "bank_where": "on Form TC-40 page 2, line 44" if st["refund"] else "", "write": write,
                "attach": ["Don't send W-2s, 1099s, the federal return or worksheets. Utah doesn't want them with the return. Keep them with your records."],
                "print": "Use plain white letter paper and black ink, one side only.",
                "stack": "Don't use staples. Form TC-40 has a page 3, but Utah says to leave it out when it's blank, and yours is.",
                "pay": "Pay online at tap.utah.gov, and leave out Form TC-547. Or make a check out to \"Utah State Tax Commission\" and write your name, address, daytime phone number and "
                       f"\"{ret['tax_year']} TC-40\" on it. Tear off the check stub. Cut the coupon off the bottom of Form TC-547 and put it in the envelope with the check, without staples.",
                "address": st["data"]["mail"]["payment" if st["owed"] else "refund"],
                "online": "You can file this return online for free at tap.utah.gov. Utah says a refund from a paper return takes at least 90 days."}
