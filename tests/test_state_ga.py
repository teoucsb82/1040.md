"""Georgia. The expected numbers were worked out by hand from the 2025 IT-511 booklet and Form 500, or are the booklet's own examples."""
import copy
import json
import sys
import unittest
from datetime import date
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/do-my-taxes/scripts"))
from pypdf import PdfReader  # noqa: E402

import engine  # noqa: E402
import packet  # noqa: E402
import prepare  # noqa: E402
from states import STATES, ga  # noqa: E402

EXAMPLE = json.loads((ROOT / "examples/states/ga.json").read_text())
DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/georgia.json").read_text())
PLAIN = {"other_adjustments": False, "other_credits": False, "unborn_dependents": 0, "path2college": [], "high_deductible_premiums": 0, "caregiving_expenses": 0,
         "disabled_under_62": {}, "military_retirement": {}, "railroad_retirement": {}, "veteran_survivor_income": {}, "credit_from_last_year": 0}
LOW = {"children": 0, "inmate": False, "filed_in_time": True}


def w2(owner, wages, tax=0, employer="Example Hospital"):
    base = min(wages, 176100)
    return {"owner": owner, "employer": employer, "box1": wages, "box2": 0, "box3": base, "box4": round(base * .062, 2), "box5": wages,
            "box6": round(wages * .0145 + max(0, wages - 200000) * .009, 2), "state": [{"state": "GA", "wages": wages, "tax": tax}]}


def person(wages=0, tax=0, born="1985-04-12", status="single", kids=0, more=None, **georgia):
    """One person. kids is how many of the example's two children. more changes the rest of the return, and georgia the state's answers."""
    r = copy.deepcopy(EXAMPLE)
    del r["spouse"]
    r.update(filing_status=status, dependents=r["dependents"][:kids], interest=[], retirement_income=[], w2s=[w2("taxpayer", wages, tax)] * bool(wages))
    r["taxpayer"]["birth_date"] = born
    r.update(more or {})
    r["georgia"] = {**copy.deepcopy(PLAIN), **georgia}
    return r


def couple(a=0, b=0, tax=0, born=("1985-04-12", "1983-09-30"), kids=0, more=None, **georgia):
    r = copy.deepcopy(EXAMPLE)
    r.update(dependents=r["dependents"][:kids], interest=[], retirement_income=[], w2s=[w2("taxpayer", a, tax)] * bool(a) + [w2("spouse", b, 0, "Sample Diner")] * bool(b))
    r["taxpayer"]["birth_date"], r["spouse"]["birth_date"] = born
    r.update(more or {})
    r["georgia"] = {**copy.deepcopy(PLAIN), **georgia}
    return r


def pension(amount, owner="taxpayer", ira=False, **more):
    x = {"payer": "Example Plan", "owner": owner, "kind": "ira" if ira else "pension", "code": "7", "box1": amount, "box2a": amount}
    return {**x, **({"nondeductible_contributions": False, "converted_to_roth": False} if ira else {}), **more}


def bonds(amount, exempt=0, **more):
    return [{"payer": "Example Bond Fund", "amount": amount, "private_activity": 0, "georgia_exempt": exempt, **more}]


def deductions(**x):
    return {"itemized_deductions": {"mortgage_within_limits": True, **x}}


def run(r):
    x = engine.compute(copy.deepcopy(r))
    if x["state_stops"]:
        raise AssertionError(x["state_stops"])
    return x


def state(r):
    return run(r)["states"]["GA"]


class Georgia(unittest.TestCase):
    def lines(self, r, part="L", **expected):
        got = state(r)[part]
        self.assertEqual({k: got.get(k[1:], 0) for k in expected}, expected)

    def stops(self, r, words):
        self.assertIn(words, engine.compute(copy.deepcopy(r))["state_stops"].get("GA", "it didn't stop"))

    def missing(self, r, words):
        with self.assertRaises(engine.InputError) as e:
            engine.compute(copy.deepcopy(r))
        self.assertIn(words, str(e.exception))


