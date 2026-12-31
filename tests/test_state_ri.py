"""Rhode Island. The expected numbers were worked out by hand from the 2025 RI-1040 resident instructions (Rev. 11/2025), the forms, the printed tax table, the health coverage instructions and R.I. Gen. Laws title 44."""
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
import setup_state  # noqa: E402
from states import ri  # noqa: E402

EXAMPLE = json.loads((ROOT / "examples/states/ri.json").read_text())
DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/rhode_island.json").read_text())
KID = EXAMPLE["dependents"][0]
RENTER = {"disability_benefits": False, "home_is_taxed": True, "payments_are_current": True, "arrives_by_deadline": True, "people": 1, "children": 0, "others_income": {}, "cash_assistance": 0, "untaxed_income": 0, "bank_withdrawals": 0,
          "rent": 6000, "landlord": {"name": "Example Homes", "address": "5 Example Road, Providence", "phone": "555-555-0123"}}
OWNER = {**{k: v for k, v in RENTER.items() if k not in ("rent", "landlord")}, "property_tax": 1500}


def one(wages=60000, held=1600, status="single", island=None, **changes):
    """One person with a job and nothing else. island changes answers in that section."""
    r = copy.deepcopy(EXAMPLE)
    if status != "mfj":
        del r["spouse"]
    r.update(filing_status=status, dependents=[], interest=[])
    r["w2s"] = r["w2s"][:1]
    r["w2s"][0].update(box1=wages, box2=0, box3=min(wages, 176100), box4=round(min(wages, 176100) * .062, 2), box5=wages, box6=round(wages * .0145 + max(0, wages - 200000) * .009, 2), state=[{"state": "RI", "wages": wages, "tax": held}])
    if status == "hoh":
        r.update(dependents=[copy.deepcopy(KID)], qualifying_person="Ana Sample", paid_over_half_cost_of_home=True, unmarried_or_lived_apart=True)
    if status == "qss":
        r.update(dependents=[copy.deepcopy(KID)], spouse_death_year=2024, paid_over_half_cost_of_home=True)
    r["rhode_island"].update({"college_savings": 0, "use_tax": 0, **copy.deepcopy(island or {})})
    r.update(copy.deepcopy(changes))
    return r


def born(r, taxpayer=None, spouse=None):
    for who, day in (("taxpayer", taxpayer), ("spouse", spouse)):
        if day:
            r[who]["birth_date"] = day
    return r


def pension(amount, kind="other", owner="taxpayer", **more):
    return dict({"payer": "Example Plan", "owner": owner, "kind": "pension", "code": "7", "box1": amount, "box2a": amount, "rolled_over": 0, "rhode_island_kind": kind}, **more)


def ira(amount, **more):
    return dict({"payer": "Example IRA", "owner": "taxpayer", "kind": "ira", "code": "7", "box1": amount, "rolled_over": 0, "nondeductible_contributions": False, "converted_to_roth": False}, **more)


def ssa(amount, owner="taxpayer", railroad=False):
    return {"owner": owner, "box5": amount, "includes_earlier_years": False, "rhode_island_railroad": railroad}


def retired(relief=None, benefits=14000, interest=500, status="single", **changes):
    """Someone born in 1955 with Social Security and a little interest: 14,000 + 500 = 14,500 of household income."""
    r = born(one(status=status, w2s=[], ssa_1099=[ssa(benefits)], interest=[{"payer": "Example Bank", "owner": "taxpayer", "amount": interest}], **changes), "1955-04-12", "1956-05-05" if status == "mfj" else None)
    if relief is not None:
        r["rhode_island"]["property_tax_relief"] = copy.deepcopy(relief)
    return r


def run(r):
    x = engine.compute(copy.deepcopy(r))
    return x, x["states"].get("RI")


def state(r):
    x, st = run(r)
    assert st, x["state_stops"]
    return st


