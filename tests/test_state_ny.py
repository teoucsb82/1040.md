"""New York. The expected numbers were worked out by hand from the 2025 instructions, and the tax table rows are copied from the state's website."""
import copy
import json
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/do-my-taxes/scripts"))
import engine  # noqa: E402
import setup_state  # noqa: E402
from states import STATES, ny as module  # noqa: E402

DATA = engine.load(2025, "new_york")


def family(**new_york):
    r = json.loads((ROOT / "examples/states/ny.json").read_text())
    r["new_york"].update(new_york)
    return r


def single(box1=58000, **new_york):
    r = json.loads((ROOT / "examples/single.json").read_text())
    f = family()
    r.update(address=f["address"], states=f["states"], itemized_deductions={}, eitc={"qualifying_child_of_another": False, "other_children": []})
    r["w2s"][0].update(box1=box1, box2=0, box3=min(box1, 176100), box4=round(min(box1, 176100) * .062, 2), box5=box1, box6=round(box1 * .0145 + max(0, box1 - 200000) * .009, 2), box12={},
                       employer_address="1 Example Plaza, Albany, NY 12207", state=[{"state": "NY", "wages": box1, "tax": 0}])
    r["new_york"] = dict(f["new_york"], college_savings=0, union_dues=0, use_tax=0, **{"city": "neither", "nyc_living_quarters": False, **new_york})
    return r


def parent():
    return {"first": "Pat", "last": "Sample", "relationship": "parent", "birth_date": "1950-01-01", "qualifying_child": False, "lived_with_you_over_half_year": True, "in_us": True,
            "full_time_student": False, "disabled": False}


def ny(r):
    x = engine.compute(copy.deepcopy(r))
    if x["state_stops"]:
        raise AssertionError(x["state_stops"])
    return x["states"]["NY"]


