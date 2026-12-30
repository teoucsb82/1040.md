"""Indiana. The expected numbers come from the 2025 IT-40 instruction booklet, or were worked out by hand from the forms."""
import copy
import json
import re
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

DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/indiana.json").read_text(), parse_float=D)


class Worksheets(unittest.TestCase):
    def test_counties(self):
        """All 92, coded 01 to 92 in the order of the alphabet. The ten rates with a star on the 2025 chart changed since 2024."""
        chart = DATA["counties"]
        self.assertEqual(list(chart), [f"{i:02}" for i in range(1, 93)])
        names = [name.lower().replace("st.", "saint") for name, _ in chart.values()]
        self.assertEqual([n for n in names if n not in ("dekalb", "laporte", "lagrange", "lake", "lawrence")], sorted(n for n in names if n not in ("dekalb", "laporte", "lagrange", "lake", "lawrence")))
        self.assertEqual({name: rate for name, rate in chart.values() if name in ("Decatur", "Fayette", "Floyd", "Fulton", "Gibson", "Henry", "Jay", "Monroe", "Rush", "Switzerland")},
                         {"Decatur": ".0245", "Fayette": ".0282", "Floyd": ".0189", "Fulton": ".0288", "Gibson": ".013", "Henry": ".0202", "Jay": ".025", "Monroe": ".0214", "Rush": ".0215", "Switzerland": ".0145"})
        self.assertEqual([chart[k] for k in ("01", "07", "45", "49", "64", "92")],
                         [["Adams", ".016"], ["Brown", ".025234"], ["Lake", ".015"], ["Marion", ".0202"], ["Porter", ".005"], ["Whitley", ".016829"]])

    def test_unemployment(self):
        """Half of the income over $12,000, or $18,000 for a couple, is taxed, up to all of it. 5,000 with income of 15,000: 1,500 is taxed."""
        from states.in_ import untaxed_unemployment
        for paid, agi, status, expected in ((5000, 15000, "single", 3500), (5000, 12000, "single", 5000), (5000, 12001, "single", 4999), (5000, 21999, "hoh", 0), (5000, 21998, "qss", 1),
                                            (5000, 22000, "single", 0), (5000, 18000, "mfj", 5000), (5000, 20000, "mfj", 4000), (5000, 28000, "mfj", 0), (5000, -900, "single", 5000)):
            self.assertEqual(untaxed_unemployment(paid, agi, status, DATA), expected, (paid, agi, status))

    def test_civil_service(self):
        """The booklet's four examples: page 19, Matthew and Claire, and Marie. Then the $16,000 limit."""
        from states.in_ import civil_service
        for annuity, benefits, expected in ((6000, 1200, 4800), (13700, 17500, 0), (21900, 6300, 9700), (14500, 1200, 13300), (16000, 0, 16000), (16001, 0, 16000), (30000, 16000, 0)):
            self.assertEqual(civil_service(annuity, benefits, DATA), expected, (annuity, benefits))

    def test_elderly_credit(self):
        """Tables A and B, on both sides of each edge."""
        from states.in_ import elderly_credit
        for agi, both, one in ((-500, 140, 100), (999, 140, 100), (1000, 90, 50), (2999, 90, 50), (3000, 80, 40), (9999, 80, 40), (10000, 0, 0)):
            self.assertEqual((elderly_credit(agi, 2, DATA), elderly_credit(agi, 1, DATA)), (both, one), agi)
        self.assertEqual(elderly_credit(500, 0, DATA), 0)

    def test_lake_county(self):
        """Worksheet A below $18,000, worksheet B up to $18,599."""
        from states.in_ import lake_county
        for agi, paid, expected in ((17999, 900, 300), (17999, 250, 250), (-50, 900, 300), (18000, 900, 300), (18001, 900, 300), (18002, 900, 299), (18400, 900, 100), (18400, 60, 60), (18599, 900, 1), (18600, 900, 0)):
            self.assertEqual(lake_county(agi, paid, DATA), expected, (agi, paid))

    def test_combined_limit(self):
        """Page 47: Miranda's $200 and $300 with $360 of tax, then Matthew's $500 and $600 with $700."""
        from states.in_ import within
        self.assertEqual([within([200, 300], 360), within([500, 600], 700), within([50, 60], 40), within([10, 20], 30)], [[200, 160], [500, 200], [40, 0], [10, 20]])


def family(**indiana):
    r = json.loads((ROOT / "examples/states/in.json").read_text())
    r["indiana"].update(indiana)
    return r


def w2(owner, employer, wages, tax=0, local=0, state="IN", place="49", **more):
    base = min(wages, 176100)
    row = {"state": state, "wages": wages, "tax": tax, "local_wages": wages if local else 0, "local_tax": local, "locality": place if local else ""}
    return {"owner": owner, "employer": employer, "box1": wages, "box2": 0, "box3": base, "box4": round(base * .062, 2), "box5": wages,
            "box6": round(wages * .0145 + max(0, wages - 200000) * .009, 2), "state": [row], **more}