def lines(r):
    return state(r)["L"]


def notes(r):
    return " ".join(run(r)[0]["notes"])


def some(d, *keys):
    return {k: d[k] for k in keys}


class Tax(unittest.TestCase):
    def test_against_the_printed_table(self):
        """Pages T-2 to T-7, both ends of each row. "At least" and "but less than"."""
        for low, high, tax in ((0, 50, 0), (50, 100, 3), (2050, 2100, 78), (10050, 10100, 378), (25300, 25350, 950), (30000, 30050, 1126), (45000, 45050, 1688), (79850, 79900, 2995), (79900, 79950, 2997), (82850, 82900, 3138), (95950, 96000, 3760)):
            for x in (low, high - 1):
                self.assertEqual(ri.income_tax(x, DATA), tax, x)

    def test_worksheet(self):
        """Page T-1. 100,000 x 4.75% = 4,750 - 799 = 3,951. 181,650 x 4.75% = 8,628.38 - 799 = 7,829.38. 181,700 x 5.99% = 10,883.83 - 3,051.46 = 7,832.37."""
        self.assertEqual([ri.income_tax(x, DATA) for x in (100000, 181650, 181700)], [3951, 7829, 7832])


class Returns(unittest.TestCase):
    def test_example(self):
        """65,500 + 102 = 65,602. Off: 40 Treasury and 1,000 of the 1,200 saved. 64,562 - 21,800 = 42,762 - 4 x 5,100 = 22,362. Table, 22,375 x 3.75% = 839.06.
        Use tax from the table for 65,602: 40. Withheld 1,220.40. 1,220 - 879 = 341."""
        st = state(EXAMPLE)
        want = {"1": 65602, "2": -1040, "3": 64562, "4": 21800, "5": 42762, "6_count": 4, "6": 20400, "7": 22362, "8": 839, "10a": 839, "12a": 40, "13a": 879, "13b": 879, "14a": 1220, "14g": 1220, "14i": 1220, "16": 341, "17": 341}
        self.assertEqual({k: v for k, v in st["L"].items() if v}, want)
        self.assertEqual({k: v for k, v in st["M"].items() if v}, {"1a": 40, "1g": 1000, "1y": -1040, "Net 1": -1040, "Net 3": -1040})
        self.assertEqual(st["E"], {"3": 2, "4a": 2, "4b": 0, "4c": 0, "5": 4})
        self.assertEqual((st["refund"], st["owed"], st["covered"]), (341, 0, True))

    def test_owes(self):
        """60,000 - 10,900 - 5,100 = 44,000. 44,025 x 3.75% = 1,650.94. Less 1,600."""
        st = state(one())
        self.assertEqual(some(st["L"], "4", "6", "7", "8", "15a", "15c"), {"4": 10900, "6": 5100, "7": 44000, "8": 1651, "15a": 51, "15c": 51})
        self.assertEqual((st["refund"], st["owed"]), (0, 51))
        self.assertNotIn("RI Schedule M", st["sheets"])

    def test_joint_and_surviving_spouse(self):
        """Both 21,800. Joint: 60,000 - 21,800 - 10,200 = 28,000, 28,025 x 3.75% = 1,050.94. A surviving spouse with one child has two exemptions too."""
        for status in ("mfj", "qss"):
            self.assertEqual(some(lines(one(status=status)), "4", "6", "7", "8"), {"4": 21800, "6": 10200, "7": 28000, "8": 1051}, status)

    def test_head_of_household(self):
        """30,000 - 16,350 - 10,200 = 3,450. 3,475 x 3.75% = 130.31. The federal earned income credit for one child is 3,261, x 16% = 521.76. 800 + 522 - 130 = 1,192."""
        L = lines(one(30000, 800, "hoh"))
        self.assertEqual(some(L, "4", "6", "7", "8", "39", "41", "14d", "17"), {"4": 16350, "6": 10200, "7": 3450, "8": 130, "39": 3261, "41": 522, "14d": 522, "17": 1192})

    def test_claimed_by_someone_else(self):
        """The exemption is zero, and the standard deduction stays whole. 20,000 - 10,900 = 9,100. 9,125 x 3.75% = 342.19."""
        r = one(20000)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(some(lines(r), "4", "6_count", "6", "7", "8"), {"4": 10900, "6_count": 0, "6": 0, "7": 9100, "8": 342})

    def test_dependents_on_schedule_e(self):
        """A child at home, one who lives with the other parent, a grown child who lives elsewhere, and a parent."""
        def person(name, relationship, home, child, birth="2015-02-01"):
            return dict(copy.deepcopy(KID), first=name, relationship=relationship, lived_with_you_over_half_year=home, qualifying_child=child, birth_date=birth, months_lived_with_you=12 if home else 2)
        r = one(dependents=[person("Ana", "Daughter", True, True), person("Leo", "Son", False, True), person("Eva", "Daughter", False, False, "1980-02-01"), person("Rosa", "Parent", True, False, "1940-02-01")], status="mfj")
        self.assertEqual(state(r)["E"], {"3": 2, "4a": 1, "4b": 1, "4c": 2, "5": 6})

    def test_higher_incomes(self):
        """Over 254,250 both are cut by a fifth for each 7,250, counting part of one.
        261,500 is one step, 80%: 8,720 and 4,080, 248,700 x 5.99% = 14,897.13 - 3,051.46 = 11,845.67. 261,501 is two, 60%: 251,901 x 5.99% = 15,088.87 less the same = 12,037.41.
        283,250 is 29,000 over, 20%: 280,050 x 5.99% = 16,775.00, 13,723.54. A dollar more gets nothing: 283,251 x 5.99% = 16,966.73, 13,915.27."""
        for wages, deduction, exemption, tax in ((254250, 10900, 5100, 11220), (261500, 8720, 4080, 11846), (261501, 6540, 3060, 12037), (283250, 2180, 1020, 13724), (283251, 0, 0, 13915)):
            self.assertEqual(some(lines(one(wages)), "4", "6", "8"), {"4": deduction, "6": exemption, "8": tax}, wages)
        self.assertEqual(some(lines(one(270000, status="hoh")), "4", "6"), {"4": 6540, "6": 4080})      # 15,750 over is three steps, 40%

    def test_federal_deductions_do_not_count(self):
        """Tips, overtime, car loans and the senior deduction come off after federal adjusted gross income, and so do itemized deductions."""
        r = one(extra_deductions={}, itemized_deductions={"mortgage_interest": 30000, "mortgage_within_limits": True})
        self.assertEqual(some(lines(born(r, "1950-01-01")), "3", "4", "8"), {"3": 60000, "4": 10900, "8": 1651})

    def test_child_care(self):
        """A quarter of Schedule 3, line 2. 3,000 x 20% = 600 federal, 150 here. 60,000 - 16,350 - 10,200 = 33,450, 33,475 x 3.75% = 1,255.31."""
        care = {"providers": [{"name": "Little Sample Preschool", "address": "88 Example Road, Providence, RI 02903", "household_employee": False, "relative_who_cannot_count": False, "paid": 6200, "kind": "organization", "phone": "555-555-0142",
                               "care_address": "88 Example Road, Providence, RI 02903"}], "people": [{"who": "dependent 1", "expenses": 6200, "cannot_care_for_self": False}], "benefits": {"carried_in": 0, "forfeited": 0, "expenses_incurred": 6200}}
        r = one(status="hoh", care=care)
        self.assertEqual(some(lines(r), "8", "19", "20", "21", "22", "9a", "10a"), {"8": 1255, "19": 1255, "20": 600, "21": 150, "22": 150, "9a": 150, "10a": 1105})

    def test_gifts_and_payments(self):
        """1,651 + 10 + 2... Olympic is 1 for one person. 1,651 + 10 + 1 = 1,662. Paid 1,600 + 100 + 30 + 20 = 1,750."""
        r = one(island={"contributions": {"arts": 10, "olympic": 1}, "credit_from_last_year": 30, "extension_payment": 20, "electoral_fund": True}, estimated_payments={"federal": 0, "rhode_island": 100})
        st = state(r)
        self.assertEqual(some(st["L"], "31", "33", "38", "11", "13a", "14b", "14f", "17"), {"31": 1, "33": 10, "38": 11, "11": 11, "13a": 1662, "14b": 130, "14f": 20, "17": 88})
        self.assertTrue(st["electoral"])
        r["rhode_island"]["contributions"]["olympic"] = 2
        with self.assertRaisesRegex(engine.InputError, "olympic"):
            run(r)

    def test_small_refund_and_underpayment(self):
        self.assertIn("less than $5", notes(one(held=1653)))
        self.assertIn("RI-2210", notes(one(held=1200)))                         # 451 short, and 1,200 is under 80% of 1,651
        self.assertNotIn("RI-2210", notes(one(held=1401)))                      # 250 short is allowed

    def test_stops(self):
        for key, words in (("taxed_by_another_state", "Schedule II"), ("lead_paint_costs", "RI-6238"), ("other_adjustments", "Schedule M"), ("other_credits", "credit")):
            self.assertIn(words, run(one(island={key: True}))[0]["state_stops"]["RI"])


