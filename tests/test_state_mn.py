"""Minnesota. The expected numbers are printed in the 2025 Form M1 booklet and schedules, or were worked out by hand from them."""
import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/do-my-taxes/scripts"))
from pypdf import PdfReader  # noqa: E402

import engine  # noqa: E402
import pdfkit  # noqa: E402
import prepare  # noqa: E402
import setup_state  # noqa: E402

DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/minnesota.json").read_text())


class Worksheets(unittest.TestCase):
    def test_printed_tax_table(self):
        """Rows from the booklet, pages 32 to 38: single, joint, head of household."""
        from states.mn import tax
        for low, *expected in ((24700, 1324, 1324, 1324), (25200, 1351, 1351, 1351), (37000, 2047, 1982, 1982), (43300, 2476, 2319, 2366), (80500, 5005, 4787, 4896), (86700, 5427, 5209, 5318)):
            for at in (low, low + 99):
                self.assertEqual([tax(at, s, DATA) for s in ("single", "mfj", "hoh")], expected, at)
        self.assertEqual(tax(24700, "qss", DATA), 1324)
        self.assertEqual([tax(x, "single", DATA) for x in (-5, 0, 19, 20, 99, 100, 199, 200)], [0, 0, 0, 3, 3, 8, 8, 13])

    def test_rate_schedules(self):
        """From $86,800: 1,742.50 + 6.8% of 54,230 is 5,430.14. 13,996.80 + 9.85% of 1,370 is 14,131.75."""
        from states.mn import tax
        self.assertEqual([tax(x, "single", DATA) for x in (86800, 200000)], [5430, 14132])
        self.assertEqual(tax(300000, "mfj", DATA), 20873)           # 12,173.75 + 7.85% of 110,820
        self.assertEqual(tax(270000, "hoh", DATA), 19041)           # 18,454.61 + 9.85% of 5,950

    def test_standard_deduction(self):
        """3% of 61,050 is 1,832. At 400,000 it's 2,741 + 6,970. At 450,000 the cut stops at 80%."""
        from states.mn import standard_deduction as f
        self.assertEqual([f("single", b, 50000, None, DATA) for b in (0, 1, 2)], [14950, 16950, 18950])
        self.assertEqual([f("mfj", b, 50000, None, DATA) for b in range(5)], [29900, 31450, 33000, 34550, 36100])
        self.assertEqual([f("qss", 1, 50000, None, DATA), f("hoh", 1, 50000, None, DATA)], [31450, 24500])
        self.assertEqual([f("mfj", 0, 238950, None, DATA), f("mfj", 0, 300000, None, DATA)], [29900, 28068])
        self.assertEqual([f("single", 0, 400000, None, DATA), f("single", 0, 450000, None, DATA)], [5239, 2990])

    def test_dependents_standard_deduction(self):
        """Earned income plus 350, from 1,250 up to the full amount."""
        from states.mn import standard_deduction as f
        self.assertEqual([f("single", 0, 5000, e, DATA) for e in (0, 900, 901, 5000, 20000)], [1250, 1250, 1251, 5350, 14950])
        self.assertEqual(f("single", 1, 5000, 20000, DATA), 16950)

    def test_exemptions(self):
        """One dollar over is one step: 2% off 10,400. 122,500 over is 49 steps. One more dollar and it's gone."""
        from states.mn import exemptions as f
        self.assertEqual([f(2, x, "mfj", DATA) for x in (358550, 358551, 481050, 481051)], [10400, 10192, 208, 0])
        self.assertEqual([f(1, 239050, "single", DATA), f(1, 298801, "hoh", DATA), f(1, 358550, "qss", DATA)], [5200, 5096, 5200])

    def test_itemized(self):
        """Medical over 10%, property tax up to 10,000, no state income tax, job costs over 2%."""
        from states.mn import itemized
        sa = {"1": 12000, "5a": 9000, "5b": 9000, "5c": 2000, "8a": 10000, "8c": 300, "11": 2000, "12": 100}
        A = itemized(sa, 2500, 100000, DATA)
        self.assertEqual([A[k] for k in ("3", "4", "7", "8", "10", "14", "18", "22", "23", "25", "26", "27")], [10000, 2000, 11000, 10000, 10000, 10300, 2100, 2000, 500, 24900, 0, 24900])

    def test_itemized_over_the_income_limit(self):
        """35,000 less 3% of 61,050. The cut never takes more than 80%, and leaves medical alone."""
        from states.mn import itemized
        A = itemized({"1": 0, "5b": 10000, "5c": 0, "8a": 20000, "8c": 0, "11": 5000, "12": 0}, 0, 300000, DATA)
        self.assertEqual((A["25"], A["26"], A["27"]), (35000, 1832, 33168))
        A = itemized({"1": 60000, "5b": 5000, "5c": 0, "8a": 0, "8c": 0, "11": 0, "12": 0}, 0, 400000, DATA)
        self.assertEqual((A["4"], A["25"], A["26"], A["27"]), (20000, 25000, 4000, 21000))

    def test_deductions_over_the_last_income_limit(self):
        """Worksheet B, from 1,083,151: 80% of everything but medical. One dollar less and it's 2,741 + 10% of 752,850, which is 78,026."""
        from states.mn import itemized, standard_deduction
        sa = {"1": 0, "5b": 10000, "5c": 0, "8a": 0, "8c": 0, "11": 200000, "12": 0}
        self.assertEqual([itemized(sa, 0, x, DATA)["26"] for x in (1083150, 1083151)], [78026, 168000])
        self.assertEqual(standard_deduction("mfj", 0, 1083151, None, DATA), 5980)

    def test_social_security(self):
        """Single, $5,510 over: two steps, 20% off. The other way can win on a big benefit: 5,840 - 20% of 28,370 is 166."""
        from states.mn import social_security as f
        self.assertEqual(f({"6a": 30000, "6b": 20000, "9": 84490, "2a": 0}, 84490, 0, "single", 0, DATA), 20000)
        self.assertEqual(f({"6a": 30000, "6b": 20000, "9": 90000, "2a": 0}, 90000, 0, "single", 0, DATA), 16000)
        self.assertEqual(f({"6a": 80000, "6b": 68000, "9": 145000, "2a": 0}, 145000, 0, "mfj", 0, DATA), 166)
        self.assertEqual(f({"6a": 80000, "6b": 68000, "9": 146000, "2a": 500}, 145000, 1500, "mfj", 0, DATA), 166)      # 1,000 more income and 500 of bonds, less 1,500 of adjustments
        self.assertEqual(f({"6a": 30000, "6b": 20000, "9": 200000, "2a": 0}, 200000, 0, "single", 0, DATA), 0)
        self.assertEqual(f({"6a": 30000, "6b": 20000, "9": 90000, "2a": 0}, 90000, 0, "single", 5000, DATA), 11000)     # 5,000 of it is railroad, already taken off

    def test_public_pension(self):
        """Up to 13,540. $5,510 over is three steps of 2,000, so 30% comes off."""
        from states.mn import public_pension as f
        self.assertEqual([f(20000, x, "single", DATA)["10"] for x in (84490, 90000, 104489, 104491)], [13540, 9478, 0, 0])
        self.assertEqual(f(30000, 100000, "mfj", DATA)["10"], 27080)

    def test_age_subtraction(self):
        """Both 65: 12,000 less 10,000 of benefits, less half of the income over 18,000."""
        from states.mn import age_subtraction as f
        self.assertEqual(f("mfj", 2, 2, 0, 19000, 10000, 0, 0, 0, DATA)["13"], 1500)
        self.assertEqual(f("mfj", 2, 2, 0, 19000, 12000, 0, 0, 0, DATA), {})
        self.assertEqual(f("single", 1, 1, 0, 20000, 0, 0, 0, 0, DATA)["13"], 6850)
        self.assertEqual(f("single", 1, 0, 4000, 14000, 0, 0, 0, 0, DATA)["13"], 4000)          # under 65 and disabled: no more than the pay
        self.assertEqual(f("single", 1, 1, 0, 33700, 0, 0, 0, 0, DATA), {})
        self.assertEqual(f("mfj", 1, 1, 0, 38499, 0, 0, 0, 0, DATA)["13"], 0)
        L = f("single", 1, 1, 0, 16000, 0, 0, 3000, 2000, DATA)                                  # railroad: 5,000 received, and 0 of it on line 6b
        self.assertEqual((L["6"], L["8"], L["13"]), (5000, 4600, 3850))

    def test_college_credit(self):
        """Half of what went in, up to a limit that shrinks: 2% over 96,220, or on a joint return 1%, then 250 flat, then 1% again."""
        from states.mn import college_credit as f
        self.assertEqual([f(2000, x, "single", DATA) for x in (96220, 100000, 121220, 130000)], [500, 424, 0, 0])
        self.assertEqual([f(2000, x, "mfj", DATA) for x in (96220, 120000, 121220, 150000, 173200, 180000, 198200)], [500, 262, 250, 250, 250, 182, 0])
        self.assertEqual(f(600, 50000, "single", DATA), 300)

    def test_marriage_credit(self):
        """Two cells of the table, its edges, and Part 2: 20,873 less 9,006 and 11,353."""
        from states.mn import marriage_credit as f
        self.assertEqual([f(a, t, 0, DATA)["credit"] for a, t in ((50000, 100000), (31000, 48000), (122999, 400000), (30999, 90000), (90000, 47999), (117000, 250000))], [254, 29, 20, 0, 0, 473])
        L = f(150000, 300000, 20873, DATA)
        self.assertEqual([L[k] for k in ("11", "12", "15", "16", "18", "19", "credit")], [135050, 9006, 164950, 11353, 20359, 514, 514])

    def test_renters_table(self):
        """Printed cells, and the worksheet from 2,500: 80% of 2,550 less 480."""
        from states.mn import renters_table as f
        self.assertEqual([f(*x, DATA) for x in ((30000, 1632), (51562, 2448), (0, 0), (75350, 2499), (77570, 2400), (69000, 0))], [927, 907, 1, 270, 0, 0])
        self.assertEqual([f(30000, 2550, DATA), f(0, 9000, DATA), f(77569, 2500, DATA)], [1656, 2720, 270])

    def test_care_rate(self):
        from states.mn import care_rate
        self.assertEqual([care_rate(x, DATA) for x in (-5, 15000, 15001, 17000, 43000, 43001, 80000)], [35, 35, 34, 34, 21, 20, 20])


