"""Side income: Schedule C, Schedule SE, the qualified business income deduction, and Schedule 1."""
from decimal import Decimal as D

from common import InputError, Unsupported, by_status, day, dollars, flag, money

# our name: Schedule C line
EXPENSES = {
    "advertising": "8", "commissions_and_fees": "10", "contract_labor": "11", "insurance_not_health": "15", "business_loan_interest": "16b",
    "legal_and_professional": "17", "office": "18", "rent_equipment": "20a", "rent_property": "20b", "repairs": "21", "supplies": "22",
    "taxes_and_licenses": "23", "travel": "24a", "utilities": "25"}
LINE_28 = ("8", "9", "10", "11", "15", "16b", "17", "18", "20a", "20b", "21", "22", "23", "24a", "24b", "25", "27b")
KNOWN = {"owner", "what", "code", "name", "started_this_year", "cash_method", "materially_participates", "all_at_risk", "employees_or_equipment",
         "paid_contractors_600", "filed_1099s", "gross_receipts", "returns", "other_income", "expenses", "meals", "other_expenses",
         "inventory", "vehicle", "home_office", "document"}


def vehicle(v, name, year, rates, L):
    """Line 9 with the standard mileage rate, and Part IV."""
    if flag(v, "standard_mileage_not_allowed", f"{name}.vehicle"):
        raise Unsupported(f"{name}: this vehicle can't use the standard mileage rate, so it needs actual expenses and Form 4562.")
    miles = v.get("business_miles")
    if not isinstance(miles, list) or len(miles) != len(rates):
        spans = ", ".join(f"through {r['through']}" for r in rates)
        raise InputError(f"{name}: vehicle.business_miles must be a list with one number for each mileage rate in {year}: {spans}.")
    driven = [money(m, f"{name} business miles") for m in miles]
    start = day(v.get("in_service"), f"{name}: vehicle.in_service")
    if start.year > year:
        raise InputError(f"{name}: the vehicle was put in service after {year}.")
    L["9"] = dollars(sum(m * D(r["cents"]) / 100 for m, r in zip(driven, rates)))
    L["43"] = (f"{start.month:02d}", f"{start.day:02d}", str(start.year))
    L["44a"] = dollars(sum(driven))
    for line, key in (("44b", "commuting_miles"), ("44c", "other_miles")):
        if key not in v:
            raise InputError(f"{name}: vehicle.{key} is missing.")
        L[line] = dollars(money(v[key], f"{name} {key}"))
    for line, key in (("45", "personal_use_off_duty"), ("46", "another_vehicle"), ("47a", "has_mileage_log")):
        L[f"{line}_yes"] = flag(v, key, f"{name}.vehicle")
        L[f"{line}_no"] = not L[f"{line}_yes"]
    if not L["47a_yes"]:
        raise Unsupported(f"{name}: car expenses need a mileage record. Leave the vehicle out, or rebuild the log from real records first.")
    L["47b_yes"] = flag(v, "log_is_written", f"{name}.vehicle")
    L["47b_no"] = not L["47b_yes"]


