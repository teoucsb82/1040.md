"""Nebraska. The expected numbers were worked out by hand from the 2025 Form 1040N, its booklet and the printed tax table."""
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

DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/nebraska.json").read_text(), parse_float=D)


class Worksheets(unittest.TestCase):
    def test_printed_table(self):
        """Rows copied from the printed table, at the bottom, the top and around every change of rate."""
        from states.ne import tax
        for status, rows in {"single": ((0, 0), (60, 0), (61, 3), (160, 3), (161, 5), (3960, 96), (3961, 99), (4061, 102), (4161, 105), (6561, 190), (13061, 418), (18160, 593), (77660, 3558), (77661, 3563), (77760, 3563)),
                             "mfj": ((61, 3), (7961, 197), (8061, 200), (8161, 204), (13061, 376), (18560, 565), (77560, 3075), (77561, 3080), (77661, 3085), (77760, 3085)),
                             "hoh": ((7461, 185), (7561, 188), (7661, 192), (13061, 381), (18560, 571), (77661, 3274))}.items():
            for income, expected in rows:
                self.assertEqual(tax(income, status, DATA), expected, (status, income))

    def test_over_the_table(self):
        """5.2% of 22,240 is 1,156.48, on top of 3,566, 3,088 or 3,276."""
        from states.ne import tax
        self.assertEqual([tax(100000, s, DATA) for s in ("single", "mfj", "qss", "hoh")], [4722, 4244, 4244, 4432])
        self.assertEqual([tax(x, "single", DATA) for x in (77761, 77769, 77770)], [3566, 3566, 3567])      # .052, .468 and .52

    def test_standard_deduction_chart(self):
        from states.ne import standard_deduction
        for status, chart in {"single": (8600, 10600, 12600), "mfj": (17200, 18850, 20500, 22150, 23800), "qss": (17200, 18850, 20500), "hoh": (12600, 14600, 16600)}.items():
            self.assertEqual([standard_deduction(n, status, DATA) for n in range(len(chart))], list(chart), status)

    def test_care_decimals(self):
        """Both decimals at each end of each row. 3,000 x .35 x 1.00 = 1,050. At 24,000: 3,000 x .30 = 900, x .80 = 720. At 29,000: 840 x .30 = 252."""
        from states.ne import care_credit
        for agi, federal, state in ((-500, 35, 100), (15000, 35, 100), (15001, 34, 100), (17000, 34, 100), (17001, 33, 100), (19001, 32, 100), (21001, 31, 100), (22000, 31, 100), (22001, 31, 90), (23000, 31, 90), (23001, 30, 80),
                                    (24001, 30, 70), (25001, 29, 60), (26001, 29, 50), (27001, 28, 40), (28000, 28, 40), (28001, 28, 30), (29000, 28, 30)):
            L = care_credit(3000, agi, DATA)
            self.assertEqual((L["8"], L["9"], L["10"]), (federal, state, 30 * federal), agi)
        self.assertEqual([care_credit(3000, x, DATA)["11"] for x in (15000, 24000, 29000)], [1050, 720, 252])
        self.assertEqual(care_credit(2345, 26500, DATA)["11"], 340)       # 2,345 x .29 = 680.05, and half of 680


def family(**nebraska):
    r = json.loads((ROOT / "examples/states/ne.json").read_text())
    r["nebraska"].update(nebraska)
    return r


def w2(owner, employer, wages, tax=0, state="NE", **more):
    base = min(wages, 176100)
    return {"owner": owner, "employer": employer, "box1": wages, "box2": 0, "box3": base, "box4": round(base * .062, 2), "box5": wages,
            "box6": round(wages * .0145 + max(0, wages - 200000) * .009, 2), "state": [{"state": state, "wages": wages, "tax": tax}], **more}


PLAIN = {"college_savings": 0, "property_tax_parcels": []}


