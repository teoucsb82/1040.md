"""Schedule 3: college, child care, retirement saving, Marketplace insurance and extra Social Security tax. Everyone here is made up."""
import copy
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/do-my-taxes/scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import credits  # noqa: E402
import engine as e  # noqa: E402
from test_2026 import return_2026  # noqa: E402
from test_engine import example  # noqa: E402
from test_packet import build  # noqa: E402

FED, FED26 = e.load(2025, "federal"), e.load(2026, "federal")
SCHOOL = {"name": "Example City College", "address": "1 College Way, Austin, TX 73301", "ein": "00-1234567",
          "form_1098t_this_year": True, "form_1098t_last_year_box_7": False}
SAVER = {"full_time_student": False, "distributions": 0}
POLICY_ANSWERS = {"shared_with_another_family": False, "other_coverage_offered": False, "changes_not_reported": False,
                  "someone_not_lawfully_present": False, "married_this_year": False}


def fed(r):
    return e.compute(r)["federal"]


def single(wages=58000, **changes):
    r = example("single", **changes)
    r["w2s"][0].update(box1=wages, box3=wages, box4=round(wages * 0.062, 2), box5=wages, box6=round(wages * 0.0145, 2), box12={})
    return r


def student(who="taxpayer", paid=5000, **changes):
    return {"student": who, "paid": paid, "other_books": 0, "tax_free_help": 0, "half_time_in_degree_program": True, "finished_four_years_before": False,
            "earlier_american_opportunity_years": 0, "drug_felony": False, "schools": [dict(SCHOOL)], **changes}


def insured(months, **changes):
    return {"policies": [{"months": months}], **POLICY_ANSWERS, **changes}


class Education(unittest.TestCase):
    def test_american_opportunity(self):
        q = fed(single(education=[student(paid=2900, other_books=640, tax_free_help=500)]))["s8863"]
        self.assertEqual((q["1"], q["7"], q["8"], q["9"], q["19"]), (2260, 2260, 904, 1356, 1356))      # 2,000 + 25% of 1,040, 40% refundable
        self.assertEqual(fed(single(education=[student(paid=9000)]))["s8863"]["1"], 2500)               # the most for one student

    def test_lifetime_learning_after_four_years(self):
        q = fed(single(education=[student(finished_four_years_before=True, other_books=400)]))["s8863"]
        self.assertEqual((q["8"], q["10"], q["12"], q["19"]), (0, 5000, 1000, 1000))                    # books bought elsewhere don't count here
        for change in ({"earlier_american_opportunity_years": 4}, {"half_time_in_degree_program": False}, {"drug_felony": True}):
            self.assertEqual(fed(single(education=[student(**change)]))["s8863"]["19"], 1000, change)

    def test_lifetime_limit_is_per_return(self):
        r = example("parents")
        r["education"] = [student("taxpayer", 8000, finished_four_years_before=True), student("spouse", 8000, finished_four_years_before=True)]
        self.assertEqual(fed(r)["s8863"]["12"], 2000)                                                   # 20% of 10,000, not of 16,000

    def test_two_students(self):
        r = example("parents")
        r["education"].append(student("taxpayer", 3000, finished_four_years_before=True))
        q = fed(r)["s8863"]
        self.assertEqual((q["1"], q["12"], q["18"]), (2260, 600, 600))

    def test_income_limit(self):
        self.assertEqual(fed(single(85000, education=[student(paid=4000)]))["s8863"]["7"], 1250)        # halfway from 80,000 to 90,000
        x = fed(single(90000, education=[student()]))
        self.assertIsNone(x["s8863"])
        self.assertEqual(x["f1040"]["29"], 0)

    def test_under_24(self):
        r = single(education=[student(paid=4000)])
        r["taxpayer"]["birth_date"] = "2004-05-01"
        with self.assertRaisesRegex(e.InputError, "under_24"):
            fed(r)
        r["under_24"] = {"full_time_student": True, "earned_half_of_support": False, "parent_alive": True}
        q = fed(copy.deepcopy(r))["s8863"]
        self.assertEqual((q["7_box"], q["8"], q["9"]), (True, 0, 2500))
        r["under_24"]["earned_half_of_support"] = True
        self.assertEqual(fed(r)["s8863"]["8"], 1000)

    def test_stops_and_fixes(self):
        for change, error in (({"tax_free_help": 6000}, e.Unsupported), ({"schools": [SCHOOL] * 3}, e.Unsupported), ({"schools": []}, e.InputError),
                              ({"schools": [dict(SCHOOL, ein="")]}, e.InputError), ({"earlier_american_opportunity_years": None}, e.InputError),
                              ({"student": "dependent 1"}, e.InputError)):
            with self.assertRaises(error, msg=change):
                fed(single(education=[student(**change)]))


