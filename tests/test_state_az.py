"""Arizona. The expected numbers come from the examples in the 2025 instructions, or were worked out by hand from the forms."""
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

DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/arizona.json").read_text())
NO_GIFTS = {"charities": [], "foster_care": [], "public_schools": [], "private_schools": []}
PLAIN = {"college_savings": [], "credit_gifts": NO_GIFTS}


def family(**arizona):
    r = json.loads((ROOT / "examples/states/az.json").read_text())
    r["arizona"].update(arizona)
    return r


def w2(owner, wages, tax=0, state="AZ"):
    base = min(wages, 176100)
    return {"owner": owner, "employer": "Example Books", "box1": wages, "box2": 0, "box3": base, "box4": round(base * .062, 2), "box5": wages,
            "box6": round(wages * .0145 + max(0, wages - 200000) * .009, 2), "state": [{"state": state, "wages": wages, "tax": tax}]}


def couple(a=0, b=0, children=0, **arizona):
    """Wages of a and b, and children born in 2015."""
    r = family(**{**PLAIN, **arizona})
    kid = r["dependents"][0]
    r.update(dependents=[dict(kid, first=n) for n in ("Ana", "Leo", "Rosa", "Max")[:children]], interest=[], itemized_deductions={}, qbi_loss_carryforward=0,
             w2s=[w2("taxpayer", a)] * bool(a) + [w2("spouse", b)] * bool(b))
    return r


def single(wages=0, status="single", children=0, **arizona):
    r = couple(wages, 0, children, **arizona)
    del r["spouse"]
    r["filing_status"] = status
    if status != "single" and not children:
        r["qualifying_person_name"] = "Ana Sample"
    return r


POOR = {"excise_credit": {"in_prison_60_days": [], "claimed_by_others_at_home": 0}, "dependents_outside_arizona": []}


def arizona(r):
    x = engine.compute(copy.deepcopy(r))
    if x["state_stops"]:
        raise AssertionError(x["state_stops"])
    return x["states"]["AZ"]


def lines(r, *keys):
    L = arizona(r)["L"]
    return [L.get(k, 0) for k in keys]


def sale(gain, term="long", **more):
    return {"broker": "Example Broker", "description": "10 XYZ", "term": term, "proceeds": 50000 + gain, "cost": 50000, "on_1099b": True, "basis_reported_to_irs": True, **more}


def gift(amount, day="2025-06-01", **more):
    return {"date": day, "code": "12345", "name": "Example Pantry", "amount": amount, **more}


def tuition(amount, day="2025-06-01"):
    return {"date": day, "name": "Example Tuition Fund", "street": "1 Example Road", "city_state": "Mesa, AZ", "amount": amount}