def family(**minnesota):
    r = json.loads((ROOT / "examples/states/mn.json").read_text())
    r["minnesota"].update(minnesota)
    return r


def w2(owner, employer, wages, tax=0, state="MN", **more):
    base = min(wages, 176100)
    return {"owner": owner, "employer": employer, "box1": wages, "box2": 0, "box3": base, "box4": round(base * .062, 2), "box5": wages,
            "box6": round(wages * .0145 + max(0, wages - 200000) * .009, 2), "state": [{"state": state, "wages": wages, "tax": tax}], **more}


PLAIN = {"school": {}, "college_savings": {}, "rent": {}}


def single(wages=0, **minnesota):
    r = json.loads((ROOT / "examples/single.json").read_text())
    f = family(**PLAIN)
    r.update(address=f["address"], states=f["states"], w2s=[w2("taxpayer", "Example Books", wages)] * bool(wages), estimated_payments={"federal": 0, "minnesota": 0}, qbi_loss_carryforward=0,
             eitc={"qualifying_child_of_another": False, "other_children": []})
    r["minnesota"] = {**f["minnesota"], **minnesota}
    return r


def pair(a=0, b=0, children=0, **minnesota):
    """A couple with wages of a and b. The children are 10."""
    r = family(**PLAIN)
    r["minnesota"].update(minnesota)
    kid = r["dependents"][0]
    r.update(dependents=[dict(kid, first=n) for n in ("Ana", "Leo", "Rosa", "Max")[:children]], interest=[], qbi_loss_carryforward=0, w2s=[w2("taxpayer", "A", a)] * bool(a) + [w2("spouse", "B", b)] * bool(b))
    return r


