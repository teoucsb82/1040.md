"""Utah. The expected numbers were worked out by hand from the 2025 TC-40 instructions and the worksheets in them."""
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

DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/utah.json").read_text(), parse_float=D)


class Worksheets(unittest.TestCase):
    def test_taxpayer_credit(self):
        """Lines 16 to 20. Single: 6% of 15,750 is 945, less 1.3% of 58,000 - 18,213 = 39,787, which is 517.23. Then both sides of each starting amount.
        1.3% of 38 is 0.49 and of 39 is 0.51, so the credit drops a dollar between them."""
        from states.ut import taxpayer_credit
        self.assertEqual(taxpayer_credit(15750, 58000, "single", DATA), {"16": 945, "17": 18213, "18": 39787, "19": 517, "20": 428})
        for status, start in (("single", 18213), ("hoh", 27320), ("mfj", 36426), ("qss", 36426)):
            self.assertEqual([taxpayer_credit(10000, start + more, status, DATA)["20"] for more in (-5000, 0, 38, 39)], [600, 600, 600, 599], status)
        self.assertEqual(taxpayer_credit(15750, 90905, "single", DATA)["20"], 0)      # 1.3% of 72,692 is 945
        self.assertEqual(taxpayer_credit(15750, -3000, "single", DATA), {"16": 945, "17": 18213, "18": 0, "19": 0, "20": 945})

    def test_retirement_credit(self):
        """$450 each, less 2.5% of what's over 25,000 or 32,000. It's gone 18,000 later, or 36,000 for two."""
        from states.ut import retirement_credit
        for status, start in (("single", 25000), ("mfj", 32000), ("hoh", 32000), ("qss", 32000)):
            self.assertEqual([retirement_credit(1, start + more, status, DATA) for more in (-9000, 0, 19, 20, 4000, 17980, 18000, 30000)], [450, 450, 450, 449, 350, 0, 0, 0], status)
        self.assertEqual([retirement_credit(2, x, "mfj", DATA) for x in (32000, 50000, 67900, 68000)], [900, 450, 2, 0])
        self.assertEqual(retirement_credit(0, 5000, "single", DATA), 0)

    def test_social_security_credit(self):
        """4.5% of 17,000 is 765, less 2.5% of what's over 54,000 or 90,000."""
        from states.ut import social_security_credit
        for status, start in (("single", 54000), ("mfj", 90000), ("hoh", 90000), ("qss", 90000)):
            self.assertEqual([social_security_credit(17000, start + more, status, DATA) for more in (-9000, 0, 19, 20, 10000, 30600)], [765, 765, 765, 764, 515, 0], status)
        self.assertEqual(social_security_credit(0, 5000, "single", DATA), 0)

    def test_child_credit(self):
        """$1,000 each, less 10% of what's over the start."""
        from states.ut import child_credit
        for status, start in (("single", 43000), ("hoh", 43000), ("mfj", 54000), ("qss", 54000)):
            self.assertEqual([child_credit(1, start + more, status, DATA) for more in (-9000, 0, 4, 5, 6100, 9994, 9995, 20000)], [1000, 1000, 1000, 999, 390, 1, 0, 0], status)
        self.assertEqual(child_credit(3, 74000, "mfj", DATA), 1000)
        self.assertEqual(child_credit(0, 5000, "mfj", DATA), 0)

    def test_health_credit(self):
        """4.5% of 5,000 is 225. The most is 300 alone, 600 for a couple and 900 with dependents: 6,666 x 4.5% is 299.97 and 7,000 is 315."""
        from states.ut import health_credit
        for paid, status, dependents, expected in ((5000, "single", 0, 225), (6666, "single", 0, 300), (7000, "single", 0, 300), (13000, "mfj", 0, 585), (13400, "mfj", 0, 600), (7000, "single", 1, 315), (19000, "hoh", 1, 855), (30000, "mfj", 2, 900), (0, "mfj", 0, 0)):
            self.assertEqual(health_credit(paid, status, dependents, DATA), expected, (paid, status, dependents))


def family(**utah):
    r = json.loads((ROOT / "examples/states/ut.json").read_text())
    r["utah"].update(utah)
    return r


