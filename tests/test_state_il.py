"""Illinois. The expected numbers were worked out by hand from the 2025 IL-1040 instructions."""
import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/do-my-taxes/scripts"))
import engine  # noqa: E402


def family(**illinois):
    r = json.loads((ROOT / "examples/states/il.json").read_text())
    r["illinois"].update(illinois)
    return r


def single(box1=58000, **illinois):
    r = json.loads((ROOT / "examples/single.json").read_text())
    f = family()
    r.update(address=f["address"], states=f["states"], eitc={"qualifying_child_of_another": False, "other_children": []})
    r["w2s"][0].update(box1=box1, box2=0, box3=min(box1, 176100), box4=round(min(box1, 176100) * .062, 2), box5=box1, box6=round(box1 * .0145 + max(0, box1 - 200000) * .009, 2), box12={}, state=[{"state": "IL", "wages": box1, "tax": 0}])
    r["illinois"] = dict(f["illinois"], college_savings=[], property_tax={}, school_costs=[], use_tax=0, **illinois)
    return r


def il(r):
    x = engine.compute(copy.deepcopy(r))
    if x["state_stops"]:
        raise AssertionError(x["state_stops"])
    return x["states"]["IL"]


class Illinois(unittest.TestCase):
    def test_family(self):
        L = il(family())["L"]
        self.assertEqual(L["1"], 121962)
        self.assertEqual(L["7"], 1500 + 940)                    # college savings and Treasury interest
        self.assertEqual(L["10"], 4 * 2850)
        self.assertEqual(L["12"], 5352)                         # 108,122 x 4.95% = 5,352.04
        self.assertEqual(L["16"], 210 + 43)                     # 5% of 4,200, and 25% of 420 - 250
        self.assertEqual(L["21"], 61)                           # 0.05% of 121,962
        self.assertEqual(L["38"], 5912 - (5352 - 253 + 61))

    def test_exemption_when_someone_claims_you(self):
        r = single(2800)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(il(r)["L"]["10a"], 2850)
        r = single(2900)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(il(r)["L"]["10a"], 0)

    def test_no_exemption_over_the_limit(self):
        self.assertEqual(il(single(250000))["L"]["10"], 2850)
        r = single(250001)
        r["illinois"]["property_tax"] = {"paid": 9000, "business_part": 0, "places": [{"county": "Cook"}]}
        L = il(r)["L"]
        self.assertEqual((L["10"], L["16"]), (0, 0))

    def test_older_and_blind(self):
        r = single()
        r["taxpayer"].update(birth_date="1950-05-05", blind=True)
        self.assertEqual(il(r)["L"]["10"], 2850 + 2000)

    def test_retirement_isnt_taxed(self):
        r = single(retirement_plans_qualify=True)
        r["retirement_income"] = [{"payer": "Fund", "owner": "taxpayer", "kind": "pension", "code": "7", "box1": 20000, "box2a": 20000, "illinois_withheld": 100}]
        st = il(r)
        self.assertEqual((st["L"]["5"], st["L"]["9"], st["L"]["25"]), (20000, 58000, 100))
        r["illinois"]["retirement_plans_qualify"] = False
        self.assertIn("Publication 120", engine.compute(r)["state_stops"]["IL"])

    def test_young_couple_when_one_could_be_a_dependent(self):
        """Schedule IL-E/EITC instructions, Step 4, question 4: a joint return skips the question about being claimed."""
        r = family(college_savings=[], property_tax={}, school_costs=[], use_tax=0)
        r.update(dependents=[], dividends=[], extra_deductions={}, interest=[{"payer": "Bank", "owner": "joint", "amount": 400}], eitc={"qualifying_child_of_another": False, "other_children": []})
        r["w2s"] = [dict(r["w2s"][0], box1=11000, box2=0, box3=11000, box4=682, box5=11000, box6=159.5, box12={}, state=[{"state": "IL", "wages": 11000, "tax": 400}])]
        for who in ("taxpayer", "spouse"):
            r[who]["birth_date"] = "2005-04-12"
        self.assertEqual(il(r)["L"]["29"], 130)
        r["spouse"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(il(r)["L"]["29"], 130)

    def test_schedule_m_total_is_line_42(self):
        lines = il(family())["sheets"]["Schedule M"]
        self.assertIn("42", lines)
        self.assertNotIn("43", lines)

    def test_earned_income_credit(self):
        r = family(college_savings=[], property_tax={}, school_costs=[], use_tax=0)
        for w, pay in zip(r["w2s"], (14000, 9000)):
            w.update(box1=pay, box2=0, box3=pay, box4=round(pay * .062, 2), box5=pay, box6=round(pay * .0145, 2), box7=0, box12={}, state=[{"state": "IL", "wages": pay, "tax": 0}])
        r.update(interest=[], dividends=[], sales=[], extra_deductions={}, itemized_deductions={})
        r["eitc"] = {"qualifying_child_of_another": False, "other_children": []}
        st = il(r)
        self.assertEqual((st["L"]["29"], st["L"]["30"]), (1430, 572))      # 20% of 7,152, then 40% of that
        r["dependents"][0]["birth_date"] = "2013-12-31"                    # 12 on the last day of the year
        self.assertEqual(il(r)["L"]["30"], 0)
        r["dependents"][0]["birth_date"] = "2014-01-01"
        self.assertEqual(il(r)["L"]["30"], 572)

    def test_credit_for_ages_the_federal_one_skips(self):
        for born, want in (("2004-05-05", 108), ("1955-05-05", 108), ("1990-05-05", 108), ("2008-05-05", 0)):     # 20% of 542
            r = single(12000)
            r["taxpayer"]["birth_date"] = born
            st = il(r)
            self.assertEqual(st["L"]["29"], want, born)
            self.assertEqual(st["kids"]["work"] is not None, born in ("2004-05-05", "1955-05-05"), born)

    def test_neighbors_wages(self):
        r = single()
        r["w2s"][0]["state"] = [{"state": "WI", "wages": 58000, "tax": 900}]
        x = engine.compute(r)
        self.assertEqual((x["states"]["IL"]["L"]["9"], x["states"]["IL"]["L"]["25"]), (58000, 0))
        self.assertTrue(any("File with WI to get it back" in n for n in x["notes"]))

    def test_first_return_gets_a_check(self):
        r = family(filed_illinois_before=False)
        self.assertTrue(il(r)["by_check"])

    def test_use_tax_table(self):
        s = engine.load(2025, "illinois")["use_tax_table"]
        from states import STATES
        got = [STATES["IL"].use_tax({"use_tax": "table"}, x, s) for x in (0, 10000, 10001, 75000, 100000, 200000)]
        self.assertEqual(got, [3, 3, 8, 31, 44, 100])


if __name__ == "__main__":
    unittest.main()
