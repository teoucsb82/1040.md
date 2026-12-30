"""Run with: python3 -m unittest discover tests"""
import copy
import csv
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/do-my-taxes/scripts"))
import engine as e  # noqa: E402

FED, CA = e.load(2025, "federal"), e.load(2025, "california")


def example(name="family", **changes):
    r = json.loads((ROOT / "examples" / f"{name}.json").read_text())
    r.update(changes)
    return r


def rows(name):
    with open(ROOT / "tests/tables" / f"{name}.csv") as f:
        return [list(map(int, r)) for r in list(csv.reader(f))[1:]]


class OfficialTables(unittest.TestCase):
    def test_every_federal_row(self):
        table = rows("federal_2025")
        self.assertGreater(len(table), 2000)
        for low, high, single, mfj, hoh in table:
            for income in (low, (low + high) // 2, high - 1):
                self.assertEqual([e.federal_tax(income, s, FED) for s in ("single", "mfj", "hoh")], [single, mfj, hoh], income)

    def test_every_california_row(self):
        table = rows("california_2025")
        self.assertEqual(len(table), 1000)
        for low, high, single, mfj, hoh in table:
            for income in (low, (low + high) // 2, high):
                self.assertEqual([e.california_tax(income, s, CA) for s in ("single", "mfj", "hoh")], [single, mfj, hoh], income)

    def test_federal_worksheet_over_100000(self):
        # 2025 Tax Computation Worksheet: income x rate - subtraction amount
        for status, income, rate, less in (("single", 103000, .22, 5086), ("single", 150000, .24, 7153), ("single", 300000, .35, 30452.75),
                                           ("mfj", 150000, .22, 10172), ("mfj", 300000, .24, 14306), ("mfj", 450000, .32, 45874),
                                           ("hoh", 150000, .24, 8892), ("hoh", 220000, .32, 24676), ("hoh", 300000, .35, 32191)):
            self.assertEqual(e.federal_tax(income, status, FED), e.dollars(e.D(str(income * rate - less))), (status, income))

    def test_california_printed_example(self):
        self.assertEqual(e.california_tax(125000, "mfj", CA), 4768)      # worked example in the 540 booklet


    def test_every_earned_income_credit_row(self):
        table = rows("eic_2025")
        self.assertEqual(len(table), 1374 + 8)
        for (_, b, *_), (a, *_) in zip(table, table[1:]):
            self.assertEqual(a, b)
        for low, high, *credits in table:
            for income in (low, (low + high) // 2, high - 1):
                got = [e.eic_table(income, n, s, FED) for s in ("single", "mfj") for n in range(4)]
                self.assertEqual(got, credits, income)
                self.assertEqual([e.eic_table(income, n, "hoh", FED) for n in range(4)], credits[:4])


class EarnedIncomeCredit(unittest.TestCase):
    def parent(self, wages, kids=1, **changes):
        """Unmarried parent with one W-2. Change the wages without touching anything else."""
        r = example("single", **changes)
        r["w2s"][0].update(box1=wages, box2=300, box3=wages, box4=round(wages * .062, 2), box5=wages, box6=round(wages * .0145, 2))
        r["dependents"] = [dict(example()["dependents"][0], months_lived_with_you=12) for _ in range(kids)]
        if kids:
            r["filing_status"] = "hoh"
        return r

    def credit(self, r):
        return e.compute(r)["federal"]["f1040"]["27a"]

    def fails(self, r, text):
        with self.assertRaises(e.InputError) as c:
            e.compute(r)
        self.assertIn(text, str(c.exception))

    def test_counts_as_a_payment(self):
        F = e.compute(self.parent(25000))["federal"]["f1040"]
        self.assertEqual(F["27a"], 4060)                                 # printed table, $25,000 row, one child
        self.assertEqual(F["32"], F["27a"] + F["28"])
        self.assertEqual(F["34"], F["25d"] + F["32"] - F["24"])

    def test_worksheet_against_the_printed_table(self):
        table = rows("eic_2025")

        def look_up(x, column):
            return next((r[2 + column] for r in table if r[0] <= x < r[1]), 0)
        for kids in range(4):
            for wages in range(3000, 62000, 2957):
                for interest in (0, 40, 4000, 11950):
                    r = self.parent(wages, kids)
                    r["interest"] = [{"payer": "Bank", "amount": interest}] if interest else []
                    want = look_up(wages, kids)
                    if interest and wages + interest >= (23350 if kids else 10620):
                        want = min(want, look_up(wages + interest, kids))
                    self.assertEqual(self.credit(r), want, (kids, wages, interest))

    def test_investment_income_limit(self):
        r = self.parent(20000, interest=[{"payer": "Bank", "amount": 11951}])
        self.assertEqual(self.credit(r), 0)

    def test_age_without_children(self):
        for born, ok in (("1960-12-31", False), ("1961-01-01", True), ("2001-01-01", True), ("2001-01-02", False)):
            r = self.parent(9000, 0)
            r["taxpayer"]["birth_date"] = born
            self.assertEqual(self.credit(r) > 0, ok, born)

    def test_who_cannot_claim(self):
        r = self.parent(9000, 0)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(self.credit(r), 0)
        r = self.parent(9000, 0, main_home_in_us_over_half_year=False)
        F = e.compute(r)["federal"]
        self.assertEqual((F["f1040"]["27a"], F["eic"]["27c"]), (0, True))
        r = self.parent(20000)
        r["eitc"]["qualifying_child_of_another"] = True
        F = e.compute(r)["federal"]
        self.assertEqual((F["f1040"]["27a"], F["eic"]["27c"]), (0, True))

    def test_child_rules(self):
        def with_child(**changes):
            r = self.parent(20000)
            r["dependents"][0].update(changes)
            return self.credit(r)
        full = 4328
        self.assertEqual(with_child(birth_date="2007-01-01"), full)
        self.assertEqual(with_child(birth_date="2006-12-31"), 0)
        self.assertEqual(with_child(birth_date="2002-01-01", full_time_student=True), full)
        self.assertEqual(with_child(birth_date="2001-12-31", full_time_student=True), 0)
        self.assertEqual(with_child(birth_date="1990-01-01", disabled=True), full)
        self.assertEqual(with_child(lived_with_you_over_half_year=False), 0)
        self.assertEqual(with_child(in_us=False), 0)
        self.assertEqual(with_child(qualifying_child=False), 0)

    def test_child_must_be_younger(self):
        r = self.parent(20000)
        r["taxpayer"]["birth_date"] = "2005-01-01"
        r["dependents"][0].update(birth_date="2003-01-01", full_time_student=True, relationship="Brother")
        self.assertEqual(self.credit(r), 0)
        r["dependents"][0]["disabled"] = True
        self.assertEqual(self.credit(r), 4328)

    def test_child_who_is_not_a_dependent(self):
        r = self.parent(20000, 0, filing_status="hoh", qualifying_person_name="Kim Example")
        self.fails(r, "other_children")
        r["eitc"]["other_children"] = [{"first": "Kim", "last": "Example", "relationship": "Daughter", "birth_date": "2016-03-03",
                                        "lived_with_you_over_half_year": True, "in_us": True, "full_time_student": False,
                                        "disabled": False, "months_lived_with_you": 9}]
        F = e.compute(r)["federal"]
        self.assertEqual((F["f1040"]["27a"], F["s8812"]), (4328, None))

    def test_questions_must_be_answered(self):
        r = self.parent(20000)
        del r["dependents"][0]["months_lived_with_you"]
        self.fails(r, "months_lived_with_you")
        r = self.parent(20000)
        del r["eitc"]
        self.fails(r, "eitc")
        r = self.parent(20000)
        r["dependents"][0].update(birth_date="2025-11-01", months_lived_with_you=2)
        self.fails(r, "7 to 12")

    def test_income_is_high_enough_to_skip_it(self):
        r = self.parent(61555, 3)
        del r["eitc"]
        self.assertEqual(self.credit(r), 0)

    def test_reduces_the_refundable_child_credit_method(self):
        # Three children: Schedule 8812 Part II-B compares payroll tax minus the earned income credit.
        s = e.compute(self.parent(20000, 3))["federal"]["s8812"]
        self.assertEqual((s["23"], s["24"], s["25"]), (1530, 8046, 0))
        self.assertEqual(s["27"], 2625)


class Returns(unittest.TestCase):
    def test_family(self):
        r = e.compute(example())
        F, L = r["federal"]["f1040"], r["california"]["f540"]
        self.assertEqual((F["11a"], F["15"], F["16"], F["19"], F["24"], F["34"]), (121962, 74991, 8448, 2700, 5748, 2672))
        self.assertEqual((L["17"], L["19"], L["31"], L["64"], L["115"]), (121022, 109610, 3646, 2390, 711))
        self.assertTrue(r["california"]["attach_federal"])

    def test_single(self):
        F = e.compute(example("single"))["federal"]["f1040"]
        self.assertEqual((F["15"], F["16"], F["34"]), (42250, 4835, 365))

    def test_senior_and_blind(self):
        r = example("single")
        r["taxpayer"].update(birth_date="1961-01-01", blind=True)
        x = e.compute(r)["federal"]
        self.assertEqual(x["f1040"]["12e"], 19750)
        self.assertEqual(x["s1a"]["37"], 6000)
        r["taxpayer"].update(birth_date="1961-01-02")
        self.assertEqual(e.compute(r)["federal"]["f1040"]["12e"], 17750)

    def test_dependent_filer(self):
        r = example("single")
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        r["w2s"][0].update(box1=5000, box2=100, box3=5000, box4=310, box5=5000, box6=72.5)
        self.assertEqual(e.compute(r)["federal"]["f1040"]["12e"], 5450)
        r["w2s"][0].update(box1=500, box2=0, box3=500, box4=31, box5=500, box6=7.25)
        self.assertEqual(e.compute(r)["federal"]["f1040"]["12e"], 1350)

    def test_phaseouts_round_the_right_way(self):
        fd = e.compute(example())["federal"]
        x = {"extra_deductions": {"qualified_tips": [{"employer": "Sample Diner", "amount": 5000}],
                                  "car_loans": [{"vin": "1" * 17, "interest": 5000}]}}
        L = e.schedule_1a(x, 301500, "mfj", fd["people"], fd["w2s"], FED)
        self.assertEqual((L["11"], L["13"]), (1, 4900))                  # tips: 1.5 rounds down
        L = e.schedule_1a(x, 201500, "mfj", fd["people"], fd["w2s"], FED)
        self.assertEqual((L["28"], L["30"]), (2, 4600))                  # car loan: 1.5 rounds up

    def test_refundable_child_credit_three_children(self):
        from datetime import date
        kids = [{"qualifying_child": True, "_born": date(2015, 1, 1)} for _ in range(3)]
        L = e.schedule_8812(4250, "single", kids, 0, 4250, [{"box4": 263.5, "box6": 61.63}], FED)
        self.assertEqual((L["20"], L["25"], L["27"]), (263, 325, 325))

    def test_child_turning_17(self):
        r = example()
        r["dependents"][0]["birth_date"] = "2008-12-31"
        self.assertEqual(e.compute(r)["federal"]["s8812"]["4"], 0)
        r["dependents"][0]["birth_date"] = "2009-01-01"
        self.assertEqual(e.compute(r)["federal"]["s8812"]["4"], 1)

    def test_renters_credit(self):
        r = example("single")
        r["address"]["state"] = "CA"
        r["w2s"][0].update(box1=50000, box3=50000, box4=3100, box5=50000, box6=725, state=[{"state": "CA", "wages": 50000, "tax": 1500}])
        r["california"] = dict(example()["california"])
        L = e.compute(r)["california"]["f540"]
        self.assertEqual(L["46"], 60)
        self.assertEqual(L["64"], L["33"] - 60)


class Stops(unittest.TestCase):
    def stops(self, r, text, error=e.Unsupported):
        with self.assertRaises(error) as c:
            e.compute(r)
        self.assertIn(text, str(c.exception))

    def test_every_screening_yes_stops(self):
        for key in e.SCREENING:
            r = example()
            r["screening"][key] = True
            self.stops(r, e.SCREENING[key])

    def test_unanswered_question(self):
        r = example()
        del r["screening"]["hsa"]
        self.stops(r, "hsa", e.InputError)
        r = example()
        del r["taxpayer"]["blind"]
        self.stops(r, "blind", e.InputError)

    def test_high_income(self):
        r = example("single")
        r["w2s"][0].update(box1=250000, box2=50000, box3=176100, box4=10918.20, box5=250000, box6=4075)
        self.stops(r, "8959")

    def test_two_jobs_over_the_social_security_limit(self):
        r = example("single")
        w = dict(r["w2s"][0], box1=95000, box2=9000, box3=95000, box4=5890, box5=95000, box6=1377.5)
        r["w2s"] = [w, dict(w, employer="Second Job")]
        self.stops(r, "Social Security tax was withheld")

    def test_itemizing_is_better(self):
        r = example("single", possible_itemized_deductions={"mortgage_interest": 20000})
        self.stops(r, "Itemizing")
        r["accept_standard_deduction"] = True
        self.assertIn("anyway", " ".join(e.compute(r)["notes"]))

    def test_california_problem_keeps_federal(self):
        r = example()
        r["california"]["full_year_health_coverage"] = False
        x = e.compute(r)
        self.assertIsNone(x["california"])
        self.assertIn("3853", x["california_stop"])
        self.assertEqual(x["federal"]["f1040"]["34"], 2672)

    def test_california_low_income(self):
        r = example("single")
        r["address"]["state"] = "CA"
        r["w2s"][0].update(box1=30000, box2=1500, box3=30000, box4=1860, box5=30000, box6=435, state=[{"state": "CA", "wages": 30000, "tax": 300}])
        r["california"] = dict(example()["california"])
        x = e.compute(r)
        self.assertIn("3514", x["california_stop"])
        self.assertIsNotNone(x["federal"])

    def test_other_year(self):
        self.stops(example(tax_year=2026), "2026 is not supported")

    def test_separate_returns(self):
        self.stops(example(filing_status="mfs"), "separately")

    def test_input_not_changed_by_bad_numbers(self):
        for bad in ("abc", -5, True, "NaN"):
            r = copy.deepcopy(example("single"))
            r["w2s"][0]["box1"] = bad
            with self.assertRaises(e.InputError):
                e.compute(r)


if __name__ == "__main__":
    unittest.main()