def w2(owner, employer, wages, tax=0, state="UT", **more):
    base = min(wages, 176100)
    return {"owner": owner, "employer": employer, "box1": wages, "box2": 0, "box3": base, "box4": round(base * .062, 2), "box5": wages,
            "box6": round(wages * .0145 + max(0, wages - 200000) * .009, 2), "state": [{"state": state, "wages": wages, "tax": tax}], **more}


PLAIN = {"my529_credit": 0}


def single(wages=0, tax=0, **utah):
    r = json.loads((ROOT / "examples/single.json").read_text())
    f = family(**PLAIN)
    r.update(address=f["address"], states=f["states"], w2s=[w2("taxpayer", "Example Books", wages, tax)] * bool(wages), estimated_payments={"federal": 0, "utah": 0}, qbi_loss_carryforward=0)
    r["utah"] = {**f["utah"], **utah}
    return r


def pair(a=0, b=0, births=(), **utah):
    """A couple with wages of a and b."""
    r = family(**PLAIN)
    r["utah"].update(utah)
    kid = r["dependents"][0]
    r.update(dependents=[dict(kid, first=n, birth_date=d) for n, d in zip(("Ana", "Leo", "Rosa", "Max"), births)], interest=[], qbi_loss_carryforward=0, w2s=[w2("taxpayer", "A", a)] * bool(a) + [w2("spouse", "B", b)] * bool(b))
    return r


def parent(births, *pensions, **utah):
    """Head of household, living on a pension."""
    r = pair(births=births, **utah)
    del r["spouse"]
    r.update(filing_status="hoh", retirement_income=list(pensions))
    return r


def everything(r):
    x = engine.compute(copy.deepcopy(r))
    if x["state_stops"]:
        raise AssertionError(x["state_stops"])
    return x


def utah(r):
    return everything(r)["states"]["UT"]


def lines(r, *keys):
    L = utah(r)["L"]
    return [L.get(k, 0) for k in keys]


def codes(r, part):
    return utah(r)["A"][part]


def notes(r):
    return " ".join(everything(r)["notes"])


def born(r, day, who="taxpayer"):
    r[who]["birth_date"] = day
    return r


def pension(box1, kind="other", owner="taxpayer", **more):
    return {"owner": owner, "payer": "Example Pension Fund", "kind": "pension", "code": "7", "box1": box1, "box2a": box1, "utah_kind": kind, **more}


def benefits(box5, owner="taxpayer", railroad=False):
    return {"owner": owner, "box5": box5, "includes_earlier_years": False, "utah_railroad": railroad}


def retired(ssa, *pensions, year=1950, **more):
    r = born(single(0, **more), f"{year}-05-05")
    r["retirement_income"], r["ssa_1099"] = list(pensions), [benefits(ssa)] * bool(ssa)
    return r


def itemizes(r, **items):
    r["itemized_deductions"] = {"mortgage_within_limits": True, **items}
    return r


class Utah(unittest.TestCase):
    def stops(self, r, words):
        self.assertIn(words, engine.compute(r)["state_stops"].get("UT", "it didn't stop"))

    def missing(self, r, words):
        with self.assertRaises(engine.InputError) as e:
            engine.compute(r)
        self.assertIn(words, str(e.exception))