class Main(unittest.TestCase):
    def test_example(self):
        """62.33 + 40.10 interest is 102, so 65,602 of income. Less 40 of Treasury interest and 4,000 + 1,200 of college savings is 60,362.
        The charity increase is 34% of 500 + 300 - 300. 60,362 - 31,500 - 170 = 28,692, and 2.5% of it is 717.30."""
        r = family()
        self.assertEqual(lines(r, "12", "19", "28", "34a", "35", "42", "43", "44", "45", "46"), [65602, 65602, 40, 5200, 60362, 60362, 31500, 170, 28692, 717])
        # A child under 17 and one over: 100 + 25. The gifts earn 300 and 400, and only 717 - 125 = 592 can be used.
        self.assertEqual(lines(r, "49", "50", "51", "52", "53", "59", "61", "79"), [125, 0, 592, 0, 1490, 1490, 1490, 1490])
        st = arizona(r)
        self.assertEqual((st["refund"], st["owed"]), (1490, 0))
        self.assertEqual({k: st["C"]["301"][k] for k in ("6a", "6c", "7a", "7c", "25", "26", "31", "32", "33", "39", "40", "58", "60")},
                         {"6a": 300, "6c": 300, "7a": 400, "7c": 400, "25": 700, "26": 717, "31": 717, "32": 125, "33": 592, "39": 300, "40": 292, "58": 592, "60": 592})

    def test_rounding(self):
        """2.5% of 28,460 is 711.50, which rounds up. 2.5% of 28,459 is 711.475."""
        self.assertEqual(lines(couple(31500 + 28460), "46", "80"), [712, 712])
        self.assertEqual(lines(couple(31500 + 28459), "46"), [711])
        self.assertEqual(lines(single(15750 + 40000), "43", "46"), [15750, 1000])
        self.assertEqual(lines(single(23625 + 40000, "hoh", 1), "43", "46", "49"), [23625, 1000, 100])
        self.assertEqual(lines(single(23625 + 40000, "qss", 1), "43", "46", "49"), [23625, 1000, 100])

    def test_new_deductions(self):
        """The tax cuts worksheet: tips, overtime, car loan interest and the deduction for people 65 or older go on page 6, line V."""
        r = couple(40000, 30000)
        r["taxpayer"]["birth_date"] = "1959-03-01"
        r["extra_deductions"] = {"qualified_overtime": 3000}
        # 3,000 + 6,000. Then 61,000, less 2,100 for age, less the standard 31,500.
        self.assertEqual(lines(r, "V", "36", "37", "38", "42", "45"), [9000, 9000, 61000, 2100, 58900, 27400])

    def test_dependent_credit_phaseout(self):
        """The booklet's example: 1,500 over is 0.90. Up to 1,000 over is 0.95, and more than 19,000 over is nothing."""
        from states.az import dependent_credit
        for agi, expected in ((400000, 225), (400001, 214), (401000, 214), (401001, 203), (401500, 203), (418001, 11), (419000, 11), (419001, 0)):
            self.assertEqual(dependent_credit(2, 1, agi, "mfj", DATA), expected, agi)        # 225 x .95 = 213.75, x .90 = 202.50, x .05 = 11.25
        for status in ("single", "hoh", "qss"):
            self.assertEqual([dependent_credit(1, 0, agi, status, DATA) for agi in (200000, 200001, 219000, 219001)], [100, 95, 5, 0])

    def test_family_credit(self):
        """$40 a person, up to 240, or 120 for a single person."""
        from states.az import family_credit
        for status, deps, income, expected in (("single", 0, 10000, 40), ("single", 0, 10001, 0), ("single", 3, 9000, 120), ("mfj", 0, 20000, 80), ("mfj", 1, 20001, 0), ("mfj", 2, 23600, 160), ("mfj", 2, 23601, 0), ("mfj", 3, 27300, 200), ("mfj", 3, 27301, 0),
                                               ("mfj", 4, 31000, 240), ("mfj", 6, 31000, 240), ("mfj", 6, 31001, 0), ("hoh", 1, 20000, 80), ("hoh", 1, 20001, 0), ("hoh", 2, 20135, 120), ("hoh", 2, 20136, 0), ("qss", 3, 23800, 160), ("hoh", 3, 23801, 0),
                                               ("hoh", 4, 25200, 200), ("hoh", 4, 25201, 0), ("hoh", 5, 26575, 240), ("hoh", 7, 26576, 0)):
            self.assertEqual(family_credit(deps, deps, income, status, DATA), expected, (status, deps, income))

    def test_excise_credit(self):
        """$25 a person up to $100, at 25,000 or less for a couple or 12,500 for a single person."""
        self.assertEqual(lines(couple(25000, 0, 1, **POOR), "56", "79"), [75, 75])
        self.assertEqual(lines(couple(25000, 0, 4, **POOR), "56"), [100])
        self.assertEqual(lines(couple(25001, 0, 4, dependents_outside_arizona=[]), "56"), [0])
        self.assertEqual(lines(single(12500, **POOR), "56"), [25])
        self.assertEqual(lines(single(12501), "56"), [0])
        self.assertEqual(lines(single(25000, "hoh", 2, **POOR), "56"), [75])
        answers = dict(POOR["excise_credit"], claimed_by_others_at_home=50)
        self.assertEqual(lines(couple(25000, 0, 3, excise_credit=answers, dependents_outside_arizona=["Ana"]), "56"), [50])
        self.assertEqual(lines(couple(25000, 0, 1, excise_credit=dict(POOR["excise_credit"], in_prison_60_days=["spouse"]), dependents_outside_arizona=["Ana"]), "56"), [25])
        self.assertEqual(lines(single(9000, excise_credit=dict(POOR["excise_credit"], in_prison_60_days=["taxpayer"])), "56"), [0])
        self.assertIn("prison", engine.compute(couple(25000, excise_credit=dict(POOR["excise_credit"], in_prison_60_days=["taxpayer"])))["state_stops"]["AZ"])
        with self.assertRaisesRegex(engine.InputError, "excise_credit"):
            engine.compute(couple(25000))

    def test_dependents_outside_arizona(self):
        """Asked over the excise credit's limit too. Income of 26,500 is under the family credit's 27,300 for three dependents: 5 people at $40, or 4."""
        with self.assertRaisesRegex(engine.InputError, "dependents_outside_arizona"):
            engine.compute(couple(26500, 0, 3))
        self.assertEqual(lines(couple(26500, 0, 3, dependents_outside_arizona=[]), "50", "56"), [200, 0])
        self.assertEqual(lines(couple(26500, 0, 3, dependents_outside_arizona=["Ana"]), "50", "56"), [160, 0])
        self.assertEqual(lines(couple(27301, 0, 3), "50"), [0])

    def test_claimed_by_someone(self):
        r = single(9000, **POOR)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        with self.assertRaisesRegex(engine.InputError, "claimed_by_someone"):
            engine.compute(r)
        r["arizona"]["claimed_by_someone"] = True
        self.assertEqual(lines(r, "56"), [0])
        r["arizona"]["claimed_by_someone"] = False
        self.assertEqual(lines(r, "56"), [25])

    def test_only_one_spouse_is_claimed(self):
        """Box 8 counts each spouse who is 65 and isn't claimed. The excise credit is $25 for each person who gets an exemption."""
        r = couple(9000, 0, property_tax_credit=False, **POOR)
        for who in ("taxpayer", "spouse"):
            r[who]["birth_date"] = "1950-01-01"
        r["spouse"]["can_be_claimed_as_dependent"] = True
        for answer in (None, True):
            r["arizona"]["claimed_by_someone"] = answer
            with self.assertRaisesRegex(engine.InputError, "claimed_by_someone"):
                engine.compute(r)
        for answer, expected in ((["spouse"], [2100, 25]), ([], [4200, 50]), (False, [4200, 50]), (["taxpayer", "spouse"], [0, 0])):
            r["arizona"]["claimed_by_someone"] = answer
            self.assertEqual(lines(r, "38", "56"), expected)

    def test_tips_and_overtime_in_pay_that_already_came_off(self):
        """Booklet page 12: nothing comes off for income that Arizona already leaves out."""
        r = couple(40000, 60000, tribal_wages={"taxpayer": 40000})
        r["extra_deductions"] = {"qualified_tips": [{"employer": "Example Books", "amount": 10000}], "qualified_overtime": 3000, "car_loans": []}
        with self.assertRaisesRegex(engine.InputError, "tips_and_overtime_already_out"):
            engine.compute(r)
        for already, left in ((0, 13000), (10000, 3000), (13000, 0)):
            r["arizona"]["tips_and_overtime_already_out"] = already
            self.assertEqual(lines(r, "V"), [left])
        r["arizona"]["tips_and_overtime_already_out"] = 13001
        with self.assertRaisesRegex(engine.InputError, "tips_and_overtime_already_out"):
            engine.compute(r)

    def test_cents_dont_stop_it(self):
        r = couple(20001, 30000, tribal_wages={"taxpayer": 10000.50}, military_pay={"taxpayer": 10000.50})
        self.assertEqual(sum(lines(r, "31", "32")), 20001)
        r = couple(60000, 0, credit_gifts={**PLAIN["credit_gifts"], "charities": [gift(100.25), gift(100.25)]}, credited_gifts_deducted={"charity": 200.50, "state_tax": 0})
        r["itemized_deductions"] = {"charity_cash": 200.50}
        self.assertEqual(arizona(r)["A"]["6"], 200)

    def test_parent(self):
        """$10,000 instead of the $25 credit. 60,000 - 10,000 - 15,750 = 34,250 at 2.5% is 856.25."""
        r = single(60000, children=1, qualifying_parents=["Ana"])
        r["dependents"][0].update(relationship="Mother", birth_date="1945-02-01", qualifying_child=False, gross_income_under_limit=True, you_paid_over_half_support=True)
        self.assertEqual(lines(r, "41", "42", "46", "49"), [10000, 50000, 856, 0])
        r["dependents"][0]["birth_date"] = "1961-01-02"
        with self.assertRaisesRegex(engine.InputError, "65"):
            engine.compute(r)

    def test_pensions(self):
        """2,500 for each person with a government pension, all of a military one, and none of a private one."""
        r = couple(30000)
        r["retirement_income"] = [{"payer": p, "owner": who, "kind": "pension", "box1": x, "box2a": x, "code": "7", "arizona_kind": kind, "arizona_withheld": 100}
                                  for p, who, x, kind in (("OPM", "taxpayer", 9000, "government"), ("ASRS", "taxpayer", 4000, "government"), ("City", "spouse", 1800.4, "government"), ("DFAS", "spouse", 20000, "uniformed"), ("Example Co", "spouse", 7000, "other"), ("RRB", "spouse", 3000, "railroad"))]
        r["ssa_1099"] = [{"owner": "taxpayer", "box5": 20000, "includes_earlier_years": False}]
        x = engine.compute(copy.deepcopy(r))
        self.assertGreater(x["federal"]["f1040"]["6b"], 0)
        self.assertEqual(lines(r, "29a", "29b", "30", "53"), [4300, 20000, x["federal"]["f1040"]["6b"] + 3000, 600])
        del r["retirement_income"][0]["arizona_kind"]
        with self.assertRaisesRegex(engine.InputError, "arizona_kind"):
            engine.compute(r)

    def test_pay_left_out(self):
        r = couple(40000, 30000, military_pay={"spouse": 25000}, tribal_wages={"taxpayer": 40000})
        self.assertEqual(lines(r, "31", "32", "35"), [40000, 25000, 5000])
        with self.assertRaisesRegex(engine.InputError, "wages"):
            engine.compute(couple(40000, 30000, military_pay={"spouse": 25000}, tribal_wages={"spouse": 5001}))

    def test_savings_limits(self):
        """$2,000 for each beneficiary, or $4,000 for a couple. The booklet's couple gave 5,000 to each of two children and takes off 8,000."""
        two = [{"beneficiary": "Child 1", "amount": 5000}, {"beneficiary": "Child 2", "amount": 3000}, {"beneficiary": "child 2", "amount": 2000}]
        self.assertEqual(lines(couple(90000, college_savings=two), "34a", "34b", "34c"), [8000, 0, 8000])
        self.assertEqual(lines(single(90000, college_savings=two, able_savings=two[:1]), "34a", "34b", "34c"), [4000, 2000, 6000])

    def test_municipal_bonds(self):
        r = couple(90000)
        r["tax_exempt_interest"] = [{"payer": "Bonds", "amount": 1000.3, "arizona_exempt": 400}, {"payer": "Fund", "amount": 99.8, "arizona_exempt": 0}]
        self.assertEqual(lines(r, "15", "19"), [700, 90700])

    def test_other_subtractions(self):
        """The fireplace counts up to 500. Long-term care insurance only counts with the standard deduction."""
        r = couple(90000, fireplace_conversion=800, long_term_care_premiums=2000)
        self.assertEqual(lines(r, "E", "M", "36"), [500, 2000, 2500])
        r["itemized_deductions"] = {"real_estate_tax": 33400}
        self.assertEqual(lines(r, "M", "43"), [2000, 31500])       # 33,400 is less than 31,500 + 2,000
        r["itemized_deductions"] = {"real_estate_tax": 33600}
        self.assertEqual(lines(r, "M", "43"), [0, 33600])

    def test_airdrop(self):
        r = couple(90000)
        r.update(digital_assets=True, digital_income=[{"source": "Example airdrop", "amount": 300, "arizona_airdrop": True}, {"source": "Staking", "amount": 80, "arizona_airdrop": False}])
        self.assertEqual(lines(r, "S", "36"), [300, 300])
        del r["digital_income"][1]["arizona_airdrop"]
        with self.assertRaisesRegex(engine.InputError, "arizona_airdrop"):
            engine.compute(r)