class Modifications(unittest.TestCase):
    def couple(self, spouse="1962-05-05", wages=60000, **changes):
        return born(one(wages, status="mfj", **changes), "1955-04-12", spouse)

    def test_social_security(self):
        """36,000 of benefits, 85% taxed: 30,600. Income is 90,600, under 133,750. Only one was born by March 1, 1959: 24,000 / 36,000 = 0.6667, x 30,600 = 20,401.02. If both were, all of it."""
        both = [ssa(24000), ssa(12000, "spouse")]
        self.assertEqual(state(self.couple(ssa_1099=both))["M"]["1s"], 20401)
        self.assertEqual(state(self.couple("1959-03-01", ssa_1099=both))["M"]["1s"], 30600)
        self.assertEqual(state(self.couple("1959-03-02", ssa_1099=both))["M"]["1s"], 20401)

    def test_income_limit(self):
        """Less than 107,000 or 133,750. Wages plus 20,400 of taxed benefits."""
        for status, limit in (("single", 107000), ("hoh", 107000), ("qss", 133750), ("mfj", 133750)):
            for wages, want in ((limit - 20401, 20400), (limit - 20400, 0)):
                r = born(one(wages, status=status, ssa_1099=[ssa(24000)]), "1955-04-12", "1955-04-12" if status == "mfj" else None)
                self.assertEqual(state(r)["M"]["1s"], want, (status, wages))

    def test_railroad(self):
        """24,000 Social Security and 12,000 from the railroad board. 30,600 x 12 / 36 = 10,200 on line 1d for anyone, and 20,400 on 1s."""
        rows = [ssa(24000), ssa(12000, "spouse", True)]
        self.assertEqual(some(state(self.couple(ssa_1099=rows))["M"], "1d", "1s", "1y"), {"1d": 10200, "1s": 20400, "1y": -30600})
        young = one(ssa_1099=[ssa(12000, railroad=True)], retirement_income=[pension(5000, "railroad")])
        self.assertEqual(some(state(young)["M"], "1d", "1s"), {"1d": 15200, "1s": 0})

    def test_pensions(self):
        """Up to 50,000 for each person who is old enough. An IRA doesn't count. Military pay counts at any age."""
        r = self.couple("1959-03-01", 10000, retirement_income=[pension(60000), pension(8000, owner="spouse"), ira(9000)])
        self.assertEqual(some(state(r)["M"], "1t", "1v"), {"1t": 58000, "1v": 0})
        r = self.couple("1959-03-02", 40000, retirement_income=[pension(6000), pension(8000, owner="spouse"), pension(7000, "military", "spouse")])
        self.assertEqual(some(state(r)["M"], "1t", "1v"), {"1t": 6000, "1v": 7000})
        self.assertEqual(some(state(one(200000, retirement_income=[pension(30000, "military")]))["M"], "1t", "1v"), {"1t": 0, "1v": 30000})
        with self.assertRaisesRegex(engine.InputError, "rhode_island_kind"):
            run(one(retirement_income=[pension(5000, None)]))

    def test_pension_at_exactly_the_limit(self):
        """The booklet says "less than or equal", the law says "less than"."""
        r = born(one(101000, retirement_income=[pension(6000)]), "1955-04-12")
        self.assertEqual(state(r)["M"]["1t"], 0)
        self.assertIn("exactly $107,000", notes(r))

    def test_the_rest(self):
        """1,500 - 400 = 1,100 of other states' interest. 12,000 of donor costs stops at 10,000. 700 saved stops at 500."""
        r = one(island={"college_savings": 700, "partner_insurance": 2400, "organ_donor_costs": {"taxpayer": 12000}}, tax_exempt_interest=[{"payer": "Example Bonds", "amount": 1500, "private_activity": 0, "rhode_island_exempt": 400}])
        self.assertEqual({k: v for k, v in state(r)["M"].items() if v}, {"1g": 500, "1q": 2400, "1r": 10000, "1y": -12900, "2a": 1100, "2m": 1100, "Net 1": -12900, "Net 2": 1100, "Net 3": -11800})


