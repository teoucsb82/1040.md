"""Form 1120, California Form 100 and the Delaware franchise tax for a small C corporation.

Amounts come from data/YEAR. Anything this doesn't handle raises Unsupported, because a return that stops is better than a wrong one.
"""
from datetime import date
from decimal import Decimal as D
from math import ceil

from common import InputError, Unsupported, day, dollars, flag, load, money

# Asked one by one. Every answer must be a real yes or no, and a yes stops the return.
SCREENING = {
    "s_corporation_or_llc": "An S corporation, or an LLC taxed any other way than as a C corporation",
    "fiscal_year": "A tax year that doesn't end December 31",
    "subsidiary_or_controlled_group": "A parent company, a subsidiary, or the same few people owning another corporation too",
    "owns_other_businesses": "The company owns part of another corporation, partnership or trust",
    "foreign_activity": "Income, workers, contractors doing research, accounts or owners' loans outside the US",
    "sold_property_or_investments": "Sales of stock, equipment, crypto or other property, or receiving crypto",
    "bought_equipment": "Equipment, vehicles or other property that has to be depreciated, now or from earlier years",
    "rental_or_royalty_income": "Rent or royalty income",
    "tax_credits": "Tax credits, including the research credit",
    "old_research_costs": "Research or software costs from 2022 to 2024 that are still being written off",
    "ownership_change": "Owners holding 80% or more of the stock changed this year, or a big ownership shift while carrying losses forward",
    "sold_or_received_assets": "Most of the assets were sold, or someone traded property worth over $1 million for stock",
    "special_corporation": "A bank, insurer, co-op, nonprofit, real estate or investment company, farm, or cannabis business",
    "disaster_or_law_enforcement_items": "Disaster losses, fines, settlements, lobbying or tax shelters",
    "public_or_bond_issuer": "Stock traded on an exchange, or bonds sold to the public",
    "federal_tax_audit": "An IRS audit of this company, now or before",
    "dividends_over_profits": "Dividends or other payouts to owners during the year",
    "amended_return": "Changing a return that was already filed",
}
BEFORE_OPENING = ("taxes", "interest", "charity", "research_us")     # deductible even before the business opens
EXPENSES = {"officer_pay": "12", "wages": "13", "repairs": "14", "rent": "16", "interest": "18", "advertising": "22", "retirement_plans": "23", "employee_benefits": "24"}
LISTED = ("other", "taxes")
KNOWN = set(EXPENSES) | set(LISTED) | {"charity", "meals", "research_us", "startup_costs", "organization_costs"}


def need(obj, key, where):
    if obj.get(key) in (None, ""):
        raise InputError(f"{where}.{key} is missing.")
    return obj[key]


def itemized(rows, where):
    return [(str(need(r, "what", f"{where} #{i}")), dollars(money(r.get("amount"), f"{where} #{i} amount"))) for i, r in enumerate(rows or [], 1)]


def known(obj, keys, where):
    extra = set(obj) - set(keys)
    if extra:
        raise InputError(f"{where} has entries this skill doesn't know: {', '.join(sorted(extra))}.")


def first_year_split(cost, first_month, months_open, d):
    """Sections 195 and 248: part now, the rest over 180 months."""
    now = min(cost, max(D(0), d["startup_first_year"] - max(D(0), cost - d["startup_phaseout"])))
    monthly = (cost - now) / d["startup_months"]
    return dollars(now), cost - now, dollars(monthly * months_open)


