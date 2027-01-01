"""Montana. The expected numbers were worked out by hand from the 2025 Form 2 (2025v3, 12/2025), its booklet (V2, 9/16/2025), and MCA Title 15, chapter 30."""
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
from states import FEDERAL_COPY, STATES, mt  # noqa: E402

EXAMPLE = json.loads((ROOT / "examples/states/mt.json").read_text())
DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/montana.json").read_text())
KID = EXAMPLE["dependents"][0]
P1, P2, S1, EC, WMRE, WA, WB = "Form 2 page 1", "Form 2 page 2", "Schedule I", "Schedule 2EC", "Form WMRE", "Worksheet A", "Worksheet B"
HOME = {"lived_there_six_months": True, "only_claim": True, "people": 1, "refundable_credits_received": 0, "alimony": 0, "other_untaxed_income": 0, "government_assistance": 0, "income_of_others": 0, "property_tax_billed": 2400, "rent_paid": 0}


def one(wages=60000, held=2500, status="single", montana=None, born=None, **changes):
    """One person with a job and nothing else. montana changes answers in that section."""
    r = copy.deepcopy(EXAMPLE)
    if status != "mfj":
        del r["spouse"]
    r.update(filing_status=status, dependents=[], interest=[], retirement_income=[], itemized_deductions={})
    r["w2s"] = r["w2s"][:1]
    r["w2s"][0].update(box1=wages, box2=0, box3=min(wages, 176100), box4=round(min(wages, 176100) * .062, 2), box5=wages, box6=round(wages * .0145, 2), state=[{"state": "MT", "wages": wages, "tax": held}])
    if not wages:
        r["w2s"] = []
    if status in ("hoh", "qss"):
        r.update(dependents=[copy.deepcopy(KID)], qualifying_person="Ana Sample", paid_over_half_cost_of_home=True, unmarried_or_lived_apart=True)
    if status == "qss":
        r.update(spouse_death_year=2024)
    if born:
        r["taxpayer"]["birth_date"] = born
    r["montana"].update({"college_savings": 0, "medical_savings": {}, "military_residency": {}, **copy.deepcopy(montana or {})})
    r.update(copy.deepcopy(changes))
    return r


def pension(amount, kind="other", **more):
    return dict({"payer": "Example Plan", "owner": "taxpayer", "kind": "pension", "code": "7", "box1": amount, "box2a": amount, "rolled_over": 0, "montana_kind": kind}, **more)


def ira(amount, **more):
    return dict({"payer": "Example IRA", "owner": "taxpayer", "kind": "ira", "code": "7", "box1": amount, "rolled_over": 0, "nondeductible_contributions": False, "converted_to_roth": False}, **more)


def sale(term, proceeds, cost):
    return {"broker": "Example Broker", "term": term, "proceeds": proceeds, "cost": cost, "on_1099b": True, "basis_reported_to_irs": True}


def run(r):
    x = engine.compute(copy.deepcopy(r))
    return x, x["states"].get("MT")


def state(r):
    x, st = run(r)
    assert st, x["state_stops"]
    return st


def lines(r, form=P1):
    return {k: v for k, (_, v) in state(r)["sheets"].get(form, {}).items()}


def stop(r):
    return run(r)[0]["state_stops"].get("MT", "")


def notes(r):
    return " ".join(run(r)[0]["notes"])