class Tax(Georgia):
    def test_example(self):
        """38,000 + 27,500 + 102 interest + 24,000 pension = 89,602. Off: the pension (over 17,500, and he earned over 17,500), 1,200 to Path2College, 40 from Treasury bills.
        64,362 - 24,000 - 2 x 4,000 = 32,362. x .0519 = 1,679.59. 1,250 + 900 was withheld."""
        self.lines(EXAMPLE, L8=89602, L9=-25240, L10=64362, L11=24000, L13=40362, L14=8000, L15a=32362, L15c=32362, L16=1680, L23=1680, L24=2150, L28=2150, L30=470, L46=470, L45=0)
        self.lines(EXAMPLE, "S", L7e=24000, L9=1200, L10=40, L13=25240, L14=-25240)

    def test_rounding(self):
        """15,000 x .0519 = 778.50 rounds up. 14,999 x .0519 = 778.45 rounds down."""
        self.lines(person(27000), L15c=15000, L16=779)
        self.lines(person(26999), L15c=14999, L16=778)

    def test_owes_and_refund(self):
        """60,000 - 12,000 = 48,000. x .0519 = 2,491.20."""
        self.lines(person(60000, 2500), L16=2491, L30=9, L46=9, L29=0, L45=0)
        self.lines(person(60000, 2400), L29=91, L45=91, L30=0, L46=0)
        self.lines(person(60000, 2491), L45=0, L46=0)

    def test_standard_deduction(self):
        """Only a joint return gets 24,000. A surviving spouse gets 12,000."""
        self.lines(person(60000, status="hoh", kids=1), L11=12000, L14=4000, L15c=44000, L16=2284)          # 2,283.60
        self.lines(couple(40000, 20000), L11=24000, L15c=36000, L16=1868)                                    # 1,868.40

    def test_dependents_and_unborn(self):
        """1 child and twins on the way: 3 x 4,000. 60,000 - 12,000 - 12,000 = 36,000."""
        self.lines(person(60000, status="hoh", kids=1, unborn_dependents=2), L7a=1, L7b=2, L7c=3, L14=12000, L15c=36000, L16=1868)
        for bad in (-1, True, "1", 1.5, None):
            self.missing(person(60000, unborn_dependents=bad), "unborn_dependents")

    def test_income_below_the_deductions(self):
        """9,000 - 12,000 is -3,000, and the tax is 0."""
        self.lines(person(9000, 100), L13=-3000, L15a=-3000, L15c=-3000, L16=0, L23=0, L46=100)

    def test_payments(self):
        """2,000 withheld + 300 estimated + 50 from last year + 75 with the extension. 2,491 - 2,425 = 66."""
        r = person(60000, 2000, credit_from_last_year=50, extension_payment=75)
        r["estimated_payments"]["georgia"] = 300
        self.lines(r, L24=2000, L26=425, L28=2425, L45=66)

    def test_withholding_on_a_1099(self):
        """Each statement goes in its own box, and only if Georgia tax was withheld."""
        r = person(60000, 2000.4, more={"retirement_income": [pension(5000, georgia_withheld=200.3), pension(1000)]})
        st = state(r)
        self.assertEqual(st["L"]["24"], 2201)            # 2,200.70
        self.assertEqual(st["statements"], [("W-2", "Example Hospital", 60000, 2000), ("1099", "Example Plan", 5000, 200)])
        r["retirement_income"] = [pension(1000, georgia_withheld=10) for _ in range(5)]
        self.assertEqual(len(state(r)["statements"]), 6)
        r["retirement_income"].append(pension(1000, georgia_withheld=10))
        self.stops(r, "six")