def amortization(ret, year, opened, d):
    """Rows for Form 4562 Part VI, and the first-year deduction of up to $5,000 for each kind of cost."""
    ex = ret.get("expenses") or {}
    rows, now, waiting = [], [], []
    for key, name, section in (("startup_costs", "Start-up costs", "195"), ("organization_costs", "Organizational costs", "248")):
        cost = money(ex.get(key), f"expenses.{key}")
        if not cost:
            continue
        if opened is None:
            waiting.append((name, dollars(cost)))
        elif opened.year != year:
            raise InputError(f"expenses.{key} is only for the year the business opened. Put costs from the opening year in earlier_startup_costs.")
        else:
            first, rest, amount = first_year_split(cost, opened.month, 13 - opened.month, d)
            now.append((f"{name}, first-year amount (section {section})", first))
            if rest:
                rows.append({"what": name, "begins": opened.strftime("%m/%Y"), "cost": dollars(rest), "section": section, "period": f"{d['startup_months']} mo", "amount": amount})
    old = D(0)
    for i, r in enumerate(ret.get("earlier_startup_costs") or [], 1):
        where = f"earlier_startup_costs #{i}"
        known(r, ("kind", "total_cost"), where)
        if opened is None or opened.year >= year:
            raise InputError(f"{where}: the business has to have opened before {year}.")
        _, rest, _ = first_year_split(money(need(r, "total_cost", where), where), opened.month, 0, d)
        gone = (year - opened.year - 1) * 12 + 13 - opened.month
        old += rest / d["startup_months"] * max(0, min(12, d["startup_months"] - gone))
    return {"rows": rows, "old": dollars(old), "now": now, "waiting": waiting, "total": sum(r["amount"] for r in rows) + dollars(old)}


def carryovers(rows, where, year):
    out = []
    for i, r in enumerate(rows or [], 1):
        y = r.get("year")
        if not isinstance(y, int) or isinstance(y, bool) or y >= year:
            raise InputError(f"{where} #{i}.year must be a year before {year}.")
        out.append((y, dollars(money(r.get("amount"), f"{where} #{i}.amount"))))
    years = [y for y, _ in out]
    if len(set(years)) != len(years):
        raise InputError(f"{where} lists the same year twice.")
    return sorted(out)


def charity(given, old, limit, year, years):
    """This year's gifts first, then the oldest carryover. Returns the deduction, how it was made up, and what's left."""
    old = [(y, a) for y, a in old if year - y <= years]
    used, room, left = [], max(0, limit), []
    for y, a in [(year, given)] + old:
        take = min(a, room)
        room -= take
        if take:
            used.append((y, take))
        if a - take and year - y < years:
            left.append((y, a - take))
    return sum(a for _, a in used), used, sorted(left)


def owners(ret, d):
    rows = ret.get("owners")
    if not rows:
        raise InputError("owners is missing. List everyone who owns stock.")
    people, total = [], D(0)
    for i, o in enumerate(rows, 1):
        where = f"owners #{i}"
        need(o, "name", where)
        pct = money(need(o, "percent", where), f"{where}.percent")
        if o.get("kind") not in ("individual", "entity"):
            raise InputError(f'{where}.kind must be "individual" or "entity".')
        us = flag(o, "us_person", where)
        total += pct
        if not us and pct >= d["foreign_owner_share"]:
            raise Unsupported(f"{o['name']} is a foreign owner with {d['foreign_owner_share']}% or more, which needs Form 5472.")
        if o["kind"] == "entity" and pct >= d["owner_share_listed"]:
            raise Unsupported(f"{o['name']} is a company, trust or fund owning {d['owner_share_listed']}% or more. That needs a part of Schedule G this skill doesn't fill in.")
        people.append({**o, "percent": pct})
    if total > 100:
        raise InputError(f"The owners add up to {total}%.")
    if total < 99 and not ret.get("other_owners_under_20_percent"):
        raise InputError(f"The owners add up to {total}%. List everyone, or set other_owners_under_20_percent to true if everyone left out owns less than 20%.")
    big = [o for o in people if o["kind"] == "individual" and o["percent"] >= d["owner_share_listed"]]
    for o in big:
        need(o, "citizenship", f"owner {o['name']}")
        need(o, "address", f"owner {o['name']}")
    top = sorted((o["percent"] for o in people if o["kind"] == "individual"), reverse=True)[:5]
    return {"all": people, "big": big, "closely_held": sum(top) > d["holding_company_owners"]}