class Tax(unittest.TestCase):
    def ordinary(self, x, status="single"):
        return mt.income_tax(x, 0, status, DATA)["13"]

    def test_the_booklets_example(self):
        """Page 13: Marla's Montana taxable income is $50,000 and her tax is $2,697."""
        self.assertEqual(self.ordinary(50000), 2697)

    def test_both_sides_of_each_bracket(self):
        """Page 12. 4.7% below the edge. From the edge up, 5.9% less $253, $506 or $380."""
        for status, x, tax in (("single", 21099, 992), ("single", 21100, 992), ("single", 21101, 992), ("mfj", 42199, 1983), ("mfj", 42200, 1984), ("qss", 42199, 1983), ("qss", 42200, 1984),
                               ("hoh", 31699, 1490), ("hoh", 31700, 1490), ("hoh", 60000, 3160), ("mfj", 100000, 5394), ("qss", 100000, 5394), ("single", 0, 0), ("single", 10, 0), ("single", 11, 1)):
            with self.subTest(status=status, x=x):
                self.assertEqual(self.ordinary(x, status), tax)

    def test_long_term_gains(self):
        """Page 2. $40,000 with a $25,000 gain: $15,000 is ordinary (705), $6,100 of the gain at 3% (183), and $18,900 at 4.1% (774.90)."""
        L = mt.income_tax(40000, 25000, "single", DATA)
        self.assertEqual([L[str(i)] for i in range(1, 14)], [40000, 25000, 25000, 15000, 21100, 6100, 6100, 183, 18900, 775, 958, 705, 1663])

    def test_gain_bigger_than_income(self):
        L = mt.income_tax(10000, 15000, "single", DATA)
        self.assertEqual((L["3"], L["4"], L["8"], L["10"], L["12"], L["13"]), (10000, 0, 300, 0, 0, 300))

    def test_gain_on_top_of_the_bracket(self):
        L = mt.income_tax(60000, 10000, "single", DATA)
        self.assertEqual((L["6"], L["8"], L["10"], L["13"]), (0, 0, 410, 3107))

    def test_gain_by_status(self):
        """$30,000 ordinary and $20,000 gain. Joint: 12,200 at 3% + 7,800 at 4.1% = 366 + 320, and 1,410. Head of household: 1,700 at 3% + 18,300 at 4.1% = 51 + 750, and 1,410."""
        for status, tax in (("mfj", 2096), ("qss", 2096), ("hoh", 2211)):
            self.assertEqual(mt.income_tax(50000, 20000, status, DATA)["13"], tax)


class Page1(unittest.TestCase):
    def test_each_status(self):
        """$60,000 of wages, less the federal standard deduction."""
        for status, taxable, tax in (("single", 44250, 2358), ("mfj", 28500, 1340), ("qss", 28500, 1340), ("hoh", 36375, 1766)):
            with self.subTest(status):
                L = lines(one(status=status))
                self.assertEqual((L["1"], L["3"], L["7"], L["8"], L["10"]), (60000, taxable, taxable, tax, tax))

    def test_payments(self):
        L = lines(one(held=2500, montana={"credit_from_last_year": 100, "extension_payment": 50}, estimated_payments={"federal": 0, "montana": 200}))
        self.assertEqual((L["11a"], L["11"], L["12"], L["13"], L["14"], L["21"], L["23"], L["26"]), (2500, 2500, 200, 100, 50, 2850, 492, 492))
        self.assertEqual(lines(one(held=2000))["22"], 358)

    def test_1099_withholding(self):
        L = lines(one(retirement_income=[pension(1000, montana_withheld=40.4)]))
        self.assertEqual((L["11a"], L["11b"], L["11"]), (2500, 40, 2540))

    def test_new_federal_deductions_count(self):
        """Page 7: Schedule 1-A is part of line 2."""
        L = lines(one(extra_deductions={"qualified_overtime": 5000}))
        self.assertEqual((L["2"], L["3"]), (20750, 39250))

    def test_business_income_deduction_doesnt(self):
        r = one(wages=30000, held=0, dividends=[{"payer": "Example REIT Fund", "owner": "taxpayer", "ordinary": 5000, "qualified": 0, "capital_gain_distributions": 0, "section_199a": 5000}], montana={"us_government_dividends": 0})
        x, st = run(r)
        self.assertGreater(x["federal"]["f1040"]["13a"], 0)
        self.assertEqual(st["L"]["3"], 35000 - 15750)

    def test_65_and_older(self):
        """17,750 standard and 6,000 for seniors: 36,250 - 5,660 = 30,590, and 1,804.81 - 253."""
        L = lines(one(born="1955-05-01"))
        self.assertEqual((L["3"], L["6"], L["7"], L["8"]), (36250, 5660, 30590, 1552))

    def test_65_each_spouse(self):
        r = one(status="mfj", born="1955-05-01")
        self.assertEqual(lines(r)["6"], 5660)
        r["spouse"]["birth_date"] = "1950-01-01"
        self.assertEqual(lines(r)["6"], 11320)

    def test_born_on_new_years_day(self):
        """The IRS counts them as 65 at the end of 2025. Montana doesn't say, so they get the smaller amount and a note."""
        self.assertNotIn("6", lines(one(born="1961-01-01")))
        self.assertIn("January 1", notes(one(born="1961-01-01")))
        self.assertEqual(lines(one(born="1960-12-31"))["6"], 5660)

    def test_a_dependent(self):
        """Montana has no exemption and no limit of its own. It uses the federal deduction: 4,000 + 450."""
        r = one(wages=4000, held=100)
        r["taxpayer"].update(can_be_claimed_as_dependent=True, birth_date="2007-05-01")
        L = lines(r)
        self.assertEqual((L["2"], L["7"], L["26"]), (4450, 0, 100))

    def test_never_below_zero(self):
        """The refund is the 80 withheld and 10% of the 649 federal earned income credit."""
        r = one(wages=9000, held=80)
        L = lines(r)
        self.assertEqual((L["3"], L["7"], L["8"], L["15"], L["26"]), (0, 0, 0, 65, 145))
        self.assertEqual(lines(r, P2), {"1": 0, "11": 0, "12": 0, "13": 0})       # page 2 is signed and mailed even with no tax

    def test_north_dakota_wages(self):
        r = one()
        r["w2s"][0]["state"] = [{"state": "ND", "wages": 60000, "tax": 900}]
        L = lines(r)
        self.assertEqual((L["8"], L["22"]), (2358, 2358))
        self.assertIn("North Dakota", notes(r))