PLAIN = {"home_property_tax": [], "college_savings": []}


def single(wages=0, county="49", **indiana):
    r = json.loads((ROOT / "examples/single.json").read_text())
    f = family(**PLAIN)
    r.update(address=f["address"], states=f["states"], w2s=[w2("taxpayer", "Example Books", wages)] * bool(wages), estimated_payments={"federal": 0, "indiana": 0}, qbi_loss_carryforward=0)
    r["indiana"] = {**f["indiana"], "county_lived": {"taxpayer": county}, "county_worked": {"taxpayer": county}, **indiana}
    return r


def pair(a=0, b=0, children=0, **indiana):
    """A couple with wages of a and b."""
    r = family(**PLAIN)
    r["indiana"].update(indiana)
    kid = r["dependents"][0]
    r.update(dependents=[dict(kid, first=n) for n in ("Ana", "Leo", "Rosa", "Max")[:children]], interest=[], qbi_loss_carryforward=0, w2s=[w2("taxpayer", "A", a)] * bool(a) + [w2("spouse", "B", b)] * bool(b))
    return r


def everything(r):
    x = engine.compute(copy.deepcopy(r))
    if x["state_stops"]:
        raise AssertionError(x["state_stops"])
    return x


def indiana(r):
    return everything(r)["states"]["IN"]


def lines(r, *keys):
    L = indiana(r)["L"]
    return [L.get(k, 0) for k in keys]


def schedule(r, form, *keys):
    S = indiana(r)["S"][form]
    return [S.get(k, 0) for k in keys]


def notes(r):
    return " ".join(everything(r)["notes"])


def born(r, day, who="taxpayer"):
    r[who]["birth_date"] = day
    return r


def pension(box1, owner="taxpayer", kind="pension", **more):
    return {"owner": owner, "payer": "Example Pension Fund", "kind": kind, "code": "7", "box1": box1, "box2a": box1, **more}


def business(receipts, owner="taxpayer", **more):
    return {"owner": owner, "what": "Repairs", "code": "811490", "started_this_year": False, "cash_method": True, "materially_participates": True, "all_at_risk": True,
            "employees_or_equipment": False, "paid_contractors_600": False, "gross_receipts": receipts, **more}


NO_PLANS = {"military_retirement": {}, "federal_annuity": {}, "railroad_retirement": {}}


def retired(benefits=0, *pensions, **more):
    """Someone of 70 without wages."""
    r = born(single(0, **{**NO_PLANS, **more}), "1955-05-05")
    r["retirement_income"], r["ssa_1099"] = list(pensions), [{"owner": "taxpayer", "box5": benefits, "includes_earlier_years": False}] * bool(benefits)
    return r


def only_child(r, **more):
    """One child, 10 years old unless it says otherwise."""
    r["dependents"] = [dict(family()["dependents"][0], birth_date="2015-02-01", **more)]
    return r


class Indiana(unittest.TestCase):
    def stops(self, r, words):
        self.assertIn(words, engine.compute(r)["state_stops"].get("IN", "it didn't stop"))

    def missing(self, r, words):
        with self.assertRaises(engine.InputError) as e:
            engine.compute(r)
        self.assertIn(words, str(e.exception))


