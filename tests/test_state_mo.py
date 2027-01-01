"""Missouri. The expected numbers were worked out by hand from the 2025 MO-1040 booklet, forms, tax chart and property tax credit chart."""
import copy
import json
import sys
import unittest
from datetime import date
from decimal import Decimal as D
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/do-my-taxes/scripts"))
from pypdf import PdfReader  # noqa: E402

import engine  # noqa: E402
import packet  # noqa: E402
import prepare  # noqa: E402
import setup_state  # noqa: E402
from states import STATES  # noqa: E402

DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/missouri.json").read_text(), parse_float=D)
MAIN, ONE, TWO, NET, PUBLIC, PRIVATE_PLANS, BENEFITS, ALL, PTS, CRP, WFTC, HEALTH, CARE, BUSINESS = (
    "MO-1040", "MO-A Part 1", "MO-A Part 2", "MO-A Part 2 worksheet", "MO-A Part 3 Section A", "MO-A Part 3 Section B", "MO-A Part 3 Section C", "MO-A Part 3 Section D", "MO-PTS", "MO-CRP", "MO-WFTC", "Form 5695", "Long-term care worksheet", "Business income worksheet")
PRIVATE = {"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654", "dependent_ssns": ["000-11-2222", "000-11-3333", "000-11-4444", "000-11-5555"], "employer_ids": ["00-1234567", "00-7654321"]}
NO_MONEY = {"veterans_benefits": 0, "public_assistance": 0, "other_untaxed_income": 0}


def family(**missouri):
    r = json.loads((ROOT / "examples/states/mo.json").read_text())
    r["missouri"].update(missouri)
    return r


def w2(owner, employer, wages, tax=0, state="MO", **more):
    base = min(wages, 176100)
    return {"owner": owner, "employer": employer, "box1": wages, "box2": 0, "box3": base, "box4": round(base * .062, 2), "box5": wages,
            "box6": round(wages * .0145 + max(0, wages - 200000) * .009, 2), "state": [{"state": state, "wages": wages, "tax": tax}], **more}


def pair(a=0, b=0, births=(), **missouri):
    """A couple with wages of a and b, and no gifts or interest."""
    r = family(**missouri)
    kid = r["dependents"][0]
    r.update(dependents=[dict(kid, first=n, birth_date=d) for n, d in zip(("Ana", "Leo", "Rosa", "Max"), births)], interest=[], qbi_loss_carryforward=0, itemized_deductions={},
             w2s=[w2("taxpayer", "Example Books", a)] * bool(a) + [w2("spouse", "Sample Diner", b)] * bool(b))
    return r


def parent(births=(), wages=0, status="hoh", **missouri):
    r = pair(wages, births=births, **missouri)
    del r["spouse"]
    r["filing_status"] = status
    if status == "qss":
        r["spouse_death_year"] = 2024
    return r


def single(wages=0, tax=0, **missouri):
    r = parent([], wages, "single", **missouri)
    if wages:
        r["w2s"][0]["state"][0]["tax"] = tax
    return r


def everything(r):
    x = engine.compute(copy.deepcopy(r))
    if x["state_stops"]:
        raise AssertionError(x["state_stops"])
    return x


def missouri(r):
    return everything(r)["states"]["MO"]


def sheet(r, form, *keys):
    S = missouri(r)["V"].get(form) or {}
    return [S.get(k, 0) for k in keys]


def lines(r, *keys):
    return sheet(r, MAIN, *keys)


def notes(r):
    return " ".join(everything(r)["notes"])


def born(r, day, *people):
    for who in people or ("taxpayer",):
        r[who]["birth_date"] = day
    return r


def older(r, *people):
    return born(r, "1950-04-12", *people)


def pension(r, amount, owner="taxpayer", kind="private", code="7", **more):
    r["retirement_income"].append({"payer": "Example Pension", "owner": owner, "kind": "pension", "code": code, "box1": amount, "box2a": amount, "federal_withheld": 0, "missouri_kind": kind, **more})
    return r


def ira(r, amount, owner="taxpayer", code="7", **more):
    r["retirement_income"].append({"payer": "Example IRA", "owner": owner, "kind": "ira", "code": code, "box1": amount, "nondeductible_contributions": False, "converted_to_roth": False, "federal_withheld": 0, **more})
    return r


def benefits(r, amount, owner="taxpayer", kind="social_security", **more):
    r["ssa_1099"].append({"owner": owner, "box5": amount, "includes_earlier_years": False, "federal_withheld": 0, "missouri_kind": kind, **more})
    return r


def sale(r, gain, owner="taxpayer", term="long"):
    r["sales"].append({"broker": "Example Brokerage", "owner": owner, "term": term, "proceeds": 500000 + gain, "cost": 500000, "on_1099b": True, "basis_reported_to_irs": True})
    return r


def business(r, owner, gross, expenses=0):
    x = json.loads((ROOT / "examples/reseller.json").read_text())["businesses"][0]
    x.update(owner=owner, what="Bookkeeping", gross_receipts=gross, returns=0, expenses={"supplies": expenses} if expenses else {}, other_expenses=[], inventory=None, vehicle=None, home_office=None)
    r["businesses"].append({k: v for k, v in x.items() if v is not None})
    r["missouri"].setdefault("business_all_in_missouri", True)
    return r


def interest(r, amount, owner="taxpayer", **more):
    r["interest"].append({"payer": "Example Bank", "owner": owner, "amount": amount, **more})
    return r