def goods(ret):
    g = ret.get("cost_of_goods")
    if not g:
        return None
    known(g, ("beginning_inventory", "purchases", "labor", "other", "ending_inventory", "same_counting_as_last_year"), "cost_of_goods")
    v = {n: dollars(money(g.get(k), f"cost_of_goods.{k}")) for n, k in (("1", "beginning_inventory"), ("2", "purchases"), ("3", "labor"), ("7", "ending_inventory"))}
    other = itemized(g.get("other"), "cost_of_goods.other")
    v.update({"4": 0, "5": sum(a for _, a in other)})
    v["6"] = v["1"] + v["2"] + v["3"] + v["4"] + v["5"]
    v["8"] = v["6"] - v["7"]
    if v["8"] < 0:
        raise InputError("Ending inventory is more than everything that went into cost of goods.")
    if not flag(g, "same_counting_as_last_year", "cost_of_goods"):
        raise Unsupported("Changing how inventory is counted needs an explanation, and sometimes Form 3115.")
    return {"lines": v, "other": other}


def federal(ret, year, d):
    co, notes = ret["company"], []
    formed = day(need(co, "date_incorporated", "company"), "company.date_incorporated")
    if formed.year > year:
        raise InputError(f"The company didn't exist in {year}.")
    opened = day(ret["business_opened"], "business_opened") if ret.get("business_opened") else None
    if "business_opened" not in ret:
        raise InputError("business_opened is missing. Use the date the business opened to customers, or null if it hasn't yet.")
    if opened and opened.year > year:
        opened = None
    inc, ex = ret.get("income") or {}, ret.get("expenses") or {}
    known(inc, ("receipts", "refunds_to_customers", "interest", "tax_exempt_interest", "money_market_dividends", "other"), "income")
    known(ex, KNOWN, "expenses")
    if opened is None:
        early = [k for k in ex if k not in BEFORE_OPENING + ("startup_costs", "organization_costs") and ex[k]]
        if early:
            raise InputError(f"The business hasn't opened yet, so these costs can't be deducted now: {', '.join(sorted(early))}. "
                             "Move them to startup_costs. They become deductible once it opens (26 U.S.C. 195).")
        if money(inc.get("receipts")):
            raise InputError("There are sales but no opening date. Ask when the business started taking customers.")
    own, cogs, am = owners(ret, d), goods(ret), amortization(ret, year, opened, d)
    F = {"1a": dollars(money(inc.get("receipts"), "income.receipts")), "1b": dollars(money(inc.get("refunds_to_customers"), "income.refunds_to_customers"))}
    F["1c"] = F["1a"] - F["1b"]
    F["2"] = cogs["lines"]["8"] if cogs else 0
    F["3"] = F["1c"] - F["2"]
    other_income = itemized(inc.get("other"), "income.other")
    F["4"], F["5"] = dollars(money(inc.get("money_market_dividends"), "income.money_market_dividends")), dollars(money(inc.get("interest"), "income.interest"))
    F["10"] = sum(a for _, a in other_income)
    F["11"] = F["3"] + F["4"] + F["5"] + F["10"]
    receipts, assets = F["1a"] + F["4"] + F["5"] + F["10"], dollars(money(need(ret, "total_assets_at_year_end", "return"), "total_assets_at_year_end"))
    if receipts >= d["small_limit"] or assets >= d["small_limit"]:
        raise Unsupported(f"Yearly receipts and year-end assets both have to be under ${d['small_limit']:,}. Bigger companies need a balance sheet (Schedules L, M-1 and M-2), "
                          "which this skill doesn't do yet.")
    for k, line in EXPENSES.items():
        F[line] = dollars(money(ex.get(k), f"expenses.{k}"))
    taxes = []
    for i, t in enumerate(ex.get("taxes") or [], 1):
        where = f"expenses.taxes #{i}"
        if t.get("kind") not in ("california_corporation", "other_income_tax", "not_on_income"):
            raise InputError(f'{where}.kind must be "california_corporation", "other_income_tax" or "not_on_income".')
        taxes.append({"what": need(t, "what", where), "paid_to": need(t, "paid_to", where), "kind": t["kind"], "amount": dollars(money(t.get("amount"), where))})
    F["17"] = sum(t["amount"] for t in taxes)
    meals = money(ex.get("meals"), "expenses.meals")
    other = itemized(ex.get("other"), "expenses.other") + am["now"]
    if meals:
        other.append((f"Business meals, half of ${dollars(meals):,}", dollars(meals * d["meals_rate"])))
    if ex.get("research_us"):
        other.append(("US research and software development (section 174A)", dollars(money(ex["research_us"], "expenses.research_us"))))
    if am["total"]:
        other.append(("Amortization from Form 4562, line 44", am["total"]))
    F["26"] = sum(a for _, a in other)
    without = sum(F[k] for k in ("12", "13", "14", "16", "17", "18", "22", "23", "24", "26"))
    before = F["11"] - without                                              # taxable income before charity and old losses
    old = carryovers((ret.get("loss_carryovers") or {}).get("federal"), "loss_carryovers.federal", year)
    if any(y < 2018 for y, _ in old):
        raise Unsupported("Federal losses from before 2018 follow different rules.")
    have = sum(a for _, a in old)
    given = dollars(money(ex.get("charity"), "expenses.charity"))
    old_gifts = carryovers((ret.get("charity_carryovers") or {}).get("federal"), "charity_carryovers.federal", year)

    def loss_used(income):
        return min(have, dollars(max(0, income) * d["loss_limit"]))
    limit = dollars(max(0, before - loss_used(before)) * d["charity_limit"])
    F["19"], gifts_used, gifts_left = charity(given, old_gifts, limit, year, d["charity_carryover_years"])
    if have and before > 0 and gifts_left and given + sum(a for _, a in old_gifts) > limit:
        raise Unsupported("Charity gifts over the 10% limit, in a year that also uses old losses, need a calculation this skill doesn't do.")
    F["27"] = without + F["19"]
    F["28"] = F["11"] - F["27"]
    F["29a"] = loss_used(F["28"])
    F["29c"] = F["29a"]
    F["30"] = F["28"] - F["29c"]
    F["31"] = J12 = dollars(max(0, F["30"]) * d["tax_rate"])
    pay = ret.get("payments") or {}
    known(pay, ("last_year_overpayment", "estimated", "with_extension", "keep_overpayment_for_next_year"), "payments")
    J = {"1a": J12, "2": J12, "4": J12, "7": J12, "11a": J12, "12": J12, "13": dollars(money(pay.get("last_year_overpayment"), "payments.last_year_overpayment")),
         "14": dollars(money(pay.get("estimated"), "payments.estimated")), "17": dollars(money(pay.get("with_extension"), "payments.with_extension"))}
    J["19"] = J["23"] = J["13"] + J["14"] + J["17"]
    F["33"] = J["23"]
    F["35"], F["36"] = max(0, F["31"] - F["33"]), max(0, F["33"] - F["31"])
    keep = dollars(money(pay.get("keep_overpayment_for_next_year"), "payments.keep_overpayment_for_next_year"))
    if keep > F["36"]:
        raise InputError(f"payments.keep_overpayment_for_next_year is ${keep:,}, but only ${F['36']:,} was overpaid.")
    F["37a"], F["37b"] = keep, F["36"] - keep
    left, need_ = [], F["29a"]
    for y, a in old:
        take = min(a, need_)
        need_ -= take
        left.append({"year": y, "had": a, "used": take, "left": a - take})
    new_loss = max(0, -F["28"])
    passive = F["4"] + F["5"]
    ph = None
    if passive and own["closely_held"] and F["11"] > 0 and D(passive) / F["11"] >= d["holding_company_income"]:
        # Undistributed income before any dividends paid. Only the zero case is handled.
        line4 = F["28"] + F["19"]
        line11 = line4 - F["31"]
        if line11 > 0:
            raise Unsupported(f"Interest and dividends are {d['holding_company_income'] * 100:.0f}% or more of income, and five or fewer people own most of the stock. That makes this a personal "
                              "holding company, and it may owe an extra 20% tax (26 U.S.C. 541 and 542). See a tax professional.")
        ph = {"1": F["28"], "2": F["19"], "4": line4, "5": F["31"], "10": F["31"], "11": line11, "13": 0, "14a": F["4"], "14c": F["4"], "15a": F["5"], "15c": F["5"], "25": passive, "26": 0}
        notes.append("Almost all the income is interest or dividends and a few people own the company, so the IRS calls it a personal holding company. "
                     "Schedule PH is included. The extra tax is $0 this year.")
    if am["waiting"]:
        notes.append("The business hasn't opened, so " + " and ".join(f"${a:,} of {n.lower()}" for n, a in am["waiting"])
                     + " can't be deducted yet. Save this number. It counts in the year the business opens.")
    if am["now"]:
        notes.append("This return chooses to deduct start-up or organizational costs. The law ties that choice to a return filed on time (26 U.S.C. 195(d) and 248(c)), so if yours is late, ask a tax professional about it.")
    if new_loss:
        notes.append(f"The company lost ${new_loss:,} for federal tax. It carries forward with no time limit. Keep this return, because next year's needs that number.")
    if gifts_left:
        notes.append("Charity gifts carried to later years: " + ", ".join(f"${a:,} from {y}" for y, a in gifts_left) + ".")
    if F["31"] >= d["estimated_tax_threshold"] and F["33"] < F["31"]:
        notes.append(f"A company that owes ${d['estimated_tax_threshold']} or more is supposed to pay during the year. The IRS may bill a penalty, which isn't in this packet.")
    return {"data": d, "f1120": F, "schedule_j": J, "taxes": taxes, "other": other, "other_income": other_income, "goods": cogs, "amortization": am, "owners": own, "losses": left,
            "loss_available": have, "new_loss": new_loss, "gifts_used": gifts_used, "gifts_left": gifts_left, "gifts_given": given, "ph": ph, "assets": assets, "receipts": receipts,
            "formed": formed, "opened": opened, "begins": max(formed, date(year, 1, 1)), "first_return": formed.year == year, "notes": notes,
            "exempt_interest": dollars(money(inc.get("tax_exempt_interest"), "income.tax_exempt_interest"))}