class Return(Utah):
    def test_single(self):
        """4.5% of 58,000 is 2,610. The taxpayer credit is 428, from the worksheet test. 2,610 - 428 = 2,182."""
        self.assertEqual(lines(single(58000, 2300), "4", "6", "9", "10", "11", "12", "13", "15", "16", "18", "19", "20", "22", "25", "27", "32", "33", "38", "42", "41"),
                         [58000, 58000, 58000, 2610, 0, 15750, 15750, 15750, 945, 39787, 517, 428, 2182, 2182, 2182, 2182, 2300, 2300, 118, 0])

    def test_family(self):
        """The example. Income is 60,102, less 40 of Treasury interest: 4.5% of 60,062 is 2,702.79. Two children are 4,222, and 6% of 35,722 is 2,143.
        1.3% of 60,062 - 36,426 = 23,636 is 307.27, so the credit is 1,836 and the tax 867.
        Leo is 4: 1,000 - 10% of 6,102 is 390. A fifth of the federal earned income credit of 907 is 181. With 54 for my529 that's 625. Tax 242, withheld 700 + 400."""
        x = everything(family())
        self.assertEqual(x["federal"]["f1040"]["27a"], 907)
        st = x["states"]["UT"]
        self.assertEqual([st["L"].get(k, 0) for k in ("2a", "2b", "2c", "2d", "4", "8", "9", "10", "11", "12", "13", "16", "18", "19", "20", "22", "24", "25", "27", "32", "33", "42")],
                         [2, 0, 0, 2, 60102, 40, 60062, 2703, 4222, 31500, 35722, 2143, 23636, 307, 1836, 867, 625, 242, 242, 242, 1100, 858])
        self.assertEqual((st["A"], st["refund"], st["owed"]), ({"1": {}, "2": {"71": 40}, "3": {"20": 54, "AM": 181, "AT": 390}, "4": {}}, 858, 0))

    def test_dependents(self):
        """16 and under go on 2a, older ones on 2b, and a baby counts twice."""
        r = pair(90000, births=("2025-12-31", "2009-01-01", "2008-12-31", "2008-01-01"))
        self.assertEqual(lines(r, "2a", "2b", "2c", "2d", "11"), [2, 2, 1, 5, 10555])

    def test_statuses(self):
        """60,000 with one child of 10: 6% of 23,625 + 2,111 is 1,544, less 1.3% of 32,680 = 425. As a surviving spouse, 2,017 less 1.3% of 23,574 = 306."""
        r = single(60000)
        r.update(filing_status="hoh", dependents=pair(1, births=("2015-02-01",))["dependents"])
        self.assertEqual(lines(r, "17", "20", "22"), [27320, 1119, 1581])
        r.update(filing_status="qss", spouse_death_year=2024)
        self.assertEqual(lines(r, "17", "20", "22"), [36426, 1711, 989])

    def test_exempt(self):
        """Line 21: income no higher than the standard deduction, plus the federal deduction for seniors, but not the older extras for age."""
        for r, exempt in ((single(15750), True), (single(15751), False), (retired(0, pension(21750), year=1955), True), (retired(0, pension(21751), year=1955), False)):
            st = utah(r)
            self.assertEqual((st["exempt"], st["L"]["22"]), (exempt, 0 if exempt else st["L"]["10"] - st["L"]["20"] if st["L"]["10"] > st["L"]["20"] else 0))

    def test_exempt_with_tax_on_the_lines(self):
        """Senior couple with 43,000: 31,500 + 12,000 is 43,500, so nothing's due even though line 10 minus line 20 isn't zero.
        4.5% of 43,000 is 1,935. 6% of 31,500 + 3,200 is 2,082, less 1.3% of 6,574 = 85. With 1,935 - 1,997 it's zero anyway, so give them bond interest of 9,000 to tax."""
        r = born(born(pair(), "1955-05-05"), "1955-05-05", "spouse")
        r["retirement_income"] = [pension(43000)]
        r["tax_exempt_interest"] = [{"payer": "Example Bond Fund", "amount": 9000, "utah_exempt": 0}]
        st = utah(r)
        self.assertEqual([st["L"][k] for k in ("6", "10", "20", "22", "27")], [52000, 2340, 1880, 0, 0])      # 2,082 - 1.3% of 15,574 = 202
        self.assertTrue(st["exempt"])
        r["retirement_income"] = [pension(43501)]
        st = utah(r)
        self.assertEqual((st["exempt"], st["L"]["10"], st["L"]["20"], st["L"]["22"]), (False, 2363, 1873, 490))      # 52,501: 2,362.5 and 16,075 x 1.3% = 209

    def test_someone_elses_dependent(self):
        """Wages of 5,000 and 900 of interest. The federal deduction is 5,450. 4.5% of 5,900 is 265.50, less 6% of 5,450 = 327. Only 450 is over the limit, so not exempt."""
        r = single(5000)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        r["interest"] = [{"payer": "Example Bank", "amount": 900}]
        st = utah(r)
        self.assertEqual(([st["L"][k] for k in ("10", "12", "16", "20", "22")], st["exempt"]), ([266, 5450, 327, 327, 0], False))
        r["interest"][0]["amount"] = 400
        self.assertTrue(utah(r)["exempt"])

    def test_payments(self):
        r = pair(50000, 30000, credit_from_last_year=75, extension_payment=40)
        r["w2s"][0]["state"][0]["tax"], r["w2s"][1]["state"][0]["tax"] = 1500.5, 800.4
        r["estimated_payments"]["utah"] = 200
        r["retirement_income"] = [pension(2000, owner="spouse", utah_withheld=90)]
        self.assertEqual(lines(r, "33", "34", "38"), [2391, 315, 2706])       # 1,501 + 800 + 90

    def test_use_tax(self):
        self.assertEqual(lines(single(58000, use_tax=20), "27", "31", "32", "41"), [2182, 20, 2202, 2202])
        self.missing(single(58000, use_tax="table"), "use_tax")

    def test_less_than_zero(self):
        r = single(0)
        r["sales"] = [{"broker": "Example Brokerage", "term": "long", "proceeds": 1000, "cost": 11000, "on_1099b": True, "basis_reported_to_irs": True}]
        self.assertEqual(lines(r, "4", "6", "9", "10", "18", "22", "27"), [-3000, -3000, -3000, 0, 0, 0, 0])

    def test_election_fund(self):
        self.assertEqual(utah(single(58000))["fund"], {"taxpayer": "N"})
        self.assertEqual(utah(single(58000, election_fund={"taxpayer": "f"}))["fund"], {"taxpayer": "F"})
        self.assertEqual(utah(single(10000, election_fund={"taxpayer": "D"}))["fund"], {"taxpayer": "N"})      # it takes $2 of tax
        self.missing(single(58000, election_fund={"taxpayer": "X"}), "election_fund")