class Additions(unittest.TestCase):
    OWED = {"mortgage_interest": 12000, "mortgage_within_limits": True, "real_estate_tax": 3000}

    def test_state_income_tax(self):
        """Worksheet B: 20,000 itemized, 5,000 of it state income tax. Only 4,250 is above the standard deduction. 104,250 x 5.9% - 253."""
        r = one(wages=120000, held=5000, itemized_deductions=self.OWED)
        B = lines(r, WB)
        self.assertEqual([B.get(str(i), 0) for i in range(1, 12)], [8000, 0, 3000, 0, 5000, 20000, 15750, 4250, 4250, 0, 4250])
        self.assertEqual((lines(r)["4"], lines(r)["7"], lines(r)["8"]), (4250, 104250, 5898))

    def test_all_of_it(self):
        self.assertEqual(lines(one(wages=120000, held=5000, itemized_deductions=dict(self.OWED, mortgage_interest=20000)))["4"], 5000)

    def test_the_federal_cap(self):
        """36,000 of state tax and 10,000 of property tax, capped at 40,000: 30,000 comes back."""
        self.assertEqual(lines(one(wages=400000, held=36000, itemized_deductions=dict(self.OWED, real_estate_tax=10000, mortgage_interest=20000)))["4"], 30000)

    def test_the_standard_deduction_is_theirs(self):
        """MCA 15-30-2120(2)(j): the one allowable under section 63(c), which has 2,000 more at 65. 20,000 - 17,750."""
        self.assertEqual(lines(one(wages=120000, held=5000, born="1955-05-01", itemized_deductions=self.OWED), WB)["9"], 2250)

    def test_sales_tax_stays(self):
        r = one(wages=120000, held=5000, itemized_deductions=dict(self.OWED, sales_tax=6000))
        self.assertNotIn("4", lines(r))

    def test_other_states_bonds(self):
        bonds = [{"payer": "Example Bonds", "amount": 1000.5, "private_activity": 0, "montana_exempt": 400}, {"payer": "More Bonds", "amount": 100.4, "private_activity": 0, "montana_exempt": 0}]
        r = one(tax_exempt_interest=bonds)
        self.assertEqual((lines(r, S1)["1"], lines(r)["4"], lines(r)["7"]), (701, 701, 44951))

    def test_no_tax_on_money_they_never_had(self):
        """Deductions are 5,750 more than income. The form starts at zero and taxes all 8,000 of bond interest. The law can be read to tax 2,250."""
        bonds = [{"payer": "Example Bonds", "amount": 8000, "private_activity": 0, "montana_exempt": 0}]
        self.assertIn("below zero", stop(one(wages=10000, held=0, tax_exempt_interest=bonds)))
        bonds[0]["amount"] = 5000
        self.assertIn("below zero", stop(one(wages=10000, held=0, tax_exempt_interest=bonds)))
        r = one(wages=10000, held=0, born="1955-05-01", tax_exempt_interest=bonds, montana={"elderly_credit": False})
        self.assertEqual(lines(r)["7"], 0)         # the 5,660 at 65 covers it either way


