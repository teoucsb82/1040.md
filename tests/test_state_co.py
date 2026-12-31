"""Colorado. The expected numbers come from the 2025 booklet's and the department's own examples and tables, or were worked out by hand from the forms."""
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

DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/colorado.json").read_text())


class Worksheets(unittest.TestCase):
    def test_tax(self):
        """Rows from all over the printed table, both ends of the odd rows at the start, and the worksheet above $50,000."""
        from states.co import tax
        for income, expected in ((-50, 0), (0, 0), (10, 0), (11, 1), (30, 1), (31, 2), (50, 2), (51, 3), (75, 3), (76, 4), (100, 4), (101, 7), (31150, 1371), (31200, 1371), (31201, 1375), (44950, 1978), (49900, 2193),
                                 (49901, 2198), (50000, 2198), (50001, 2200), (75000, 3300), (100000, 4400)):
            self.assertEqual(tax(income, DATA), expected, income)

    def test_income_tax_addback(self):
        """Examples A and B in Income Tax Topics: State Income Tax Addback."""
        from states.co import income_tax_addback
        self.assertEqual(income_tax_addback({"5a": 2500, "5b": 2000, "5c": 0, "5e": 4500, "17": 15000, "5a_sales": False}, 0, 13850), 1150)
        self.assertEqual(income_tax_addback({"5a": 9000, "5b": 7000, "5c": 1500, "5e": 10000, "17": 25000, "5a_sales": False}, 500, 13850), 1000)
        self.assertEqual(income_tax_addback({"5a": 9000, "5b": 7000, "5c": 1500, "5e": 10000, "17": 25000, "5a_sales": True}, 0, 13850), 0)
        self.assertEqual(income_tax_addback({"5a": 9000, "5b": 9000, "5c": 1500, "5e": 10000, "17": 25000, "5a_sales": False}, 0, 13850), 0)

    def test_deduction_addback(self):
        """Booklet page 9: over $12,000, or $16,000 on a joint return, less what line 2 already added back. Only with income over $300,000."""
        from states.co import deduction_addback
        self.assertEqual(deduction_addback(300001, 31500, 0, "mfj", DATA), 15500)
        self.assertEqual(deduction_addback(300001, 15750, 0, "single", DATA), 3750)
        self.assertEqual(deduction_addback(400000, 50000, 9000, "single", DATA), 29000)
        self.assertEqual(deduction_addback(400000, 50000, 9000, "qss", DATA), 29000)
        self.assertEqual(deduction_addback(400000, 20000, 9000, "hoh", DATA), 0)
        self.assertEqual(deduction_addback(299999, 50000, 0, "single", DATA), 0)
        with self.assertRaises(engine.Unsupported):         # the booklet says "exceeds", the law says "equal to or exceeding"
            deduction_addback(300000, 50000, 0, "single", DATA)

    def test_business_property(self):
        """The booklet's $25,000 example is $1,440. At $18,000 or less, it's the whole tax."""
        from states.co import business_property_credit
        for tax, value, expected in ((2000, 25000, 1440), (500, 18000, 500), (90, 1000, 90)):
            self.assertEqual(business_property_credit(tax, value, DATA), expected)

    def test_sales_tax_refund(self):
        from states.co import sales_tax_refund
        for income, expected in ((-500, 19), (52000, 19), (52001, 25), (105000, 25), (105001, 29), (168000, 29), (168001, 35), (233000, 35), (233001, 37), (299000, 37), (299001, 59)):
            self.assertEqual(sales_tax_refund(income, DATA), expected, income)


def family(**colorado):
    r = json.loads((ROOT / "examples/states/co.json").read_text())
    r["colorado"].update(colorado)
    return r


def w2(owner, employer, wages, tax=0, state="CO", **more):
    base = min(wages, 176100)
    return {"owner": owner, "employer": employer, "box1": wages, "box2": 0, "box3": base, "box4": round(base * .062, 2), "box5": wages,
            "box6": round(wages * .0145 + max(0, wages - 200000) * .009, 2), "state": [{"state": state, "wages": wages, "tax": tax}], **more}