class ChildCare(unittest.TestCase):
    def care(self, people=1, cost=9000, **changes):
        r = example("parents", education=[], marketplace={})
        r["w2s"][0].update(box1=80000, box3=80000, box4=4960, box5=80000, box6=1160, box10=0, box12={})      # too much for the earned income credit
        r["dependents"][1]["birth_date"] = "2017-06-15"
        r["dependents"][1]["full_time_student"] = False
        r["care"].pop("benefits")
        r["care"]["providers"][0]["paid"] = cost
        r["care"]["people"] = [{"who": f"dependent {i + 1}", "expenses": cost // people, "cannot_care_for_self": False} for i in range(people)]
        r["care"].update(changes)
        return r

    def test_percent_by_income(self):
        rates = FED["care"]["rates"]
        for agi, percent in ((0, 35), (15000, 35), (15001, 34), (17000, 34), (43000, 21), (43001, 20), (500000, 20)):     # printed on Form 2441
            self.assertEqual(credits.care_rate(agi, "mfj", rates), percent, agi)
        rates = FED26["care"]["rates"]                                                                                    # 26 USC 21(a)(2)
        for agi, status, percent in ((15000, "hoh", 50), (15001, "hoh", 49), (45000, "hoh", 35), (75000, "hoh", 35), (75001, "hoh", 34), (105000, "hoh", 20),
                                     (75001, "mfj", 35), (150000, "mfj", 35), (150001, "mfj", 34), (154001, "mfj", 33), (210000, "mfj", 20)):
            self.assertEqual(credits.care_rate(agi, status, rates), percent, (agi, status))

    def test_limits(self):
        self.assertEqual(fed(self.care(1))["s3"]["2"], 600)         # 20% of 3,000
        self.assertEqual(fed(self.care(2))["s3"]["2"], 1200)        # 20% of 6,000

    def test_the_lower_earner_sets_the_limit(self):
        r = self.care(2)
        r["w2s"][1].update(box1=2000, box3=2000, box4=124, box5=2000, box6=29)
        self.assertEqual(fed(r)["care"]["lines"]["6"], 2000)

    def test_student_spouse(self):
        r = self.care(2)
        r["w2s"].pop()
        self.assertEqual(fed(copy.deepcopy(r))["f1040"]["20"], 0)
        r["care"]["student_or_disabled"] = {"spouse": [0] * 9}
        x = fed(r)["care"]
        self.assertEqual((x["lines"]["5"], x["lines"]["6"], x["deemed"]), (4500, 4500, True))      # 500 a month with two children

    def test_single_parent_cannot_use_the_student_rule(self):
        r = single()
        r["filing_status"] = "hoh"
        r["dependents"] = [copy.deepcopy(example("parents")["dependents"][0])]
        r["dependents"][0]["months_lived_with_you"] = 12
        r["care"] = self.care(1)["care"]
        r["care"]["student_or_disabled"] = {"taxpayer": [0] * 9}
        with self.assertRaisesRegex(e.InputError, "joint returns"):
            fed(r)

    def test_benefits_over_the_cost_are_taxed(self):
        r = example("parents")
        r["care"]["benefits"]["expenses_incurred"] = 1500
        r["care"]["providers"][0]["paid"] = r["care"]["people"][0]["expenses"] = 1500
        x = fed(r)
        self.assertEqual((x["f1040"]["1e"], x["f1040"]["1z"], x["s3"]["2"]), (500, 77500, 0))

    def test_box_10_has_to_be_explained(self):
        with self.assertRaisesRegex(e.InputError, "box 10"):
            fed(example("parents", care={}))

    def test_stops_and_fixes(self):
        r = self.care()
        r["care"]["providers"][0]["household_employee"] = True
        with self.assertRaisesRegex(e.Unsupported, "Schedule H"):
            fed(r)
        r = self.care()
        r["dependents"][0]["birth_date"] = "2011-03-08"
        with self.assertRaisesRegex(e.InputError, "under 13"):
            fed(r)
        with self.assertRaises(e.Unsupported):
            fed(self.care(paid_for_last_year=200))

    def test_california(self):
        x = e.compute(example("parents"))["states"]["CA"]
        self.assertEqual((x["care"]["8"], x["care"]["9"], x["f540"]["40"]), (200, "34", 68))
        r = example("parents")
        r["california"]["all_care_in_california"] = False
        self.assertIn("care given in California", str(e.compute(r)["state_stops"]))


class Savers(unittest.TestCase):
    def saver(self, wages, put=2500, **changes):
        r = single(wages, retirement_savings={"taxpayer": {**SAVER, **changes}})
        r["w2s"][0]["box12"] = {"D": put}
        return r

    def test_percent_by_income(self):
        for wages, tenths in ((23750, "5"), (23751, "2"), (25500, "2"), (25501, "1"), (39500, "1")):
            x = fed(self.saver(wages))["s8880"]
            self.assertEqual((x["7"], x["9"]), (2000, tenths), wages)
        self.assertIsNone(fed(self.saver(39501))["s8880"])

    def test_withdrawals_count_against_it(self):
        self.assertEqual(fed(self.saver(30000, distributions=2000))["s8880"]["7"], 500)
        self.assertIsNone(fed(self.saver(30000, distributions=2500))["s8880"])

    def test_students_do_not_get_it(self):
        self.assertIsNone(fed(self.saver(30000, full_time_student=True))["s8880"])

    def test_it_asks_when_it_could_help(self):
        r = self.saver(30000)
        del r["retirement_savings"]
        with self.assertRaisesRegex(e.InputError, "saver's credit"):
            fed(r)


class Marketplace(unittest.TestCase):
    def test_irs_percentages(self):
        bands = FED["marketplace"]["bands"]                                 # Table 2, 2025 Form 8962 instructions
        for percent, figure in ((149, "0.0000"), (150, "0.0000"), (247, "0.0388"), (250, "0.0400"), (300, "0.0600"), (399, "0.0848"), (400, "0.0850")):
            self.assertEqual(str(credits.applicable_figure(percent, bands)), figure, percent)
        bands = FED26["marketplace"]["bands"]                               # the band ends in Rev. Proc. 2025-25
        for percent, figure in ((100, "0.0210"), (133, "0.0314"), (150, "0.0419"), (200, "0.0660"), (250, "0.0844"), (300, "0.0996"), (400, "0.0996")):
            self.assertEqual(str(credits.applicable_figure(percent, bands)), figure, percent)

    def test_full_year_with_money_back(self):
        q = fed(single(marketplace=insured([[600, 640, 100]] * 12)))["s8962"]
        # 58,000 is 385% of 15,060. 6% + 2.5% x 85/100 = 8.13%, or 4,715 a year
        self.assertEqual((q["5"], q["7"], q["8a"], q["24"], q["26"]), ("385", "0.0813", 4715, 2965, 1765))

    def test_payback_is_capped_in_2025_only(self):
        rows = [[600, 640, 600]] * 12
        q = fed(single(marketplace=insured(rows)))["s8962"]
        self.assertEqual((q["27"], q["28"], q["29"]), (7200 - 2965, 1625, 1625))
        q = fed(single(70000, marketplace=insured(rows)))["s8962"]          # over 400% there's no cap
        self.assertIsNone(q["28"])
        self.assertEqual(q["29"], q["27"])
        q = fed(return_2026(marketplace=insured(rows)))["s8962"]
        self.assertIsNone(q["28"])

    def test_no_credit_over_400_percent_in_2026(self):
        r = return_2026(marketplace=insured([[600, 640, 300]] * 12))
        r["w2s"][0].update(box1=70000, box3=70000, box4=4340, box5=70000, box6=1015)
        q = fed(r)["s8962"]
        self.assertEqual((q["5"], q["24"], q["29"]), ("401", 0, 3600))

    def test_stops(self):
        for k in ("shared_with_another_family", "other_coverage_offered", "changes_not_reported", "someone_not_lawfully_present"):
            with self.assertRaises(e.Unsupported, msg=k):
                fed(single(marketplace=insured([[600, 640, 100]] * 12, **{k: True})))
        with self.assertRaisesRegex(e.InputError, "Column B"):
            fed(single(marketplace=insured([[600, 0, 100]] * 12)))
        with self.assertRaisesRegex(e.InputError, "12 rows"):
            fed(single(marketplace=insured([[600, 640, 100]])))


class SocialSecurity(unittest.TestCase):
    def test_two_jobs(self):
        r = single(95000)
        r["w2s"].append(dict(r["w2s"][0], employer="Second Job"))
        x = fed(r)
        self.assertEqual((x["s3"]["11"], x["f1040"]["31"]), (862, 862))     # 11,780 withheld, and the most is 10,918.20

    def test_each_spouse_has_their_own_limit(self):
        r = example("parents", education=[], care={}, marketplace={})
        for w in r["w2s"]:
            w.update(box1=95000, box3=95000, box4=5890, box5=95000, box6=1377.5, box10=0, box12={})
        self.assertFalse(fed(r)["f1040"]["31"])


class Everything(unittest.TestCase):
    def test_questions_cannot_be_skipped(self):
        for k in credits.REQUIRED:
            r = example("single")
            del r[k]
            with self.assertRaisesRegex(e.InputError, k):
                fed(r)

    def test_credits_stop_at_the_tax(self):
        r = single(17000, education=[student(finished_four_years_before=True, paid=9000)], eitc={"qualifying_child_of_another": True, "other_children": []})
        F = fed(r)["f1040"]
        self.assertEqual((F["20"], F["22"]), (F["18"], 0))

    def test_forms_land_in_the_packet(self):
        r = example("parents", states=[])
        _, pages = build(r, today=date(2026, 3, 1))
        text = "\n".join(pages)
        for form in ("Education Credits", "Child and Dependent Care Expenses", "Qualified Retirement Savings", "Premium Tax Credit", "Additional Credits and Payments"):
            self.assertIn(form, text)
        care = next(p for p in pages if "Persons or Organizations Who Provided the Care" in p)
        for v in ("Little Sample Preschool", "88 Example Road", "Fresno, CA 93722", "6,200"):
            self.assertIn(v, care)


if __name__ == "__main__":
    unittest.main()