class Subtractions(unittest.TestCase):
    def test_refund_and_treasury(self):
        r = one(interest=[{"payer": "Treasury", "owner": "taxpayer", "amount": 300.4, "us_treasury": 300.4}], montana={"us_government_dividends": 50},
                dividends=[{"payer": "Example Fund", "owner": "taxpayer", "ordinary": 200, "qualified": 0, "capital_gain_distributions": 0}],
                state_refund={"amount": 700, "itemized_last_year": True, "deducted_income_tax_last_year": True, "unusual": False, "line_5a": 3000, "line_5d": 5000, "line_5e": 5000, "line_17": 32000, "filing_status_last_year": "single", "age_or_blind_boxes_last_year": 0})
        S = lines(r, S1)
        self.assertEqual((S["8"], S["9"], S["24"]), (700, 350, 1050))
        self.assertEqual(lines(r)["7"], 44250 + 1200 - 1050 + 0)

    def test_college_and_able_limits(self):
        for status, college, able in (("single", 4500, 3000), ("hoh", 4500, 3000), ("qss", 4500, 3000), ("mfj", 9000, 6000)):
            S = lines(one(status=status, montana={"college_savings": 20000, "able_savings": 20000}), S1)
            self.assertEqual((S["16"], S["17"], S["24"]), (college, able, college + able))
        self.assertIn("ABLE", notes(one(montana={"able_savings": 100})))

    def test_railroad(self):
        r = one(retirement_income=[pension(6000, "railroad")], ssa_1099=[{"owner": "taxpayer", "box5": 12000, "montana_railroad": True, "includes_earlier_years": False}, {"owner": "taxpayer", "box5": 6000, "montana_railroad": False, "includes_earlier_years": False}], born="1955-05-01")
        S = lines(r, S1)
        taxed = run(r)[0]["federal"]["f1040"]["6b"]
        self.assertEqual(taxed, 15300)             # 85% of 18,000
        self.assertEqual((S["22"], S["23"]), (10200, 6000))

    def test_social_security_is_taxed(self):
        r = one(ssa_1099=[{"owner": "taxpayer", "box5": 12000, "montana_railroad": False, "includes_earlier_years": False}], born="1955-05-01")
        self.assertNotIn(S1, state(r)["sheets"])

    def test_medical_savings(self):
        """Each person counts up to 4,600 of deposits, and all the earnings."""
        a = {"beginning_balance": 100, "contributions": 5000, "earnings": 30, "lost_money": False, "ending_balance": 4130, "withdrawn": 1000, "eligible_costs": 1000}
        r = one(status="mfj", montana={"medical_savings": {"taxpayer": a, "spouse": dict(a, contributions=2000, earnings=0, lost_money=True)}})
        S = lines(r, S1)
        self.assertEqual([S.get(k, 0) for k in ("II-1", "II-2", "II-3", "II-4", "II-5", "II-6", "II-7", "II-8", "14")], [200, 6600, 30, 6630, 8260, 2000, 2000, 0, 6630])
        a["eligible_costs"] = 900
        self.assertIn("medical savings account", stop(one(montana={"medical_savings": {"taxpayer": a}})))

    def test_home_buyer_earnings(self):
        self.assertEqual(lines(one(montana={"homebuyer_savings_earnings": 40}), S1)["15"], 40)


class Military(unittest.TestCase):
    def test_retired_pay(self):
        """Half of 24,000, or their Montana pay if that's less."""
        yes = {"military_residency": {"taxpayer": True}}
        W = lines(one(retirement_income=[pension(24000, "military_retired")], montana=yes), WMRE)
        self.assertEqual((W["II-1"], W["II-2"], W["II-6"], W["II-7"], W["II-8"]), (24000, 60000, 60000, 12000, 12000))
        r = one(wages=9000, held=0, retirement_income=[pension(24000, "military_retired")], montana=yes)
        self.assertEqual((lines(r, WMRE)["II-8"], lines(r, S1)["13"]), (9000, 9000))

    def test_who_lived_here_when(self):
        r = one(retirement_income=[pension(24000, "military_retired")], montana={"military_residency": {"taxpayer": False}})
        self.assertNotIn(S1, state(r)["sheets"])

    def test_survivor_benefits(self):
        """No job needed."""
        r = one(wages=0, retirement_income=[pension(24001, "military_survivor")], montana={"military_residency": {"taxpayer": True}})
        self.assertEqual((lines(r, WMRE)["III-1"], lines(r, WMRE)["III-2"], lines(r, S1)["13"]), (24001, 12001, 12001))

    def test_code_4_doesnt_count(self):
        r = one(retirement_income=[pension(24000, "military_survivor", code="4")], montana={"military_residency": {"taxpayer": True}})
        self.assertNotIn(S1, state(r)["sheets"])
        self.assertIn("code 7", notes(r))

    def test_north_dakota_pay_doesnt_count(self):
        r = one(wages=9000, held=0, retirement_income=[pension(24000, "military_retired")], montana={"military_residency": {"taxpayer": True}})
        r["w2s"][0]["state"] = [{"state": "ND", "wages": 9000, "tax": 0}]
        self.assertNotIn("13", lines(r, S1))

    def test_active_duty_pay(self):
        r = one(montana={"active_duty_pay": {"taxpayer": 40000}})
        self.assertEqual((lines(r, S1)["12"], lines(r)["7"]), (40000, 4250))
        with self.assertRaises(engine.InputError):
            run(one(montana={"active_duty_pay": {"taxpayer": 70000}}))