def single(wages=0, tax=0, **nebraska):
    r, f = json.loads((ROOT / "examples/single.json").read_text()), family(**PLAIN)
    r.update(address=f["address"], states=f["states"], w2s=[w2("taxpayer", "Example Books", wages, tax)] * bool(wages), estimated_payments={"federal": 0, "nebraska": 0}, qbi_loss_carryforward=0)
    r["nebraska"] = {**f["nebraska"], **nebraska}
    return r


def pair(a=0, b=0, births=(), **nebraska):
    """A couple with wages of a and b."""
    r = family(**{**PLAIN, **nebraska})
    kid = r["dependents"][0]
    r.update(dependents=[dict(kid, first=n, birth_date=d) for n, d in zip(("Ana", "Leo", "Rosa", "Max"), births)], interest=[], qbi_loss_carryforward=0, w2s=[w2("taxpayer", "A", a)] * bool(a) + [w2("spouse", "B", b)] * bool(b))
    return r


def parent(wages, births=("2020-02-01",), **nebraska):
    """Head of household."""
    r = pair(wages, births=births, **nebraska)
    del r["spouse"]
    r["filing_status"] = "hoh"
    return r


def everything(r):
    x = engine.compute(copy.deepcopy(r))
    if x["state_stops"]:
        raise AssertionError(x["state_stops"])
    return x


def nebraska(r):
    return everything(r)["states"]["NE"]


def lines(r, *keys):
    L = nebraska(r)["L"]
    return [L.get(k, 0) for k in keys]


def schedule(r):
    return {k: x for k, x in nebraska(r)["S"].items() if x}


def notes(r):
    return " ".join(everything(r)["notes"])


def pension(box1, kind="other", owner="taxpayer", **more):
    return {"owner": owner, "payer": "Example Pension Fund", "kind": "pension", "code": "7", "box1": box1, "box2a": box1, "nebraska_kind": kind, **more}


def benefits(box5, owner="taxpayer", railroad=False):
    return {"owner": owner, "box5": box5, "includes_earlier_years": False, "nebraska_railroad": railroad}


def retired(ssa, *pensions, **more):
    r = single(0, **more)
    r["taxpayer"]["birth_date"] = "1950-05-05"
    r["retirement_income"], r["ssa_1099"] = list(pensions), ssa if isinstance(ssa, list) else [benefits(ssa)] * bool(ssa)
    return r


def itemizes(r, **items):
    r["itemized_deductions"] = {"mortgage_within_limits": True, **items}
    return r


def bonds(r, amount, exempt=0, payer="Example Fund"):
    r["tax_exempt_interest"] = r["tax_exempt_interest"] + [{"payer": payer, "amount": amount, "private_activity": 0, "nebraska_exempt": exempt}]
    return r


def care(r, expenses, who="dependent 1"):
    r["care"] = {"providers": [{"name": "Little Sample Preschool", "address": "88 Example Road, Lincoln, NE 68508", "household_employee": False, "relative_who_cannot_count": False, "paid": expenses}],
                 "people": [{"who": who, "expenses": expenses, "cannot_care_for_self": False}]}
    return r


class Nebraska(unittest.TestCase):
    def stops(self, r, words):
        self.assertIn(words, engine.compute(r)["state_stops"].get("NE", "it didn't stop"))

    def missing(self, r, words):
        with self.assertRaises(engine.InputError) as e:
            engine.compute(r)
        self.assertIn(words, str(e.exception))