class Income(Utah):
    def test_other_states_bonds(self):
        r = single(40000)
        r["tax_exempt_interest"] = [{"payer": "Example Bond Fund", "amount": 500, "utah_exempt": 120}]
        self.assertEqual((codes(r, "1"), lines(r, "5", "6", "9")), ({"57": 380}, [380, 40380, 40380]))
        del r["tax_exempt_interest"][0]["utah_exempt"]
        self.missing(r, "utah_exempt")

    def test_government_interest(self):
        r = single(40000, us_government_dividends=70)
        r["interest"] = [{"payer": "Treasury", "amount": 500, "us_treasury": 500}]
        r["dividends"] = [{"payer": "Example Fund", "ordinary": 100, "qualified": 0}]
        self.assertEqual((codes(r, "2"), lines(r, "8", "9")), ({"71": 570}, [570, 40030]))

    def test_state_refund(self):
        r = single(60000)
        r["state_refund"] = {"amount": 700, "itemized_last_year": True, "deducted_income_tax_last_year": True, "unusual": False, "line_5a": 3000, "line_5d": 5000, "line_5e": 5000, "line_17": 30000,
                             "filing_status_last_year": "single", "age_or_blind_boxes_last_year": 0}
        self.assertEqual(lines(r, "4", "6", "7", "9"), [60700, 60700, 700, 60000])

    def test_railroad(self):
        """Benefits of 20,000 with 40,000 of pension: 17,000 is taxed federally. On a blue RRB-1099, Utah taxes none of it, and there's no Social Security credit."""
        r = retired(0, pension(30000), pension(10000, "railroad"))
        self.assertEqual(codes(r, "2"), {"78": 10000})
        r["ssa_1099"] = [benefits(20000, railroad=True)]
        self.assertEqual((codes(r, "2"), lines(r, "4", "9")), ({"78": 27000}, [57000, 30000]))
        self.assertNotIn("AH", codes(r, "3"))
        r["ssa_1099"].append(benefits(5000))
        self.stops(r, "railroad")
        del r["ssa_1099"][1]["utah_railroad"]
        self.missing(r, "utah_railroad")

    def test_kinds_are_asked(self):
        r = retired(0, pension(30000))
        del r["retirement_income"][0]["utah_kind"]
        self.missing(r, "utah_kind")


