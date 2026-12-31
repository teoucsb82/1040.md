"""Maryland, full-year residents: Form 502 with 502B, 502SU, 502R, 502CR, 502CG and the payment voucher."""
from decimal import Decimal as D

from common import InputError, Unsupported, by_status, day, dollars, flag, money
from names import anyone_ssn, couple, given, surname
from states.base import State, line_sheets, percent, up_to

KEY = "maryland"
LABELS = {
    "Form 502": {"1": "Federal adjusted gross income", "1a": "Wages", "1b": "Earned income", "1c": "Capital gain or loss", "1d": "Taxable pensions and IRAs", "2": "Other states' bond interest", "3": "State retirement pickup", "6": "Total additions",
                 "7": "Income after additions", "8": "State tax refund", "9": "Child care expenses", "10a": "Pension exclusion", "11": "Taxed Social Security", "13": "Subtractions from Form 502SU", "14": "Two-income subtraction",
                 "15": "Total subtractions", "16": "Maryland adjusted gross income", "17a": "Federal itemized deductions", "17b": "State and local income taxes", "17c": "Reduction for high income", "17": "Deduction", "18": "Net income",
                 "19": "Exemptions", "20": "Taxable net income", "20a": "Capital gain with extra tax", "21": "Maryland tax", "21b": "Extra tax on capital gain", "22": "Earned income credit", "23": "Poverty level credit", "24": "Credits from Form 502CR",
                 "26": "Total credits", "27": "Maryland tax after credits", "28": "Local tax", "29": "Local earned income credit", "30": "Local poverty level credit", "32": "Local credits", "33": "Local tax after credits", "34": "Maryland and local tax",
                 "35": "Chesapeake Bay and Endangered Species Fund", "36": "Developmental Disabilities Fund", "37": "Maryland Cancer Fund", "38": "Fair Campaign Financing Fund", "39": "Maryland Veterans Trust Fund", "40": "Tax and contributions",
                 "41": "Maryland and local tax withheld", "43": "Estimated and extension payments, and last year's credit", "44": "Refundable earned income credit", "45": "Refundable credits from Form 502CR", "46": "Payments and credits",
                 "47": "Balance due", "48": "Overpayment", "50": "Refund", "52": "Amount due"},
    "Form 502R": {"1a": "Employer plans, you", "1b": "Employer plans, spouse", "2a": "IRAs, you", "2b": "IRAs, spouse", "3a": "Rollover IRAs, you", "3b": "Rollover IRAs, spouse", "4a": "SEP plans, you", "4b": "SEP plans, spouse",
                  "7a": "Other retirement income, you", "7b": "Other retirement income, spouse", "8": "Total", "9a": "Social Security, you", "9b": "Social Security, spouse", "10a": "Military and public safety, you",
                  "10b": "Military and public safety, spouse", "11a": "Pension exclusion, you", "11b": "Pension exclusion, spouse"},
    "Form 502CR": {"B1": "Federal adjusted gross income", "B2": "Federal child care credit", "B4": "Child care credit", "C7": "Teacher credit", "E5": "Long-term care insurance credit", "M1": "Senior credit", "AA14": "Credits up to the tax",
                   "CC1": "Student loan debt relief credit", "CC7": "Refundable child care credit", "CC8": "Child tax credit", "CC10": "Refundable credits"},
    "Form 502CG": {"1": "Capital gain", "9": "Capital gain with extra tax"},
}
FUNDS = {"chesapeake_bay": "35", "developmental_disabilities": "36", "cancer": "37", "fair_campaign": "38", "veterans": "39"}
COMPUTED = {"ab": "US government interest", "hh": "Exemptions, without US government interest", "u": "Military retirement", "v": "Public safety retirement"}
KINDS = {"ira": {"ira": "2", "rollover_ira": "3", "sep": "4"}, "pension": {"employer": "1", "military": "1", "public_safety": "1", "other": "7"}}


def boxes(names, prefix="Text Field "):
    """{our name: box}, from "line number line number"."""
    parts = names.split()
    return {line: prefix + n for line, n in zip(parts[::2], parts[1::2])}


def dependent(i, texts, no_cover, regular, old):
    return {**{f"d{i}_{k}": f"Text Field {n}" for k, n in zip(("first", "mi", "last", "ssn", "relationship", "dob"), texts.split())},
            f"d{i}_uninsured": f"Check Box {no_cover}/Yes", f"d{i}_regular": f"Check Box {regular}/Yes", f"d{i}_old": f"Check Box {old}/Yes"}