def flat(rent=5000, kind="apartment", **more):
    """One rental for the property tax credit."""
    return {"street": "100 Example Street", "city": "Columbia", "state": "MO", "zip": "65201", "landlord": {"name": "Sample Homes", "street": "5 Example Plaza", "city": "Columbia", "state": "MO", "zip": "65203", "phone": "555-555-0111"},
            "from": "2025-01-01", "to": "2025-12-31", "paid": rent, "kind": kind, "landlord_pays_property_tax": True, "others_sharing": 0, "landlord_is_family": False, **more}


def home(tax=1000, whole_year=True, **more):
    return {"tax": tax, "all_year": whole_year, "needs_form_948": False, **more}


def credit(**more):
    return {**NO_MONEY, "home": {}, "rentals": [], **more}


class Case(unittest.TestCase):
    def stops(self, r, *words):
        said = engine.compute(copy.deepcopy(r))["state_stops"].get("MO", "")
        for word in words or ("",):
            self.assertIn(word, said)
        self.assertTrue(said)

    def asks(self, r, *words):
        with self.assertRaises(engine.InputError) as e:
            engine.compute(copy.deepcopy(r))
        for word in words:
            self.assertIn(word, str(e.exception))


class Tax(Case):
    def test_chart_edges(self):
        """Booklet page 21. 1,338 is 25 over 1,313, and 2% of that is 0.50. 7,878: 144 + 52.52. 9,191: 197 + 59.085."""
        from states.mo import tax_on
        for income, tax in ((0, 0), (1313, 0), (1314, 0), (1337, 0), (1338, 1), (2626, 26), (2627, 26), (3939, 59), (3940, 59), (5252, 98), (5253, 98), (6565, 144), (6566, 144), (7878, 197), (7879, 197), (9191, 256), (9192, 256), (9202, 257)):
            self.assertEqual(tax_on(income, DATA), tax, income)

    def test_printed_examples(self):
        """Examples A and B on page 21, and the 88,500 example in Form MO-2210's instructions."""
        from states.mo import tax_on
        self.assertEqual([tax_on(n, DATA) for n in (3090, 12000, 88500)], [38, 388, 3984])

    def test_single(self):
        """Federal tax on 34,250 is 3,875, and 25% is 968.75. 50,000 - 15,750 - 969 = 33,281. 256 + 4.7% of 24,090 = 1,388.23."""
        self.assertEqual(lines(single(50000), "1Y", "3Y", "5Y", "6", "7Y", "9", "10", "11", "12", "13", "14", "25", "26", "27Y", "29Y", "30Y", "32Y", "33Y", "35Y", "36", "54", "56"),
                         [50000, 50000, 50000, 50000, "100%", 3875, 0, 3875, "25%", 969, 15750, 16719, 33281, 33281, 33281, 1388, "100%", 1388, 1388, 1388, 1388, 1388])

    def test_couple(self):
        """The example. Joint interest of 102.43 is half each, and the Treasury part comes off. 36,031 / 60,062 is 60%.
        28,562 x 60% = 17,137.20 and x 40% = 11,424.80. Tax is 256 + 373.46 and 256 + 105.00."""
        r = family()
        self.assertEqual(lines(r, "1Y", "1S", "4Y", "4S", "5Y", "5S", "6", "7Y", "7S", "13", "14", "25", "26", "27Y", "27S", "30Y", "30S", "36"),
                         [36051, 24051, 20, 20, 36031, 24031, 60062, "60%", "40%", 0, 31500, 31500, 28562, 17137, 11425, 629, 361, 990])
        self.assertEqual(sheet(r, ONE, "8Y", "8S", "19Y", "19S"), [20, 20, 20, 20])

    def test_couple_credit_and_refund(self):
        """The federal earned income credit is 907, from the IRS table. 20% is 181.40. 1,300 withheld + 181 - 990."""
        r = family()
        self.assertEqual(sheet(r, WFTC, "5", "6", "7", "8", "9", "10"), [907, 181, 990, 0, 990, 181])
        self.assertEqual(lines(r, "37", "44", "45", "49", "53", "54"), [1300, 181, 1481, 491, 491, 0])

    def test_percentages(self):
        """Booklet page 7: 97.5 is written as 98, and the two add up to 100. Federal tax on 68,500 is 7,746, and 15% is 1,161.90."""
        self.assertEqual(lines(pair(97500, 2500), "7Y", "7S", "9", "13", "26", "27Y", "27S", "30Y", "30S"), ["98%", "2%", 7746, 1162, 67338, 65991, 1347, 2926, 1])
        self.assertEqual(lines(pair(84300, 15700), "7Y", "7S"), ["84%", "16%"])
        self.assertEqual(lines(pair(0, 60000), "7Y", "7S"), ["0%", "100%"])

    def test_no_income(self):
        self.assertEqual(lines(single(), "6", "26", "30Y", "36", "53", "56"), [0, 0, 0, 0, 0, 0])


