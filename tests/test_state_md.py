"""Maryland. The expected numbers come from the 2025 Form 502 booklet's own examples and tables, or were worked out by hand from the forms."""
import copy
import json
import sys
import unittest
from datetime import date
from decimal import Decimal
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/do-my-taxes/scripts"))
from pypdf import PdfReader  # noqa: E402

import engine  # noqa: E402
import packet  # noqa: E402
import prepare  # noqa: E402
import setup_state  # noqa: E402

DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/maryland.json").read_text())
EXAMPLE = json.loads((ROOT / "examples/states/md.json").read_text())


def person(first, born):
    return {"first": first, "last": "Sample", "birth_date": born, "occupation": "Clerk", "blind": False, "can_be_claimed_as_dependent": False}


def family(status="mfj", pay=((38000, 2150), (27500, 1480)), kids=0, born="1985-04-12", place="1600", **more):
    """A made-up household with no other income. pay is (wages, Maryland tax withheld) for each person."""
    r = copy.deepcopy(EXAMPLE)
    r.update(filing_status=status, interest=[], w2s=[], dependents=r["dependents"][:kids], taxpayer=person("Maria", born))
    if status == "mfj":
        r["spouse"] = person("James", born)
    else:
        r.pop("spouse")
    for who, (wages, tax) in zip(("taxpayer", "spouse"), pay):
        if wages:
            r["w2s"].append({"owner": who, "employer": f"Example {who}", "box1": wages, "box2": 0, "box3": min(wages, 176100), "box4": round(min(wages, 176100) * .062, 2), "box5": wages, "box6": round(wages * .0145, 2),
                             "state": [{"state": "MD", "wages": wages, "tax": tax}]})
    r["maryland"].update(subtractions=[], subdivision=place)
    r["maryland"].update(more.pop("maryland", {}))
    r.update(more)
    return r


def run(r):
    x = engine.compute(copy.deepcopy(r))
    return x["states"].get("MD"), x["state_stops"].get("MD"), x


