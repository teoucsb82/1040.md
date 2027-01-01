#!/usr/bin/env python3
"""Try mixes of savings moves on a return, and rank what each would save. Changes nothing.

  python3 plan.py return.json plan.json

plan.json holds facts the taxpayer has confirmed, such as the cash they can spare. The format is in references/planning.md.
It runs the real tax math on a copy of the return for each mix. It never adds anything to the return.
"""
import argparse
import copy
import json
import re
import sys
from datetime import date
from itertools import combinations, product
from math import prod
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine  # noqa: E402
from business import EXPENSES  # noqa: E402
from common import InputError, Unsupported, day, dollars, flag, money  # noqa: E402
from savings import balance  # noqa: E402

MOVED = ("gifts", "property_tax")       # these take a deduction from next year
MEDICARE = 65                           # the age it starts (42 USC 426(a))
STEPS, STEP_AT_LEAST, DROP = 20, 250, 0.05      # how closely to look for the amount where savings drop off. Small steps would only show tax table rounding
FACTS = {"cash", "answers", "ira", "hsa", "gifts", "property_tax", "sell_at_loss", "found", "home_office", "phone", "vehicle"}
WORK_PLANS = {"D", "E", "F", "H", "S", "AA", "BB", "EE"}      # box 12 codes that mean a plan at work. A 457(b), code G, doesn't count (26 USC 219(g)(5))
OFFICE = ("main_place_of_business", "meets_customers", "separate_structure", "none")      # 26 USC 280A(c)(1)
LOOK_CLOSER = ("meals", "other_expenses", "expenses.travel", "expenses.utilities")          # business costs the IRS often asks about
OURS = ("can_add", "no_medicare_those_months", "business", "qualifies_as")      # facts for this script, not for the return
BUSINESS = re.compile(r"businesses #(\d+)\.(.+)")          # the way receipts.py names a place


def number(x):
    return float(money(x))


def whole(x):
    return dollars(money(x))


def merge(into, more):
    """Add answers to a return, one level at a time, so nothing beside them is lost."""
    for k, x in more.items():
        if isinstance(x, dict) and isinstance(into.get(k), dict):
            merge(into[k], x)
        else:
            into[k] = copy.deepcopy(x)


