"""Hawaii, full-year residents: Form N-11 with Schedules CR, J and X and Forms N-311 and N-356. The state locks the form it wants typed, so the packet lists what to type on each line."""
from datetime import date
from decimal import ROUND_HALF_UP
from decimal import Decimal as D

from common import InputError, Unsupported, by_status, dollars, flag, money
from credits import person
from states.base import State, line_sheets, percent, under, up_to

KEY = "hawaii"
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
PLANS = ("Schedule J", "Schedule J (second plan)")
J = {"1": "Fixed amount the plan pays in a full year", "4b": "What they paid in before tax", "4c": "All they paid in", "5": "What the employer paid in", "6": "Lines 4c and 5", "8": "Their share of the cost", "9": "The employer's share",
     "10": "Part of line 1 that isn't taxed", "12": "Fixed amount received this year", "13": "Part of line 12 that isn't taxed", "14": "Line 12 minus line 13", "15": "Amounts received that weren't fixed", "16": "Their share of the cost, from line 8",
     "17": "Taxed part of line 15", "18": "Lines 14 and 17", "20": "Line 18 minus line 19", "22": "Taxed by Hawaii", "23": "Taxed on the federal return", "24": "Not taxed by Hawaii"}
LABELS = {
    "Form N-11": {"6e": "Number of exemptions", "7": "Federal adjusted gross income", "8": "Wages Hawaii taxes and the IRS doesn't", "9": "Interest from other states' bonds", "10": "Other additions", "11": "Total additions", "12": "Lines 7 and 11",
                  "13": "Pensions Hawaii doesn't tax", "14": "Taxable Social Security", "15": "Military reserve or National Guard pay", "18": "Other subtractions", "19": "Total subtractions", "20": "Hawaii adjusted gross income",
                  "21a": "Medical and dental costs", "21b": "Taxes", "21c": "Interest", "21d": "Gifts to charity", "21f": "Miscellaneous deductions", "22": "Total itemized deductions", "23": "Standard deduction", "24": "Line 20 minus line 22 or 23",
                  "25": "Exemptions", "26": "Taxable income", "27": "Tax", "27a": "Capital gain taxed at the lower rate", "28": "Food/excise tax credit", "29": "Credit for renters", "30": "Child and dependent care credit", "31": "Child car seat credit",
                  "32": "Refundable credits from Schedule CR", "33": "Total refundable credits", "34": "Line 27 minus line 33", "35": "Nonrefundable credits from Schedule CR", "36": "Line 34 minus line 35", "37": "Hawaii tax withheld",
                  "38": "2025 estimated tax payments", "39": "2024 refund applied to 2025", "40": "Paid with extension", "41": "Total payments", "42": "Overpaid", "45": "Line 42 minus line 44", "47a": "Refund", "48": "Amount owed", "49": "Payment amount"},
    "Schedule CR": {"8": "Earned income credit", "11": "Total refundable credits", "24a": "Earned income credit left from 2022, column (a)", "24c": "Part of it used this year, column (c)", "33": "Total nonrefundable credits"},
    **{plan: J for plan in PLANS},
    "Schedule X Part I": {"5": "Rent paid", "6": "Utilities, parking, subsidies and other exclusions", "7": "Line 5 minus line 6", "8": "Number of people who qualify", "9": "Extra 1 if you're 65 or older", "10": "Extra 1 if your spouse is 65 or older",
                           "11": "Lines 8 to 10", "12": "Credit for renters"},
    "Schedule X Part II": {"1e A": "Paid to the first care provider", "1e B": "Paid to the second care provider", "1e C": "Paid to the third care provider", "2": "Dependent care benefits", "3": "Benefits carried over from 2024",
                            "4": "Benefits forfeited or carried forward", "5": "Lines 2 to 4", "6": "Cost of care this year", "7": "Smaller of line 5 or 6", "8": "Your earnings", "9": "Spouse's earnings, or line 8", "10": "Smallest of lines 7 to 9",
                            "11": "Limit on benefits", "13": "Line 5 minus line 12", "15": "Benefits that aren't taxed", "16": "Taxable benefits", "17": "Limit on costs", "18": "Lines 14 and 15", "19": "Line 17 minus line 18", "20": "Costs from line 21",
                            "21e A": "Costs for the first person", "21e B": "Costs for the second person", "21e C": "Costs for the third person", "22": "Costs that count", "23": "Your earnings", "24": "Spouse's earnings, or line 23",
                            "25": "Smallest of lines 22 to 24", "26": "Hawaii adjusted gross income", "27": "Rate for that income", "28": "Child and dependent care credit"},
    "Form N-311": {"2": "Number of people who qualify", "3": "Number of children supported by public agencies", "4": "Federal adjusted gross income", "6": "Lines 4 and 5", "7": "Credit for each person", "8": "Lines 2 and 3", "9": "Food/excise tax credit"},
    "Form N-356": {"2": "Federal earned income credit", "3": "40% of line 2", "6": "Always 1.00 for a full-year resident", "7": "Earned income credit", "8": "Line 34 of Form N-11", "10": "Line 8 minus line 9", "11": "Credit left from 2022", "12": "Part of it used this year"},
    "State Tax Refund Worksheet": {"1": "2024 overpayment", "3": "2024 refundable credits", "4": "Line 1 minus line 3", "5": "2024 itemized deductions", "6": "2024 standard deduction", "7": "Line 5 minus line 6", "8": "Refund Hawaii taxes",
                                   "9": "Refund the federal return taxes", "10": "Difference between lines 8 and 9"},
    "Hawaii Additions Worksheet": {"b": "State tax refund", "g": "Student loan interest", "l": "Dependent care benefits", "m": "Total, for line 10"},
    "Hawaii Subtractions Worksheet": {"a": "US government interest", "b": "State tax refund", "h": "Student loan interest", "o": "Total, for line 18"},
    "Student Loan Interest Deduction Worksheet": {"1": "Interest paid, up to the limit", "2": "Hawaii income before this deduction", "3": "Where the deduction starts to shrink", "4": "Line 2 minus line 3", "6": "Part that's lost", "7": "Hawaii's deduction",
                                                  "8": "Federal deduction", "9": "Difference between lines 7 and 8"},
    "Itemized Deductions Worksheet": {"1": "Medical and dental costs", "2": "Hawaii adjusted gross income", "3": "7.5% of line 2", "4": "Medical costs above line 3", "5": "State income or sales tax", "6": "Real estate tax", "7": "Personal property tax", "9": "Total taxes",
                                      "10": "Home mortgage interest", "12": "Points not on Form 1098", "14": "Total interest", "15": "Gifts of money", "16": "Donated goods", "18": "Total gifts", "23": "Job expenses", "24": "Tax preparation fees", "25": "Investment expenses",
                                      "26": "Lines 23 to 25", "27": "Hawaii adjusted gross income", "28": "2% of line 27", "29": "Line 26 minus line 28", "31": "Total miscellaneous deductions", "32": "Total itemized deductions"},
    "Total Itemized Deductions Worksheet": {"1": "Itemized deductions", "2a": "Medical and dental costs", "3": "Deductions with no limit", "4": "Line 1 minus line 3", "5": "80% of line 4", "6": "Hawaii adjusted gross income", "7": "Where the limit starts",
                                            "8": "Line 6 minus line 7", "9": "3% of line 8", "10": "Smaller of line 5 or 9", "11": "Deductions allowed"},
    "Tax on Capital Gains Worksheet": {"1": "Taxable income", "2": "Net long-term gain", "4": "Hawaii long-term gain", "5": "Net gain", "7": "Hawaii net gain", "8": "Smaller of line 4 or 7", "10": "Gain that can get the lower rate", "11": "Line 1 minus line 10",
                                       "12": "Income taxed at the usual rates first", "13": "Larger of line 11 or 12", "14": "Gain taxed at the lower rate", "15": "Tax on line 13", "16": "7.25% of line 14", "17": "Lines 15 and 16", "18": "Tax on line 1 without the lower rate",
                                       "19": "Smaller of line 17 or 18"},
}
ALWAYS = {"Form N-11": ("7", "20", "24", "26", "27")}