def parent(wages, children=1, **minnesota):
    """A head of household."""
    r = single(wages, **minnesota)
    r.update(filing_status="hoh", dependents=pair(children=children)["dependents"])
    return r


def everything(r):
    x = engine.compute(copy.deepcopy(r))
    if x["state_stops"]:
        raise AssertionError(x["state_stops"])
    return x


def minnesota(r):
    return everything(r)["states"]["MN"]


def lines(r, *keys):
    L = minnesota(r)["L"]
    return [L.get(k, 0) for k in keys]


def born(r, day, who="taxpayer"):
    r[who]["birth_date"] = day
    return r


def pension(box1, kind="other", owner="taxpayer", **more):
    return {"owner": owner, "payer": "Example Pension Fund", "kind": "pension", "code": "7", "box1": box1, "box2a": box1, "minnesota_kind": kind, **more}


def benefits(amount, owner="taxpayer", railroad=False):
    return {"owner": owner, "box5": amount, "includes_earlier_years": False, "minnesota_railroad": railroad}


def business(receipts, owner="taxpayer"):
    return {"owner": owner, "what": "Repairs", "code": "811490", "started_this_year": False, "cash_method": True, "materially_participates": True, "all_at_risk": True,
            "employees_or_equipment": False, "paid_contractors_600": False, "gross_receipts": receipts}


def care(*people, paid=None):
    """people: (who, expenses)."""
    total = sum(x for _, x in people)
    return {"providers": [{"name": "Example Child Care", "address": "9 Sample Road, St. Paul, MN 55101", "household_employee": False, "relative_who_cannot_count": False, "paid": paid or total}],
            "people": [{"who": who, "expenses": x, "cannot_care_for_self": False} for who, x in people]}


def pupil(who="dependent 1", grade="5", **costs):
    return {"who": who, "grade": grade, "school": "public", **dict.fromkeys(("classes", "tutoring", "materials", "instrument", "transportation", "tuition"), 0), **costs}


def school(*children, computer=0):
    return {"children": list(children), "computer": computer}


def rent(*paid, **more):
    return {"certificates": [{"rent": x, "medical_assistance": 0} for x in paid], "disabled": False, "unusual": False, **more}


class Minnesota(unittest.TestCase):
    def stops(self, r, words):
        self.assertIn(words, engine.compute(r)["state_stops"].get("MN", "it didn't stop"))

    def missing(self, r, words):
        with self.assertRaises(engine.InputError) as e:
            engine.compute(r)
        self.assertIn(words, str(e.exception))


class Return(Minnesota):
    def test_single(self):
        """$58,000 less 14,950 is 43,050. The table says 2,455."""
        self.assertEqual(lines(single(58000), "1", "3", "4", "9", "10", "13", "17", "19", "23", "26"), [58000, 58000, 14950, 43050, 2455, 2455, 2455, 2455, 0, 2455])

    def test_family(self):
        """The example. 65,602 less 29,900, two exemptions and 40 of Treasury interest is 25,262. Half of 1,200 saved for college is over the 500 limit.
        School: 75% of 450 is 338. Rent: 17% of 14,400 is 2,448, and income of 51,562 gives 907."""
        x = minnesota(family())
        L = x["L"]
        self.assertEqual([L.get(k, 0) for k in ("A", "1", "4", "5", "7", "8", "9", "10", "16", "17", "20", "22", "23", "24", "26")], [65500, 65602, 29900, 10400, 40, 40340, 25262, 1351, 500, 851, 580, 1245, 1825, 974, 0])
        self.assertEqual((x["refund"], x["owed"]), (974, 0))
        self.assertEqual([x["RENT"][k] for k in ("1", "7", "10", "11", "12", "13")], [65602, 14040, 51562, 14400, 2448, 907])
        self.assertEqual([x["ED"][k] for k in ("8", "10", "11", "12", "13")], [450, 450, 338, 1500, 338])
        self.assertNotIn("CWFC", x)

    def test_payments(self):
        r = pair(50000, 30000, credit_from_last_year=75, extension_payment=40, wildlife_gift=10)
        r["w2s"][0]["state"][0]["tax"], r["w2s"][1]["state"][0]["tax"] = 1500.5, 800.4
        r["estimated_payments"]["minnesota"] = 200
        r["retirement_income"] = [pension(2000, owner="spouse", minnesota_withheld=90)]
        x = minnesota(r)
        self.assertEqual([x["L"][k] for k in ("18", "20", "21")], [10, 2391, 315])
        self.assertEqual([x["W"][k] for k in ("1", "2", "4")], [2301, 90, 2391])
        self.assertEqual(x["L"]["19"], x["L"]["17"] + 10)

    def test_someone_elses_dependent(self):
        r = single(5000)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        x = minnesota(r)
        self.assertEqual([x["L"].get(k, 0) for k in ("4", "9", "22")], [5350, 0, 0])

    def test_state_refund(self):
        r = single(60000)
        r["state_refund"] = {"amount": 700, "itemized_last_year": True, "deducted_income_tax_last_year": True, "unusual": False, "line_5a": 3000, "line_5d": 5000, "line_5e": 5000, "line_17": 30000,
                             "filing_status_last_year": "single", "age_or_blind_boxes_last_year": 0}
        self.assertEqual(lines(r, "1", "6", "8", "9"), [60700, 700, 15650, 45050])

    def test_itemizing_is_its_own_choice(self):
        """Itemized 15,500 beats 14,950 here, though the federal return takes its standard deduction, 15,750."""
        r = single(60000)
        r["itemized_deductions"] = {"real_estate_tax": 4000, "mortgage_interest": 11000, "mortgage_within_limits": True, "charity_cash": 500}
        x = everything(r)
        self.assertEqual((x["federal"]["itemized"], x["states"]["MN"]["L"]["4"], x["states"]["MN"]["SA"]["27"]), (False, 15500, 15500))
        r["itemized_deductions"]["charity_cash"] = 100                  # 15,100 itemized still wins
        self.assertEqual(lines(r, "4", "7"), [15100, 0])
        r["itemized_deductions"]["mortgage_interest"] = 10000
        self.assertEqual(lines(r, "4", "7"), [14950, 0])

    def test_gifts_without_itemizing(self):
        """Half of what's over 500. A 1,400 gift is worth 450 on top of the standard deduction."""
        r = single(60000)
        r["itemized_deductions"] = {"charity_cash": 1300, "charity_noncash": 100}
        self.assertEqual(lines(r, "4", "7"), [14950, 450])

    def test_what_isnt_done(self):
        for key, words in (("other_adjustments", "M1M"), ("other_credits", "credit"), ("other_itemized_deductions", "M1SA")):
            self.stops(single(50000, **{key: True}), words)
        r = single(50000)
        r["w2s"][0]["state"] = [{"state": "WI", "wages": 50000, "tax": 900}]
        self.stops(r, "WI")

    def test_neighbors_that_dont_tax_minnesotans(self):
        r = single(50000)
        r["w2s"][0]["state"] = [{"state": "ND", "wages": 50000, "tax": 900}]
        x = everything(r)
        self.assertEqual(x["states"]["MN"]["L"]["23"], 0)
        self.assertIn("ND", " ".join(x["notes"]))

    def test_minimum_tax_stops(self):
        """$400,000 and 34,000 of mortgage interest, which doesn't count for the minimum tax. Itemized is 44,000 - 9,711 = 34,289, four exemptions less 34% are 13,728, so tax is 23,260.31 + 9.85% of 21,573 = 25,385.
        The minimum: 95,300 - 25% of 250,000 leaves 32,800, and 6.75% of 367,200 is 24,786. With 60,000 of interest the regular tax is lower than that."""
        r = pair(400000, 0, 4)
        r["itemized_deductions"] = {"real_estate_tax": 10000, "mortgage_interest": 34000, "mortgage_within_limits": True}
        self.assertEqual(lines(r, "4", "5", "9", "10"), [34289, 13728, 351983, 25385])
        r["itemized_deductions"]["mortgage_interest"] = 60000
        self.stops(r, "minimum tax")

    def test_separate_returns_are_mentioned(self):
        notes = " ".join(everything(single(50000))["notes"])
        self.assertIn("M1PR", notes)
        self.assertIn("UT1", notes)

    def test_bad_answers(self):
        self.missing(single(50000, campaign_fund={"taxpayer": "13"}), "campaign_fund")
        r = single(50000)
        del r["address"]["county"]
        self.missing(r, "county")