class Return(Indiana):
    def test_single(self):
        """50,000 - 1,000 = 49,000. 3% is 1,470 and Marion County's 2.02% is 989.80."""
        self.assertEqual(lines(single(50000), "1", "3", "5", "6", "7", "8", "9", "11", "26"), [50000, 50000, 50000, 1000, 49000, 1470, 990, 2460, 2460])

    def test_family(self):
        """65,602 less 1,900 of property tax and 40 of Treasury interest is 63,662. Exemptions are 2,000 + 2,000 + 3,000 = 7,000.
        3% of 56,662 is 1,699.86 and 2.02% is 1,144.57, so 2,845. Withheld 1,965 and 768 + 556 = 1,324. The 529 credit is 240."""
        r = family()
        self.assertEqual(lines(r, "1", "4", "5", "6", "7", "8", "9", "11", "12", "13", "14", "16", "21"), [65602, 1940, 63662, 7000, 56662, 1700, 1145, 2845, 3289, 240, 3529, 684, 684])
        self.assertEqual(schedule(r, "2", "2", "4", "12"), [1900, 40, 1940])
        self.assertEqual(schedule(r, "5", "1", "2", "13"), [1965, 1324, 3289])
        st = indiana(r)
        self.assertEqual((st["refund"], st["owed"]), (684, 0))

    def test_rounding(self):
        """3% of 1,050 is 31.50, up to 32. 3% of 1,049 is 31.47. In Gibson County 1.3% of 1,500 is 19.50 and of 1,499 is 19.49."""
        self.assertEqual(lines(single(2050), "8") + lines(single(2049), "8"), [32, 31])
        self.assertEqual(lines(single(2500, "26"), "9") + lines(single(2499, "26"), "9"), [20, 19])

    def test_someone_elses_dependent(self):
        """Still $1,000."""
        r = single(9000)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(lines(r, "6", "7", "8", "9"), [1000, 8000, 240, 162])

    def test_below_zero(self):
        """Income under the exemption: line 7 is a negative number, and there's no tax."""
        self.assertEqual(lines(single(600), "7", "8", "9", "11"), [-400, 0, 0, 0])
        r = single(2000)
        r["businesses"] = [business(100, expenses={"supplies": 6100})]
        self.assertEqual(lines(r, "1", "3", "5", "7", "8", "9"), [-4000, -4000, -4000, -5000, 0, 0])
        self.assertIn("IT-40NOL", notes(r))

    def test_federal_deductions_below_the_line(self):
        """Tips, overtime, car loan and the age deduction come after federal adjusted gross income. Indiana has its own from 2026 only."""
        r = single(50000)
        plain = lines(single(50000), "1", "11")
        r["extra_deductions"] = {"qualified_tips": [{"employer": "Example Books", "amount": 3000}], "qualified_overtime": 5000}
        self.assertEqual(lines(r, "1", "11"), plain)
        self.assertIn("Indiana doesn't have the federal deductions", notes(r))

    def test_payments(self):
        """2,460 of tax. 500 estimated, 200 with the extension and 60 left from last year go together on Schedule 5, line 4."""
        r = single(50000, credit_from_last_year=60, extension="indiana", extension_payment=200)
        r["estimated_payments"]["indiana"] = 500
        self.assertEqual(schedule(r, "5", "4", "13") + lines(r, "26"), [760, 760, 1700])

    def test_penalty_note(self):
        """1,000 or more after withholding. 2,460 - 1,460 is 1,000."""
        for held, said in ((1460, True), (1461, False)):
            r = single(50000)
            r["w2s"] = [w2("taxpayer", "A", 50000, held)]
            self.assertEqual("IT-2210" in notes(r), said, held)

    def test_use_tax(self):
        r = single(50000, use_tax=35)
        self.assertEqual(schedule(r, "4", "1", "4") + lines(r, "10", "11"), [35, 35, 35, 2495])
        self.missing(single(50000, use_tax="table"), "doesn't have a table")

    def test_even(self):
        r = single(50000)
        r["w2s"] = [w2("taxpayer", "A", 50000, 1470, 990)]
        self.assertEqual((indiana(r)["refund"], indiana(r)["owed"]), (0, 0))


class Exemptions(Indiana):
    def test_children(self):
        """1,000 for a dependent and 1,500 more for a child, or 3,000 more in the first year. With the couple's 2,000."""
        self.assertEqual(lines(pair(60000), "6") + lines(pair(60000, 0, 1), "6") + lines(pair(60000, 0, 4), "6"), [2000, 4500, 12000])
        self.assertEqual(lines(only_child(pair(60000), indiana_first_year=True), "6"), [6000])
        self.assertEqual(lines(only_child(pair(60000), indiana_child=False), "6"), [3000])

    def test_born_this_year(self):
        """There's no earlier year, so nobody asks."""
        r = pair(60000, 0, 1)
        r["dependents"][0].update(birth_date="2025-07-01")
        del r["dependents"][0]["indiana_first_year"]
        self.assertEqual(lines(r, "6"), [6000])
        r["dependents"][0].update(birth_date="2024-07-01")
        self.missing(r, "indiana_first_year")

    def test_ages(self):
        """Under 19, or a full-time student under 24, at the end of the year."""
        for day, student, disabled, expected in (("2007-01-01", False, False, 4500), ("2006-12-31", False, False, 3000), ("2006-12-31", True, False, 4500), ("2002-01-01", True, False, 4500), ("2001-12-31", True, True, 3000),
                                                 ("1998-03-03", False, True, 3000)):
            r = pair(60000, 0, 1)
            r["dependents"][0].update(birth_date=day, full_time_student=student, disabled=disabled)
            self.assertEqual(lines(r, "6"), [expected], (day, student))

    def test_adopted(self):
        """3,000 on top of the other 2,500. Two parents still get it once."""
        r = only_child(pair(60000), indiana_adopted_by=["spouse"])
        self.assertEqual(lines(r, "6"), [7500])
        r["dependents"][0]["indiana_adopted_by"] = ["taxpayer", "spouse"]
        self.assertEqual(lines(r, "6") + schedule(r, "3", "6"), [7500, 3000])
        r["dependents"][0]["indiana_adopted_by"] = True
        self.missing(r, "indiana_adopted_by")

    def test_questions_about_children(self):
        for key in ("indiana_child", "indiana_first_year", "indiana_adopted_by"):
            r = pair(60000, 0, 1)
            del r["dependents"][0][key]
            self.missing(r, key)
        r = pair(60000, 0, 1)               # a grown-up dependent isn't asked about
        d = r["dependents"][0]
        d.update(birth_date="1950-01-01", qualifying_child=False, relationship="Mother")
        for key in ("indiana_child", "indiana_first_year", "indiana_adopted_by"):
            del d[key]
        self.assertEqual(lines(r, "6"), [3000])

    def test_age_and_blind(self):
        """1,000 for each box, and 500 more at 65 with less than $40,000 on line 1."""
        for day, blind, wages, expected in (("1961-01-01", False, 39999, 2500), ("1961-01-01", False, 40000, 2000), ("1961-01-02", False, 30000, 1000), ("1980-01-01", True, 30000, 2000), ("1950-01-01", True, 30000, 3500)):
            r = born(single(wages), day)
            r["taxpayer"]["blind"] = blind
            self.assertEqual(lines(r, "6"), [expected], (day, blind, wages))
        r = born(born(pair(20000), "1950-01-01"), "1950-01-01", "spouse")
        self.assertEqual(schedule(r, "3", "1", "4", "5", "7"), [2000, 2000, 1000, 5000])


