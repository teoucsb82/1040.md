"""Income without a W-2 (retirement, Social Security, unemployment, state refunds), HSAs, and the Schedule 1 adjustments."""
from datetime import date
from decimal import Decimal as D

from common import InputError, Unsupported, by_status, dollars, flag, money

# Each of these must be in return.json, so a question nobody asked can't pass for a "no".
REQUIRED = {
    "retirement_income": (list, "1099-Rs from an IRA, 401(k), pension or annuity. [] if none"),
    "ssa_1099": (list, "Forms SSA-1099 or RRB-1099. [] if none"),
    "unemployment": (list, "1099-Gs for unemployment or paid family leave. [] if none"),
    "tax_exempt_interest": (list, "1099-INT box 8 and 1099-DIV box 12. [] if none"),
    "hsa": (list, "one entry for each person with a health savings account. [] if none"),
    "state_refund": (dict, "a state income tax refund received during the year. {} if none"),
    "adjustments": (dict, "student loan interest, teacher expenses and IRA contributions. {} if none"),
}


def check_present(ret):
    missing = [f"{k} ({why})" for k, (kind, why) in REQUIRED.items() if not isinstance(ret.get(k), kind)]
    if missing:
        raise InputError("Not asked yet: " + "; ".join(missing) + ".")
    unknown = sorted(set(ret["adjustments"]) - {"student_loan_interest", "educator_expenses", "ira"})
    if unknown:
        raise InputError(f"adjustments has names this skill doesn't know: {', '.join(unknown)}.")


def owner(x, people, name):
    if x.get("owner") not in people:
        raise InputError(f"{name}: owner must be {' or '.join(people)}.")
    return x["owner"]


def birthday_plus(born, years, months):
    m = born.month - 1 + months
    y, m = born.year + years + m // 12, m % 12 + 1
    while True:
        try:
            return date(y, m, born.day)
        except ValueError:
            born = born.replace(day=born.day - 1)


# ---------------------------------------------------------------- 1099-R