class Subtractions(Minnesota):
    def test_bonds(self):
        """A bond is taxed apart from Minnesota's part. A fund that's under 95% Minnesota is taxed whole."""
        r = single(40000)
        r["tax_exempt_interest"] = [{"payer": "Example City Bond", "amount": 500, "minnesota_exempt": 120, "minnesota_fund": False}, {"payer": "Example Fund", "amount": 1000, "minnesota_exempt": 949, "minnesota_fund": True}]
        x = minnesota(r)
        self.assertEqual((x["M"]["1"], x["M"]["2"], x["L"]["2"], x["L"]["3"]), (380, 1000, 1380, 41380))
        r["tax_exempt_interest"][1]["minnesota_exempt"] = 950
        self.assertEqual(minnesota(r)["M"]["2"], 50)
        del r["tax_exempt_interest"][1]["minnesota_fund"]
        self.missing(r, "minnesota_fund")

    def test_retired_couple(self):
        """Pension 40,000 and benefits of 30,000, of which 6,000 + 85% of 11,000 is taxed: income of 55,350 is under 108,320, so all 15,350 comes off."""
        r = born(born(pair(0, 0), "1955-01-01"), "1956-01-01", "spouse")
        r["retirement_income"], r["ssa_1099"] = [pension(40000)], [benefits(20000), benefits(10000, "spouse")]
        x = minnesota(r)
        self.assertEqual([x["L"][k] for k in ("B", "E", "F", "1", "4", "7", "9")], [40000, 30000, 15350, 55350, 33000, 15350, 7000])

    def test_age_65_subtraction(self):
        """A single person of 70 with a 20,000 pension: 9,600 less half of 5,500."""
        r = born(single(0), "1955-01-01")
        r["retirement_income"] = [pension(20000)]
        x = minnesota(r)
        self.assertEqual((x["M"]["16"], x["L"]["9"]), (6850, 0))

    def test_public_pensions(self):
        """20,000 at 30,000 of income: 13,540. A member who switched to Social Security counts only the months before: 48 of 384."""
        r = born(single(10000), "1962-01-01")
        r["retirement_income"] = [pension(20000, "public", minnesota_member="basic")]
        self.assertEqual(minnesota(r)["M"]["29"], 13540)
        r["retirement_income"] = [pension(10000, "public", minnesota_member="converted", minnesota_member_months=[48, 384])]
        self.assertEqual(minnesota(r)["M"]["29"], 1250)
        r["retirement_income"][0]["minnesota_member"] = "coordinated"
        self.assertNotIn("M", minnesota(r))
        del r["retirement_income"][0]["minnesota_member"]
        self.missing(r, "minnesota_member")
        del r["retirement_income"][0]["minnesota_kind"]
        self.missing(r, "minnesota_kind")

    def test_railroad(self):
        r = born(single(0), "1962-01-01")
        r["retirement_income"] = [pension(30000, "railroad")]
        self.assertEqual(lines(r, "1", "7", "9"), [30000, 30000, 0])

    def test_railroad_benefits_over_the_limit(self):
        """Over 84,490, the railroad's part of taxed benefits comes off on line 17 and Social Security is limited on line 12.
        Wages 90,000 and 20,000 of each: 34,000 is taxed, half of it railroad. 124,000 is 39,510 over: ten steps, so nothing is left there."""
        r = born(single(90000), "1955-01-01")
        r["ssa_1099"] = [benefits(20000), benefits(20000, railroad=True)]
        x = minnesota(r)
        self.assertEqual((x["L"]["1"], x["M"]["17"], x["M"].get("12", 0)), (124000, 17000, 0))
        del r["ssa_1099"][0]["minnesota_railroad"]
        self.missing(r, "minnesota_railroad")

    def test_military(self):
        r = pair(60000, 9000, active_duty_pay={"taxpayer": 30000}, guard_pay={"spouse": 4000}, donor_costs=12000)
        r["retirement_income"] = [pension(5000, "military")]
        x = minnesota(r)
        self.assertEqual([x["M"][k] for k in ("20", "21", "23", "25")], [30000, 4000, 10000, 5000])
        self.missing(pair(60000, 9000, active_duty_pay={"spouse": 9000}, guard_pay={"spouse": 1}), "guard_pay")
        r = pair(60000, 1001, active_duty_pay={"spouse": 500.50}, guard_pay={"spouse": 500.50})
        self.assertEqual(sum(minnesota(r)["M"].get(k, 0) for k in ("20", "21")), 1001)      # cents don't make it 1,002

    def test_past_military_service(self):
        """750 less 10% of 3,000, instead of taking the pension off when that's worth more: 5.35% of 4,000."""
        r = born(single(29000, past_military_service=["taxpayer"]), "1962-01-01")
        r["retirement_income"] = [pension(4000, "military")]
        x = minnesota(r)
        self.assertEqual((x["C"]["4"], x.get("M", {}).get("25", 0)), (450, 0))
        self.assertEqual(minnesota(single(37500, past_military_service=["taxpayer"])).get("C", {}).get("4", 0), 0)

    def test_college_savings(self):
        """At 200,000 the credit is gone, so it's the subtraction, up to 3,000. Withdrawals count against it."""
        plans = {"plans": [{"institution": "A", "amount": 5000}, {"institution": "B", "amount": 1000}], "withdrawn": 500}
        x = minnesota(pair(100000, 100000, college_savings=plans))
        self.assertEqual((x["M"]["15"], x["E529"]["3"], x["C"].get("7", 0)), (3000, 5500, 0))
        self.assertNotIn("E529", minnesota(pair(100000, 0, college_savings=dict(plans, withdrawn=6000))))