class LowIncomeCredit(Georgia):
    def test_table(self):
        """Booklet page 35, both sides of every edge."""
        for agi, each in ((-500, 26), (0, 26), (5999, 26), (6000, 20), (7999, 20), (8000, 14), (9999, 14), (10000, 8), (14999, 8), (15000, 5), (19999, 5), (20000, 0)):
            self.assertEqual(ga.under(DATA["low_income_credit"]["each"], agi, 0), each, agi)

    def test_one_person(self):
        """14,000 - 12,000 = 2,000. x .0519 = 103.80. The credit is 1 x 8."""
        self.lines(person(14000, low_income_credit=LOW), L16=104, L17a=1, L17b=8, L17c=8, L22=8, L23=96)
        self.lines(person(15000, low_income_credit=LOW), L16=156, L17b=5, L23=151)          # 3,000 x .0519 = 155.70

    def test_child_counts_and_age_counts_twice(self):
        """Head of household with a child: 18,000 - 16,000 = 2,000, tax 104. 2 exemptions x 5 = 10. At 65 there's one more: 3 x 5 = 15."""
        self.lines(person(18000, status="hoh", kids=1, low_income_credit={**LOW, "children": 1}), L16=104, L17a=2, L17c=10, L23=94)
        # One person of 65: 18,000 - 5,000 of wages on Schedule 1 - 12,000 = 1,000, tax 51.90. 2 x 5 = 10.
        self.lines(person(18000, born="1959-05-05", low_income_credit=LOW), L16=52, L17a=2, L17c=10, L23=42)

    def test_bonds_may_not_count_as_retirement_income(self):
        """The booklet doesn't say whether other states' bond interest belongs on page 2, so stop when it would matter."""
        self.stops(person(0, born="1959-05-05", more={"retirement_income": [pension(19000)], "tax_exempt_interest": bonds(70000)}), "bonds")

    def test_not_everyone_can_claim_it(self):
        for no in ({"inmate": True}, {"filed_in_time": False}):
            self.lines(person(14000, low_income_credit={**LOW, **no}), L16=104, L17c=0, L23=104)
        r = person(14000)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.lines(r, L16=104, L17c=0)
        self.lines(person(20000), L16=415, L17c=0)            # 8,000 x .0519 = 415.20
        self.lines(person(11000), L16=0, L17c=0)              # no tax, so no question

    def test_has_to_be_answered(self):
        self.missing(person(14000), "low_income_credit")
        for key in LOW:
            self.missing(person(14000, low_income_credit={k: v for k, v in LOW.items() if k != key}), key)
        self.missing(person(14000, low_income_credit={**LOW, "children": 1}), "children")        # there's no dependent

    def test_no_more_than_the_tax(self):
        """12,100 - 12,000 = 100. x .0519 = 5.19, so 5 of the 8 is used."""
        self.lines(person(12100, low_income_credit=LOW), L16=5, L17b=8, L17c=5, L23=0)

    def test_other_states_bonds_count_as_income_here(self):
        """AGI 5,000 + 10,000 of bonds - 12,000 = 3,000, tax 156. The credit goes by the 5,000: 1 x 26."""
        self.lines(person(5000, more={"tax_exempt_interest": bonds(12000, 2000)}, low_income_credit=LOW), L8=5000, L9=10000, L16=156, L17b=26, L23=130)

    def test_couple_with_a_dependent_spouse(self):
        r = couple(5000, 5000, more={"tax_exempt_interest": bonds(20000)}, low_income_credit=LOW)
        self.lines(r, L16=311, L17a=2, L17b=8, L17c=16)       # 30,000 - 24,000 = 6,000, tax 311.40
        r["spouse"]["can_be_claimed_as_dependent"] = True
        self.stops(r, "claim")