def schedule_c(b, i, year, people, rules):
    name = f"businesses #{i}"
    unknown = sorted(set(b) - KNOWN)
    if unknown:
        raise InputError(f"{name} has names this skill doesn't know: {', '.join(unknown)}.")
    if b.get("owner") not in people:
        raise InputError(f"{name}: owner must be {' or '.join(people)}.")
    if not b.get("what"):
        raise InputError(f"{name}: what is missing. Say what the business does, such as \"Online trading card sales\".")
    code = str(b.get("code") or "")
    if not (len(code) == 6 and code.isdigit()):
        raise InputError(f"{name}: code must be the 6-digit code from the end of the Schedule C instructions.")
    if not flag(b, "cash_method", name):
        raise Unsupported(f"{name}: only the cash method is covered.")
    if not flag(b, "materially_participates", name):
        raise Unsupported(f"{name}: a business they don't actively run has passive loss limits (Form 8582).")
    if flag(b, "employees_or_equipment", name):
        raise Unsupported(f"{name}: employees, or equipment that has to be depreciated (Form 4562), aren't covered.")
    L = {"owner": b["owner"], "A": b["what"], "B": code, "C": b.get("name") or "", "F_cash": True, "G_yes": True,
         "H": flag(b, "started_this_year", name)}
    L["I_yes"] = flag(b, "paid_contractors_600", name)
    L["I_no"] = not L["I_yes"]
    if L["I_yes"]:
        L["J_yes"] = flag(b, "filed_1099s", name)
        L["J_no"] = not L["J_yes"]
    if "gross_receipts" not in b:
        raise InputError(f"{name}: gross_receipts is missing.")
    L["1"], L["2"] = dollars(money(b["gross_receipts"], f"{name} gross_receipts")), dollars(money(b.get("returns"), f"{name} returns"))
    L["3"] = L["1"] - L["2"]
    stock = b.get("inventory")
    if stock:
        for key in ("start", "purchases", "end"):
            if key not in stock:
                raise InputError(f"{name}: inventory.{key} is missing. Enter 0 if there was none.")
        L["33a"], L["34_no"] = True, True
        L["35"], L["36"], L["41"] = (dollars(money(stock[k], f"{name} inventory.{k}")) for k in ("start", "purchases", "end"))
        L["38"], L["39"] = dollars(money(stock.get("materials"))), dollars(money(stock.get("other")))
        L["40"] = L["35"] + L["36"] + L["38"] + L["39"]
        L["4"] = L["42"] = L["40"] - L["41"]
        if L["42"] < 0:
            raise InputError(f"{name}: inventory at the end is more than everything bought. Check the amounts.")
    L["5"] = L["3"] - L.get("4", 0)
    L["6"] = dollars(money(b.get("other_income"), f"{name} other_income"))
    L["7"] = L["5"] + L["6"]
    spent = b.get("expenses") or {}
    odd = sorted(set(spent) - set(EXPENSES))
    if odd:
        raise InputError(f"{name}: expenses has names this skill doesn't know: {', '.join(odd)}. Put those in other_expenses.")
    for key, line in EXPENSES.items():
        L[line] = dollars(money(spent.get(key), f"{name} {key}"))
    if b.get("vehicle"):
        vehicle(b["vehicle"], name, year, rules["mileage"], L)
    L["24b"] = dollars(money(b.get("meals"), f"{name} meals") * D(rules["meals_percent"]) / 100)
    others = b.get("other_expenses") or []
    if len(others) > 9:
        raise Unsupported(f"{name}: more than nine kinds of other expenses needs an extra page. Combine some.")
    L["other"] = []
    for x in others:
        if not x.get("description"):
            raise InputError(f"{name}: every other_expenses entry needs a description.")
        L["other"].append((x["description"], dollars(money(x.get("amount"), x["description"]))))
    L["48"] = L["27b"] = sum(a for _, a in L["other"])
    L["28"] = sum(L.get(k, 0) for k in LINE_28)
    L["29"] = L["7"] - L["28"]
    home = b.get("home_office")
    if home:
        if not flag(home, "regular_exclusive_all_year", f"{name}.home_office"):
            raise Unsupported(f"{name}: a home office used for part of the year, or also used personally, needs a closer look than this skill gives.")
        L["30a"], L["30b"] = dollars(money(home.get("home_square_feet"))), dollars(money(home.get("office_square_feet")))
        if not 0 < L["30b"] <= L["30a"]:
            raise InputError(f"{name}: check the home office square feet.")
        L["30"] = min(max(0, L["29"]), min(L["30b"], rules["home_office_feet"]) * rules["home_office_rate"])
    L["31"] = L["29"] - L.get("30", 0)
    if L["31"] < 0:
        if not flag(b, "all_at_risk", name):
            raise Unsupported(f"{name}: a loss that isn't all their own money at risk needs Form 6198.")
        L["32a"] = True
    return L


def schedule_se(net, wages, base):
    """One person's Schedule SE, or None when net earnings are under $400."""
    L = {"2": net, "3": net}
    L["4a"] = dollars(D(net) * D("0.9235")) if net > 0 else net
    if D(net) * D("0.9235") < 400:          # before rounding, so $399.88 doesn't become $400
        return None
    L["4c"] = L["6"] = L["4a"]
    L["7"] = base
    L["8a"] = wages
    if wages < base:
        L["8d"] = wages
        L["9"] = base - wages
        L["10"] = dollars(D(min(L["6"], L["9"])) * D("0.124"))
    L["11"] = dollars(D(L["6"]) * D("0.029"))
    L["12"] = L.get("10", 0) + L["11"]
    L["13"] = dollars(D(L["12"]) / 2)
    return L