class Deductions(Indiana):
    def test_rent(self):
        """Emily's $4,800 is held to $3,000. Bill's $400 and $2,800 are too."""
        place = {"address": "", "landlord": "Example Homes, 5 Example Road, Muncie, IN 47302", "months": 12}
        for rents, expected in (([4800], 3000), ([2999], 2999), ([400, 2800], 3000), ([400, 1800], 2200)):
            self.assertEqual(schedule(single(50000, rent=[dict(place, paid=x) for x in rents]), "2", "1"), [expected], rents)
        self.missing(single(50000, rent=[{"paid": 400, "months": 3}]), "landlord")

    def test_property_tax(self):
        home = {"county": "49", "months": 12}
        for paid, expected in ((2500, 2500), (2501, 2500), (800.5, 801)):
            self.assertEqual(schedule(single(50000, home_property_tax=[dict(home, paid=paid)]), "2", "2"), [expected], paid)
        two = [dict(home, paid=900, months=4), {"county": "29", "months": 8, "paid": 1000}]
        self.assertEqual(schedule(single(50000, home_property_tax=two), "2", "2"), [1900])
        self.missing(single(50000, home_property_tax=[dict(home, county="Marion", paid=1)]), "county")

    def test_lake_county_choice(self):
        """With $900 of property tax. Line 7 without the deduction is 18,499: the credit is half of 101, or 51, and the deduction would only save 40.
        At 18,529 the credit is 36 and the deduction saves 41: 834 - 793."""
        home = [{"county": "45", "months": 12, "paid": 900}]
        r = single(19499, "45", home_property_tax=home)
        self.assertEqual(schedule(r, "2", "2") + schedule(r, "5", "7") + lines(r, "7"), [0, 51, 18499])
        r = single(19529, "45", home_property_tax=home)
        self.assertEqual(schedule(r, "2", "2") + schedule(r, "5", "7") + lines(r, "7"), [900, 0, 17629])
        self.assertEqual(schedule(single(10000, "45", home_property_tax=home), "5", "7"), [300])
        self.assertEqual(schedule(single(10000, "49", home_property_tax=[dict(home[0], county="49")]), "5", "7"), [0])

    def test_state_refund(self):
        """What the federal return taxed comes off."""
        r = single(50000)
        r["state_refund"] = {"amount": 700, "itemized_last_year": True, "deducted_income_tax_last_year": True, "unusual": False, "line_5a": 6000, "line_5d": 9000, "line_5e": 9000, "line_17": 22000,
                             "filing_status_last_year": "single", "age_or_blind_boxes_last_year": 0}
        self.assertEqual(lines(r, "1") + schedule(r, "2", "3"), [50700, 700])

    def test_us_interest(self):
        r = single(50000, us_government_dividends=30)
        r["interest"] = [{"payer": "US Treasury bills", "owner": "taxpayer", "amount": 100.4, "us_treasury": 100.4}]
        r["dividends"] = [{"payer": "Example Fund", "owner": "taxpayer", "ordinary": 50, "qualified": 0}]
        self.assertEqual(schedule(r, "2", "4"), [130])
        del r["indiana"]["us_government_dividends"]
        self.missing(r, "us_government_dividends")

    def test_social_security(self):
        """20,000 of benefits and a 30,000 pension: 0.85 x 6,000 + 4,500 = 9,600 is taxed by the IRS and not by Indiana."""
        r = retired(20000, pension(30000))
        self.assertEqual(lines(r, "1") + schedule(r, "2", "5"), [39600, 9600])

    def test_civil_service_annuity(self):
        """Claire, single: 16,000 - 6,300 = 9,700. Benefits taxed: half of 21,900 + 3,150 - 25,000, or 25. 21,925 - 9,725 - 2,500 = 9,700."""
        r = retired(6300, pension(21900), federal_annuity={"taxpayer": {"taxable": 21900, "surviving_spouse": False}})
        st = indiana(r)
        self.assertEqual(st["codes"]["2"], [("601", "CIVIL SERVICE ANNUITY", 9700)])
        self.assertEqual([st["L"][k] for k in ("1", "7", "8", "9")], [21925, 9700, 291, 196])

    def test_civil_service_age(self):
        """62 by December 31, or a surviving spouse of any age."""
        for day, widowed, expected in (("1963-12-31", False, 10000), ("1964-01-02", False, 0), ("1980-01-01", True, 10000)):
            r = born(retired(0, pension(10000), federal_annuity={"taxpayer": {"taxable": 10000, "surviving_spouse": widowed}}), day)
            self.assertEqual(sum(x for *_, x in indiana(r)["codes"]["2"]), expected, day)
        self.missing(retired(0, pension(9000), federal_annuity={"taxpayer": {"taxable": 10000, "surviving_spouse": False}}), "federal_annuity")

    def test_other_pensions(self):
        """Military retirement comes off in full (code 632), and railroad retirement on line 6."""
        r = retired(0, pension(30000), pension(8000), military_retirement={"taxpayer": 30000}, railroad_retirement={"taxpayer": 3000})
        self.assertEqual(indiana(r)["codes"]["2"], [("632", "MILITARY RETIREMENT", 30000)])
        self.assertEqual(schedule(r, "2", "6", "12"), [3000, 33000])
        for key in NO_PLANS:
            r = retired(0, pension(30000))
            del r["indiana"][key]
            self.missing(r, key)
        self.missing(retired(0, pension(3000), military_retirement={"taxpayer": 2000}, railroad_retirement={"taxpayer": 1001}), "more than the pensions")
        self.stops(retired(0, pension(9000), federal_annuity={"taxpayer": {"taxable": 5000, "surviving_spouse": False}}, railroad_retirement={"taxpayer": 1000}), "railroad")

    def test_ira_only(self):
        """An IRA can't be any of those, so nobody asks."""
        r = retired(0, pension(19000, kind="ira", nondeductible_contributions=False, converted_to_roth=False))
        for key in NO_PLANS:
            del r["indiana"][key]
        self.assertEqual(lines(r, "4"), [0])

    def test_military_pay(self):
        """Louis's $25,000 from the Army on line 7, and Brooklynn's $2,640 from the National Guard as code 621."""
        r = pair(25000, 2640, military_pay={"taxpayer": 25000}, guard_or_reserve_pay={"spouse": 2640})
        self.assertEqual(schedule(r, "2", "7", "12"), [25000, 27640])
        self.assertEqual(indiana(r)["codes"]["2"], [("621", "NATIONAL GUARD AND RESERVE", 2640)])
        self.missing(pair(25000, 2640, military_pay={"spouse": 2641}), "military_pay")

    def test_unemployment(self):
        """5,000 of benefits and 10,000 of wages: half of 15,000 - 12,000 is taxed, so 3,500 comes off."""
        r = single(10000)
        r["unemployment"] = [{"owner": "taxpayer", "payer": "Example Agency", "amount": 5000, "repaid": 0}]
        self.assertEqual(schedule(r, "2", "10"), [3500])

    def test_private_school(self):
        """Greg and Constance: two of three children, $2,000."""
        r = pair(80000, 0, 3, private_school_children=["Ana", "Leo"])
        self.assertEqual(schedule(r, "2", "8"), [2000])
        self.missing(pair(80000, 0, 1, private_school_children=["Zoe"]), "Zoe")
        r = single(50000)
        del r["indiana"]["private_school_children"]             # no children, no question
        self.assertEqual(lines(r, "4"), [0])

    def test_other_states_bonds(self):
        """Interest from another state's bonds is added. 300.40 less 100 of Indiana's own is 200.40."""
        r = single(50000)
        r["tax_exempt_interest"] = [{"payer": "Example Bond Fund", "owner": "taxpayer", "amount": 300.4, "indiana_exempt": 100}]
        self.assertEqual(schedule(r, "1", "3", "7") + lines(r, "2", "3"), [200, 200, 200, 50200])
        del r["tax_exempt_interest"][0]["indiana_exempt"]
        self.missing(r, "indiana_exempt")

    def test_too_many_codes(self):
        """Schedule 2 has room for three, and there are only three."""
        r = pair(20000, 0, guard_or_reserve_pay={"taxpayer": 1000}, military_retirement={"spouse": 5000}, federal_annuity={"taxpayer": {"taxable": 4000, "surviving_spouse": True}}, railroad_retirement={})
        r["retirement_income"] = [pension(5000, "spouse"), pension(4000)]
        self.assertEqual([c for c, *_ in indiana(r)["codes"]["2"]], ["601", "621", "632"])