class EarnedIncomeCredit(unittest.TestCase):
    def test_worksheet_a(self):
        """The booklet's examples on page 9. It prints $45 for the last one, and the arithmetic is 44.44."""
        for federal, earned, here, credit in ((2000, 30000, 15000, 100), (1500, 30000, 10000, 50), (2000, 25000, 15000, 120), (4000, 45000, 5000, 44)):
            self.assertEqual(mt.reduced_credit(federal, earned, here, DATA)["6"], credit)

    def test_ten_percent(self):
        r = one(wages=25000, held=0, status="hoh")
        federal = run(r)[0]["federal"]["f1040"]["27a"]
        self.assertEqual(federal, 4060)            # 2025 EIC Table, one child, at least 25,000: 4,328 - 15.98% x (25,025 - 23,350)
        self.assertEqual((lines(r)["15 federal"], lines(r)["15"]), (4060, 406))

    def test_active_duty_makes_it_smaller(self):
        r = one(wages=25000, held=0, status="hoh", montana={"active_duty_pay": {"taxpayer": 20000}})
        self.assertEqual(lines(r)["15"], 81)       # 406 x 5,000 / 25,000
        self.assertIn("Worksheet A", state(r)["sheets"])


class ElderlyCredit(unittest.TestCase):
    def home(self, pay=24000, born="1955-05-01", **answers):
        """Lives on an IRA, so all of it is household income."""
        return one(wages=0, born=born, retirement_income=[ira(pay)], montana={"elderly_credit": dict(HOME, **answers)})

    def test_owner(self):
        """24,000 - 12,600 = 11,400, times .048 is 547. 2,400 - 547 = 1,853, and the most is 1,150."""
        E = lines(self.home(), EC)
        self.assertEqual((E["4"], E["18"], E["19"], E["20"], E["21"], E["22"], E["23"], E["26"], E["27"], E["28"], E["29"], E["30"]), (24000, 24000, 12600, 11400, "0.048", 547, 2400, 2400, 1853, 1150, "1.00", 1150))
        self.assertEqual(lines(self.home())["16"], 1150)

    def test_renter(self):
        """15% of 9,000 is 1,350."""
        E = lines(self.home(property_tax_billed=0, rent_paid=9000), EC)
        self.assertEqual((E["24"], E["25"], E["26"], E["30"]), (9000, 1350, 1350, 803))

    def test_both_counts_the_better_one(self):
        """The law takes the reduction off each one. The form does it once. Counting only the bigger one is right either way."""
        r = self.home(property_tax_billed=1000, rent_paid=9000)
        E = lines(r, EC)
        self.assertEqual((E.get("23", 0), E["25"], E["30"]), (0, 1350, 803))
        self.assertIn("both owned and rented", notes(r))

    def test_every_row_of_the_tables(self):
        """Page 40: at least, but not more than. Page 41, by gross household income."""
        r = DATA["elderly_credit"]
        for x, rate in ((0, "0"), (1999, "0"), (2000, "0.006"), (2999, "0.006"), (3000, "0.016"), (3999, "0.016"), (4000, "0.024"), (4999, "0.024"), (5000, "0.028"), (5999, "0.028"), (6000, "0.032"), (6999, "0.032"), (7000, "0.035"), (7999, "0.035"),
                        (8000, "0.039"), (8999, "0.039"), (9000, "0.042"), (9999, "0.042"), (10000, "0.045"), (10999, "0.045"), (11000, "0.048"), (11999, "0.048"), (12000, "0.05"), (32000, "0.05")):
            self.assertEqual(mt.under(r["reduction"], x, r["reduction_above"]), rate)
        for x, part in ((34999, "1.00"), (35000, "0.40"), (37500, "0.40"), (37501, "0.30"), (40000, "0.30"), (40001, "0.20"), (42500, "0.20"), (42501, "0.10"), (44999, "0.10")):
            self.assertEqual(mt.under(r["allowed"], x, None), part)

    def test_income_over_35000(self):
        """36,000: 23,400 x .05 = 1,170. 2,400 - 1,170 = 1,230, capped at 1,150, and 40% of it."""
        self.assertEqual(lines(self.home(36000))["16"], 460)

    def test_too_much_income(self):
        self.assertNotIn(EC, state(self.home(44999, government_assistance=1))["sheets"])
        self.assertNotIn(EC, state(self.home(50000))["sheets"])

    def test_gains_without_losses(self):
        """Line 7 leaves out losses, so 3,000 up and 5,000 down counts as 3,000."""
        r = self.home()
        r["sales"] = [sale("long", 4000, 1000), sale("short", 1000, 6000)]
        self.assertEqual(lines(r, EC)["7"], 3000)

    def test_other_lines(self):
        r = self.home(10000, refundable_credits_received=100, alimony=200, other_untaxed_income=300, government_assistance=400, income_of_others=500, people=2)
        E = lines(r, EC)
        self.assertEqual([E[k] for k in ("8", "9", "15", "16", "17", "18")], [100, 200, 300, 400, 500, 11500])

    def test_rollovers_and_basis_stay_out(self):
        r = one(wages=0, born="1955-05-01", retirement_income=[ira(10000, rolled_over=4000), pension(9000, box2a=8000)], montana={"elderly_credit": HOME})
        E = lines(r, EC)
        self.assertEqual((E["4"], E["5"]), (6000, 8000))

    def test_asked_only_when_it_could_pay(self):
        with self.assertRaisesRegex(engine.InputError, "elderly_credit"):
            run(one(wages=20000, held=0, born="1963-12-31"))
        self.assertNotIn("16", lines(one(wages=20000, held=0, born="1964-01-02")))
        self.assertNotIn("16", lines(one(wages=46000, held=0, born="1960-01-01")))
        self.assertNotIn("16", lines(self.home(only_claim=False)))
        self.assertNotIn("16", lines(self.home(lived_there_six_months=False)))