def side_income(ret, fed, people, w2s, notes):
    """{c: [Schedule C], se: {person: Schedule SE}, s1: Schedule 1 or None}"""
    asked, coins = ret.get("businesses"), ret.get("digital_income")
    if not isinstance(asked, list):
        raise InputError("businesses is missing. Ask about gig, freelance, reselling and any other self-employed work. Use [] only if there was none.")
    if not isinstance(coins, list):
        raise InputError("digital_income is missing. Ask about crypto rewards: mining, staking, referral or airdrop. Use [] only if there were none.")
    if coins and not ret["digital_assets"]:
        raise InputError("There is digital_income, so digital_assets has to be true.")
    cs = [schedule_c(b, i, fed["year"], people, fed["schedule_c"]) for i, b in enumerate(asked, 1)]
    ses = {}
    for who in people:
        mine = [c["31"] for c in cs if c["owner"] == who]
        wages = dollars(sum((money(w["box3"]) + money(w.get("box7")) for w in w2s if w["owner"] == who), D(0)))
        se = schedule_se(sum(mine), wages, fed["social_security_wage_base"]) if mine else None
        if se:
            ses[who] = se
    for x in coins:
        if not x.get("source"):
            raise InputError("Every digital_income entry needs a source.")
    L = {"3": sum(c["31"] for c in cs), "8v": dollars(sum((money(x.get("amount"), x["source"]) for x in coins), D(0)))}
    L["9"] = L["8v"]
    L["10"] = L["3"] + L["9"]
    L["15"] = L["26"] = sum(se["13"] for se in ses.values())
    if coins:
        notes.append("Crypto rewards are entered as other income (Schedule 1, line 8v) at their value on the day received. If they come from a "
                     "real business, they belong in businesses instead, and self-employment tax applies. Fees can't be deducted here.")
    for c in cs:
        if c["31"] < 0:
            notes.append(f"{c['A']} shows a loss. The IRS only allows it for a real business run for profit, not a hobby. Keep records that show that.")
    if cs:
        notes.append("Schedule C, line D (employer ID) is left blank. Write it in if the business has one.")
    return {"c": cs, "se": ses, "s1": L if cs or coins else None}


def business_income_deduction(ret, side, dividends, taxable, gain, status, fed, notes):
    """Form 8995. taxable is income before this deduction, and gain is qualified dividends plus net capital gain."""
    cs = side["c"]
    reit = dollars(sum((money(d.get("section_199a")) for d in dividends), D(0)))
    if not cs and not reit:
        return None
    before = ret.get("qbi_loss_carryforward")
    if cs and before is None:
        raise InputError("qbi_loss_carryforward is missing. It's line 16 of last year's Form 8995. Use 0 if there wasn't one.")
    if taxable > by_status(fed["qbi_threshold"], status):
        if cs:
            raise Unsupported("Income is over the limit for the simplified business income deduction, so this needs Form 8995-A.")
        notes.append("Section 199A (REIT) dividends can give a small extra deduction on Form 8995-A that this skill doesn't claim.")
        return None
    rows = []
    for who in {c["owner"]: 1 for c in cs}:
        mine = [c for c in cs if c["owner"] == who]
        half, profit = side["se"].get(who, {}).get("13", 0), sum(c["31"] for c in mine if c["31"] > 0)
        left = half
        winners = [c for c in mine if c["31"] > 0]
        for c in mine:
            share = 0
            if half and c["31"] > 0:
                share = left if c is winners[-1] else dollars(D(half) * c["31"] / profit)
                left -= share
            rows.append((c["C"] or c["A"], who, c["31"] - share))
    if len(rows) > 5:
        raise Unsupported("More than five businesses needs an extra statement with Form 8995.")
    L = {"rows": rows, "2": sum(r[2] for r in rows), "3": dollars(money(before, "qbi_loss_carryforward"))}
    L["4"] = max(0, L["2"] - L["3"])
    L["5"] = dollars(D(L["4"]) / 5)
    L["6"] = L["8"] = reit
    L["9"] = dollars(D(reit) / 5)
    L["10"] = L["5"] + L["9"]
    L["11"], L["12"] = taxable, gain
    L["13"] = max(0, taxable - gain)
    L["14"] = dollars(D(L["13"]) / 5)
    L["15"] = min(L["10"], L["14"])
    least = fed.get("qbi_minimum")
    if least and cs and L["4"] >= least["income"]:
        L["15"] = max(L["15"], least["deduction"])
    L["16"] = max(0, L["3"] - L["2"])
    if L["16"]:
        notes.append(f"Business loss carried forward for the business income deduction: ${L['16']:,} (Form 8995, line 16). Keep it for next year.")
    return L