class Credits(Indiana):
    def test_elderly(self):
        """Line 1 is 5,000: $40 for one person of 65, and $80 for two."""
        self.assertEqual(schedule(retired(0, pension(5000), long_prison_stay=False), "5", "5"), [40])
        r = born(born(pair(5000, long_prison_stay=False), "1950-01-01"), "1950-01-01", "spouse")
        self.assertEqual(schedule(r, "5", "5"), [80])
        self.assertEqual(schedule(born(r, "1980-01-01", "spouse"), "5", "5"), [40])
        self.missing(retired(0, pension(9999)), "long_prison_stay")
        self.assertEqual(schedule(retired(0, pension(10000)), "5", "5"), [0])
        self.assertEqual(schedule(retired(0, pension(5000), long_prison_stay=True), "5", "5"), [0])
        r = born(born(pair(5000, long_prison_stay=True), "1950-01-01"), "1950-01-01", "spouse")
        self.stops(r, "prison")
        r = only_child(retired(0, pension(5000), long_prison_stay=False))
        r.update(filing_status="hoh", married_but_lived_apart=True)
        self.stops(r, "files alone")

    def test_earned_income_letters(self):
        """Sections B-1 to B-3 of Schedule IN-EIC."""
        from states.in_ import eic_letters
        for word, day, student, expected in (("Daughter", "2015-02-01", False, "AAA"), ("adopted son", "2007-02-01", True, "ABA"), ("Grandson", "2025-02-01", False, "BAB"), ("step-daughter", "2004-02-01", True, "CCA"),
                                             ("Stepson", "2010-02-01", False, "CAA"), ("foster child", "2010-02-01", False, "DAA"), ("Niece", "1999-02-01", False, "EDA"), ("Stepbrother", "2001-02-01", True, "EDA")):
            self.assertEqual("".join(eic_letters({"relationship": word, "_born": date.fromisoformat(day), "full_time_student": student}, 2025)), expected, word)

    def test_earned_income(self):
        """Head of household with one child and wages of 30,000. The federal credit is 4,328 - 0.1598 x (30,025 - 23,350) = 3,261, and 10% is 326.
        Exemptions are 3,500, and 26,500 gives 795 + 535 = 1,330."""
        r = only_child(single(30000))
        r["filing_status"] = "hoh"
        r["taxpayer"].pop("spouse", None)
        x = everything(r)
        self.assertEqual(x["federal"]["f1040"]["27a"], 3261)
        self.assertEqual(schedule(r, "5", "6") + lines(r, "6", "7", "8", "9", "26"), [326, 3500, 26500, 795, 535, 1004])

    def test_college_gifts(self):
        """Half, up to $100, or $200 for a couple."""
        gift = {"college": "Butler University", "code": "4900", "date": "2025-05-01"}
        for amount, one, two in ((99, 50, 50), (200, 100, 100), (201, 100, 101), (500, 100, 200)):
            gifts = [dict(gift, amount=amount)]
            self.assertEqual(schedule(single(50000, college_gifts=gifts), "6", "4") + schedule(pair(50000, college_gifts=gifts), "6", "4"), [one, two], amount)
        self.missing(single(50000, college_gifts=[dict(gift, code="1234", amount=5)]), "1234")
        self.missing(single(50000, college_gifts=[dict(gift, date="2024-12-31", amount=5)]), "2025")
        self.stops(single(50000, college_gifts=[dict(gift, amount=5)] * 6), "five")

    def test_college_savings(self):
        """20% up to $1,500: John's $7,200 is 1,440."""
        for amount, expected in ((7200, 1440), (7500, 1500), (9000, 1500), (3, 1), (2, 0)):
            r = single(90000, college_savings=[{"yours": True, "college": amount, "school": 0}])
            self.assertEqual(sum(x for *_, x in indiana(r)["codes"]["6"]), expected, amount)
        r = single(90000, college_savings=[{"yours": True, "college": 7200, "school": 0}, {"yours": False, "college": 0, "school": 600}])
        self.assertEqual(indiana(r)["codes"]["6"], [("837", "INDIANA529 SAVINGS PLAN", 1500)])

    def test_educators(self):
        """Quincy's $314 is held to $100. Chris and Pat get 74 + 100."""
        self.assertEqual(indiana(single(50000, educator_supplies={"taxpayer": 314}))["codes"]["6"], [("861", "PUBLIC SCHOOL EDUCATOR", 100)])
        self.assertEqual(indiana(pair(50000, 40000, educator_supplies={"taxpayer": 74, "spouse": 214}))["codes"]["6"], [("861", "PUBLIC SCHOOL EDUCATOR", 174)])

    def test_state_credits_stop_at_the_state_tax(self):
        """Wages of 6,000: state tax 150 and county tax 101. Credits of 100, then 1,440 and 80: only 50 of the 529 credit fits."""
        r = single(6000, college_gifts=[{"college": "Butler University", "code": "4900", "date": "2025-05-01", "amount": 400}], college_savings=[{"yours": True, "college": 7200, "school": 0}], educator_supplies={"taxpayer": 80})
        self.assertEqual(schedule(r, "6", "4", "8") + lines(r, "8", "9", "13", "26"), [100, 150, 150, 101, 150, 101 - indiana(r)["S"]["5"].get("13", 0)])
        self.assertEqual(indiana(r)["codes"]["6"], [("837", "INDIANA529 SAVINGS PLAN", 50)])

    def test_local_tax_elsewhere(self):
        """50,000 of pay in Louisville. The county line is 49,000 x 2% = 980 in Clark County, and 2% of the pay is 1,000. It's the least of those and the tax paid."""
        for paid, expected in ((1100, 980), (700, 700)):
            r = single(50000, "10", county_worked={"taxpayer": "95"}, other_state_work={"taxpayer": {"state": "KY", "wages": 50000}}, local_tax_elsewhere=[{"place": "Louisville, KY", "income": 50000, "tax": paid}])
            self.assertEqual(schedule(r, "6", "1"), [expected], paid)
        r = single(50000, "10", other_state_work={"taxpayer": {"state": "KY", "wages": 20000}}, local_tax_elsewhere=[{"place": "Louisville, KY", "income": 20000, "tax": 440}])
        self.assertEqual(schedule(r, "6", "1", "8"), [400, 400])
        self.stops(single(50000, "10", local_tax_elsewhere=[{"place": "A", "income": 1, "tax": 1}] * 2), "more than one")