class Retirement(Georgia):
    def test_booklet_example(self):
        """Page 24: wages 68,300, interest 82,500, gains 30,450, other 75,150, pensions 24,850, rent 194,700. Line 14 is 407,650 and the exclusion is 65,000."""
        P = ga.exclusion({"1": 68300, "6": 82500, "9": 30450, "10": 75150, "12": 24850, "13": 194700}, 65000, 5000)
        self.assertEqual((P["3"], P["5"], P["14"], P["15"], P["17"]), (68300, 5000, 407650, 412650, 65000))

    def test_losses(self):
        """A business loss makes line 5 zero, not negative. The same for line 14."""
        P = ga.exclusion({"1": 1000, "2": -4000, "12": 9000}, 65000, 5000)
        self.assertEqual((P["3"], P["5"], P["17"]), (-3000, 0, 9000))
        P = ga.exclusion({"1": 4000, "9": -3000, "6": 500}, 65000, 5000)
        self.assertEqual((P["5"], P["14"], P["17"]), (4000, 0, 4000))
        P = ga.exclusion({"1": 5001}, 35000, 5000)
        self.assertEqual((P["5"], P["17"]), (5000, 5000))

    def test_ages(self):
        """61 gets nothing, 62 to 64 gets up to 35,000, 65 gets up to 65,000."""
        for born, off in (("1964-01-02", 0), ("1963-12-31", 35000), ("1961-01-02", 35000), ("1960-12-31", 65000)):
            self.lines(person(0, born=born, more={"retirement_income": [pension(100000)]}), "S", L7a=off)

    def test_new_years_birthdays_stop(self):
        for born in ("1964-01-01", "1961-01-01"):
            self.stops(person(0, born=born, more={"retirement_income": [pension(100000)]}), "January 1")
        self.lines(person(60000, born="1962-01-01"), L16=2232)          # 63 either way: 60,000 - 5,000 - 12,000 = 43,000, tax 2,231.70

    def test_couple(self):
        """Taxpayer, 67: interest 2,000 + 1,000, pension 40,000 = 43,000. Spouse, 63: 5,000 of 9,000 wages, interest 2,000, dividends 3,000, IRA 28,000 = 38,000, held to 35,000.
        AGI: 9,000 + 5,600 + 3,000 + 68,000 + 85% of 20,000 = 102,600. Off: 43,000 + 35,000 + 17,000 + 600 from the Treasury = 95,600."""
        more = {"interest": [{"payer": "A", "amount": 4000, "owner": "joint"}, {"payer": "B", "amount": 1000, "owner": "taxpayer"}, {"payer": "T-bills", "amount": 600, "us_treasury": 600, "owner": "joint"}],
                "dividends": [{"payer": "C", "ordinary": 3000, "qualified": 0, "owner": "spouse"}],
                "retirement_income": [pension(40000), pension(28000, "spouse", ira=True)], "ssa_1099": [{"owner": "taxpayer", "box5": 20000, "includes_earlier_years": False}]}
        r = couple(0, 9000, born=("1958-03-03", "1962-08-08"), more=more, us_government_dividends=0)
        self.lines(r, L8=102600, L9=-95600, L10=7000, L13=-17000, L16=0)
        self.lines(r, "S", L7a=43000, L7d=35000, L8=17000, L10=600, L13=95600)
        P = state(r)["P"]
        self.assertEqual({k: P["taxpayer"].get(k, 0) for k in ("1", "5", "6", "7", "11", "12", "14", "17")}, {"1": 0, "5": 0, "6": 3000, "7": 0, "11": 0, "12": 40000, "14": 43000, "17": 43000})
        self.assertEqual({k: P["spouse"].get(k, 0) for k in ("1", "5", "6", "7", "11", "12", "14", "15", "17")}, {"1": 9000, "5": 5000, "6": 2000, "7": 3000, "11": 28000, "12": 0, "14": 33000, "15": 38000, "17": 35000})
        for section, i in (("interest", 0), ("dividends", 0)):
            bad = copy.deepcopy(r)
            del bad[section][i]["owner"]
            self.missing(bad, f"{section} #1: owner")
        r["dividends"][0]["ordinary"], r["georgia"]["us_government_dividends"] = 3000, 500
        self.lines(r, "S", L7d=35000, L10=1100)            # all the dividends are the spouse's: 37,500 is still over the limit
        r["dividends"].append({"payer": "D", "ordinary": 100, "qualified": 0, "owner": "taxpayer"})
        self.stops(r, "fund dividends")

    def test_capital_gains(self):
        """A loss counts at the federal 3,000 limit. 2,000 interest + 10,000 pension - 3,000 = 9,000."""
        sale = [{"broker": "Example", "description": "XYZ", "term": "long", "acquired": "2020-01-01", "sold": "2025-02-02", "proceeds": 1000, "cost": 9000, "on_1099b": True, "basis_reported_to_irs": True}]
        more = {"interest": [{"payer": "A", "amount": 2000, "owner": "taxpayer"}], "retirement_income": [pension(10000)], "sales": sale}
        self.lines(person(0, born="1950-05-05", more=more), "S", L7a=9000)
        r = couple(0, 30000, born=("1950-05-05", "1980-05-05"), more=more)
        self.missing(r, "capital_gains_owner")
        for who, off in (("taxpayer", 9000), ("spouse", 12000), ("joint", 10500)):
            r["georgia"]["capital_gains_owner"] = who
            self.lines(r, "S", L7a=off)
        r["georgia"]["capital_gains_owner"] = "mixed"
        self.stops(r, "gains")

    def test_other_income(self):
        """Unemployment and crypto rewards go on line 10. 3,000 - 500 repaid + 400 = 2,900."""
        more = {"unemployment": [{"payer": "GA DOL", "owner": "taxpayer", "amount": 3000, "repaid": 500}], "digital_income": [{"source": "Staking", "amount": 400, "owner": "taxpayer"}], "digital_assets": True}
        r = person(60000, born="1950-05-05", more=more)
        self.assertEqual(state(r)["P"]["taxpayer"]["10"], 2900)
        self.lines(r, "S", L7a=7900)

    def test_disabled_before_62(self):
        """5,000 of 20,000 wages + 30,000 pension = 35,000. 50,000 - 35,000 - 12,000 = 3,000, tax 155.70."""
        r = person(20000, born="1970-02-02", more={"retirement_income": [pension(30000)]}, disabled_under_62={"taxpayer": {"date": "2019-05-01", "type": "Back injury"}})
        self.lines(r, "S", L7a=0, L7c=35000)
        self.lines(r, L16=156)
        r["georgia"]["disabled_under_62"]["taxpayer"].pop("date")
        self.missing(r, "date")
        self.missing(couple(20000, born=("1960-02-02", "1980-02-02"), disabled_under_62={"taxpayer": {"date": "2019-05-01", "type": "x"}}), "under 62")
        self.stops(person(20000, born="1970-02-02", more={"retirement_income": [pension(30000)]}, disabled_under_62={"taxpayer": {"date": "2019-05-01", "type": "x"}}, military_retirement={"taxpayer": 30000}), "both")

    def test_taxable_child_care_benefits(self):
        """Nobody says whose earnings they are, so stop if they'd change line 5."""
        care = {"providers": [], "people": [], "benefits": {"carried_in": 0, "forfeited": 0, "expenses_incurred": 0, "from_own_business": False}}
        w = w2("taxpayer", 3000)
        w["box10"] = 1000
        r = person(born="1960-02-02", more={"w2s": [w], "care": care, "retirement_income": [pension(30000)]})
        self.stops(r, "child care benefits")
        w.update(w2("taxpayer", 30000))
        self.lines(r, "S", L7a=35000)