CA_QUESTIONS = ("registered_with_secretary_of_state", "first_california_year", "all_income_from_california", "inactive_everywhere", "bought_control_of_a_company",
                "control_of_company_changed", "property_moved_in_without_reassessment", "same_people_control_other_companies", "filed_unclaimed_property_report",
                "information_returns_filed", "needed_to_efile_for_another_reason")


def california(ret, year, fed, d):
    c, F = ret.get("california") or {}, fed["f1120"]
    for k in CA_QUESTIONS:
        if k != "information_returns_filed":
            flag(c, k, "california")
    if c.get("information_returns_filed") not in ("yes", "no", "not needed"):
        raise InputError('california.information_returns_filed must be "yes", "no" or "not needed".')
    if not c["all_income_from_california"]:
        raise Unsupported("Some income is from outside California. That needs Schedule R, which this skill doesn't do yet.")
    if c["bought_control_of_a_company"] or c["control_of_company_changed"] or c["property_moved_in_without_reassessment"]:
        raise Unsupported("A change of control can need a separate statement to the Board of Equalization (BOE-100-B).")
    if c["filed_unclaimed_property_report"]:
        for k in ("last_unclaimed_property_report", "last_unclaimed_property_amount"):
            need(c, k, "california")
    started = day(need(c, "started_in_california", "california"), "california.started_in_california")
    if (date(year, 12, 31) - max(fed["begins"], started)).days + 1 <= d["short_year_days"]:
        raise Unsupported(f"The company was in California for {d['short_year_days']} days or less. If it did no business there, it may not owe a return or the minimum tax (R&TC 23114(a)).")
    L = {"1": F["28"], "2": sum(t["amount"] for t in fed["taxes"] if t["kind"] == "other_income_tax"), "3": sum(t["amount"] for t in fed["taxes"] if t["kind"] == "california_corporation"),
         "4": fed["exempt_interest"], "8": F["19"]}
    L["9"] = sum(L.values())
    old_gifts = carryovers((ret.get("charity_carryovers") or {}).get("california"), "charity_carryovers.california", year)
    L["14"], used, left = charity(fed["gifts_given"], old_gifts, dollars(max(0, L["9"]) * d["charity_limit"]), year, d["charity_carryover_years"])
    L["16"] = L["14"]
    L["17"] = L["18"] = L["9"] - L["16"]
    rows, old = [], (ret.get("loss_carryovers") or {}).get("california") or []
    carryovers([{"year": r.get("year"), "amount": r.get("left")} for r in old], "loss_carryovers.california", year)
    if len(old) > 4:
        raise Unsupported("More than four years of California losses don't fit on form FTB 3805Q.")
    if any(r["year"] < d["oldest_loss_year"] for r in old):
        raise Unsupported(f"California losses from before {d['oldest_loss_year']} follow different rules.")
    room = max(0, L["18"])
    if room >= d["loss_suspension_income"]:
        raise Unsupported("California has suspended loss carryovers for companies with $1,000,000 or more of income.")
    for i, r in enumerate(sorted(old, key=lambda r: r["year"]), 1):
        where = f"loss_carryovers.california #{i}"
        first, had = dollars(money(need(r, "original", where), where)), dollars(money(need(r, "left", where), where))
        if had > first:
            raise InputError(f"{where}: what's left is more than the original loss.")
        if r.get("type") not in ("GEN", "NB", "ESB"):
            raise InputError(f'{where}.type must be "GEN", "NB" or "ESB". It\'s in column (c) of last year\'s form FTB 3805Q.')
        if year - r["year"] > d["loss_years"]:
            continue
        take = min(had, room)
        room -= take
        rows.append({"year": r["year"], "sic": r.get("sic_code"), "type": r["type"], "original": first, "had": had, "used": take, "balance": room, "left": had - take})
    L["19"] = sum(r["used"] for r in rows)
    L["22"] = L["18"] - L["19"]
    measured = dollars(max(0, L["22"]) * d["tax_rate"])
    free_year = c["registered_with_secretary_of_state"] and c["first_california_year"]
    L["23"] = L["28"] = L["30"] = measured if free_year else max(measured, d["minimum_tax"])
    pay = c.get("payments") or {}
    known(pay, ("last_year_overpayment", "estimated", "withheld", "with_extension", "keep_overpayment_for_next_year"), "california.payments")
    for n, k in (("31", "last_year_overpayment"), ("32", "estimated"), ("33", "withheld"), ("34", "with_extension")):
        L[n] = dollars(money(pay.get(k), f"california.payments.{k}"))
    L["36"] = L["31"] + L["32"] + L["33"] + L["34"]
    L["37"] = dollars(money(need(c, "use_tax", "california"), "california.use_tax"))
    L["38"], L["39"] = max(0, L["36"] - L["37"]), max(0, L["37"] - L["36"])
    L["40"], L["41"] = max(0, L["30"] - L["38"]), max(0, L["38"] - L["30"])
    L["42"] = dollars(money(pay.get("keep_overpayment_for_next_year"), "california.payments.keep_overpayment_for_next_year"))
    if L["42"] > L["41"]:
        raise InputError(f"california.payments.keep_overpayment_for_next_year is ${L['42']:,}, but only ${L['41']:,} was overpaid.")
    L["43"] = L["41"] - L["42"]
    L["45"] = L["39"] + L["40"]
    notes, new = [], max(0, -L["18"])
    if free_year:
        notes.append(f"California skips the ${d['minimum_tax']} minimum tax in a company's first year there. It starts next year, even if the company loses money.")
    if not c["registered_with_secretary_of_state"]:
        notes.append("The company isn't registered with the California Secretary of State. A company doing business there has to register, and it loses the first-year break from the minimum tax.")
    if new:
        notes.append(f"The company lost ${new:,} for California tax. It carries forward for {d['loss_years']} years, separately from the federal loss.")
    if left:
        notes.append("California charity gifts carried to later years: " + ", ".join(f"${a:,} from {y}" for y, a in left) + ".")
    sales = F["1c"]
    new_type = None
    if new:
        # A business in its first three years counts as new; otherwise it is small if sales are under $1 million.
        years_open = year - fed["opened"].year if fed["opened"] else None
        new_type = "GEN" if years_open is None else "NB" if years_open < 3 else "ESB" if sales < d["small_business_receipts"] else "GEN"
        if new_type != "GEN" and not c.get("sic_code"):
            raise InputError("california.sic_code is missing. Form FTB 3805Q wants the four-digit SIC code for the business, not the six-digit code. Look it up at osha.gov/data/sic-manual.")
    return {"data": d, "form100": L, "losses": rows, "new_loss": new, "new_loss_type": new_type, "gifts_used": used, "gifts_left": left, "started": started, "answers": c, "free_year": free_year, "notes": notes}