class Withholding(Indiana):
    def test_counties_on_one_w2(self):
        r = single(50000)
        w = r["w2s"][0]
        w["state"] = [{"state": "IN", "wages": 50000, "tax": 1470.4, "local_wages": 20000, "local_tax": 404, "locality": "49"}, {"state": "IN", "wages": 0, "tax": 0, "local_wages": 30000, "local_tax": 330.6, "locality": "29"}]
        st = indiana(r)
        self.assertEqual([st["S"]["5"][k] for k in ("1", "2")], [1470, 735])
        self.assertEqual([x[2:] for x in st["rows"]], [(50000, 1470, 20000, 404, "49"), (0, 0, 30000, 331, "29")])

    def test_box_19_is_asked_about(self):
        for key, words in (("local_tax", "local_tax"), ("locality", "locality"), ("local_wages", "local_wages")):
            r = family()
            del r["w2s"][0]["state"][0][key]
            self.missing(r, words)

    def test_1099s(self):
        """Rounded on each line of Schedule IN-W, then added."""
        r = retired(0, pension(30000, indiana_withheld=600.5, indiana_county_withheld=400.5, indiana_county="49"), pension(9000, indiana_withheld=100.5))
        self.assertEqual(schedule(r, "5", "1", "2", "13"), [702, 401, 1103])
        self.assertEqual([x[1] for x in indiana(r)["rows"]], ["R", "R"])
        self.missing(retired(0, pension(30000, indiana_county_withheld=400)), "indiana_county")

    def test_reciprocal_states(self):
        """Indiana taxes pay earned in Kentucky. Kentucky's withholding has to come back from Kentucky."""
        r = single(50000, "10", other_state_work={"taxpayer": {"state": "KY", "wages": 50000}})
        r["w2s"] = [w2("taxpayer", "Example Bourbon", 50000, 900, state="KY")]
        self.assertEqual(lines(r, "1", "8", "9", "12"), [50000, 1470, 980, 0])
        self.assertIn("KY", notes(r))
        r["indiana"]["other_state_work"] = {}
        self.missing(r, "other_state_work")
        r["indiana"]["other_state_work"] = {"taxpayer": {"state": "OH", "wages": 50000}}
        self.missing(r, "other_state_work")

    def test_local_tax_on_a_w2_elsewhere(self):
        r = single(50000, "10", other_state_work={"taxpayer": {"state": "KY", "wages": 50000}})
        r["w2s"] = [w2("taxpayer", "Example Bourbon", 50000, 0, 1100, state="KY", place="Louisville")]
        self.missing(r, "local_tax_elsewhere")

    def test_illinois_stops(self):
        self.stops(single(50000, "45", other_state_work={"taxpayer": {"state": "IL", "wages": 9000}}), "Illinois")
        self.missing(single(50000, other_state_work={"taxpayer": {"state": "TX", "wages": 9000}}), "other_state_work")