class Worksheets(unittest.TestCase):
    def test_tax_table(self):
        """Rows printed on booklet pages 25 to 31."""
        from states.md import tax
        for low, expected in ((0, 0), (49, 0), (50, 1), (74, 1), (75, 2), (100, 3), (149, 3), (250, 6), (3000, 91), (6050, 236), (12200, 528), (45000, 2086), (57200, 2666)):
            for status in ("single", "mfj"):
                self.assertEqual(tax(low, status, DATA), expected, low)

    def test_tax_worksheet(self):
        """Schedules 17A. $100,000 is 90 + 4.75% of 97,000. A couple's $225,000 is 8,322.50 + 5.25% of 50,000."""
        from states.md import tax
        for income, single, joint in ((100000, 4698, 4698), (100100, 4703, 4702), (125000, 5948, 5885), (125100, 5953, 5890), (150000, 7260, 7073), (150100, 7266, 7078), (175000, 8635, 8323), (225000, 11385, 10948),
                                      (250000, 12760, 12323), (250100, 12766, 12328), (300000, 15635, 15073), (300100, 15641, 15078), (500000, 27135, 26573)):
            self.assertEqual((tax(income, "single", DATA), tax(income, "hoh", DATA)), (single, joint), income)

    def test_local_tax(self):
        """Montgomery 3.2%. Anne Arundel has a table and brackets. Frederick has one rate for all of it, picked by income."""
        from states.md import local_tax
        for income, place, status, expected in (
                (43362, "16", "mfj", 1388), (40000, "12", "single", 1060), (100000, "10", "single", 3300), (0, "02", "single", 0), (20, "02", "single", 1), (60, "02", "mfj", 2), (3000, "02", "mfj", 82), (9000, "02", "single", 244),
                (400000, "02", "single", 11640), (100000, "02", "single", 2820), (100000, "02", "qss", 2760), (480000, "02", "mfj", 13932), (400100, "02", "single", 11643),
                (25000, "11", "single", 563), (25001, "11", "single", 688), (50001, "11", "single", 1480), (150000, "11", "single", 4440), (150001, "11", "single", 4800), (100000, "11", "mfj", 2750), (100001, "11", "mfj", 2960), (250001, "11", "hoh", 8000)):
            self.assertEqual(local_tax(income, place, status, DATA), expected, (income, place, status))

    def test_every_county_has_a_rate(self):
        """24 jurisdictions. The chart is on booklet page 17."""
        from states.md import local_rate
        chart = {"01": 3.03, "03": 3.2, "04": 3.2, "05": 3.2, "06": 3.2, "07": 3.03, "08": 2.74, "09": 3.03, "10": 3.3, "12": 2.65, "13": 3.06, "14": 3.2, "15": 3.2, "16": 3.2, "17": 3.2, "18": 3.2, "19": 3.2, "20": 3.2,
                 "21": 2.4, "22": 2.95, "23": 3.2, "24": 2.25, "02": 2.7, "11": 2.25}
        self.assertEqual({c: float(local_rate(0, c, "single", DATA)) for c in chart}, chart)
        self.assertEqual({c[:2] for c in DATA["subdivisions"]}, set(chart))
        self.assertEqual(DATA["subdivisions"]["1609"], "City of Rockville")
        self.assertEqual(DATA["subdivisions"]["0100"], "Allegany County")

    def test_exemptions(self):
        """Pat and Chris Jones on booklet page 11: $800 each at $180,000, and $3,200 each at $140,000."""
        from states.md import exemption
        for agi, status, claimed, expected in ((180000, "mfj", False, 800), (140000, "mfj", False, 3200), (150000, "hoh", False, 3200), (150001, "qss", False, 1600), (175001, "mfj", False, 800), (200000, "mfj", False, 800), (200001, "mfj", False, 0),
                                               (100000, "single", False, 3200), (100001, "single", False, 1600), (125001, "single", False, 800), (150001, "single", False, 0), (5000, "single", True, 0)):
            self.assertEqual(exemption(agi, status, claimed, DATA), expected, (agi, status))

    def test_care_chart(self):
        """The ends and some middle rows of the chart in the 502CR instructions."""
        from states.md import care_percent
        for agi, single, joint in ((30000, "32.00", "32.00"), (30001, "31.68", "32.00"), (32001, "31.36", "32.00"), (38000, "30.72", "32.00"), (50001, "28.48", "31.68"), (56001, "27.52", "31.04"), (112100, "18.56", "25.28"), (112101, "0", "25.28"), (174300, "0", "18.56"), (174301, "0", "0")):
            self.assertEqual([care_percent(agi, s, DATA) for s in ("hoh", "mfj")], [Decimal(single), Decimal(joint)], agi)

    def test_child_credit(self):
        """$500 a child, less $50 for each $1,000 or part of it over $15,000."""
        from states.md import child_credit
        for agi, n, expected in ((15000, 2, 1000), (15001, 1, 450), (16100, 1, 400), (24000, 3, 150), (24001, 3, 0), (-500, 1, 500)):
            self.assertEqual(child_credit(agi, n, DATA), expected, agi)

    def test_itemized(self):
        """The Comptroller's examples: $8,000 of property tax and $4,000 of income tax means $2,000 comes back out, under last year's $10,000 cap. Income of $250,000 takes off 7.5% of 50,000."""
        from states.md import itemized
        base = {"5a_sales": False, "5a": 4000, "5b": 8000, "5c": 0, "5e": 10000, "17": 20000}
        self.assertEqual(itemized(base, 90000, DATA), {"17a": 20000, "17b": 2000, "17c": 0, "17": 18000})
        self.assertEqual(itemized(dict(base, **{"5e": 12000}), 250000, DATA), {"17a": 20000, "17b": 4000, "17c": 3750, "17": 12250})
        self.assertEqual(itemized(dict(base, **{"5a_sales": True}), 90000, DATA)["17"], 20000)
        self.assertEqual(itemized(dict(base, **{"5b": 11000}), 90000, DATA)["17b"], 0)

    def test_pension_exclusion(self):
        from states.md import pension_exclusion
        for pension, benefits, expected in ((30000, 20000, 21200), (15000, 20000, 15000), (50000, 0, 41200), (50000, 41200, 0), (50000, 45000, 0)):
            self.assertEqual(pension_exclusion(pension, benefits, DATA), expected)