class Gains(unittest.TestCase):
    def with_sales(self, *sales, dividends=(), carry=(0, 0), **answers):
        r = couple(90000, us_government_dividends=0, **answers)
        r.update(sales=list(sales), dividends=list(dividends), capital_loss_carryover={"short": carry[0], "long": carry[1]})
        return r

    def test_quarter_of_newer_gains(self):
        r = self.with_sales(sale(10000, arizona_after_2011=True), sale(4000, arizona_after_2011=False))
        self.assertEqual(lines(r, "20", "21", "22", "23", "24"), [14000, 0, 14000, 10000, 2500])
        del r["sales"][0]["arizona_after_2011"]
        with self.assertRaisesRegex(engine.InputError, "arizona_after_2011"):
            engine.compute(r)

    def test_dates_answer_it(self):
        r = self.with_sales(*(sale(1000, basis_reported_to_irs=False, sold="2025-05-01", acquired=day) for day in ("2011-12-31", "2012-01-01")))
        self.assertEqual(lines(r, "22", "23", "24"), [2000, 1000, 250])

    def test_never_more_than_what_was_taxed(self):
        """An 8,000 loss leaves 4,000 of the 12,000 gain in federal income."""
        self.assertEqual(lines(self.with_sales(sale(12000, arizona_after_2011=True), sale(-8000, arizona_after_2011=False)), "22", "23", "24"), [4000, 4000, 1000])
        self.assertEqual(lines(self.with_sales(sale(12000, arizona_after_2011=True), sale(-8000, "short")), "20", "21", "22", "23", "24"), [4000, -8000, 12000, 4000, 1000])
        self.assertEqual(lines(self.with_sales(sale(5000, arizona_after_2011=True), sale(-9000, arizona_after_2011=True)), "20", "22", "23", "24"), [-3000, -4000, 0, 0])

    def test_funds(self):
        fund = {"payer": "Example Fund", "ordinary": 0, "qualified": 0, "capital_gain_distributions": 900}
        self.assertEqual(lines(self.with_sales(dividends=[dict(fund, arizona_after_2011=600)]), "20", "21", "22", "23", "24"), [900, 0, 900, 600, 150])
        with self.assertRaisesRegex(engine.InputError, "arizona_after_2011"):
            engine.compute(self.with_sales(dividends=[fund]))

    def test_carryover(self):
        r = self.with_sales(sale(10000, arizona_after_2011=True), sale(6000, arizona_after_2011=False), carry=(0, 5000))
        with self.assertRaisesRegex(engine.InputError, "long_loss_after_2011"):
            engine.compute(r)
        r["arizona"]["long_loss_after_2011"] = 2000
        self.assertEqual(lines(r, "22", "23", "24"), [11000, 8000, 2000])