class Counties(Indiana):
    def test_rates(self):
        """49,000 in Porter (0.5%), Randolph (3%) and Brown (2.5234%) counties: 245, 1,470 and 1,236.466."""
        self.assertEqual([lines(single(50000, c), "9")[0] for c in ("64", "68", "07")], [245, 1470, 1236])

    def test_different_counties(self):
        self.stops(pair(50000, 0, county_lived={"taxpayer": "49", "spouse": "29"}), "different counties")

    def test_codes(self):
        self.stops(single(50000, "49", county_lived={"taxpayer": "00"}), "outside Indiana")
        self.missing(single(50000, "93"), "county_lived")
        self.missing(single(50000, county_worked={"taxpayer": "Marion"}), "county_worked")
        self.missing(pair(50000, county_lived={"taxpayer": "49"}), "county_lived")
        self.assertEqual(lines(single(50000, county_worked={"taxpayer": "94"}), "9"), [990])

    def test_perry_county(self):
        self.stops(single(50000, "62", county_worked={"taxpayer": "95"}), "Perry")
        self.assertEqual(lines(single(50000, "62"), "9"), [686])

    def test_post_office_box(self):
        r = single(50000)
        r["address"]["street"] = "P.O. Box 12"
        self.missing(r, "address_on_january_1")
        r["indiana"]["address_on_january_1"] = {"taxpayer": {"street": "7 Example Lane", "city": "Muncie", "state": "IN", "zip": "47302"}}
        self.assertEqual(lines(r, "7"), [49000])