class Itemizing(Utah):
    def test_income_tax_comes_out(self):
        """Mortgage interest 20,000, property tax 4,000 and 5,000 withheld make 29,000. Line 14 takes the 5,000 out: 6% of 24,000 is 1,440, less 1.3% of 101,787 = 1,323."""
        r = itemizes(single(120000, 5000), mortgage_interest=20000, real_estate_tax=4000)
        self.assertEqual(lines(r, "12", "13", "14", "15", "16", "19", "20", "22"), [29000, 29000, 5000, 24000, 1440, 1323, 117, 5283])

    def test_sales_tax_stays(self):
        r = itemizes(single(80000, 100), mortgage_interest=30000, sales_tax=900)
        self.assertEqual(lines(r, "12", "14"), [30900, 0])

    def test_standard_deduction(self):
        self.assertEqual(lines(itemizes(single(80000, 3000), mortgage_interest=2000), "12", "14"), [15750, 0])

    def test_law_and_form_differ(self):
        """The 2025 law takes out at most 10,000 of income tax and the form takes out what's deducted. It only matters when the credit isn't zero."""
        r = itemizes(pair(200000), mortgage_interest=50000, real_estate_tax=4000)
        r["w2s"][0]["state"][0]["tax"] = 10000
        self.assertEqual(lines(r, "14", "20"), [10000, 1114])      # 6% of 54,000 is 3,240, less 1.3% of 163,574 = 2,126
        r["w2s"][0]["state"][0]["tax"] = 11000
        self.stops(r, "10,000")
        r["w2s"][0]["state"][0]["tax"] = 5000
        r["itemized_deductions"]["real_estate_tax"] = 38000             # 43,000 is held to 40,000
        self.stops(r, "10,000")
        r = itemizes(single(300000, 13000), mortgage_interest=20000)
        self.assertEqual(lines(r, "14", "20"), [13000, 0])