class Deductions(unittest.TestCase):
    def test_itemized(self):
        """All medical costs count. Federal: 10,000 less 7.5% of 90,000 is 3,250, plus 20,000 and 15,000. Arizona adds back 6,750."""
        r = couple(90000)
        r["itemized_deductions"] = {"medical_expenses": 10000, "real_estate_tax": 20000, "mortgage_interest": 15000, "mortgage_within_limits": True}
        st = arizona(r)
        self.assertEqual([st["A"][k] for k in ("1", "2", "3", "9", "11", "12", "13", "15")], [10000, 3250, 6750, 6750, 38250, 6750, 45000, 45000])
        self.assertEqual([st["L"][k] for k in ("43", "44", "45", "46")], [45000, 0, 45000, 1125])

    def test_itemizing_only_here(self):
        """29,000 of medical costs and 4,000 of property tax: 26,250 for the federal return, which takes 31,500, and 33,000 here."""
        r = couple(90000)
        r["itemized_deductions"] = {"medical_expenses": 29000, "real_estate_tax": 4000}
        x = engine.compute(copy.deepcopy(r))
        self.assertFalse(x["federal"]["itemized"])
        self.assertTrue(x["states"]["AZ"]["itemized"])
        self.assertEqual(x["states"]["AZ"]["L"]["43"], 33000)

    def test_credited_gifts_come_out(self):
        """2,000 of gifts, and 495 of them earned a credit. Schedule A drops the 495. So does the bigger standard deduction: 34% of 1,505 is 511.70."""
        gifts = dict(NO_GIFTS, charities=[gift(600)])
        r = single(90000, credit_gifts=gifts, credited_gifts_deducted={"charity": 495, "state_tax": 0})
        r["itemized_deductions"] = {"charity_cash": 2000}
        self.assertEqual(lines(r, "43", "44", "51"), [15750, 512, 495])
        self.assertEqual([arizona(r)["W"][k] for k in ("1C", "4C", "5C", "6C", "7C")], [2000, 2000, 495, 1505, 512])
        r["itemized_deductions"]["real_estate_tax"] = 20000
        st = arizona(r)
        self.assertEqual([st["A"][k] for k in ("6", "10", "11", "15")], [495, 495, 22000, 21505])
        r["arizona"]["credited_gifts_deducted"]["charity"] = 496
        with self.assertRaisesRegex(engine.InputError, "credited_gifts_deducted"):
            engine.compute(r)

    def test_last_years_credit_gifts(self):
        """300 given in March 2025 was claimed on the 2024 return, so it can't be deducted now."""
        r = single(90000, gifts_on_2024_return=300, credited_gifts_deducted={"charity": 300, "state_tax": 0})
        r["itemized_deductions"] = {"charity_cash": 1300, "charity_noncash": 100}
        self.assertEqual([arizona(r)["W"][k] for k in ("1C", "2C", "4C", "5C", "6C", "7C")], [1300, 100, 1400, 300, 1100, 374])

    def test_gifts_deducted_as_state_tax(self):
        r = single(90000, credit_gifts=dict(NO_GIFTS, charities=[gift(400)]), credited_gifts_deducted={"charity": 0, "state_tax": 400})
        r["itemized_deductions"] = {"other_state_income_tax": 2400, "real_estate_tax": 20000}
        st = arizona(r)
        self.assertEqual([st["A"][k] for k in ("1A", "2A", "3A", "4A", "5A", "6A", "7A", "7", "11", "15")], [2400, 400, 2000, 40000, 2000, 2400, 400, 400, 22400, 22000])
        r["itemized_deductions"]["real_estate_tax"] = 39000
        self.assertIn("limit", engine.compute(r)["state_stops"]["AZ"])