def check_facts(ret, facts):
    """Stop on anything missing, misspelled or unclear in plan.json."""
    def part(key, *names):
        x = facts[key]
        if not isinstance(x, dict):
            raise InputError(f"plan.json: {key} needs {', '.join(names)}.")
        return x

    def amount(x, key, where):
        if x.get(key) is None:
            raise InputError(f"plan.json: {where}.{key} is missing.")
        return money(x[key], f"plan.json: {where}.{key}")

    if not isinstance(facts, dict) or set(facts) - FACTS:
        odd = ", ".join(sorted(set(facts) - FACTS)) if isinstance(facts, dict) else "the whole file"
        raise InputError(f"plan.json has something this skill doesn't know: {odd}. It takes {', '.join(sorted(FACTS))}.")
    if facts.get("cash") is None:
        raise InputError("plan.json: cash is missing. What's the most they could put into these moves? Use 0 if nothing.")
    money(facts["cash"], "plan.json: cash")
    answers = facts.get("answers", {})
    if not isinstance(answers, dict):
        raise InputError("plan.json: answers has the same shape as return.json, so it starts with {.")
    for k, x in answers.items():
        if k in ret and ret[k] is not None and isinstance(ret[k], (dict, list)) and type(ret[k]) is not type(x):
            raise InputError(f"plan.json: answers.{k} doesn't have the same shape as {k} in return.json.")
    people = [who for who in ("taxpayer", "spouse") if ret.get(who)]
    for key in {"ira", "hsa"} & set(facts):
        x = part(key, *people)
        if set(x) - set(people) or not all(isinstance(v, dict) for v in x.values()):
            raise InputError(f"plan.json: {key} is by person: {', '.join(people)}.")
        for who, v in x.items():
            if "can_add" in v:
                flag(v, "can_add", f"plan.json: {key}.{who}")
    if "ira" in facts:
        there = (ret.get("adjustments") or {}).get("ira") or {}
        for who in people:
            if who not in there and who not in facts["ira"]:
                raise InputError(f"plan.json: ira needs an entry for the {who} too, because one person's plan at work can limit the other. Add covered_by_work_plan, and can_add: false if they won't put money in.")
        for who in people:
            covered = flag(there.get(who) or facts["ira"][who], "covered_by_work_plan", f"plan.json: ira.{who}")
            codes = {c for w in ret["w2s"] if w.get("owner") == who for c, n in (w.get("box12") or {}).items() if money(n)} & WORK_PLANS
            if codes and not covered:
                raise InputError(f"plan.json: ira.{who} says no plan at work covers them, but a W-2 has code {' and '.join(sorted(codes))} in box 12, which is money going into one. Check box 13 of that W-2.")
    for who, v in (facts.get("hsa") or {}).items():
        born = day(ret[who].get("birth_date"), f"{who}.birth_date")
        if ret["tax_year"] - born.year >= MEDICARE and v.get("no_medicare_those_months") is not True:
            raise InputError(f"plan.json: the {who} is old enough for Medicare. Nobody can add to an HSA for a month they're on it, even only Part A, which can start six months back. "
                             "Use none for those months in coverage_by_month. Then set no_medicare_those_months to true.")
    for key in set(MOVED) & set(facts):
        amount(part(key, "next_year"), "next_year", key)
    if "property_tax" in facts:
        for k in ("already_billed", "paid_by_lender"):
            flag(facts["property_tax"], k, "plan.json: property_tax")
    if "sell_at_loss" in facts:
        amount(part("sell_at_loss", "loss", "long_term"), "loss", "sell_at_loss")
        for k in ("long_term", "same_shares_within_30_days"):
            flag(facts["sell_at_loss"], k, "plan.json: sell_at_loss")
    for key in {"home_office", "phone", "vehicle"} & set(facts):
        n = part(key, "business").get("business")
        if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= len(ret.get("businesses") or []):
            raise InputError(f"plan.json: {key}.business is the number of a business on the return, starting at 1.")
    if "home_office" in facts:
        flag(facts["home_office"], "regular_exclusive_all_year", "plan.json: home_office")
        if facts["home_office"].get("qualifies_as") not in OFFICE:
            raise InputError(f"plan.json: home_office.qualifies_as is missing. What is the space? It takes {', '.join(OFFICE)}.")
    if "phone" in facts:
        amount(facts["phone"], "yearly_cost", "phone")
        if amount(facts["phone"], "business_percent", "phone") > 100:
            raise InputError("plan.json: phone.business_percent can't be over 100.")
        flag(facts["phone"], "already_counted", "plan.json: phone")
    if "vehicle" in facts:
        x = facts["vehicle"].get("details")
        if not isinstance(x, dict):
            raise InputError("plan.json: vehicle.details is missing. It takes what businesses.vehicle takes.")
        flag(x, "has_mileage_log", "plan.json: vehicle.details")
    found = facts.get("found", [])
    if not isinstance(found, list):
        raise InputError("plan.json: found is a list.")
    for i, x in enumerate(found, 1):
        if not isinstance(x, dict) or not x.get("what"):
            raise InputError(f"plan.json: found #{i} needs place, amount and what.")
        amount(x, "amount", f"found #{i}")
        place = str(x.get("place"))
        m = BUSINESS.fullmatch(place)
        good = (1 <= int(m[1]) <= len(ret.get("businesses") or []) and (m[2] in ("meals", "other_expenses") or m[2].startswith("expenses.") and m[2][9:] in EXPENSES)) if m else \
            place.startswith("itemized_deductions.") and place.partition(".")[2] in engine.ITEMIZED
        if not good:
            raise InputError(f"plan.json: found #{i} has a place this skill doesn't know: {place}. Use one like itemized_deductions.charity_cash or businesses #1.expenses.supplies.")


# ---------------------------------------------------------------- one move each

def for_the_return(x):
    return {k: copy.deepcopy(v) for k, v in x.items() if k not in OURS}


def add_ira(r, facts, who, amount):
    entries = r["adjustments"]["ira"] = r["adjustments"].get("ira") or {}
    for person in ("taxpayer", "spouse"):
        if r.get(person) and person not in entries:
            entries[person] = {"traditional": 0, "roth": 0, **for_the_return(facts["ira"].get(person) or {})}
    entries[who]["traditional"] = number(entries[who].get("traditional")) + amount