class Military(Georgia):
    def test_edges(self):
        """Schedule 1, page 3. It takes 17,501 of each to go past line 3."""
        for pay, earned, off in ((12000, 90000, 12000), (17500, 90000, 17500), (17501, 17500, 17500), (17501, 17501, 17501), (35000, 20000, 35000), (40000, 20000, 35000), (40000, 100, 17500), (40000, -5, 17500)):
            M = ga.military(pay, earned, 0, DATA["military"])
            self.assertEqual(M.get("8", M["3"]), off, (pay, earned))

    def test_page_3(self):
        r = person(16000, more={"retirement_income": [pension(40000)]}, military_retirement={"taxpayer": 40000})
        self.lines(r, "S", L7b=17500)
        self.assertNotIn("8", state(r)["M"]["taxpayer"])
        r["w2s"] = [w2("taxpayer", 17501)]
        self.lines(r, "S", L7b=35000)

    def test_at_62_it_is_ordinary_retirement_income(self):
        r = person(50000, born="1963-06-06", more={"retirement_income": [pension(20000)]}, military_retirement={"taxpayer": 20000})
        self.lines(r, "S", L7a=25000, L7b=0)

    def test_no_more_than_the_1099s(self):
        self.missing(person(16000, more={"retirement_income": [pension(100)]}, military_retirement={"taxpayer": 101}), "military_retirement")

    def test_pay_that_shows_no_state(self):
        """Pay from work outside Georgia may not count as Georgia earnings, so stop if it would decide this."""
        r = person(30000, more={"retirement_income": [pension(40000)]}, military_retirement={"taxpayer": 40000})
        r["w2s"][0]["state"] = []
        self.stops(r, "earned in Georgia")


