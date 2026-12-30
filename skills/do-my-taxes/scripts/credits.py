"""Schedule 3: college (Form 8863), child care (Form 2441), saver's credit (Form 8880), Marketplace insurance (Form 8962), and extra Social Security tax."""
from datetime import date
from decimal import ROUND_HALF_UP, Decimal as D

from common import InputError, Unsupported, by_status, dollars, flag, money

# Each of these must be in return.json, so a question nobody asked can't pass for a "no".
REQUIRED = {
    "education": (list, "one entry for each person in college or a job-skills course. [] if none"),
    "care": (dict, "child care, day camp or care for a disabled adult, so they could work. {} if none"),
    "marketplace": (dict, "health insurance from HealthCare.gov or a state exchange, Form 1095-A. {} if none"),
}
SAVINGS_CODES = ("D", "E", "G", "S", "AA", "BB", "EE")      # W-2 box 12: what the worker chose to put in a plan


def check_present(ret):
    missing = [f"{k} ({why})" for k, (kind, why) in REQUIRED.items() if not isinstance(ret.get(k), kind)]
    if missing:
        raise InputError("Not asked yet: " + "; ".join(missing) + ".")


def person(who, people, deps, name):
    """The person behind "taxpayer", "spouse" or "dependent 1"."""
    if who in people:
        return people[who]
    word, _, n = str(who).partition(" ")
    if word == "dependent" and n.isdigit() and 1 <= int(n) <= len(deps):
        return deps[int(n) - 1]
    raise InputError(f"{name}: say who it is with taxpayer, spouse, or dependent 1 (the first one in dependents).")


def whole(x, key, name):
    return dollars(money(x.get(key), f"{name} {key}"))


def excess_social_security(w2s, fed):
    """Schedule 3 line 11. It only happens with two or more employers."""
    most, total = D(fed["social_security_wage_base"]) * D("0.062"), 0
    for who in {w["owner"] for w in w2s}:
        paid = [money(w["box4"]) for w in w2s if w["owner"] == who]
        if any(x > most + 1 for x in paid):
            raise Unsupported(f"One employer withheld too much Social Security tax for the {who}. Only the employer can fix that, with a refund or a corrected W-2.")
        if sum(paid) > most + 1:
            total += dollars(sum(paid) - most)
    return total


# ---------------------------------------------------------------- Form 2441