def shares_tax(n, s):
    if n <= s["small_shares"]:
        return s["small_tax"]
    if n <= s["medium_shares"]:
        return s["medium_tax"]
    return s["medium_tax"] + s["each_tax"] * ceil(D(n - s["medium_shares"]) / s["each_shares"])


def no_par_tax(n, s):
    capital = n * s["value_per_share"]
    if capital <= s["small_capital"]:
        return s["small_tax"]
    if capital <= s["medium_capital"]:
        return s["medium_tax"]
    return s["medium_tax"] + s["each_tax"] * ceil(D(capital - s["medium_capital"]) / s["each_capital"])


def delaware(ret, year, fed, d):
    """8 Del. C. 503: work it out both ways and pay the lower one."""
    x = ret.get("delaware") or {}
    if flag(x, "authorized_shares_changed", "delaware"):
        raise Unsupported("The number of authorized shares changed during the year. Delaware splits the year for that.")
    active = flag(x, "did_any_business", "delaware")
    classes = []
    for i, k in enumerate(need(x, "stock", "delaware"), 1):
        where = f"delaware.stock #{i}"
        n = k.get("authorized")
        if not isinstance(n, int) or isinstance(n, bool) or n < 1:
            raise InputError(f"{where}.authorized must be a whole number of shares.")
        if "par_value" not in k:
            raise InputError(f"{where}.par_value is missing. Use null for stock with no par value. The certificate of incorporation says.")
        classes.append((need(k, "name", where), n, None if k["par_value"] is None else money(k["par_value"], f"{where}.par_value")))
    issued = x.get("issued_shares")
    if not isinstance(issued, int) or isinstance(issued, bool) or issued < 0:
        raise InputError("delaware.issued_shares must be a whole number.")
    total = sum(n for _, n, _ in classes)
    if issued > total:
        raise InputError("delaware.issued_shares is more than the authorized shares.")
    assets = money(need(x, "gross_assets", "delaware"), "delaware.gross_assets")
    part = D((date(year, 12, 31) - fed["begins"]).days + 1) / D((date(year, 12, 31) - date(year - 1, 12, 31)).days)
    by_shares, by_value, ratio, capital = D(shares_tax(total, d["shares_method"])), None, None, None
    if issued:
        par, no_par = [(n, p) for _, n, p in classes if p], sum(n for _, n, p in classes if not p)
        ratio, m = assets / issued, d["assumed_par"]
        capital = sum((n * max(ratio, p) for n, p in par), D(0))
        by_value = D(no_par_tax(no_par, d["no_par_method"])) if no_par else D(0)
        by_value += m["tax"] * (D(ceil(capital / m["per"])) if capital >= m["per"] else capital / m["per"])
        by_value = max(by_value, D(m["minimum"]))
    options = [min(v, D(d["maximum"])) for v in (by_shares, by_value) if v is not None]
    if min(options) >= d["maximum"]:
        raise Unsupported("The Delaware tax is at the maximum. Get help with this one.")
    rate = part * (1 if active else d["inactive_rate"])
    tax = dollars(min(options) * rate)
    notes = []
    if by_value is not None and by_value < by_shares:
        notes.append(f"Delaware's notice may ask for ${dollars(by_shares * part):,}. That's the authorized shares method. The assumed par value method is legal and lower, "
                     "but only if the report lists issued shares and gross assets.")
    if tax >= d["quarterly_threshold"]:
        notes.append(f"Delaware taxes of ${d['quarterly_threshold']:,} or more are paid in quarterly parts the next year.")
    if part < 1 or not active:
        notes.append("The Delaware tax here is reduced for a part year or a year with no business. Check it against the number the state's site shows.")
    return {"data": d, "stock": classes, "authorized": total, "issued": issued, "assets": assets, "per_share": ratio, "capital": capital, "by_shares": by_shares, "by_value": by_value,
            "part_of_year": part, "active": active, "tax": tax, "fee": d["report_fee"], "total": tax + d["report_fee"], "method": "assumed par value" if by_value is not None and by_value < by_shares else "authorized shares",
            "details": x, "notes": notes}


