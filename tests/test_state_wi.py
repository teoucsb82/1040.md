"""Wisconsin. The expected numbers come from the 2025 booklet's tables and examples, or were worked out by hand from the forms."""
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
from states import STATES  # noqa: E402

DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/wisconsin.json").read_text())


class Tables(unittest.TestCase):
    """Rows from all over the printed tables: both ends, both sides of a rate change, and the odd first and last rows."""

    def test_tax(self):
        from states.wi import tax
        for income, single, joint in ((0, 0, 0), (19, 0, 0), (20, 1, 1), (39, 1, 1), (40, 2, 2), (99, 2, 2), (100, 5, 5), (3050, 107, 107), (28653, 1128, 1084), (83000, 3815, 3620), (90000, 4186, 3991), (99999, 4711, 4515)):
            self.assertEqual((tax(income, "single", DATA), tax(income, "hoh", DATA), tax(income, "joint", DATA)), (single, single, joint), income)

    def test_tax_worksheet(self):
        """5,300 - 586.44 and 5,300 - 781.92 at $100,000. Then 400,000 x 7.65% = 30,600 - 8,183.76, and 500,000 x 7.65% = 38,250 - 10,911.83."""
        from states.wi import tax
        for income, status, expected in ((100000, "single", 4714), (100000, "joint", 4518), (400000, "hoh", 22416), (400000, "joint", 20418), (500000, "joint", 27338)):
            self.assertEqual(tax(income, status, DATA), expected, (income, status))

    def test_standard_deduction(self):
        from states.wi import standard_deduction
        for income, single, joint, hoh in ((-500, 13560, 25110, 17520), (0, 13560, 25110, 17520), (13390, 13560, 25110, 17520), (19500, 13536, 25110, 17475), (20000, 13476, 25110, 17362), (42500, 10776, 22234, 12297), (51999, 9696, 20454, 10270),
                                           (137000, 0, 3544, 0), (150000, 0, 973, 0), (154999, 0, 83, 0), (155000, 0, 17, 0), (155169, 0, 0, 0), (200000, 0, 0, 0)):
            self.assertEqual([standard_deduction(income, s, DATA) for s in ("single", "joint", "hoh")], [single, joint, hoh], income)

    def test_school_property_tax(self):
        from states.wi import homeowner_credit, renter_credit
        for rent, heat, none in ((0, 0, 0), (1, 1, 2), (99, 1, 2), (100, 4, 5), (3500, 85, 107), (10500, 253, 300), (12499, 299, 300), (12500, 300, 300), (90000, 300, 300)):
            self.assertEqual((renter_credit(rent, True, DATA), renter_credit(rent, False, DATA)), (heat, none), rent)
        for paid, credit in ((0, 0), (1, 2), (24, 2), (25, 5), (500, 62), (2000, 242), (2475, 299), (2500, 300), (9000, 300)):
            self.assertEqual(homeowner_credit(paid, DATA), credit, paid)

    def test_homestead(self):
        from states.wi import homestead_credit, homestead_offset
        for income, expected in ((-4000, 0), (8059, 0), (8060, 5), (8635, 56), (15305, 641), (18640, 934), (23125, 1328), (24619, 1450), (24620, 1457), (24679, 1457)):
            self.assertEqual(homestead_offset(income, DATA), expected, income)
        for left, expected in ((0, 0), (1, 10), (9, 10), (10, 12), (500, 404), (1459, 1164), (1460, 1168)):
            self.assertEqual(homestead_credit(left, DATA), expected, left)

    def test_school_districts(self):
        """421 districts, less the 10 union high school districts that have no number of their own on the list."""
        self.assertEqual(len(set(DATA["school_districts"])), 411)
        self.assertTrue({"3269", "3619", "2443", "6748", "0007"} <= set(DATA["school_districts"]))


def family(**wisconsin):
    r = json.loads((ROOT / "examples/states/wi.json").read_text())
    r["wisconsin"].update(wisconsin)
    return r


def w2(owner, employer, wages, tax=0, state="WI", **more):
    base = min(wages, 176100)
    return {"owner": owner, "employer": employer, "box1": wages, "box2": 0, "box3": base, "box4": round(base * .062, 2), "box5": wages,
            "box6": round(wages * .0145 + max(0, wages - 200000) * .009, 2), "state": [{"state": state, "wages": wages, "tax": tax}], **more}


PLAIN = {"college_savings": [], "rent": [], "use_tax": 0, "homestead": False}


def single(wages=0, **wisconsin):
    r = json.loads((ROOT / "examples/single.json").read_text())
    f = family(**PLAIN)
    r.update(address=f["address"], states=f["states"], w2s=[w2("taxpayer", "Example Books", wages)] * bool(wages), estimated_payments={"federal": 0, "wisconsin": 0}, qbi_loss_carryforward=0)
    r["wisconsin"] = {**f["wisconsin"], **wisconsin}
    return r


def pair(a=0, b=0, children=0, **wisconsin):
    """A couple with wages of a and b."""
    r = family(**PLAIN)
    r["wisconsin"].update(wisconsin)
    kid = r["dependents"][0]
    r.update(dependents=[dict(kid, first=n) for n in ("Ana", "Leo", "Rosa", "Max")[:children]], interest=[], qbi_loss_carryforward=0, w2s=[w2("taxpayer", "A", a)] * bool(a) + [w2("spouse", "B", b)] * bool(b))
    return r


def everything(r):
    x = engine.compute(copy.deepcopy(r))
    if x["state_stops"]:
        raise AssertionError(x["state_stops"])
    return x


def wisconsin(r):
    return everything(r)["states"]["WI"]


def lines(r, *keys, form="L"):
    x = wisconsin(r)[form]
    return [x.get(k, 0) for k in keys]


def born(r, day, who="taxpayer"):
    r[who]["birth_date"] = day
    return r


def pension(box1, kind="other", owner="taxpayer", **more):
    return {"owner": owner, "payer": "Example Pension Fund", "kind": "pension", "code": "7", "box1": box1, "box2a": box1, "wisconsin_kind": kind, **more}


def ira(box1, owner="taxpayer", **more):
    return {"owner": owner, "payer": "Example Funds", "kind": "ira", "code": "7", "box1": box1, "nondeductible_contributions": False, "converted_to_roth": False, **more}