class FederalTax(Case):
    def test_percentage_edges(self):
        """Booklet page 8. Federal tax: 928 at 25,000, 3,875 at 50,000, 13,455 at 100,000 and 19,067 at 125,000."""
        for wages, share, off in ((25000, "35%", 325), (25001, "25%", 232), (50000, "25%", 969), (50001, "15%", 581), (100001, "5%", 673), (125000, "5%", 953), (125001, "0%", 0)):
            self.assertEqual(lines(single(wages), "12", "13"), [share, off], wages)
        self.assertEqual(lines(single(100000), "12"), ["15%"])

    def test_most_for_one(self):
        """240,000 less a 200,000 gain is 40,000, so 25% of over 20,000 of federal tax. The most is 5,000."""
        self.assertEqual(lines(sale(single(40000), 200000), "6", "12", "13", "26"), [40000, "25%", 5000, 19250])
        self.assertEqual(lines(sale(parent(["2015-02-01"], 40000), 200000), "13"), [5000])
        self.assertEqual(lines(sale(parent(["2015-02-01"], 40000, "qss"), 250000), "13"), [5000])

    def test_most_for_a_couple(self):
        self.assertEqual(lines(sale(pair(40000), 400000), "6", "13"), [40000, 10000])

    def test_early_withdrawal_tax_counts(self):
        """Federal tax on 19,250 is 2,075. The extra 10% on 5,000 is on line 10. 25% of 2,575 is 643.75."""
        self.assertEqual(lines(ira(single(30000), 5000, code="1", early_exception=False), "9", "10", "11", "13"), [2075, 500, 2575, 644])

    def test_earned_income_credit_comes_off(self):
        """Federal tax on 2,750 is 276, and the credit is 44. 35% of 232 is 81.20. 26 + 2.5% of 43 is 27.08, and 20% of 44 is 8.80."""
        self.assertEqual(lines(single(18500), "9", "13", "26", "30Y", "44", "54"), [232, 81, 2669, 27, 9, 18])

    def test_self_employment_tax_is_left_out(self):
        r = business(single(), "taxpayer", 60000)
        F = everything(r)["federal"]["f1040"]
        self.assertEqual(lines(r, "9", "10"), [F["22"], 0])
        self.assertGreater(F["24"], F["22"])


class Deductions(Case):
    def test_standard(self):
        """Page 8: 15,750, 31,500 and 23,625, with 2,000 or 1,600 more for each one who is 65 or older or blind."""
        for r, n in ((single(60000), 15750), (older(single(60000)), 17750), (pair(60000), 31500), (older(pair(60000), "taxpayer", "spouse"), 34700), (parent(["2015-02-01"], 60000), 23625), (older(parent(["2015-02-01"], 60000)), 25625),
                     (parent(["2015-02-01"], 60000, "qss"), 31500), (older(parent(["2015-02-01"], 60000, "qss")), 33100)):
            self.assertEqual(lines(r, "14"), [n])
        r = single(60000)
        r["taxpayer"]["blind"] = True
        self.assertEqual(lines(r, "14"), [17750])

    def test_the_new_federal_deductions_do_not_count(self):
        """The federal 6,000 for seniors is on line 13b of Form 1040, not in the standard deduction."""
        r = older(single(60000))
        self.assertGreater(everything(r)["federal"]["f1040"]["13b"], 0)
        self.assertEqual(lines(r, "14", "25"), [17750, 17750 + lines(r, "13")[0]])

    def test_someone_elses_dependent(self):
        """Pay of 5,000 + 450. The status box is "claimed as a dependent". On a joint return it stays married filing combined (page 6)."""
        r = single(5000)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(lines(r, "14", "26"), [5450, 0])
        self.assertEqual(missouri(r)["status"], "claimed")
        r = pair(20000)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.assertEqual((lines(r, "14"), missouri(r)["status"]), ([20450], "mfj"))

    def test_head_of_household_and_surviving_spouse(self):
        for r, n in ((parent(["2015-02-01"], 60000), 1400), (parent(["2015-02-01"], 60000, "qss"), 1400), (single(60000), 0), (pair(60000), 0)):
            self.assertEqual(lines(r, "15"), [n])

    def itemizer(self, wages=120000, state=5000, city=1200, **more):
        r = single(wages, state)
        r["w2s"][0]["state"][0]["local_tax"] = city
        r["itemized_deductions"] = {"real_estate_tax": 4000, "mortgage_interest": 12000, "mortgage_within_limits": True, "charity_cash": 2000, **more}
        return r

    def test_itemized(self):
        """24,200 federal + 7,440 Social Security + 1,740 Medicare = 33,380. State tax is 6,200 less 1,200 of earnings tax."""
        r = self.itemizer()
        self.assertEqual(sheet(r, TWO, "1", "2", "3", "6", "7", "8", "9", "10", "11", "12"), [24200, 7440, 0, 1740, 0, 33380, 6200, 1200, 5000, 28380])
        self.assertEqual(lines(r, "14"), [28380])

    def test_standard_can_be_better(self):
        """16,000 of federal deductions, half of it state tax. 8,000 is less than 15,750."""
        r = pension(single(), 90000, missouri_withheld=8000)
        r["itemized_deductions"] = {"mortgage_interest": 8000, "mortgage_within_limits": True}
        self.assertTrue(everything(r)["federal"]["itemized"])
        self.assertEqual((lines(r, "14"), sheet(r, TWO, "12")), ([15750], [0]))

    def test_payroll_tax_limits(self):
        """Two jobs withheld 13,640 of Social Security tax, and 10,918 is the most. Medicare: 3,190 + 180 of additional tax."""
        r = self.itemizer(120000)
        r["w2s"].append(w2("taxpayer", "Sample Diner", 100000))
        self.assertEqual(sheet(r, TWO, "2", "6"), [10918, 3370])

    def test_withheld_additional_medicare(self):
        """One job of 220,000: box 6 is 3,190 + 180. The 180 is on line 7 of Form 8959 and on line 22, so it counts once."""
        self.assertEqual(sheet(self.itemizer(220000), TWO, "2", "6"), [10918, 3370])

    def test_self_employment_tax(self):
        """50,000 x 92.35% x 15.3% is 7,064.78. Half is 3,533, and that already came off federal income."""
        r = self.itemizer(20000)
        business(r, "taxpayer", 50000)
        self.assertEqual(sheet(r, TWO, "2", "7"), [1240, 3532])

    def test_state_and_local_tax_over_the_federal_limit(self):
        """30,000 of 45,000 is 67%, and 67% of 40,000 is 26,800."""
        r = self.itemizer(220000, 30000, 0, real_estate_tax=15000)
        self.assertEqual(sheet(r, NET, "1", "2", "3", "4", "5", "6", "7"), [45000, 30000, 0, 30000, "67%", 40000, 26800])
        self.assertEqual(sheet(r, TWO, "9", "10", "11"), [0, 0, 26800])

    def test_at_the_limit(self):
        self.assertEqual(sheet(self.itemizer(220000, 30000, 0, real_estate_tax=10000), TWO, "9", "11"), [30000, 30000])

    def test_sales_tax_is_not_income_tax(self):
        r = self.itemizer(120000, 0, 0, sales_tax=3000)
        self.assertEqual(sheet(r, TWO, "1", "9", "11"), [21000, 0, 0])

    def test_railroad_worker(self):
        r = self.itemizer()
        r["missouri"]["railroad_tax"] = {"taxpayer": {"tier_1": 9000, "tier_2": 7000, "medicare": 100}}
        self.assertEqual(sheet(r, TWO, "2", "4", "6"), [7440, 3478 + 6409, 1840])      # 10,918 is the most for Social Security and Tier 1 together

    def test_itemizing_on_both_returns_could_be_cheaper(self):
        """15,000 is 750 under the federal standard deduction. Missouri would add 9,300 + 2,175 of payroll tax: 10,725 more at 4.7% is 504."""
        r = single(150000)
        r["itemized_deductions"] = {"real_estate_tax": 3000, "mortgage_interest": 12000, "mortgage_within_limits": True}
        self.assertEqual(lines(r, "14"), [15750])
        self.assertIn("lower Missouri tax by about $504", notes(r))
        self.assertIn("$750", notes(r))
        self.assertNotIn("lower Missouri tax", notes(single(150000)))

    def test_long_term_care(self):
        """Worksheet on page 8. With medical costs of 16,000, 10,000 of it over the floor, and 7,000 for the policy: F is 10,000 - 9,000."""
        self.assertEqual(lines(single(80000, long_term_care_premiums=3000), "16"), [3000])
        r = single(80000, long_term_care_premiums=7000)
        r["itemized_deductions"] = {"medical_expenses": 16000, "mortgage_interest": 12000, "mortgage_within_limits": True}
        self.asks(r, "long_term_care_in_medical_expenses")
        r["missouri"]["long_term_care_in_medical_expenses"] = 7000
        self.assertEqual(sheet(r, CARE, "A", "B", "C", "D", "E", "F", "G", "H"), [7000, 10000, 16000, 7000, 9000, 1000, 6000, 6000])
        self.assertEqual(lines(r, "16"), [6000])

    def test_health_care_sharing(self):
        self.assertEqual(lines(single(80000, health_care_sharing=2400), "17"), [2400])


