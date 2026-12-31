"""California, full-year residents: Form 540 with Schedule CA (540) and forms FTB 3506 and 3805P."""
from datetime import date
from decimal import ROUND_HALF_UP, Decimal as D

import credits
from common import InputError, Unsupported, by_status, dollars, flag, money
from names import anyone_ssn, full_name, provider_id, ssn, surname
from pdfkit import lines
from states.base import FEDERAL_COPY, SCHEDULE_A_COPY, State

KEY = "california"
LABELS = {"7": "Personal exemption", "8": "Blind exemption", "9": "Senior exemption", "10": "Dependent exemptions", "11": "Exemption amount",
          "12": "State wages", "13": "Federal AGI", "14": "Subtractions from Schedule CA", "15": "Line 13 minus line 14",
          "17": "California AGI", "18": "Standard or itemized deduction", "19": "Taxable income", "31": "Tax", "32": "Exemption credits",
          "33": "Tax after exemption credits", "35": "Tax", "40": "Child care credit (FTB 3506)", "46": "Renter's credit", "47": "Total credits", "48": "Tax after credits", "63": "Other taxes: early withdrawals (FTB 3805P)", "16": "Additions from Schedule CA",
          "64": "Total tax", "71": "California tax withheld", "72": "Estimated payments", "78": "Total payments", "91": "Use tax",
          "93": "Payments balance", "94": "Use tax balance", "95": "Payments after penalty", "97": "Overpaid tax", "99": "Overpaid tax available",
          "100": "Tax due", "111": "Amount you owe", "114": "Total amount due", "115": "Refund"}