class School(Minnesota):
    def test_leftovers_become_a_subtraction(self):
        """Tutoring 2,400: 75% is 1,800, over the 1,500 limit. The other 2,400 - 2,000 comes off income."""
        x = minnesota(parent(60000, school=school(pupil(grade="8", tutoring=2400, tutor="Example Tutors"))))
        self.assertEqual((x["ED"]["13"], x["M"]["13"], x["L"]["22"]), (1500, 400, 1500))

    def test_tuition_and_computers(self):
        """The credit takes 200 of a 300 computer. Tuition fills the 1,625 that a fifth grader can take off."""
        x = minnesota(parent(60000, school=school(pupil(tuition=3000, materials=400), computer=300)))
        self.assertEqual((x["ED"]["9"], x["ED"]["13"], x["M"]["13"]), (200, 450, 1625))
        x = minnesota(parent(60000, school=school(pupil(tuition=1000, materials=400), computer=300)))
        self.assertEqual(x["M"]["13"], 1100)

    def test_income_limits(self):
        """One child: 1,500 less 25% of 2,180. From 81,820 there's no credit, and it all comes off income."""
        x = minnesota(parent(78000, school=school(pupil(grade="8", tutoring=2400, tutor="Example Tutors"))))
        self.assertEqual(x["ED"]["12"], 955)
        x = minnesota(parent(81820, school=school(pupil(grade="8", tutoring=2400, tutor="Example Tutors"), computer=900)))
        self.assertNotIn("ED", x)
        self.assertEqual(x["M"]["13"], 2500)

    def test_every_child_has_to_be_listed(self):
        self.missing(parent(60000, 2, school=school(pupil(materials=50))), "Leo")
        self.missing(parent(60000, school=school(pupil(tutoring=50))), "tutor")


