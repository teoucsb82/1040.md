"""California's own numbers. test_states.py has the checks every state gets."""
import unittest

from test_engine import FED, e, example, rows
from test_income import Case, account, r1099
from states import ca

CA = e.load(2025, "california")


class Tax(unittest.TestCase):
    def test_every_california_row(self):
        table = rows("california_2025")
        self.assertEqual(len(table), 1000)
        for low, high, single, mfj, hoh in table:
            for income in (low, (low + high) // 2, high):
                self.assertEqual([ca.table_tax(income, s, CA) for s in ("single", "mfj", "hoh")], [single, mfj, hoh], income)

    def test_california_printed_example(self):
        self.assertEqual(ca.table_tax(125000, "mfj", CA), 4768)      # worked example in the 540 booklet


class Returns(unittest.TestCase):
    def test_itemizing_only_in_california(self):
        r = example()
        r["itemized_deductions"] = {"real_estate_tax": 4000, "mortgage_interest": 9000, "mortgage_within_limits": True}
        x = e.compute(r)
        self.assertFalse(x["federal"]["itemized"])
        self.assertTrue(x["states"]["CA"]["itemized"])
        self.assertTrue(x["states"]["CA"]["sca"]["itemized_only_here"])
        self.assertEqual(x["states"]["CA"]["f540"]["18"], 13000)

    def test_california_limit_on_itemizing(self):
        sa = e.schedule_a({"itemized_deductions": {"mortgage_interest": 30000, "mortgage_within_limits": True}}, 302203, [], [], FED)
        L = ca.itemize(sa, 302203, "single", 5706, CA)
        self.assertEqual(L["29"], 30000 - 3000)                          # 6% of 50,000
        L = ca.itemize(sa, 1000000, "single", 5706, CA)
        self.assertEqual(L["29"], 30000 - 24000)                         # never more than 80%

    def test_renters_credit(self):
        r = example("single")
        r["address"]["state"] = "CA"
        r["w2s"][0].update(box1=50000, box3=50000, box4=3100, box5=50000, box6=725, state=[{"state": "CA", "wages": 50000, "tax": 1500}])
        r["california"] = dict(example()["california"])
        r["states"] = [{"state": "CA", "residency": "full_year"}]
        L = e.compute(r)["states"]["CA"]["f540"]
        self.assertEqual(L["46"], 60)
        self.assertEqual(L["64"], L["33"] - 60)

    def test_california_problem_keeps_federal(self):
        r = example()
        r["california"]["full_year_health_coverage"] = False
        x = e.compute(r)
        self.assertNotIn("CA", x["states"])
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

    def test_who_might_get_the_california_earned_income_credit(self):
        """FTB 3514 booklet: a joint return skips the question about being claimed (PDF page 6), investment income can't be over $4,814 (page 5), and 18 means born by January 1, 2008."""
        def low(**x):
            r = example()
            job = lambda who, pay: {**r["w2s"][0], "owner": who, "box1": pay, "box2": 0, "box3": pay, "box4": round(pay * .062, 2), "box5": pay, "box6": round(pay * .0145, 2), "box7": 0, "box12": {},     # noqa: E731
                                    "state": [{"state": "CA", "wages": pay, "tax": 20}]}
            r.update(dependents=[], w2s=[job("taxpayer", 5000), job("spouse", 1500)], interest=[], dividends=[], sales=[], extra_deductions={}, itemized_deductions={},
                     eitc={"qualifying_child_of_another": False, "other_children": []})
            r.update(x)
            return r
        r = low()
        r["spouse"]["can_be_claimed_as_dependent"] = True
        self.assertIn("3514", e.compute(r)["state_stops"].get("CA", ""))
        for amount, stops in ((4814, True), (4815, False)):
            self.assertEqual("CA" in e.compute(low(interest=[{"payer": "Example Bank", "amount": amount}]))["state_stops"], stops)
        for day, stops in (("2008-01-01", True), ("2008-01-02", False)):
            r = low()
            for who in ("taxpayer", "spouse"):
                r[who]["birth_date"] = day
            self.assertEqual("CA" in e.compute(r)["state_stops"], stops)

    def test_half_the_renters_credit(self):
        r = example("single")
        r["address"]["state"] = "CA"
        r["california"] = dict(example()["california"], qualifies_for_renters_credit=True, renters_credit_half=True)
        r["states"] = [{"state": "CA", "residency": "full_year"}]
        r["w2s"][0].update(box1=50000, box3=50000, box4=3100, box5=50000, box6=725, state=[{"state": "CA", "wages": 50000, "tax": 1500}])
        with self.assertRaisesRegex(e.InputError, "renters_credit_half"):        # only for a couple
            e.compute(r)
        r = example()
        for w in r["w2s"]:
            w.update(box1=20000, box3=20000, box4=1240, box5=20000, box6=290, box7=0, box12={}, state=[{"state": "CA", "wages": 20000, "tax": 500}])
        r.update(extra_deductions={}, eitc={"qualifying_child_of_another": False, "other_children": []})
        for d in r["dependents"]:
            d["months_lived_with_you"] = 12
        r["california"]["qualifies_for_renters_credit"] = True
        self.assertEqual(e.compute(r)["states"]["CA"]["f540"]["46"], 120)
        r["california"]["renters_credit_half"] = True
        self.assertEqual(e.compute(r)["states"]["CA"]["f540"]["46"], 60)

    def test_use_tax_from_the_table(self):
        r = example()
        r["california"]["use_tax"] = "table"
        L = e.compute(r)["states"]["CA"]["f540"]
        self.assertEqual((L["17"], L["91"], L["93"]), (121022, 11, L["78"] - 11))
        for agi, tax in ((9999, 1), (20000, 2), (99999, 9), (100000, 11), (199999, 19), (250000, 25)):
            self.assertEqual(ca.California().use_tax({"use_tax": "table"}, agi, CA["use_tax_table"]), tax)


class Income(Case):
    def state(self, **x):
        r = example("reseller", businesses=[], sales=[], digital_income=[], digital_assets=False, **x)
        r["california"].update(military_retirement_pay=False, railroad_pension=0, hsa_investments_sold=False, hsa_interest=0, hsa_dividends=0)
        return r

    def test_not_taxed_there(self):
        r = self.state(ssa_1099=[{"owner": "taxpayer", "box5": 20000, "includes_earlier_years": False}],
                       unemployment=[{"owner": "taxpayer", "amount": 3000}])
        L = e.compute(r)["states"]["CA"]["f540"]
        self.assertEqual((L["13"], L["14"], L["17"]), (78000, 20000, 58000))

    def test_a_railroad_pension_is_not_taxed(self):
        """2025 Form 540 booklet, PDF page 60: Schedule CA line 5b, column B, takes out Form RRB-1099-R."""
        r = self.state(retirement_income=[{"payer": "Railroad Retirement Board", "owner": "taxpayer", "kind": "pension", "code": "7", "box1": 10000, "box2a": 10000}])
        r["california"]["railroad_pension"] = 10000
        st = e.compute(r)["states"]["CA"]
        self.assertEqual((st["f540"]["14"], st["f540"]["17"], st["sca"]["5b_B"], st["sca"]["10_B"]), (10000, 58000, 10000, 10000))
        r["california"]["railroad_pension"] = 10001
        with self.assertRaisesRegex(e.InputError, "railroad_pension"):
            e.compute(r)
        del r["california"]["railroad_pension"]
        with self.assertRaisesRegex(e.InputError, "railroad_pension"):
            e.compute(r)

    def test_medical_bills_paid_from_an_hsa(self):
        """2025 Schedule CA instructions, line 4: bills an HSA paid count above 7.5% of federal AGI, in column C."""
        r = self.state(hsa=[account(distributions=20000, medical_expenses=20000)])
        r["itemized_deductions"] = {"real_estate_tax": 9000, "mortgage_interest": 14000, "mortgage_within_limits": True}
        x = e.compute(r)["states"]["CA"]
        self.assertEqual((x["sca"]["p2_4_C"], x["f540"]["18"]), (20000 - 4350, 23000 + 20000 - 4350))       # 7.5% of 58,000
        self.assertEqual(x["sca"]["p2_17_C"], x["sca"]["p2_4_C"])
        r["itemized_deductions"]["medical_expenses"] = 1000                                                # uses up part of the 7.5%
        x = e.compute(r)["states"]["CA"]
        self.assertEqual((x["sca"]["p2_4_C"], x["f540"]["18"]), (16650, 39650))
        r["itemized_deductions"]["medical_expenses"] = 5350
        x = e.compute(r)["states"]["CA"]
        self.assertEqual((x["sca"]["p2_4_C"], x["f540"]["18"]), (20000, 44000))

    def test_hsa_is_not_recognized(self):
        r = self.state(hsa=[account(contributions=2000)])
        r["w2s"][0]["box12"] = {"W": 1000}
        r["w2s"][0]["state"][0]["wages"] = 59000
        r["california"]["hsa_interest"] = 25
        x = e.compute(r)["states"]["CA"]
        self.assertEqual((x["f540"]["13"], x["f540"]["14"], x["f540"]["16"], x["f540"]["17"]), (56000, 0, 3025, 59025))
        self.assertEqual((x["sca"]["27_B"], x["sca"]["27_C"]), (-2000, 1025))

    def test_early_withdrawal(self):
        L = e.compute(self.state(retirement_income=[r1099(code="1", early_exception=False)]))["states"]["CA"]
        self.assertEqual((L["f540"]["63"], L["early"]["taxpayer"]["4"], L["f540"]["64"] - L["f540"]["48"]), (250, 250, 250))

    def test_out_of_state_bonds(self):
        r = self.state(tax_exempt_interest=[{"payer": "Fund", "amount": 700, "california_exempt": 500}])
        self.assertEqual(e.compute(r)["states"]["CA"]["f540"]["16"], 200)


if __name__ == "__main__":
    unittest.main()