def add_hsa(r, facts, who, amount):
    entries = {x.get("owner"): x for x in r["hsa"]}
    for person, x in facts["hsa"].items():      # with two accounts, they share the family limit, and each can add the extra for their age
        if person not in entries and (person == who or set(x.get("coverage_by_month") or []) - {"none"} and x.get("can_add") is not False):
            entries[person] = {"owner": person, "contributions": 0, **for_the_return(x)}
            r["hsa"].append(entries[person])
    entries[who]["contributions"] = number(entries[who].get("contributions")) + amount


def add_to(r, place, amount, what=""):
    """Add to an amount such as itemized_deductions.charity_cash or businesses #1.expenses.supplies."""
    m = BUSINESS.fullmatch(place)
    if m:
        r, place = r["businesses"][int(m[1]) - 1], m[2]
    if place == "other_expenses":
        r.setdefault(place, []).append({"description": what, "amount": amount})
        return
    *path, last = place.split(".")
    for k in path:
        if not r.get(k):
            r[k] = {}
        r = r[k]
    r[last] = number(r.get(last)) + amount


def add_gifts(r, facts, _, amount):
    add_to(r, "itemized_deductions.charity_cash", amount)


def add_property_tax(r, facts, _, amount):
    add_to(r, "itemized_deductions.real_estate_tax", amount)


def add_loss(r, facts, _, amount):
    r["sales"].append({"broker": "Planned sale", "term": "long" if facts["sell_at_loss"]["long_term"] else "short", "proceeds": 0, "cost": amount,
                       "on_1099b": True, "basis_reported_to_irs": True, **(facts["sell_at_loss"].get("details") or {})})


def add_found(r, facts, number, amount):
    x = facts["found"][int(number) - 1]
    add_to(r, x["place"], amount, x["what"])


def business(r, x):
    return r["businesses"][x["business"] - 1]


def add_home_office(r, facts, _, amount):
    x = facts["home_office"]
    business(r, x)["home_office"] = for_the_return(x)


def add_phone(r, facts, _, amount):
    business(r, facts["phone"]).setdefault("other_expenses", []).append({"description": "Phone, business share", "amount": amount})


def add_vehicle(r, facts, _, amount):
    business(r, facts["vehicle"])["vehicle"] = copy.deepcopy(facts["vehicle"]["details"])


ADD = {"ira": add_ira, "hsa": add_hsa, "gifts": add_gifts, "property_tax": add_property_tax, "sell_at_loss": add_loss, "found": add_found,
       "home_office": add_home_office, "phone": add_phone, "vehicle": add_vehicle}


def apply(ret, facts, mix):
    """(this year's return, next year's) after the moves in mix, {key: dollars}. A key is a move, or a move and who or which, like ira:spouse or found:1."""
    now = copy.deepcopy(ret)
    merge(now, facts.get("answers") or {})
    later = copy.deepcopy(now)              # next year is assumed to look like this one
    for key in mix:                         # what was found counts in both years. Next year's gifts are in the facts already
        x = facts["found"][int(key[6:]) - 1] if key.startswith("found:") and mix[key] else {"place": ""}
        if x["place"].startswith("itemized_deductions.") and x["place"] != "itemized_deductions.charity_cash":
            add_found(later, facts, key[6:], mix[key])
    if "gifts" in facts:
        add_to(later, "itemized_deductions.charity_cash", 0)
        later["itemized_deductions"]["charity_cash"] = max(0, whole(facts["gifts"]["next_year"]) - mix.get("gifts", 0))
    if "property_tax" in facts:
        add_to(later, "itemized_deductions.real_estate_tax", 0)
        item, bill = later["itemized_deductions"], whole(facts["property_tax"]["next_year"])
        item["real_estate_tax"] = max(item["real_estate_tax"], bill) - mix.get("property_tax", 0)
    for key, amount in mix.items():
        if amount:
            move, _, which = key.partition(":")
            ADD[move](now, facts, which, amount)
    return now, later