MAPS = {
    "502": {
        "ssn": "Enter social security number", "sp_ssn": "Enter spouse's social security number", "first": "Enter your first name", "mi": "Enter your middle initial", "last": "Enter your last name",
        "sp_first": "Enter Spouse's First Name", "sp_mi": "Enter Spouse's middle initial", "sp_last": "Enter Spouse's last name", "street": "Enter Current Mailing Address Line 1 (Street No. and Street Name or PO Box)",
        "apt": "Enter Current Mailing Address Line 2 (Street No. and Street Name or PO Box)", "city": "Enter city or town", "state": "Enter state", "zip": "Enter zip code + 4",
        "code": "Enter 4 Digit Political Subdivision Code (See Instruction 6)", "place": "Enter Maryland Political Subdivision (See Instruction 6)", "home_street": "Enter Maryland Physical Address Line 1 (Street No. and Street Name) (No PO Box)",
        "home_apt": "Enter Maryland Physical Address Line 2 No. and Street Name) (No PO Box)", "home_city": "Enter city", "home_zip": "Physical Zip Code", "home_county": "Physical Maryland County",
        "single": "Check Box - 1/Single", "mfj": "Check Box - 1/Married filing joint return or spouse had no income", "hoh": "Check Box - 1/Head of household", "qss": "Check Box - 1/Surviving Spouse with dependent child", "claimed": "Check Box - 1/Dependent taxpayer",
        "A_you": "Check Box 15/Yes", "A_spouse": "Check Box 18/Yes", "A_n": "Text Field 15", "A": "Enter A $", "65_you": "Check Box 20/Yes", "65_spouse": "Check Box 21/Yes", "blind_you": "B. Check this box if you are blind/Yes",
        "blind_spouse": "B. Check this box if your spouse is blind/Yes", "B_n": "B. Enter number exemptions checked B", "B": "Enter B $ ", "C_n": "Text Field 16", "C": "Enter C $ ", "D_n": "Text Field 17", "D": "D. Enter Dollar Amount Total Exemptions (Add A, B and C.) ",
        "uninsured": "Check Box 27/Yes", "dob": "Enter DOB if you have no healthcare", "sp_uninsured": "Check Box 28/Yes", "sp_dob": "Enter DOB if your spouse has no healthcare", "share": "Check Box 29/Yes",
        "email": "Enter email addressEnter DOB if your spouse has no healthcare 2", "1": "Enter 1", "1a": "Enter 1a", "1b": "Enter 1b", "1c": "Enter 1c", "1d": "Enter 1dEnter 1d", "1e": "Enter Y of income more than $11,000",
        **{k: f"Enter {k}" for k in ("2", "3", "6", "7", "8", "9", "10a", "11", "13", "14", "15", "16", "17", "18", "20")}, "10a_you": "Check Box 30/Yes", "10a_spouse": "Check Box 31/Yes", **boxes("code1 9 code2 10 code3 11 code4 12"),
        "standard": "Check Box 34/Standard", "itemized": "Check Box 34/Itemized", "17a": "Enter 17a ", "17b": "Enter 17a  2", "17c": "Enter 17a  3", "19": "Enter 19 ", "20a": "Enter 19",
        **boxes("21 30 21a 32 22 34 23 36 24 38 26 40 27 42 28 44 29 46 30 48 31 50 32 52 33 54 34 56 35 58 36 60 37 62 38 64 39 90 40 66 41 68 43 70 44 72 45 74 46 76 47 78 48 80 50 84 52 91", "Text Box "), "21b": "Enter 17a  6",
        "eic_only_here": "Check Box 43/Yes", "eic_child": "Check Box 37/Yes", "rate": "Enter local tax rate", **boxes("41c 69 43c 71 44c 73 45c 75 46c 93 47c 79 48c 81 50c 85 52c 92", "Text Box "),
        "deposit": "Check Box 44/Direct Deposit", "checking": "Check Box 52/Checking", "savings": "Check Box 52/Savings", "routing": "Text Box 111", "account": "Text Box 110", "account_name": "Text Box 102", "phone": "Text Box 96"},
    "502b": {**boxes("ssn 4 sp_ssn 5 first 6 mi 7 last 8 sp_first 9 sp_mi 10 sp_last 11 1 12 2 13 3 108"), **dependent(1, "15 17 18 19 20 23", "3", "1", "111"), **dependent(2, "24 25 26 28 29 27", "4", "5", "555"),
             **dependent(3, "30 31 32 34 35 94", "7", "8", "888"), **dependent(4, "36 37 38 40 41 39", "10", "11", "112")},
    "502su": {**boxes("first 1 mi 2 last 3 ssn 4 sp_first 5 sp_mi 6 sp_last 7 sp_ssn 8 a 9 h 17 i 18 j 19 k 20 l 21 n 23 o 24 p 25 r 27 u 30 v 31 va 32 w 34 xa 35 xb 36 xd 38 ab 43 ff 51 hh 52 kk 55 oo 59 ss 64 tt 65 xx 69 yc 72 yf 89 total 87")},
    "502r": {**boxes("first 1 mi 2 last 3 ssn 4 sp_first 5 sp_mi 6 sp_last 7 sp_ssn 8 age 9 sp_age 10 1a 11 1b 36 2a 13 2b 37 3a 16 3b 38 4a 18 4b 39 7a 24 7b 42 8 25 9a 26 9b 43 10a 34 10b 44 11a 30 11b 45"),
             "disabled": "Check Box 1/Yes", "sp_disabled": "Check Box 2/Yes"},
    "502cr": {**boxes("ssn 1 sp_ssn 2 first 3 mi 4 last 5 sp_first 6 sp_mi 7 sp_last 8 B1 27 B2 115 B3 29 B4 30 C1_you 31 C1_spouse 32 C_school 33 C2_you 35 C2_spouse 34 C3_you 37 C3_spouse 36 C4_you 39 C4_spouse 38 C6_you 41 C6_spouse 40 C7 42"),
              "E_no": ["Check Box 17/No", "Check Box 15/No", "Check Box 13/No", "Check Box 11/No"], **{f"E{i}_{k}": f"Text Field {n + i}" for i in range(1, 5) for k, n in (("name", 43), ("age", 47), ("ssn", 51), ("relationship", 55), ("premium", 59), ("credit", 63))},
              **boxes("E5 68 M1 1051 AA2 1049 AA3 1048 AA5 1046 AA13 1039 AA14 1038 CC1 1036 CC7 1031 CC8 1030 CC10 1028")},
    "502cg": {**boxes("first 13 mi 12 last 11 ssn 10 sp_first 9 sp_mi 8 sp_last 7 sp_ssn 6"), **boxes("1 69 9 78", "Text Box ")},
    "pv": {**boxes("ssn 1 sp_ssn 2 first 3 mi 4 last 5 sp_first 6 sp_mi 7 sp_last 8 street 9 apt 10 city 11 state 12 zip 13 year 16 amount 18 cents 19"), "resident": "Check Box 1/Payment with resident return (502)"},
}


def bracket(amount, rows):
    """Tax at an exact amount. rows are [over, tax at that point, percent on the rest]."""
    over, base, rate = next((r for r in reversed(rows) if amount > r[0]), rows[0])
    return D(str(base)) + (D(amount) - over) * D(str(rate)) / 100