def retirement(ret, fed, people, notes):
    """Form 1040 lines 4a to 5b, and what's taxed for being taken out early, by person."""
    r, year = fed["retirement"], fed["year"]
    end = date(year, 12, 31)
    total, early = {"ira": [0, 0], "pension": [0, 0]}, {}
    F, gifts = {}, {}
    for i, x in enumerate(ret["retirement_income"], 1):
        name = f"retirement_income #{i}"
        who = owner(x, people, name)
        if not x.get("payer"):
            raise InputError(f"{name}: payer is missing.")
        if x.get("kind") not in total:
            raise InputError(f"{name}: kind must be ira (the IRA/SEP/SIMPLE box is checked) or pension (anything else, including a 401(k)).")
        ira, code = x["kind"] == "ira", str(x.get("code") or "").upper()
        if not code:
            raise InputError(f"{name}: code is missing. It's in box 7.")
        if code not in ("1", "2", "4", "7", "G", "Q"):
            raise Unsupported(f"{name}: distribution code {code} (box 7) needs a rule or form this skill doesn't have.")
        if "box1" not in x:
            raise InputError(f"{name}: box1 is missing.")
        gross = dollars(money(x["box1"], f"{name} box1"))
        moved, qcd = (dollars(money(x.get(k), f"{name} {k}")) for k in ("rolled_over", "charity_direct"))
        if qcd and not ira:
            raise InputError(f"{name}: charity_direct only works from an IRA.")
        if moved and qcd:
            raise Unsupported(f"{name}: a rollover and a direct charity gift from one account need a statement with the return.")
        if moved + qcd > gross:
            raise InputError(f"{name}: more was rolled over or given away than was taken out.")
        if code == "G" and moved:
            raise InputError(f"{name}: code G is already a direct rollover, so leave rolled_over out.")
        if code == "Q":
            if not ira:
                raise InputError(f"{name}: code Q is for Roth IRAs, so kind should be ira.")
            taxable = 0
        elif ira:
            if flag(x, "nondeductible_contributions", name):
                raise Unsupported(f"{name}: some of the money going into their IRAs was already taxed, so Form 8606 has to work out the taxable part.")
            if flag(x, "converted_to_roth", name):
                raise Unsupported(f"{name}: a Roth conversion needs Form 8606.")
            taxable = 0 if code == "G" else gross - moved - qcd
        else:
            if x.get("box2a") in (None, ""):
                raise Unsupported(f"{name}: box 2a is blank, so the taxable part has to be worked out with the Simplified Method in the Form 1040 instructions.")
            taxable = dollars(money(x["box2a"], f"{name} box2a"))
            if taxable > gross:
                raise InputError(f"{name}: box 2a is more than box 1.")
            if moved and taxable != gross:
                raise Unsupported(f"{name}: a partial rollover of a partly taxed pension needs Publication 575.")
            taxable -= moved
        if qcd:
            if birthday_plus(people[who]["_born"], 70, 6) > end:
                raise InputError(f"{name}: direct charity gifts from an IRA only count after age 70 and a half.")
            gifts[who] = gifts.get(who, 0) + qcd
            F["4c_charity"] = True
        if moved or code == "G":
            F["4c_rollover" if ira else "5c_rollover"] = True
        if code == "1" and taxable:
            if birthday_plus(people[who]["_born"], 59, 6) < date(year, 1, 1):
                raise Unsupported(f"{name}: code 1 means under age 59 and a half, but they were older all year. Fixing that needs Form 5329.")
            if flag(x, "early_exception", name):
                raise Unsupported(f"{name}: an exception can lower the extra tax on early withdrawals, but it has to be claimed on Form 5329.")
            early[who] = early.get(who, 0) + taxable
        total[x["kind"]][0] += gross
        total[x["kind"]][1] += taxable
    if any(g > r["charity_direct_limit"] for g in gifts.values()):
        raise Unsupported(f"Direct charity gifts from an IRA are limited to ${r['charity_direct_limit']:,} a person.")
    if F.get("4c_rollover") and F.get("4c_charity"):
        raise Unsupported("An IRA rollover and a direct charity gift in one year need a statement with the return.")
    for kind, a, b in (("ira", "4a", "4b"), ("pension", "5a", "5b")):
        gross, taxable = total[kind]
        F[b] = taxable
        if gross != taxable:                    # line a stays blank when everything is taxable
            F[a] = gross
    if gifts:
        notes.append("Gifts sent straight from an IRA to a charity are already left out of income, so don't count them as donations too.")
    if early:
        notes.append(f"Retirement money taken out early costs an extra {r['early_percent']}%. Go through the exceptions with them "
                     "(search.py \"exceptions to the additional tax\"), because one of them would need Form 5329.")
    if ret["retirement_income"] and any(year - p["_born"].year >= r["withdrawals_start_age"] for p in people.values()):
        notes.append(f"From age {r['withdrawals_start_age']}, people have to take a minimum amount out of most retirement accounts each year. This skill doesn't check that they did.")
    return F, early


# ---------------------------------------------------------------- Social Security

def benefits(ret, people, notes):
    """Net benefits for the year, box 5 of every form."""
    total = D(0)
    for i, x in enumerate(ret["ssa_1099"], 1):
        name = f"ssa_1099 #{i}"
        owner(x, people, name)
        if "box5" not in x:
            raise InputError(f"{name}: box5 (net benefits) is missing.")
        try:
            total += money(x["box5"], f"{name} box5")
        except InputError:
            raise Unsupported(f"{name}: they paid back more than they received, which needs Publication 915.") from None
        if flag(x, "includes_earlier_years", name):
            notes.append("Some Social Security was for an earlier year. All of it is counted this year. The lump-sum election in "
                         "Publication 915 can lower the tax, but this skill doesn't work it out.")
    return dollars(total)


def taxable_benefits(net, other_income, exempt, adjustments, status, fed):
    """Social Security Benefits Worksheet, Form 1040 lines 6a and 6b. The numbers are worksheet lines."""
    r = fed["social_security"]
    w2 = D(net) / 2
    w7 = w2 + other_income + exempt - adjustments
    w8 = by_status(r["base"], status)
    if w7 <= 0 or w8 >= w7:
        return 0
    w9, w10 = w7 - w8, by_status(r["second_step"], status)
    w14 = min(w2, min(w9, D(w10)) / 2)
    w15 = max(D(0), w9 - w10) * r["most_percent"] / 100
    return dollars(min(w14 + w15, D(net) * r["most_percent"] / 100))