class FamilyCredits(Minnesota):
    def test_child_and_older_child(self):
        """379 + 1,000 + 1,750, less 12% of 7,090 at 45,000."""
        r = family(**PLAIN)
        r.update(interest=[], w2s=[w2("taxpayer", "A", 30000)])
        x = minnesota(r)
        self.assertEqual([x["CWFC"][k] for k in ("2", "3", "4", "5", "6", "7", "8", "9", "15")], [30000, 9480, 379, 1000, 1379, 1, 1750, 3129, 3129])
        r["w2s"] = [w2("taxpayer", "A", 45000)]
        self.assertEqual(minnesota(r)["CWFC"]["15"], 2278)

    def test_only_older_children(self):
        """1,379 less 9% of 8,050."""
        r = parent(40000)
        r["dependents"] = [family()["dependents"][1]]
        self.assertEqual([minnesota(r)["CWFC"][k] for k in ("13", "14", "15")], ["0.09", 725, 654])

    def test_no_children(self):
        self.assertEqual(minnesota(born(single(20000), "1985-01-01"))["CWFC"]["15"], 379)
        for day in ("1961-01-01", "2007-01-02"):
            self.assertNotIn("CWFC", minnesota(born(single(20000), day)))
        for day in ("1961-01-02", "2007-01-01"):
            self.assertIn("CWFC", minnesota(born(single(20000), day)))

    def test_exempt_interest_counts_as_investment_income(self):
        """Schedule M1CWFC sends people to step 2 of the federal instructions for line 27, which adds line 2a."""
        r = born(single(20000), "1985-01-01")
        for amount, there in ((11950, True), (11951, False)):
            r["tax_exempt_interest"] = [{"payer": "Example City Bond", "amount": amount, "minnesota_exempt": amount, "minnesota_fund": False}]
            self.assertEqual("CWFC" in minnesota(r), there)

    def test_a_couple_when_someone_could_claim_one_of_them(self):
        """Minnesota Statutes 290.0671 goes by section 32, and the federal steps skip that question for a joint return."""
        r = pair(9000, 3000)
        for who in ("taxpayer", "spouse"):
            born(r, "1985-01-01", who)
        r["eitc"] = {"qualifying_child_of_another": False, "other_children": []}
        self.assertEqual(minnesota(r)["CWFC"]["15"], 379)
        r["spouse"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(minnesota(r)["CWFC"]["15"], 379)

    def test_children_who_arent_dependents(self):
        r = single(30000)
        r["eitc"]["other_children"] = [{"first": "Eva", "last": "Sample", "relationship": "Daughter", "birth_date": "2016-02-02", "lived_with_you_over_half_year": True, "in_us": True, "full_time_student": False, "disabled": False, "months_lived_with_you": 12}]
        x = minnesota(r)
        self.assertEqual((x["L"].get("5", 0), x["CWFC"]["7"], x["CWFC"]["15"]), (0, 1, 2129))
        del r["eitc"]
        self.missing(r, "eitc")

    def test_advance_payments(self):
        """2,129 less 12% of 12,050 is 683, and 0.82198 of it is for the child. The minimum of 875 is more than that 561: 122 + 875 - 900 = 97."""
        r = parent(44000, advance_payments={"received": 900, "minimum_base": 875, "children_last_year": 1})
        x = minnesota(r)
        self.assertEqual([x["CWFC"][k] for k in ("15", "17", "18", "19", "20", "21", "22", "23", "24", "25", "26")], [683, "0.82198", 561, 122, 875, "1.00000", 875, 875, 997, 900, 97])
        self.assertEqual((x["L"].get("14b", 0), x["L"]["22"]), (0, 97))
        r["minnesota"]["advance_payments"]["received"] = 1050
        self.assertEqual(lines(r, "14b", "22"), [53, 0])

    def test_all_of_the_advance_is_paid_back(self):
        r = parent(120000, advance_payments={"received": 900, "minimum_base": 875, "children_last_year": 1})
        x = minnesota(r)
        self.assertEqual((x["CWFC"]["20"], x["CWFC"]["27"], x["L"]["14b"], x["L"]["15"] - x["L"]["13"]), (0, 900, 900, 900))

    def test_care(self):
        """20% of 6,000. At 70,000: 1,200 less 5% of 5,850, or 600 less that for one child."""
        r = pair(40000, 20000, 2)
        r["care"] = care(("dependent 1", 3500), ("dependent 2", 3500))
        self.assertEqual([minnesota(r)["CD"][k] for k in ("1", "4", "7", "9")], [6000, 6000, 1200, 1200])
        r["w2s"][0] = w2("taxpayer", "A", 50000)
        self.assertEqual([minnesota(r)["CD"][k] for k in ("7", "8", "9")], [1200, 907, 907])
        r["care"] = care(("dependent 1", 3500))
        self.assertEqual([minnesota(r)["CD"][k] for k in ("7", "8", "9")], [600, 307, 307])
        r["w2s"][0] = w2("taxpayer", "A", 56150)
        self.assertNotIn("CD", minnesota(r))

    def test_newborns(self):
        """A baby counts as 3,000 of care nobody paid for: 27% at 30,000. One earner is enough: 22% at 40,000."""
        r = parent(30000, own_newborn=True)
        r["dependents"][0]["birth_date"] = "2025-03-01"
        self.assertEqual([minnesota(r)["CD"][k] for k in ("4", "6", "9")], [3000, "0.27", 810])
        r["minnesota"]["own_newborn"] = False
        self.assertNotIn("CD", minnesota(r))
        del r["minnesota"]["own_newborn"]
        self.missing(r, "own_newborn")
        r = pair(40000, 0, 1, own_newborn=True)
        r["dependents"][0]["birth_date"] = "2025-03-01"
        self.assertEqual(minnesota(r)["CD"]["9"], 660)

    def test_newborn_and_an_older_child(self):
        """3,000 for the baby and 2,000 paid for the other one, at 20%."""
        r = pair(40000, 20000, 2, own_newborn=True)
        r["dependents"][1]["birth_date"] = "2025-03-01"
        r["care"] = care(("dependent 1", 2000))
        self.assertEqual([minnesota(r)["CD"][k] for k in ("1", "4", "9")], [2000, 5000, 1000])


class Renters(Minnesota):
    def test_worksheet(self):
        """Rent of 15,000 at 30,000: 2,550 less 480, times 80%."""
        x = minnesota(single(30000, rent=rent(7000, 8000)))
        self.assertEqual([x["RENT"][k] for k in ("10", "11", "12", "13")], [30000, 15000, 2550, 1656])

    def test_older_with_medical_assistance(self):
        """5,200 off for age. 10,000 of 40,000 was paid by Medical Assistance, so 0.75 counts."""
        r = born(single(30000, rent=rent(9600)), "1955-01-01")
        r["minnesota"]["rent"]["certificates"][0]["medical_assistance"] = 10000
        x = minnesota(r)
        self.assertEqual([x["RENT"][k] for k in ("6", "10", "14", "15", "16")], [5200, 24800, 10000, 40000, "0.75000"])
        self.assertEqual(x["RENT"]["17"], round(x["RENT"]["13"] * .75))

    def test_limits(self):
        self.assertNotIn("RENT", minnesota(single(77570, rent=rent(15000))))
        r = single(5000, rent=rent(9000))
        self.missing(r, "other_income")
        r["minnesota"]["rent"]["other_income"] = [{"kind": "Gifts from family", "amount": 6000}]
        self.assertIn("RENT", minnesota(r))
        self.stops(single(30000, rent=rent(9000, unusual=True)), "Renter")


class Credits(Minnesota):
    def test_marriage(self):
        """70,000 and 50,000: 90,100 taxable. Printed: 254."""
        x = minnesota(pair(70000, 50000))
        self.assertEqual((x["MA"]["6"], x["MA"]["7"], x["C"]["1"]), (50000, 90100, 254))

    def test_marriage_with_a_business_and_benefits(self):
        """40,000 of profit less 2,826 of self-employment tax."""
        r = born(born(pair(60000, 0), "1955-01-01"), "1955-01-01", "spouse")
        r["businesses"], r["ssa_1099"] = [business(40000, "spouse")], [benefits(20000), benefits(10000, "spouse")]
        x = minnesota(r)["MA"]
        self.assertEqual((x["2b"], x["4a"] + x["4b"], x["4b"]), (37174, 25500, 8500))

    def test_long_term_care(self):
        """25% of 300 is 75. Without itemizing there's nothing to take out."""
        x = minnesota(single(50000, long_term_care={"taxpayer": {"company": "Example Mutual", "premiums": 300, "in_medical_expenses": 300}}))
        self.assertEqual((x["LTI"]["5a"], x["C"]["2"]), (300, 75))
        self.assertEqual(minnesota(single(50000, long_term_care={"taxpayer": {"company": "Example Mutual", "premiums": 1000, "in_medical_expenses": 0}}))["C"]["2"], 100)

    def test_student_loans(self):
        """Paid 4,800 less 10% of 45,000 is 300. A spouse with a quarter of 80,000 earned: 1,300 less 1,000."""
        loan = {"paid": 4800, "interest": 700, "borrowed": 30000}
        self.assertEqual(minnesota(single(55000, student_loans={"taxpayer": loan}))["C"]["9"], 300)
        self.assertEqual(minnesota(single(50000, student_loans={"taxpayer": dict(loan, paid=5000)}))["C"]["9"], 500)
        x = minnesota(pair(60000, 20000, student_loans={"spouse": dict(loan, paid=1300)}))["SLC"]
        self.assertEqual((x["2b"], x["5b"], x["15b"]), (20000, 300, 300))

    def test_job_expenses(self):
        """Union dues of 3,000 are 1,800 over 2% of 60,000."""
        r = single(60000, job_expenses={"taxpayer": 3000})
        r["itemized_deductions"] = {"real_estate_tax": 5000, "mortgage_interest": 11000, "mortgage_within_limits": True}
        self.assertEqual(minnesota(r)["SA"]["27"], 17800)


PRIVATE = {"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654", "dependent_ssns": ["000-11-2222", "000-11-3333"], "care_provider_ids": ["00-7654321"], "routing": "021000021", "account": "000123456789", "account_type": "checking"}


def blank(form):
    path = setup_state.folder(2025, "minnesota") / DATA["forms"][form]["url"].rsplit("/", 1)[-1]
    if not path.exists():
        raise unittest.SkipTest("MN forms not downloaded")
    return path


def parts(r, private=PRIVATE):
    x = everything(r)
    fd = x["federal"]
    return fd, x["states"]["MN"], prepare.clean_private(private, fd["deps"])


def pages(r, private=PRIVATE):
    from states import STATES
    blank("m1")
    fd, st, private = parts(r, private)
    return STATES["MN"].forms(r, fd, st, private, setup_state.folder(2025, "minnesota"))


def mail(r, private=PRIVATE):
    from states import STATES
    fd, st, private = parts(r, private)
    return STATES["MN"].filing(r, fd, st, private)


def written(page):
    out = []
    page.extract_text(visitor_text=lambda text, cm, tm, *_: out.append((round(tm[4] * cm[0] + cm[4], 1), round(tm[5] * cm[3] + cm[5], 1), text.strip())) if text.strip() else None)
    return out


def shown(form, out):
    """{our name for a box: what was printed inside it}, read back from the filled pages."""
    from states.mn import Minnesota as state
    found = {}
    for page, empty in zip(out, PdfReader(str(blank(form))).pages):
        old = set(written(empty))
        new = [x for x in written(page) if x not in old]
        for name, box, *_ in pdfkit.widgets(empty):
            text = "".join(t for x, y, t in sorted(new) if box[0] - 1 <= x <= box[2] and box[1] - 1 <= y <= box[3])
            for key in [k for k, v in state.MAPS[form].items() if v.split("/")[0] == name and text]:
                found[key] = text
    return found


class Boxes(Minnesota):
    def test_lines_run_down_the_page(self):
        """Goes by where each box is, not by its name."""
        from states.mn import Minnesota as state
        orders = {"m1": ["1 2 3 4 5 6 7 8 9 10 11 12 13", "14a 14b 15 16 17 18 19 20 21 22 23 24 26 27"], "m1w": ["w1_id w2_id w3_id w4_id w5_id 1 p1_id p2_id p3_id p4_id p5_id 2 4"],
                  "m1m": ["1 2 10 11 12 13 14 15 16 17", "20 21 23 25 29 40"], "m1sa": ["1 2 3 4 5 6 7 8 10 11 12 14 15 16 18 20 21 22 23 25 26 27"],
                  "m1c": ["1 2 4 7 9 19"], "m1ref": ["1 1a 2 2a 2b 3 3a 4 14"], "m1cwfc": ["A B C 1 2 3 4 5 6 7 8 9 10 11 12 13", "14 15 17 18 19 20 21 22 23 24 25 26 27"],
                  "m1cd": ["1 2 3 4 5 6 7 8 9", "14 15 16 17 18 19 20 21 22 23 24 25 26 27 28 29 30 31 32"], "m1ed": ["1 7a 8 9 10 11 12 13"], "m1rent": ["1 3 5 6 7 9 10 11 12 13 14 15 16 17"],
                  "m1ma": ["1a 2a 3a 4a 5a 6 7 8 9 11 12 13 14 15 16 17 18 19", "1b 2b 3b 4b 5b 6"], "m1529": ["amount1 amount2 amount3 amount4 amount5 1 2 3 4 5"], "m1lti": ["1a 2a 3a 4a 5a 6a 8a 9", "1b 2b 3b 4b 5b 6b 8b 9"],
                  "m1r": ["1 2 3 5a 5b 5 6a 6b 6 7 8 9a 9b 9 10 11 12 13"], "m1qpen": ["1 2 3 4 5 6 7 8 9 10"], "m1slc": ["1a 2a 3a 4a 5a 6a 7a 8a 9a 10a 11a 13a 14a 15b"], "m1ue": ["4 6 8 9 10"]}
        self.assertEqual(set(orders) | {"m1dqc"}, set(state.MAPS))
        for form, runs in orders.items():
            sheets = [{name: box for name, box, *_ in pdfkit.widgets(p)} for p in PdfReader(str(blank(form))).pages]
            for keys in runs:
                spots = [state.MAPS[form][k] for k in keys.split()]
                at = next(s for s in sheets if spots[-1] in s)
                heights = [at[s][1] for s in spots]
                self.assertTrue(all(a > b for a, b in zip(heights, heights[1:])), (form, keys, heights))

    def test_family(self):
        got = dict(pages(family()))
        self.assertEqual(list(got), ["Form M1", "Schedule M1W", "Schedule M1M", "Schedule M1C", "Schedule M1REF", "Schedule M1DQC", "Schedule M1ED", "Schedule M1RENT", "Schedule M1529", "a copy of your federal return"])
        a = shown("m1", got["Form M1"])
        self.assertEqual(a, {"first": "MARIA T", "last": "SAMPLE", "ssn": "000123456", "dob": "04/12/1985", "sp_first": "JAMES", "sp_last": "SAMPLE", "sp_ssn": "000987654", "sp_dob": "09/30/1983", "street": "100 EXAMPLE STREET APT 4B", "city": "ST. PAUL",
                             "state": "MN", "zip": "55101", "county": "RAMSEY", "mfj": "X", "A": "65500", "D": "34102", "1": "65602", "3": "65602", "4": "29900", "5": "10400", "7": "40", "8": "40340", "9": "25262", "10": "1351", "12": "1351", "13": "1351",
                             "15": "1351", "16": "500", "17": "851", "19": "851", "20": "580", "22": "1245", "23": "1825", "24": "974", "checking": "X", "routing": "021000021", "account": "000123456789", "phone": "5555550100", "email": "MARIA@EXAMPLE.COM"})
        a = shown("m1dqc", got["Schedule M1DQC"])
        self.assertEqual([a.get(f"{c}{k}") for c in "abc" for k in (1, 3, 4, 5, 6, 7, 8, 9, 10, 11)],
                         ["ANA", "000112222", "02/01/2015", "DAUGHTER", "X", "12", None, None, "X", None, "LEO", "000113333", "06/15/2007", "SON", "X", "12", "X", None, None, "X"] + [None] * 10)
        a = shown("m1ref", got["Schedule M1REF"])
        self.assertEqual([a.get(k) for k in ("3", "3a", "4", "14")], ["338", "1", "907", "1245"])
        a = shown("m1w", got["Schedule M1W"])
        self.assertEqual([a[k] for k in ("w1_who", "w1_wages", "w1_tax", "w2_who", "w2_tax", "1", "4")], ["1", "38000", "350", "2", "230", "580", "580"])

    def test_negative_income(self):
        """The booklet wants a negative number on lines 1 and 3, without commas."""
        r = single(0)
        r["sales"] = [{"broker": "Example Brokerage", "term": "long", "proceeds": 1000, "cost": 11000, "on_1099b": True, "basis_reported_to_irs": True, "owner": "taxpayer"}]
        a = shown("m1", dict(pages(r))["Form M1"])
        self.assertEqual([a.get(k) for k in ("1", "3", "9", "10")], ["-3000", "-3000", None, None])

    def test_negative_income_on_two_schedules(self):
        """Schedules M1ED (line 1) and M1CD (line 5) want it in parentheses instead."""
        r = family()
        fd, st, private = parts(r, PRIVATE)
        from states import STATES
        st["ED"]["1"] = -3000
        st["CD"] = {"1": 0, "5": -3000, "9": 100, "count": 1, "people": []}
        got = dict(STATES["MN"].forms(r, fd, st, private, blank("m1").parent))
        self.assertEqual((shown("m1ed", got["Schedule M1ED"])["1"], shown("m1cd", got["Schedule M1CD"])["5"]), ("(3000)", "(3000)"))

    def test_no_instruction_pages_in_the_packet(self):
        self.assertEqual([len(p) for _, p in pages(family()) if p], [2, 1, 2, 1, 1, 1, 1, 1, 1])

    def test_a_fourth_child_gets_another_schedule(self):
        got = dict(pages(pair(30000, 0, 4)))
        self.assertEqual(len(got["Schedule M1DQC"]), 2)
        self.assertEqual(shown("m1dqc", got["Schedule M1DQC"][1:])["a1"], "MAX")


    def test_a_sixth_employer_gets_a_statement(self):
        r = single(0)
        r["w2s"] = [w2("taxpayer", f"Employer {i}", 5000, 100 + i) for i in range(1, 7)]
        got = dict(pages(r))
        a = shown("m1w", got["Schedule M1W"])
        self.assertEqual((a["w5_tax"], a["1"], a["4"]), ("105", "621", "621"))
        text = got["Statement for Minnesota"][0].extract_text()
        self.assertIn("Employer 6", text)
        self.assertIn("$106", text)


class Mailing(Minnesota):
    def test_refund(self):
        x = mail(family())
        self.assertIn("Mail Station 0010", x["address"])
        self.assertIn("staple", x["stack"])
        text = " ".join(" ".join(t) if isinstance(t, tuple) else t for t in x["write"] + x["attach"])
        for words in ("Minnesota tax ID", "account number", "Certificate of Rent Paid", "Don't send your W-2s"):
            self.assertIn(words, text)

    def test_owing(self):
        pay = mail(single(58000))["pay"]
        self.assertIn("revenue.state.mn.us", pay)
        self.assertIn("voucher", pay)


if __name__ == "__main__":
    unittest.main()