class Adjustments(Case):
    def test_other_states_bonds(self):
        r = single(50000)
        r["tax_exempt_interest"] = [{"payer": "Example Fund", "amount": 600, "private_activity": 0, "missouri_exempt": 200}]
        self.assertEqual((sheet(r, ONE, "1Y", "7Y"), lines(r, "2Y", "3Y", "5Y")), ([400, 400], [400, 50400, 50400]))

    def test_us_interest(self):
        r = interest(single(50000), 900, us_treasury=500)
        r["dividends"] = [{"payer": "Example Fund", "owner": "taxpayer", "ordinary": 300, "qualified": 0, "capital_gain_distributions": 0}]
        self.asks(r, "us_government_dividends")
        r["missouri"]["us_government_dividends"] = 100
        self.assertEqual(sheet(r, ONE, "8Y"), [600])

    def test_state_refund(self):
        r = single(50000)
        r["state_refund"] = {"amount": 500, "itemized_last_year": True, "deducted_income_tax_last_year": True, "unusual": False, "line_5a": 5000, "line_5d": 8000, "line_5e": 8000, "line_17": 20000, "filing_status_last_year": "single", "age_or_blind_boxes_last_year": 0}
        self.assertEqual((sheet(r, ONE, "9Y"), lines(r, "1Y", "5Y")), ([500], [50500, 50000]))

    def test_military(self):
        """Combat pay is on MO-A line 11. The rest comes off on lines 18 and 19 of Form MO-1040."""
        r = single(50000, military_pay={"taxpayer": {"active": 20000, "reserve": 3000, "combat": 2000}})
        self.assertEqual((sheet(r, ONE, "11Y"), lines(r, "6", "18", "19")), ([2000], [48000, 20000, 3000]))
        self.asks(single(20000, military_pay={"taxpayer": {"active": 20000, "reserve": 3000}}), "military_pay is more than")
        self.asks(single(20000, military_pay={"taxpayer": 5000}), "active")

    def test_savings(self):
        """8,000 each for a 529 plan, and 8,000 each for an ABLE account."""
        r = pair(60000, 60000, college_savings={"taxpayer": 12000, "spouse": 500}, able_contributions={"spouse": 9000})
        self.assertEqual(sheet(r, ONE, "12Y", "12S", "15Y", "15S"), [8000, 500, 0, 8000])
        self.assertIn("$4,000", notes(r))

    def test_business(self):
        """20% of 50,000 - 10,000. A year with a loss gives nothing."""
        r = business(business(single(), "taxpayer", 50000), "taxpayer", 5000, 15000)
        r["businesses"][1]["what"] = "Photography"
        self.assertEqual((sheet(r, BUSINESS, "1Y", "5Y", "6Y"), sheet(r, ONE, "17Y")), ([40000, 40000, 8000], [8000]))
        self.assertEqual(sheet(business(single(40000), "taxpayer", 5000, 15000), ONE, "17Y"), [0])
        self.stops(business(single(business_all_in_missouri=False), "taxpayer", 50000), "outside Missouri")

    def test_capital_gain(self):
        self.assertEqual(sheet(sale(single(50000), 5000), ONE, "18Y"), [5000])
        self.assertEqual(lines(sale(single(50000), -5000), "1Y", "4Y", "6"), [47000, 0, 47000])

    def test_capital_gain_of_a_couple(self):
        """The state's own example: a 15,000 gain and a 5,000 loss are 10,000 on line 7a, and all of it goes to the one with the gain."""
        r = sale(sale(pair(50000, 50000), -5000), 15000, "spouse")
        self.assertEqual((lines(r, "1Y", "1S"), sheet(r, ONE, "18Y", "18S")), ([45000, 65000], [0, 10000]))
        r = sale(sale(pair(50000, 50000), 5000), 15000, "spouse")
        self.assertEqual(sheet(r, ONE, "18Y", "18S"), [5000, 15000])

    def test_losses_of_a_couple(self):
        """The federal limit of 3,000 is split by each one's losses: 8,000 and 4,000."""
        self.assertEqual(lines(sale(sale(pair(50000, 50000), -8000), -4000, "spouse"), "1Y", "1S"), [48000, 49000])

    def test_income_below_zero(self):
        """Booklet page 6: a loss for one spouse gives the whole joint amount to the other, and a joint loss is zero for both."""
        self.assertEqual(lines(business(pair(0, 100000), "taxpayer", 10000, 20000), "1Y", "1S", "7Y", "7S"), [0, 90000, "0%", "100%"])
        self.assertEqual(lines(business(pair(0, 20000), "taxpayer", 10000, 60000), "1Y", "1S", "6"), [0, 0, 0])
        self.assertEqual(lines(business(single(20000), "taxpayer", 10000, 60000), "1Y", "6"), [0, 0])

    def test_owner_is_needed_for_a_couple(self):
        r = interest(pair(50000, 50000), 500, None)
        self.asks(r, "interest #1", "owner")

    def test_health_insurance(self):
        """85% of the benefits are taxed. 2,220 x 85% = 1,887, and 1,200 paid another way."""
        r = benefits(older(single(60000, health_insurance={"taxpayer": {"from_social_security": 2220, "other": 1200}})), 20000)
        self.assertEqual(sheet(r, HEALTH, "1", "2", "3", "4Y", "5Y", "6Y", "7Y", "8", "9Y", "16", "17Y"), [20000, 17000, "85%", 2220, 1887, 1200, 3087, 3087, "100%", 3087, 3087])
        self.assertEqual(sheet(r, ONE, "13Y"), [3087])

    def test_health_insurance_of_a_couple(self):
        r = pair(60000, 30000, health_insurance={"taxpayer": {"other": 3000}, "spouse": {"other": 1000}})
        self.assertEqual(sheet(r, HEALTH, "8", "9Y", "9S", "17Y", "17S"), [4000, "75%", "25%", 3000, 1000])

    def test_health_insurance_already_deducted(self):
        """10,000 of 16,000 is 62.5%, so 63%. 63% of 5,000 is 3,150, and 1,850 is left."""
        r = single(80000, health_insurance={"taxpayer": {"other": 5000}})
        r["itemized_deductions"] = {"medical_expenses": 16000, "mortgage_interest": 12000, "mortgage_within_limits": True}
        self.asks(r, "health_insurance_in_medical_expenses")
        r["missouri"]["health_insurance_in_medical_expenses"] = True
        self.assertEqual(sheet(r, HEALTH, "8", "10", "11", "12", "13", "14", "16", "17Y"), [5000, 16000, 10000, "63%", 3150, 1850, 1850, 1850])
        r["missouri"]["health_insurance_in_medical_expenses"] = False
        self.assertEqual(sheet(r, HEALTH, "13", "17Y"), [0, 5000])

    def test_health_insurance_stops_at_federal_taxable_income(self):
        """18,000 - 15,750 is 2,250."""
        self.assertEqual(sheet(single(18000, health_insurance={"taxpayer": {"other": 5000}}), HEALTH, "15", "16", "17Y"), [2250, 2250, 2250])