# ---------------------------------------------------------------- 1099-G

def unemployment(ret, people):
    got = back = D(0)
    for i, x in enumerate(ret["unemployment"], 1):
        name = f"unemployment #{i}"
        owner(x, people, name)
        if "amount" not in x:
            raise InputError(f"{name}: amount (1099-G box 1) is missing.")
        a, b = money(x["amount"], f"{name} amount"), money(x.get("repaid"), f"{name} repaid")
        if b > a:
            raise Unsupported(f"{name}: they paid back more than they received this year, which needs Publication 525.")
        got, back = got + a, back + b
    return dollars(got - back), dollars(back)


def refund(x, fed):
    """State and Local Income Tax Refund Worksheet, Schedule 1 line 1."""
    if not x:
        return 0
    amount = dollars(money(x.get("amount"), "state_refund.amount"))
    if not flag(x, "itemized_last_year", "state_refund"):
        return 0
    if not flag(x, "deducted_income_tax_last_year", "state_refund"):
        return 0                                # they deducted sales tax instead
    if flag(x, "unusual", "state_refund"):
        raise Unsupported("This state refund needs Itemized Deduction Recoveries in Publication 525, not the usual worksheet.")
    v = {}
    for k in ("line_5a", "line_5d", "line_5e", "line_17"):
        if k not in x:
            raise InputError(f"state_refund.{k} is missing. It's on last year's Schedule A.")
        v[k] = dollars(money(x[k], f"state_refund.{k}"))
    status, boxes = x.get("filing_status_last_year"), x.get("age_or_blind_boxes_last_year")
    before = fed["last_year"]
    if status not in before["standard_deduction"]:
        raise InputError("state_refund.filing_status_last_year must be single, mfj, hoh or qss.")
    if isinstance(boxes, bool) or not isinstance(boxes, int) or not 0 <= boxes <= 4:
        raise InputError("state_refund.age_or_blind_boxes_last_year must be a number from 0 to 4.")
    w1 = min(amount, v["line_5a"])
    w3 = max(0, w1 - max(0, v["line_5d"] - v["line_5e"]))
    w7 = before["standard_deduction"][status] + boxes * before["extra_standard_deduction"][status]
    return min(w3, max(0, v["line_17"] - w7))


def exempt_interest(ret):
    total = private = D(0)
    for i, x in enumerate(ret["tax_exempt_interest"], 1):
        name = f"tax_exempt_interest #{i}"
        if not x.get("payer"):
            raise InputError(f"{name}: payer is missing.")
        a, p = money(x.get("amount"), f"{name} amount"), money(x.get("private_activity"), f"{name} private_activity")
        if p > a:
            raise InputError(f"{name}: private_activity is part of amount, so it can't be larger.")
        total, private = total + a, private + p
    return dollars(total), dollars(private)


# ---------------------------------------------------------------- Form 8889