class Subtractions(Georgia):
    def test_path2college(self):
        self.lines(person(60000, path2college=[5000, 3000]), "S", L9=7000)
        self.lines(couple(60000, path2college=[9000, 5000]), "S", L9=13000)
        self.missing(person(60000, path2college=5000), "path2college")

    def test_railroad_and_survivor_money(self):
        """Railroad pensions go on line 8 and survivor money on line 12. Neither counts on page 2: 30,000 - 8,000 - 5,000 = 17,000."""
        r = person(0, born="1950-01-05", more={"retirement_income": [pension(30000)]}, railroad_retirement={"taxpayer": 8000}, veteran_survivor_income={"taxpayer": 5000})
        self.lines(r, "S", L7a=17000, L8=8000, L12=5000, L13=30000)
        r["georgia"]["railroad_retirement"] = {"taxpayer": 25001}
        self.missing(r, "more than")

    def test_state_refund(self):
        """A refund from Georgia is taxed. Another state's, or Georgia's surplus refund, isn't."""
        back = {"state_refund": {"amount": 900, "itemized_last_year": True, "deducted_income_tax_last_year": True, "unusual": False, "line_5a": 3000, "line_5d": 5000, "line_5e": 5000, "line_17": 30000,
                                 "filing_status_last_year": "single", "age_or_blind_boxes_last_year": 0}}
        self.missing(person(60000, more=back), "nontaxable_refund")
        self.lines(person(60000, more=back, nontaxable_refund=0), L8=60900, L9=0)
        self.lines(person(60000, more=back, nontaxable_refund=400), "S", L12=400)
        self.missing(person(60000, more=back, nontaxable_refund=901), "nontaxable_refund")

    def test_high_deductible_premiums(self):
        self.lines(person(60000, high_deductible_premiums=1000), "S", L12=1000)

    def test_high_deductible_booklet_example(self):
        """Page 23: 1,000 of 8,000 in medical costs, 2,000 allowed. 750 comes off. Here 80,000 x 7.5% = 6,000, so 2,000 of 8,000 is allowed."""
        r = person(80000, more=deductions(medical_expenses=8000, mortgage_interest=20000), high_deductible_premiums=1000, other_states_income_tax=0)
        self.missing(r, "premiums_in_medical_expenses")
        r["georgia"]["premiums_in_medical_expenses"] = True
        self.lines(r, "S", L12=750)
        r["georgia"]["premiums_in_medical_expenses"] = False
        self.lines(r, "S", L12=1000)

    def test_two_things_on_line_12(self):
        st = state(person(0, more={"retirement_income": [pension(30000)]}, veteran_survivor_income={"taxpayer": 5000}, high_deductible_premiums=1000))
        self.assertEqual(st["S"]["12"], 6000)
        self.assertEqual([n for _, n in st["other"]], [1000, 5000])