class Retirement(Case):
    def test_public_pension(self):
        """50,000 counts up to 47,633, less the 17,000 of Social Security that also comes off."""
        r = benefits(pension(older(single()), 50000, kind="public"), 20000)
        self.assertEqual(sheet(r, PUBLIC, "1Y", "2Y", "3Y", "4Y", "5"), [50000, 47633, 17000, 30633, 30633])
        self.assertEqual((sheet(r, BENEFITS, "1Y", "3Y", "4"), sheet(r, ALL, "Total"), lines(r, "8")), ([17000, 17000, 17000], [47633], [47633]))

    def test_each_spouse_has_a_public_limit(self):
        r = pension(pension(older(pair(), "taxpayer", "spouse"), 60000, kind="public"), 30000, "spouse", "public")
        self.assertEqual(sheet(r, PUBLIC, "4Y", "4S", "5"), [47633, 30000, 77633])

    def test_private_pension(self):
        """28,000 is 3,000 over 25,000, so 6,000 - 3,000. A couple's limit is 32,000. Head of household and surviving spouse use 25,000."""
        r = ira(pension(older(single(14000, property_tax_credit={})), 10000), 4000)
        self.assertEqual(sheet(r, PRIVATE_PLANS, "1", "2", "3", "4", "5", "6Y", "7Y", "8", "9"), [28000, 0, 28000, 25000, 3000, 14000, 6000, 6000, 3000])
        self.assertEqual(sheet(ira(ira(pair(26000), 4000), 7000, "spouse"), PRIVATE_PLANS, "4", "5", "7Y", "7S", "8", "9"), [32000, 5000, 4000, 6000, 10000, 5000])
        self.assertEqual(sheet(ira(parent(["2015-02-01"], 21000), 6000), PRIVATE_PLANS, "4", "9"), [25000, 4000])
        self.assertEqual(sheet(ira(parent(["2015-02-01"], 21000, "qss"), 6000), PRIVATE_PLANS, "4", "9"), [25000, 4000])
        self.assertEqual(lines(ira(single(25000), 6000), "8"), [0])

    def test_social_security_age(self):
        """62 by December 31. Disability benefits count at any age, and survivor benefits don't."""
        for day, kind, n in (("1963-12-31", "social_security", 8500), ("1964-01-01", "social_security", 0), ("1964-01-01", "survivor", 0), ("1980-01-01", "disability", 8500)):
            self.assertEqual(lines(benefits(born(single(60000), day), 10000, kind=kind), "8"), [n], (day, kind))

    def test_disability_line(self):
        self.assertEqual(sheet(benefits(born(single(60000), "1980-01-01"), 10000, kind="disability"), BENEFITS, "1Y", "2Y", "3Y"), [0, 8500, 8500])

    def test_military_and_railroad(self):
        """Both come off before Missouri adjusted gross income. Railroad benefits aren't taxed at any age."""
        r = pension(pension(single(20000), 15000, kind="military"), 9000, kind="railroad")
        self.assertEqual((sheet(r, ONE, "10Y", "11Y"), lines(r, "6", "8")), ([15000, 9000], [20000, 0]))
        r = benefits(born(single(60000), "1970-01-01"), 10000, kind="railroad")
        self.assertEqual((sheet(r, ONE, "11Y"), lines(r, "6", "8")), ([8500], [60000, 0]))

    def test_railroad_benefits_come_off_once(self):
        """Line 6 doesn't have them any more, so Section B line 2 leaves them out: 40,000 - 0 is 15,000 over."""
        r = ira(benefits(born(single(36000), "1970-01-01"), 10000, kind="railroad"), 4000)
        self.assertEqual(sheet(r, PRIVATE_PLANS, "1", "2", "5"), [40000, 0, 15000])

    def test_born_on_january_1(self):
        """Federal law counts January 1, 1961 as 65, and the box on page 1 follows the federal return (booklet page 6)."""
        for day, box in (("1961-01-01", "65Y"), ("1961-01-02", "62Y"), ("1963-12-31", "62Y"), ("1964-01-01", None)):
            r = born(single(60000), day)
            x = everything(r)
            v = STATES["MO"].page_one(r, x["federal"], x["states"]["MO"], {})
            self.assertEqual([k for k in ("62Y", "65Y") if v[k]], [box] * bool(box), day)

    def test_kinds_are_asked(self):
        self.asks(pension(single(20000), 5000, kind=None), "missouri_kind", "public")
        self.asks(benefits(single(20000), 5000, kind=None), "missouri_kind", "survivor")