class Credits(unittest.TestCase):
    def used(self, r):
        return arizona(r)["C"]

    def test_limits(self):
        gifts = {"charities": [gift(1000)], "foster_care": [gift(2000)], "public_schools": [dict(gift(900), code="01-23-45-678", district="Example")], "private_schools": [tuition(5000)]}
        c = self.used(single(150000, credit_gifts=gifts))
        self.assertEqual([c[f]["13"] for f in ("321", "322", "323", "352")] + [c["348"]["16"]], [495, 200, 769, 618, 766])
        c = self.used(couple(300000, credit_gifts=gifts))
        self.assertEqual([c[f]["13"] for f in ("321", "322", "323", "352")] + [c["348"]["16"]], [987, 400, 1535, 1234, 1527])

    def test_tuition_example(self):
        """Mary gave 1,600: 769 on Form 323, 831 over, and 766 on Form 348."""
        c = self.used(single(150000, credit_gifts=dict(NO_GIFTS, private_schools=[tuition(1000), tuition(600, "2026-03-01")])))
        self.assertEqual([c["323"][k] for k in ("5", "10", "11", "12", "13", "23", "24", "25")], [1000, 600, 1600, 769, 769, 1600, 769, 831])
        self.assertEqual([c["348"][k] for k in ("6", "11", "12", "13", "14", "15", "16", "25")], [1000, 600, 1600, 769, 831, 766, 766, 766])
        # With a $400 tax she uses 400 of the first and carries 369 and 766. 15,750 + 16,000 at 2.5% is 400.
        c = self.used(single(31750, credit_gifts=dict(NO_GIFTS, private_schools=[tuition(1600)])))
        self.assertEqual((c["301"]["41"], c["301"].get("52", 0), c["left"]), (400, 0, {"323": 369, "348": 766}))

    def test_expiring_carryover_goes_first(self):
        """The 2020 credit can't be used after 2025, so its 100 comes off before anything else."""
        r = single(31750, credit_gifts=dict(NO_GIFTS, charities=[gift(495)]), credit_carryovers={"322": {"2020": {"original": 200, "used": 100}, "2023": {"original": 150, "used": 0}}})
        c = self.used(r)
        self.assertEqual((c["301"]["39"], c["301"]["40"], c["301"]["7b"], c["301"]["7c"]), (300, 100, 250, 250))
        self.assertEqual(c["left"], {"321": 195, "322": 150})

    def test_carryover_only(self):
        c = self.used(single(90000, credit_carryovers={"348": {"2024": {"original": 700, "used": 200}}}))
        self.assertEqual([c["348"][k] for k in ("21b", "21c", "21d", "22", "24", "25")], [700, 200, 500, 500, 500, 500])
        self.assertEqual((c["301"]["19b"], c["301"]["52"], "323" in c), (500, 500, False))

    def test_school_code(self):
        """Typed with dashes, as in the instructions to Form 322. Nine digits in a row look like a Social Security number, and prepare.py refuses those."""
        prepare.stop_if_private(family())
        with self.assertRaisesRegex(engine.InputError, "01-23-45-678"):
            engine.compute(family(credit_gifts={**NO_GIFTS, "public_schools": [dict(gift(100), code="012345678", district="Example")]}))
        from states import STATES
        self.assertEqual(STATES["AZ"].gift_list(family()["arizona"], "322", 2025, DATA)["2026"][0]["code"], "012345678")

    def test_dates(self):
        for day in ("2024-12-31", "2026-04-16"):
            with self.assertRaisesRegex(engine.InputError, "date"):
                engine.compute(single(90000, credit_gifts=dict(NO_GIFTS, charities=[gift(10, day)])))


