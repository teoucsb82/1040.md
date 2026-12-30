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


def investor(**changes):
    """Made-up single Californian with a mortgage, stock sales and wages over $200,000."""
    r = example("single")
    r["address"] = dict(example()["address"])
    r["california"] = dict(example()["california"], qualifies_for_renters_credit=False)
    r["states"] = [{"state": "CA", "residency": "full_year"}]
    r["w2s"][0].update(box1=230000, box2=42000, box3=176100, box4=10918.20, box5=240000, box6=3840,
                       state=[{"state": "CA", "wages": 230000, "tax": 17000, "disability_insurance": 2800}])
    r["interest"] = [{"payer": "Bank", "amount": 1000}]
    r["dividends"] = [{"payer": "Broker", "ordinary": 2000, "qualified": 1500}]
    r["itemized_deductions"] = {"mortgage_interest": 20000, "points_not_on_1098": 500, "mortgage_within_limits": True,
                                "real_estate_tax": 10000, "personal_property_tax": 200, "charity_cash": 1000}
    r["sales"] = [sale(term="long", proceeds=30000, cost=20000), sale(proceeds=5000, cost=6000, wash_sale_loss=400, see_statement=True)]
    r.update(changes)
    return r


def sale(**changes):
    return dict({"broker": "Example Brokerage", "term": "short", "proceeds": 1000, "cost": 900, "on_1099b": True,
                 "basis_reported_to_irs": True}, **changes)