class WorkingFamily(Case):
    def test_investment_limit(self):
        """Form MO-WFTC line 3: more than 4,400. Tax-exempt interest counts."""
        self.assertGreater(lines(interest(parent(["2015-02-01"], 40000), 4400), "44")[0], 0)
        self.assertEqual(lines(interest(parent(["2015-02-01"], 40000), 4401), "44"), [0])
        r = interest(parent(["2015-02-01"], 40000), 4400)
        r["tax_exempt_interest"] = [{"payer": "Example Fund", "amount": 1, "private_activity": 0, "missouri_exempt": 1}]
        self.assertEqual(lines(r, "44"), [0])

    def test_it_only_lowers_tax(self):
        """22,000 is under the deductions, so there's no tax and nothing to pay out."""
        r = parent(["2015-02-01"], 22000)
        self.assertGreater(everything(r)["federal"]["f1040"]["27a"], 0)
        self.assertEqual(lines(r, "36", "44", "53"), [0, 0, 0])


class PropertyTax(Case):
    def renter(self, income=15000, **more):
        return benefits(older(single(property_tax_credit=credit(**more))), income)

    def test_gains_are_pointed_out(self):
        """Nothing official adds the gain back to household income, so the packet has to say it isn't there."""
        r = benefits(older(single(property_tax_credit=credit(home=home(1000)))), 15000)
        self.assertNotIn("capital gains in household income", notes(r))
        sale(r, 3000)
        self.assertEqual(sheet(r, "Form MO-PTS", "1"), [0])
        self.assertIn("capital gains in household income", notes(r))

    def test_every_row_of_the_printed_chart(self):
        """Booklet pages 50 to 52. FIRST is the 1,076 to 1,100 column. Each column to the right is 25 less, until the chart goes blank."""
        from states.mo import chart
        first = [1078, 1069, 1059, 1049, 1039, 1028, 1016, 1005, 993, 980, 968, 954, 941, 927, 913, 898, 883, 868, 852, 836, 819, 802, 785, 767, 749, 731, 712, 693, 673, 653, 633, 613, 591, 570, 548, 526, 504, 481, 457, 434,
                 410, 385, 361, 335, 310, 284, 258, 231, 204, 177, 149, 121, 95]
        for i, n in enumerate(first):
            low, high = 14301 + 300 * i, min(30000, 14600 + 300 * i)
            for j in range(44):
                for income in (low, high):
                    for tax in (1100 - 25 * j, 1076 - 25 * j):
                        self.assertEqual(chart(income, tax, DATA), max(0, n - 25 * j), (income, tax))
        self.assertEqual((chart(14300, 437, DATA), chart(0, 1100, DATA)), (437, 1100))

    def test_printed_chart_examples(self):
        from states.mo import chart
        self.assertEqual((chart(23980, 525, DATA), chart(19360, 225, DATA)), (16, 8))

    def test_booklet_example(self):
        """Page 19: three months in her own home with 100 of tax, and 4,000 of rent. 850 goes in the chart. At 15,000 of income that's 809."""
        r = self.renter(home=home(100, False), rentals=[flat(4000)])
        self.assertEqual(sheet(r, CRP, "6 1", "7 1", "8 1", "9 1"), [4000, "100%", 4000, 800])
        self.assertEqual(sheet(r, PTS, "1", "2", "8", "9", "10", "11", "12", "13", "14"), [0, 15000, 15000, 0, 15000, 100, 750, 850, 809])
        self.assertEqual(lines(r, "43", "45", "49", "53"), [809, 809, 809, 809])

    def test_couple(self):
        """A renter's 18,000 is 16,000, and 750 gives 678. An owner's is 14,000, so the whole 1,000 comes back."""
        r = benefits(older(pair(property_tax_credit=credit(rentals=[flat(5000)], lived_apart_all_year=False))), 18000)
        self.assertEqual(sheet(r, PTS, "9", "10", "12", "14"), [2000, 16000, 750, 678])
        r["missouri"]["property_tax_credit"].update(rentals=[], home=home(1000))
        self.assertEqual(sheet(r, PTS, "9", "10", "11", "14"), [4000, 14000, 1000, 1000])

    def test_limits(self):
        """27,200 for a renter: 1,088 - 337 columns down gives 11. 30,000 for someone who owned all year: 95."""
        self.assertEqual(lines(self.renter(27200, rentals=[flat()]), "43"), [11])
        r = self.renter(27201, rentals=[flat()])
        self.assertEqual(lines(r, "43"), [0])
        self.assertIn("$27,200", notes(r))
        self.assertEqual(lines(self.renter(30000, home=home(1500)), "43"), [95])
        self.assertEqual(lines(benefits(older(single()), 30001), "43"), [0])

    def test_heads_of_household_get_no_deduction(self):
        r = parent(["2015-02-01"], property_tax_credit=credit(home=home(1000)))
        self.assertEqual(sheet(benefits(older(r), 14300), PTS, "9", "10", "14"), [0, 14300, 1000])

    def test_income_that_is_not_taxed_counts(self):
        """Wages 2,000, a military pension of 3,000, Treasury interest 100, exempt bonds 50, and railroad retirement 1,000 with 200 of cost."""
        r = older(single(2000, property_tax_credit=credit(home=home(900), veterans_benefits=600, public_assistance=700, other_untaxed_income=800)))
        pension(pension(interest(r, 100, us_treasury=100), 3000, kind="military"), 1000, kind="railroad")
        r["retirement_income"][1]["box2a"] = 800
        r["tax_exempt_interest"] = [{"payer": "Example Fund", "amount": 50, "private_activity": 0, "missouri_exempt": 50}]
        benefits(r, 1500)
        self.assertEqual(sheet(r, PTS, "1", "2", "3", "4", "5", "6", "7", "8"), [2000, 1500, 3950, 1000, 600, 700, 0, 9750])

    def test_disabled_by_military_service(self):
        """Their veterans benefits don't count. For someone disabled another way they do."""
        for how, box, n in (("military_service", "B", 0), ("other", "C", 9000)):
            r = benefits(born(single(disabled={"taxpayer": how}, property_tax_credit=credit(home=home(900), veterans_benefits=9000)), "1980-01-01"), 5000, kind="disability")
            self.assertEqual((missouri(r)["qualifies"], sheet(r, PTS, "5")), (box, [n]))

    def test_survivor_from_60(self):
        r = benefits(born(single(property_tax_credit=credit(home=home(900))), "1965-12-31"), 9000, kind="survivor")
        self.assertEqual((missouri(r)["qualifies"], lines(r, "43")), ("D", [900]))
        self.assertEqual(lines(benefits(born(single(), "1966-01-01"), 9000, kind="survivor"), "43"), [0])

    def test_loss_that_is_not_from_a_business(self):
        """The five examples on page 18."""
        from states.mo import lost
        self.assertEqual([lost(*x) for x in ((-5000, 2000), (-5000, 7000), (5000, 3000))], [0, 2000, 3000])
        r = sale(self.renter(15000, home=home(900)), -4000)
        interest(r, 5000)
        self.assertEqual(sheet(r, PTS, "1", "7", "8"), [2000, 3000, 20000])

    def test_rent_shares(self):
        """6,000 x 33% = 1,980, and 20% is 396. A nursing home is 45%. Meals make a hotel 50%."""
        for x, share, n in ((flat(6000, others_sharing=2), "33%", 396), (flat(6000, "nursing_home"), "45%", 540), (flat(6000, "hotel", meals_included=True), "50%", 600), (flat(3000, "hotel", meals_included=False), "100%", 600), (flat(6000, "boarding_home"), "50%", 600)):
            self.assertEqual(sheet(self.renter(14000, rentals=[x]), CRP, "7 1", "9 1"), [share, n])

    def test_low_income_housing(self):
        """Rent counts up to 40% of income: 3,200 of 8,000."""
        self.assertEqual(sheet(self.renter(8000, rentals=[flat(6000, "low_income")]), CRP, "6 1", "9 1"), [3200, 640])

    def test_no_credit_where_no_property_tax_is_paid(self):
        r = self.renter(14000, rentals=[flat(landlord_pays_property_tax=False)])
        self.assertEqual(lines(r, "43"), [0])

    def test_who_is_asked(self):
        self.asks(benefits(older(single()), 15000), "property_tax_credit")
        self.assertEqual(lines(benefits(single(), 15000), "43"), [0])               # nobody qualifies
        self.assertEqual(lines(older(single(60000)), "43"), [0])                      # too much income
        self.assertEqual(lines(benefits(older(single(property_tax_credit={})), 15000), "43"), [0])

    def test_couple_who_lived_apart(self):
        """They can each file Form MO-PTC on their own, so this return still works."""
        r = benefits(older(pair(property_tax_credit=credit(home=home(900), lived_apart_all_year=True))), 18000)
        self.assertEqual(lines(r, "43"), [0])
        self.assertIn("MO-PTC", notes(r))

    def test_it_comes_before_the_working_family_credit(self):
        """MO-WFTC line 8 takes line 43 off the tax first."""
        r = older(single(18500, property_tax_credit=credit(home=home(1000))))
        got = sheet(r, WFTC, "7", "8", "9", "10")
        self.assertEqual(got[1:], [lines(r, "43")[0], 0, 0] if got != [0] * 4 else [0] * 3)