class Stops(unittest.TestCase):
    def test_questions(self):
        for key in ("other_exemptions", "other_adjustments", "other_credits"):
            self.assertIn("AZ", engine.compute(family(**{key: True}))["state_stops"], key)

    def test_property_tax_credit(self):
        """Asked when income could be under the limit, and it stops the return, because it's up to $502."""
        r = single(3000, **POOR)
        r["taxpayer"]["birth_date"] = "1950-01-01"
        with self.assertRaisesRegex(engine.InputError, "property_tax_credit"):
            engine.compute(r)
        r["arizona"]["property_tax_credit"] = False
        self.assertEqual(lines(r, "38", "56"), [2100, 25])
        r["arizona"]["property_tax_credit"] = True
        self.assertIn("140PTC", engine.compute(r)["state_stops"]["AZ"])
        self.assertEqual(lines(single(5501, **POOR), "56"), [25])


@unittest.skipIf(setup_state.ready(2025, "AZ"), "Arizona forms not downloaded")
class Paper(unittest.TestCase):
    def test_forms_in_order(self):
        r = family(fireplace_conversion=600, credited_gifts_deducted={"charity": 200, "state_tax": 0})
        r["itemized_deductions"] = {"charity_cash": 1000, "medical_expenses": 9000, "real_estate_tax": 9000, "mortgage_interest": 20000, "mortgage_within_limits": True}
        x = engine.compute(r)
        self.assertEqual(x["state_stops"], {})
        private = prepare.clean_private({"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654"}, x["federal"]["deps"])
        text = [p.extract_text() for p in PdfReader(BytesIO(packet.build(r, x, private, lambda key: setup_state.folder(2025, key), date(2026, 3, 1)))).pages]
        page = next(t for t in text if "How to file your Arizona return" in t)
        order = " ".join(page.split())
        at = [order.index(n) for n in ("Form 140 pages 1 and 2", "Form 140 page 6", "Form 301", "Form 321", "Form 322", "a copy of federal Schedule A", "Arizona Schedule A")]
        self.assertEqual(at, sorted(at))
        self.assertIn("52138", page)
        self.assertNotIn("Form 140 page 3", order)

    def test_owing(self):
        r = couple(90000)
        x = engine.compute(r)
        private = prepare.clean_private({"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654"}, x["federal"]["deps"])
        text = " ".join(p.extract_text() for p in PdfReader(BytesIO(packet.build(r, x, private, lambda key: setup_state.folder(2025, key), date(2026, 3, 1)))).pages)
        self.assertIn("52016", text)


if __name__ == "__main__":
    unittest.main()