class Return(Nebraska):
    def test_single(self):
        """58,000 - 8,600 = 49,400. The table row is 49,360 to 49,460, so tax on 49,410: 1,543.28 + 5.2% of 10,540 = 2,091. One exemption of 171."""
        self.assertEqual(lines(single(58000, 2300), "4", "5", "6", "10", "11", "14", "15", "17", "18", "34", "35", "36", "53", "55", "57", "58", "59", "60", "63"),
                         [1, 58000, 8600, 8600, 49400, 49400, 2091, 2091, 171, 171, 1920, 2300, 2300, 2300, 1920, 0, 0, 380, 380])

    def test_family(self):
        """The example. 60,102 - 17,200 = 42,902, less 40 of Treasury interest and 600 of college savings = 42,262. Tax on 42,310: 197.78 + 3.51% of 34,270 = 1,400.66.
        Four exemptions are 684, so 717. Withheld 700 + 400, a tenth of the federal earned income credit of 907 is 91, and 96 of community college tax: 1,287."""
        x = everything(family())
        self.assertEqual(x["federal"]["f1040"]["27a"], 907)
        st = x["states"]["NE"]
        self.assertEqual([st["L"].get(k, 0) for k in ("4a", "4b", "4c", "4", "5", "6", "10", "11", "13", "14", "15", "17", "18", "34", "35", "36", "44", "97", "98", "45", "53", "57", "60", "63")],
                         [1, 1, 2, 4, 60102, 17200, 17200, 42902, 640, 42262, 1401, 1401, 684, 684, 717, 1100, 91, 2, 907, 96, 1287, 717, 570, 570])
        self.assertEqual({k: x for k, x in st["S"].items() if x}, {"15": 40, "17": 40, "20": 600, "44": 640})
        self.assertEqual((st["refund"], st["owed"]), (570, 0))

    def test_head_of_household(self):
        """60,000 - 12,600 = 47,400. Tax on 47,410: 1,275.66 + 5.01% of 8,820 = 1,717.54. Two exemptions: 1,718 - 342."""
        self.assertEqual(lines(parent(60000), "4", "6", "14", "15", "35"), [2, 12600, 47400, 1718, 1376])

    def test_surviving_spouse(self):
        """The joint column and deduction, with one exemption and not two: 42,800. Tax on 42,810: 197.78 + 3.51% of 34,770 = 1,418.21."""
        r = parent(60000)
        r.update(filing_status="qss", spouse_death_year=2024)
        self.assertEqual(lines(r, "4a", "4b", "4", "6", "14", "15", "35"), [1, 0, 2, 17200, 42800, 1418, 1076])

    def test_age_and_blindness(self):
        """65 means born before January 2, 1961."""
        r = single(40000)
        for day, expected in (("1961-01-01", 10600), ("1961-01-02", 8600)):
            r["taxpayer"]["birth_date"] = day
            self.assertEqual(lines(r, "6"), [expected])
        r = pair(40000)
        r["taxpayer"].update(birth_date="1955-01-01", blind=True)
        r["spouse"].update(birth_date="1955-01-01")
        self.assertEqual(lines(r, "6"), [22150])

    def test_loss(self):
        """Line 5 is never blank, and line 11 can go below zero."""
        r = single(0)
        r["sales"] = [{"broker": "Example Brokerage", "term": "short", "proceeds": 1000, "cost": 9000, "on_1099b": True, "basis_reported_to_irs": True}]
        self.assertEqual(lines(r, "5", "11", "14", "15", "35", "59", "60"), [-3000, -11600, 0, 0, 0, 0, 0])