class Returns(unittest.TestCase):
    def test_example(self):
        """65,602 of income. Off: 40 Treasury interest + 1,200 college plan + 300 dues + 1,200 for two incomes = 2,740, so 62,862. Less 6,700 and 4 x 3,200 is 43,362.
        State: the row at 43,350 is 90 + 4.75% x 40,375 = 2,008. Rockville: 3.2% = 1,388. Withheld 2,150 + 1,480.40 = 3,630. The refund is 234."""
        st, stop, _ = run(EXAMPLE)
        L = st["L"]
        self.assertEqual([L[k] for k in ("1", "13", "14", "15", "16", "17", "19", "20", "21", "28", "34", "41")], [65602, 1540, 1200, 2740, 62862, 6700, 12800, 43362, 2008, 1388, 3396, 3630])
        self.assertEqual((st["refund"], st["owed"]), (234, 0))
        self.assertEqual(st["codes"], [("xb", 1200), ("yc", 300), ("ab", 40)])

    def test_earned_income_credit_with_children(self):
        """Wages 32,000, one parent, two children. Taxable 32,000 - 6,700 - 9,600 = 15,700: tax 90 + 4.75% x 12,725 = 694. Half the federal credit is more than that, so nothing is left. 45% of it, less 694, comes back.
        Baltimore City takes 3.2% x 15,700 = 502, less 32% of the federal credit."""
        st, _, x = run(family("hoh", [(32000, 900)], kids=2, place="0400"))
        L, E = st["L"], x["federal"]["f1040"]["27a"]
        self.assertGreater(E, 4000)
        self.assertEqual((L["21"], L["22"], L["27"]), (694, engine.dollars(E * .5 + .001), 0))
        self.assertEqual((L["28"], L["29"], L["33"]), (502, engine.dollars(E * .32), 0))
        self.assertEqual(L["44"], engine.dollars(E * .45 + .001) - 694)
        self.assertEqual(L.get("23", 0), 0)
        self.assertTrue(st["eic_child"] and not st["eic_only_here"])

    def test_no_child_gets_the_whole_credit(self):
        """Age 30, wages 16,000. Federal: 7.65% x (19,104 - 16,025) = 236. Taxable 16,000 - 3,350 - 3,200 = 9,450: tax 90 + 4.75% x 6,475 = 398. 398 - 236 = 162.
        Income is over the poverty level for one, 15,650, so no poverty credit. Howard County: 302 - 32% x 236 = 76 is 226."""
        st, _, x = run(family("single", [(16000, 500)], born="1995-03-01", place="1400"))
        L = st["L"]
        self.assertEqual(x["federal"]["f1040"]["27a"], 236)
        self.assertEqual([L[k] for k in ("20", "21", "22", "27", "28", "29", "33", "34")], [9450, 398, 236, 162, 302, 76, 226, 388])
        self.assertEqual(L.get("23", 0), 0)

    def test_dependent_with_social_security(self):
        """Tax-General 10-805(b): a dependent files when federal gross income, after Maryland's additions and subtractions, passes the level. Social Security starts inside it and comes off once: 16,500 is over 15,750."""
        r = family("single", [(16500, 500)], born="1990-03-01")
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        plain = run(r)[0]
        r["ssa_1099"] = [{"owner": "taxpayer", "box5": 22000, "includes_earlier_years": False}]
        st = run(r)[0]
        self.assertGreater(st["L"]["11"], 0)
        self.assertEqual((st["L"]["21"], st["owed"], st["refund"]), (plain["L"]["21"], plain["owed"], plain["refund"]))
        self.assertGreater(st["owed"], 0)

    def test_under_25_counts_here(self):
        """The same person at 22: nothing federal, but Maryland drops the minimum age."""
        st, _, x = run(family("single", [(16000, 500)], born="2003-03-01", place="1400"))
        self.assertEqual((x["federal"]["f1040"]["27a"], st["L"]["22"], st["L"]["34"]), (0, 236, 388))
        self.assertTrue(st["eic_only_here"])
        st, _, x = run(family("single", [(16000, 500)], born="1960-03-01", place="1400"))
        self.assertEqual(st["L"].get("22", 0), 0)

    def test_below_the_filing_level(self):
        """$14,000 is under $15,750, so there's no tax at all. Federal credit 7.65% x (19,104 - 14,025) = 389 comes back in full with the 420 withheld."""
        st, _, x = run(family("single", [(14000, 420)], born="1995-03-01"))
        L = st["L"]
        self.assertEqual(x["federal"]["f1040"]["27a"], 389)
        self.assertEqual((L["22"], L["44"], L["41"], st["refund"]), (389, 389, 420, 809))
        self.assertFalse({"17", "18", "19", "20", "21", "27", "28", "33", "34"} & set(L))
        self.assertIsNone(run(family("single", [(15749, 0)]))[0]["L"].get("20"))
        self.assertIn("20", run(family("single", [(15750, 0)]))[0]["L"])

    def test_poverty_credit(self):
        """A couple with two children earning 31,900, just under 32,150 and over the 31,500 filing level. Taxable 31,900 - 1,200 - 6,700 - 12,800 = 11,200: tax 90 + 4.75% x 8,225 = 481. Half their federal credit is far more, so no poverty credit."""
        st, _, _ = run(family("mfj", [(20000, 0), (11900, 0)], kids=2))
        self.assertEqual((st["L"]["21"], st["L"].get("23", 0)), (481, 0))
        from states.md import poverty_credit
        self.assertEqual(poverty_credit(15000, 14000, 1, DATA), 700)            # 5% of 14,000
        self.assertEqual(poverty_credit(15650, 14000, 1, DATA), 0)
        self.assertEqual(poverty_credit(14000, 15650, 1, DATA), 0)
        self.assertEqual(poverty_credit(48000, 20000, 7, DATA), 1000)           # 15,650 + 6 x 5,500 = 48,650
        self.assertEqual(poverty_credit(59000, 100, 9, DATA), 5)                # 59,650

    def test_pension(self):
        """A 70-year-old with a 30,000 pension and 20,000 of Social Security: 41,200 - 20,000 = 21,200 off. The senior credit is 1,000."""
        r = family("single", [], born="1955-01-05", ssa_1099=[{"owner": "taxpayer", "box5": 20000, "includes_earlier_years": False}],
                   retirement_income=[{"owner": "taxpayer", "payer": "Example Pension", "kind": "pension", "code": "7", "box1": 30000, "box2a": 30000, "maryland_kind": "employer"}])
        st, _, x = run(r)
        L, F = st["L"], x["federal"]["f1040"]
        self.assertEqual((L["1"], L["10a"], L["11"], L["16"]), (30000 + F["6b"], 21200, F["6b"], 8800))
        self.assertEqual((L["19"], L["20"]), (4200, 1250))                       # 3,200 + 1,000 for age; 8,800 - 3,350 - 4,200
        self.assertEqual((L["21"], L["24"], L["27"], L["28"]), (28, 1000, 0, 40))    # 20 + 3% x 275
        self.assertEqual((st["R"]["1a"], st["R"]["8"], st["R"]["9a"], st["R"]["11a"]), (30000, 30000, 20000, 21200))
        for kind in ("ira", "sep"):
            r["retirement_income"][0].update(kind="ira", maryland_kind=kind, nondeductible_contributions=False, converted_to_roth=False)
            self.assertNotIn("10a", {k: 1 for k, v in run(r)[0]["L"].items() if v})

    def test_military_pension(self):
        """At 60, 20,000 of a 26,000 military pension comes off, and the other 6,000 is too early for the pension exclusion. At 50 it's 12,500. At 66 the 6,000 comes off too."""
        for born, u, exclusion in (("1965-02-01", 20000, 0), ("1975-02-01", 12500, 0), ("1959-02-01", 20000, 6000)):
            r = family("single", [(30000, 0)], born=born, retirement_income=[{"owner": "taxpayer", "payer": "DFAS", "kind": "pension", "code": "7", "box1": 26000, "box2a": 26000, "maryland_kind": "military"}])
            st, _, _ = run(r)
            self.assertEqual((dict(st["codes"])["u"], st["L"].get("10a", 0)), (u, exclusion), born)

    def test_public_safety_pension(self):
        for born, v in (("1965-02-01", 15000), ("1975-02-01", 0)):
            r = family("single", [(30000, 0)], born=born, retirement_income=[{"owner": "taxpayer", "payer": "City Police", "kind": "pension", "code": "2", "box1": 26000, "box2a": 26000, "maryland_kind": "public_safety"}])
            self.assertEqual(dict(run(r)[0]["codes"]).get("v", 0), v, born)

    def test_child_care_and_child_credit(self):
        """Wages 23,500, one parent, two children, both given as small. At 23,500 the child credit is 500 - 9 x 50 = 50 each."""
        r = family("hoh", [(23700, 0)], kids=2)
        r["dependents"][0]["birth_date"], r["dependents"][1]["birth_date"] = "2021-05-01", "2023-05-01"
        st, _, _ = run(r)
        self.assertEqual((st["C"]["CC8"], st["L"]["45"]), (100, 100))
        r["dependents"][1]["birth_date"] = "2015-05-01"
        with self.assertRaisesRegex(engine.InputError, "special_education"):
            run(r)
        r["maryland"]["special_education"] = ["Leo"]
        self.assertEqual(run(r)[0]["C"]["CC8"], 100)
        r["maryland"]["special_education"] = []
        self.assertEqual(run(r)[0]["C"]["CC8"], 50)

    def test_care_credit(self):
        """90,000 of income on a joint return, 6,000 of care for two children. Line 9 takes off 6,000. The federal credit is 20% = 1,200. Row 89,001 to 92,000 is 32% less 14 steps of .32% = 27.52%: 330."""
        r = family("mfj", [(50000, 0), (40000, 0)], kids=2)
        for d in r["dependents"]:
            d["birth_date"] = "2018-05-01"
        r["care"] = {"providers": [{"name": "Example Care", "address": "1 Example Road, Rockville, MD 20850", "paid": 7000, "household_employee": False, "relative_who_cannot_count": False}],
                     "people": [{"who": f"dependent {i}", "expenses": 3500, "cannot_care_for_self": False} for i in (1, 2)]}
        st, _, _ = run(r)
        self.assertEqual((st["L"]["9"], st["C"]["B2"], str(st["C"]["B3"]), st["C"]["B4"], st["L"]["24"]), (6000, 1200, "27.52", 330, 330))

    def test_exemption_adjustment(self):
        """Pat and Chris Jones: 180,000 with 40,000 of bond interest and one child. 9,600 - 2,400 = 7,200 on line hh."""
        r = family("mfj", [(80000, 0), (60000, 0)], kids=1, interest=[{"payer": "US Treasury", "owner": "joint", "amount": 40000, "us_treasury": 40000}])
        st, _, _ = run(r)
        self.assertEqual((dict(st["codes"]), st["L"]["19"], st["L"]["13"]), ({"ab": 40000, "hh": 7200}, 2400, 47200))

    def test_two_incomes(self):
        """The smaller of 1,200 and the lower income. It's only asked for when it isn't clear."""
        self.assertEqual(run(family("mfj", [(60000, 0), (900, 0)]))[0]["L"]["14"], 900)
        self.assertEqual(run(family("mfj", [(60000, 0)]))[0]["L"]["14"], 0)
        r = family("mfj", [(60000, 0), (900, 0)], interest=[{"payer": "Example Bank", "amount": 500}])
        with self.assertRaisesRegex(engine.InputError, "spouse_income"):
            run(r)
        r["maryland"]["spouse_income"] = 1100
        self.assertEqual(run(r)[0]["L"]["14"], 1100)
        r["maryland"]["spouse_income"] = 5000
        with self.assertRaisesRegex(engine.InputError, "spouse_income"):
            run(r)
        r["interest"][0]["owner"] = "joint"
        del r["maryland"]["spouse_income"]
        self.assertEqual(run(r)[0]["L"]["14"], 1150)

    def test_capital_gain_tax(self):
        """340,000 of wages and 40,000 of long-term gain is 380,000: 2% of 40,000 is 800. Short-term gain in the mix stops, because the law and the form differ."""
        sale = {"broker": "Example Broker", "term": "long", "proceeds": 50000, "cost": 10000, "on_1099b": True, "basis_reported_to_irs": True}
        r = family("mfj", [(200000, 0), (140000, 0)], sales=[sale])
        with self.assertRaisesRegex(engine.InputError, "capital_gain_exceptions"):
            run(r)
        r["maryland"]["capital_gain_exceptions"] = False
        L = run(r)[0]["L"]
        self.assertEqual((L["1"], L["20a"], L["21b"]), (380000, 40000, 800))
        self.assertEqual(L["27"], L["21"] + 800)
        r["sales"].append(dict(sale, term="short", cost=49000))
        self.assertIn("short-term", run(r)[1])
        r["w2s"][0].update(box1=165000, box5=165000)
        self.assertNotIn("20a", run(r)[0]["L"])

    def test_itemizing(self):
        """Maryland compares its own deductions. 24,000 of mortgage interest and 8,000 of property tax against 3,350."""
        r = family("single", [(90000, 4000)], itemized_deductions={"mortgage_interest": 24000, "real_estate_tax": 8000, "mortgage_within_limits": True})
        st, _, x = run(r)
        self.assertEqual((x["federal"]["f1040"]["12e"], st["L"]["17a"], st["L"]["17b"], st["L"]["17"]), (36000, 36000, 4000, 32000))

    def test_dependent_taxpayer(self):
        """No exemption for themselves, and their own filing status."""
        r = family("single", [(20000, 500)], born="2004-03-01")
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        L = run(r)[0]["L"]
        self.assertEqual((L["19"], L["20"], L.get("22", 0)), (0, 16650, 0))

    def test_subtraction_limits(self):
        subs = [{"code": "xb", "owner": "taxpayer", "for": "Ana", "amount": 4000, "state_matched": False}, {"code": "xb", "owner": "spouse", "for": "Ana", "amount": 1000, "state_matched": False},
                {"code": "tt", "owner": "taxpayer", "amount": 200}, {"code": "tt", "owner": "taxpayer", "amount": 200}, {"code": "k", "owner": "taxpayer", "for": "Leo", "amount": 15000, "special_needs": True},
                {"code": "p", "owner": "spouse", "amount": 16000, "total_military_pay": 19000}]
        self.assertEqual(dict(run(family(maryland={"subtractions": subs}))[0]["codes"]), {"xb": 3500, "tt": 250, "k": 12000, "p": 11000})
        for bad in ({"code": "zz", "owner": "taxpayer", "amount": 5}, {"code": "xb", "owner": "taxpayer", "amount": 5, "state_matched": False}, {"code": "xb", "owner": "taxpayer", "for": "Ana", "amount": 5, "state_matched": True}, {"code": "yc", "amount": 5}):
            with self.assertRaises(engine.InputError):
                run(family(maryland={"subtractions": [bad]}))

    def test_overseas_military_pay(self):
        """Worksheet 13B: the overseas part, up to 15,000, less whatever all military pay is over 15,000. 8,000 - 4,000 = 4,000."""
        for amount, total, expected in ((8000, 19000, 4000), (8000, 15000, 8000), (16000, 16000, 14000), (4000, 19000, 0), (20000, 31000, 0)):
            sub = {"code": "p", "owner": "taxpayer", "amount": amount, "total_military_pay": total}
            self.assertEqual(dict(run(family(maryland={"subtractions": [sub]}))[0]["codes"]).get("p", 0), expected, (amount, total))
        with self.assertRaisesRegex(engine.InputError, "once"):
            run(family(maryland={"subtractions": [sub, sub]}))

    def test_pickup_on_a_pension(self):
        """At 70 a 10,000 pension is all excluded, so there's nothing left for a 600 pickup. At 60 there's no exclusion, and the pickup stops at the pension. A job injury pension on top of the exclusion could count twice, so it stops."""
        def pension(born, amount, sub):
            return run(family("single", [(30000, 0)], born=born, maryland={"subtractions": [dict(sub, owner="taxpayer")]},
                              retirement_income=[{"owner": "taxpayer", "payer": "State Retirement", "kind": "pension", "code": "7", "box1": amount, "box2a": amount, "maryland_kind": "employer"}]))
        st, _, x = pension("1955-02-01", 10000, {"code": "r", "amount": 600})
        self.assertEqual((st["L"]["10a"], dict(st["codes"]).get("r", 0)), (10000, 0))
        self.assertTrue(any("$600" in n and "next year" in n for n in x["notes"]))
        st, _, x = pension("1965-02-01", 500, {"code": "r", "amount": 600})
        self.assertEqual(dict(st["codes"])["r"], 500)
        self.assertTrue(any("$100" in n and "next year" in n for n in x["notes"]))
        self.assertIn("twice", pension("1955-02-01", 10000, {"code": "a", "amount": 4000})[1])
        self.assertEqual(dict(pension("1965-02-01", 10000, {"code": "a", "amount": 4000})[0]["codes"])["a"], 4000)

    def test_other_credits(self):
        """A teacher's 1,800 of tuition stops at 1,500. Long-term care is 500 over age 40 and 480 at 40. The loan credit comes back even with no tax."""
        extra = {"teacher_courses": {"taxpayer": {"employer": "Montgomery County Public Schools", "school": "Example University", "paid": 2000, "reimbursed": 200}},
                 "long_term_care": [{"who": "taxpayer", "premium": 900, "had_before_july_2000": False, "claimed_by_someone_else": False, "claimed_before": False, "lives_outside_maryland": False}], "student_loan_credit": 1000}
        st, _, _ = run(family(maryland=extra))
        self.assertEqual((st["C"]["C7"], st["C"]["E5"], st["C"]["AA14"], st["L"]["24"], st["C"]["CC1"], st["L"]["45"]), (1500, 480, 1980, 1980, 1000, 1000))

    def test_senior_credit(self):
        """1,750 for two people of 65 or older, 1,000 for one, up to 150,000. One person's limit is 100,000."""
        for status, pay, expected in (("mfj", [(150000, 0)], 1750), ("mfj", [(150001, 0)], 0), ("single", [(100000, 0)], 1000), ("single", [(100001, 0)], 0)):
            self.assertEqual(run(family(status, pay, born="1955-01-05"))[0]["C"].get("M1", 0), expected)
        r = family("mfj", [(90000, 0)], born="1955-01-05")
        r["spouse"]["birth_date"] = "1970-01-01"
        self.assertEqual(run(r)[0]["C"]["M1"], 1000)

    def test_stops(self):
        for change, word in (({"other_adjustments": True}, "Maryland"), ({"other_credits": True}, "credit")):
            self.assertIn(word, run(family(maryland=change))[1])
        r = family()
        r["w2s"][0]["state"] = [{"state": "PA", "wages": 38000, "tax": 0, "local_tax": 380}]
        self.assertIn("local", run(r)[1])
        r = family("single", [(30000, 0)], born="1961-01-01")
        self.assertIn("January 1", run(r)[1])

    def test_older_dependent_between_the_filing_levels(self):
        """Booklet page 1 says $17,750 at 65 or over, and page 4 says $15,750 for every single dependent."""
        for pay, stops in ((15749, False), (15750, True), (17749, True), (17750, False)):
            r = family("single", [(pay, 100)], born="1955-03-01")
            r["taxpayer"]["can_be_claimed_as_dependent"] = True
            self.assertEqual("17,750" in (run(r)[1] or ""), stops, pay)

    def test_poverty_law_and_form_differ(self):
        """A profit of 16,000 is over the level for one, 15,650, on the form. The law takes off half the self-employment tax first, 1,130, which is under it. Different credits mean stopping."""
        business = {"owner": "taxpayer", "what": "Lawn care", "code": "561730", "started_this_year": False, "cash_method": True, "materially_participates": True, "all_at_risk": True, "employees_or_equipment": False,
                    "paid_contractors_600": False, "gross_receipts": 26000, "expenses": {"supplies": 10000}}
        r = family("single", [], born="1950-01-05", businesses=[business], qbi_loss_carryforward=0)
        self.assertIn("half", run(r)[1])

    def test_pennsylvania_wages(self):
        r = family()
        r["w2s"][0]["state"] = [{"state": "VA", "wages": 38000, "tax": 700}]
        st, stop, x = run(r)
        self.assertIsNone(stop)
        self.assertEqual(st["L"]["41"], 1480)
        self.assertTrue(any("VA" in n for n in x["notes"]))