class UseTax(unittest.TestCase):
    def test_known_total(self):
        """800 x 7% = 56, less 10."""
        st = state(one(island={"use_tax": {"purchases": 800, "tax_paid": 10}}))
        self.assertEqual((st["U"], st["L"]["12a"]), ({"1": 800, "2": 56, "3": 10, "4": 46}, 46))
        self.assertEqual(lines(one(island={"use_tax": {"purchases": 800, "tax_paid": 90}}))["12a"], 0)

    def test_table(self):
        """At least 58,500 and less than 66,850 is 40. A 1,500 sofa with 45 paid: 105 - 45 = 60. From 100,300 it's 0.08%: 80.24."""
        st = state(one(island={"use_tax": {"table": True, "big_purchases": [{"item": "Sofa", "price": 1500, "tax_paid": 45}]}}))
        self.assertEqual(some(st["U"], "6", "7a", "7e", "8"), {"6": 40, "7a": 60, "7e": 60, "8": 100})
        for wages, tax in ((8349, 5), (8350, 10), (58499, 35), (58500, 40), (100299, 60), (100300, 80)):
            self.assertEqual(lines(one(wages, island={"use_tax": {"table": True, "big_purchases": []}}))["12a"], tax, wages)


class HealthCoverage(unittest.TestCase):
    def penalty(self, months, r=None, **more):
        r = r or one()
        r["rhode_island"]["health_coverage"] = {"taxpayer": months, **more}
        return state(r)

    def test_four_months(self):
        """Four months from September. 4 x 57.92 = 231.68, or 695 x 4 / 12 = 231.67. (60,000 - 15,750) x 2.5% = 1,106.25 x 0.3333 = 368.71. Plan: 4 x 357 = 1,428. So 369."""
        st = self.penalty(["X"] * 8 + [""] * 4)
        self.assertEqual(st["P"], {"1a": 4, "1b": 232, "1c": 0, "1d": 0, "2": 232, "3": 232, "4": 60000, "5": 15750, "6": 44250, "7": 1106, "8": 1, "9": 12, "10": 4, "11": "0.3333", "12": 369, "13": 369, "14a": 4, "14b": 1428, "14c": 4284, "14d": 1428, "15": 369})
        self.assertEqual((st["L"]["12b"], st["covered"]), (369, False))

    def test_a_family_with_none(self):
        """Two adults and a child: 24 x 57.92 + 12 x 28.96 = 1,737.60, or (2 x 695 + 347.50) for each month = 1,737.50. Income: (60,000 - 31,500) x 2.5% = 712.50. So 1,737.50, which rounds to 1,738."""
        r = one(status="mfj", dependents=[copy.deepcopy(KID)])
        st = self.penalty([""] * 12, r, **{"spouse": [""] * 12, "dependent 1": [""] * 12, "dependents_income": 0})
        self.assertEqual(some(st["P"], "1a", "1c", "3", "12", "14d", "15"), {"1a": 24, "1c": 12, "3": 1738, "12": 713, "14d": 12852, "15": 1738})

    def test_flat_amount_stops_at_2085(self):
        """Four adults with no coverage would be 2,780 for each month, and the most is 2,085. Income is 60,000 - 31,500 = 28,500, 712.50."""
        old = [dict(copy.deepcopy(KID), first=n, birth_date="2006-05-05", full_time_student=True) for n in ("Eva", "Leo")]
        no = [""] * 12
        st = self.penalty(no, one(status="mfj", dependents=old), **{"spouse": no, "dependent 1": no, "dependent 2": no, "dependents_income": 0})
        self.assertEqual(some(st["P"], "1a", "3", "15"), {"1a": 48, "3": 2085, "15": 2085})

    def test_plan_cost_is_the_most(self):
        """(300,000 - 15,750) x 2.5% = 7,106.25, and one person's plan is 4,284."""
        self.assertEqual(self.penalty([""] * 12, one(300000))["P"]["15"], 4284)

    def test_short_gap(self):
        """Less than three months in a row, and only the first gap. One that starts in January needs an answer, because it could have started in 2024."""
        st = self.penalty(["X"] * 5 + ["", ""] + ["X"] * 5)
        self.assertEqual((st["I"]["rows"][0][2][4:8], st["L"]["12b"], st["P"]["15"]), (["X", "B", "B", "X"], 0, 0))
        self.assertEqual(self.penalty(["X", "", "X", "", "", "X", "X", "X", "X", "X", "X", "X"])["P"]["10"], 2)
        st = self.penalty(["", ""] + ["X"] * 10)
        self.assertEqual(st["P"]["10"], 2)
        self.assertEqual(self.penalty(["B", "B"] + ["X"] * 10)["P"]["10"], 0)
        for bad in (["B"] * 3 + ["X"] * 9, ["", "X", "B"] + ["X"] * 9, ["B", ""] + ["X"] * 10):
            with self.assertRaisesRegex(engine.InputError, "B is only"):
                self.penalty(bad)

    def test_low_income(self):
        """Under 10,900 + 5,100 = 16,000 everyone is exempt."""
        st = self.penalty([""] * 12, one(15999))
        self.assertEqual((st["I"]["rows"][0][2], st["P"]["15"]), (["NC"] * 12, 0))
        self.assertGreater(self.penalty([""] * 12, one(16000))["P"]["15"], 0)

    def test_baby(self):
        """Born in October: H1 through October, then two short months are B. The parent's own year is empty: 12 x 57.92 = 695.04 or 695. (60,000 - 23,625) x 2.5% = 909.38 x 0.5 = 454.69."""
        r = one(status="hoh")
        r["dependents"] = [dict(copy.deepcopy(KID), birth_date="2025-10-05")]
        st = self.penalty([""] * 12, r, **{"dependent 1": [""] * 12, "dependents_income": 0})
        self.assertEqual(st["I"]["rows"][1][2], ["H1"] * 10 + ["B", "B"])
        self.assertEqual(some(st["P"], "1a", "1c", "15"), {"1a": 12, "1c": 0, "15": 695})

    def test_child_is_under_18_on_january_1(self):
        for birth, line in (("2007-01-01", "1a"), ("2007-01-02", "1c")):
            r = one(status="hoh")
            r["dependents"] = [dict(copy.deepcopy(KID), birth_date=birth, full_time_student=True)]
            self.assertEqual(self.penalty("all_year", r, **{"dependent 1": [""] * 12, "dependents_income": 0})["P"][line], 12)

    def test_claimed_by_someone_else(self):
        r = one()
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        st = self.penalty([""] * 12, r)
        self.assertEqual((st["L"]["12b"], st["covered"], st["P"]), (0, False, {}))

    def test_bad_answers(self):
        for answer in (None, True, {"taxpayer": ["X"] * 11}, {"taxpayer": ["Q"] * 12}, {}):
            with self.assertRaisesRegex(engine.InputError, "health_coverage"):
                run(one(island={"health_coverage": answer}))