class Itemizing(Georgia):
    def test_state_and_local_tax_limit(self):
        """6,000 + 9,000 + 14,000 = 29,000. Georgia allows 10,000 of the 15,000 in taxes. 120,000 - 24,000 = 96,000, tax 4,982.40, less 300."""
        r = person(120000, 6000, more=deductions(real_estate_tax=9000, mortgage_interest=14000), other_states_income_tax=0)
        self.lines(r, L11=0, L12a=29000, L12b=5000, L12c=24000, L13=96000, L16=4982, L19=300, L22=300, L23=4682, L46=1318)
        self.missing({**r, "georgia": {k: v for k, v in r["georgia"].items() if k != "other_states_income_tax"}}, "other_states_income_tax")
        r["georgia"]["other_states_income_tax"] = 1
        self.stops(r, "other state")
        self.lines(person(120000, 6000, more=deductions(real_estate_tax=4000, mortgage_interest=14000), other_states_income_tax=0), L12a=24000, L12b=0, L12c=24000)
        self.lines(person(120000, 6000, more=deductions(real_estate_tax=4001, mortgage_interest=14000), other_states_income_tax=0), L12a=24001, L12b=1, L12c=24000)

    def test_sales_tax_needs_no_answer(self):
        self.lines(person(120000, more=deductions(sales_tax=3000, mortgage_interest=20000)), L12a=23000, L12b=0)

    def test_couple(self):
        """Nothing official says whether a couple gets 300 or 600, so it claims 300, which is right either way, and says to ask. 5,000 + 9,000 + 20,000 = 34,000, less 4,000. 150,000 - 30,000 = 120,000, tax 6,228."""
        r = couple(150000, tax=5000, more=deductions(real_estate_tax=9000, mortgage_interest=20000), other_states_income_tax=0)
        self.lines(r, L12c=30000, L16=6228, L19=300, L23=5928)
        self.assertIn("up to $300 more", " ".join(run(r)["notes"]))
        for n in (300, 600):
            r["georgia"]["itemizer_credit"] = n
            self.lines(r, L12c=30000, L16=6228, L19=n, L23=6228 - n)
            self.assertNotIn("up to $300 more", " ".join(run(r)["notes"]))
        r["georgia"]["itemizer_credit"] = 450
        self.missing(r, "300 or 600")

    def test_credit_stops_at_the_tax(self):
        """36,000 - 30,000 = 6,000, tax 311.40. There's no question for a couple when 300 already covers the tax."""
        self.lines(person(36000, more=deductions(sales_tax=1000, mortgage_interest=29000)), L16=311, L19=300, L23=11)
        self.lines(person(33000, more=deductions(sales_tax=1000, mortgage_interest=29000)), L16=156, L19=156, L23=0)          # 3,000 x .0519 = 155.70
        self.lines(couple(38000, more=deductions(sales_tax=1000, mortgage_interest=32000)), L16=260, L19=260, L23=0)            # 5,000 x .0519 = 259.50

    def test_when_the_standard_deduction_would_be_better(self):
        """35,000 of taxes counts as 10,000 here, against a 24,000 standard deduction. The booklet and the law disagree on whether they can switch."""
        r = couple(300000, tax=10000, more=deductions(real_estate_tax=25000), other_states_income_tax=0, itemizer_credit=600)
        self.stops(r, "standard deduction")

    def test_note_when_itemizing_both_would_pay(self):
        """Federal standard 15,750, itemized 15,000. Georgia would save 3,000 x 5.19% + 300, and the IRS would take 750 x 12%."""
        r = person(60000, more=deductions(sales_tax=1000, mortgage_interest=14000))
        self.assertIn("itemized on both", " ".join(run(r)["notes"]))
        self.assertNotIn("itemized on both", " ".join(run(person(60000))["notes"]))