def tax_on(taxable, status, data):
    """The tax table for the middle of a $50 row, or the rate schedule for higher incomes."""
    x = D(taxable)
    if taxable < data["tax_table_under"]:
        x += D(data["tax_table_row"]) / 2 - taxable % data["tax_table_row"]
    start, base, rate = [row for row in data["brackets"][status] if x >= row[0]][-1]
    return dollars(base + (x - start) * D(str(rate)) / 100)


def hundredths(x):
    return x.quantize(D("0.01"), ROUND_HALF_UP)


class Hawaii(State):
    CODE, NAME, KEY, AGENCY = "HI", "Hawaii", KEY, "Hawaii Department of Taxation"
    PRINTS = False
    WHY_NO_FORMS = "the state locks its fillable form so that programs can't fill it"
    OPTIONAL = ("extension_payment",)
    WANTS_EMPLOYER_IDS = False

    # ------------------------------------------------ income

    def pensions(self, ret, fd):
        """(what Hawaii doesn't tax, [Schedule J for each mixed plan], [plans with after-tax money])"""
        free, plans, after_tax = 0, [], []
        for x, name, taxed in self.taxed_retirement(ret, fd["f1040"]):
            kind, early = x.get("hawaii_kind"), str(x.get("code")) == "1"
            if kind not in ("employer_funded", "railroad", "mixed", "taxable"):
                raise InputError(f"{name}: hawaii_kind must be employer_funded, mixed, railroad or taxable. See references/states/hi.md.")
            if early and kind in ("employer_funded", "mixed"):
                raise InputError(f"{name}: code 1 means the federal 10% tax for taking money out early, and Hawaii taxes that money in full. Use taxable.")
            if kind in ("employer_funded", "railroad"):
                free += taxed
            if kind != "mixed":
                continue
            p, where = x.get("hawaii_schedule_j"), f"{name} hawaii_schedule_j"
            if not isinstance(p, dict):
                raise InputError(f"{where} is missing. It has yearly_amount, own_contributions, after_tax_contributions and employer_contributions.")
            for k in ("yearly_amount", "own_contributions", "after_tax_contributions", "employer_contributions"):
                if p.get(k) is None:
                    raise InputError(f"{where}.{k} is missing. Enter 0 if none.")
            if money(p["after_tax_contributions"], where):
                after_tax.append(x["payer"])
                continue
            plans.append(self.schedule_j(x, p, taxed, where))
        if len(plans) > len(PLANS):
            raise Unsupported("More than two retirement plans that both they and an employer paid into need more copies of Schedule J than this skill makes.")
        return free + sum(p["24"] for p in plans), plans, after_tax

    def schedule_j(self, x, p, taxed, where):
        yearly, own, theirs = (dollars(money(p[k], f"{where}.{k}")) for k in ("yearly_amount", "own_contributions", "employer_contributions"))
        if not own + theirs:
            raise InputError(f"{where}: own_contributions and employer_contributions can't both be 0.")
        months = p.get("months", 12)
        if isinstance(months, bool) or not isinstance(months, int) or not 1 <= months <= 12:
            raise InputError(f"{where}.months must be a number from 1 to 12.")
        L = {"1": yearly, "4b": own, "4c": own, "5": theirs, "6": own + theirs}
        L["8"] = hundredths(D(own) / (own + theirs))
        L["9"] = 1 - L["8"]
        L["10"], L["12"] = dollars(L["9"] * yearly), min(taxed, dollars(D(yearly) * months / 12))
        L["13"] = min(L["12"], dollars(D(L["10"]) * months / 12))
        L["14"], L["15"], L["16"] = L["12"] - L["13"], taxed - L["12"], L["8"]
        L["17"] = dollars(L["15"] * L["16"])
        L["18"] = L["20"] = L["22"] = L["14"] + L["17"]
        L["23"], L["24"] = taxed, taxed - L["22"]
        return {**L, **{k: str(L[k]) for k in ("8", "9", "16")}}        # shares, not dollars

    def refund_worksheet(self, q, fd, data):
        x = q.get("last_years_refund")
        if not isinstance(x, dict):
            raise InputError(f"{KEY}.last_years_refund is missing. It's about the 2024 Hawaii refund. Enter {{}} if there was none, or if they didn't deduct state income tax on the 2024 Form N-11.")
        federal = (fd["s1"] or {}).get("1", 0)
        if not x:
            W = {"8": 0}
        else:
            v = {k: self.amount(x, f"last_years_refund.{k}", "It's from the 2024 Form N-11 and its worksheets.") for k in ("line_42", "worksheet_a2_line_5", "refundable_credits", "line_22")}
            if x.get("filing_status") not in data["last_year_standard_deduction"]:
                raise InputError(f"{KEY}.last_years_refund.filing_status must be single, mfj, mfs, hoh or qss, as on the 2024 return.")
            W = {"1": min(v["line_42"], v["worksheet_a2_line_5"]), "3": v["refundable_credits"], "5": v["line_22"], "6": data["last_year_standard_deduction"][x["filing_status"]]}
            W["4"], W["7"] = max(0, W["1"] - W["3"]), max(0, W["5"] - W["6"])
            W["8"] = min(W["4"], W["7"])
        W["9"] = federal
        W["10"] = abs(W["8"] - federal)
        return W

    def earnings(self, ret, fd):
        """{person: earnings for the care credit}. A student or disabled spouse counts as earning a little each month, less here than federally."""
        out = {who: dollars(self.wages(fd, who)) + sum(c["31"] for c in fd["sc"] if c["owner"] == who) - fd["se"].get(who, {}).get("13", 0) for who in fd["people"]}
        least = fd["state_student_month"]
        for who, months in (ret["care"].get("student_or_disabled") or {}).items():
            out[who] += dollars(sum((max(D(0), least - money(m)) for m in months), D(0)))
        return {who: max(0, x) for who, x in out.items()}

    def care_benefits(self, ret, fd, r):
        """Schedule X Part II, lines 1 to 19: what was paid, and how much of an employer's care benefits isn't taxed."""
        care = fd["care"]
        if not care:
            return {}
        some = "one" if len(care["people"]) < 2 else "two_or_more"
        earned = self.earnings(ret, dict(fd, state_student_month=r["student_month"][some]))
        X = {"17": r[some], "8": earned["taxpayer"], "9": earned.get("spouse", earned["taxpayer"])}
        X.update({f"1e {'ABC'[i]}": p["paid"] for i, p in enumerate(care["providers"])})
        F = care["lines"]
        if F.get("12"):
            X.update({"2": F["12"], "3": F["13"], "4": F["14"], "5": F["15"], "6": F["16"]})
            X["7"] = min(X["5"], X["6"])
            X["10"], X["11"], X["13"] = min(X["7"], X["8"], X["9"]), r["benefits_limit"], X["5"]
            X["15"] = X["18"] = min(X["10"], X["11"])
            X["16"], X["19"] = max(0, X["13"] - X["15"]), max(0, X["17"] - X["18"])
        X["23"], X["24"] = X["8"], X["9"]
        if not F.get("12"):
            del X["8"], X["9"]
        return X

    def student_loan(self, ret, fd, income, data):
        federal = (fd["s1"] or {}).get("21", 0)
        paid = money(ret["adjustments"].get("student_loan_interest"), "student_loan_interest")
        if not paid:
            return {}
        r = data["student_loan"]
        W = {"1": dollars(min(paid, D(r["limit"]))), "2": income + federal, "3": by_status(r["phaseout_starts"], fd["status"]), "8": federal}
        W["4"] = max(0, W["2"] - W["3"])
        W["6"] = dollars(W["1"] * min(D(1), D(W["4"]) / by_status(r["phaseout_width"], fd["status"])))
        W["7"] = W["1"] - W["6"]
        W["9"] = abs(W["7"] - W["8"])
        return W

    # ------------------------------------------------ deductions and tax

    def itemized(self, fd, q, agi, data, notes):
        sa, r, status, F = fd["sa"], data["itemized"], fd["status"], fd["f1040"]
        extras = q.get("itemized_extras")
        if not isinstance(extras, dict):
            raise InputError(f"{KEY}.itemized_extras is missing. Hawaii still allows home_equity_interest, job_expenses, tax_preparation_fees and investment_expenses. Enter {{}} if none.")
        unknown = set(extras) - {"home_equity_interest", "job_expenses", "tax_preparation_fees", "investment_expenses"}
        if unknown:
            raise InputError(f"{KEY}.itemized_extras has names this skill doesn't know: {', '.join(sorted(unknown))}.")
        e = {k: dollars(money(x, f"{KEY}.itemized_extras.{k}")) for k, x in extras.items()}
        W = {"1": sa["1"], "2": agi, "3": percent(max(0, agi), r["medical_floor_percent"]), "6": sa["5b"], "7": sa["5c"], "10": sa["8a"] + e.get("home_equity_interest", 0), "12": sa["8c"], "15": sa["11"], "16": sa["12"],
             "23": e.get("job_expenses", 0), "24": e.get("tax_preparation_fees", 0), "25": e.get("investment_expenses", 0), "27": agi, "28": percent(max(0, agi), r["miscellaneous_floor_percent"])}
        W["4"] = max(0, W["1"] - W["3"])
        W["5"] = sa["5a"] if F["11a"] < r["income_tax_federal_agi_under"][status] else 0
        W["9"], W["14"], W["18"] = W["5"] + W["6"] + W["7"], W["10"] + W["12"], W["15"] + W["16"]
        safe = percent(max(0, agi), r["charity_percent_without_limits"])
        cut = W["18"] > safe
        if cut:
            W["18"] = safe
        W["26"] = W["23"] + W["24"] + W["25"]
        W["29"] = W["31"] = max(0, W["26"] - W["28"])
        W["32"] = W["4"] + W["9"] + W["14"] + W["18"] + W["31"]
        T = {"1": W["32"], "2a": W["4"], "3": W["4"], "6": agi, "7": r["limit_starts"]}
        T["4"], T["8"] = T["1"] - T["3"], agi - T["7"]
        if T["4"] <= 0 or T["8"] <= 0:
            T = {}
        else:
            T["5"], T["9"] = percent(T["4"], r["limit_percent_of_deductions"]), percent(T["8"], r["limit_percent_of_income"])
            T["10"] = min(T["5"], T["9"])
            T["11"] = T["1"] - T["10"]
        return W, T, T.get("11", W["32"]), cut

    def standard(self, fd, data):
        full = data["standard_deduction"][fd["status"]]
        return min(full, max(data["dependent_standard_deduction_minimum"], fd["earned"])) if fd["claimed"] else full

    def exemptions(self, fd, q, data, notes):
        """(how many, dollars, the people using the disability exemption)"""
        people, each = fd["people"], data["exemption"]
        born = date.fromisoformat(data["born_before_for_65"])
        old = {who: p["_born"] < born for who, p in people.items()}
        listed = q.get("certified_disability")
        if not isinstance(listed, list) or set(listed) - set(people):
            raise InputError(f"{KEY}.certified_disability is missing or names someone else. List taxpayer or spouse if Hawaii has a Form N-172 that says they're blind, deaf or totally disabled. Use [] for nobody.")
        for who, p in people.items():
            if p["blind"] and who not in listed:
                notes.append(f"Hawaii has a ${data['disability_exemption']:,} exemption for {p['first']}, who is blind, but only after the state gets Form N-172 signed by an eye doctor. Send that first, then file, and the tax may be lower.")
        if fd["claimed"]:
            if listed:
                notes.append("Hawaii's disability exemption isn't claimed, because the booklet gives no exemption to someone who can be claimed as a dependent. The law may allow it, so ask the state.")
            return len(fd["deps"]), each * len(fd["deps"]), []
        count = len(people) + sum(old.values()) + len(fd["deps"])
        special = sum(data["disability_exemption"] if who in listed else each * (1 + old[who]) for who in people)
        if listed and special > each * count:
            return count, special, listed
        return count, each * count, []

    def capital_gains(self, fd, taxable, data):
        """Tax on Capital Gains Worksheet, or {} when it can't be used."""
        r, status = data["capital_gains"], fd["status"]
        first, sd = r["ordinary_income"][status], fd["sd"]
        long, net = (sd["15"], sd["16"]) if sd else (fd["f1040"]["7a"],) * 2
        gain = min(long, net)
        if taxable <= first or gain <= 0:
            return {}
        W = {"1": taxable, "2": long, "4": long, "5": net, "7": net, "8": gain, "10": gain, "11": taxable - gain, "12": first}
        W["13"] = max(W["11"], first)
        W["14"] = taxable - W["13"]
        W["15"], W["16"], W["18"] = tax_on(W["13"], status, data), percent(W["14"], r["percent"]), tax_on(taxable, status, data)
        W["17"] = W["15"] + W["16"]
        W["19"] = min(W["17"], W["18"])
        return W

    # ------------------------------------------------ credits

    def listed(self, q, key, fd, why):
        """A list of people, as {"taxpayer", "dependent 1", ...}."""
        x = q.get(key)
        if not isinstance(x, list):
            raise InputError(f"{KEY}.{key} is missing. {why} Use [] for nobody.")
        for who in x:
            person(who, fd["people"], fd["deps"], f"{KEY}.{key}")
        return set(x)

    def food_credit(self, fd, q, here, data):
        agi, status = fd["f1040"]["11a"], fd["status"]
        each = under(data["food_excise_credit"]["single" if status == "single" else "other"], agi, 0)
        if not each:
            return {}
        public = self.listed(q, "supported_by_public_agencies", fd, "List each minor child who gets more than half of their support from public agencies.") if fd["deps"] else set()
        if public & set(fd["people"]):
            raise InputError(f"{KEY}.supported_by_public_agencies is only for children.")
        W = {"2": len(here - public), "3": len(here & public), "4": agi, "6": agi, "7": each}
        W["8"] = W["2"] + W["3"]
        W["9"] = W["8"] * each
        return W if W["8"] else {}

    def renters_credit(self, fd, q, here, agi, data):
        r = data["renters_credit"]
        if agi >= r["agi_under"]:
            return {}, []
        homes = q.get("rentals")
        if not isinstance(homes, list):
            raise InputError(f"{KEY}.rentals is missing. List each home they rented in Hawaii that paid full property tax. Use [] if none.")
        for i, h in enumerate(homes, 1):
            for k in ("address", "from_month", "to_month", "paid", "exclusions", "owner", "owner_address"):
                if h.get(k) in (None, ""):
                    raise InputError(f"{KEY}.rentals #{i}: {k} is missing.")
            if h["from_month"] not in MONTHS or h["to_month"] not in MONTHS:
                raise InputError(f"{KEY}.rentals #{i}: from_month and to_month are names like January.")
        born = date.fromisoformat(data["born_before_for_65"])
        old = [who in here and who in fd["people"] and fd["people"][who]["_born"] < born for who in ("taxpayer", "spouse")]
        W = {"5": dollars(sum((money(h["paid"]) for h in homes), D(0))), "6": dollars(sum((money(h["exclusions"]) for h in homes), D(0))), "8": len(here), "9": int(old[0]), "10": int(old[1])}
        W["7"], W["11"] = W["5"] - W["6"], W["8"] + W["9"] + W["10"]
        W["12"] = W["11"] * r["each"]
        return (W, homes) if W["7"] > r["rent_over"] and "taxpayer" in here else ({}, [])

    def care_credit(self, ret, fd, q, X, agi, r):
        """Lines 20 to 28. {} without a credit."""
        if not X or fd["claimed"] or not fd["care"]["people"]:
            return {}
        if fd["status"] in ("single", "mfj") and not flag(q, "pays_over_half_of_home", KEY):
            return {}
        costs, left = [], X.get("18", 0)
        for i, p in enumerate(ret["care"]["people"], 1):
            if p.get("hawaii_camp_costs") is None:
                raise InputError(f"care person #{i}: hawaii_camp_costs is missing. It's the part of the cost paid to a camp outside the home, day camps too. Enter 0 if none.")
            spent = max(0, dollars(money(p["expenses"])) - dollars(money(p["hawaii_camp_costs"])))
            paid = min(left, spent)
            costs.append(spent - paid)
            left -= paid
        W = {f"21e {'ABC'[i]}": x for i, x in enumerate(costs)}
        W["22"] = min(sum(costs), X.get("19", X["17"]))
        if "18" in X:
            W["20"] = sum(costs)
        W["25"], W["26"] = min(W["22"], X["23"], X["24"]), agi
        rate = up_to(r["rates"], agi, r["rate_above"])
        W["27"], W["28"] = f"{rate:.2f}", dollars(W["25"] * D(str(rate)))
        return W if W["28"] else {}

    # ------------------------------------------------ the return

    def compute(self, ret, fd, q, data, notes):
        F, people, status, deps, year = fd["f1040"], fd["people"], fd["status"], fd["deps"], ret["tax_year"]
        last = date.fromisoformat(data["credits_deadline"])
        deadline = f"{last:%B} {last.day}, {last.year}"
        if status != "mfj":
            self.stop_on(q, civil_union="Hawaii treats a civil union like a marriage, so this person files there as married. That needs a second federal calculation this skill doesn't do.")
        elif fd["claimed"]:
            raise Unsupported("A joint return where someone else can claim one of them as a dependent needs a closer look at Hawaii's exemptions.")
        self.stop_on(q, other_income_or_tax="They have income or an extra tax that only Hawaii counts, which this skill doesn't do yet.")
        if flag(q, "other_subtractions", KEY):
            notes.append("They may be able to claim a Hawaii deduction that this skill doesn't do, so this return may show too much tax. They can add it before mailing, or amend the return later.")
        if flag(q, "other_credits", KEY):
            notes.append(f"They may be able to claim a Hawaii credit that this skill doesn't do. Look at Schedule CR before mailing. Most of these credits are lost if they aren't claimed by {deadline}, and unused ones only carry over if the credit's form goes in with this return.")

        # Lines 8 to 20
        L, A, S = {"7": F["11a"]}, {}, {}
        L["8"] = dollars(sum((max(D(0), here - money(w["box1"])) for w, here, _ in self.w2s(fd)), D(0)))
        reserve = {}
        if fd["w2s"]:
            L["8"] += self.amount(q, "untaxed_cola", "It's a federal worker's cost-of-living or living quarters allowance that isn't in box 1 or box 16 of the W-2.")
            reserve = self.by_person(q, "reserve_pay", people, "It's pay for duty in the military reserve or the Hawaii National Guard, from box 16 of that W-2.")
            for who, x in reserve.items():
                if x > dollars(sum((here for w, here, _ in self.w2s(fd) if w["owner"] == who), D(0))):
                    raise InputError(f"{KEY}.reserve_pay is more than all of the {who}'s Hawaii wages.")
        L["9"] = dollars(sum(taxed for _, _, taxed in self.other_bonds(ret, "It's the part from Hawaii, Puerto Rico, Guam, American Samoa or the US Virgin Islands.")))
        L["13"], plans, after_tax = self.pensions(ret, fd)
        for payer in after_tax:
            notes.append(f"{payer}: they paid some after-tax money into this plan, so this return doesn't leave out the employer's part. Schedule J can work out how much of it Hawaii doesn't tax.")
        L["14"], L["15"] = F["6b"], sum(min(x, data["reserve_pay_limit"]) for x in reserve.values())
        R = self.refund_worksheet(q, fd, data)
        if R["8"] != R["9"]:
            (A if R["8"] > R["9"] else S)["b"] = R["10"]
        X = self.care_benefits(ret, fd, data["care_credit"])
        if X.get("16", 0) > (fd["care"] or {}).get("taxable", 0):
            A["l"] = X["16"] - fd["care"]["taxable"]
        S["a"] = dollars(sum((money(x.get("us_treasury")) for x in fd["interest"]), D(0)))
        if fd["dividends"]:
            notes.append("If a fund's dividends came partly from US government bonds, Hawaii may not tax that part. Nothing the state has published says so, so this return taxes all of it.")
        before = L["7"] + L["8"] + L["9"] + sum(A.values()) - L["13"] - L["14"] - L["15"] - sum(S.values())
        N = self.student_loan(ret, fd, before, data)
        if N and N["7"] != N["8"]:
            (S if N["7"] > N["8"] else A)["g" if N["7"] < N["8"] else "h"] = N["9"]
        L["10"], L["18"] = sum(A.values()), sum(S.values())
        A["m"], S["o"] = L["10"], L["18"]
        L["11"] = L["8"] + L["9"] + L["10"]
        L["12"] = L["7"] + L["11"]
        L["19"] = L["13"] + L["14"] + L["15"] + L["18"]
        L["20"] = agi = L["12"] - L["19"]

        unearned = F["9"] - F["1z"] - (fd["s1"] or {}).get("3", 0) + L["9"]
        young = data["child_tax_form"]
        if any(p["_born"] > date(year + 1 - young["under_age"], 1, 1) for p in people.values()) and unearned > young["unearned_over"]:
            raise Unsupported("A child under 14 with this much income that isn't from work needs Hawaii's Form N-615, which this skill doesn't do yet.")

        # Lines 21 to 27a
        W, limit, itemized, gifts_cut = self.itemized(fd, q, agi, data, notes)
        standard = self.standard(fd, data)
        itemizes = itemized > standard
        if itemizes:
            L.update({"21a": W["4"], "21b": W["9"], "21c": W["14"], "21d": W["18"], "21f": W["31"], "22": itemized})
            if gifts_cut:
                notes.append(f"Gifts to charity are over {data['itemized']['charity_percent_without_limits']}% of Hawaii income, so only that much is counted. Publication 526 may allow more, or let the rest carry over.")
        else:
            L["23"], W, limit = standard, {}, {}
        L["24"] = agi - (itemized if itemizes else standard)
        L["6e"], L["25"], disabled = self.exemptions(fd, q, data, notes)
        L["26"] = taxable = max(0, L["24"] - L["25"])
        G = self.capital_gains(fd, taxable, data)
        L["27"] = G["19"] if G else tax_on(taxable, status, data)
        if G and G["17"] < G["18"]:
            L["27a"] = G["14"]

        # Refundable credits, lines 28 to 33
        food, rent, homes, care, E, C = {}, {}, [], {}, {}, {}
        if not fd["claimed"]:
            away = self.listed(q, "not_in_hawaii_nine_months", fd, "List anyone on the return who was in Hawaii for nine months or less, or in jail all year.")
            here = {*people, *(f"dependent {i}" for i in range(1, len(deps) + 1))} - away
            food = self.food_credit(fd, q, here, data)
            rent, homes = self.renters_credit(fd, q, here, agi, data)
            care = self.care_credit(ret, fd, q, X, agi, data["care_credit"])
            if any(money(p.get("hawaii_camp_costs") or 0) for p in ret["care"].get("people") or []):
                notes.append("Hawaii's booklet says no camp outside the home counts for the child care credit, so this return leaves those costs out. The law only names camps where the child stays overnight, so ask the state about day camp. The credit may be higher.")
        seat = data["child_car_seat_credit"] if flag(q, "bought_child_car_seat", KEY) else 0
        if F["27a"] and not flag(q, "earned_income_credit_refused", KEY):
            E = {"2": F["27a"], "3": percent(F["27a"], data["earned_income_credit_percent"]), "6": "1.00"}
            E["7"] = E["3"]
        if food or rent or care or seat or E:
            if not flag(q, "mails_by_december_31_2026", KEY):
                lost = food.get("9", 0) + rent.get("12", 0) + care.get("28", 0) + seat + E.get("7", 0)
                notes.append(f"Hawaii only gives its refundable credits on a return filed by {deadline}. After that, ${lost:,} of credits is lost, so this return leaves them out.")
                food, rent, homes, care, seat, E = {}, {}, [], {}, 0, {}
        L["28"], L["29"], L["30"], L["31"] = food.get("9", 0), rent.get("12", 0), care.get("28", 0), seat
        L["32"] = C["8"] = C["11"] = E.get("7", 0)
        L["33"] = L["28"] + L["29"] + L["30"] + L["31"] + L["32"]
        L["34"] = L["27"] - L["33"]

        # The nonrefundable credit left from 2022, lines 35 and 36
        old = self.amount(q, "earned_income_credit_left_from_2022", "It's the part of Hawaii's 2022 earned income credit they haven't used yet, from the 2024 Schedule CR.")
        if old:
            E.update({"8": L["34"], "10": max(0, L["34"]), "11": old})
            E["12"] = min(E["10"], old)
            C.update({"24a": old, "24c": E["12"], "33": E["12"]})
            if E["12"] < old:
                notes.append(f"${old - E['12']:,} of their 2022 Hawaii earned income credit is lost. {year} is the last year it can be used, and only against tax.")
        L["35"] = C.get("33", 0)
        L["36"] = L["34"] - L["35"]

        # Payments, lines 37 to 49
        L["37"] = dollars(sum(self.withheld(ret, fd).values()))
        L["38"], L["39"], L["40"] = self.estimated(ret), self.last_years_credit(q, "It's line 46 of the 2024 Form N-11."), self.extension(q)
        L["41"] = L["37"] + L["38"] + L["39"] + L["40"]
        L["42"] = L["45"] = L["47a"] = max(0, L["41"] - L["36"])
        L["48"] = L["49"] = max(0, L["36"] - L["41"])
        if L["36"] - L["37"] >= data["underpayment_note_from"]:
            notes.append(f"Hawaii may add a penalty for paying too little during {year}. Form N-210 works it out, and it goes on Form N-11, line 50. This packet leaves it out.")

        if not care:            # the benefits section is still needed, the credit section isn't
            X = {k: n for k, n in X.items() if k not in ("23", "24")} if X.get("2") else {}
        X.update(care)
        sheets = {"Form N-11": L, "Schedule CR": C, **dict(zip(PLANS, plans)), "Schedule X Part I": rent, "Schedule X Part II": X, "Form N-311": food, "Form N-356": E, "State Tax Refund Worksheet": R if R["10"] else {},
                  "Hawaii Additions Worksheet": A, "Hawaii Subtractions Worksheet": S, "Student Loan Interest Deduction Worksheet": N, "Itemized Deductions Worksheet": W, "Total Itemized Deductions Worksheet": limit, "Tax on Capital Gains Worksheet": G}
        cover = [("Federal adjusted gross income (line 7)", L["7"])]
        cover += [(name, x) for name, x in (("Additions (line 11)", L["11"]), ("Income Hawaii doesn't tax (line 19)", -L["19"])) if x]
        cover += [("Hawaii adjusted gross income (line 20)", agi), ("Itemized deductions (line 22)" if itemizes else "Standard deduction (line 23)", -(itemized if itemizes else standard)), ("Exemptions (line 25)", -L["25"]), ("Taxable income (line 26)", taxable), ("Tax (line 27)", L["27"])]
        cover += [(name, x) for name, x in (("Refundable credits (line 33)", -L["33"]), ("Earned income credit left from 2022 (line 35)", -L["35"]), ("Hawaii tax withheld (line 37)", L["37"]), ("Other payments (lines 38 to 40)", L["41"] - L["37"])) if x]
        return {"refund": L["47a"], "owed": L["48"], "cover": cover, "sheets": line_sheets(LABELS, sheets, ALWAYS), "L": L, "itemizes": itemizes, "disabled": disabled, "homes": homes, "W": W, "G": G}

    # ------------------------------------------------ mailing

    def boxes(self, ret, fd, st):
        """What goes in the boxes that don't hold an amount."""
        L, people, deps, sheets, year = st["L"], fd["people"], fd["deps"], st["sheets"], ret["tax_year"]
        joint = "spouse" in people
        born = date.fromisoformat(st["data"]["born_before_for_65"])
        kids = sum(1 for d in deps if d.get("qualifying_child"))
        out = ["Open the form in Adobe Reader, not in a browser. Type whole dollars, with no commas or dollar signs. For a number below zero, put the minus sign in the small box to the left of it.",
               f"Page 1: Social Security number{'s' if joint else ''}, and the first four letters of {'each' if joint else 'your'} last name in CAPITALS. If the later pages don't fill in names and numbers by themselves, type them there too.",
               "First Time Filer: put an X there if you've never filed a Hawaii return.",
               f"Filing status: put an X on line { {'single': 1, 'mfj': 2, 'hoh': 4, 'qss': 5}[fd['status']] }."]
        if fd["status"] == "hoh":
            out.append("Line 4: if the child who makes you head of household isn't your dependent, type their full name there.")
        if fd["status"] == "qss":
            out.append("Type the date your spouse died in the boxes under the spouse's Social Security number, and leave that number out.")
        if fd["claimed"]:
            out.append("Line 6a: leave it empty. Put an X in the box above line 21 instead, because someone can claim you as a dependent.")
        else:
            old = [who for who, p in people.items() if p["_born"] < born]
            out.append(f"Lines 6a and 6b: put an X beside Yourself{' and Spouse' if joint else ''}." + (f" Also mark Age 65 or over for {' and '.join('yourself' if w == 'taxpayer' else 'your spouse' for w in old)}." if old else ""))
        if deps:
            out.append(f"Lines 6c and 6d: list each dependent with their Social Security number. Type {kids} for children and {len(deps) - kids} for other dependents." + (" There's room for six, so put the rest on a separate sheet." if len(deps) > 6 else ""))
        if st["sheets"].get("Hawaii Additions Worksheet", {}).get("l"):
            out.append(f"Line 10: type an X on the dotted line. Attach a sheet that says ${st['sheets']['Hawaii Additions Worksheet']['l'][1]:,} is employer care benefits Hawaii taxes, because Hawaii counts a student or disabled spouse as earning less each month than the IRS does.")
        if st["disabled"]:
            out.append(f"Line 25: put an X in the disability box for {' and '.join('yourself' if w == 'taxpayer' else 'your spouse' for w in st['disabled'])}.")
        how = "Capital Gains Tax Worksheet" if "27a" in L else "Tax Table" if L["26"] < st["data"]["tax_table_under"] else "Tax Rate Schedule"
        out.append(f"Line 27: put an X beside {how}.")
        if "3" in sheets.get("Form N-311", {}):
            out.append(f"Line 28: type {sheets['Form N-311']['3'][1]} in the space for DHS, etc. exemptions.")
        if L["47a"]:
            out.append("Lines 47b to 47d: type your bank's routing number, checking or savings, and your account number. Without them, or on your first Hawaii return, the refund comes by check.")
        sales = sum(c["3"] for c in fd["sc"])
        if fd["sc"]:
            out.append(f"Line 51: Yes. Type {sales:,} for gross receipts if all the work was in Hawaii, or only the Hawaii part. Add what you do, what you sell and your Hawaii Tax ID number (GE). Lines 52 and 53: No.")
        else:
            out.append("Lines 51 to 53: No.")
        out.append("Hawaii Election Campaign Fund: Yes is a choice. It doesn't change your tax or refund.")
        for plan in PLANS:
            if plan in sheets:
                out.append(f"{plan}, line 7: Yes.")
        if st["homes"]:
            out.append("Schedule X Part I, lines 1 to 3: this return qualifies. For line 4, use: " + "; ".join(f"{h['address']}, from {h['from_month']} to {h['to_month']}, ${dollars(money(h['paid'])):,} rent, owned by {h['owner']}, {h['owner_address']}" for h in st["homes"])
                       + ". Ask the owner for their Hawaii Tax ID number (GE)." + (" There's room for one home, so put the others on a separate sheet." if len(st["homes"]) > 1 else ""))
            out.append("Schedule X Part I, line 8, and Form N-311, line 2: list the names of the people counted there and how they're related to you.")
        elif "Form N-311" in sheets:
            out.append("Form N-311, lines 2 and 3: list the names of the people counted there and how they're related to you.")
        if "Schedule X Part II" in sheets:
            out.append("Schedule X Part II, line 1: type each provider's name, address, tax number and Hawaii Tax ID number (GE). Ask them for the numbers. Line 21: each person's name, birth date, school grade and Social Security number."
                       + (" There's room for two of each, so put the third on a separate sheet." if len(fd["care"]["people"]) > 2 or len(fd["care"]["providers"]) > 2 else ""))
        if "2" in sheets.get("Form N-356", {}):
            out.append("Form N-356, line 1: Yes to all three questions.")
        if st["itemizes"] and st["W"]["5"]:
            out.append(f"Itemized Deductions Worksheet, line 5: this return deducts {'sales' if fd['sa']['5a_sales'] else 'income'} tax.")
        return out

    def filing(self, ret, fd, st, private):
        L, sheets, year, joint, owed = st["L"], st["sheets"], ret["tax_year"], "spouse" in fd["people"], st["owed"]
        mail_by, due, extended = (date.fromisoformat(st["data"][k]) for k in ("credits_deadline", "due_date", "extended_due_date"))
        attach = [("Staple or tape your W-2s to the front of Form N-11,", "Copy 2 of each one, and every 1099 that shows Hawaii tax withheld.")]
        if L["31"]:
            attach.append(("Attach a copy of the car seat receipt.", "It has to say what kind of seat it is. If your name isn't on it, add a note that nobody else is claiming the credit."))
        if st["itemizes"] and st["W"].get("25"):
            attach.append(("Attach a list of the investment expenses", "on line 25 of the Itemized Deductions Worksheet, with the kind and amount of each."))
        attach.append(("Don't send the federal return.", "The state doesn't ask for it."))
        out = {
            "sign": "Form N-11, page 4", "fill_in": self.boxes(ret, fd, st),
            "print": "Use the blue Print Form button at the top of Form N-11, a color printer and white letter paper. Don't mail a photocopy.",
            "write": [("Don't change any number with a pen.", "Page 1 has a barcode that holds everything you typed, so type the change and print the whole form again. Sign by hand, in black or dark blue ink.")],
            "attach": attach, "stack": " ".join(x for x, yes in (("Schedule X is one form, so send both of its pages.", any(f.startswith("Schedule X") for f in sheets)), ("Leave out the worksheets.", any("Worksheet" in f for f in sheets))) if yes),
            "pay": "You can pay from a bank account for free at hitax.hawaii.gov. To pay by check, make it out to \"Hawaii State Tax Collector\", write your name, "
                   f"{'both Social Security numbers' if joint else 'your Social Security number'} and \"{year} Form N-11\" on it, and attach it to the front of Form N-11.",
            "address": st["data"]["mail"]["payment" if owed else "refund"],
            "online": "You can also file this return for free at hitax.hawaii.gov.",
        }
        if L["33"]:
            out["warning"] = f"Mail it by {mail_by:%B} {mail_by.day}, {mail_by.year}. After that, Hawaii won't give the ${L['33']:,} of credits on line 33. The return itself is due {due:%B} {due.day}, or {extended:%B} {extended.day} if all the tax was paid by {due:%B} {due.day}."
        else:
            out["warning"] = f"The Hawaii return is due {due:%B} {due.day}, {due.year}, later than the federal one. If all the tax was paid by then, it's due {extended:%B} {extended.day}."
        return out
