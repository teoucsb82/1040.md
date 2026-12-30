"""Side income and crypto. Expected numbers are worked by hand from the 2025 form lines."""
import copy
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/do-my-taxes/scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import business as b  # noqa: E402
import engine as e  # noqa: E402
import export  # noqa: E402
from test_engine import example  # noqa: E402


def fed(r):
    return e.compute(r)["federal"]


class SideIncome(unittest.TestCase):
    def setUp(self):
        self.r = example("reseller")
        self.biz = self.r["businesses"][0]

    def test_schedule_c(self):
        c = fed(self.r)["sc"][0]
        self.assertEqual(c["42"], 2100 + 6900 - 2600)
        self.assertEqual(c["9"], 448)                                   # 640 miles x 70 cents
        self.assertEqual(c["30"], 600)                                  # 120 sq ft x $5
        self.assertEqual(c["31"], 18400 - 220 - 6400 - (448 + 2390 + 95 + 310 + 1876 + 420) - 600)

    def test_flows_to_the_1040(self):
        f = fed(self.r)
        F, se = f["f1040"], f["se"]["taxpayer"]
        self.assertEqual((se["4a"], se["12"], se["13"]), (5209, 797, 399))
        self.assertEqual((F["8"], F["10"], F["13a"], F["23"]), (5641 + 412, 399, 1048, 797))
        self.assertEqual(f["s8995"]["2"], 5641 - 399)

    def test_under_400_owes_no_self_employment_tax(self):
        self.assertIsNone(b.schedule_se(433, 0, 176100))                # 433 x 92.35% = 399.88, which rounds to 400 on the form
        self.assertIsNotNone(b.schedule_se(434, 0, 176100))

    def test_wages_use_up_the_social_security_part(self):
        se = b.schedule_se(100000, 176100, 176100)
        self.assertEqual(se["12"], se["11"])
        self.assertEqual(b.schedule_se(100000, 170000, 176100)["10"], 756)      # 6,100 x 12.4%

    def test_home_office_cannot_make_a_loss(self):
        self.biz["gross_receipts"] = 12200
        c = fed(self.r)["sc"][0]
        self.assertEqual(c["31"], 0 if c["29"] > 0 else c["29"])
        self.assertLessEqual(c.get("30", 0), max(0, c["29"]))

    def test_meals_are_halved(self):
        self.biz["meals"] = 300
        self.assertEqual(fed(self.r)["sc"][0]["24b"], 150)

    def test_loss_lowers_income_and_carries_forward(self):
        self.biz["gross_receipts"] = 9000
        f = fed(self.r)
        self.assertLess(f["s1"]["3"], 0)
        self.assertEqual(f["se"], {})
        self.assertEqual(f["s8995"]["16"], -f["s1"]["3"])
        self.biz["all_at_risk"] = False
        with self.assertRaises(e.Unsupported):
            fed(self.r)

    def test_no_w2(self):
        self.r["w2s"] = []
        self.r["eitc"] = {"qualifying_child_of_another": False, "other_children": []}
        self.assertEqual(fed(self.r)["f1040"]["1a"], 0)

    def test_stops(self):
        for change in ({"cash_method": False}, {"materially_participates": False}, {"employees_or_equipment": True}):
            r = copy.deepcopy(self.r)
            r["businesses"][0].update(change)
            with self.assertRaises(e.Unsupported, msg=change):
                fed(r)
        self.biz["vehicle"]["has_mileage_log"] = False
        with self.assertRaises(e.Unsupported):
            fed(self.r)

    def test_high_income_needs_the_long_form(self):
        self.r["w2s"][0].update(box1=230000, box3=176100, box4=10918.2, box5=230000, box6=3605)
        with self.assertRaisesRegex(e.Unsupported, "8995-A"):
            fed(self.r)

    def test_questions_must_be_answered(self):
        for key in ("businesses", "digital_income", "qbi_loss_carryforward"):
            r = copy.deepcopy(self.r)
            del r[key]
            with self.assertRaises(e.InputError, msg=key):
                fed(r)
        self.biz["expenses"]["snacks"] = 5
        with self.assertRaisesRegex(e.InputError, "snacks"):
            fed(self.r)


class Crypto(unittest.TestCase):
    def setUp(self):
        self.r = example("reseller")

    def test_boxes(self):
        self.assertEqual([s["box"] for s in fed(self.r)["sales"]], ["H", "L"])

    def test_same_lines_add_up_with_stocks(self):
        """Schedule D line 2 is box B plus box H."""
        self.r["sales"].append({"broker": "X", "term": "short", "proceeds": 1000, "cost": 400, "on_1099b": True, "basis_reported_to_irs": False,
                                "description": "Stock", "acquired": "2025-01-05", "sold": "2025-03-01"})
        self.assertEqual(fed(self.r)["sd"]["2_h"], 450 + 600)

    def test_rewards_mean_yes_to_the_question(self):
        self.r["digital_assets"] = False
        with self.assertRaises(e.InputError):
            fed(self.r)

    def test_collectible_stops(self):
        self.r["sales"][0]["collectible"] = True
        with self.assertRaises(e.Unsupported):
            fed(self.r)


class Exports(unittest.TestCase):
    def test_nothing_is_dropped_silently(self):
        r = example("reseller")
        result = e.compute(r)
        sheet = export.line_sheet(result)
        for text in ("Schedule C,31,,5641", "Schedule SE,12,,797", "Form 8995,15,,1048"):
            self.assertIn(text, sheet)
        _, by_hand = export.turbotax_txf(r, result, date(2026, 12, 29))
        self.assertIn("crypto", " ".join(by_hand))
        self.assertIn("usiness", " ".join(by_hand))
        self.assertIn("VirtCurr?\tY", export.opentaxsolver_1040(r, result["federal"]))


if __name__ == "__main__":
    unittest.main()