class Credits(Utah):
    def test_social_security(self):
        """Pension 30,000 and benefits of 20,000: 9,600 is taxed. 4.5% of 39,600 is 1,782. The taxpayer credit is 1,065 - 1.3% of 21,387 = 278, so 787.
        The Social Security credit is 432 and the retirement credit 450 - 2.5% of 14,600 = 85. Only one is allowed: 995 - 432 = 563."""
        r = retired(20000, pension(30000))
        self.assertEqual((codes(r, "3"), lines(r, "10", "20", "22", "27")), ({"AH": 432}, [1782, 787, 995, 563]))

    def test_retirement_credit_wins(self):
        """Pension 24,000 and benefits of 8,000: 1,500 is taxed, worth 68. The retirement credit is 450 - 13 = 437, more than the tax of 1,148 - 970 = 178."""
        r = retired(8000, pension(24000))
        self.assertEqual((codes(r, "3"), lines(r, "22", "24", "27")), ({"18": 437}, [178, 437, 0]))
        self.assertEqual(utah(r)["claiming_18"], ["taxpayer"])
        self.assertNotIn("18", codes(born(r, "1953-01-01"), "3"))
        self.assertIn("18", codes(born(r, "1952-12-31"), "3"))

    def test_one_older_spouse(self):
        """Only the one born by the end of 1952 gets $450. Pension 45,000, less 13,000 x 2.5% = 325: 125."""
        r = born(born(pair(), "1950-01-01"), "1960-01-01", "spouse")
        r["retirement_income"] = [pension(45000)]
        self.assertEqual((codes(r, "3"), utah(r)["claiming_18"]), ({"18": 125}, ["taxpayer"]))

    def test_military(self):
        """4.5% of 35,000 is 1,575. It beats the retirement credit, and it goes with the Social Security credit."""
        self.assertEqual(codes(retired(0, pension(35000, "military")), "3"), {"AJ": 1575})
        self.assertEqual(codes(retired(20000, pension(20000, "military"), pension(10000)), "3"), {"AH": 432, "AJ": 900})
        r = born(pair(60000), "1970-01-01")
        r["retirement_income"] = [pension(1010, "military"), pension(1010, "military", "spouse")]
        self.assertEqual(codes(r, "3"), {"AJ": 90})      # 45.45 each, rounded on each person's worksheet

    def test_bond_interest_counts_once(self):
        """The credit's own income takes out code 57 and puts all tax-exempt interest back. Benefits are 85% taxed: 17,000. Pension 40,000 + 17,000 + 3,000 is 60,000, 6,000 over 54,000: 765 - 150."""
        r = retired(20000, pension(40000))
        r["tax_exempt_interest"] = [{"payer": "Example Bond Fund", "amount": 3000, "utah_exempt": 1000}]
        self.assertEqual((codes(r, "1"), codes(r, "3")), ({"57": 2000}, {"AH": 615}))

    def test_children_of_five(self):
        """Born January 1, 2020 is 5 at the end of 2025. Born the day before is 6."""
        self.assertEqual(codes(pair(60000, births=("2020-01-01",)), "3").get("AT"), 400)
        self.assertNotIn("AT", codes(pair(60000, births=("2019-12-31",)), "3"))

    def test_small_child_without_the_child_credit(self):
        """A niece of 4 who isn't a qualifying child gets the $500 federal credit. The booklet and the law don't say the same about Utah's."""
        r = pair(60000, births=("2021-02-01",))
        r["dependents"][0].update(relationship="Niece", qualifying_child=False)
        self.stops(r, "5 or younger")

    def test_earned_income(self):
        """A fifth of the federal credit, but no more than Utah wages."""
        r = pair(50000, births=("2015-02-01", "2016-02-01"))
        whole = round(everything(r)["federal"]["f1040"]["27a"] / 5)
        self.assertEqual(codes(r, "3")["AM"], whole)
        r["w2s"][0]["state"][0]["wages"] = 60
        self.assertEqual(codes(r, "3")["AM"], 60)
        r["w2s"][0]["state"] = []
        self.assertNotIn("AM", codes(r, "3"))

    def test_health(self):
        self.assertEqual(codes(single(58000, health_insurance={"paid": 5000, "claimed_last_year": False}), "3"), {"23": 225})
        last = {"paid": 5000, "claimed_last_year": True, "repaid_last_year": 400, "credit_last_year": 1000}
        self.assertEqual(codes(single(58000, health_insurance=last), "3"), {"23": 198})       # 4.5% of 4,400
        for key in last:
            self.missing(single(58000, health_insurance={k: x for k, x in last.items() if k != key}), key)

    def test_health_premiums_on_schedule_a(self):
        """Medical costs of 6,000 on income of 58,000: 7.5% is 4,350, so 1,650 is deducted and can't count again. 4.5% of 3,350 is 150.75."""
        asked = {"paid": 5000, "claimed_last_year": False}
        r = itemizes(single(58000, health_insurance=asked), medical_expenses=6000, mortgage_interest=20000)
        self.missing(r, "in_medical_expenses")
        self.assertEqual(codes(itemizes(single(58000, health_insurance=asked), mortgage_interest=20000), "3"), {"23": 225})       # nothing medical on Schedule A
        asked["in_medical_expenses"] = 5000
        self.assertEqual(codes(r, "3"), {"23": 151})
        asked["in_medical_expenses"] = 1000
        self.assertEqual(codes(r, "3"), {"23": 180})
        r["itemized_deductions"]["mortgage_interest"] = 0
        del asked["in_medical_expenses"]
        self.assertEqual(codes(r, "3"), {"23": 225})

    def test_able(self):
        self.assertEqual((codes(single(58000, able_contributions=1000), "4"), lines(single(58000, able_contributions=1000), "25", "26", "27")), ({"63": 45}, [2182, 45, 2137]))

    def test_at_home_parent(self):
        """Head of household with a baby and a 50,000 pension. 4.5% is 2,250. 6% of 23,625 + 4,222 is 1,671, less 1.3% of 22,680 = 295: 1,376. Tax 874, child credit 1,000 - 700 = 300, and 100 more for staying home."""
        r = parent(("2025-06-01",), pension(50000))
        self.missing(r, "at_home_parent")
        r["utah"]["at_home_parent"] = True
        self.assertEqual((codes(r, "3"), codes(r, "4"), lines(r, "20", "22", "25", "27")), ({"AT": 300}, {"01": 100}, [1376, 874, 574, 474]))
        r["utah"]["at_home_parent"] = False
        self.assertEqual(codes(r, "4"), {})
        for change in ({"retirement_income": [pension(50001)]}, {"retirement_income": [pension(46000)], "w2s": [w2("taxpayer", "A", 3001)]}):
            self.assertEqual(codes({**r, **change, "utah": {k: x for k, x in r["utah"].items() if k != "at_home_parent"}}, "4"), {})
        r.update(retirement_income=[pension(46000)], w2s=[w2("taxpayer", "A", 3000)])
        r["utah"]["at_home_parent"] = True
        self.assertEqual(codes(r, "4"), {"01": 100})

    def test_twelve_months(self):
        """Born December 31, 2024 is 12 months old on the last day of 2025. For the rest of that December the booklet isn't clear, so say so."""
        self.missing(parent(("2024-12-31",), pension(50000)), "at_home_parent")
        r = parent(("2024-12-30",), pension(50000))
        self.assertEqual(codes(r, "4"), {})
        self.assertIn("at-home parent", notes(r))
        self.assertNotIn("at-home parent", notes(parent(("2024-11-30",), pension(50000))))

    def test_nothing_is_asked_without_tax(self):
        """Credits can't be refunded, so with no tax there's nothing to ask."""
        r = single(10000)
        for key in ("my529_credit", "able_contributions", "health_insurance"):
            del r["utah"][key]
        self.assertEqual(lines(r, "22", "24", "27"), [0, 0, 0])

    def test_too_many_codes(self):
        """Part 3 has five lines."""
        r = pair(70000, births=("2021-02-01", "2022-02-01", "2023-02-01"), my529_credit=20, health_insurance={"paid": 900, "claimed_last_year": False})
        r["w2s"][0].update(w2("taxpayer", "A", 30000))
        r["retirement_income"], r["ssa_1099"] = [pension(20000, "military")], [benefits(20000, "spouse")]
        self.stops(r, "five")