# ---------------------------------------------------------------- what a mix is worth

class Pricer:
    """What any mix of moves is worth, in dollars over this year and next."""

    def __init__(self, ret, facts):
        self.ret, self.facts, self.questions, self.seen = ret, facts, [], {}
        start = copy.deepcopy(ret)
        merge(start, facts.get("answers") or {})
        self.base = engine.compute(start)       # first, so a problem with the return itself is what gets reported
        self.later = {}

    def run(self, r):
        """(the result, None), or (None, why it can't be worked out). The reason is "" when it only needs an answer."""
        try:
            x = engine.compute(r)
        except InputError as e:             # the move opens up something that needs an answer
            if str(e) not in self.questions:
                self.questions.append(str(e))
            return None, ""
        except Unsupported as e:
            return None, str(e)
        gone = set(self.base["states"]) - set(x["states"])
        return (None, " ".join(x["state_stops"][s] for s in sorted(gone))) if gone else (x, None)

    def look(self, mix):
        """(value, notes, why it isn't allowed)"""
        mix = {k: n for k, n in mix.items() if n}
        key = tuple(sorted(mix.items()))
        if key not in self.seen:
            years = (0, 0)
            if any(k in mix for k in MOVED):
                found = {k: n for k, n in mix.items() if k.startswith("found:")}
                years = self.next_year({**found, **{k: mix[k] for k in MOVED if k in mix}}), self.next_year(found)
            stuck = next((y for y in years if isinstance(y, str)), None)
            x, why = self.run(apply(self.ret, self.facts, mix)[0])
            if x is None or stuck is not None:
                self.seen[key] = None, [], why or stuck or ""
            else:
                self.seen[key] = balance(x) - balance(self.base) + years[0] - years[1], x["notes"], ""
        return self.seen[key]

    def next_year(self, mix):
        """Next year's balance after what these moves take from it, or why it can't be worked out."""
        key = tuple(sorted(mix.items()))
        if key not in self.later:
            x, why = self.run(apply(self.ret, self.facts, mix)[1])
            self.later[key] = balance(x) if x else why
        return self.later[key]

    def value(self, mix):
        return self.look(mix)[0]

    def notes(self, mix):
        """What the return says after these moves that it didn't say before."""
        return [n for n in self.look(mix)[1] if n not in self.base["notes"]]

    def why_not(self, mix):
        """Why the return can't have this mix, or "". A missing answer isn't a reason."""
        return self.look(mix)[2]


# ---------------------------------------------------------------- which moves, and how much

def last_day(move, ret, fed):
    """The last day for a move, or None when it's already paid for."""
    return {"due_date": day(fed["due_date"], "due_date"), "year_end": date(ret["tax_year"], 12, 31), "none": None}[move["deadline"]]


def risk(key, moves, facts):
    """low or medium. Some business costs in found get a closer look than a receipt."""
    move, _, which = key.partition(":")
    if move == "found":
        m = BUSINESS.fullmatch(facts["found"][int(which) - 1]["place"])
        return "medium" if m and m[2] in LOOK_CLOSER else "low"
    return moves[move]["risk"]


def safe_hsa(who, ret, facts, fed):
    """The limit from the months they were covered. Going over it because of December only works if they keep the plan all next year (26 USC 223(b)(8))."""
    r, x = fed["hsa"], next((x for x in ret["hsa"] if x.get("owner") == who), facts["hsa"][who])
    months = x.get("coverage_by_month") or []
    most = r["family"] + 2 * r["extra"]
    if "none" not in months or not all(isinstance(m, str) for m in months):
        return most
    extra = r["extra"] if ret["tax_year"] - day(ret[who]["birth_date"], "birth_date").year >= r["extra_from_age"] else 0
    limit = sum(r.get(m, 0) + extra for m in months if m in ("self", "family")) / 12
    from_work = sum(money((w.get("box12") or {}).get("W")) for w in ret["w2s"] if w.get("owner") == who)
    return max(0, min(most, int(limit + 0.5) - dollars(from_work + money(x.get("contributions")))))