class Payments(Case):
    def test_payments(self):
        r = single(50000, 1000, credit_from_last_year=50, extension_payment=75)
        r["estimated_payments"]["missouri"] = 200
        self.assertEqual(lines(r, "37", "38", "41", "45", "54"), [1000, 250, 75, 1325, 63])

    def test_penalty_note(self):
        """1,388 of tax. Withholding of 888 leaves 500, and 90% is 1,249."""
        self.assertIn("MO-2210", notes(single(50000, 888)))
        self.assertNotIn("MO-2210", notes(single(50000, 889)))


class Stops(Case):
    def test_flags(self):
        for key in ("taxed_by_another_state", "other_adjustments", "other_credits"):
            self.stops(single(50000, **{key: True}))
            r = single(50000)
            del r["missouri"][key]
            self.asks(r, key)

    def test_other_state_wages(self):
        r = single(50000)
        r["w2s"][0]["state"][0]["state"] = "KS"
        self.stops(r, "KS")

    def test_questions(self):
        for key in ("county", "disabled", "military_pay", "college_savings", "able_contributions", "health_insurance", "long_term_care_premiums", "health_care_sharing", "credit_from_last_year"):
            r = single(50000)
            del r["missouri"][key]
            self.asks(r, f"missouri.{key}")

    def test_part_year(self):
        r = single(50000)
        r["states"][0]["residency"] = "part_year"
        self.stops(r)