class Stops(Utah):
    def test_what_isnt_covered(self):
        self.stops(single(58000, other_adjustments=True), "TC-40A")
        self.stops(single(58000, other_credits=True), "credit")
        self.stops({**single(58000), "w2s": [w2("taxpayer", "A", 5000, state="ID")]}, "ID")

    def test_renters_are_told(self):
        """66 by the end of 2025, with income of 44,221 or less, or a surviving spouse. Tax-exempt interest and all of Social Security count."""
        self.assertIn("TC-90CB", notes(retired(0, pension(44221), year=1959)))
        self.assertNotIn("TC-90CB", notes(retired(0, pension(44222), year=1959)))
        self.assertNotIn("TC-90CB", notes(retired(0, pension(30000), year=1960)))
        self.assertNotIn("TC-90CB", notes(retired(20000, pension(24222), year=1959)))


PRIVATE = {"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654", "dependent_ssns": ["000-11-2222", "000-11-3333"], "employer_ids": ["00-1234567", "00-7654321"],
           "routing": "021000021", "account": "000123456789", "account_type": "checking"}


@unittest.skipIf(setup_state.ready(2025, "UT"), "UT forms not downloaded")
class Packet(unittest.TestCase):
    def pages(self, r, private=PRIVATE):
        x = everything(r)
        pdf = packet.build(r, x, prepare.clean_private(private, x["federal"]["deps"]), lambda key: setup_state.folder(2025, key), date(2026, 3, 1))
        text = [" ".join(p.extract_text().split()) for p in PdfReader(BytesIO(pdf)).pages]
        return text[next(i for i, t in enumerate(text) if "How to file your Utah return" in t):]

    def test_refund(self):
        pages = self.pages(family())
        self.assertEqual(len(pages), 5)         # the steps, TC-40 without its blank page 3, TC-40A page 1 and TC-40W page 1
        self.assertIn("84134-0260", pages[0])
        for spot in ("000123456", "000987654", "MARIA T", "5555550100", "84601", "60102", "242", "858", "021000021"):
            self.assertIn(spot, " ".join(pages[1:3]).replace("Maria", "MARIA"))
        for spot in ("001234567", "11111111111WTH", "Example Hospital", "88 Example Road", "Provo, UT 84601", "24000", "400", "1100"):
            self.assertIn(spot, pages[4])
        self.assertNotIn("Write in", pages[0])

    def test_payment(self):
        pages = self.pages(single(58000))
        self.assertEqual(len(pages), 4)         # the steps, TC-40 and the coupon
        self.assertIn("84134-0266", pages[0])
        self.assertIn("2182", pages[3])
        self.assertIn("TC-547", pages[0])

    def test_five_withholding_forms(self):
        r = single(58000)
        r["w2s"] = [w2("taxpayer", f"Shop {n}", 10000, 100) for n in range(1, 6)]
        pages = self.pages(r, {})
        slips = [t for t in pages if "Shop" in t]
        self.assertEqual([len([n for n in range(1, 6) if f"Shop {n}" in t]) for t in slips], [4, 1])
        self.assertIn("500", slips[0])
        self.assertIn("Write in", pages[0])


if __name__ == "__main__":
    unittest.main()