def most_to_try(key, ret, facts, fed):
    """Where the search for the most allowed starts."""
    move, _, which = key.partition(":")
    x = facts.get(move)
    if move == "ira":
        return fed["ira"]["limit"] + fed["ira"]["extra"]
    if move == "hsa":
        return safe_hsa(which, ret, facts, fed)
    if move == "found":
        return dollars(money(x[int(which) - 1]["amount"]))
    if move == "phone":
        return dollars(money(x["yearly_cost"]) * money(x["business_percent"]) / 100)
    return dollars(money(x["loss" if move == "sell_at_loss" else "next_year"])) if move in (*MOVED, "sell_at_loss") else 1


PART = ("ira", "hsa", "gifts", "sell_at_loss")      # the rest are all or nothing


def amounts_to_try(key, most, pricer):
    """Nothing, the amount where the savings for each dollar drop off, and the most allowed."""
    if key.partition(":")[0] not in PART:
        return [0, most]
    step = max(STEP_AT_LEAST, most // STEPS)
    points = [(n, pricer.value({key: n}) if n else 0) for n in range(0, most + 1, step)]
    rate = lambda a, b: None if a[1] is None or b[1] is None else (b[1] - a[1]) / (b[0] - a[0])
    for before, here, after in zip(points, points[1:], points[2:]):
        one, two = rate(before, here), rate(here, after)
        if one is not None and two is not None and one - two >= DROP:
            return sorted({0, here[0], most})
    return [0, most]


def refused(move, facts, ret):
    """A reason the facts rule a move out, or None."""
    x = facts.get(move)
    if move == "property_tax" and not x["already_billed"]:
        return "It only counts once it's billed. Paying before there's a bill doesn't."
    if move == "property_tax" and x["paid_by_lender"]:
        return "The lender pays it from escrow, so paying it too would pay it twice. It counts when the lender pays."
    if move == "sell_at_loss" and x["same_shares_within_30_days"]:
        return "Buying the same shares within 30 days before or after cancels the loss for now (26 USC 1091)."
    if move == "home_office" and x["qualifies_as"] == "none":
        return "The space has to be the main place of business, a place to meet customers, or a separate building (26 USC 280A(c)(1))."
    if move == "phone" and x["already_counted"]:
        return "It's already on the return."
    if move == "home_office" and not x["regular_exclusive_all_year"]:
        return "The space has to be used only for the business, all year."
    if move == "vehicle" and not x["details"]["has_mileage_log"]:
        return "It needs a mileage log (26 USC 274(d))."
    if move == "vehicle" and business(ret, x).get(move):
        return "It's already on the return."
    if move == "home_office" and any(b.get(move) for b in ret["businesses"]):
        return "There's already a home office on the return, and the limit on its size is for all the businesses together."
    return None


def offered(ret, facts, moves, pricer, today):
    """({key: amounts to try}, [(move, why it's left out)])"""
    fed, amounts, left_out, most, refusals = pricer.base["federal"]["data"], {}, [], {}, {}
    for move, m in moves.items():
        if move not in facts:
            continue
        end = last_day(m, ret, fed)
        why = f"Too late for {ret['tax_year']}. The last day was {end:%B} {end.day}, {end.year}." if end and today > end else refused(move, facts, ret)
        if why:
            left_out.append((m["name"], why))
            continue
        keys = [f"{move}:{who}" for who, x in facts[move].items() if x.get("can_add") is not False] if move in ("ira", "hsa") else \
            [f"found:{i}" for i in range(1, len(facts["found"]) + 1)] if move == "found" else [move]
        for key in keys:
            high = most_to_try(key, ret, facts, fed)
            most[key] = most_allowed(key, high, pricer)
            if high and not most[key]:
                refusals[key] = name(key, m, facts), pricer.why_not({key: 1 if move in PART else high})      # the first dollar's reason, not the one for going over
    more = {}
    for key in [k for k in most if k.startswith("ira:")]:         # other moves lower income, and that can raise the limit here
        for risks in ({"low"}, {"low", "medium"}):
            others = {k: n for k, n in most.items() if n and not k.startswith("ira:") and k not in MOVED and risk(k, moves, facts) in risks}
            more.setdefault(key, set()).add(most_allowed(key, most_to_try(key, ret, facts, fed), pricer, others))
    for key, n in most.items():
        amounts[key] = sorted({0, *(amounts_to_try(key, n, pricer) if n else []), *more.get(key, [])})
        if amounts[key] == [0]:
            del amounts[key]
            if key in refusals:
                left_out.append(refusals[key])
    return amounts, left_out


def most_allowed(key, high, pricer, others=None):
    """The most the return can take, along with other moves."""
    why = lambda n: pricer.why_not({**(others or {}), key: n})
    if not high or not why(high):
        return high
    if key.partition(":")[0] not in PART:
        return 0
    low = 0
    while high - low > 1:
        middle = (low + high) // 2
        low, high = (low, middle) if why(middle) else (middle, high)
    return low


def name(key, m, facts):
    move, _, which = key.partition(":")
    return f"{m['name']}: {facts['found'][int(which) - 1]['what']}" if move == "found" else f"{m['name']}, {which}" if which else m["name"]


# ---------------------------------------------------------------- the best mix

CASH_MOVES = ("ira", "hsa", *MOVED)
ANY_AMOUNT = ("ira", "hsa", "gifts")    # a property tax bill is all or nothing
TRY_ALL = 500                           # up to this many mixes, try every one
CENT = 100                              # an extra $100 of cash has to save at least $1


def best(amounts, pricer, cash, risks, moves, limit=TRY_ALL):
    """{"mix", "value", "cash", "each"}: the moves that save the most for the cash they have. each is what's lost without that one move."""
    keys = [k for k in amounts if risk(k, moves, pricer.facts) in risks]
    spare = int(cash)
    partly = [k for k in keys if k.partition(":")[0] in ANY_AMOUNT]
    left = {spare, *(spare - n for k in partly for n in amounts[k])}         # all the cash, or what's left after one of the others
    amounts = {k: sorted({*amounts[k], *(min(amounts[k][-1], n) for n in left if n > 0)}) if k in partly else amounts[k] for k in keys}
    needs = lambda mix: sum(n for k, n in mix.items() if k.partition(":")[0] in CASH_MOVES)

    def score(mix):
        value, over = pricer.value(mix), needs(mix) - cash
        return (0, -over) if over > 0 else (1, float("-inf")) if value is None else (1, value - needs(mix) / CENT - sum(n for k, n in mix.items() if moves[k.partition(":")[0]].get("later")) / (10 * CENT))      # on a tie, less tax later

    def climb(mix):
        """Change one move at a time as long as it helps, then two at a time."""
        while True:
            for some in (1, 2):
                top = max(({**mix, **dict(zip(ks, ns))} for ks in combinations(keys, some) for ns in product(*(amounts[k] for k in ks))), key=score, default=mix)
                if score(top) > score(mix):
                    mix = top
                    break
            else:
                return mix

    nothing = dict.fromkeys(keys, 0)
    if prod(len(amounts[k]) for k in keys) <= limit:
        mix = max((dict(zip(keys, x)) for x in product(*(amounts[k] for k in keys))), key=score)
    else:
        mix = max((climb(nothing), climb({k: amounts[k][-1] for k in keys})), key=score)
    top_up = [k for k in partly if k in mix]
    for k in top_up:                    # put what's left of the cash to use
        more = {**mix, k: min(amounts[k][-1], mix[k] + spare - needs(mix))}
        if needs(mix) < spare and score(more) > score(mix):
            mix = more
    mix = {k: n for k, n in mix.items() if n}
    while True:
        whole = pricer.value(mix)
        each = {k: whole - (pricer.value({j: n for j, n in mix.items() if j != k}) or 0) for k in mix}
        useless = [k for k, n in each.items() if n < 1]
        if not useless:
            return {"mix": mix, "value": whole, "cash": needs(mix), "each": each}
        del mix[min(useless, key=each.get)]


# ---------------------------------------------------------------- the report

def show(title, b, moves, facts, ret, fed, shown=()):
    """shown has the moves the reader has already seen in full."""
    print(f"\n{title}: ${b['value']:,}" + (f", with ${b['cash']:,} of cash" if b["cash"] else ""))
    for key in sorted(b["mix"], key=b["each"].get, reverse=True):
        move = key.partition(":")[0]
        m, end = moves[move], last_day(moves[move], ret, fed)
        amount = "" if move in ("home_office", "vehicle") else f": ${b['mix'][key]:,}"
        print(f"  - {name(key, m, facts)}{amount}, saves ${b['each'][key]:,}. " + (f"Do it by {end:%B} {end.day}, {end.year}." if end else "It already happened, so there's no deadline."))
        if key in shown:
            continue
        x = facts["found"][int(key[6:]) - 1] if move == "found" else {"place": ""}
        letter = " For a gift this size, they need the charity's letter before filing (26 USC 170(f)(8))." if ".charity_" in x["place"] and money(x["amount"]) >= fed["charity_letter_from"] else ""
        print(f"    Rule: {m['rule']['cite']}. Keep: {m['records']}.{letter}")
        if m.get("later"):
            print(f"    Later: {m['later']}")
        if move in MOVED:
            print("    Counted over two years, because it takes the deduction away from next year. That assumes next year looks like this one.")
        if risk(key, moves, facts) == "medium":
            print("    Medium risk: only if the facts are true. The IRS may ask for proof.")


def report(ret, facts, today):
    check_facts(ret, facts)
    pricer = Pricer(ret, facts)
    fed, cash = pricer.base["federal"]["data"], whole(facts["cash"])
    moves = engine.load(ret["tax_year"], "moves")
    amounts, left_out = offered(ret, facts, moves, pricer, today)
    low, both = (best(amounts, pricer, cash, risks, moves) for risks in ({"low"}, {"low", "medium"}))

    if fed.get("estimate_only"):
        print(f"ESTIMATE for {ret['tax_year']}. {fed['estimate_only']['why']}")
    for s in ret["states"]:
        if s["state"] not in pricer.base["states"]:
            print(f"{pricer.base['state_stops'].get(s['state'], s['state'])} These savings leave it out.")
    if pricer.questions:
        print("\nAnswer these first. They go in answers, and the totals may go up:")
        for q in pricer.questions:
            print(f"  - {q}")
    if both["mix"]:
        show("Low risk", low, moves, facts, ret, fed)
        if any(risk(k, moves, facts) == "medium" for k in both["mix"]):
            show("Low and medium risk", both, moves, facts, ret, fed, low["mix"])
        else:
            print("\nNo medium-risk move adds anything.")
    else:
        print("\nNothing yet. Answer the questions above, then run this again." if pricer.questions else "\nNothing found that would save money.")
    new = dict.fromkeys(pricer.notes(low["mix"]) + pricer.notes(both["mix"]))
    if new:
        print("\nThese would be new on the return:")
        for n in new:
            print(f"  - {n}")
    unused = [k for k in amounts if k not in both["mix"]]
    if unused:
        print("\nNot in the plan:")
    for key in unused:
        alone = [pricer.value({key: n}) for n in amounts[key][1:]]
        most = max((n for n in alone if n is not None), default=None)
        why = "It needs an answer first" if most is None else "It wouldn't save anything" if most < 1 else f"It would save ${most:,} alone, but it doesn't fit the cash or adds nothing to the moves above"
        print(f"  - {name(key, moves[key.partition(':')[0]], facts)}. {why}.")
    if left_out:
        print("\nNot offered:")
        for what, why in left_out:
            print(f"  - {what}. {why}")
    if len(both["mix"]) > 1:
        print("\nThe separate amounts can add up to more or less than the total, because moves affect each other.")
    print("\nNothing was added to the return. This list isn't complete.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("return_file")
    ap.add_argument("plan_file")
    a = ap.parse_args()
    try:
        from prepare import stop_if_private
        ret, facts = (json.loads(Path(f).read_text(encoding="utf-8")) for f in (a.return_file, a.plan_file))
        for x in (ret, facts):
            stop_if_private(x)
        report(ret, facts, date.today())
        return 0
    except json.JSONDecodeError as e:
        print(f"The file isn't valid JSON: {e}", file=sys.stderr)
        return 2
    except (InputError, OSError) as e:
        print(f"Needs fixing: {e}", file=sys.stderr)
        return 2
    except Unsupported as e:
        print(f"STOP. {e}", file=sys.stderr)
        return 4


if __name__ == "__main__":
    sys.exit(main())