class PropertyTaxRelief(unittest.TestCase):
    def test_renter(self):
        """14,500 for one person is 6%: 870. 6,000 x 20% = 1,200 - 870 = 330. For two people it's 5%: 725, so 475."""
        st = state(retired(RENTER))
        self.assertEqual({k: v for k, v in st["H"].items() if v and k[0].isdigit()}, {"15": 500, "24": 14000, "26": 14500, "28": 14500, "32": 14500, "1b": 14500, "1f": 1, "7": 6000, "8": 1200, "9": 6, "10": 870, "11": 330, "12": 330, "13": 330})
        self.assertEqual(st["refund"], 330)
        self.assertEqual(state(retired({**RENTER, "people": 2}))["H"]["13"], 475)
        self.assertEqual(state(retired({**RENTER, "rent": 9000}))["H"]["13"], 700)         # 1,800 - 870 = 930

    def test_owner(self):
        """1,500 - 870 = 630."""
        self.assertEqual(some(state(retired(OWNER))["H"], "2", "3", "4", "5", "6", "13"), {"2": 1500, "3": 6, "4": 870, "5": 630, "6": 630, "13": 630})

    def test_percentages(self):
        """The table on page 3, both sides of each edge, with one person and with two. Rent of 30,000 is 6,000, so the credit is always 700 and the percentage shows on line 9."""
        for income, alone, more in ((6990, 3, 3), (6991, 4, 4), (10480, 4, 4), (10481, 5, 5), (13970, 5, 5), (13971, 6, 5), (17460, 6, 5), (17461, 6, 6), (40730, 6, 6)):
            for people, want in ((1, alone), (2, more)):
                self.assertEqual(state(retired({**RENTER, "rent": 30000, "people": people}, income, 0))["H"]["9"], want, (income, people))
        self.assertEqual(state(retired(RENTER, 40731, 0))["H"], {})

    def test_everyone_in_the_home_counts(self):
        """14,500 + 3,000 wages + 200 aid + 300 gifts = 18,000 for two people, 6%: 1,080. 1,200 - 1,080 = 120. Money from the bank isn't income."""
        x = {**RENTER, "people": 2, "others_income": {"wages": 3000}, "cash_assistance": 200, "untaxed_income": 300, "bank_withdrawals": 5000}
        self.assertEqual(some(state(retired(x))["H"], "14", "29", "1a", "30", "32", "33", "13"), {"14": 3000, "29": 200, "1a": 200, "30": 300, "32": 18000, "33": 5000, "13": 120})

    def test_losses_are_added_back(self):
        """A 2,000 loss lowers line 26 and comes back on line 31, so it's still 14,500."""
        r = retired(RENTER, sales=[{"broker": "Example Broker", "digital": False, "collectible": False, "term": "long", "proceeds": 1000, "cost": 3000, "on_1099b": True, "basis_reported_to_irs": True, "description": "10 sh Example", "acquired": "2023-01-02", "sold": "2025-02-03"}])
        H = state(r)["H"]
        self.assertEqual(some(H, "19", "26", "31", "32", "13"), {"19": -2000, "26": 12500, "31": 2000, "32": 14500, "13": 330})

    def test_who_is_asked(self):
        with self.assertRaisesRegex(engine.InputError, "property_tax_relief"):
            run(retired())
        self.assertEqual(state(retired(False))["H"], {})
        young = born(retired(), "1961-01-01")                       # 65 by December 31 means born in 1960 or before
        with self.assertRaisesRegex(engine.InputError, "property_tax_relief"):
            run(young)                                              # Social Security can be for a disability
        young["rhode_island"]["property_tax_relief"] = RENTER
        self.assertEqual(state(young)["H"], {})
        self.assertIn("nobody is old enough", notes(young))
        young["rhode_island"]["property_tax_relief"] = {**RENTER, "disability_benefits": True}
        self.assertEqual(state(young)["H"]["13"], 330)
        self.assertEqual(state(one(20000))["H"], {})                # no question for a young worker
        with self.assertRaisesRegex(engine.InputError, "no ssa_1099"):
            run(one(20000, island={"property_tax_relief": {**RENTER, "disability_benefits": True}}))

    def test_who_does_not_qualify(self):
        for key, words in (("home_is_taxed", "subject to property tax"), ("payments_are_current", "overdue"), ("arrives_by_deadline", "April 15, 2026")):
            r = retired({**RENTER, key: False})
            self.assertEqual(state(r)["H"], {}, key)
            self.assertIn(words, notes(r))

    def test_bad_answers(self):
        for change in ({"people": 0}, {"children": 1}, {"landlord": {}}, {"property_tax": 5}, {"others_income": {"rent": 5}}):
            with self.assertRaisesRegex(engine.InputError, "property_tax_relief"):
                run(retired({**RENTER, **change}))