class Stops(unittest.TestCase):
    def test_what_isnt_covered(self):
        for key in ("other_adjustments", "other_credits"):
            self.assertTrue(stop(one(montana={key: True})), key)

    def test_kind_of_pension(self):
        with self.assertRaisesRegex(engine.InputError, "montana_kind"):
            run(one(retirement_income=[pension(5000, None)]))


class Paper(unittest.TestCase):
    PRIVATE = {"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654", "dependent_ssns": ["000-11-2222", "000-11-3333"], "employer_ids": [], "routing": "021000021", "account": "000123456789", "account_type": "checking"}

    def text(self, r):
        x = engine.compute(copy.deepcopy(r))
        pdf = packet.build(r, x, prepare.clean_private(dict(self.PRIVATE), x["federal"]["deps"]), lambda key: Path("/nowhere"), date(2026, 3, 1))
        pages = [" ".join(p.extract_text().split()) for p in PdfReader(BytesIO(pdf)).pages]
        at = next(i for i, t in enumerate(pages) if "How to file your Montana return" in t)
        return " ".join(t for t in pages[at:] if "Do not mail this page" in t)

    def test_people_type_it_themselves(self):
        t = self.text(EXAMPLE)
        self.assertIn("Type in the numbers", t)
        self.assertIn("Do not staple", t)
        self.assertNotIn("000-12-3456", t)

    def test_the_privacy_screen_lets_the_example_through(self):
        """It refuses any answer with "account" in its name."""
        self.assertEqual(prepare.find_private(EXAMPLE), [])

    def test_an_account_that_lost_money(self):
        """Page 22: "mark the box and enter 0 (zero) on this line"."""
        account = {"beginning_balance": 100, "contributions": 0, "earnings": 0, "lost_money": True, "ending_balance": 60, "withdrawn": 0, "eligible_costs": 0}
        self.assertIn("Schedule I, Part II, line 3: mark the box and type 0", self.text(one(montana={"medical_savings": {"taxpayer": account}})))

    def test_two_addresses(self):
        self.assertIn("59604-6577", self.text(one(held=9000)))
        t = self.text(one(held=0))
        self.assertIn("59604-6308", t)
        self.assertIn("Form IT voucher", t)

    def test_federal_copy(self):
        x, st = run(EXAMPLE)
        self.assertEqual(STATES["MT"].forms(EXAMPLE, x["federal"], st, {}, None), [(FEDERAL_COPY, None)])


if __name__ == "__main__":
    unittest.main()