def hsa(ret, fed, people, w2s, status, notes):
    """{person: Form 8889 lines}"""
    r, year, out = fed["hsa"], fed["year"], {}
    from_work = {}
    for w in w2s:
        from_work[w["owner"]] = from_work.get(w["owner"], D(0)) + money((w.get("box12") or {}).get("W"), "box 12 code W")
    entries = {}
    for i, x in enumerate(ret["hsa"], 1):
        who = owner(x, people, f"hsa #{i}")
        if who in entries:
            raise InputError(f"There are two hsa entries for the {who}. Add their accounts together.")
        months = x.get("coverage_by_month")
        if not isinstance(months, list) or len(months) != 12 or set(months) - {"self", "family", "none"}:
            raise InputError(f"hsa #{i}: coverage_by_month needs 12 answers, January to December, each self, family or none. "
                             "Use none for a month without a high-deductible plan, or on Medicare.")
        entries[who] = (x, months)
    for who, amount in from_work.items():
        if amount and who not in entries:
            raise InputError(f"A W-2 for the {who} has code W, so they have a health savings account. Add it to hsa.")
    both = len(entries) == 2
    family = any("family" in m for _, m in entries.values())
    for who, (x, months) in entries.items():
        name, born = f"hsa ({who})", people[who]["_born"]
        older = year - born.year >= r["extra_from_age"]
        for k, why in (("failed_testing_period", "Losing high-deductible coverage too soon after a full-year contribution"),
                       ("funded_from_ira", "Moving money from an IRA into an HSA")):
            if flag(x, k, name):
                raise Unsupported(f"{why} needs parts of Form 8889 this skill doesn't fill in.")
        kinds = set(months) - {"none"}
        if status == "mfj" and older and len(kinds) == 2:
            raise Unsupported(f"{name}: switching between self-only and family coverage, while married and {r['extra_from_age']} or older, needs a worksheet this skill doesn't have.")
        if both and family and "self" in kinds:
            raise Unsupported(f"{name}: when one spouse has family coverage, both count as having it. If that was true all year, enter family for both. If not, this needs a closer look.")
        add_on_line_3 = r["extra"] if older and not (status == "mfj" and "family" in kinds) else 0
        per = {k: r[k] + add_on_line_3 for k in ("self", "family")}
        L = {"family": months[11] == "family" or (months[11] == "none" and months.count("family") > months.count("self"))}
        L["self"] = not L["family"]
        by_month = dollars(D(sum(per.get(m, 0) for m in months)) / 12)
        L["3"] = by_month if months[11] == "none" else max(by_month, per[months[11]])
        full = months[11] != "none" or "none" not in months
        L["5"] = L["6"] = L["3"]
        if both and family:
            if not full:
                raise Unsupported(f"{name}: splitting the family limit for part of a year needs a worksheet this skill doesn't have.")
            share = x.get("family_limit_share")
            L["6"] = dollars(D(L["5"]) / 2) if share is None else dollars(money(share, f"{name} family_limit_share"))
        if older and status == "mfj" and "family" in kinds:
            L["7"] = r["extra"] if full else dollars(D(r["extra"]) * months.count("family") / 12)
        L["8"] = L["6"] + L.get("7", 0)
        L["2"] = dollars(money(x.get("contributions"), f"{name} contributions"))
        L["9"] = L["11"] = dollars(from_work.get(who, 0))
        L["12"] = max(0, L["8"] - L["11"])
        L["13"] = min(L["2"], L["12"])
        if L["2"] and people[who]["can_be_claimed_as_dependent"]:
            raise Unsupported(f"{name}: someone who can be claimed as a dependent can't deduct HSA contributions.")
        if L["2"] > L["12"] or L["9"] > L["8"]:
            raise Unsupported(f"{name}: ${L['2'] + L['9']:,} went in, but the limit is ${L['8']:,}. They can usually avoid a penalty by taking the extra out "
                              f"before the due date. If they do, leave it out of contributions. Otherwise it needs Form 5329.")
        if (L["2"] + L["9"]) > by_month + L.get("7", 0) and "none" in months and not (both and family):
            notes.append(f"The {who}'s HSA contributions count on being covered for the whole year because of December. They have to keep a high-deductible "
                         f"plan through December {year + 1}, or part of it gets taxed.")
        L["14a"], L["14b"] = (dollars(money(x.get(k), f"{name} {k}")) for k in ("distributions", "rolled_over"))
        if L["14b"] > L["14a"]:
            raise InputError(f"{name}: rolled_over is more than distributions.")
        L["14c"] = L["14a"] - L["14b"]
        if L["14c"]:
            if "medical_expenses" not in x:
                raise InputError(f"{name}: medical_expenses is missing. Ask how much of the money taken out paid for medical care.")
            L["15"] = min(L["14c"], dollars(money(x["medical_expenses"], f"{name} medical_expenses")))
            L["16"] = L["14c"] - L["15"]
            if L["16"]:
                if year - born.year > 65 or flag(x, "disabled", name):
                    L["17a"] = True
                elif year - born.year == 65:
                    raise Unsupported(f"{name}: they turned 65 this year, so the extra tax depends on when each withdrawal was made.")
                else:
                    L["17b"] = dollars(D(L["16"]) * r["misuse_percent"] / 100)
        out[who] = L
    if both and family and sum(L["6"] for L in out.values()) > max(L["5"] for L in out.values()):
        raise InputError("The two family_limit_share amounts add up to more than the family limit.")
    return out