class Paper(unittest.TestCase):
    PRIVATE = {"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654", "dependent_ssns": ["000-11-2222", "000-11-3333"], "routing": "021000021", "account": "000123456789", "account_type": "checking"}

    def pages(self, r):
        if setup_state.ready(2025, "MD"):
            self.skipTest("MD forms not downloaded")
        x = engine.compute(copy.deepcopy(r))
        private = prepare.clean_private(self.PRIVATE, x["federal"]["deps"])
        pages = [" ".join(p.extract_text().split()) for p in PdfReader(BytesIO(packet.build(r, x, private, lambda key: setup_state.folder(2025, key), date(2026, 3, 1)))).pages]
        return pages[next(i for i, t in enumerate(pages) if "How to file your Maryland return" in t):]

    def test_example(self):
        pages = self.pages(EXAMPLE)
        self.assertEqual(len(pages), 1 + 4 + 1 + 3)                                # instructions, 502, 502B, 502SU
        self.assertIn("110 Carroll Street", pages[0])
        self.assertIn("ROCKVILLE", pages[1])
        self.assertIn("1609", pages[1])
        self.assertIn("000123456", pages[1])
        self.assertIn("43,362", pages[2])
        self.assertIn("02/01/2015", pages[5])                                      # Form 502B wants every dependent's birth date
        self.assertIn("06/15/2007", pages[5])
        self.assertNotIn("NONE", " ".join(pages[1:]).upper().replace("NONECONOMIC", ""))

    def test_refund_only(self):
        """Booklet page 2: under the filing level, lines 22 and 29 get a zero when there's no earned income credit, and 17 to 34 are otherwise blank."""
        from states import STATES
        r = family("single", [(14000, 420)], born="1950-01-05")
        x = engine.compute(copy.deepcopy(r))
        values, state = {}, STATES["MD"]
        state.fill = lambda folder, st, form, v: values.setdefault(form, v) and []
        try:
            state.forms(r, x["federal"], x["states"]["MD"], {}, None)
        finally:
            del state.fill
        v = values["502"]
        self.assertEqual([v.get(k) for k in ("22", "29", "17", "20", "21", "28", "34", "44")], [0, 0, None, None, None, None, None, None])
        self.assertEqual((v["41"], v["50"]), (420, 420))

    def test_owing_adds_the_voucher(self):
        r = family(pay=((38000, 0), (27500, 0)))
        pages = self.pages(r)
        self.assertIn("PO Box 8888", pages[0])
        self.assertIn("last four digits", pages[0])
        self.assertIn("PAYMENT", pages[1].upper())
        self.assertEqual(len(pages), 1 + 1 + 4)


if __name__ == "__main__":
    unittest.main()