def benefits(box5, owner="taxpayer"):
    return {"owner": owner, "box5": box5, "includes_earlier_years": False}


def sale(proceeds, cost, term="long"):
    return {"broker": "Example Broker", "term": term, "proceeds": proceeds, "cost": cost, "on_1099b": True, "basis_reported_to_irs": True}


def business(receipts, owner="taxpayer", **more):
    return {"owner": owner, "what": "Repairs", "code": "811490", "started_this_year": False, "cash_method": True, "materially_participates": True, "all_at_risk": True,
            "employees_or_equipment": False, "paid_contractors_600": False, "gross_receipts": receipts, **more}


CAR = {"standard_mileage_not_allowed": False, "business_miles": [1000], "in_service": "2022-01-01", "commuting_miles": 0, "other_miles": 0, "personal_use_off_duty": True, "another_vehicle": True, "has_mileage_log": True, "log_is_written": True}


def homestead(**more):
    return {"disqualified": False, "special_case": False, "disabled": [], "property_tax_bill": 0, "rent_certificates": [], "ssi_and_similar": 0, "other_pensions": 0, "scholarships_and_military": 0, "support_received": 0,
            "cash_assistance": 0, "workers_comp_and_sick_pay": 0, "other_nontaxable": 0, **more}


class Form1(unittest.TestCase):
    def test_example(self):
        """65,500 wages + 102 interest - 40 Treasury - 1,200 Edvest = 64,362. Deduction 25,110 - 19.778% of (64,250 - 28,210) = 17,982. Less 4 x 700.
        Tax on 43,550 is 685.30 + 4.4% of 23,970 = 1,740. Credits are 300 rent and 480 married couple. Use tax is 200 x 5.5%."""
        L = wisconsin(family())["L"]
        want = {"1": 65602, "3": 65602, "3w": 65500, "5": 65602, "6": 1240, "7": 64362, "8": 17982, "9": 46380, "10a_n": 4, "10a": 2800, "10c": 2800, "11": 43580, "12": 1740, "16a": 300, "18": 480, "21": 780, "22": 960, "23": 11, "27": 971,
                "28": 1880, "37": 1880, "39": 1880, "40": 909, "41": 909}
        self.assertEqual({k: L[k] for k in want}, want)
        self.assertNotIn("45", L)

    def test_single(self):
        """13,560 - 12% of (40,250 - 19,550) = 11,076. Tax on 28,250 is 513.80 + 4.4% of 13,570 = 1,111."""
        self.assertEqual(lines(single(40000), "7", "8", "9", "10c", "11", "12", "22", "43", "45"), [40000, 11076, 28924, 700, 28224, 1111, 1111, 1111, 1111])

    def test_head_of_household(self):
        """Also for a qualifying surviving spouse, who files as head of household there. 17,520 - 22.515% of (40,250 - 19,550) = 12,859."""
        for status in ("hoh", "qss"):
            r = pair(40000, children=1, **({"married_but_lived_apart": False} if status == "hoh" else {}))
            r.pop("spouse")
            r["filing_status"] = status
            self.assertEqual(lines(r, "7", "8", "10a", "11"), [40000, 12859, 1400, 25741], status)

    def test_married_but_lived_apart_stops(self):
        r = pair(40000, children=1)
        r.pop("spouse")
        r["filing_status"] = "hoh"
        with self.assertRaisesRegex(engine.InputError, "married_but_lived_apart"):
            engine.compute(copy.deepcopy(r))
        r["wisconsin"]["married_but_lived_apart"] = True
        self.assertIn("spouse", engine.compute(r)["state_stops"]["WI"])

    def test_someone_elses_dependent(self):
        """3,000 of pay + 450. No $700 exemption. Tax on 50 is $2."""
        r = single(3000)
        r["interest"] = [{"payer": "Bank", "amount": 500}]
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(lines(r, "7", "8", "9", "10a_n", "10c", "11", "12"), [3500, 3450, 50, 0, 0, 50, 2])
        r["w2s"] = [w2("taxpayer", "A", 500)]
        self.assertEqual(lines(r, "7", "8"), [1000, 1350])

    def test_65(self):
        """Born January 1, 1961 counts. The extra $250 needs the $700."""
        self.assertEqual(lines(born(single(40000), "1961-01-01"), "10a", "10b_n", "10b", "10c"), [700, 1, 250, 950])
        self.assertEqual(lines(born(single(40000), "1961-01-02"), "10b"), [0])
        r = born(born(pair(40000), "1950-01-01"), "1950-01-01", "spouse")
        self.assertEqual(lines(r, "10a", "10b_n", "10b"), [1400, 2, 500])
        r["spouse"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(lines(r, "10a", "10b_n", "10b"), [700, 1, 250])

    def test_married_couple_credit(self):
        """3% of the smaller income, up to 16,000. Active-duty pay, a business loss and an IRA deduction come off first."""
        self.assertEqual(lines(pair(40000, 10000), "18"), [300])
        self.assertEqual(lines(pair(40000, 30000), "18"), [480])
        self.assertEqual(lines(pair(40000), "18"), [0])
        self.assertEqual(lines(pair(40000, 10000, active_duty_pay={"spouse": 4000}), "18"), [180])
        r = pair(40000, 10000)
        r["businesses"] = [business(0, "spouse", expenses={"supplies": 2000})]
        self.assertEqual(lines(r, "18"), [240])
        r = pair(40000, 10000)
        r["adjustments"] = {"ira": {"taxpayer": {"traditional": 7000, "covered_by_work_plan": False}, "spouse": {"traditional": 1000, "covered_by_work_plan": False}}}
        r["retirement_savings"] = {who: {"full_time_student": False, "distributions": 0} for who in ("taxpayer", "spouse")}
        self.assertEqual(lines(r, "18"), [270])

    def test_itemized_deduction_credit(self):
        """17,000 - (13,560 - 12% of (60,250 - 19,550)) = 8,324, and 5% of that is 416. Property tax doesn't count."""
        r = single(60000, interest_not_allowed=0)
        r["itemized_deductions"] = {"mortgage_interest": 15000, "mortgage_within_limits": True, "charity_cash": 2000, "real_estate_tax": 5000}
        self.assertEqual(lines(r, "s1-2", "s1-3", "s1-5", "s1-6", "s1-7", "13"), [15000, 2000, 17000, 8676, 8324, 416])
        r["wisconsin"]["interest_not_allowed"] = 5000
        self.assertEqual(lines(r, "s1-2", "13"), [10000, 166])
        del r["wisconsin"]["interest_not_allowed"]
        with self.assertRaisesRegex(engine.InputError, "interest_not_allowed"):
            engine.compute(r)

    def test_medical_bills_with_insurance_in_them(self):
        """Schedule A line 4 is 10,000 - 3,750 = 6,250. Insurance is 40% of the bills, so 2,500 of it, and all of that was subtracted already. 3,750 + 12,000 - 10,356 = 5,394, x 5%."""
        r = single(50000, medical_insurance=4000, medical_insurance_itemized=4000, interest_not_allowed=0)
        r["itemized_deductions"] = {"medical_expenses": 10000, "mortgage_interest": 12000, "mortgage_within_limits": True}
        self.assertEqual(lines(r, "7", "8", "s1-1", "s1-5", "13"), [46000, 10356, 3750, 15750, 270])
        del r["wisconsin"]["medical_insurance_itemized"]
        with self.assertRaisesRegex(engine.InputError, "medical_insurance_itemized"):
            engine.compute(r)

    def test_school_property_tax_credit(self):
        """Rent of 3,550 with heat is 85 and 3,550 without is 107. Property tax of 2,010 is 242. Together they stop at 300."""
        self.assertEqual(lines(single(40000, rent=[{"paid": 3550, "heat_included": True}, {"paid": 3550, "heat_included": False}]), "16a_heat", "16a_none", "16a", "16b"), [3550, 3550, 192, 0])
        self.assertEqual(lines(single(40000, property_tax_paid=2010, veterans_credit=False), "16b_paid", "16b"), [2010, 242])
        self.assertEqual(lines(single(40000, rent=[{"paid": 3550, "heat_included": True}], property_tax_paid=2010, veterans_credit=False), "16a", "16b", "21"), [85, 215, 300])

    def test_veterans_property_tax_credit(self):
        """It pays back the whole tax, and takes the place of the school property tax credit."""
        self.assertEqual(lines(single(40000, property_tax_paid=3210, veterans_credit=True, veterans_credit_land={}), "16b", "34", "37"), [0, 3210, 3210])
        with self.assertRaisesRegex(engine.InputError, "veterans_credit"):
            engine.compute(single(40000, property_tax_paid=3210))

    def test_veterans_credit_is_for_one_acre(self):
        """Worksheet 1: 100,000 / 5 + 150,000 is 68% of 250,000."""
        r = single(40000, property_tax_paid=5000, veterans_credit=True)
        with self.assertRaisesRegex(engine.InputError, "veterans_credit_land"):
            engine.compute(r)
        r["wisconsin"]["veterans_credit_land"] = {"land_value": 100000, "acres": 5, "home_value": 150000, "total_value": 250000}
        self.assertEqual(lines(r, "34"), [3400])
        r["wisconsin"]["veterans_credit_land"]["acres"] = 0.5
        self.assertEqual(lines(r, "34"), [5000])

    def test_homestead_or_the_veterans_credit_on_the_same_bill(self):
        """Schedule H step 2e: no homestead credit if they'll claim the veterans credit on the 2025 bill, this year or next."""
        r = single(9000, property_tax_paid=500, veterans_credit=True, veterans_credit_land={}, homestead=homestead(property_tax_bill=3000))
        with self.assertRaisesRegex(engine.InputError, "veterans_credit_on_2025_bill"):
            engine.compute(r)
        r["wisconsin"]["homestead"]["veterans_credit_on_2025_bill"] = True
        self.assertEqual(lines(r, "33", "34"), [0, 500])
        r["wisconsin"]["homestead"]["veterans_credit_on_2025_bill"] = False
        self.assertEqual(lines(r, "33", "34"), [1100, 0])

    def test_a_homestead_we_cannot_do_keeps_the_veterans_credit(self):
        land = {"land_value": 100000, "acres": 5, "home_value": 150000, "total_value": 250000}
        r = single(9000, property_tax_paid=3000, veterans_credit=True, veterans_credit_land=land, homestead=homestead(property_tax_bill=3000, special_case=True, veterans_credit_on_2025_bill=False))
        x = everything(r)
        self.assertEqual(x["states"]["WI"]["L"]["34"], 2040)
        self.assertIn("couldn't work it out", " ".join(x["notes"]))

    def test_veterans_credit_only_when_its_worth_more(self):
        """Booklet page 28: nobody gets it along with the homestead credit."""
        r = single(9000, property_tax_paid=300, veterans_credit=True, veterans_credit_land={}, homestead=homestead(property_tax_bill=1400, veterans_credit_on_2025_bill=False))
        x = wisconsin(r)
        r["wisconsin"]["veterans_credit"] = False
        self.assertEqual((x["L"].get("34", 0), x["refund"]), (0, wisconsin(r)["refund"]))
        self.assertGreater(x["L"]["33"], 300)

    def test_child_care(self):
        """8,000 x 20% above $43,000 of income. Employer benefits of 5,000 come off first. One child counts up to 10,000 and two up to 20,000."""
        def care(cost, children=1, box10=0, a=30000):
            r = pair(a, 20000, children=children, care_provider_kinds=["A"])
            r["w2s"][0]["box10"] = box10
            r["care"] = {"paid_for_last_year": 0, "providers": [{"name": "Example Day Care", "address": "1 Example Rd, Madison, WI 53703", "paid": cost * children, "household_employee": False, "relative_who_cannot_count": False}],
                         "people": [{"who": f"dependent {i + 1}", "cannot_care_for_self": False, "expenses": cost} for i in range(children)]}
            if box10:
                r["care"]["benefits"] = {"carried_in": 0, "forfeited": 0, "expenses_incurred": cost * children}
            return r
        for r in (care(1), ):
            for d in r["dependents"]:
                self.assertEqual(d["birth_date"], "2015-02-01")
        self.assertEqual(lines(care(8000), "3", "4", "6", "7", "8", "9", "10", "11", "14", form="CARE"), [8000, 0, 8000, 30000, 20000, 8000, 50000, "20", 1600])
        self.assertEqual(lines(care(8000, box10=5000), "3", "4", "5", "9", "14", form="CARE"), [8000, 5000, 3000, 3000, 600])
        self.assertEqual(lines(care(12000), "14"), [2000])
        self.assertEqual(lines(care(12000, 2), "14"), [4000])

    def test_child_care_rate(self):
        from states.wi import care_rate
        for income, percent in ((15000, 35), (15001, 34), (17000, 34), (17001, 33), (31000, 27), (43000, 21), (43001, 20), (90000, 20)):
            self.assertEqual(care_rate(income, DATA), percent, income)

    def test_blind_workers_rides(self):
        r = single(40000, blind_transport={"taxpayer": 4000})
        r["taxpayer"]["blind"] = True
        self.assertEqual(lines(r, "15a", "15b"), [3000, 1500])
        del r["wisconsin"]["blind_transport"]
        with self.assertRaisesRegex(engine.InputError, "blind_transport"):
            engine.compute(r)

    def test_earned_income_credit(self):
        """4%, 11% or 34% of the federal credit, for one, two, or three and more children."""
        for children, percent in ((0, 0), (1, 4), (2, 11), (3, 34), (4, 34)):
            x = everything(pair(9000, 8000, children))
            federal = x["federal"]["f1040"]["27a"]
            self.assertTrue(federal)
            self.assertAlmostEqual(x["states"]["WI"]["L"].get("30", 0), federal * percent / 100, delta=.5)

    def test_early_withdrawal_penalty(self):
        """33% of the IRS's 10%."""
        r = single(40000)
        r["retirement_income"] = [ira(10000, code="1", early_exception=False)]
        self.assertEqual(lines(r, "25a", "25"), [1000, 330])

    def test_use_tax(self):
        """200 x 7.9% in the city of Milwaukee, 5.9% elsewhere in the county, 5% in Waukesha and 5.5% in most places."""
        for kind, name, county, expected in (("city", "Milwaukee", "Milwaukee", 16), ("city", "Wauwatosa", "Milwaukee County", 12), ("town", "Lisbon", "Waukesha", 10), ("village", "Example", "Dane", 11)):
            self.assertEqual(lines(single(40000, use_tax={"purchases": 200}, place={"type": kind, "name": name}, county=county), "23"), [expected], name)
        self.assertEqual(lines(single(40000, use_tax=37), "23"), [37])
        with self.assertRaisesRegex(engine.InputError, "Racine"):
            engine.compute(single(40000, use_tax={"purchases": 200}, county="Racine"))

    def test_payments(self):
        """1,111 of tax. 300 withheld, 200 estimated, 100 left from last year and 50 with an extension."""
        r = single(40000, credit_from_last_year=100, extension_payment=50, donations={"cancer_research": 25, "red_cross": 5})
        r["w2s"][0]["state"][0]["tax"] = 300.49
        r["estimated_payments"]["wisconsin"] = 200
        self.assertEqual(lines(r, "24b", "24g", "24", "27", "28", "29", "39", "43", "45"), [25, 5, 30, 1141, 300, 350, 650, 491, 491])

    def test_underpayment_note(self):
        """At least $500, and more than 10% of the tax."""
        def noted(tax):
            r = single(40000)
            r["w2s"][0]["state"][0]["tax"] = tax
            return any("underpayment interest" in n for n in everything(r)["notes"])
        self.assertTrue(noted(611))
        self.assertFalse(noted(612))

    def test_reciprocity(self):
        r = single(40000)
        r["w2s"][0]["state"] = [{"state": "IL", "wages": 40000, "tax": 500}]
        x = everything(r)
        self.assertEqual(x["states"]["WI"]["L"]["12"], 1111)
        self.assertNotIn("28", x["states"]["WI"]["L"])
        self.assertTrue(any("IL" in n and "refund" in n for n in x["notes"]))
        r["w2s"][0]["state"][0]["state"] = "MN"
        self.assertIn("MN", engine.compute(r)["state_stops"]["WI"])


class IncomeChanges(unittest.TestCase):
    def test_refund_treasury_and_social_security(self):
        r = born(single(30000), "1958-06-01")
        r["interest"] = [{"payer": "T", "amount": 700, "us_treasury": 700}]
        r["ssa_1099"] = [benefits(20000)]
        x = everything(r)
        F, SB = x["federal"]["f1040"], x["states"]["WI"]["SB"]
        self.assertTrue(F["6b"])
        self.assertEqual((SB["2"], SB["4"], x["states"]["WI"]["L"]["7"]), (700, F["6b"], 30000))

    def test_unemployment(self):
        """(15,000 - 12,000) / 2 = 1,500 is taxed, so 3,500 comes off. For a couple the 12,000 is 18,000."""
        r = single(10000)
        r["unemployment"] = [{"owner": "taxpayer", "payer": "DWD", "amount": 5000, "repaid": 0}]
        self.assertEqual(lines(r, "3", form="SB"), [3500])
        r["w2s"] = [w2("taxpayer", "A", 40000)]
        self.assertEqual(lines(r, "3", form="SB"), [0])
        r = pair(17000)
        r["unemployment"] = [{"owner": "taxpayer", "payer": "DWD", "amount": 5000, "repaid": 0}]
        self.assertEqual(lines(r, "3", form="SB"), [3000])

    def test_out_of_state_bonds(self):
        r = single(40000)
        r["tax_exempt_interest"] = [{"payer": "Bond fund", "amount": 900, "wisconsin_exempt": 250}]
        self.assertEqual(lines(r, "1", "33", form="AD"), [650, 650])
        self.assertEqual(lines(r, "4", "7"), [650, 40650])

    def test_gain_distribution_alone(self):
        """30% comes off without Schedule WD."""
        r = single(40000, us_government_dividends=0)
        r["dividends"] = [{"payer": "Fund", "ordinary": 0, "qualified": 0, "capital_gain_distributions": 1001}]
        st = wisconsin(r)
        self.assertEqual((st["SB"]["5"], st["WD"]), (300, None))

    def test_long_term_gain(self):
        r = single(40000)
        r["sales"] = [sale(15000, 5000)]
        self.assertEqual(lines(r, "9ad", "9ae", "9ah", "17", "18", "19", "20", "26", "27", "29a", "29b", "29d", form="WD"), [15000, 5000, 10000, 10000, 10000, 10000, 3000, 3000, 7000, 10000, 7000, 3000])
        self.assertEqual(lines(r, "6", "7"), [3000, 47000])

    def test_gain_smaller_after_short_term_loss(self):
        """Long 10,000 less short 4,000 is 6,000, and 30% of the smaller one is 1,800."""
        r = single(40000)
        r["sales"] = [sale(15000, 5000), sale(1000, 5000, "short")]
        self.assertEqual(lines(r, "8", "17", "18", "19", "20", "27", form="WD"), [-4000, 10000, 6000, 6000, 1800, 4200])
        r["sales"] = [sale(15000, 5000, "short")]
        self.assertEqual(lines(r, "18", "19", "20", "27", form="WD"), [10000, 0, 0, 10000])
        self.assertEqual(lines(r, "5", form="SB"), [0])

    def test_loss_carried_in_only_there(self):
        """The federal gain is 1,900. With 2,000 carried in, Wisconsin has a loss of 100. Both differences come off: 1,900 + 100."""
        r = single(40000, loss_carryover={"short": 0, "long": 2000})
        r["sales"] = [sale(6900, 5000)]
        self.assertEqual(lines(r, "16", "18", "28", "29a", "29d", "29f", "29g", form="WD"), [-2000, -100, 100, 1900, 1900, 100, 100])
        self.assertEqual(lines(r, "6", "7"), [2000, 39900])

    def test_loss_limited_by_income(self):
        """Pay of 1,000 is all the loss there can be, so 2,000 of the federal 3,000 goes back in and 4,000 carries over."""
        r = single(1000)
        r["sales"] = [sale(1000, 6000)]
        self.assertEqual(lines(r, "18", "28", "29e", "29f", "29h", "35", "37", "38", "39", form="WD"), [-5000, 1000, 3000, 1000, 2000, 5000, 5000, 1000, 4000])
        self.assertEqual(lines(r, "1", "4", "7"), [-2000, 2000, 0])

    def test_loss_carryover_both_kinds(self):
        """Short 4,000 and long 5,000 lost. 3,000 is used against the short part first."""
        r = single(40000)
        r["sales"] = [sale(1000, 6000), sale(1000, 5000, "short")]
        self.assertEqual(lines(r, "28", "30", "32", "33", "34", "35", "37", "38", "39", form="WD"), [3000, 4000, 4000, 3000, 1000, 5000, 5000, 0, 5000])
        self.assertTrue(any("1,000 short-term and $5,000 long-term" in n and "Wisconsin" in n for n in everything(r)["notes"]))

    def test_medical_insurance(self):
        """Paid less the credit, plus what was paid back. It can't make income negative, and long-term care insurance comes after it."""
        self.assertEqual(lines(single(40000, medical_insurance=5000, long_term_care_insurance=1200), "6", "7", "50", form="SB"), [5000, 1200, 6200])
        self.assertEqual(lines(single(6000, medical_insurance=5000, long_term_care_insurance=1200), "6", "7", form="SB"), [5000, 1000])

    def test_tuition(self):
        """Up to 7,649 for each student. For a couple it's gone at $138,960: at 125,060, half is left."""
        self.assertEqual(lines(single(40000, tuition=[{"who": "taxpayer", "paid": 9000}]), "8", form="SB"), [7649])
        two = [{"who": "dependent 1", "paid": 9000}, {"who": "spouse", "paid": 7351}]
        self.assertEqual(lines(pair(125060, children=1, tuition=two), "8", form="SB"), [7500])
        self.assertEqual(lines(pair(138960, children=1, tuition=two), "8", form="SB"), [0])
        self.assertEqual(lines(single(83370, tuition=[{"who": "taxpayer", "paid": 9000}]), "8", form="SB"), [0])

    def test_college_sheets_are_named_like_federal_ones(self):
        self.assertIn("Schedule CS, ", " ".join(wisconsin(family())["sheets"]))

    def test_tuition_only_counts_for_their_own_children(self):
        r = pair(60000, children=1, tuition=[{"who": "dependent 1", "paid": 5000}])
        for word, counts in (("Daughter", True), ("Foster child", True), ("Step-son", True), ("Biological son", True), ("Child of brother", False), ("Brother", False), ("Grandchild", False)):
            r["dependents"][0]["relationship"] = word
            if counts:
                self.assertEqual(lines(r, "8", form="SB"), [5000])
            else:
                with self.assertRaisesRegex(engine.InputError, "tuition"):
                    engine.compute(r)

    def test_private_school(self):
        """4,000 for grade school and 10,000 for high school, and 10,000 for a child who was in both."""
        school = {"name": "Example Academy", "address": "2 Example Rd", "city": "Madison, WI 53703", "employer_id": "00-1112223"}
        rows = [{"who": "dependent 1", "school": school, "grade": "4", "elementary": 6000, "secondary": 0}, {"who": "dependent 2", "school": school, "grade": "10", "elementary": 0, "secondary": 12000},
                {"who": "dependent 3", "school": school, "grade": "8 and 9", "elementary": 5000, "secondary": 8000}]
        st = wisconsin(pair(90000, children=3, private_school=rows))
        self.assertEqual([x["tuition"] for x in st["PS"]["children"]], [4000, 10000, 10000])
        self.assertEqual((len(st["PS"]["schools"]), st["SB"]["9"]), (1, 24000))

    def test_college_savings(self):
        """The Schedule CS example: 3,500 put in and 5,000 carried in. 1,630 of that fits under 5,130, and 3,370 goes on to 2026."""
        def account(**x):
            return {"first": "Ana", "last": "Sample", "contributed": 0, "contributed_by_others": 0, "contributed_2014_to_2024": 0, "carryover_from_2024": 0, **x}
        r = single(40000, college_savings=[account(contributed=3500, carryover_from_2024=5000, contributed_2014_to_2024=9000, contributed_by_others=200)])
        CS = wisconsin(r)["CS"][0]
        self.assertEqual([CS[k] for k in ("2", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "40", "41", "42", "43a", "44", "45")], [3500, 3500, 5130, 3500, 1630, 5130, 200, 9000, 12700, 3500, 5130, 0, 5000, 0, 5000, 1630, 1630, 3370])
        r = single(40000, college_savings=[account(contributed=6000), account(first="Leo", contributed=6000)])
        self.assertEqual(lines(r, "10", form="SB"), [10260])
        self.assertEqual([x["45"] for x in wisconsin(r)["CS"]], [870, 870])
        CS = wisconsin(single(3000, college_savings=[account(contributed=5000)]))["CS"][0]
        self.assertEqual([CS[k] for k in ("7", "8", "10", "14", "15", "16", "45")], [3000, 3000, 3000, 5000, 3000, 2000, 2000])

    def test_college_savings_in_someone_elses_account(self):
        a = {"first": "Ana", "last": "Sample", "contributed": 0, "carryover_from_2024": 0, "contributed_by_others": 0, "contributed_2014_to_2024": 0, "other_account": {"contributed": 900, "first": "Rosa", "last": "Example", "address": "3 Example Rd, Madison, WI 53703"}}
        CS = wisconsin(single(40000, college_savings=[a]))["CS"][0]
        self.assertEqual([CS.get(k) for k in ("2", "5", "6", "10", "13")], [0, 900, 900, 900, None])

    def test_active_duty_pay(self):
        self.assertEqual(lines(single(40000, active_duty_pay={"taxpayer": 9000}), "18", "50", form="SB"), [9000, 9000])
        with self.assertRaisesRegex(engine.InputError, "active_duty_pay"):
            engine.compute(single(4000, active_duty_pay={"taxpayer": 9000}))


class Retirement(unittest.TestCase):
    def test_pensions_they_never_tax(self):
        r = born(single(20000), "1950-05-05")
        r["retirement_income"] = [pension(9000, "military"), pension(5000, "old_state_or_local"), pension(4000, "old_federal"), pension(3000, "railroad")]
        self.assertEqual(lines(r, "12", "13", "14", "15", "16", "17", "50", form="SB"), [9000, 5000, 4000, 3000, 0, 0, 21000])
        del r["retirement_income"][0]["wisconsin_kind"]
        with self.assertRaisesRegex(engine.InputError, "wisconsin_kind"):
            engine.compute(r)

    def test_retirement_subtraction(self):
        """At 75: 40,000 of pension and IRA. With 24,000 off, 16,000 - 13,560 - 950 = 1,490 and the tax is 51.
        Without it, the tax on 27,974 is 1,098, less a 242 property tax credit. So it's used, and the credit isn't."""
        r = born(single(property_tax_paid=2010, veterans_credit=False), "1950-05-05")
        r["retirement_income"] = [pension(30000), ira(10000)]
        x = everything(r)
        L = x["states"]["WI"]["L"]
        self.assertEqual((L["7"], L["11"], L["12"], L["22"], L.get("16b")), (16000, 1490, 51, 51, None))
        self.assertEqual(x["states"]["WI"]["SB"]["16"], 24000)
        self.assertTrue(any("no credits" in n and "$805" in n for n in x["notes"]))
        self.assertEqual(lines(born(r, "1959-01-01"), "16", form="SB"), [24000])
        self.assertEqual(lines(born(r, "1959-01-02"), "16", form="SB"), [0])

    def test_kept_out_when_credits_are_worth_more(self):
        """The veterans credit of 3,000 beats a tax cut of about 800."""
        r = born(single(property_tax_paid=3000, veterans_credit=True, veterans_credit_land={}), "1950-05-05")
        r["retirement_income"] = [pension(30000)]
        self.assertEqual(lines(r, "16", form="SB"), [0])
        self.assertEqual(lines(r, "34"), [3000])

    def test_couple(self):
        """48,000 for two at 67, no matter whose pension it is. If only one is 67, it's that one's own, up to 24,000."""
        r = born(born(pair(), "1950-05-05"), "1951-05-05", "spouse")
        r["retirement_income"] = [pension(60000)]
        self.assertEqual(lines(r, "16", form="SB"), [48000])
        r["retirement_income"] = [pension(60000), pension(15000, owner="spouse")]
        born(r, "1960-05-05", "spouse")
        self.assertEqual(lines(r, "16", form="SB"), [24000])
        born(born(r, "1960-05-05"), "1951-05-05", "spouse")
        self.assertEqual(lines(r, "16", form="SB"), [15000])

    def test_not_a_qualified_plan(self):
        r = born(single(), "1950-05-05")
        r["retirement_income"] = [pension(30000, "not_qualified")]
        self.assertEqual(lines(r, "16", "17", form="SB"), [0, 0])

    def test_small_income(self):
        """At 65 with under 15,000 of federal income (30,000 for two): up to 5,000 each."""
        r = born(single(4000), "1960-05-05")
        r["retirement_income"] = [ira(8000)]
        self.assertEqual(lines(r, "17", form="SB"), [5000])
        r["w2s"] = [w2("taxpayer", "A", 7000)]
        self.assertEqual(lines(r, "17", form="SB"), [0])
        r = born(born(pair(), "1960-05-05"), "1960-05-05", "spouse")
        r["retirement_income"] = [ira(8000), pension(3000, owner="spouse")]
        self.assertEqual(lines(r, "17", form="SB"), [8000])

    def test_early_withdrawal_of_an_untaxed_pension_stops(self):
        r = single(40000)
        r["retirement_income"] = [pension(9000, "military", code="1", early_exception=False)]
        self.assertIn("penalty", engine.compute(r)["state_stops"]["WI"])


class Homestead(unittest.TestCase):
    def test_worker(self):
        """12,000 of pay, and 20% of 6,000 rent with heat. (12,027.50 - 8,060) x 1,460 / 16,620 is 349. 1,200 - 349 = 851, and 80% of 855 is 684."""
        r = single(12000, homestead=homestead(rent_certificates=[{"rent": 6000, "heat_included": True}]))
        self.assertEqual(lines(r, "7", "12a", "12c", "14a", "14b", "15", "16", "17", "18", "19", form="H"), [12000, 12000, 12000, 6000, 1200, 1200, 1200, 349, 851, 684])
        self.assertEqual(lines(r, "33", "41"), [684, 684])

    def test_retired(self):
        """5,000 of pension comes off Wisconsin income but not household income. With 10,000 of Social Security that's 15,000.
        25% of 8,000 rent is 2,000, so 1,460. Less 611 is 849, and 80% of 845 is 676. Using the 24,000 subtraction would lose it."""
        r = born(single(homestead=homestead(rent_certificates=[{"rent": 8000, "heat_included": False}])), "1955-05-05")
        r["retirement_income"], r["ssa_1099"] = [pension(5000)], [benefits(10000)]
        st = wisconsin(r)
        self.assertEqual([st["H"].get(k, 0) for k in ("7", "9b", "9d", "12c", "14c", "14d", "16", "17", "18", "19")], [0, 10000, 5000, 15000, 8000, 2000, 1460, 611, 849, 676])
        self.assertEqual((st["SB"]["17"], st["SB"]["16"], st["refund"]), (5000, 0, 676))

    def test_everything_that_counts_as_income(self):
        """Pay 9,000 with 500 in a 401(k). 400 of 700 Treasury and city bond interest untaxed. 30% of a 1,000 gain. 1,000 business miles at 33 cents. Two children at 500."""
        r = pair(9000, children=2, homestead=homestead(property_tax_bill=2200, support_received=600, workers_comp_and_sick_pay=70, ssi_and_similar=80, other_pensions=90, scholarships_and_military=100, cash_assistance=110, other_nontaxable=120))
        r["w2s"][0]["box12"] = {"D": 500, "DD": 4000}
        r["interest"] = [{"payer": "T", "amount": 300, "us_treasury": 300}]
        r["tax_exempt_interest"] = [{"payer": "City", "amount": 400, "wisconsin_exempt": 100}]
        r["sales"] = [sale(3000, 2000)]
        r["businesses"] = [business(5000, vehicle=CAR)]
        st = wisconsin(r)
        H = st["H"]
        self.assertEqual([H.get(k, 0) for k in ("9b", "9d", "9e", "9g", "9h", "9i", "9j", "11b", "11d", "11f", "11h", "12b", "13")], [80, 90, 500, 400, 100, 600, 110, 70, 300, 120, 330, 1000, 2200])
        self.assertEqual(H["12c"], st["L"]["7"] + 80 + 90 + 500 + 400 + 100 + 600 + 110 + 70 + 300 + 120 + 330 - 1000)

    def test_losses_go_back_in(self):
        """A 6,000 business loss, less 330 of mileage that's already counted, and a 1,000 stock loss: 6,670."""
        r = single(16000, homestead=homestead(rent_certificates=[{"rent": 8000, "heat_included": False}]))
        r["businesses"] = [business(0, expenses={"supplies": 5300}, vehicle=CAR)]
        r["sales"] = [sale(1000, 2000)]
        self.assertEqual(lines(r, "7", "11h", "11j", "s4-2", "s4-3", "s4-11", "s4-12", "s4-13", "12c", form="H"), [9000, 330, 6670, 6000, 1000, 7000, 330, 6670, 16000])

    def test_loss_from_earlier_years(self):
        """The booklet's example: 2,000 carried in against a 1,900 gain. All 2,000 goes back in."""
        r = single(12000, loss_carryover={"short": 0, "long": 2000}, homestead=homestead(rent_certificates=[{"rent": 8000, "heat_included": False}]))
        r["capital_loss_carryover"] = {"short": 0, "long": 2000}
        r["sales"] = [sale(6900, 5000)]
        self.assertEqual(lines(r, "7", "11e", "11j", "12c", form="H"), [11900, 2000, 0, 13900])

    def test_who_can_claim(self):
        """Without pay, someone under 62 has to be disabled. The spouse who qualifies is the claimant."""
        rent = [{"rent": 8000, "heat_included": False}]
        r = single(homestead=homestead(rent_certificates=rent))
        r["interest"] = [{"payer": "Bank", "amount": 5000}]
        self.assertIsNone(wisconsin(r)["H"])
        r["wisconsin"]["homestead"]["disabled"] = ["taxpayer"]
        self.assertEqual(wisconsin(r)["H"]["19"], 1168)
        r = born(pair(homestead=homestead(rent_certificates=rent)), "1962-01-01", "spouse")
        r["interest"] = [{"payer": "Bank", "amount": 5000}]
        self.assertEqual(wisconsin(r)["claimant"], "spouse")
        r = single(9000, homestead=homestead(rent_certificates=rent))
        r["taxpayer"]["can_be_claimed_as_dependent"] = True                  # Step 2a asks if they were claimed, not if they could be
        with self.assertRaisesRegex(engine.InputError, "claimed_as_dependent"):
            engine.compute(r)
        r["wisconsin"]["homestead"]["claimed_as_dependent"] = ["taxpayer"]
        self.assertIsNone(wisconsin(r)["H"])
        r["wisconsin"]["homestead"]["claimed_as_dependent"] = []
        self.assertEqual(wisconsin(r)["H"]["19"], 1100)
        self.assertIsNone(wisconsin(single(9000, homestead=homestead(rent_certificates=rent, disqualified=True)))["H"])
        self.assertIsNone(wisconsin(single(24680, homestead=homestead(rent_certificates=rent)))["H"])
        self.assertIn("Schedule H", engine.compute(single(9000, homestead=homestead(rent_certificates=rent, special_case=True)))["state_stops"]["WI"])

    def test_taking_less_of_the_retirement_subtraction(self):
        """Schedule H instructions, example 1: 765 of the 2,000 pension comes off, so all 1,735 of insurance does too. Income is 10,765."""
        r = born(single(homestead=homestead(rent_certificates=[{"rent": 9000, "heat_included": False}]), medical_insurance=1735), "1955-05-05")
        r["interest"] = [{"payer": "Bank", "amount": 500}]
        r["ssa_1099"] = [{"owner": "taxpayer", "box5": 10000, "includes_earlier_years": False}]
        r["retirement_income"] = [{"payer": "Fund", "owner": "taxpayer", "kind": "pension", "code": "7", "box1": 2000, "box2a": 2000, "wisconsin_kind": "other"}]
        x = wisconsin(r)
        self.assertEqual((x["SB"]["17"], x["SB"]["6"], x["H"]["9d"], x["H"]["12c"], x["H"]["19"]), (765, 1735, 765, 10765, 980))

    def test_taking_less_can_bring_the_credit_back(self):
        """With all of line 17 the credit is 0, or income is over the limit."""
        def way(benefits, bill, **more):
            r = born(single(homestead=homestead(property_tax_bill=bill, veterans_credit_on_2025_bill=False), medical_insurance=10000, **more), "1957-05-05")
            r["ssa_1099"] = [{"owner": "taxpayer", "box5": benefits, "includes_earlier_years": False}]
            r["retirement_income"] = [pension(10000)]
            return r
        self.assertEqual(lines(way(12000, 700), "33"), [284])
        r = way(20000, 1460)
        self.assertEqual(lines(r, "33"), [332])
        del r["wisconsin"]["homestead"]
        with self.assertRaisesRegex(engine.InputError, "homestead is missing"):
            engine.compute(r)
        self.assertEqual(lines(way(12000, 1460, veterans_credit=True, veterans_credit_land={}, property_tax_paid=600), "33", "34"), [892, 0])

    def test_it_asks_when_income_is_low(self):
        r = single(24000)
        del r["wisconsin"]["homestead"]
        with self.assertRaisesRegex(engine.InputError, "homestead"):
            engine.compute(copy.deepcopy(r))
        r["w2s"] = [w2("taxpayer", "A", 24680)]
        self.assertIsNone(wisconsin(r)["H"])


class Stops(unittest.TestCase):
    def test_flags(self):
        for key in ("other_income_changes", "other_credits"):
            self.assertIn("doesn't", engine.compute(single(40000, **{key: True}))["state_stops"]["WI"], key)

    def test_address_answers(self):
        for change, word in (({"school_district": "9999"}, "school_district"), ({"place": {"type": "hamlet", "name": "X"}}, "place"), ({"county": ""}, "county"), ({"rent": [{"paid": 100}]}, "heat_included"),
                             ({"tuition": [{"who": "dependent 3", "paid": 5}]}, "tuition"), ({"donations": {"zoo": 5}}, "donations")):
            with self.subTest(word), self.assertRaisesRegex(engine.InputError, word):
                engine.compute(single(40000, **change))


@unittest.skipIf(setup_state.ready(2025, "WI") if "WI" in setup_state.KEYS else True, "Wisconsin forms not downloaded")
class Packet(unittest.TestCase):
    PRIVATE = {"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654", "dependent_ssns": ["000-11-2222"], "care_provider_ids": ["00-1234567"]}

    def pages(self, r):
        x = everything(r)
        private = prepare.clean_private(self.PRIVATE, x["federal"]["deps"])
        pages = [p.extract_text() for p in PdfReader(BytesIO(packet.build(r, x, private, lambda key: setup_state.folder(2025, key), date(2026, 3, 1)))).pages]
        at = next(i for i, t in enumerate(pages) if "How to file your Wisconsin return" in t)
        return " ".join(pages[at].split()), pages[at + 1:]

    def test_example(self):
        steps, forms = self.pages(family())
        self.assertIn("PO Box 59", steps)
        self.assertIn("staple", steps)
        self.assertIn("Schedule CS", steps)
        self.assertIn("64362", forms[0])
        self.assertNotIn("64,362", forms[0])
        self.assertIn("a copy of your federal return", steps)

    def test_losses_have_a_minus_sign(self):
        r = single(1000)
        r["sales"] = [sale(1000, 6000)]
        self.assertIn("-2000", self.pages(r)[1][0])

    def test_loss_to_carry_shows_its_zeros(self):
        """Schedule WD, Part V: "If none, fill in -0-" on lines 30 and 36, and skip lines 31 to 34."""
        r = single(50000)
        r["sales"] = [sale(1000, 9000)]
        x = everything(r)
        wd = dict(STATES["WI"].forms(r, x["federal"], x["states"]["WI"], {}, setup_state.folder(2025, "wisconsin")))["Schedule WD"]
        printed = [t.strip() for t in wd[1].extract_text().splitlines() if t.strip().lstrip("-").isdigit()]
        self.assertEqual(printed.count("0"), 2)
        self.assertEqual(printed[-6:], ["0", "8000", "0", "8000", "3000", "5000"])

    def test_care_provider_number(self):
        r = pair(40000, 20000, children=1, care_provider_kinds=["A"])
        r["care"] = {"paid_for_last_year": 0, "providers": [{"name": "Example Day Care", "address": "1 Example Rd, Madison, WI 53703", "paid": 3000, "household_employee": False, "relative_who_cannot_count": False}],
                     "people": [{"who": "dependent 1", "cannot_care_for_self": False, "expenses": 3000}]}
        self.assertNotIn("care provider's tax number", self.pages(r)[0])
        self.PRIVATE = {**self.PRIVATE, "care_provider_ids": []}
        self.assertIn("care provider's tax number on Schedule WI-2441, line 1", self.pages(r)[0])

    def test_where_to_mail(self):
        self.assertIn("PO Box 268", self.pages(single(40000))[0])
        r = single(12000, homestead=homestead(rent_certificates=[{"rent": 6000, "heat_included": True}]))
        steps, _ = self.pages(r)
        self.assertIn("PO Box 34", steps)
        self.assertIn("rent certificate", steps)
        self.assertIn("Schedule H, page 3", steps)

    def test_federal_schedule_a_goes_along(self):
        """They took the federal standard deduction, but Wisconsin's credit counts the deductions they'd have had."""
        r = single(60000, interest_not_allowed=0)
        r["itemized_deductions"] = {"mortgage_interest": 14000, "mortgage_within_limits": True}
        x = everything(r)
        self.assertFalse(x["federal"]["itemized"])
        steps, _ = self.pages(r)
        self.assertIn("a copy of federal Schedule A", steps)
        self.assertIn("“Wisconsin”", steps)


if __name__ == "__main__":
    unittest.main()