def check_basics(ret):
    year = ret.get("tax_year")
    if not isinstance(year, int) or isinstance(year, bool):
        raise InputError("tax_year must be a year, like 2025.")
    d = load(year, "federal")
    s = ret.get("screening") or {}
    for k, text in SCREENING.items():
        if flag(s, k, "screening"):
            raise Unsupported(f"This skill doesn't handle: {text}. A tax professional or business tax software can.")
    co = ret.get("company") or {}
    for k in ("name", "state_of_incorporation", "business_code", "business_activity", "product_or_service"):
        need(co, k, "company")
    for k in ("street", "city", "state", "zip"):
        need(co.get("address") or {}, k, "company.address")
    if not (str(co["business_code"]).isdigit() and len(str(co["business_code"])) == 6):
        raise InputError("company.business_code must be the six-digit code from the end of the Form 1120 instructions.")
    if co.get("accounting") not in ("cash", "accrual"):
        raise InputError('company.accounting must be "cash" or "accrual".')
    for k in ("name_changed", "address_changed", "final_return", "personal_service"):
        flag(co, k, "company")
    if co["final_return"]:
        raise Unsupported("A final return for a company that's closing has extra steps this skill doesn't cover.")
    for k in ("made_payments_that_need_1099s", "sent_required_1099s", "files_10_or_more_returns"):
        flag(ret.get("answers") or {}, k, "answers")
    n = ret["answers"].get("number_of_shareholders")
    if not isinstance(n, int) or isinstance(n, bool) or n < 1:
        raise InputError("answers.number_of_shareholders must be a whole number.")
    for k in ("name", "title"):
        need(ret.get("officer") or {}, k, "officer")
    if not isinstance(ret.get("states"), list):
        raise InputError('states is missing. Ask where the company was formed and where it does business, like ["DE", "CA"], or [] for none.')
    return year, d


def compute(ret):
    year, d = check_basics(ret)
    fed = federal(ret, year, d)
    states = [str(s).upper() for s in ret["states"]]
    home, formed = ret["company"]["address"]["state"].upper(), ret["company"]["state_of_incorporation"].upper()
    stops, ca, de = {}, None, None
    for s in sorted({home, formed} - set(states)):
        stops[s] = "You didn't ask for it, but the company is based or was formed there, so it probably has something to file."
    for s in states:
        try:
            if s == "CA":
                ca = california(ret, year, fed, load(year, "california"))
            elif s == "DE" and formed == "DE":
                de = delaware(ret, year, fed, load(year, "delaware"))
                if ret["delaware"].get("does_business_there"):
                    stops[s] = "The franchise tax is here, but not Delaware's separate corporate income tax."
            else:
                stops[s] = "This skill doesn't cover it. Check the state's tax agency."
        except Unsupported as e:
            stops[s] = str(e)
    notes = fed["notes"] + (ca["notes"] if ca else []) + (de["notes"] if de else [])
    return {"year": year, "federal": fed, "california": ca, "delaware": de, "state_stops": stops, "notes": notes}