@unittest.skipIf(setup_state.ready(2025, "RI"), "Rhode Island forms not downloaded")
class Paper(unittest.TestCase):
    PRIVATE = {"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654", "dependent_ssns": ["000-11-2222", "000-11-3333"]}

    def pages(self, r):
        x = engine.compute(copy.deepcopy(r))
        self.assertEqual(x["state_stops"], {})
        pdf = packet.build(r, x, prepare.clean_private(self.PRIVATE, x["federal"]["deps"]), lambda key: setup_state.folder(2025, key), date(2026, 3, 1))
        pages = [p.extract_text() for p in PdfReader(BytesIO(pdf)).pages]
        return pages[next(i for i, t in enumerate(pages) if "How to file your Rhode Island return" in t):]

    def test_example(self):
        how, *forms = self.pages(EXAMPLE)
        self.assertEqual(len(forms), 8)                             # three pages, W, E, two of M, and U
        self.assertIn("02908-5806", how)
        self.assertIn("Check the box beside line 9b", " ".join(how.split()))
        self.assertIn("320", forms[3])
        self.assertIn("02012015", forms[4])

    def test_every_form(self):
        r = retired(RENTER, benefits=14000)
        r["rhode_island"]["use_tax"] = {"purchases": 90000, "tax_paid": 0}
        r["rhode_island"]["health_coverage"] = {"taxpayer": ["X"] * 6 + [""] * 6}
        how, *forms = self.pages(r)
        text = " ".join(how.split())
        self.assertIn("02908-5807", text)
        self.assertIn("The state has to receive Form RI-1040H by April 15, 2026", text)
        self.assertIn("Line 1a: 0", text)
        self.assertEqual([sum(code in t for t in forms) for code in ("25100299990101", "25100299990102", "25106299990101")], [1, 1, 1])     # the page codes under the bars: two pages of RI-1040H, without its instructions, and IND-HEALTH
        self.assertIn("RI-1040V", forms[-1])


if __name__ == "__main__":
    unittest.main()