class NewYork(unittest.TestCase):
    def test_family(self):
        L = ny(family())["L"]
        self.assertEqual(L["33"], 121962 - 940 - 1200)          # Treasury interest and college savings
        self.assertEqual(L["37"], 119822 - 16050 - 2000)
        self.assertEqual(L["39"], 5265 + 81)                    # rate schedule, plus 24.34% of the 332 gap to a flat 5.5%
        self.assertEqual(L["47a"], 3720)                        # 3,264 + 3.876% of 11,772
        self.assertEqual(ny(family())["kids"]["6"], 121000)
        self.assertEqual(L["63"], 330 - 182)                    # 1.65% of 11,000
        self.assertEqual((L["69"], L["69a"]), (125, 220))
        self.assertEqual(L["59"], 26)
        self.assertEqual(L["78"], 9210 + 148 + 345 - (5346 + 3720 + 26))

    def test_printed_tables(self):
        state = lambda x, s: module.table_tax(x, dict(DATA, rates=DATA["rates"][s]))                      # noqa: E731
        city = lambda x, s: module.table_tax(x, dict(DATA["nyc"], rates=DATA["nyc"]["rates"][s]))         # noqa: E731
        self.assertEqual([state(x, "single") for x in (0, 12, 13, 25, 2000, 14000, 14450)], [0, 0, 1, 2, 81, 607, 632])
        self.assertEqual([state(x, "mfj") for x in (23600, 23850, 24650)], [978, 991, 1033])
        self.assertEqual([city(x, "single") for x in (0, 17, 18, 12200, 12650)], [0, 0, 1, 377, 394])

    def test_high_income(self):
        self.assertEqual(module.state_tax(150000, 107650, "single", DATA), 8432)      # 4,271 + 6% of 69,350
        self.assertEqual(module.state_tax(150000, 157650, "single", DATA), 9000)      # flat 6%
        self.assertEqual(module.state_tax(300000, 300000, "single", DATA), 18151 + 568 + 1831)
        self.assertEqual(module.state_tax(200000, 186550, "mfj", DATA), 10860 + 333 + 404)       # half of 807, rounded up

    def test_household_credit(self):
        got = [module.household_credit(x, "single", 1, DATA["household_credit"]) for x in (5000, 5001, 28000, 28001)]
        self.assertEqual(got, [75, 60, 20, 0])
        got = [module.household_credit(x, "mfj", n, DATA["household_credit"]) for x, n in ((5000, 2), (22000, 4), (32000, 9), (32001, 4))]
        self.assertEqual(got, [105, 90, 60, 0])

    def test_itemizing_when_the_federal_return_doesnt(self):
        r = single(90000)
        r["itemized_deductions"] = {"mortgage_interest": 9000, "mortgage_within_limits": True, "real_estate_tax": 4000}
        x = engine.compute(r)
        self.assertFalse(x["federal"]["itemized"])
        self.assertEqual(x["states"]["NY"]["L"]["34"], 13000)
        self.assertTrue(any("New York uses the itemized deduction" in n for n in x["notes"]))
        r["new_york"]["union_dues"] = 1000                      # all of it counts, partly through line 44
        self.assertEqual(ny(r)["L"]["34"], 14000)

    def test_itemized_cut_for_high_income(self):
        rules = DATA["itemized"]
        self.assertEqual([module.cut(20000, x, "single", rules) for x in (100000, 125000, 150000, 475000, 500000, 525001)], [0, 2500, 5000, 5000, 7500, 10000])

    def test_retirement(self):
        r = single(30000, railroad_pension=0, pensions={"taxpayer": {"government": 9000, "other": 26000}})
        r["taxpayer"]["birth_date"] = "1955-05-05"
        r["retirement_income"] = [{"payer": "Fund", "owner": "taxpayer", "kind": "pension", "code": "7", "box1": 35000, "box2a": 35000, "new_york_withheld": 400}]
        L = ny(r)["L"]
        self.assertEqual((L["26"], L["29"], L["33"], L["72"]), (9000, 20000, 36000, 400))
        r["taxpayer"]["birth_date"] = "1966-07-02"              # 59 and a half two days into 2026
        with self.assertRaises(engine.InputError):
            engine.compute(r)
        r["taxpayer"]["birth_date"] = "1966-06-30"
        self.assertEqual(ny(r)["L"]["29"], 20000)
        r["new_york"]["railroad_pension"] = 500
        self.assertIn("45 USC 231m", engine.compute(r)["state_stops"]["NY"])

    def test_earned_income_credits(self):
        r = family(college_savings=0, union_dues=0, use_tax=0)
        for w, pay in zip(r["w2s"], (14000, 9000)):
            w.update(box1=pay, box2=0, box3=pay, box4=round(pay * .062, 2), box5=pay, box6=round(pay * .0145, 2), box7=0, box12={}, state=[{"state": "NY", "wages": pay, "tax": 0}])
        r.update(interest=[], dividends=[], sales=[], extra_deductions={}, itemized_deductions={})
        r["eitc"] = {"qualifying_child_of_another": False, "other_children": []}
        with self.assertRaises(engine.InputError):              # months for each child
            engine.compute(r)
        for d in r["dependents"]:
            d["months_lived_with_you"] = 12
        L = ny(r)["L"]
        self.assertEqual(L["40"], 80)                           # four people, income 22,001 to 25,000
        self.assertEqual(L["39"], 199)                          # table tax on 23,000 - 16,050 - 2,000
        self.assertEqual(L["65"], 2146 - 80)                    # 30% of 7,152, less the household credit
        self.assertEqual(L["70"], 1073)                         # 15% in the city

    def test_child_care(self):
        r = family()
        r["care"] = {"providers": [{"name": "Example Day Care", "address": "1 Sample Road, Brooklyn, NY 11215", "paid": 5000, "household_employee": False, "relative_who_cannot_count": False}],
                     "people": [{"who": "dependent 1", "expenses": 5000, "cannot_care_for_self": False}]}
        self.assertEqual(ny(r)["care"]["14"], 360)              # 3,000 x 20% x 0.6

    def test_tuition(self):
        r = family(college_tuition=[{"who": "dependent 2", "college": "Example College", "tuition": 12000}])
        self.assertEqual(ny(r)["L"]["68"], 400)
        r["new_york"]["college_tuition"][0]["tuition"] = 4000
        self.assertEqual(ny(r)["L"]["68"], 200)
        r["new_york"]["college_tuition"][0]["tuition"] = 10000
        r["itemized_deductions"] = {"mortgage_interest": 25000, "mortgage_within_limits": True, "real_estate_tax": 9000}
        L = ny(r)["L"]                                          # the deduction beats a $400 credit once they itemize
        self.assertEqual((L["34"], L["68"]), (44900, 0))

    def test_city_tax_elimination_credit(self):
        """Form IT-270, new for 2025: no city tax for lower-income families with a dependent."""
        def home(pay, **new_york):
            r = single(pay, **{"city": "new_york_city", **new_york})
            r.update(filing_status="hoh", dependents=[parent()])
            return r
        L = ny(home(31000))["L"]
        self.assertEqual((L["54"], L["70a"]), (609, 609))       # under the $31,503 threshold
        x = ny(home(33003))                                     # 1,500 over, so 70% of the city tax
        self.assertEqual((x["elimination"]["3"], x["elimination"]["5"]), (1500, "0.7000"))
        self.assertEqual(x["L"]["70a"], module.dollars(x["L"]["54"] * module.D("0.7")))
        self.assertEqual(x["L"]["76"], x["L"]["69"] + x["L"]["69a"] + x["L"]["70a"])
        self.assertEqual(ny(home(36503))["L"]["70a"], 0)        # exactly 5,000 over leaves 0%
        self.assertIsNone(ny(home(36504))["elimination"])
        self.assertIsNone(ny(home(31000, city="neither"))["elimination"])
        alone = single(31000, city="new_york_city")
        self.assertIsNone(ny(alone)["elimination"])             # no dependents
        rich = home(20000)
        rich["interest"] = [{"payer": "Example Bank", "amount": 10000}]
        self.assertGreater(ny(rich)["L"]["70a"], 0)
        rich["interest"] = [{"payer": "Example Bank", "amount": 10001}]
        self.assertIsNone(ny(rich)["elimination"])

    def test_elimination_credit_comes_after_the_city_earned_income_credit(self):
        r = family(college_savings=0, union_dues=0, use_tax=0)
        for w, pay in zip(r["w2s"], (30000, 16000)):
            w.update(box1=pay, box2=0, box3=pay, box4=round(pay * .062, 2), box5=pay, box6=round(pay * .0145, 2), box7=0, box12={}, state=[{"state": "NY", "wages": pay, "tax": 0}])
        r.update(interest=[], dividends=[], sales=[], extra_deductions={}, itemized_deductions={}, eitc={"qualifying_child_of_another": False, "other_children": []})
        for d in r["dependents"]:
            d["months_lived_with_you"] = 12
        L = ny(r)["L"]
        self.assertEqual((L["54"], L["70"], L["70a"]), (905, 388, 517))

    def test_child_who_lived_elsewhere(self):
        """Form IT-213 wants the child there more than half the year, even when the federal credit doesn't."""
        r = family()
        self.assertGreater(ny(r)["L"]["63"], 0)
        for d in r["dependents"]:
            d["lived_with_you_over_half_year"] = False
        r["eitc"] = {"qualifying_child_of_another": False, "other_children": []}
        self.assertEqual(ny(r)["L"]["63"], 0)

    def test_child_credit_with_a_loss(self):
        kid = [{"qualifying_child": True, "lived_with_you_over_half_year": True, "_born": date(2020, 1, 1)}]
        self.assertEqual(module.child_credit({"11a": -2500}, "single", kid, DATA)["6"], 0)

    def test_tuition_when_someone_could_claim_them(self):
        """Form IT-272 line 1 asks if they were claimed, not if they could be."""
        r = single(30000, college_tuition=[{"who": "taxpayer", "college": "Example College", "tuition": 9000}])
        r["taxpayer"].update(birth_date="2003-05-05", can_be_claimed_as_dependent=True)
        with self.assertRaises(engine.InputError):
            engine.compute(copy.deepcopy(r))
        r["new_york"]["listed_as_dependent"] = False
        self.assertEqual(ny(r)["L"]["68"], 360)
        r["new_york"]["listed_as_dependent"] = True
        self.assertEqual(ny(r)["L"]["68"], 0)

    def test_pension_cents(self):
        r = single(30000, railroad_pension=0, pensions={"taxpayer": {"government": 0, "other": 17000.80}})
        r["taxpayer"]["birth_date"] = "1955-05-05"
        r["retirement_income"] = [{"payer": f"Fund {x}", "owner": "taxpayer", "kind": "pension", "code": "7", "box1": x, "box2a": x} for x in (9000.40, 8000.40)]
        L = ny(r)["L"]
        self.assertEqual(L["29"], L["10"])
        r["new_york"]["pensions"]["taxpayer"]["other"] = 17100
        with self.assertRaises(engine.InputError):
            engine.compute(r)

    def test_city_tax_held_from_a_pension(self):
        r = single(30000, railroad_pension=0, pensions={"taxpayer": {"government": 0, "other": 9000}})
        r["taxpayer"]["birth_date"] = "1955-05-05"
        r["retirement_income"] = [{"payer": "Fund", "owner": "taxpayer", "kind": "pension", "code": "7", "box1": 9000, "box2a": 9000, "nyc_withheld": 100}]
        self.assertIn("box 17", engine.compute(r)["state_stops"]["NY"])

    def test_yonkers(self):
        r = single(80000, city="yonkers")
        L = ny(r)["L"]
        self.assertEqual(L["46"], 3796)                         # 600 + 5.5% of 58,100
        self.assertEqual((L["55"], L["61"]), (636, 4432))       # 16.75%

    def test_it_stops(self):
        for change, words in (({"moved_in_or_out_of_city": True}, "IT-360.1"), ({"worked_in_yonkers": True}, "Y-203"), ({"nyc_living_quarters": True, "nyc_days": 184}, "184"),
                              ({"other_credits": True}, "IT-201-ATT"), ({"college_savings_taken_back": 5}, "529")):
            with self.subTest(words):
                self.assertIn(words, engine.compute(single(**change))["state_stops"]["NY"])

    def test_address_is_needed(self):
        r = single()
        r["w2s"][0]["employer_address"] = "Albany"
        with self.assertRaises(engine.InputError):
            engine.compute(r)


class Writing(unittest.TestCase):
    @unittest.skipIf(setup_state.ready(2025, "NY"), "New York forms not downloaded")
    def test_no_commas_and_a_minus_sign(self):
        """IT-201 instructions: no dollar signs or commas, and a minus sign right before a loss."""
        state = STATES["NY"]
        st = {"data": engine.load(2025, "new_york")}
        text = " ".join(p.extract_text() for p in state.fill(setup_state.folder(2025, "new_york"), st, "it-201", {"1": 52345, "7": -1500}))
        self.assertIn("52345", text)
        self.assertIn("-1500", text)
        self.assertNotIn("52,345", text)


if __name__ == "__main__":
    unittest.main()