def pair(a=0, b=0, kids=(), **colorado):
    """A couple with wages of a and b, and a child born in each of the years in kids."""
    r = family(college_savings=[], disability_benefits=[])
    r["colorado"].update(colorado)
    kid = r["dependents"][0]
    r.update(dependents=[dict(kid, first=n, birth_date=f"{y}-03-10", months_lived_with_you=12) for n, y in zip(("Ana", "Leo", "Rosa", "Max"), kids)], interest=[], itemized_deductions={}, qbi_loss_carryforward=0,
             w2s=[w2("taxpayer", "A", a)] * bool(a) + [w2("spouse", "B", b)] * bool(b))
    return r


def single(wages=0, kids=(), status="single", born="1985-04-12", **colorado):
    r = pair(wages, kids=kids, **colorado)
    del r["spouse"]
    r["filing_status"], r["taxpayer"]["birth_date"] = status, born
    return r


def everything(r):
    x = engine.compute(copy.deepcopy(r))
    if x["state_stops"]:
        raise AssertionError(x["state_stops"])
    return x


def colorado(r):
    return everything(r)["states"]["CO"]


def lines(r, *keys, form="L"):
    x = colorado(r)[form]
    return [x.get(k, 0) for k in keys]


def pension(box1, kind="periodic", owner="taxpayer", code="7", **more):
    return {"owner": owner, "payer": "Example Pension Fund", "kind": "pension", "code": code, "box1": box1, "box2a": box1, "colorado_kind": kind, **more}


def ira(box1, owner="taxpayer", code="7", **more):
    return {"owner": owner, "payer": "Example IRA", "kind": "ira", "code": code, "box1": box1, "nondeductible_contributions": False, "converted_to_roth": False, **more}


def benefits(box5, owner="taxpayer", kind="own"):
    return {"owner": owner, "box5": box5, "includes_earlier_years": False, "colorado_kind": kind}


def business(receipts, owner="taxpayer", **more):
    return {"owner": owner, "what": "Repairs", "code": "811490", "started_this_year": False, "cash_method": True, "materially_participates": True, "all_at_risk": True,
            "employees_or_equipment": False, "paid_contractors_600": False, "gross_receipts": receipts, **more}