def table_tax(income, rows, table):
    """The printed tables work out the tax at the middle of each row. At $100,000 the worksheets take over."""
    if income <= 0:
        return 0
    if income >= table["under"]:
        return dollars(bracket(income, rows))
    ends = [0] + table["first_rows"]
    low, high = next(((a, b) for a, b in zip(ends, ends[1:]) if a <= income < b), (income // table["row"] * table["row"], (income // table["row"] + 1) * table["row"]))
    return dollars(bracket(D(low + high) / 2, rows))


def tax(income, status, data):
    if income < data["tax_table"]["none_under"]:
        return 0
    return table_tax(income, by_status(data["brackets"], status), data["tax_table"])


def local_rate(income, county, status, data):
    """The percent for the whole income. For a county with brackets it's the lowest one, which is what its credits use."""
    if county in data["local_brackets"]:
        return D(str(data["local_brackets"][county]["lowest"]))
    if county in data["local_by_income"]:
        r = data["local_by_income"][county]
        return D(str(up_to(by_status(r, status), income, r["above"])))
    return D(str(data["local_rates"][county]))


def local_tax(income, county, status, data):
    if county in data["local_brackets"]:
        return table_tax(income, by_status(data["local_brackets"][county], status), data["tax_table"])
    return percent(max(0, income), local_rate(income, county, status, data))


def exemption(agi, status, claimed, data):
    """The amount for each person."""
    return 0 if claimed else up_to(by_status(data["exemption"], status), agi, 0)


def itemized(sa, agi, data):
    """Lines 17a to 17. State income tax comes back out, but only the part that counted under the federal limit after property tax."""
    r = data["itemized_limit"]
    L = {"17a": sa["17"], "17b": 0 if sa["5a_sales"] else max(0, min(sa["5a"], sa["5e"] - sa["5b"] - sa["5c"])), "17c": percent(max(0, agi - r["over"]), r["percent"])}
    L["17"] = max(0, L["17a"] - L["17b"] - L["17c"])
    return L


def pension_exclusion(pension, benefits, data):
    return min(pension, max(0, data["pension"]["most"] - benefits))


def care_percent(agi, status, data):
    """The chart in the Form 502CR instructions: it drops at from, and again at each step."""
    r, x = data["care_credit"], data["care_credit"]["mfj" if status == "mfj" else "single"]
    if agi >= x["end"]:
        return D(0)
    drops = 0 if agi < x["from"] else (agi - x["from"]) // x["step"] + 1
    return D(r["percent"]) - drops * D(str(r["step_down"]))


def child_credit(agi, children, data):
    r = data["child_credit"]
    if agi > r["end"]:
        return 0
    return children * max(0, r["each"] - r["less_per_1000"] * -(-max(0, agi - r["full_up_to"]) // 1000))


def poverty_level(people, data):
    return data["poverty"]["first"] + data["poverty"]["each_more"] * (people - 1)


def poverty_credit(income, earned, people, data):
    """Worksheet 18B."""
    return percent(earned, data["poverty"]["percent"]) if max(income, earned) < poverty_level(people, data) else 0


def names_in(q, key, choices, why):
    x = q.get(key)
    if not isinstance(x, list) or set(map(str, x)) - set(choices):
        raise InputError(f"{KEY}.{key} is missing, or has a name that isn't one of these: {', '.join(choices)}. {why} Use [] if none.")
    return x


class Maryland(State):
    CODE, NAME, KEY, AGENCY = "MD", "Maryland", KEY, "Comptroller of Maryland"
    SAME_TAX = ("DC", "PA", "VA", "WV")
    MAPS = MAPS
    FULL_NAMES = True
    WANTS_EMPLOYER_IDS = False
    OPTIONAL = ("extension_payment", "contributions", "share_with_health_connection", "special_education", "spouse_income", "capital_gain_exceptions")

    # ------------------------------------------------ income

    def retirement(self, ret, F, people, disabled, data):
        """({line of Form 502R: {person: dollars}}, {code: {person: dollars}}, {person: pension exclusion})."""
        r, year = data["pension"], data["year"]
        lines, off, exclusion = {}, {"u": {}, "v": {}}, {}
        special = {"military": {}, "public_safety": {}}
        for x, name, taxed in self.taxed_retirement(ret, F):
            who, kind = x["owner"], x.get("maryland_kind")
            if kind in ("ranger", "railroad"):
                raise Unsupported(f"{name}: Maryland has its own rule for {'a retired forest, park or wildlife ranger' if kind == 'ranger' else 'railroad retirement on a 1099-R'}, which this skill doesn't do yet.")
            line = KINDS[x["kind"]].get(kind)
            if not line:
                raise InputError(f"{name}: maryland_kind is missing. Say what it is: " + ("ira, rollover_ira (only money moved from an old-style pension) or sep." if x["kind"] == "ira"
                                 else "employer (a pension, 401(k), 403(b), 457(b) or Thrift Savings Plan), military, public_safety, ranger, railroad or other (such as a Keogh or an annuity they bought)."))
            lines.setdefault(line, {})[who] = lines.get(line, {}).get(who, 0) + taxed
            if kind in special:
                special[kind][who] = special[kind].get(who, 0) + taxed
        for who, p in people.items():
            age = year - p["_born"].year
            m, s = r["military"], r["public_safety"]
            off["u"][who] = min(special["military"].get(who, 0), m["older"] if age >= m["from_age"] else m["younger"])
            off["v"][who] = min(special["public_safety"].get(who, 0), s["most"]) if age >= s["from_age"] else 0
            if age >= r["age"] or disabled:         # either spouse being disabled is enough
                exclusion[who] = pension_exclusion(lines.get("1", {}).get(who, 0) - off["u"][who] - off["v"][who], self.benefits(ret, who), data)
        return lines, off, exclusion

    def benefits(self, ret, who):
        return dollars(sum((money(x["box5"]) for x in ret["ssa_1099"] if x["owner"] == who), D(0)))

    def subtractions(self, q, people, data):
        """{code: {person: dollars}} for what they listed, after each limit."""
        rules, entries, groups = data["subtractions"], q.get("subtractions"), {}
        if not isinstance(entries, list):
            raise InputError(f"{KEY}.subtractions is missing. Go through the list in references/states/md.md. Use [] if none apply.")
        for i, x in enumerate(entries, 1):
            name, code = f"{KEY}.subtractions #{i}", x.get("code")
            if code not in rules:
                raise InputError(f"{name}: code must be one of {', '.join(rules)}. For any other line of Form 502SU, set {KEY}.other_adjustments to true.")
            r, who = rules[code], x.get("owner")
            if who not in people:
                raise InputError(f"{name}: owner must be {' or '.join(people)}.")
            per = r.get("per", "")
            if "for" in per and not x.get("for"):
                raise InputError(f"{name}: for is missing. Say which child, beneficiary or contract it is, because the limit is for each one.")
            n, most = money(x.get("amount"), f"{name} amount"), r.get("most")
            if not n:
                raise InputError(f"{name}: amount is missing.")
            if code == "k" and flag(x, "special_needs", name):
                most = r["special_needs"]
            if code == "xb" and flag(x, "state_matched", name):
                raise InputError(f"{name}: money put into an account that got a Maryland state contribution during the year doesn't count. Leave it out.")
            if code == "p":
                limit = data["military_overseas"]
                total = self.amount(x, "subtractions.total_military_pay", "All their military pay for the year, not only the part from overseas.")
                if total < n:
                    raise InputError(f"{name}: total_military_pay is less than the overseas part.")
                if (code, who, "") in groups:
                    raise InputError(f"{name}: list overseas military pay once for each person.")
                n = max(D(0), min(n, D(limit)) - max(0, total - limit))         # worksheet 13B
            if code == "h" and not people[who]["blind"]:
                raise InputError(f"{name}: a reader only counts for someone who is blind.")
            group = (code, who if "person" in per else "", str(x.get("for")) if "for" in per else "") if per else (code, i)
            sums, _ = groups.get(group, ({}, None))
            sums[who] = sums.get(who, D(0)) + n
            groups[group] = (sums, most)
        out = {}
        for (code, *_), (sums, most) in groups.items():
            left = D("Infinity") if most is None else D(most)
            for who, n in sums.items():
                n = min(n, left)
                left -= n
                if n:
                    out.setdefault(code, {}).setdefault(who, D(0))
                    out[code][who] += n
        return {code: {who: dollars(n) for who, n in x.items()} for code, x in out.items()}

    def lower_income(self, ret, fd, q, taxed, own_additions, own_off, total, data):
        """The smaller of the spouses' Maryland incomes, for worksheet 13D. Asks only when the split isn't clear and could matter."""
        F, most = fd["f1040"], data["two_income"]
        sure = {who: self.wages(fd, who) + sum((c["31"] for c in fd["sc"] if c["owner"] == who), D(0)) - fd["se"].get(who, {}).get("13", 0) + taxed.get(who, 0) + own_additions.get(who, 0) - own_off.get(who, 0) for who in fd["people"]}
        plus, less = D(0), D(0)         # nobody said whose these are
        for section, box in (("interest", "amount"), ("dividends", "ordinary")):
            for x in ret[section]:
                n = money(x.get(box)) - money(x.get("us_treasury"))
                if x.get("owner") in sure:
                    sure[x["owner"]] += n
                elif x.get("owner") == "joint":
                    for who in sure:
                        sure[who] += n / 2
                else:
                    plus += n
        for x in ret["unemployment"]:
            sure[x["owner"]] += money(x["amount"]) - money(x.get("repaid"))
        for n in (F["7a"], F["1e"], (fd["s1"] or {}).get("9", 0)):
            plus, less = plus + max(0, n), less + max(0, -n)
        rest = total - sum(sure.values()) - plus + less             # subtractions and bond interest that belong to nobody in particular
        plus, less = plus + max(D(0), rest), less + max(D(0), -rest)
        low, high = min(sure.values()) - less, min(sure.values()) + plus
        if low >= most or high <= 0 or low == high or less + plus < 3:
            return dollars(min(max(D(0), min(sure.values())), D(most)))
        x = q.get("spouse_income")
        if x is None:
            raise InputError(f"{KEY}.spouse_income is missing. When both spouses have income, up to ${most:,} comes off. How much of the ${total:,} of Maryland income, after subtractions, belongs to the spouse? Split joint accounts in half. Enter 0 if none.")
        theirs = dollars(money(x, f"{KEY}.spouse_income"))
        if not sure["spouse"] - less - 2 <= theirs <= sure["spouse"] + plus + 2:
            raise InputError(f"{KEY}.spouse_income doesn't fit the return. It should be between ${dollars(max(D(0), sure['spouse'] - less)):,} and ${dollars(sure['spouse'] + plus):,}.")
        return max(0, min(theirs, total - theirs, most))

    # ------------------------------------------------ whether there's any tax, and credits

    def must_file(self, ret, fd, additions, subtracted, old, data):
        """Under the filing level there's no Maryland tax, and the return only claims money back. Social Security doesn't count, losses don't lower it, and a business counts before expenses."""
        F, s1, levels = fd["f1040"], fd["s1"] or {}, data["filing_level"]
        gains = D(F["7a"]) if fd["sd"] is None else sum((money(x.get("capital_gain_distributions")) for x in ret["dividends"]), D(0))
        for s in ret["sales"]:
            cost = s["correct_cost"] if s.get("correct_cost") is not None else s["cost"]
            gains += max(D(0), money(s["proceeds"]) - money(cost))
        gross = F["1z"] + F["2b"] + F["3b"] + F["4b"] + F["5b"] + s1.get("1", 0) + s1.get("7", 0) + s1.get("9", 0) + sum(c["7"] for c in fd["sc"]) + gains + additions
        if fd["claimed"]:
            subtracted -= F["6b"]               # Social Security never went into gross, so it can't come off again
            older = levels["one_65"]["single"]
            if old and levels["dependent"] <= gross - subtracted < older:
                raise Unsupported(f"A dependent of 65 or older with income of ${levels['dependent']:,} to ${older:,} may not have to file. Maryland's booklet gives both amounts as the level (${levels['dependent']:,} on page 4 and ${older:,} on page 1). Ask the Comptroller at 800-638-2937.")
            return gross - subtracted >= levels["dependent"]
        level = levels["both_65"] if len(old) == 2 else levels["one_65" if old else "under_65"][fd["status"]]
        return gross >= level

    def earned_income(self, ret, fd, data):
        """(federal credit to start from, is there a child, is it only allowed here). Maryland drops the federal minimum age."""
        import engine
        F, fed, status, people, agi, earned = fd["f1040"], fd["data"], fd["status"], fd["people"], fd["f1040"]["11a"], fd["earned"]
        if F["27a"]:
            return F["27a"], bool(fd["eic"]["children"]), False
        e = ret.get("eitc")
        if fd["claimed"] or not isinstance(e, dict) or not isinstance(e.get("other_children"), list) or fd["investment"] + F["2a"] > data["eic"]["investment_income"]:
            return 0, False, False
        if e.get("qualifying_child_of_another") and status != "mfj" or ret.get("married_but_lived_apart") or not ret["main_home_in_us_over_half_year"] or engine.eic_children(ret, fd["deps"], people, fed["year"]):
            return 0, False, False
        if not any(p["_born"].isoformat() > fed["eitc"]["childless_born_after"] for p in people.values()):
            return 0, False, False
        credit = engine.eic_table(earned, 0, status, fed)
        if credit and agi != earned and agi >= by_status(fed["eitc"]["phaseout_starts"], status)[0]:
            credit = min(credit, engine.eic_table(agi, 0, status, fed))
        return credit, False, bool(credit)

    def credit_form(self, ret, fd, q, old, state_tax, data):
        """Form 502CR. state_tax is the sum of lines 21 to 21b, or 0 when they don't have to file."""
        C, F, people, status, agi = {}, fd["f1040"], fd["people"], fd["status"], fd["f1040"]["11a"]
        federal = (fd["s3"] or {}).get("2", 0)
        rate = care_percent(agi, status, data)
        if federal and rate:
            C.update({"B1": agi, "B2": federal, "B3": rate, "B4": percent(federal, rate)})
        C["teachers"] = {}
        for who, x in self.people_in(q, "teacher_courses", people, 'Maryland public school teachers get a credit for graduate courses they paid for to keep their certificate, with a grade of B or better: {"taxpayer": {"employer": "...", "school": "...", "paid": 2000, "reimbursed": 0}}.').items():
            if not isinstance(x, dict) or not x.get("employer") or not x.get("school"):
                raise InputError(f"{KEY}.teacher_courses needs employer (the public school system) and school (where the courses were) for the {who}.")
            paid, back = (self.amount(x, f"teacher_courses.{k}", why) for k, why in (("paid", "What they paid for tuition."), ("reimbursed", "What the employer paid back.")))
            C["teachers"][who] = {**x, "2": paid, "3": back, "4": max(0, paid - back), "6": min(max(0, paid - back), data["teacher_credit"])}
        C["C7"] = sum(x["6"] for x in C["teachers"].values())
        C["insured"] = self.long_term_care(q, people, data)
        C["E5"] = sum(x["credit"] for x in C["insured"])
        s = by_status(data["senior_credit"], status)
        if old and agi <= s["agi"]:
            C["M1"] = s["one_of_two"] if len(people) == 2 and len(old) == 1 else s["one"]
        C.update({"AA2": C.get("B4", 0), "AA3": C["C7"], "AA5": C["E5"], "AA13": C.get("M1", 0)})
        C["AA14"] = C["AA2"] + C["AA3"] + C["AA5"] + C["AA13"]
        C["CC1"] = self.amount(q, "student_loan_credit", "It's the amount on a Student Loan Debt Relief Tax Credit certificate from the Maryland Higher Education Commission.")
        if C["CC1"] > data["student_loan_credit"] * len(people):
            raise InputError(f"{KEY}.student_loan_credit is more than the ${data['student_loan_credit']:,} a person can get.")
        if C.get("B4") and agi <= data["care_credit"]["mfj" if status == "mfj" else "single"]["refund_up_to"]:
            C["CC7"] = max(0, C["B4"] - state_tax)
        C["CC8"] = child_credit(agi, self.credit_children(fd, q, data), data)
        C["CC10"] = C["CC1"] + C.get("CC7", 0) + C["CC8"]
        return C

    def credit_children(self, fd, q, data):
        r, year, count, older = data["child_credit"], data["year"], 0, []
        if fd["f1040"]["11a"] > r["end"]:
            return 0
        for d in fd["deps"]:
            age = year - d["_born"].year
            count += age < r["under"]
            older += [d["first"]] if r["under"] <= age < r["disabled_under"] else []
        if older:
            count += len(set(names_in(q, "special_education", older, "Maryland's child tax credit covers a child of 6 to 16 with a disability who needs special education. They have to mail a copy of the assessment.")))
        return count

    def long_term_care(self, q, people, data):
        rows, out = q.get("long_term_care"), []
        if not isinstance(rows, list):
            raise InputError(f"{KEY}.long_term_care is missing. Maryland gives a one-time credit for long-term care insurance they paid for, for themselves, a parent, or a child. Use [] if none.")
        if len(rows) > 4:
            raise Unsupported("More than four people with long-term care insurance needs an extra statement.")
        for i, x in enumerate(rows, 1):
            name, who = f"{KEY}.long_term_care #{i}", x.get("who")
            if any(flag(x, k, name) for k in ("had_before_july_2000", "claimed_by_someone_else", "claimed_before", "lives_outside_maryland")):
                raise InputError(f"{name}: a yes to any of those questions means no credit for that person. Leave them out.")
            if who in people:
                born, row = people[who]["_born"], {"name": f"{given(people[who])} {surname(people[who])}", "relationship": "Self" if who == "taxpayer" else "Spouse", "who": who}
            else:
                if not who or not x.get("relationship"):
                    raise InputError(f"{name}: who must be taxpayer, spouse or a name, and a name needs relationship and birth_date.")
                born, row = day(x.get("birth_date"), f"{name}: birth_date"), {"name": who, "relationship": x["relationship"]}
            row["age"], row["premium"] = data["year"] - born.year, self.amount(x, "long_term_care.premium", "What they paid for the insurance this year.")
            row["credit"] = min(row["premium"], data["long_term_care"]["over_40" if row["age"] > 40 else "other"])
            out.append(row)
        return out

    # ------------------------------------------------ the return

    def compute(self, ret, fd, q, data, notes):
        F, people, deps, status, claimed, year = fd["f1040"], fd["people"], fd["deps"], fd["status"], fd["claimed"], data["year"]
        agi, joint = F["11a"], "spouse" in people
        if q.get("subdivision") not in data["subdivisions"]:
            raise InputError(f"{KEY}.subdivision must be the four-digit code, in quotes, for where they lived on December 31, {year}, like \"1609\" for Rockville or \"1600\" for Montgomery County outside any town. data/{year}/{KEY}.json lists them.")
        county, home = q["subdivision"][:2], self.home(ret, q)
        everyone = [*people, *(f"dependent {i}" for i in range(1, len(deps) + 1))]
        uninsured = names_in(q, "uninsured", everyone, "Form 502 asks who has no health coverage on the day they file. It doesn't change the tax.")
        share = bool(uninsured) and flag(q, "share_with_health_connection", KEY)
        self.stop_on(q, other_adjustments="Something they have needs a line of the Maryland return that this skill doesn't do yet.", other_credits="They have a Maryland credit that this skill doesn't do yet, or have to pay one back.")
        if claimed and status != "single":
            raise Unsupported("Someone who can be claimed as a dependent files under Maryland's own dependent status. This skill only does that for a single person.")
        if any(p["_born"].isoformat() == f"{year - 64}-01-01" for p in [*people.values(), *deps]):
            raise Unsupported("Someone was born on January 1 and turns 65 the day after the tax year ends. The IRS counts them as 65, but Maryland's booklet doesn't say if it does. Ask the Comptroller at 800-638-2937.")
        for i, w in enumerate(fd["w2s"], 1):
            if any(r.get("state") in self.SAME_TAX and money(r.get("local_tax")) for r in w.get("state") or []):
                raise Unsupported(f"W-2 #{i} shows a local tax in another state. Maryland may give a credit for it, which this skill doesn't do yet.")
        private_activity = sum((money(x.get("private_activity")) for x in ret["tax_exempt_interest"]), D(0))
        if private_activity > by_status(data["tax_preference_over"], status):
            raise Unsupported("Interest from private activity bonds is high enough to need Maryland Form 502TP, which this skill doesn't fill in.")
        disabled = names_in(q, "totally_disabled", list(people), "It's for the taxpayer or spouse, if a doctor certifies a lasting disability that keeps them from working.")
        old = {who for who, p in people.items() if p["_born"].isoformat() <= data["turned_65_by"]}

        # Lines 1 to 16
        L = {"1": agi, "1a": F["1z"], "1c": F["7a"], "1d": F["4b"] + F["5b"]}
        L["2"] = dollars(sum(n for _, _, n in self.other_bonds(ret, "It's the part from Maryland and its counties and towns, or from Puerto Rico, Guam or another US territory.")))
        pickup = self.by_person(q, "state_pickup", people, "Contributions to a Maryland state retirement system, in box 14 of the W-2 (often marked STPICKUP).")
        L["3"] = sum(pickup.values())
        L["6"] = L["2"] + L["3"]
        L["7"] = agi + L["6"]
        L["8"] = (fd["s1"] or {}).get("1", 0)
        care = ((fd["care"] or {}).get("lines") or {}).get("6", 0)
        L["9"] = min(care, data["care_subtraction"]["two_or_more" if len(deps) > 1 else "one"])
        lines, off, exclusion = self.retirement(ret, F, people, disabled, data)
        L["10a"], L["11"] = sum(exclusion.values()), F["6b"]
        listed = {**self.subtractions(q, people, data), **off}
        for who, n in list(listed.get("r", {}).items()):        # no more than the pension that's still taxed
            room = max(0, lines.get("1", {}).get(who, 0) - off["u"][who] - off["v"][who] - exclusion.get(who, 0))
            if n > room:
                listed["r"][who] = room
                notes.append(f"${n - room:,} of the state pickup contribution on the {who}'s 1099-R is more than their taxed pension this year. Save the number. It can come off next year's Maryland return.")
        if any(exclusion.get(who) for who in listed.get("a", {})):
            raise Unsupported("A firefighter's or police officer's pension for a job injury and Maryland's pension exclusion could count the same money twice. This skill doesn't work out the split.")
        codes = {code: sum(x.values()) for code, x in listed.items()}
        codes["ab"] = self.government_interest(fd, q)
        each = exemption(agi, status, claimed, data)
        extra = {who: (who in old) + p["blind"] for who, p in people.items()}
        old_deps = [i for i, d in enumerate(deps) if d["_born"].isoformat() <= data["turned_65_by"]]
        counted = (0 if claimed else len(people)) + len(deps) + len(old_deps)
        codes["hh"] = max(0, exemption(agi - codes["ab"], status, claimed, data) - each) * counted if codes["ab"] else 0
        codes = sorted(((c, n) for c, n in codes.items() if n), key=lambda x: -x[1])
        L["13"] = sum(n for _, n in codes)
        L["14"] = 0
        before = L["8"] + L["9"] + L["10a"] + L["11"] + L["13"]
        if joint:
            taxed = {who: sum(x.get(who, 0) for x in lines.values()) for who in people}
            own = {who: exclusion.get(who, 0) + sum(x.get(who, 0) for x in listed.values()) for who in people}
            L["14"] = self.lower_income(ret, fd, q, taxed, pickup, own, L["7"] - before, data)
        L["15"] = before + L["14"]
        L["16"] = L["7"] - L["15"]
        E = {"A_n": 0 if claimed else len(people), "B_n": sum(extra.values()), "C_n": len(deps) + len(old_deps)}
        E.update({"A": E["A_n"] * each, "B": E["B_n"] * data["exemption"]["age_or_blind"], "C": E["C_n"] * each})
        E["D_n"], E["D"] = E["A_n"] + E["B_n"] + E["C_n"], E["A"] + E["B"] + E["C"]

        # Lines 17 to 34
        files = self.must_file(ret, fd, L["6"], L["15"], old, data)
        eic, child, only_here = self.earned_income(ret, fd, data)
        half = child or joint
        L["22"] = percent(eic, data["eic"]["with_child_or_married_percent"]) if half else eic
        state_tax = income = standard = 0
        if files:
            standard = by_status(data["standard_deduction"], "single" if claimed else status)
            A = itemized(fd["sa"], agi, data) if fd["itemized"] else {"17": 0}
            L.update(A if A["17"] > standard else {"17": standard})
            L["18"], L["19"] = L["16"] - L["17"], E["D"]
            L["20"] = income = max(0, L["18"] - L["19"])
            L["21"] = tax(income, status, data)
            if agi > data["capital_gain"]["agi_over"] and F["7a"] > 0:
                L["20a"] = self.capital_gain(fd, q)
                L["21b"] = percent(L["20a"], data["capital_gain"]["percent"])
            state_tax = L["21"] + L.get("21b", 0)
        C = self.credit_form(ret, fd, q, old, state_tax, data)
        rate = local_rate(income, county, status, data)
        L["29"] = dollars(D(eic) * 10 * rate / 100)
        if half:
            L["44"] = max(0, percent(eic, data["eic"]["refund_percent"]) - state_tax) if state_tax <= L["22"] else 0
        else:
            L["44"] = max(0, eic - state_tax)
        if eic:
            L["1b"] = fd["earned"]
        if files:
            L["24"], L["28"] = C["AA14"], local_tax(income, county, status, data)
            L["23"], L["30"], earned = self.poverty(fd, L, state_tax, half, rate, data)
            if L["23"] and not eic:
                L["1b"] = earned
            L["26"] = L["22"] + L["23"] + L["24"]
            L["27"] = max(0, state_tax - L["26"])
            L["32"] = L["29"] + L["30"]
            L["33"] = max(0, L["28"] - L["32"])
            L["34"] = L["27"] + L["33"]
        else:
            notes.append(f"This household is under Maryland's filing level, so there's no Maryland or county tax. The return only gets back what was withheld and any refundable credits, and lines 17 to 34 of Form 502 stay blank{', apart from the earned income credit' if eic else ''}.")
        if only_here:
            notes.append("They're too young for the federal earned income credit, but Maryland allows it without the minimum age.")

        # Lines 35 to 52
        gifts = q.get("contributions") or {}
        if not isinstance(gifts, dict) or set(gifts) - set(FUNDS):
            raise InputError(f"{KEY}.contributions can have {', '.join(FUNDS)}.")
        L.update({FUNDS[k]: dollars(money(n, f"{KEY}.contributions.{k}")) for k, n in gifts.items()})
        L["40"] = L.get("34", 0) + sum(L.get(line, 0) for line in FUNDS.values())
        here = sum((money(r.get("local_tax")) for w in fd["w2s"] for r in w.get("state") or [] if r.get("state") == self.CODE), D(0))
        L["41"] = dollars(sum(self.withheld(ret, fd).values()) + here)
        L["43"] = self.estimated(ret) + self.last_years_credit(q, f"It's line 49 of the {year - 1} Form 502.") + self.extension(q)
        L["45"] = C["CC10"]
        L["46"] = L["41"] + L["43"] + L["44"] + L["45"]
        L["47"] = L["52"] = max(0, L["40"] - L["46"])
        L["48"] = L["50"] = max(0, L["46"] - L["40"])
        for employer, code in self.withheld_elsewhere(fd):
            notes.append(f"{employer} withheld {code} tax. {code} doesn't tax the wages of people who live in Maryland, and this return has no credit for it. File with {code} to get it back.")
        if L["47"] > data["underpayment_note_over"]:
            notes.append("Maryland may add interest for paying too little during the year (Form 502UP). Line 51 is left blank, and the state will bill you if it applies.")
        if files:
            self.other_way(fd, standard, L, county, data, notes)

        R = self.retirement_form(ret, F, people, lines, off, exclusion)
        G = {"1": F["7a"], "9": L["20a"]} if "20a" in L else {}
        sheets = line_sheets(LABELS, {"Form 502": L, "Form 502R": R, "Form 502CR": C if C["AA14"] and files or C["CC10"] else {}, "Form 502CG": G}, {"Form 502": ("7", "16", "20", "27", "34")})
        if codes:
            sheets["Form 502SU"] = {c: (COMPUTED.get(c) or data["subtractions"][c]["label"], n) for c, n in codes}
        cover = [("Maryland adjusted gross income (line 16)", L["16"])]
        if files:
            cover += [("Maryland taxable net income (line 20)", L["20"]), ("Maryland tax after credits (line 27)", L["27"]), ("County or city tax after credits (line 33)", L["33"])]
        cover += [(name, x) for name, x in (("Contributions (lines 35 to 39)", L["40"] - L.get("34", 0)), ("Maryland tax withheld (line 41)", L["41"]), ("Other payments (line 43)", L["43"]), ("Refundable credits (lines 44 and 45)", L["44"] + L["45"])) if x]
        return {"refund": L["50"], "owed": L["52"], "cover": cover, "sheets": sheets, "L": L, "E": E, "C": C, "R": R, "G": G, "codes": codes, "files": files, "eic_child": bool(eic and child), "eic_only_here": only_here, "home": home, "old": old, "old_deps": old_deps,
                "uninsured": uninsured, "share": share, "exclusion": exclusion, "disabled": disabled, "attach": sorted({data["subtractions"][c]["attach"] for c, _ in codes if data["subtractions"].get(c, {}).get("attach")}),
                "rate": None if county in data["local_brackets"] else str(int(rate * 100))}

    def home(self, ret, q):
        """Where they lived, which can't be a PO box."""
        x, a = q.get("physical_address"), ret["address"]
        if x == "same":
            x = {k: a.get(k) for k in ("street", "apt", "city", "zip")}
            if a["state"] != "MD":
                raise InputError(f"{KEY}.physical_address can't be \"same\", because the mailing address isn't in Maryland. Give street, apt, city and zip of the home.")
        if not isinstance(x, dict) or not all(x.get(k) for k in ("street", "city", "zip")):
            raise InputError(f"{KEY}.physical_address is missing. It's where they lived on the last day of the year: \"same\" if that's the mailing address, or street, apt, city and zip.")
        if x["street"].upper().replace(".", "").replace(" ", "").startswith(("POBOX", "BOX")):
            raise InputError(f"{KEY}.physical_address can't be a PO box. Give the street address of the home.")
        return x

    def capital_gain(self, fd, q):
        """Line 9 of Form 502CG. The form starts from all capital gain, and the law only from long-term gain left after short-term losses."""
        sd = fd["sd"]
        if flag(q, "capital_gain_exceptions", KEY):
            raise Unsupported("Some of their capital gain is free of Maryland's extra 2% tax, and this skill doesn't work out that part of Form 502CG.")
        if sd and sd["7"] > 0:
            raise Unsupported("They have short-term gains and income over $350,000. Maryland's Form 502CG puts its extra 2% tax on all capital gain, but the law only covers long-term gain, so the right amount isn't clear. Ask the Comptroller at 800-638-2937.")
        return fd["f1040"]["7a"]

    def poverty(self, fd, L, state_tax, half, rate, data):
        """(line 23, line 30, earned income). Worksheets 18B and 19C, checked against the law, which counts earned income a little differently."""
        if fd["claimed"]:
            return 0, 0, 0
        size, wages = len(fd["people"]) + len(fd["deps"]), fd["f1040"]["1z"]
        earned = wages + max(0, (fd["s1"] or {}).get("3", 0))
        left = state_tax - L["22"]
        credit = poverty_credit(L["7"], earned, size, data) if left > 0 or left == 0 and not half else 0
        local = percent(earned, rate) if credit else 0
        by_law, level = max(0, fd["earned"]), poverty_level(size, data)
        may = left > 0 and L["7"] <= level and by_law <= level

        def after(state, county):
            return max(0, left - L["24"] - state), max(0, L["28"] - L["29"] - county)
        if after(credit, local) != after(*((percent(by_law, data["poverty"]["percent"]), percent(by_law, rate)) if may else (0, 0))):
            raise Unsupported("Their income is near the limit for Maryland's poverty level credit. The state's worksheet and its law count earned income differently here (the law takes off half of the self-employment tax first), and they give a different tax. "
                              "Ask the Comptroller at 800-638-2937 which to use.")
        return credit, local, earned

    def other_way(self, fd, standard, L, county, data, notes):
        """Maryland only allows itemizing when the federal return does. Say so when that might cost less overall."""
        fed, F, status = fd["data"], fd["f1040"], fd["status"]
        if fd["itemized"] or fd["claimed"] or not L["34"]:
            return
        better, gap = itemized(fd["sa"], F["11a"], data)["17"] - standard, F["12e"] - fd["sa"]["17"]
        if better <= 0:
            return
        less = max(0, L["20"] - better)
        saved = tax(L["20"], status, data) + local_tax(L["20"], county, status, data) - tax(less, status, data) - local_tax(less, county, status, data)
        rate = max(p for over, p in fed["brackets"][status] if F["15"] >= over)
        if saved > D(gap) * D(str(rate)) / 100:
            notes.append(f"Maryland only lets people itemize if they itemize on the federal return. The federal return uses the standard deduction, which is better there. Itemizing on both would add ${gap:,} to federal taxable income and save about ${saved:,} of "
                         "Maryland tax, so it may cost less overall. Ask before changing it.")

    def retirement_form(self, ret, F, people, lines, off, exclusion):
        """Form 502R, for anyone with a taxed pension or IRA, or any Social Security."""
        benefits = {who: self.benefits(ret, who) for who in people}
        if not F["4b"] and not F["5b"] and not any(benefits.values()):
            return {}
        R = {"8": F["4b"] + F["5b"]}
        for who, column in zip(people, "ab"):
            R.update({f"{line}{column}": x.get(who, 0) for line, x in lines.items()})
            R[f"9{column}"], R[f"10{column}"], R[f"11{column}"] = benefits[who], off["u"][who] + off["v"][who], exclusion.get(who, 0)
        return R

    # ------------------------------------------------ the paper

    def fill(self, folder, st, form, values):
        """The state's boxes turn letters into capitals and don't take dashes in a number."""
        text = {k: x.replace("-", "") if k.endswith("ssn") else x.upper() if k != "email" else x for k, x in values.items() if isinstance(x, str)}
        return super().fill(folder, st, form, {**values, **text})

    def forms(self, ret, fd, st, private, folder):
        L, E, C, R, people, deps, year = st["L"], st["E"], st["C"], st["R"], fd["people"], fd["deps"], ret["tax_year"]
        who = {"taxpayer": "", "spouse": "sp_"}
        top = {}
        for w, p in people.items():
            top.update({f"{who[w]}first": p["first"], f"{who[w]}mi": p.get("middle_initial"), f"{who[w]}last": surname(p), f"{who[w]}ssn": private.get(f"{w}_ssn") or ""})
        base = self.person_values(ret, fd, private)
        address = {k: base[k] for k in ("street", "apt", "city", "state", "zip")}
        home, place = st["home"], st["data"]["subdivisions"][ret[KEY]["subdivision"]]
        county = st["data"]["subdivisions"][ret[KEY]["subdivision"][:2] + "00"]
        v = {**top, **address, "claimed" if fd["claimed"] else fd["status"]: True, "email": people["taxpayer"].get("email"), "code": ret[KEY]["subdivision"], "place": place, "home_street": home["street"], "home_apt": home.get("apt"),
             "home_city": home["city"], "home_zip": home["zip"], "home_county": "" if county == "Baltimore City" else county, "share": st["share"],
             "phone": f"{base['phone_area']}-{base['phone']}" if base.get("phone") else ""}
        for w, side in (("taxpayer", "you"), ("spouse", "spouse")):
            if w in people:
                v.update({f"A_{side}": not fd["claimed"], f"65_{side}": w in st["old"], f"blind_{side}": people[w]["blind"], f"10a_{side}": bool(st["exclusion"].get(w)), f"{who[w]}uninsured": w in st["uninsured"],
                          f"{who[w]}dob": people[w]["_born"].strftime("%m/%d/%Y") if st["share"] and w in st["uninsured"] else ""})
        v.update({k: x if k in ("A", "D") else x or None for k, x in E.items() if not k.endswith("_n")})
        v.update({k: str(E[k]) if E[k] or k in ("A_n", "D_n") else "" for k in ("A_n", "B_n", "C_n", "D_n")})
        always = ("1", "7", "16", "18", "19", "20", "21", "27", "33", "34", "40", "46")
        v.update({k: x for k, x in L.items() if k in MAPS["502"] and (x or k in always)})
        v.update({f"{k}c": "00" for k in ("41", "43", "44", "45", "46", "47", "48", "50", "52") if L[k] or k in always})
        v.update({f"code{i}": c for i, (c, _) in enumerate(st["codes"][:4], 1)})
        v.update({"1e": "Y" if fd["investment"] + fd["f1040"]["2a"] > st["data"]["eic"]["investment_income"] else "", "eic_only_here": st["eic_only_here"], "eic_child": st["eic_child"]})
        if st["files"]:
            v.update({"itemized": "17a" in L, "standard": "17a" not in L, "rate": st["rate"]})
        else:
            v.update({k: L.get(k, 0) for k in ("22", "29")})        # the booklet wants a zero here on a refund-only return
        if st["refund"] and private.get("routing"):
            v.update({**self.bank_values(private), "account_name": couple(people)})
        out = [("Form 502", self.fill(folder, st, "502", v))]
        if st["owed"]:
            out.insert(0, ("Form PV", self.fill(folder, st, "pv", {**top, **address, "resident": True, "year": str(year), "amount": st["owed"], "cents": "00"})[:1]))
        if deps:
            v = {**top, "1": str(len(deps)), "2": str(len(st["old_deps"]) or ""), "3": str(E["C_n"])}
            for i, d in enumerate(deps, 1):
                v.update({f"d{i}_first": d["first"], f"d{i}_mi": d.get("middle_initial"), f"d{i}_last": surname(d), f"d{i}_ssn": anyone_ssn(f"dependent {i}", private), f"d{i}_relationship": d["relationship"], f"d{i}_regular": True, f"d{i}_old": i - 1 in st["old_deps"],
                          f"d{i}_uninsured": f"dependent {i}" in st["uninsured"], f"d{i}_dob": d["_born"].strftime("%m/%d/%Y")})
            out.append(("Form 502B", self.fill(folder, st, "502b", v)[:1]))
        if "Form 502CR" in st["sheets"]:
            v = {**top, **{k: x for k, x in C.items() if isinstance(x, int) and x}}
            if "B3" in C:
                v.update({"B1": C["B1"], "B3": f"{C['B3'] * 100:.0f}"})
            for w, x in C["teachers"].items():
                side = "you" if w == "taxpayer" else "spouse"
                v.update({f"C1_{side}": x["employer"], **{f"C{n}_{side}": x[n] or None for n in ("2", "3", "4", "6")}})
            v["C_school"] = ", ".join(dict.fromkeys(x["school"] for x in C["teachers"].values()))
            v["E_no"] = bool(C["insured"])
            for i, x in enumerate(C["insured"], 1):
                v.update({f"E{i}_{k}": x[k] for k in ("name", "relationship", "premium", "credit")})
                v.update({f"E{i}_age": str(x["age"]), f"E{i}_ssn": anyone_ssn(x["who"], private) if x.get("who") else ""})
            out.append(("Form 502CR", self.fill(folder, st, "502cr", v)[:4]))
        if st["codes"]:
            out.append(("Form 502SU", self.fill(folder, st, "502su", {**top, **dict(st["codes"]), "total": L["13"]})))
        if R:
            v = {**top, **{k: x for k, x in R.items() if x or k == "8"}, "disabled": "taxpayer" in st["disabled"], "sp_disabled": "spouse" in st["disabled"]}
            v.update({f"{who[w]}age": str(year - p["_born"].year) for w, p in people.items()})
            out.append(("Form 502R", self.fill(folder, st, "502r", v)[:1]))
        if st["G"]:
            out.append(("Form 502CG", self.fill(folder, st, "502cg", {**top, **st["G"]})[:1]))
        return out

    def filing(self, ret, fd, st, private):
        L, C, data, year = st["L"], st["C"], st["data"], ret["tax_year"]
        papers = list(st["attach"])
        if L["10a"] and st["disabled"]:
            papers.append("a doctor's statement of the disability, or their own statement that one was sent before")
        if C["CC1"]:
            papers.append("the student loan certificate from the Maryland Higher Education Commission")
        if C["CC8"] and ret[KEY].get("special_education"):
            papers.append("the school's assessment of the child's disability")
        attach = []
        if L["41"]:
            attach.append("Put a copy of every W-2 and 1099 that shows Maryland tax withheld on page 1 of Form 502, with one staple in the middle of the left edge. Don't staple through a barcode.")
        if papers:
            attach.append(f"Add {'; '.join(papers)}.")
        parts = ["pages 1 to 4 of Form 502"] + (["Form PV"] if st["owed"] else []) + (["Form 502B, with each child's or dependent's number"] if fd["deps"] else []) + (["the top of every other Maryland form"] if len(st["sheets"]) > 1 else [])
        where = f"They go on {', '.join(parts[:-1]) + ' and ' + parts[-1] if len(parts) > 1 else parts[0]}."
        other = [x["name"] for x in C["insured"] if not x.get("who")]
        write = [f"Write the Social Security number of {' and '.join(other)} on Form 502CR, Part E."] if other and "Form 502CR" in st["sheets"] else []
        no_check = data["mail"]["refund"]
        pay = (f"Make a check out to \"Comptroller of Maryland\". Write the last four digits of your Social Security number and \"{year} Form 502 income tax\" on it. Staple it to Form PV, not to Form 502, and put Form PV on top. "
               f"Or pay for free from a bank account at marylandcomptroller.gov. Then leave out Form PV and mail the return to {', '.join(no_check)} instead.")
        return {"sign": "Form 502, page 4", "ssn_where": where, "bank_where": "on Form 502 page 4, lines 53a to 53d, and check the box above them that asks for direct deposit" if st["refund"] else "", "write": write, "attach": attach,
                "print": "Use plain white letter paper and black or blue ink, one side only, at full size. Mail these printed pages, not photocopies of them.", "stack": "Don't send a copy of the federal return.", "pay": pay,
                "address": data["mail"]["payment" if st["owed"] else "refund"], "online": "Maryland also has free online filing, called Maryland Tax Connect, at marylandcomptroller.gov."}