def table_tax(income, status, ca):
    """2025 California Tax Table up to $100,000, Tax Rate Schedules above it."""
    if income <= ca["tax_table_up_to"]:
        if income <= 50:
            return 0
        amount = D((income + 49) // 100 * 100)      # rows run 51-150, 151-250, ...
        if income > 99950:
            amount = D(99975)                       # the last row is 99,951-100,000
    else:
        amount = D(income)
    start, base, rate = [r for r in ca["brackets"][status] if amount > r[0]][-1]
    return dollars(D(base) + ((amount - start) * D(rate) / 100).quantize(D("0.01"), ROUND_HALF_UP))


def itemize(sa, agi, status, std, ca, hsa_medical=0):
    """Schedule CA (540), Part II. California takes back the state income tax and lifts the federal cap. Bills a health savings account paid count too."""
    names = ("1", "2", "3", "4", "5a", "5b", "5c", "5d", "5e", "7", "8a", "8c", "8e", "10", "11", "12", "14", "17")
    L = {k: sa[k] for k in names if k in sa}
    L["5a_B"] = L["5e_B"] = L["7_B"] = L["17_B"] = sa["5a"]
    L["5e_C"] = L["7_C"] = L["17_C"] = sa["5d"] - sa["5e"]
    if hsa_medical:
        floor = dollars(D(max(0, agi)) * D(ca["medical_floor_percent"]) / 100)
        L["4_C"] = max(0, sa["1"] + hsa_medical - floor) - sa.get("4", 0)
        L["17_C"] += L["4_C"]
    L["18"] = L["26"] = L["28"] = L["17"] - L["17_B"] + L["17_C"]
    limit, cut = ca["itemized_limit"], 0
    if agi > limit[status]:
        base = L["28"] - sa.get("4", 0)
        if base > 0:
            cut = dollars(min(D(base) * limit["most"] / 100, D(agi - limit[status]) * limit["rate"] / 100))
    L["29"] = L["28"] - cut
    L["30"] = max(L["29"], std)
    return L


def check_amt(L, part2, sa, agi, status, ca):
    """Schedule P (540), only to see whether it would add tax."""
    a = ca["amt"]
    if part2:
        add = min(sa.get("4", 0) + part2.get("4_C", 0), dollars(D(max(0, agi)) * D(a["medical_percent"]) / 100)) + sa["5b"] + sa["5c"]
        add -= part2["28"] - part2["29"]
    else:
        add = L["18"]
    income = L["17"] - L["18"] + add
    exempt = by_status(a["exemption"], status)
    exempt = max(D(0), exempt - D(max(0, income - by_status(a["phaseout"], status))) * a["phaseout_rate"] / 100)
    if dollars(max(D(0), income - exempt) * a["rate"] / 100) > L["31"]:
        raise Unsupported("This return may owe California's alternative minimum tax (Schedule P), which this skill doesn't fill in.")


def care_credit(ret, fd, ca, agi):
    """Form FTB 3506. It starts from the federal numbers, but the federal tax limit doesn't apply."""
    x, F, q = fd["care"], fd["f1040"], ret[KEY]
    percent = next((p for top, p in ca["care_percent"] if agi <= top), 0)
    if not percent or not x["people"] or not x["lines"]["6"]:
        return None
    if not flag(q, "all_care_in_california", KEY):
        raise Unsupported("California only counts care given in California, so the costs have to be split, which this skill doesn't do.")
    if len(x["providers"]) > 2:
        raise Unsupported("More than two care providers needs an extra sheet with form FTB 3506.")
    for i, p in enumerate(x["providers"], 1):
        for k, why in (("phone", "phone number"), ("care_address", "address where the care was given, not a PO box")):
            if not p.get(k):
                raise InputError(f"care provider #{i}: {k} is missing. California wants the {why}.")
        if p.get("kind") not in ("person", "organization"):
            raise InputError(f"care provider #{i}: kind must be person or organization.")
    custody = [p.get("custody_percent") for p in x["people"]]
    if any(c is not None and (isinstance(c, bool) or not isinstance(c, (int, float)) or not 50 < c <= 100) for c in custody):
        raise Unsupported("California gives no child care credit to a parent with 50% or less custody.")
    other = q.get("other_household_money")
    if not isinstance(other, list):
        raise InputError("california.other_household_money is missing. California asks what else supported the home, such as child support or public assistance. "
                         "Use [{\"source\": \"Child support\", \"amount\": 0}], or [] if nothing.")
    s1 = fd["s1"] or {}
    funds = [(n, a) for n, a in (("Interest", F["2b"] + F["2a"]), ("Dividends", F["3b"]), ("Pensions and IRAs", F["4b"] + F["5b"]), ("Social Security", F["6a"]),
                                 ("Unemployment", s1.get("7", 0))) if a]
    funds += [(str(o.get("source") or "Other"), dollars(money(o.get("amount"), "california.other_household_money"))) for o in other]
    if len(funds) > 6:
        raise Unsupported("California's child care form has room for six kinds of other money.")
    f = x["lines"]
    L = {k: f[k] for k in "3456"}
    L["7"] = f"{credits.care_rate(agi, fd['status'], ca['care_rates'])}"
    L["8"] = dollars(D(L["6"]) * int(L["7"]) / 100)
    L["9"], L["10"] = str(percent), dollars(D(L["8"]) * percent / 100)
    L["12"] = L["10"]
    if "12" in f:       # benefits from work: the same steps with other line numbers
        L.update({ours: f[theirs] for ours, theirs in (("13", "12"), ("14", "13"), ("15", "14"), ("16", "15"), ("17", "16"), ("18", "17"), ("19", "18"), ("20", "19"), ("21", "20"),
                                                      ("22", "21"), ("24", "23"), ("25", "24"), ("26", "25"), ("27", "26"), ("28", "27"), ("29", "28"), ("30", "29"),
                                                      ("31", "30"), ("32", "31"), ("33", "31"))})
    L["funds"] = funds
    return L


# ---------------------------------------------------------------- the PDFs' own names for each box

def _c(n):
    return f"540_form_{n}"


F540 = {
    "first": _c(1003), "mi": _c(1004), "last": _c(1005), "suffix": _c(1006), "ssn": _c(1007), "sp_first": _c(1008),
    "sp_mi": _c(1009), "sp_last": _c(1010), "sp_suffix": _c(1011), "sp_ssn": _c(1012), "street": _c(1015), "apt": _c(1016),
    "city": _c(1018), "state": _c(1019), "zip": _c(1020), "dob": _c(1024), "sp_dob": _c(1025), "county": _c(1028),
    "same_address": _c("1029 CB") + "/Yes", "single": _c("1036 RB") + "/1", "mfj": _c("1036 RB") + "/2",
    "hoh": _c("1036 RB") + "/4", "qss": _c("1036 RB") + "/5", "qss_year": _c(1038), "6": _c("1040 CB") + "/Yes",
    "7n": _c(1041), "7": _c(1042), "8n": _c(1043), "8": _c(1044), "9n": _c(1045), "9": _c(1046),
    "page_name": _c(2001), "page_ssn": _c(2002),
    "10n": _c(2015), "10": _c(2016), "11": _c(2017), "12": _c(2018), "13": _c(2019), "14": _c(2020), "15": _c(2021),
    "16": _c(2022), "17": _c(2023), "18": _c(2024), "19": _c(2025), "31_table": _c("2026 CB") + "/Yes",
    "31_schedule": _c("2027 CB") + "/Yes", "31": _c(2030), "32": _c(2031), "33": _c(2032), "35": _c(2036),
    "40": _c(2037), "46": _c(3004), "47": _c(3005), "48": _c(3006), "63": _c(3009), "64": _c(3010), "71": _c(3011), "72": _c(3012), "78": _c(3018),
    "91": _c(3019), "no_use_tax": _c("3020 RB") + "/0", "coverage": _c("3021 CB") + "/Yes",
    "93": _c(3023), "94": _c(3024), "95": _c(3025), "97": _c(3027), "99": _c(4004), "100": _c(4005),
    "111": _c(5002), "114": _c(5006), "115": _c(5007), "routing": _c(5008), "checking": _c("5009A CB") + "/Yes",
    "savings": _c("5009B CB") + "/Yes", "account": _c(5010), "deposit": _c(5011), "email": _c(6002), "phone": _c(6003),
    "designee_no": _c("6008 RB") + "/1",
}
for _i in range(3):
    F540.update({f"dep{_i}_{k}": _c(2003 + 4 * _i + j) for j, k in enumerate(("first", "last", "ssn", "rel"))})


def _s(n):
    return f"540ca_form - {n}"


F540CA = {
    "name": _s(1000), "ssn": _s(1001), "1a": _s(1002), "1z": _s(1027), "2b": _s(1031), "2b_B": _s(1032),
    "3a": _s(1034), "3b": _s(1035), "7a": _s(1049), "10": _s(3007), "10_B": _s(3008), "b3": _s(1056), "8v": _s(2034), "9a": _s(3001), "15": _s(3019), "26": _s(4029), "27": _s(4032), "27_B": _s(4033),
}

F540CA.update({_k: _s(_n) for _k, _n in (
    ("1h_what", 1023), ("1h_C", 1025), ("1z_C", 1029), ("2a", 1030), ("2b_C", 1033), ("3b_C", 1037), ("4a", 1038), ("4b", 1039), ("5a", 1042), ("5b", 1043), ("5b_B", 1044), ("6a", 1046),
    ("6b", 1047), ("6b_B", 1048), ("s1", 1052), ("s1_B", 1053), ("s7", 1068), ("s7_B", 1069), ("8f", 2012), ("8f_B", 2013), ("9a_B", 3002), ("10_C", 3009),
    ("11", 3010), ("11_B", 3011), ("13", 3015), ("13_B", 3016), ("20", 3029), ("21", 3032), ("26_B", 4030), ("27_C", 4034))})

# Schedule CA Part II, itemized deductions. B is the subtraction column and C is the addition column.
F540CA["itemized_only_here"] = _s("5000 CB") + "/Yes"
F540CA.update({f"p2_{_k}": _s(_n) for _k, _n in (
    ("1", 5001), ("2", 5002), ("3", 5003), ("4", 5004), ("4_C", 5005), ("5a", 5006), ("5a_B", 5007), ("5b", 5008), ("5c", 5009), ("5d", 5010),
    ("5e", 5011), ("5e_B", 5012), ("5e_C", 5013), ("7", 5018), ("7_B", 5019), ("7_C", 5020), ("8a", 5021), ("8c", 5025), ("8e", 5027),
    ("10", 5033), ("11", 6001), ("12", 6004), ("14", 6010), ("17", 6019), ("17_B", 6020), ("17_C", 6021), ("18", 6022),
    ("26", 6031), ("28", 6034), ("29", 6035), ("30", 6036))})

F540CA["1e"] = _s(1014)


def _t(n):
    return f"3506 - {n}"


F3506 = {"name": _t(1000), "ssn": _t(1001), **{str(_n): _t(1046 + _n) for _n in range(3, 13)}}
F3506.update({str(_n): _t(1988 + _n) for _n in range(13, 34)})
F3506.update({f"fund{_i}_{_k}": _t(1002 + 2 * _i + _j) for _i in range(6) for _j, _k in enumerate(("what", "amt"))})
for _i, (_person, _org) in enumerate(((0, 1), (1, 0))):
    F3506.update({f"p{_i}_{_k}": _t(1014 + 7 * _i + _j) for _j, _k in ((0, "name"), (1, "address"), (2, "phone"), (4, "id"), (5, "care_address"), (6, "paid"))})
    F3506.update({f"p{_i}_person": _t(f"{1017 + 7 * _i} RB") + f"/{_person}", f"p{_i}_organization": _t(f"{1017 + 7 * _i} RB") + f"/{_org}"})
for _i, _n in enumerate(((1028, 1029, 1030, 1031, "1032 CB", 1033, 1034), (1035, 1036, 1037, 1038, "1039 CB", 1040, 1041), (1042, 1043, 1044, 1045, "1046 CB", 1047, 1048))):
    F3506.update({f"q{_i}_{_k}": _t(_x) for _k, _x in zip(("first", "last", "ssn", "born", "disabled", "custody", "cost"), _n)})
    F3506[f"q{_i}_disabled"] += "/Yes"

F3805P = {_k: f"3805P Form {_n}" for _k, _n in (("first", 1001), ("mi", 1002), ("last", 1003), ("ssn", 1004), ("street", 1005), ("apt", 1006),
                                             ("city", 1008), ("state", 1009), ("zip", 1010), ("1", 1011), ("3", 1014), ("4", 1015))}


class California(State):
    CODE, NAME, KEY, AGENCY = "CA", "California", KEY, "Franchise Tax Board"
    TAXES_UNEMPLOYMENT = False
    PART_YEAR = "Part-year residents and nonresidents file Form 540NR, which this skill doesn't prepare yet."
    MAPS = {"540": F540, "540-ca": F540CA, "3506": F3506, "3805p": F3805P}
    WANTS_EMPLOYER_IDS = False

    def compute(self, ret, fd, q, ca, notes):
        status, people, deps = fd["status"], fd["people"], fd["deps"]
        if not flag(q, "full_year_health_coverage", KEY):
            raise Unsupported("Anyone without health coverage all year needs form FTB 3853 for an exemption or penalty.")
        if flag(q, "other_state_credits", KEY):
            raise Unsupported("California credits other than the renter's credit aren't supported.")
        if len(deps) > 3:
            raise Unsupported("More than three dependents needs an extra statement with Form 540.")
        F, agi = fd["f1040"], fd["f1040"]["11b"]
        pensions = ret["retirement_income"]
        if pensions and flag(q, "military_retirement_pay", KEY) and agi <= by_status(ca["military_pay_income_limit"], status):
            raise Unsupported("California doesn't tax part of military retirement pay, and this skill can't take it out yet.")
        railroad = self.amount(q, "railroad_pension", "It's the taxable part of railroad retirement on a green Form RRB-1099-R. California doesn't tax it.") if pensions else 0
        if railroad > F["5b"]:
            raise InputError(f"{KEY}.railroad_pension is more than all the taxable pensions.")
        state_wages = withheld = hsa_work = D(0)
        for i, (w, wages, tax) in enumerate(self.w2s(fd), 1):
            if not w.get("state"):
                raise Unsupported(f"W-2 #{i} must show California in boxes 15 to 17.")
            added = money((w.get("box12") or {}).get("W"))     # California taxes what employers put into an HSA
            if min(abs(wages - money(w["box1"]) - added), abs(wages - money(w["box1"]))) > 1:
                raise Unsupported(f"W-2 #{i}: California wages (box 16) don't match federal wages (box 1), so Schedule CA "
                                  "needs an adjustment this skill doesn't make.")
            state_wages += wages
            hsa_work += added
            withheld += tax
        withheld += sum(money(x.get("california_withheld")) for x in fd["withholders"])
        limit = ca["caleitc_income_limit"]
        adult = any(p["_born"] <= date.fromisoformat(ca["caleitc_born_by"]) for p in people.values())
        if fd["earned"] <= limit and agi <= limit and (status == "mfj" or not fd["claimed"]) and fd["investment"] + F["2a"] <= ca["caleitc_investment_limit"] and (deps or (adult and fd["earned"] > 0)):
            raise Unsupported(f"Income is ${limit:,} or less, so this return may qualify for the California earned income "
                              "credit (form FTB 3514), which this skill doesn't calculate yet. CalFile does, for free: ftb.ca.gov/calfile.")

        treasury = dollars(sum(money(x.get("us_treasury")) for x in fd["interest"]))
        for x in fd["interest"]:
            if money(x.get("us_treasury")) > money(x.get("amount")):
                raise InputError(f"{x['payer']}: us_treasury can't be more than the total interest.")
        L = {}
        n = 2 if status in ("mfj", "qss") else 1
        if fd["claimed"]:
            n = 1 if status == "mfj" and not all(p["can_be_claimed_as_dependent"] for p in people.values()) else 0
        cutoff = date.fromisoformat(ca["born_before_for_65"])
        ok = [p for p in people.values() if not p["can_be_claimed_as_dependent"]]
        L["6"] = fd["claimed"]
        L["7n"], L["8n"], L["9n"], L["10n"] = n, sum(p["blind"] for p in ok), sum(p["_born"] < cutoff for p in ok), len(deps)
        per, dep = ca["personal_exemption"], ca["dependent_exemption"]
        for k in "789":
            L[k] = L[f"{k}n"] * per
        L["10"] = L["10n"] * dep
        L["11"] = L["7"] + L["8"] + L["9"] + L["10"]
        L["12"] = dollars(state_wages)
        s1 = fd["s1"] or {}
        adj = {"2b_B": treasury, "5b_B": railroad, "6b_B": F["6b"], "s1_B": s1.get("1", 0), "s7_B": s1.get("7", 0), "8f_B": s1.get("8f", 0), "11_B": s1.get("11", 0), "13_B": s1.get("13", 0),
               "1h_C": dollars(hsa_work), "2b_C": dollars(sum(taxed for _, _, taxed in self.other_bonds(ret, "It's the part from California bonds, or from a fund that says its dividends are exempt there."))), "3b_C": 0}
        if ret["hsa"]:
            if flag(q, "hsa_investments_sold", KEY):
                raise Unsupported("California taxes gains inside a health savings account, which needs Schedule D (540).")
            for k, line in (("hsa_interest", "2b_C"), ("hsa_dividends", "3b_C")):
                if k not in q:
                    raise InputError(f"california.{k} is missing. California taxes what a health savings account earns. It's on the account's statements. Enter 0 if none.")
                adj[line] += dollars(money(q[k], f"california.{k}"))
        adj["9a_B"], adj["26_B"] = adj["8f_B"], adj["11_B"] + adj["13_B"]
        adj["10_B"] = sum(adj[k] for k in ("2b_B", "5b_B", "6b_B", "s1_B", "s7_B", "9a_B"))
        adj["27_B"] = adj["10_B"] - adj["26_B"]
        adj["1z_C"] = adj["1h_C"]
        adj["10_C"] = adj["27_C"] = adj["1z_C"] + adj["2b_C"] + adj["3b_C"]
        L["13"], L["14"] = agi, max(0, adj["27_B"])
        L["15"] = L["13"] - L["14"]
        L["16"] = adj["27_C"] + max(0, -adj["27_B"])    # a negative subtraction moves to the additions line
        L["17"] = L["15"] + L["16"]
        std = ca["standard_deduction"][status]
        if fd["claimed"]:
            std = min(std, max(ca["dependent_minimum_deduction"], fd["dependent_deduction_base"]))
        L["18"] = std
        if any((ret["capital_loss_carryover"] or {}).values()) and not flag(q, "same_capital_loss_carryover", KEY):
            raise Unsupported("The California capital loss carryover is different from the federal one, which needs Schedule D (540).")
        part2 = itemize(fd["sa"], agi, status, std, ca, sum(x.get("15", 0) for x in fd["hsa"].values()))
        itemized = part2["29"] > std
        if itemized:
            L["18"] = part2["29"]
            notes.append("California also allows unpaid job expenses and tax preparation fees above 2% of income. This skill doesn't claim them.")
        L["19"] = max(0, L["17"] - L["18"])
        L["31"] = table_tax(L["19"], status, ca)
        L["31_table"] = L["19"] <= ca["tax_table_up_to"]
        check_amt(L, part2 if itemized else None, fd["sa"], agi, status, ca)
        credit, p = L["11"], ca["exemption_phaseout"]
        if agi > p[status]:
            steps = -(-(agi - p[status]) // p["step"])
            e = steps * p["per_step"]
            credit = (max(0, L["7"] + L["8"] + L["9"] - e * (L["7n"] + L["8n"] + L["9n"]))
                      + max(0, L["10"] - e * L["10n"]))
        L["32"] = credit
        L["33"] = max(0, L["31"] - credit)
        L["35"] = L["33"]
        cap, amount = ca["renters_credit"][status]
        L["46"] = amount if flag(q, "qualifies_for_renters_credit", KEY) and L["17"] <= cap else 0
        if q.get("renters_credit_half"):
            if status != "mfj":
                raise InputError(f"{KEY}.renters_credit_half is only for a joint return, when one spouse claimed the homeowner's exemption and they lived apart all year.")
            L["46"] = L["46"] // 2
        if q["qualifies_for_renters_credit"] and not L["46"]:
            notes.append(f"Income is over ${cap:,}, so there's no California renter's credit.")
        child_care = care_credit(ret, fd, ca, agi) if fd["care"] else None
        L["40"] = child_care["12"] if child_care else 0
        L["47"] = L["40"] + L["46"]
        L["48"] = max(0, L["35"] - L["47"])
        early = {who: {"1": x, "3": x, "4": dollars(D(x) * ca["early_withdrawal_percent"] / 100)} for who, x in fd["early"].items()}
        L["63"] = sum(x["4"] for x in early.values())
        L["64"] = L["48"] + L["63"]
        L["71"] = dollars(withheld)
        L["72"] = self.estimated(ret)
        L["78"] = L["71"] + L["72"]
        L["91"] = self.use_tax(q, L["17"], ca["use_tax_table"])
        L["93"] = max(0, L["78"] - L["91"])
        L["94"] = max(0, L["91"] - L["78"])
        L["95"], L["96"] = L["93"], 0
        L["97"] = max(0, L["95"] - L["64"])
        L["99"] = L["97"]
        L["100"] = max(0, L["64"] - L["95"])
        L["111"] = 0 if L["99"] else L["94"] + L["100"]
        L["114"] = L["111"]
        L["115"] = L["99"]
        if L["100"] >= 500 and D(L["71"]) < D(L["64"]) * D("0.9"):
            notes.append("California may add an underpayment penalty. Line 113 is left blank and the state will bill you if one applies.")
        sca = None
        if any(adj.values()) or itemized:
            sca = {"b3": s1.get("3", 0), "8v": s1.get("8v", 0), "9a": s1.get("9", 0), "26": F["10"], "1a": F["1a"], "1e": F["1e"], "1z": F["1z"], "2b": F["2b"], "2b_B": treasury, "3a": F["3a"], "3b": F["3b"], "7a": F["7a"],
                   "10": F["9"], "27": agi, "s1": s1.get("1", 0), "s7": s1.get("7", 0), **{k: F.get(k, 0) for k in ("2a", "4a", "4b", "5a", "5b", "6a", "6b")},
                   **{k: s1.get(k, 0) for k in ("8f", "11", "13", "15", "20", "21")}, **adj}
        if itemized:
            sca.update({f"p2_{k}": v for k, v in part2.items()}, itemized_only_here=not fd["itemized"])
        cover = [("California adjusted gross income (line 17)", L["17"]), (("Itemized" if itemized else "Standard") + " deduction (line 18)", L["18"]), ("Taxable income (line 19)", L["19"])]
        cover += [(label, L[k]) for k, label in (("63", "Tax on early withdrawals (line 63)"), ("46", "Renter's credit (line 46)"), ("40", "Child care credit (line 40)")) if L[k]]
        cover += [("Total tax (line 64)", L["64"]), ("Tax already paid (line 78)", L["78"])] + ([("Use tax (line 91)", L["91"])] if L["91"] else [])
        sheets = {"Form 540": {k: (LABELS[k], x) for k, x in L.items() if k in LABELS}}
        if child_care:
            sheets["FTB 3506"] = {k: ("", x) for k, x in child_care.items() if isinstance(x, int) and x}
        return {"refund": L["115"], "owed": L["111"], "cover": cover, "sheets": sheets, "f540": L, "sca": sca, "early": early, "care": child_care, "itemized": itemized,
                "attach_federal": any((fd["s1a"], fd["s8812"], fd["eic"]["children"], fd["sd"], fd["s1"], fd["s2"], fd["s3"], fd["s8962"], fd["care"], fd["s8959"], fd["s8995"], fd["hsa"]))}

    def form_3506(self, x, st, folder, head, private):
        L = st["care"]
        v = {**{k: a for k, a in L.items() if k != "funds"}, **head}
        for i, (what, a) in enumerate(L["funds"]):
            v[f"fund{i}_what"], v[f"fund{i}_amt"] = what, a
        for i, p in enumerate(x["providers"]):
            v.update({f"p{i}_{k}": p[k] for k in ("name", "address", "phone", "care_address", "paid")})
            v.update({f"p{i}_id": provider_id(p, i, private), f"p{i}_{p['kind']}": True})
        for i, q in enumerate(x["people"]):
            custody = q.get("custody_percent")
            v.update({f"q{i}_first": q["first"], f"q{i}_last": q["last"], f"q{i}_ssn": anyone_ssn(q["who"], private), f"q{i}_cost": q["expenses"],
                      f"q{i}_custody": f"{custody:g}" if custody else None})
            v.update({f"q{i}_disabled": True} if q["cannot_care_for_self"] else {f"q{i}_born": q["_born"].strftime("%m/%d/%Y")})
        return self.fill(folder, st, "3506", v)

    def forms(self, ret, fd, st, private, folder):
        L, people, status = st["f540"], fd["people"], fd["status"]
        you, sp, addr = people["taxpayer"], people.get("spouse"), ret["address"]

        def us(d):
            return date.fromisoformat(d).strftime("%m/%d/%Y")
        v = lines({k: x for k, x in L.items() if k != "96"}, ("13", "17", "19", "31", "35", "48", "64", "71", "78", "91", "95"))
        mine = ssn(private.get("taxpayer_ssn"))
        v.update({"first": you["first"], "mi": you.get("middle_initial"), "last": you["last"], "suffix": you.get("suffix"),
                  "ssn": mine, "street": addr["street"], "apt": addr.get("apt"), "city": addr["city"], "state": addr["state"],
                  "zip": addr["zip"], "dob": us(you["birth_date"]), "county": addr.get("county"),
                  "same_address": ret[KEY].get("mailing_address_is_home", True), status: True,
                  "page_name": full_name(you), "page_ssn": mine, "31_schedule": not L["31_table"], "no_use_tax": L["91"] == 0,
                  "coverage": True, "email": you.get("email"), "phone": you.get("phone"), "designee_no": True,
                  "qss_year": ret.get("spouse_death_year") if status == "qss" else None})
        if sp:
            v.update({"sp_first": sp["first"], "sp_mi": sp.get("middle_initial"), "sp_last": sp["last"], "sp_suffix": sp.get("suffix"),
                      "sp_ssn": ssn(private.get("spouse_ssn")), "sp_dob": us(sp["birth_date"])})
        dep_ssn = private.get("dependent_ssns") or []
        for i, d in enumerate(fd["deps"]):
            v.update({f"dep{i}_first": d["first"], f"dep{i}_last": d["last"], f"dep{i}_rel": d["relationship"],
                      f"dep{i}_ssn": ssn(dep_ssn[i]) if i < len(dep_ssn) else ""})
        if L["115"] and private.get("routing"):
            v.update({"routing": private["routing"], "account": private["account"], private["account_type"]: True, "deposit": L["115"]})
        for k in ("7n", "8n", "9n", "10n"):
            v[k] = str(L[k]) if L[k] or k == "7n" else None
        out = [("Form 540", self.fill(folder, st, "540", v))]
        if st["sca"]:
            out.append(("Schedule CA (540)", self.fill(folder, st, "540-ca", {
                **lines(st["sca"]), "1h_what": "HSA from employer" if st["sca"]["1h_C"] else None, "name": " & ".join(full_name(p) for p in people.values()), "ssn": mine})))
        if st["care"]:
            out.append(("FTB 3506", self.form_3506(fd["care"], st, folder, {"name": " & ".join(full_name(p) for p in people.values()), "ssn": mine}, private)))
        for who, x in st["early"].items():
            p = people[who]
            out.append(("FTB 3805P", self.fill(folder, st, "3805p", {
                **x, "first": p["first"], "mi": p.get("middle_initial"), "last": surname(p), "ssn": ssn(private.get(f"{who}_ssn")), "street": addr["street"],
                "apt": addr.get("apt"), "city": addr["city"], "state": addr["state"], "zip": addr["zip"]})))
        if st["attach_federal"]:
            out.append((FEDERAL_COPY, None))
        if st["itemized"] and not fd["itemized"]:
            out.append((SCHEDULE_A_COPY, None))
        return out

    def filing(self, ret, fd, st, private):
        L, data, year = st["f540"], st["data"], ret["tax_year"]
        write = []
        if L["63"]:
            write.append(("Write \"FTB 3805P\"", "to the left of the amount on line 63, on Side 3 of Form 540."))
        if st["care"] and not all(provider_id(p, i, private) for i, p in enumerate(fd["care"]["providers"])):
            write.append(("Write in each care provider's tax number", "on form FTB 3506, line 1e, and the number of each person cared for. Form W-10 or the year-end statement has it."))
        if fd["w2s"]:
            attach = [("Attach the state copy of every W-2", "to the lower front of Form 540. Attach any 1099 that shows California tax withheld.")]
        else:
            attach = [("Attach any 1099 that shows California tax withheld", "to the lower front of Form 540.")]
        why = ("California wants the federal copy because your federal return includes extra schedules." if st["attach_federal"] else
               "California wants Schedule A because you itemize there and not on the federal return." if st["itemized"] and not fd["itemized"] else "")
        return {"print": "California needs all six sides of Form 540, even blank ones.", "write": write, "attach": attach, "stack": why, "sign": "Form 540 on Side 6",
                "ssn_where": "They go at the top of every side of Form 540, and in the dependents section on Side 2.",
                "bank_where": "on Side 5, line 116" if L["115"] else "",
                "pay": f"The easiest way is Web Pay at ftb.ca.gov/pay. To pay by check, make it out to \"Franchise Tax Board\" and write your Social Security number and "
                       f"\"{year} Form 540\" on it. Put it in the envelope without stapling it.",
                "address": data["mail"]["amount_due" if L["111"] else "refund_or_zero"],
                "online": "Many people can e-file free with CalFile instead: ftb.ca.gov/calfile. It uses the numbers in this packet."}