class Credits(Georgia):
    def care(self, expenses, **more):
        r = couple(60000, 30000, kids=1, more=more)
        r["care"] = {"providers": [{"name": "Example Day Care", "address": "1 Example Street, Atlanta, GA 30303", "paid": expenses, "household_employee": False, "relative_who_cannot_count": False, "tin_type": "ein"}],
                     "people": [{"who": "dependent 1", "expenses": expenses, "cannot_care_for_self": False}], "paid_for_last_year": 0}
        return r

    def test_child_care(self):
        """AGI 90,000: the federal credit is 20%. 3,000 x 20% = 600, and Georgia adds half. 2,005 x 20% = 401, and half is 200.50."""
        self.lines(self.care(3000), L20=300)
        self.lines(self.care(3000), "C", L1=600, L3=300, L4=300)
        self.lines(self.care(2005), "C", L1=401, L3=201, L4=201)

    def test_caregiving(self):
        """10%, up to 150. 1,494 x 10% = 149.40."""
        for cost, back in ((1234, 123), (1494, 149), (1500, 150), (4000, 150)):
            self.lines(person(60000, caregiving_expenses=cost), L20=back, L22=back)

    def test_limited_to_the_tax(self):
        """12,500 - 12,000 = 500, tax 25.95. The low income credit takes 8, so 18 of the 150 is used."""
        self.lines(person(12500, caregiving_expenses=2000, low_income_credit=LOW), L16=26, L17c=8, L20=18, L22=26, L23=0)
        self.lines(person(12500, caregiving_expenses=2000, low_income_credit=LOW), "G", L5=150, L6=18)


class Stops(Georgia):
    def test_yes_or_no(self):
        self.stops(person(60000, other_adjustments=True), "Schedule 1")
        self.stops(person(60000, other_credits=True), "credit")

    def test_every_question(self):
        for key in PLAIN:
            r = person(60000, more={"retirement_income": [pension(1000)]})
            del r["georgia"][key]
            self.missing(r, key)

    def test_no_retirement_questions_without_a_1099(self):
        r = person(60000)
        for key in ("military_retirement", "railroad_retirement", "veteran_survivor_income"):
            del r["georgia"][key]
        self.lines(r, L16=2491)

    def test_fund_dividends(self):
        self.missing(person(60000, more={"dividends": [{"payer": "C", "ordinary": 3000, "qualified": 0}]}), "us_government_dividends")


class Paper(Georgia):
    def filing(self, r):
        x = run(r)
        st = x["states"]["GA"]
        return STATES["GA"].filing(r, x["federal"], st, {}), STATES["GA"].forms(r, x["federal"], st, {}, None)

    def test_where_it_goes(self):
        self.assertIn("PO BOX 740392", self.filing(person(60000, 2500))[0]["address"])
        self.assertIn("PO BOX 740399", self.filing(person(60000, 2400))[0]["address"])

    def test_federal_copy(self):
        """From 40,000 of income, when income is less than the W-2s, when itemizing, or for the child care credit."""
        self.assertEqual([len(self.filing(person(n))[1]) for n in (39999, 40000)], [0, 1])
        self.assertEqual(len(self.filing(person(36000, more=deductions(sales_tax=1000, mortgage_interest=29000)))[1]), 1)

    def test_what_to_type(self):
        text = " ".join(self.filing(EXAMPLE)[0]["fill_in"])
        for words in ("Residency Status: type 1", "Filing Status: type B", "Ana", "Daughter", "Example Hospital"):
            self.assertIn(words, text)

    def test_packet(self):
        x = run(EXAMPLE)
        private = prepare.clean_private({"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654", "dependent_ssns": ["000-11-2222", "000-11-3333"], "employer_ids": ["00-1234567", "00-7654321"]}, x["federal"]["deps"])
        pdf = packet.build(copy.deepcopy(EXAMPLE), x, private, lambda key: Path("/nowhere"), date(2026, 3, 1))
        text = " ".join(" ".join(p.extract_text().split()) for p in PdfReader(BytesIO(pdf)).pages)
        for words in ("Georgia numbers to copy", "Form 500 Schedule 1, page 3", "GEORGIA DEPARTMENT OF REVENUE", "Don't staple"):
            self.assertIn(words, text)


if __name__ == "__main__":
    unittest.main()