class Dependent(Nebraska):
    """Someone a parent can claim."""

    def claimed(self, wages):
        r = single(wages)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        return r

    def test_no_exemption_and_the_smaller_deduction(self):
        """7,000 of pay: the federal deduction is 7,450, less than 8,600. 9,000 of pay: 9,450, so 8,600 counts."""
        self.assertEqual(lines(self.claimed(7000), "4a", "4", "6", "14", "18"), [0, 0, 7450, 0, 0])
        self.assertEqual(lines(self.claimed(9000), "6", "14", "15"), [8600, 400, 10])       # row 360 to 460: 2.46% of 410

    def test_full_amount(self):
        """20,000 - 8,600 = 11,400. Tax on 11,410: 99.14 + 3.51% of 7,380 = 358.18, with no exemption credit."""
        self.assertEqual(lines(self.claimed(20000), "15", "18", "35"), [358, 0, 358])

    def test_one_spouse(self):
        """Only the other one gets an exemption."""
        r = pair(60000)
        r["spouse"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(lines(r, "4a", "4b", "4", "18", "6"), [1, 0, 1, 171, 17200])
        self.assertIn("$171", notes(r))             # the form says "can be claimed" and the booklet says "are claimed"

    def test_blind(self):
        """Federal: 1,350 + 2,000 = 3,350, with no pay. Nebraska's chart says 10,600."""
        r = self.claimed(0)
        r["taxpayer"]["blind"] = True
        r["interest"] = [{"payer": "Example Bank", "amount": 1000}]
        self.assertEqual(lines(r, "6"), [3350])

    def test_itemizing(self):
        """3,000 of pay: the federal deduction is 3,450. Medical costs of 5,000 less 7.5% of 3,000 are 4,775, so they itemize."""
        self.assertEqual(lines(itemizes(self.claimed(3000), medical_expenses=5000), "6", "7", "8", "9", "10"), [3450, 4775, 0, 4775, 4775])


class Itemized(Nebraska):
    def test_state_income_tax_comes_out(self):
        """Schedule A: 4,000 + 6,000 of taxes, 12,000 of interest and 2,000 of gifts = 24,000. Less 4,000 is 20,000. 100,000 - 20,000 = 80,000: 3,566 + 5.2% of 2,240 = 3,682."""
        r = itemizes(single(100000, 4000), real_estate_tax=6000, mortgage_interest=12000, charity_cash=2000)
        self.assertEqual(lines(r, "7", "8", "9", "10", "14", "15", "35"), [24000, 4000, 20000, 20000, 80000, 3682, 3511])

    def test_standard_deduction_wins(self):
        """10,000 of state tax and 7,000 of interest leaves 7,000."""
        r = itemizes(single(200000, 10000), mortgage_interest=7000)
        self.assertEqual(lines(r, "6", "7", "8", "9", "10"), [8600, 17000, 10000, 7000, 8600])

    def test_over_the_federal_limit(self):
        """45,000 of state tax when the federal return stops at 40,000: all 45,000 comes out. 40,000 + 30,000 - 45,000."""
        r = itemizes(pair(400000), mortgage_interest=30000)
        r["w2s"][0]["state"][0]["tax"] = 45000
        self.assertEqual(lines(r, "7", "8", "9", "10"), [70000, 45000, 25000, 25000])

    def test_sales_tax(self):
        """Line 8 is blank for people who deducted sales tax."""
        r = itemizes(single(100000, 1000), sales_tax=3000, real_estate_tax=6000, mortgage_interest=12000)
        self.assertEqual(lines(r, "7", "8", "9"), [21000, 0, 21000])

    def test_federal_standard(self):
        """Someone who takes the federal standard deduction can't itemize here, even with 15,000 to itemize."""
        r = itemizes(single(100000), real_estate_tax=6000, mortgage_interest=9000)
        self.assertEqual(lines(r, "7", "9", "10"), [0, 0, 8600])


class ScheduleI(Nebraska):
    def test_social_security(self):
        """19,800 is taxed: 85% of 18,000, plus 4,500. None of it here. 59,800 - 10,600 - 19,800 = 29,400. Tax on 29,410: 804.30 + 5.01% of 5,290 = 1,069.33."""
        r = retired(24000, pension(40000))
        self.assertEqual(everything(r)["federal"]["f1040"]["6b"], 19800)
        self.assertEqual(schedule(r), {"31": 19800, "44": 19800})
        self.assertEqual(lines(r, "14", "15", "35"), [29400, 1069, 898])

    def test_military(self):
        r = retired(0, pension(40000, "military"), pension(10000))
        self.assertEqual(schedule(r), {"32": 40000, "44": 40000})

    def test_civil_service(self):
        """All of it, or only the part from the older system."""
        self.assertEqual(schedule(retired(0, pension(40000, "civil_service"))), {"38": 40000, "44": 40000})
        self.assertEqual(schedule(retired(0, pension(40000, "civil_service", nebraska_part=30000))), {"38": 30000, "44": 30000})
        self.missing(retired(0, pension(40000, "civil_service", nebraska_part=50000)), "nebraska_part is more than")

    def test_railroad(self):
        """10,000 of 24,000 is .416667, written .41667. Times 19,800 is 8,250. The other 11,550 is Social Security. Railroad pensions come out too."""
        r = retired([benefits(14000), benefits(10000, railroad=True)], pension(40000))
        self.assertEqual(schedule(r), {"18": 8250, "31": 11550, "44": 19800})
        r = retired([benefits(24000, railroad=True)], pension(40000, "railroad"))
        self.assertEqual(schedule(r), {"18": 59800, "44": 59800})

    def test_kind_is_asked(self):
        r = retired(0, pension(1000))
        del r["retirement_income"][0]["nebraska_kind"]
        self.missing(r, "nebraska_kind")
        r = retired(24000, pension(40000))
        del r["ssa_1099"][0]["nebraska_railroad"]
        self.missing(r, "nebraska_railroad")

    def test_bonds(self):
        """1,500.60 of tax-exempt interest, 600.20 of it from Nebraska: 1,501 - 600."""
        r = bonds(single(58000), 1500.60, 600.20)
        self.assertEqual(schedule(r), {"1": 1501, "2": 600, "3": 901, "13": 901})
        self.assertEqual(lines(r, "12", "14"), [901, 50301])

    def test_government_interest(self):
        """1,200 from the Treasury and 40% of a fund's 1,000."""
        r = single(58000)
        r["interest"] = [{"payer": "US Treasury bills", "amount": 1200, "us_treasury": 1200}]
        r["dividends"] = [{"payer": "Example Bond Fund", "ordinary": 1000, "qualified": 0, "capital_gain_distributions": 0, "nebraska_us_government": 400}]
        self.assertEqual(schedule(r), {"15": 1200, "16": 400, "17": 1600, "44": 1600})
        del r["dividends"][0]["nebraska_us_government"]
        self.missing(r, "nebraska_us_government")

    def test_state_refund(self):
        r = single(58000)
        r["state_refund"] = {"amount": 800, "itemized_last_year": True, "deducted_income_tax_last_year": True, "unusual": False, "line_5a": 4000, "line_5d": 9000, "line_5e": 9000, "line_17": 30000,
                             "filing_status_last_year": "single", "age_or_blind_boxes_last_year": 0}
        self.assertEqual(schedule(r), {"14": 800, "44": 800})

    def test_savings(self):
        """10,000 for each on the form, and for both together in the law. The return uses the smaller and says so."""
        self.assertEqual(schedule(single(58000, college_savings=12000)), {"20": 10000, "44": 10000})
        r = single(58000, college_savings=7000, enable_savings=6000)
        self.assertEqual(schedule(r), {"20": 7000, "22": 3000, "44": 10000})
        self.assertIn("one $10,000 limit", notes(r))
        self.assertNotIn("one $10,000 limit", notes(single(58000, college_savings=7000, enable_savings=3000)))

    def test_other_subtractions(self):
        r = single(58000, other_subtractions={"employer_college_savings": 11000, "nebraska_agricultural_bonds": 100, "nifa_bonds": 200, "build_america_bonds": 300, "highway_bonds": 400, "national_guard": 5000, "medical_debt_relief_fund": 50,
                                              "tribal_income": 60})
        self.assertEqual(schedule(r), {"21": 10000, "28": 100, "29": 200, "30": 300, "37": 400, "41": 5000, "40": 50, "25": 60, "44": 16110})
        self.missing(single(58000, other_subtractions={"lottery": 5}), "lottery")

    def test_first_responder_premiums(self):
        """At least 60 at the end of the year. What they also itemized comes out: medical costs of 20,000 less 7.5% of 58,000 is 15,650, more than the premiums."""
        r = single(58000, other_subtractions={"first_responder_premiums": 6000})
        self.missing(r, "60")
        r["taxpayer"]["birth_date"] = "1965-12-31"
        self.assertEqual(schedule(r), {"36": 6000, "44": 6000})
        itemizes(r, medical_expenses=20000, mortgage_interest=9000)
        self.assertEqual(schedule(r), {})
        self.assertIn("line 36", notes(r))


class FederalLimit(Nebraska):
    """Line 35 can't be more than the federal tax before credits, if adjustments are under 5,000."""

    def test_limit(self):
        """16,000 - 8,600 = 7,400: 99.14 + 3.51% of 3,380 = 217.78, less 171 = 47. The federal tax on 250 is 26."""
        st = nebraska(single(16000))
        self.assertEqual((st["L"]["15"], st["L"]["35"], st["capped"]), (218, 26, True))
        st = nebraska(single(16750))        # 8,150: 99.14 + 3.51% of 4,080 = 242.35. The federal tax on 1,000 is 101
        self.assertEqual((st["L"]["35"], st["capped"]), (71, False))

    def test_early_withdrawal_counts(self):
        """10,000 out of an IRA at 45: federal extra tax 1,000, and 29.6% of that is 296. Federal tax on 0 is 0, plus the 1,000. Nebraska's is 1,400 of income: 2.46% of 1,410 = 35 + 296 - 171 = 160."""
        r = single(0)
        r["taxpayer"]["birth_date"] = "1980-08-20"
        r["retirement_income"] = [{"owner": "taxpayer", "payer": "Example IRA", "kind": "ira", "code": "1", "box1": 10000, "box2a": 10000, "nebraska_kind": "other", "nondeductible_contributions": False, "converted_to_roth": False, "early_exception": False}]
        self.assertEqual(lines(r, "15", "16b", "16c", "16", "17", "35"), [35, 1000, 1000, 296, 331, 160])

    def test_big_adjustments(self):
        """4,999 of other states' interest keeps the limit. 5,000 ends it: 12,400 of income is 99.14 + 3.51% of 8,380 = 393.28, less 171 = 222."""
        self.assertEqual(lines(bonds(single(16000), 4999), "35"), [26])
        self.assertEqual(lines(bonds(single(16000), 5000), "35"), [222])

    def test_booklet_and_law_disagree(self):
        """5,000 added and 1,000 taken out. The booklet looks at the 4,000 and the law at the 5,000."""
        self.stops(bonds(single(16000, college_savings=1000), 5000), "federal tax")
        self.assertEqual(lines(bonds(single(58000, college_savings=1000), 5000), "14"), [53400])       # no limit either way


class Credits(Nebraska):
    def test_nonrefundable_care(self):
        """Over 29,000: 25% of the federal credit. 3,000 x 20% = 600, and 150."""
        self.assertEqual(lines(care(parent(60000), 4000), "18", "23", "34", "35", "42"), [342, 150, 492, 1226, 0])

    def test_refundable_care(self):
        """24,000: 3,000 x .30 x .80 = 720. It doesn't need any federal tax."""
        st = nebraska(care(parent(24000), 4000))
        self.assertEqual((st["L"]["42"], st["L"].get("23", 0)), (720, 0))
        self.assertEqual({k: st["K"][k] for k in ("3", "4", "5", "6", "7", "8", "9", "10", "11")}, {"3": 3000, "4": 24000, "5": 24000, "6": 3000, "7": 24000, "8": 30, "9": 80, "10": 900, "11": 720})
        self.assertEqual([lines(care(parent(x), 4000), "42")[0] for x in (29000, 29001)], [252, 0])

    def test_care_benefits(self):
        """1,000 from the employer: 3,000 - 1,000 = 2,000 left. x .30 x .80 = 480."""
        r = care(parent(24000), 4000)
        r["w2s"][0]["box10"] = 1000
        r["care"]["benefits"] = {"carried_in": 0, "forfeited": 0, "expenses_incurred": 4000}
        st = nebraska(r)
        self.assertEqual({k: st["K"][k] for k in ("14", "17", "18", "19", "22", "23", "25", "27", "29", "30", "31", "32", "33", "3", "11")},
                         {"14": 1000, "17": 1000, "18": 4000, "19": 1000, "22": 1000, "23": 5000, "25": 1000, "27": 1000, "29": 3000, "30": 1000, "31": 2000, "32": 3000, "33": 2000, "3": 2000, "11": 480})

    def test_property_tax(self):
        """Each amount is rounded, then added: 259 + 275."""
        r = single(58000, property_tax_parcels=[{"tax_year": 2024, "county": "55", "community_college_tax": 259.40}, {"tax_year": 2025, "county": "55", "community_college_tax": 274.60}])
        self.assertEqual(lines(r, "45"), [534])
        self.stops(single(58000, property_tax_parcels=[{"tax_year": 2024, "county": "55", "community_college_tax": 1}] * 22), "21")
        self.missing(single(58000, property_tax_parcels=[{"tax_year": 2024, "community_college_tax": 1}]), "county")

    def test_people_credits(self):
        r = pair(60000, volunteer_responders=["taxpayer", "spouse"], stillborn_certificates=1)
        self.assertEqual(lines(r, "46", "47"), [500, 2000])
        self.missing(single(58000, volunteer_responders=["spouse"]), "volunteer_responders")

    def test_certified_credits(self):
        """The caregiver credit only goes against tax: 1,920 - 2,500 is 0. The others are paid out."""
        c = {"family_caregiver": {"amount": 2500, "certificate": "FC-1"}, "child_care": {"amount": 1000}, "early_childhood_staff": {"amount": 3000}, "reverse_osmosis": {"amount": 500}, "direct_support": {"amount": 500}}
        self.assertEqual(lines(single(58000, certified_credits=c), "32", "34", "35", "48", "49", "50", "51", "53", "60"), [2500, 2671, 0, 1000, 3000, 500, 500, 5000, 5000])
        self.missing(single(150001, certified_credits={"child_care": {"amount": 1000}}), "150,000")
        self.missing(single(58000, certified_credits={"solar": {"amount": 1000}}), "solar")


class Payments(Nebraska):
    def test_withholding_and_estimates(self):
        """W-2s on line 36, 1099s on line 37. Each line is rounded once: 100.30 + 100.30 is 201."""
        r = retired(0, pension(40000, nebraska_withheld=100.30), pension(10000, nebraska_withheld=100.30), credit_from_last_year=30, extension_payment=20)
        r["estimated_payments"]["nebraska"] = 400
        self.assertEqual(lines(r, "36", "37", "40", "53"), [0, 201, 450, 651])

    def test_use_tax(self):
        """The booklet's example: 1,500 in Scottsbluff is 83 + 23."""
        r = single(58000, 2300, use_tax={"purchases": 1500, "local_purchases": 1500, "local_code": "432"})
        self.assertEqual(lines(r, "91", "92", "93", "94", "58", "60"), [1500, 83, 1500, 23, 106, 274])
        self.assertEqual(lines(single(58000, use_tax={"purchases": 1500, "local_purchases": 0}), "58"), [83])
        self.missing(single(58000, use_tax=106), "purchases")
        self.missing(single(58000, use_tax={"purchases": 1500, "local_purchases": 1500, "local_code": "999"}), "local_code")

    def test_use_tax_where_the_rate_changed(self):
        r = {"purchases": 1000, "local_purchases": 1000, "local_code": "351"}
        self.missing(single(58000, use_tax=r), "Norfolk")
        self.assertEqual(lines(single(58000, use_tax=dict(r, local_rate="2")), "94"), [20])

    def test_refund_choices(self):
        """380 back: 100 to next year and 10 to wildlife."""
        self.assertEqual(lines(single(58000, 2300, apply_to_next_year=100, wildlife_donation=10), "60", "61", "62", "63"), [380, 100, 10, 270])
        self.missing(single(58000, 2300, apply_to_next_year=380, wildlife_donation=1), "refund")

    def test_under_two_dollars(self):
        """1,920 of tax. $1 either way isn't paid or refunded."""
        for held, line, owed, refund in ((1919, "59", 0, 0), (1918, "59", 2, 0), (1921, "63", 0, 0), (1922, "63", 0, 2)):
            st = nebraska(single(58000, held))
            self.assertEqual((st["L"][line], st["owed"], st["refund"]), (abs(1920 - held), owed, refund), held)

    def test_penalty_note(self):
        """Tax of 1,920. Owing less than 500, or having paid 90% (1,728), is safe."""
        for held, said in ((1420, True), (1421, False), (0, True)):
            self.assertEqual("Form 2210N" in notes(single(58000, held)), said, held)


class Stops(Nebraska):
    def test_stops(self):
        for change, words in (({"other_adjustments": True}, "Schedule I"), ({"other_credits": True}, "credit"), ({"foreign_adversarial_company": True}, "foreign")):
            self.stops(single(58000, **change), words)

    def test_another_state(self):
        r = single(58000)
        r["w2s"][0]["state"][0]["state"] = "IA"
        self.stops(r, "IA")

    def test_dependents_without_a_federal_credit(self):
        """High income takes away the whole federal credit. The form still counts the dependent and the law doesn't."""
        self.stops(pair(300000, 160000, births=("2015-02-01",)), "dependent")

    def test_district(self):
        self.missing(single(58000, high_school_district="5555999"), "high_school_district")


PRIVATE = {"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654", "dependent_ssns": ["000-11-2222", "000-11-3333", "000-11-4444", "000-11-5555"], "care_provider_ids": ["00-5556667"], "routing": "021000021", "account": "000123456789", "account_type": "savings"}


@unittest.skipIf(setup_state.ready(2025, "NE"), "NE forms not downloaded")
class Packet(Nebraska):
    def pages(self, r, **private):
        x = everything(r)
        private = {**PRIVATE, "dependent_ssns": PRIVATE["dependent_ssns"][:len(r["dependents"])], "care_provider_ids": PRIVATE["care_provider_ids"] * bool(r["care"]), **private}
        if "spouse" not in r:
            private.pop("spouse_ssn")
        pdf = packet.build(r, x, prepare.clean_private(private, x["federal"]["deps"]), lambda key: setup_state.folder(2025, key), date(2026, 3, 1))
        text = [" ".join(p.extract_text().split()) for p in PdfReader(BytesIO(pdf)).pages]
        return text[next(i for i, t in enumerate(text) if "How to file your Nebraska return" in t):]

    def test_refund(self):
        pages = self.pages(family())
        self.assertIn("PO Box 98912", pages[0])
        self.assertIn("parcel ID", pages[0])
        self.assertIn("every W-2 that shows Nebraska tax", pages[0])
        for spot in ("000-11-2222", "Ana", "Leo", "60,102", "42,262", "5 5 5 5 0 0 1"):
            self.assertIn(spot, pages[1])
        self.assertIn("570", pages[3])
        self.assertIn("600", pages[4])      # Schedule I
        self.assertIn("Form PTC", next(t for t in pages if "Community College Property Taxes Paid in 2025" in t).replace("FORM", "Form"))
        self.assertTrue(any("Form 1040" in t and "Nebraska" not in t for t in pages[5:]))        # the federal copy

    def test_payment(self):
        pages = self.pages(single(58000))
        self.assertIn("PO Box 98934", pages[0])
        self.assertIn("98903", pages[0])
        self.assertIn("1,920", pages[-1])
        self.assertIn("Payment Voucher", pages[-1])

    def test_lists(self):
        """The fourth child goes on a list, and so do two funds."""
        r = bonds(bonds(pair(90000, births=("2015-02-01", "2016-02-01", "2017-02-01", "2018-02-01")), 900, 100, "First Fund"), 800, 200, "Second Fund")
        text = next(t for t in self.pages(r) if "Lists for Form 1040N" in t and "How to file" not in t)
        for spot in ("Max, Sample, 000-11-5555", "First Fund", "$900", "Second Fund", "$200", "000-12-3456"):
            self.assertIn(spot, text)
        self.assertNotIn("Rosa", text)

    def test_care_form(self):
        r = care(parent(24000), 4000)
        text = next(t for t in self.pages(r) if "FORM 2441N" in t)
        for spot in ("Little Sample Preschool", "88 Example Road", "Lincoln, NE 68508", "Ana", "720", "005556667"):
            self.assertIn(spot, text)


if __name__ == "__main__":
    unittest.main()
