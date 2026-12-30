"""receipts.py and savings.py. Every receipt here is made up."""
import contextlib
import io
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/do-my-taxes/scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import engine  # noqa: E402
import receipts  # noqa: E402
import savings  # noqa: E402
from common import InputError  # noqa: E402
from test_2026 import return_2026  # noqa: E402
from test_engine import example  # noqa: E402


def slip(amount=100, use="supplies", when="2025-03-04", **more):
    return {"source": "a.jpg", "date": when, "payee": "Shop", "amount": amount, "use": use, "confirmed": True, **more}


def printed(f, *args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        value = f(*args)
    return value, out.getvalue()


class Receipts(unittest.TestCase):
    def total(self, *items, ret=None):
        (totals, waiting), text = printed(receipts.report, list(items), 2025, ret)
        return {k: float(sum(v)) for k, v in totals.items()}, [why for _, why in waiting], text

    def test_totals_by_place(self):
        totals, waiting, _ = self.total(slip(10.10), slip(20.20), slip(5, "meals", business=2), slip(40, "medical_expenses"), slip(900, "estimated_federal", "2026-01-15"))
        self.assertEqual(totals, {"businesses #1.expenses.supplies": 30.3, "businesses #2.meals": 5, "itemized_deductions.medical_expenses": 40,
                                  "estimated_payments.federal": 900})
        self.assertEqual(waiting, [])

    def test_a_refund_is_subtracted(self):
        self.assertEqual(self.total(slip(50), slip(-20))[0], {"businesses #1.expenses.supplies": 30})

    def test_held_back(self):
        for item, why in ((slip(confirmed=False), "confirmed"), (slip(when="2024-12-30"), "2024"), (slip(use="ask"), "ask"), (slip(when=None), "date"),
                          (slip(250, "charity_cash"), "acknowledgment")):
            totals, waiting, _ = self.total(item)
            self.assertEqual(totals, {})
            self.assertIn(why, waiting[0])
        self.assertEqual(self.total(slip(249, "charity_cash"), slip(250, "charity_cash", acknowledgment=True))[1], [])

    def test_receipt_and_card_charge_count_once(self):
        totals, waiting, _ = self.total(slip(84.12), slip(84.12, when="2025-03-06"))
        self.assertEqual((totals["businesses #1.expenses.supplies"], len(waiting)), (84.12, 1))
        self.assertEqual(self.total(slip(84.12), slip(84.12, when="2025-03-06", separate=True))[1], [])
        self.assertEqual(self.total(slip(84.12), slip(84.12, when="2025-03-20"))[1], [])

    def test_compares_with_the_return(self):
        r = example("reseller")
        self.assertIn("The return matches", self.total(slip(310.25), ret=r)[2])
        self.assertIn("The return has $310.25", self.total(slip(300), ret=r)[2])
        self.assertIn("isn't in return.json", self.total(slip(300, business=2), ret=r)[2])

    def test_bad_entries(self):
        for bad in (slip(use="vacation"), slip("abc"), slip(0), slip(business=0), slip(card="1234"), "text"):
            with self.assertRaises(InputError):
                self.total(bad)


class Savings(unittest.TestCase):
    def test_worth_uses_the_real_math(self):
        r = example("reseller")
        got = dict(savings.worth(r, engine.compute(r)))
        self.assertEqual(got["gifts to charity"], 0)                    # far from itemizing
        self.assertGreater(got["expenses for Online trading card sales"], 200)

    def test_charity_helps_without_itemizing_in_2026(self):
        r = return_2026()
        self.assertGreater(dict(savings.worth(r, engine.compute(r)))["gifts to charity"], 100)

    def test_every_sample_reports_and_nothing_changes(self):
        for name in ("single", "family", "reseller", "retiree"):
            for r in (example(name), return_2026(name)):
                before = repr(r)
                self.assertIn("Never enter a deduction without a record", printed(savings.report, r, date(2026, 12, 29))[1])
                self.assertEqual(repr(r), before)

    def test_deadlines_follow_the_date(self):
        r = return_2026()
        self.assertIn("until April 15, 2027", printed(savings.report, r, date(2027, 2, 1))[1])
        self.assertIn("Too late for 2026", printed(savings.report, r, date(2027, 5, 1))[1])
        self.assertIn("Before December 31, 2026", printed(savings.report, r, date(2026, 12, 29))[1])
        self.assertNotIn("Before December 31", printed(savings.report, r, date(2027, 2, 1))[1])


if __name__ == "__main__":
    unittest.main()