def day_care(cost, *who, **more):
    return {"providers": [{"name": "Example Day Care", "address": "5 Sample Road, Denver, CO 80203", "paid": cost, "tax_exempt": False, "household_employee": False, "relative_who_cannot_count": False, **more}],
            "people": [{"who": w, "expenses": cost // len(who), "cannot_care_for_self": False} for w in who]}


class Colorado(unittest.TestCase):
    def stops(self, r, words):
        self.assertIn(words, engine.compute(copy.deepcopy(r))["state_stops"].get("CO", "it didn't stop"))

    def asks(self, r, words):
        with self.assertRaises(engine.InputError) as e:
            engine.compute(copy.deepcopy(r))
        self.assertIn(words, str(e.exception))

    def test_example(self):
        """AGI 65,602 less 31,500 is 34,102. Off come 40 of Treasury interest, 1,200 of college savings and 1,200 - 500 of gifts, which leaves 32,162. The table says 1,415.
        Ana is 10, which is worth 1,105 at this income. Withholding is 700 + 400.40. 1,100 + 1,105 + 50 - 1,415 = 840."""
        st = colorado(family())
        self.assertEqual([st["L"][k] for k in ("1", "10", "11", "12", "13", "24", "31", "37", "38", "39", "40")], [34102, 34102, 1940, 32162, 1415, 1100, 1105, 65602, 50, 2255, 840])
        self.assertEqual([st["AD"][k] for k in ("2", "10", "12", "22")], [40, 1200, 700, 1940])
        self.assertEqual((st["refund"], st["owed"]), (840, 0))

    def test_owes(self):
        """$100,000 less 15,750 is 84,250, and 4.4% of that is 3,707. The sales tax refund is 25."""
        st = colorado(single(100000))
        self.assertEqual((st["L"]["13"], st["L"]["38"], st["owed"], st["refund"]), (3707, 25, 3682, 0))

    def test_new_federal_deductions_stay(self):
        """Tips, overtime and car loan interest lower federal taxable income, and nothing adds them back for 2025. 60,000 - 15,750 - 5,000 of tips = 39,250, and the row from 39,200 is 1,727."""
        r = single(60000)
        r["extra_deductions"] = {"qualified_tips": [{"employer": "A", "amount": 5000}]}
        self.assertEqual(lines(r, "1", "10", "13"), [39250, 39250, 1727])

    def test_itemizer(self):
        """200,000 of wages. 9,000 state and 500 city tax, 7,000 real estate, 20,000 mortgage interest: 36,500 itemized. Line 2 is the 9,000 of state tax, since 36,500 - 15,750 is more."""
        r = single(200000)
        r["w2s"][0]["state"][0].update(tax=8000, local_tax=500)
        r["itemized_deductions"] = {"other_state_income_tax": 1000, "real_estate_tax": 7000, "mortgage_interest": 20000, "mortgage_within_limits": True}
        self.asks(r, "local_income_tax")
        r["colorado"]["local_income_tax"] = 0
        self.assertEqual(lines(r, "1", "2", "4", "10"), [163500, 9000, 0, 172500])
        r["colorado"]["local_income_tax"] = 300
        self.assertEqual(lines(r, "2"), [8700])
        r["itemized_deductions"]["mortgage_interest"] = 3000            # 19,500 itemized is 3,750 over the standard deduction
        self.assertEqual(lines(r, "2"), [3750])

    def test_high_income(self):
        """Joint, 350,000: the 31,500 standard deduction is 15,500 over the limit. 318,500 + 15,500 = 334,000 at 4.4% is 14,696."""
        self.assertEqual(lines(pair(200000, 150000), "1", "4", "10", "13", "38"), [318500, 15500, 334000, 14696, 118])

    def test_high_income_itemizer(self):
        """Single, 400,000, 20,000 of state tax and 30,000 of mortgage interest. Line 2 is 20,000. Line 4 is 50,000 - 12,000 - 20,000."""
        r = single(400000)
        r["w2s"][0]["state"][0]["tax"] = 20000
        r["itemized_deductions"] = {"mortgage_interest": 30000, "mortgage_within_limits": True}
        self.assertEqual(lines(r, "1", "2", "4", "10"), [350000, 20000, 18000, 388000])

    def test_children(self):
        """Joint, 30,000: 1,200 and 3,048 for the 4-year-old, 2,286 for the 10-year-old. The federal earned income credit for two is the 7,152 maximum."""
        st = colorado(pair(30000, kids=(2021, 2015)))
        self.assertEqual([st["CN"][k] for k in ("2", "3", "4", "5", "6", "7", "8", "9", "10", "11")], [1, 1200, 1200, 1, 3048, 3048, 1, 2286, 2286, 6534])
        self.assertEqual([st["CR"][k] for k in ("1", "3", "4", "5", "26")], [6534, 30000, 7152, 3576, 10110])
        self.assertEqual((st["L"]["13"], st["L"]["38"], st["refund"]), (0, 38, 10148))

    def test_child_credit_edges(self):
        for status, wages, years, expected in (("hoh", 26000, (2020,), 1200 + 2598), ("hoh", 26001, (2020,), 600 + 2598), ("hoh", 77000, (2025,), 200 + 348), ("hoh", 77001, (2025,), 348), ("hoh", 85000, (2019, 2009), 184), ("hoh", 85001, (2019,), 0),
                                               ("qss", 26000, (2020,), 1200 + 2598), ("hoh", 15000, (2008,), 0)):
            with self.subTest(f"{status} {wages} {years}"):
                self.assertEqual(lines(single(wages, years, status), "1", form="CR"), [expected])
        for wages, expected in ((87000, 200 + 348), (87001, 348), (96000, 123), (96001, 0)):
            self.assertEqual(lines(pair(wages, kids=(2022,)), "1", form="CR"), [expected], wages)
        r = single(26000, (2022,), "hoh")
        r["dependents"][0].update(lived_with_you_over_half_year=False, months_lived_with_you=3)
        r["qualifying_person_name"], r["eitc"]["other_children"] = "", []
        self.assertEqual(lines(r, "1", form="CR"), [0])

    def test_social_security_at_65(self):
        """Single, 70: 30,000 of benefits and a 40,000 pension. 22,350 is taxable, AGI is 62,350, and the deductions are 15,750 + 2,000 + 6,000. All the benefits come off, and 24,000 - 22,350 of the pension.
        38,600 - 24,000 = 14,600, which is 640. 62,350 plus 7,650 of untaxed benefits is 70,000, so 25."""
        r = single(born="1955-06-01")
        r.update(ssa_1099=[benefits(30000)], retirement_income=[pension(40000)])
        st = colorado(r)
        self.assertEqual([st["AD"][k] for k in ("3", "4", "22")], [22350, 1650, 24000])
        self.assertEqual([st["L"][k] for k in ("1", "12", "13", "34", "35", "37", "38")], [38600, 14600, 640, 62350, 7650, 70000, 25])

    def test_social_security_from_55(self):
        """At 60 with AGI of 62,350, all 22,350 comes off and nothing is left for the pension. With a 60,000 pension AGI is 85,500, so 20,000 is the most."""
        r = single(born="1965-06-01")
        r.update(ssa_1099=[benefits(30000)], retirement_income=[pension(40000)])
        self.assertEqual(lines(r, "3", "4", form="AD"), [22350, 0])
        r["retirement_income"] = [pension(60000)]
        self.assertEqual(lines(r, "3", "4", form="AD"), [20000, 0])
        r["ssa_1099"] = [benefits(10000)]                       # 8,500 taxable leaves 11,500 of room
        self.assertEqual(lines(r, "3", "4", form="AD"), [8500, 11500])

    def test_couple_is_worked_out_apart(self):
        """6b is 85% of 30,000. Two thirds of it is the taxpayer's. The spouse is 60, and their 95,000 limit is passed."""
        r = pair()
        r["taxpayer"]["birth_date"], r["spouse"]["birth_date"] = "1950-01-05", "1965-01-05"
        r.update(ssa_1099=[benefits(20000), benefits(10000, "spouse")], retirement_income=[pension(60000), pension(30000, owner="spouse")])
        self.assertEqual(lines(r, "3", "4", "5", "6", form="AD"), [17000, 7000, 8500, 11500])

    def test_under_55(self):
        """Nothing for their own benefits. Money that came from a death counts up to 20,000 with everything else, and military retirement up to 15,000 on its own line."""
        r = single(born="1980-06-01")
        r.update(ssa_1099=[benefits(20000)], retirement_income=[pension(60000)])
        self.assertEqual(lines(r, "3", "4", "7", "22", form="AD"), [0, 0, 0, 0])
        r["ssa_1099"] = [benefits(20000, kind="survivor")]      # 17,000 is taxable
        r["retirement_income"] = [pension(50000), pension(8000, code="4")]
        self.assertEqual(lines(r, "3", "4", form="AD"), [17000, 3000])
        r.update(ssa_1099=[], retirement_income=[pension(20000, "military"), pension(5000, "military", code="4")])
        self.assertEqual(lines(r, "4", "7", form="AD"), [5000, 15000])

    def test_other_retirement_money(self):
        """Military retirement goes on the pension line from 55. Railroad retirement has no limit. A lump sum doesn't count, unless someone died. Neither does an IRA withdrawal the IRS charges extra for."""
        r = single(born="1960-06-01", applied_for_ptc_rebate=False)
        r["retirement_income"] = [pension(9000, "military"), pension(50000, "railroad"), pension(7000, "lump_sum"), ira(4000)]
        self.assertEqual(lines(r, "4", "7", "15", form="AD"), [13000, 0, 50000])
        r["retirement_income"] = [pension(7000, "lump_sum", code="4")]
        self.assertEqual(lines(r, "4", form="AD"), [7000])
        r["taxpayer"]["birth_date"] = "1968-06-01"
        r["retirement_income"] = [ira(4000, code="1", early_exception=False), ira(3000, code="2")]
        self.assertEqual(lines(r, "4", form="AD"), [3000])
        r = single(born="1955-06-01")
        r.update(ssa_1099=[benefits(20000, kind="railroad")], retirement_income=[pension(60000)])
        self.assertEqual(lines(r, "3", "4", "15", form="AD"), [0, 24000, 17000])

    def test_retirement_answers(self):
        r = single(born="1955-06-01")
        r["retirement_income"] = [pension(9000)]
        del r["retirement_income"][0]["colorado_kind"]
        self.asks(r, "colorado_kind")
        r.update(ssa_1099=[benefits(30000, kind="mine")], retirement_income=[pension(40000)])
        self.asks(r, "colorado_kind")
        r["ssa_1099"] = [benefits(30000)]
        for born in ("1961-01-01", "1971-01-01"):
            r["taxpayer"]["birth_date"] = born
            self.stops(r, "January 1")

    def test_bonds_and_government_interest(self):
        """1,000 of tax-exempt interest, 400 from Colorado: 600 on line 9, and it counts for the sales tax refund."""
        r = single(60000)
        r["tax_exempt_interest"] = [{"payer": "Example Bond Fund", "amount": 1000, "colorado_exempt": 400}]
        self.assertEqual(lines(r, "9", "10", "36", "37"), [600, 44850, 600, 60600])
        del r["tax_exempt_interest"][0]["colorado_exempt"]
        self.asks(r, "colorado_exempt")
        r = single(60000)
        r["dividends"] = [{"payer": "Example Fund", "ordinary": 900, "qualified": 0}]
        self.asks(r, "us_government_dividends")
        r["colorado"]["us_government_dividends"] = 250
        self.assertEqual(lines(r, "2", form="AD"), [250])

    def test_business(self):
        """Half of 1,000 in meals was deducted, and Colorado adds back that 500. 2,000 of tax on 25,000 of equipment is a credit of 1,440."""
        r = single()
        r["businesses"] = [business(60000, meals=1000)]
        self.asks(r, "business_property_tax")
        r["colorado"]["business_property_tax"] = {}
        self.assertEqual(lines(r, "5"), [500])
        self.assertEqual(lines(r, "7", form="CR"), [0])
        r["colorado"]["business_property_tax"] = {"tax": 2000, "actual_value": 25000}
        self.assertEqual(lines(r, "7", form="CR"), [1440])

    def test_gifts(self):
        r = single(60000)
        for given, expected in ((1200, 700), (500, 0), (300, 0)):
            r["itemized_deductions"] = {"charity_cash": given}
            self.assertEqual(lines(r, "12", form="AD"), [expected])
        r["itemized_deductions"] = {"charity_cash": 10000, "mortgage_interest": 20000, "mortgage_within_limits": True}
        self.assertEqual(lines(r, "12", form="AD"), [0])

    def test_savings(self):
        """25,400 a beneficiary, or 38,100 on a joint return, for both kinds of account together."""
        one = {"owner": "taxpayer", "beneficiary": "Ana Sample", "amount": 30000}
        self.assertEqual(lines(single(90000, college_savings=[one]), "10", form="AD"), [25400])
        self.assertEqual(lines(pair(90000, college_savings=[one], able_savings=[dict(one, amount=10000)]), "10", "11", form="AD"), [30000, 8100])
        self.assertEqual(lines(pair(90000, college_savings=[one], able_savings=[dict(one, beneficiary="Leo Sample", amount=10000)]), "10", "11", form="AD"), [30000, 10000])
        self.stops(pair(90000, college_savings=[one, one]), "electronically")

    def test_famli(self):
        r = single(60000)
        r["unemployment"] = [{"owner": "taxpayer", "payer": "FAMLI Division", "amount": 5000}]
        self.asks(r, "famli_benefits")
        r["colorado"]["famli_benefits"] = 3000
        self.assertEqual(lines(r, "19", form="AD"), [3000])
        r["colorado"]["famli_benefits"] = 6000
        self.asks(r, "famli_benefits")

    def test_young_worker(self):
        """22 years old with 9,000 of wages: the federal credit would be the 649 maximum, and half is 324.50. At 15,000 it's 649 - 7.65% of (15,025 - 10,620) = 312, and half is 156."""
        r = single(9000, born="2003-05-01")
        self.asks(r, "under_25")
        for answer, expected in (("not_student", 325), ("student", 0), ("foster_youth", 325), ("homeless", 325), ("none", 0)):
            r["colorado"]["under_25"] = {"taxpayer": answer}
            self.assertEqual(lines(r, "9", form="CR"), [expected], answer)
        r = single(15000, born="2003-05-01", under_25={"taxpayer": "not_student"})
        self.assertEqual(lines(r, "9", form="CR"), [156])
        r["taxpayer"]["birth_date"], r["colorado"]["under_25"] = "2001-01-02", {"taxpayer": "student"}
        self.assertEqual(lines(r, "9", form="CR"), [156])
        for born in ("2008-01-02", "1999-05-01"):              # under 18, and old enough for the federal credit
            self.assertEqual(lines(single(15000, born=born), "9", form="CR"), [0])
        r = single(9000, born="2003-05-01")
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(lines(r, "9", form="CR"), [0])

    def test_young_couple_when_one_can_be_claimed(self):
        """The federal steps only ask a single person if they can be claimed as a dependent, not a couple filing together (Form 1040 instructions, line 27a, Step 4). 9,000 of wages is the 649 maximum again."""
        r = pair(9000, under_25={"taxpayer": "not_student", "spouse": "not_student"})
        for who in ("taxpayer", "spouse"):
            r[who]["birth_date"] = "2003-05-01"
        self.assertEqual(lines(r, "9", form="CR"), [325])
        r["spouse"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(lines(r, "9", form="CR"), [325])

    def test_young_worker_with_exempt_interest(self):
        """The federal investment income limit, 11,950, includes tax-exempt interest (Publication 596, Rule 6)."""
        r = single(9000, born="2003-05-01", under_25={"taxpayer": "not_student"})
        for amount, credit in ((11949, 325), (11950, 0)):
            r["tax_exempt_interest"] = [{"payer": "Example Bond Fund", "amount": amount, "colorado_exempt": amount}]
            self.assertEqual(lines(r, "9", form="CR"), [credit])

    def test_negative_income(self):
        """The booklet, line 1: "If your federal taxable income is a negative amount, enter the amount as negative". 5,000 less 15,750 is -10,750, and 20,000 of other states' interest makes 9,250."""
        r = single(5000)
        r["tax_exempt_interest"] = [{"payer": "Example Bond Fund", "amount": 20000, "colorado_exempt": 0}]
        self.assertEqual(lines(r, "1", "9", "10", "12"), [-10750, 20000, 9250, 9250])
        self.assertIn("-$10,750", " ".join(everything(r)["states"]["CO"]["notes"]) if "notes" in everything(r)["states"]["CO"] else str(everything(r)["notes"]))

    def test_young_worker_lines(self):
        """10,000 of repairs: 1,413 of self-employment tax, 707 of it deducted, so 9,293 earned. That's AGI too, so there's no second lookup."""
        r = single(born="2003-05-01", under_25={"taxpayer": "not_student"}, business_property_tax={})
        r["businesses"] = [business(10000)]
        TN = colorado(r)["TN"]
        self.assertEqual([TN.get(k, 0) for k in ("1", "9a", "9c", "9d", "9e", "12", "13", "14", "17", "18")], [0, 10000, 10000, 707, 9293, 9293, 649, 9293, 649, 325])
        self.assertNotIn("16", TN)

    def test_child_care(self):
        """Joint, 50,000, one child: the federal credit is 20% of 3,000, and Colorado gives half. The IRS table has 1,853 of tax on 18,500. Over 60,000 there's none."""
        r = pair(30000, 20000, kids=(2022,))
        r["care"] = day_care(5000, "dependent 1")
        st = colorado(r)
        self.assertEqual([st["CC"][k] for k in ("2e", "2f", "2g", "3", "4", "5", "6", "8", "9")], [5000, 30000, 20000, 5000, 50000, 600, 1853, 600, 300])
        self.assertEqual(st["CR"]["2"], 300)
        r["w2s"][0] = w2("taxpayer", "A", 40001)
        self.assertEqual(lines(r, "2", form="CR"), [0])

    def test_low_income_child_care(self):
        """No federal tax, so no federal credit. 25% of the cost, up to 500 for one child and 1,000 for two."""
        for years, cost, expected in (((2021,), 1600, 400), ((2021,), 4000, 500), ((2021, 2022), 3000, 750), ((2021, 2022), 6000, 1000)):
            r = single(20000, years, "hoh")
            r["care"] = day_care(cost, *[f"dependent {i + 1}" for i in range(len(years))])
            st = colorado(r)
            self.assertEqual((st["CR"]["2"], st["CC"]["12"], st["CC"]["6"]), (expected, expected, 0), (years, cost))
        r = single(25001, (2021,), "hoh")
        r["taxpayer"]["blind"] = True                       # 23,625 + 2,000, so there's still no tax
        r["care"] = day_care(1600, "dependent 1")
        self.assertEqual(lines(r, "2", form="CR"), [0])

    def test_care_providers(self):
        r = pair(30000, 20000, kids=(2022,))
        r["care"] = day_care(5000, "dependent 1", tax_exempt=True)
        self.stops(r, "electronically")
        r["care"] = day_care(5000, "dependent 1", address="5 Sample Road")
        self.asks(r, "address")
        r["care"] = day_care(5000, "dependent 1")
        del r["care"]["providers"][0]["tax_exempt"]
        self.asks(r, "tax_exempt")
        r["care"] = day_care(5000, "dependent 1")
        r["care"]["providers"] *= 3
        self.stops(r, "electronically")

    def test_care_workers_and_educators(self):
        r = pair(40000, 60000, care_workers={"taxpayer": "123456", "spouse": "direct_care"}, educator_credentials={"taxpayer": 2, "spouse": 6})
        self.assertEqual(lines(r, "10", "25", form="CR"), [1162 + 1743, 2400])
        r["w2s"][0] = w2("taxpayer", "A", 40001)                # one dollar over 100,000, but still under 150,000
        self.assertEqual(lines(r, "10", "25", form="CR"), [2905, 0])
        self.assertEqual(lines(single(75001, educator_credentials={}, care_workers={}), "10", "25", form="CR"), [0, 0])
        self.asks(pair(40000, care_workers={"taxpayer": "yes"}), "care_workers")
        self.asks(pair(40000, educator_credentials={"taxpayer": 7}), "educator_credentials")

    def test_disability(self):
        for wages, expected in ((10000, 1200), (10001, 1000), (15000, 800), (17500, 600), (20000, 400)):
            r = single(wages, disability_benefits=["social_security"])
            self.assertEqual(lines(r, "24", form="CR"), [expected], wages)
        self.assertEqual(lines(pair(32000, disability_benefits=["other_plan", "human_services"]), "24", form="CR"), [400])
        self.asks(single(20000, disability_benefits=None), "disability_benefits")
        self.assertEqual(lines(single(20001), "24", form="CR"), [0])

    def test_rebate_instead(self):
        """Someone who took the property tax, rent and heat rebate gets the sales tax refund with it, and can't have the disability credit too."""
        r = single(12000, born="1955-06-01", disability_benefits=["social_security"])
        self.asks(r, "applied_for_ptc_rebate")
        r["colorado"]["applied_for_ptc_rebate"] = True
        self.assertEqual((lines(r, "24", form="CR"), lines(r, "38")), ([0], [0]))
        r["colorado"]["applied_for_ptc_rebate"] = False
        self.assertEqual((lines(r, "24", form="CR"), lines(r, "38")), ([1000], [19]))
        self.assertTrue(any("DR 0104PTC" in n for n in everything(r)["notes"]))

    def test_long_term_care(self):
        """The Department's example: 46,000 taxable and a 1,200 joint policy is 150. Over 50,000 a couple needs two policies, or one that covers both. It can't be more than the tax."""
        joint = [{"premium": 1200, "covers_both": True}]
        self.assertEqual(lines(pair(77500, long_term_care_policies=joint), "17"), [150])
        self.assertEqual(lines(pair(77500, long_term_care_policies=[{"premium": 400, "covers_both": False}]), "17"), [100])
        self.assertEqual(lines(pair(100000, long_term_care_policies=[{"premium": 1200, "covers_both": False}]), "17"), [0])
        self.assertEqual(lines(pair(100000, long_term_care_policies=[{"premium": 1200, "covers_both": False}] * 2), "17"), [300])
        st = colorado(single(16750, long_term_care_policies=[{"premium": 1200, "covers_both": False}]))      # 1,000 taxable is 42 of tax: the middle of 900 to 1,000
        self.assertEqual((st["CR"]["43A"], st["CR"]["43B"], st["L"]["17"], st["L"]["21"]), (150, 42, 42, 0))
        self.stops(single(65750, long_term_care_policies=[{"premium": 1200, "covers_both": False}]), "exactly")

    def test_who_gets_the_sales_tax_refund(self):
        self.assertEqual(lines(single(60000, postmarked_by_extension_date=False), "38"), [0])
        self.assertEqual(lines(single(60000, prison_180_days=["taxpayer"]), "38"), [0])
        self.assertEqual(lines(pair(60000, prison_180_days=["spouse"]), "38"), [25])
        r = single(10000, born="2007-06-01", under_25={"taxpayer": "not_student"})
        self.assertEqual(lines(r, "38"), [0])
        r["w2s"][0]["state"][0]["tax"] = 100                    # under 18, but getting withholding back
        self.assertEqual(lines(r, "38"), [19])
        self.assertEqual(lines(single(20000, born="2007-06-01"), "38"), [19])       # under 18, but owes tax
        self.stops(single(10000, born="2007-01-01", under_25={"taxpayer": "not_student"}), "January 1")

    def test_promise_and_payments(self):
        """Refundable. 84,250 of taxable income is 3,707. 900 + 100 + 200 + 50 paid, and 25 back."""
        r = single(100000, promise_tuition_credit=900, credit_from_last_year=100, extension_payment=50)
        r["estimated_payments"]["colorado"] = 200
        self.assertEqual(lines(r, "25", "26", "27", "31", "33", "43"), [100, 200, 50, 900, 1250, 2432])
        self.assertEqual(lines(r, "21", form="CR"), [900])

    def test_state_refund(self):
        r = single(60000)
        r["state_refund"] = {"amount": 800, "itemized_last_year": True, "deducted_income_tax_last_year": True, "unusual": False, "line_5a": 4000, "line_5d": 9000, "line_5e": 9000, "line_17": 30000,
                             "filing_status_last_year": "single", "age_or_blind_boxes_last_year": 0}
        self.assertEqual(lines(r, "1", form="AD"), [800])

    def test_minimum_tax(self):
        """75,000 of wages and 200,000 of private activity bond interest from Colorado. The federal minimum tax would stop first, so only the check itself is tested."""
        from states.co import minimum_tax_applies
        self.assertFalse(minimum_tax_applies(200000, 88100, 0, 0, 7000, DATA))         # 3.47% of 111,900 is 3,883
        self.assertTrue(minimum_tax_applies(200000, 88100, 0, 0, 3882, DATA))
        self.assertTrue(minimum_tax_applies(200000, 88100, 10000, 5000, 4000, DATA))   # 116,900 is 4,056
        self.assertFalse(minimum_tax_applies(50000, 88100, 10000, 0, 0, DATA))

    def test_stops(self):
        for key in ("other_additions", "other_subtractions", "other_credits"):
            self.stops(single(60000, **{key: True}), "Colorado")
        r = pair(200000, 100000)
        self.stops(r, "300,000")

    def test_loss(self):
        """A business loss bigger than the wages: AGI is -4,000. The federal form shows 0 taxable income, but Colorado's booklet wants it as negative: -4,000 - 15,750. The sales tax refund still comes."""
        r = single(1000, business_property_tax={}, disability_benefits=[])
        r["businesses"] = [business(1000, expenses={"supplies": 6000})]
        self.assertEqual(lines(r, "1", "12", "13", "34", "37", "38", "42"), [-19750, -19750, 0, -4000, -4000, 19, 19])


@unittest.skipIf(setup_state.ready(2025, "CO") if "CO" in setup_state.KEYS else True, "Colorado forms not downloaded")
class Packet(unittest.TestCase):
    PRIVATE = {"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654", "dependent_ssns": ["000-11-2222", "000-11-3333"], "care_provider_ids": ["00-1234567"], "routing": "021000021", "account": "000123456789", "account_type": "checking"}

    def pages(self, r):
        x = engine.compute(copy.deepcopy(r))
        self.assertEqual(x["state_stops"], {})
        out = PdfReader(BytesIO(packet.build(r, x, prepare.clean_private(copy.deepcopy(self.PRIVATE), x["federal"]["deps"]), lambda key: setup_state.folder(2025, key), date(2026, 3, 1)))).pages
        text = [p.extract_text() for p in out]
        return text[next(i for i, t in enumerate(text) if "How to file your Colorado return" in t):]

    def test_every_form(self):
        r = pair(30000, 20000, kids=(2022, 2015), care_workers={"taxpayer": "123456"}, educator_credentials={"spouse": 1})
        r["care"] = day_care(5000, "dependent 1")
        r["itemized_deductions"] = {"charity_cash": 900}
        pages = self.pages(r)
        text = " ".join(pages[1:])
        for form, count in (("DR 0104 (10/03/25)", 8), ("DR 0104AD (09/15/25)", 3), ("DR 0104CR (09/24/25)", 9), ("DR 0104CN (09/17/25)", 2), ("DR 0347 (09/10/25)", 4), ("DR 1217 (07/29/25)", 2), ("DR 1703 (06/13/25)", 2)):
            self.assertEqual(text.count(form), count, form)
        self.assertNotIn("DO=NOT=SEND", text)
        self.assertNotIn("intentionally left blank", text)
        self.assertIn("80261-0005", pages[0])
        self.assertIn("driver", pages[0])
        self.assertIn("2441", text)

    def test_young_worker_form(self):
        text = " ".join(self.pages(single(9000, born="2003-05-01", under_25={"taxpayer": "not_student"}))[1:])
        self.assertEqual(text.count("DR 0104TN (09/10/25)"), 3)
        self.assertNotIn("DO=NOT=SEND", text)

    def test_payment(self):
        first = self.pages(single(100000))[0]
        self.assertIn("80261-0006", first)
        self.assertIn("2025 DR 0104", first)


if __name__ == "__main__":
    unittest.main()