class Packet(unittest.TestCase):
    def setUp(self):
        if setup_state.ready(2025, "MO"):
            self.skipTest("MO forms not downloaded")

    def pages(self, r):
        x = everything(r)
        pdf = packet.build(r, x, prepare.clean_private(PRIVATE, x["federal"]["deps"]), lambda key: setup_state.folder(2025, key), date(2026, 3, 1))
        pages = [" ".join(p.extract_text().split()) for p in PdfReader(BytesIO(pdf)).pages]
        return pages[next(i for i, t in enumerate(pages) if "How to file your Missouri return" in t):]

    def test_where_it_goes(self):
        """Page 4 has the addresses for a refund and for a balance due, and page 17 the one for the property tax credit."""
        renter = benefits(older(single(property_tax_credit=credit(rentals=[flat()]))), 14000)
        for r, box in ((family(), "65105-0500"), (single(50000), "65105-0329"), (renter, "65105-2800")):
            self.assertIn(box, self.pages(r)[0])

    def test_no_staples(self):
        t = self.pages(family())[0]
        self.assertIn("Don't staple", t)
        self.assertIn("MO-1040, page 5", t)

    def test_forms(self):
        r = benefits(older(single(18500, property_tax_credit=credit(rentals=[flat(), flat(2000)]))), 5000)
        t = " ".join(self.pages(r))
        self.assertEqual(t.count("2025 Certification of Rent Paid"), 2)
        self.assertIn("2025 Property Tax Credit Schedule", t)
        self.assertIn("Form 5674", t)
        self.assertIn("Fill in Form 5695", self.pages(single(60000, health_insurance={"taxpayer": {"other": 100}}))[0])

    def test_middle_initial_and_children(self):
        t = " ".join(self.pages(family()))
        self.assertIn("2025 Missouri Working Family Tax Credit", t)
        self.assertIn("Ana Sample", t)


if __name__ == "__main__":
    unittest.main()