class ItemizingAndSales(unittest.TestCase):
    def fails(self, r, text, error=e.InputError):
        with self.assertRaises(error) as c:
            e.compute(r)
        self.assertIn(text, str(c.exception))

    def test_everything_together(self):
        # Worked by hand from the forms.
        x = e.compute(investor())
        fd, F = x["federal"], x["federal"]["f1040"]
        self.assertEqual((fd["sd"]["7"], fd["sd"]["15"], F["7a"], F["11a"]), (-600, 10000, 9400, 242400))
        self.assertEqual((fd["sa"]["5a"], fd["sa"]["5e"], F["12e"], F["15"]), (19800, 30000, 51500, 190900))
        # 180,000 of ordinary income at 24% less 7,153, plus 15% of 10,900
        self.assertEqual(F["16"], 36047 + 1635)
        self.assertEqual((fd["s8959"]["18"], fd["s8959"]["24"]), (360, 360))
        # State tax share: 19,800 x 12,400 / 242,400 = 1,013. Then 3.8% of 11,387.
        self.assertEqual((fd["s8960"]["8"], fd["s8960"]["11"], fd["s8960"]["17"]), (12400, 1013, 433))
        self.assertEqual((F["23"], F["24"], F["25d"], F["34"]), (793, 38475, 42360, 3885))
        L = x["california"]["f540"]
        self.assertEqual((L["18"], L["19"], L["31"]), (31700, 210700, 16034))
        self.assertTrue(x["california"]["attach_federal"])

    def test_salt_cap_is_federal_only(self):
        r = investor()
        r["itemized_deductions"]["real_estate_tax"] = 30000
        x = e.compute(r)
        self.assertEqual((x["federal"]["sa"]["5d"], x["federal"]["sa"]["5e"]), (50000, 40000))
        self.assertEqual(x["california"]["sca"]["p2_5e_C"], 10000)
        self.assertEqual(x["california"]["f540"]["18"], 51700)

    def test_sales_tax_when_it_is_larger(self):
        r = investor()
        r["itemized_deductions"]["sales_tax"] = 21000
        fd = e.compute(r)["federal"]
        self.assertEqual((fd["sa"]["5a"], fd["sa"]["5a_sales"]), (21000, True))
        self.assertNotIn("9b", fd["s8960"])                              # sales tax never reduces investment income

    def test_medical_floor(self):
        r = example("single", itemized_deductions={"medical_expenses": 25000})
        sa = e.compute(r)["federal"]["sa"]
        self.assertEqual((sa["3"], sa["4"]), (4350, 20650))

    def test_standard_deduction_wins_when_larger(self):
        x = e.compute(example("single", itemized_deductions={"charity_cash": 1000}))["federal"]
        self.assertEqual((x["itemized"], x["f1040"]["12e"]), (False, 15750))

    def test_itemizing_only_in_california(self):
        r = example()
        r["itemized_deductions"] = {"real_estate_tax": 4000, "mortgage_interest": 9000, "mortgage_within_limits": True}
        x = e.compute(r)
        self.assertFalse(x["federal"]["itemized"])
        self.assertTrue(x["california"]["itemized"])
        self.assertTrue(x["california"]["sca"]["itemized_only_here"])
        self.assertEqual(x["california"]["f540"]["18"], 13000)

    def test_california_limit_on_itemizing(self):
        sa = e.schedule_a({"itemized_deductions": {"mortgage_interest": 30000, "mortgage_within_limits": True}}, 302203, [], [], FED)
        L = e.california_itemized(sa, 302203, "single", 5706, CA)
        self.assertEqual(L["29"], 30000 - 3000)                          # 6% of 50,000
        L = e.california_itemized(sa, 1000000, "single", 5706, CA)
        self.assertEqual(L["29"], 30000 - 24000)                         # never more than 80%

    def test_itemizing_stops(self):
        for change, text in (({"charity_noncash": 501}, "8283"), ({"charity_cash": 50000}, "526"), ({"mortgage_within_limits": False}, "936")):
            r = investor()
            r["itemized_deductions"].update(change)
            self.fails(r, text, e.Unsupported)
        r = investor()
        del r["itemized_deductions"]["mortgage_within_limits"]
        self.fails(r, "mortgage_within_limits")
        r = investor()
        r["itemized_deductions"]["morgage"] = 5
        self.fails(r, "morgage")

    def test_simple_sales_skip_form_8949(self):
        fd = e.compute(example("single", sales=[sale(), sale(term="long", proceeds=50, cost=80)]))["federal"]
        self.assertEqual((fd["sales"], fd["sd"]["1a_h"], fd["sd"]["8a_h"], fd["f1040"]["7a"]), ([], 100, -30, 70))
        self.assertEqual(fd["f1040"]["16"], e.federal_tax(fd["f1040"]["15"], "single", FED))      # no long-term gain rate

    def test_form_8949_rows(self):
        dates = {"description": "10 sh XYZ", "acquired": "2025-01-10", "sold": "2025-03-01"}

        def row(**changes):
            _, r, _, _ = e.sale_row(sale(**dict(dates, **changes)), 1, 2025)
            return tuple(r[k] for k in ("box", "f", "d", "e", "g", "h"))
        self.assertEqual(row(proceeds=500, cost=700, wash_sale_loss=150), ("A", "W", 500, 700, 150, -50))
        # The broker reported the wrong cost: keep it in column e and fix it in column g.
        self.assertEqual(row(proceeds=500, cost=100, correct_cost=450), ("A", "B", 500, 100, -350, 50))
        # The IRS never got the cost: enter the right one in column e.
        self.assertEqual(row(proceeds=500, cost=0, correct_cost=450, basis_reported_to_irs=False), ("B", "B", 500, 450, 0, 50))
        self.assertEqual(row(basis_reported_to_irs=False, on_1099b=False), ("C", "", 1000, 900, 0, 100))
        self.assertEqual(row(basis_reported_to_irs=False, term="long", acquired="INHERITED")[0], "E")

    def test_one_year_boundary(self):
        def term(acquired, sold, name):
            e.sale_row(sale(term=name, basis_reported_to_irs=False, description="X", acquired=acquired, sold=sold), 1, 2025)
        term("2024-03-01", "2025-03-01", "short")
        term("2024-03-01", "2025-03-02", "long")
        term("2023-12-30", "2025-01-02", "long")
        for bad in (("2024-03-01", "2025-03-01", "long"), ("2024-03-01", "2025-03-02", "short"), ("2025-05-01", "2025-04-01", "short"),
                    ("2023-01-01", "2024-06-01", "long")):
            with self.assertRaises(e.InputError):
                term(*bad)

    def test_capital_loss_limit_and_carryover(self):
        r = example("single", sales=[sale(proceeds=1000, cost=6000), sale(term="long", proceeds=1000, cost=3000)])
        x = e.compute(r)
        self.assertEqual((x["federal"]["f1040"]["7a"], x["federal"]["carryover"]), (-3000, (2000, 2000)))
        self.assertIn("$2,000 short-term and $2,000 long-term", " ".join(x["notes"]))
        r = example("single", sales=[sale(proceeds=1000, cost=8000), sale(term="long", proceeds=3000, cost=1000)])
        self.assertEqual(e.compute(r)["federal"]["carryover"], (2000, 0))
        # Taxable income below zero: part of the 3,000 wasn't used, so more carries over.
        self.assertEqual(e.loss_carryover({"16": -5000, "21": 3000, "7": -5000, "15": 0}, -2000), (4000, 0))
        self.assertEqual(e.loss_carryover({"16": -5000, "21": 3000, "7": -5000, "15": 0}, -9000), (5000, 0))

    def test_carryover_from_last_year(self):
        r = investor(capital_loss_carryover={"short": 1000, "long": 500})
        self.fails(r, "same_capital_loss_carryover")
        r["california"]["same_capital_loss_carryover"] = True
        sd = e.compute(r)["federal"]["sd"]
        self.assertEqual((sd["7"], sd["15"], sd["16"]), (-1600, 9500, 7900))
        r["california"]["same_capital_loss_carryover"] = False
        self.assertIn("Schedule D (540)", e.compute(r)["state_stops"]["CA"])

    def test_questions_must_be_answered(self):
        for key in ("sales", "capital_loss_carryover", "itemized_deductions"):
            r = example("single")
            del r[key]
            self.fails(r, key)
        self.fails(example("single", sales=[sale(wash_sale_loss=5)]), "see_statement")

    def test_joint_medicare_withholding_comes_back(self):
        # One spouse over 200,000, together under 250,000: withheld, but not owed.
        r = example(extra_deductions={})
        r["w2s"][0].update(box1=210000, box3=176100, box4=10918.20, box5=210000, box6=3135)
        r["w2s"][1].update(box1=20000, box3=20000, box4=1240, box5=20000, box6=290, box7=0)
        for w in r["w2s"]:
            w["state"][0]["wages"] = w["box1"]
        fd = e.compute(r)["federal"]
        self.assertEqual((fd["s8959"]["18"], fd["f1040"]["25c"], fd["s2"]), (0, 90, None))

    def test_amt_stops(self):
        F = {"11b": 400000, "12e": 260000, "14": 260000, "15": 140000, "16": 26447}
        with self.assertRaises(e.Unsupported):
            e.check_amt(F, None, {"7": 200000}, 0, "single", FED)
        e.check_amt(F, None, {"7": 10000}, 0, "single", FED)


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
        r["states"] = [{"state": "CA", "residency": "full_year"}]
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
        del r["screening"]["other_adjustments"]
        self.stops(r, "other_adjustments", e.InputError)
        r = example()
        del r["taxpayer"]["blind"]
        self.stops(r, "blind", e.InputError)

    def test_two_jobs_over_the_social_security_limit(self):
        r = example("single")
        w = dict(r["w2s"][0], box1=95000, box2=9000, box3=95000, box4=5890, box5=95000, box6=1377.5)
        r["w2s"] = [w, dict(w, employer="Second Job")]
        self.stops(r, "Social Security tax was withheld")

    def test_states_are_asked_not_assumed(self):
        r = example()
        del r["states"]
        with self.assertRaisesRegex(e.InputError, "states is missing"):
            e.compute(r)
        r = example()
        r["states"] = []
        x = e.compute(r)
        self.assertIsNone(x["california"])
        self.assertEqual(x["state_stops"], {})
        self.assertTrue(any("shows CA wages" in n for n in x["notes"]))

    def test_split_year_and_other_states_keep_federal(self):
        r = example()
        want = e.compute(example())["federal"]["f1040"]["24"]
        r["states"] = [{"state": "CA", "residency": "part_year"}, {"state": "NY", "residency": "part_year"}]
        x = e.compute(r)
        self.assertIsNone(x["california"])
        self.assertIn("540NR", x["state_stops"]["CA"])
        self.assertIn("only prepares California", x["state_stops"]["NY"])
        self.assertEqual(x["federal"]["f1040"]["24"], want)

    def test_california_and_a_second_state(self):
        r = example()
        r["states"].append({"state": "OR", "residency": "nonresident"})
        x = e.compute(r)
        self.assertIsNotNone(x["california"])
        self.assertEqual(list(x["state_stops"]), ["OR"])

    def test_impossible_state_answers(self):
        full = {"state": "CA", "residency": "full_year"}
        for bad in ([full, {"state": "NY", "residency": "full_year"}], [full, {"state": "NY", "residency": "part_year"}],
                    [full, full], [{"state": "XX", "residency": "full_year"}], [{"state": "CA"}], ["CA"]):
            r = example()
            r["states"] = bad
            with self.assertRaises(e.InputError):
                e.compute(r)

    def test_california_problem_keeps_federal(self):
        r = example()
        r["california"]["full_year_health_coverage"] = False
        x = e.compute(r)
        self.assertIsNone(x["california"])
        self.assertIn("3853", x["state_stops"]["CA"])
        self.assertEqual(x["federal"]["f1040"]["34"], 2672)

    def test_california_low_income(self):
        r = example("single")
        r["address"]["state"] = "CA"
        r["w2s"][0].update(box1=30000, box2=1500, box3=30000, box4=1860, box5=30000, box6=435, state=[{"state": "CA", "wages": 30000, "tax": 300}])
        r["california"] = dict(example()["california"])
        r["states"] = [{"state": "CA", "residency": "full_year"}]
        x = e.compute(r)
        self.assertIn("3514", x["state_stops"]["CA"])
        self.assertIsNotNone(x["federal"])

    def test_other_year(self):
        self.stops(example(tax_year=2024), "2024 is not supported")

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