class Stops(Indiana):
    def test_yes_answers(self):
        for key, words in (("other_addbacks", "Schedule 1"), ("other_deductions", "Schedule 2"), ("other_credits", "credit"), ("other_taxes", "Schedule 4")):
            self.stops(single(50000, **{key: True}), words)

    def test_extension(self):
        self.missing(single(50000, extension="yes"), "extension")


class Packet(Indiana):
    PRIVATE = {"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654", "dependent_ssns": ["000-11-2222", "000-11-3333"], "employer_ids": ["00-1234567", "00-7654321"],
               "routing": "021000021", "account": "000123456789", "account_type": "checking"}

    def pages(self, r, private=None):
        if setup_state.ready(2025, "IN"):
            self.skipTest("IN forms not downloaded")
        x = everything(r)
        r = copy.deepcopy(r)
        x = engine.compute(r)
        folder = lambda key: setup_state.folder(2025, key)  # noqa: E731
        p = prepare.clean_private(copy.deepcopy(private or {}), x["federal"]["deps"])
        pdf = packet.build(r, x, p, folder, date(2026, 3, 1))
        pages = [t.extract_text() for t in PdfReader(BytesIO(pdf)).pages]
        at = next(i for i, t in enumerate(pages) if "How to file your Indiana return" in t)
        return pages[at], pages[at + 1:]

    def test_order(self):
        """By sequence number: 02, 03, 03A, 04, 05, 06, 07, 10 and 26."""
        page, forms = self.pages(family(), self.PRIVATE)
        self.assertEqual(len(forms), 13)                # Form IT-40, Schedule CT-40 and Schedule IN-529 have a back
        self.assertEqual([x for t in forms for x in re.findall(r"Sequence\s+No\.\s*(\d\d[AB]?)", t)[:1]], ["02", "03", "03A", "04", "05", "06", "07", "10", "26"])
        self.assertIn("P.O. Box 40", page)
        self.assertIn("paper clip", page)
        self.assertIn("SAMPLE", forms[0])
        self.assertNotIn("65,602", " ".join(forms))
        self.assertIn("65602", forms[0])

    def test_losses_and_names(self):
        r = single(2000)
        r["taxpayer"].update(last="O'Shea-Lee", suffix="Jr.")
        r["businesses"] = [business(100, expenses={"supplies": 6100})]
        _, forms = self.pages(r)
        self.assertIn("-4000", forms[0])
        self.assertIn("-5000", forms[0])
        self.assertIn("OSHEA-LEE", forms[0])
        self.assertNotIn("(4,000)", forms[0])

    def test_two_rentals(self):
        """The second one goes on a sheet of its own."""
        place = {"landlord": "Example Homes", "months": 6, "address": "9 Example Court, Muncie"}
        page, forms = self.pages(single(50000, rent=[dict(place, paid=800), dict(place, paid=900, landlord="Sample Rentals")]))
        self.assertIn("Sample Rentals", " ".join(page.split()))
        self.assertIn("1700", forms[2])

    def test_payment_address(self):
        page, _ = self.pages(single(50000))
        self.assertIn("P.O. Box 7224", page)
        self.assertIn("2,460", page)


if __name__ == "__main__":
    unittest.main()