def care_rate(agi, status, rates):
    """Percent of the cost that comes back. It drops one point for each step of income, or part of one."""
    percent = rates["most"]
    for r in rates["steps"]:
        over = max(0, agi - by_status(r["over"], status))
        percent -= min(-(-over // by_status(r["per"], status)), r["points"])
    return percent


def care(ret, people, deps, w2s, earned, status, fed, notes):
    """Form 2441 up to the lines that need AGI. earned is {person: earnings}."""
    x, r, year = ret["care"], fed["care"], fed["year"]
    benefits = {}
    for i, w in enumerate(w2s, 1):
        b = money(w.get("box10"), f"W-2 #{i} box10")
        if b > r["benefits_limit"]:
            raise Unsupported(f"W-2 #{i}: box 10 is over ${r['benefits_limit']:,}, so part of it may already be in box 1. That needs a closer look.")
        benefits[w["owner"]] = benefits.get(w["owner"], D(0)) + b
    got = dollars(sum(benefits.values(), D(0)))
    if not x:
        if got:
            raise InputError("W-2 box 10 shows dependent care benefits, so care has to be filled in. Without it, all of that money gets taxed.")
        return None
    if money(x.get("paid_for_last_year"), "care.paid_for_last_year"):
        raise Unsupported(f"Child care from {year - 1} that was paid for in {year} needs Worksheet A in the Form 2441 instructions.")
    providers, rows = x.get("providers") or [], x.get("people") or []
    if len(providers) > 3 or len(rows) > 3:
        raise Unsupported("More than three care providers, or three people cared for, needs an extra statement.")
    if bool(providers) != bool(rows) or not (rows or got):
        raise InputError("care needs both providers and people.")
    out = {"providers": [], "people": []}
    for i, p in enumerate(providers, 1):
        name = f"care provider #{i}"
        if not p.get("name") or not p.get("address"):
            raise InputError(f"{name}: name or address is missing.")
        if flag(p, "household_employee", name):
            raise Unsupported(f"{name}: someone who works in their home may be a household employee, which needs Schedule H.")
        if flag(p, "relative_who_cannot_count", name):
            raise InputError(f"{name}: pay to a spouse, the child's parent, their own child under 19, or a dependent doesn't count. Take it out.")
        out["providers"].append({**p, "paid": whole(p, "paid", name)})
    seen = set()
    for i, p in enumerate(rows, 1):
        name = f"care person #{i}"
        who = person(p.get("who"), people, deps, name)
        if p["who"] == "taxpayer" or p["who"] in seen:
            raise InputError(f"{name}: each person is listed once, and the taxpayer can't be one of them.")
        seen.add(p["who"])
        disabled = flag(p, "cannot_care_for_self", name)
        if not disabled and (p["who"] == "spouse" or year - who["_born"].year > 13):
            raise InputError(f"{name}: care only counts for a child under 13, or someone who can't care for themselves.")
        if not disabled and year - who["_born"].year == 13:
            notes.append(f"{who['first']} turned 13 in {year}, so only care before that birthday counts.")
        if p["who"] != "spouse" and not who["lived_with_you_over_half_year"]:
            raise Unsupported(f"{name}: they didn't live there more than half the year, so their care doesn't count.")
        out["people"].append({**p, "first": who["first"], "last": who["last"], "_born": who["_born"], "expenses": whole(p, "expenses", name),
                              "over_12": disabled and year - who["_born"].year > 12})
    cost = sum(p["expenses"] for p in out["people"])
    if not got and cost > sum(p["paid"] for p in out["providers"]):
        raise InputError("care: the people's expenses add up to more than the providers were paid.")

    most, L = r["one"] if len(rows) == 1 else r["two_or_more"], {}
    earned = dict(earned)
    helped = x.get("student_or_disabled") or {}
    if set(helped) - set(people) or len(helped) > 1:
        raise Unsupported("care.student_or_disabled can only be for one spouse. If both were, it has to be worked out month by month.")
    if helped and status != "mfj":
        raise InputError("care.student_or_disabled is only for joint returns. A single parent needs real earnings.")
    for who, months in helped.items():
        # The IRS counts at least this much for each month as a full-time student or disabled.
        if not isinstance(months, list) or not 1 <= len(months) <= 12:
            raise InputError("care.student_or_disabled needs what they earned in each of those months, such as [0, 0, 0, 0, 0].")
        least, pay = r["student_month"] * (1 if len(rows) == 1 else 2), [money(m, "care.student_or_disabled") for m in months]
        earned[who] += dollars(sum((max(m, D(least)) - m for m in pay), D(0)))
        out["deemed"] = True
    mine = max(0, earned["taxpayer"])
    theirs = max(0, earned["spouse"]) if "spouse" in people else mine
    taxable = 0
    if got:
        b = x.get("benefits") or {}
        for k in ("carried_in", "forfeited", "expenses_incurred"):
            if k not in b:
                raise InputError(f"care.benefits.{k} is missing. Enter 0 if none.")
        L["12"], L["13"], L["14"], L["16"] = got, whole(b, "carried_in", "care.benefits"), whole(b, "forfeited", "care.benefits"), whole(b, "expenses_incurred", "care.benefits")
        if L["14"] > L["12"] + L["13"]:
            raise InputError("care.benefits.forfeited is more than the benefits.")
        L["15"] = L["12"] + L["13"] - L["14"]
        L["17"] = min(L["15"], L["16"])
        L["18"], L["19"] = mine, theirs
        L["20"], L["21"] = min(L["17"], mine, theirs), r["benefits_limit"]
        L["22_no"], L["23"], L["24"] = True, L["15"], 0
        L["25"] = min(L["20"], L["21"])
        L["26"] = taxable = max(0, L["23"] - L["25"])
        L["27"], L["28"] = most if rows else 0, L["25"]
        L["29"] = max(0, L["27"] - L["28"])
        left = L["28"]                          # line 2 leaves out what the benefits paid for
        for p in out["people"]:
            cut = min(left, p["expenses"])
            p["expenses"], left = p["expenses"] - cut, left - cut
        L["30"] = sum(p["expenses"] for p in out["people"])
        L["31"] = L["3"] = min(L["29"], L["30"])
        first = max(benefits, key=lambda k: benefits[k])
        if len([k for k in benefits if benefits[k]]) > 1 and taxable:
            raise Unsupported("Both spouses had dependent care benefits and part is taxable, so it has to be split between them by hand.")
        mine, theirs = (mine + taxable * (first == "taxpayer"), theirs + taxable * (first == "spouse")) if "spouse" in people else (mine + taxable,) * 2
    else:
        L["3"] = min(most, cost)
    L["4"], L["5"] = mine, theirs
    L["6"] = min(L["3"], mine, theirs)
    out.update(lines=L, taxable=taxable)
    return out


def care_credit(x, agi, room, status, fed):
    """Lines 7 to 11, once AGI and the tax are known. room is the credit limit worksheet."""
    L, rates = x["lines"], fed["care"]["rates"]
    if not L["6"]:
        return 0
    L["7"], percent = agi, care_rate(agi, status, rates)
    L["8"] = f"{percent:02d}"
    L["9a"] = L["9c"] = dollars(D(L["6"]) * percent / 100)
    L["10"] = max(0, room)
    L["11"] = min(L["9c"], L["10"])
    return L["11"]


# ---------------------------------------------------------------- Form 8863

def age_at_end(born, year):
    """The IRS counts a birthday on January 1 as the day before."""
    return year - born.year + (born.month == 1 and born.day == 1)


def education(ret, people, deps, status, fed, notes):
    """Part III of Form 8863 for each student."""
    r, out = fed["education"], []
    if ret["education"] and any(p["can_be_claimed_as_dependent"] for p in people.values()):
        raise InputError("Someone who can be claimed as a dependent can't take an education credit. The parent who claims them can. Set education to [].")
    seen = set()
    for i, x in enumerate(ret["education"], 1):
        name = f"education #{i}"
        who = person(x.get("student"), people, deps, name)
        if x["student"] in seen:
            raise InputError(f"{name}: put everything for one student in one entry.")
        seen.add(x["student"])
        for k in ("paid", "other_books", "tax_free_help"):
            if k not in x:
                raise InputError(f"{name}: {k} is missing. Enter 0 if none.")
        paid, books, aid = (whole(x, k, name) for k in ("paid", "other_books", "tax_free_help"))
        if x["student"] in people and aid > paid + books:
            raise Unsupported(f"{name}: scholarships came to more than the school costs, so part of them may be taxable income. See Publication 970.")
        years = x.get("earlier_american_opportunity_years")
        if isinstance(years, bool) or not isinstance(years, int) or years < 0:
            raise InputError(f"{name}: earlier_american_opportunity_years must be a number. It's how many earlier returns claimed the American opportunity credit for them.")
        schools = x.get("schools") or []
        if not schools:
            raise InputError(f"{name}: schools is missing.")
        if len(schools) > 2:
            raise Unsupported(f"{name}: more than two schools needs an extra page.")
        for s in schools:
            if not s.get("name") or not s.get("address"):
                raise InputError(f"{name}: each school needs a name and address.")
            for k in ("form_1098t_this_year", "form_1098t_last_year_box_7"):
                flag(s, k, f"{name} school")
            ein = str(s.get("ein") or "")
            if ein and (len(ein) != 10 or ein[2] != "-" or not ein.replace("-", "").isdigit()):
                raise InputError(f"{name}: write the school's EIN like 12-3456789. It's on Form 1098-T.")
        s = {"first": who["first"], "last": who["last"], "student": x["student"], "schools": schools, "23": years >= r["american_years"],
             "24": flag(x, "half_time_in_degree_program", name), "25": flag(x, "finished_four_years_before", name), "26": flag(x, "drug_felony", name)}
        if s["24"] and not (s["23"] or s["25"] or s["26"]):
            cost = max(0, paid + books - aid)
            if cost and not all(c.get("ein") for c in schools):
                raise InputError(f"{name}: the American opportunity credit needs each school's EIN. It's on Form 1098-T.")
            s["27"] = min(cost, r["american_full"] + r["american_part"])
            s["28"] = max(0, s["27"] - r["american_full"])
            s["29"] = dollars(D(s["28"]) * r["american_part_percent"] / 100)
            s["30"] = s["27"] if not s["28"] else r["american_full"] + s["29"]
        else:
            s["31"] = max(0, paid - aid)
        if s.get("27") or s.get("31"):
            out.append(s)
            if not any(c["form_1098t_this_year"] for c in schools):
                notes.append(f"{who['first']} has no Form 1098-T. The credit usually needs one, unless the school didn't have to send it. Ask the school first.")
    return out


def education_credit(ret, students, agi, room, people, status, fed, notes):
    """Parts I and II. Returns the form's lines, or None if nothing is left after the income limit."""
    r = fed["education"]
    if not students:
        return None
    top, width = by_status(r["phaseout_ends"], status), by_status(r["phaseout_width"], status)
    if agi >= top:
        notes.append(f"Income is ${top:,} or more, so there's no education credit.")
        return None
    share = min(D(1), D(top - agi) / width).quantize(D("0.00001"), ROUND_HALF_UP)

    def cut(L, a, at):
        """Six lines in each part work out how much income shrinks the credit."""
        L.update({at[0]: top, at[1]: agi, at[2]: top - agi, at[3]: width})
        L[f"{at[4]}_whole"], L[f"{at[4]}_part"] = ("1", "000") if share == 1 else ("0", str(share)[2:])
        return dollars(D(a) * share)
    L = {"students": students, "8": 0, "9": 0, "18": 0}
    L["1"], L["10"] = sum(s.get("30", 0) for s in students), sum(s.get("31", 0) for s in students)
    if L["1"]:
        L["7"] = cut(L, L["1"], "23456")
        L["7_box"] = False
        young = age_at_end(people["taxpayer"]["_born"], fed["year"])
        if young < 24 and status != "mfj":
            x = ret.get("under_24")
            if not isinstance(x, dict):
                raise InputError("The taxpayer is under 24, so under_24 is needed: full_time_student, earned_half_of_support and parent_alive.")
            student, half, parent = (flag(x, k, "under_24") for k in ("full_time_student", "earned_half_of_support", "parent_alive"))
            L["7_box"] = parent and (young < 18 or (not half and (young == 18 or student)))
        L["8"] = 0 if L["7_box"] else dollars(D(L["7"]) * r["refundable_percent"] / 100)
        L["9"] = L["7"] - L["8"]
    if L["10"]:
        L["11"] = min(L["10"], r["lifetime_most"])
        L["12"] = dollars(D(L["11"]) * r["lifetime_percent"] / 100)
        L["18"] = cut(L, L["12"], ("13", "14", "15", "16", "17"))
    L["19"] = min(L["9"] + L["18"], max(0, room))
    return L if L["8"] or L["19"] else None


# ---------------------------------------------------------------- Form 8880

def savers(ret, people, w2s, agi, room, status, claimed, fed, notes):
    r = fed["savers"]
    tiers = by_status(r["tiers"], status)
    if agi > tiers[-1][0] or claimed or room <= 0:
        return None
    ira, extra = ret["adjustments"].get("ira") or {}, ret.get("retirement_savings") or {}
    put, work = {}, {}
    for who, p in people.items():
        x = ira.get(who) or {}
        put[who] = dollars(money(x.get("traditional")) + money(x.get("roth")))
        work[who] = dollars(sum((money((w.get("box12") or {}).get(c)) for w in w2s if w["owner"] == who for c in SAVINGS_CODES), D(0))
                            + money((extra.get(who) or {}).get("other_contributions"), "retirement_savings other_contributions"))
        if p["_born"] >= date.fromisoformat(r["born_before"]):
            put[who] = work[who] = 0
    if not any(put.values()) and not any(work.values()):
        return None
    for who in people:
        x = extra.get(who)
        if not isinstance(x, dict) or "distributions" not in x:
            raise InputError(f"Good news: they may get the saver's credit, for putting money into a retirement plan. It needs retirement_savings.{who}: full_time_student "
                             f"(during any 5 months), and distributions (taken from retirement accounts after {fed['year'] - 3}, up to the return's due date, without rollovers).")
        if flag(x, "full_time_student", f"retirement_savings.{who}"):
            put[who] = work[who] = 0
    taken = sum(whole(extra[who], "distributions", f"retirement_savings.{who}") for who in people)
    L = {}
    for who, c in zip(people, "ab"):
        L[f"1{c}"], L[f"2{c}"] = put[who], work[who]
        L[f"3{c}"] = put[who] + work[who]
        L[f"4{c}"] = taken
        L[f"5{c}"] = max(0, L[f"3{c}"] - taken)
        L[f"6{c}"] = min(L[f"5{c}"], r["most_each"])
    L["7"] = L["6a"] + L.get("6b", 0)
    if not L["7"]:
        return None
    L["8"] = agi
    tenths = next(t for top, t in tiers if agi <= top)
    L["9"], L["10"] = str(tenths), dollars(D(L["7"]) * tenths / 10)
    L["11"], L["12"] = room, min(L["10"], room)
    return L


# ---------------------------------------------------------------- Form 8962

def applicable_figure(percent, bands):
    """Table 2 in the Form 8962 instructions, as a fraction of income."""
    for start, end, low, high in bands:
        if percent < end or end == bands[-1][1]:
            n = low + (high - low) * D(min(percent, end) - start) / (end - start)
            return (n / 100).quantize(D("0.0001"), ROUND_HALF_UP)


def marketplace(ret, F, people, deps, claimed, status, fed, notes):
    """Form 8962. Line 26 comes back to them, and line 29 gets paid back."""
    x, r = ret["marketplace"], fed["marketplace"]
    if not x:
        return None
    policies = x.get("policies") or []
    if not policies:
        raise InputError("marketplace.policies is missing. It needs one entry for each Form 1095-A.")
    if claimed:
        raise Unsupported("Someone who can be claimed as a dependent reports Marketplace insurance on the other person's return.")
    for k, why in (("shared_with_another_family", "Someone on the policy is on a different tax return, so the amounts have to be divided (Form 8962 Part IV)."),
                   ("other_coverage_offered", "Someone on the policy could have had coverage from a job, Medicare, Medicaid or a health reimbursement arrangement in one of those months. "
                                              "Those months may not count, which needs Publication 974."),
                   ("changes_not_reported", "Column B on Form 1095-A may be wrong. Look up the right second lowest cost silver plan at HealthCare.gov/tax-tool or the state exchange, enter it, then set changes_not_reported to false."),
                   ("someone_not_lawfully_present", "Coverage for someone who isn't lawfully present needs Publication 974.")):
        if flag(x, k, "marketplace"):
            raise Unsupported(why)
    if flag(x, "married_this_year", "marketplace"):
        notes.append("They married this year, so the alternative calculation in Form 8962 Part V may lower what they pay back. This skill doesn't work it out.")
    months = []
    for m in range(12):
        premium = help_paid = 0
        silver = set()
        for i, p in enumerate(policies, 1):
            rows = p.get("months")
            if not isinstance(rows, list) or len(rows) != 12 or any(not isinstance(q, list) or len(q) != 3 for q in rows):
                raise InputError(f"marketplace policy #{i}: months needs 12 rows, January to December, each [column A, column B, column C] from Form 1095-A lines 21 to 32.")
            a, b, c = (dollars(money(v, f"marketplace policy #{i}")) for v in rows[m])
            premium, help_paid = premium + a, help_paid + c
            if a:
                silver.add(b)
        if len(silver) > 1:
            raise Unsupported("Two policies show a different column B for the same month. That happens with two states or two households, and needs a closer look.")
        if silver == {0}:
            raise InputError("Column B is blank or 0 for a month with coverage. Look up the second lowest cost silver plan at HealthCare.gov/tax-tool or the state exchange.")
        months.append((premium, silver.pop() if silver else 0, help_paid))
    if not any(any(m) for m in months):
        raise InputError("marketplace: every month is zero.")
    paid = sum(m[2] for m in months)

    L = {"1": str(len(people) + len(deps)), "2a": F["11a"] + F["2a"] + F["6a"] - F["6b"], "2b": 0}
    if deps:
        if "dependents_income" not in x:
            raise InputError("marketplace.dependents_income is missing. It's the income of any dependent who has to file a return. Enter 0 if none has to.")
        L["2b"] = whole(x, "dependents_income", "marketplace")
    L["3"] = max(0, L["2a"] + L["2b"])
    place = {"AK": "alaska", "HI": "hawaii"}.get(ret["address"]["state"], "other")
    line = r["poverty"][place]
    L[f"4_{place}"], L["4"] = True, line["first"] + line["each_more"] * (int(L["1"]) - 1)
    percent = 100 * L["3"] // L["4"]
    over = 100 * L["3"] > 400 * L["4"]
    L["5"] = str(401 if over else percent)
    if percent < 100:
        if not paid or not flag(x, "marketplace_expected_100_percent", "marketplace"):
            raise Unsupported("Income is below the poverty line, so the premium credit only applies in special cases. See the Form 8962 instructions for line 6.")
    stopped = over and r["stops_over_400"]
    L["6_yes"], L["6_no"] = stopped, not stopped
    rows, each = {}, 0
    if not stopped:
        figure = applicable_figure(min(percent, 400), r["bands"])
        L["7"], L["8a"] = str(figure), dollars(L["3"] * figure)
        L["8b"] = each = dollars(D(L["8a"]) / 12)

    def row(a, b, c, f):
        d = max(0, b - c)
        return {"a": a, "b": b, "c": c, "d": d, "e": min(a, d), "f": f}
    same = len({m[:2] for m in months}) == 1
    L["9_no"], L["10_yes"], L["10_no"] = True, same and not stopped, not same or stopped
    if stopped:
        rows = {str(12 + i): {"f": m[2]} for i, m in enumerate(months) if m[2]}
    elif same:
        rows["11"] = row(sum(m[0] for m in months), sum(m[1] for m in months), L["8a"], paid)
    else:
        rows = {str(12 + i): row(m[0], m[1], each, m[2]) for i, m in enumerate(months) if m[0] or m[2]}
    L["rows"] = rows
    L["24"], L["25"] = sum(q.get("e", 0) for q in rows.values()), sum(q["f"] for q in rows.values())
    if not L["24"] and not L["25"]:
        notes.append("Their income is too high for a Marketplace premium credit, and none was paid ahead, so Form 8962 isn't needed.")
        return None
    if L["24"] >= L["25"]:
        L["26"] = L["24"] - L["25"]
        return L
    L["27"] = L["25"] - L["24"]
    cap = next((c for below, c in r["repayment_limits"] if percent < below), None) if not over else None
    L["28"] = by_status(cap, status) if cap else None
    L["29"] = min(L["27"], L["28"]) if cap else L["27"]
    return L