# ---------------------------------------------------------------- adjustments

def educator(x, people, fed):
    given = x.get("educator_expenses") or {}
    if set(given) - set(people):
        raise InputError(f"adjustments.educator_expenses is by person: {' or '.join(people)}.")
    return dollars(sum((min(money(v, "educator_expenses"), D(fed["educator_limit"])) for v in given.values()), D(0)))


def ira_covered(x):
    return any(p.get("covered_by_work_plan") for p in (x.get("ira") or {}).values() if isinstance(p, dict))


def ira_deduction(x, people, status, before, earned, fed):
    """IRA Deduction Worksheet, Schedule 1 line 20. before is income less the other adjustments, line 5."""
    given = x.get("ira") or {}
    if not given:
        return 0
    if set(given) != set(people):
        raise InputError(f"adjustments.ira needs an entry for each person ({', '.join(people)}), with 0 for anyone who put nothing in.")
    r, year = fed["ira"], fed["year"]
    put = {who: {k: dollars(money(p.get(k), f"adjustments.ira.{who}.{k}")) for k in ("traditional", "roth")} for who, p in given.items()}
    covered = {who: flag(p, "covered_by_work_plan", f"adjustments.ira.{who}") for who, p in given.items()}
    limit = {who: r["limit"] + (r["extra"] if year - people[who]["_born"].year >= r["extra_from_age"] else 0) for who in people}
    for who, p in put.items():
        if p["traditional"] + p["roth"] > limit[who]:
            raise Unsupported(f"The {who} put more than ${limit[who]:,} into IRAs. Taking the extra out before the due date usually avoids a penalty. Otherwise it needs Form 5329.")
    if not any(p["traditional"] for p in put.values()):
        return 0
    if status == "mfj" and any(p["traditional"] for p in put.values()) and any(p["roth"] for p in put.values()):
        raise Unsupported("Traditional and Roth IRA contributions on one joint return need the worksheets in Publication 590-A.")
    if earned < sum(limit.values()) and (status == "mfj" or earned < put["taxpayer"]["traditional"] + put["taxpayer"]["roth"]):
        raise Unsupported("IRA contributions are limited by earned income here, which needs the worksheet in Publication 590-A.")
    total = 0
    for who, p in put.items():
        most = limit[who]
        if any(covered.values()):
            top, width = by_status(r["phaseout_ends"], status), by_status(r["phaseout_width"], status)
            if not covered[who]:
                top, width = r["spouse_covered_ends"], r["spouse_covered_width"]
            room = top - before
            if room <= 0:
                most = 0
            elif room < width:
                # The worksheet's 70%, 80%, 35% and 40% are the limit divided by the width of the phaseout.
                most = max(r["minimum_deduction"], -(-D(room) * limit[who] / width // 10) * 10)
                most = min(limit[who], int(most))
        if p["traditional"] > most:
            raise Unsupported(f"Only ${most:,} of the {who}'s ${p['traditional']:,} IRA contribution is deductible. The rest has to be reported on Form 8606. "
                              "Before the due date, they can also ask the bank to treat it as a Roth contribution, if their income allows one.")
        total += p["traditional"]
    return total


def student_loan(x, before, status, claimed, fed):
    """Student Loan Interest Deduction Worksheet, Schedule 1 line 21."""
    paid = money(x.get("student_loan_interest"), "student_loan_interest")
    if not paid:
        return 0
    if claimed:
        raise InputError("Someone who can be claimed as a dependent can't deduct student loan interest. Take it out.")
    r = fed["student_loan"]
    w1, over = min(paid, D(r["limit"])), before - by_status(r["phaseout_starts"], status)
    if over <= 0:
        return dollars(w1)
    share = min(D(1), D(over) / by_status(r["phaseout_width"], status))
    return dollars(w1 - w1 * share)
