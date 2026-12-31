"""Oregon. The expected numbers come from the 2025 Form OR-40 instructions, Publication OR-17 and the printed tables, or were worked out by hand from the forms."""
import copy
import json
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/do-my-taxes/scripts"))
from pypdf import PdfReader  # noqa: E402

import engine  # noqa: E402
import packet  # noqa: E402
import pdfkit  # noqa: E402
import prepare  # noqa: E402
import setup_state  # noqa: E402

DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/oregon.json").read_text())


class Worksheets(unittest.TestCase):
    def test_printed_table_rows(self):
        """Rows from all over the tax tables: the lowest income in each, column S and column J."""
        from states.or_ import tax
        for low, s, j in ((0, 0, 0), (20, 2, 2), (50, 4, 4), (100, 7, 7), (4300, 207, 207), (4400, 212, 211), (9000, 523, 435), (14900, 998, 833), (19500, 1400, 1144), (24400, 1829, 1520), (34500, 2713, 2404), (49900, 4060, 3751)):
            self.assertEqual((tax(low, "single", DATA), tax(low, "mfj", DATA)), (s, j), low)
        self.assertEqual((tax(19, "single", DATA), tax(19525, "single", DATA), tax(49999, "hoh", DATA), tax(49999, "qss", DATA)), (0, 1400, 3751, 3751))

    def test_rate_charts(self):
        """Daniel and Madison's $75,500 is $5,987. Then the start of each line of both charts."""
        from states.or_ import tax
        self.assertEqual([tax(x, "mfj", DATA) for x in (50000, 75500, 250000, 260000)], [3756, 5987, 21256, 22246])
        self.assertEqual([tax(x, "single", DATA) for x in (50000, 60000, 125000, 135000)], [4065, 4940, 10628, 11617])

    def test_federal_tax(self):
        """Line 22 less the advance credit paid back, plus other income taxes, less three refundable credits, up to the limit for the income."""
        from states.or_ import federal_tax
        F = {"11a": 60000, "22": 5000, "29": 1000}
        self.assertEqual(federal_tax(F, {"1a": 400, "8": 200, "4": 900, "11": 50, "12": 70}, 300, "single", DATA), 3500)
        for status, agi, most in (("single", 124999, 8500), ("single", 125000, 6800), ("single", 144999, 1700), ("single", 145000, 0), ("hoh", 249999, 8500), ("mfj", 250000, 6800), ("qss", 279999, 3400), ("mfj", 290000, 0)):
            self.assertEqual(federal_tax({"11a": agi, "22": 40000, "29": 0}, {}, 0, status, DATA), most, (status, agi))
        self.assertEqual(federal_tax({"11a": 9000, "22": 0, "29": 800}, {}, 0, "single", DATA), 0)

    def test_standard_deduction(self):
        """Joni and Mike $6,670, Matt and Sandy $7,670, and Homer, a dependent who earned $1,135, $1,585."""
        from states.or_ import standard_deduction
        for status, boxes, expected in (("single", 0, 2835), ("mfj", 0, 5670), ("hoh", 0, 4560), ("qss", 0, 5670), ("mfj", 1, 6670), ("mfj", 2, 7670), ("hoh", 2, 6960), ("single", 1, 4035), ("qss", 1, 6670)):
            self.assertEqual(standard_deduction(status, boxes, None, DATA), expected, (status, boxes))
        for earned, boxes, expected in ((1135, 0, 1585), (0, 0, 1350), (900, 0, 1350), (2384, 0, 2834), (9000, 0, 2835), (1135, 1, 2785)):
            self.assertEqual(standard_deduction("single", boxes, earned, DATA), expected, earned)

    def test_itemized(self):
        """Medical over 7.5% of 50,000 is 1,250. Oregon tax stays out: 600 + 45,000 + 100 is held to 40,000."""
        from states.or_ import itemized
        sa = {"1": 5000, "5a": 4000, "5b": 45000, "5c": 100, "8a": 9000, "8c": 200, "11": 1000, "12": 50}
        A = itemized(sa, 50000, 600, 0, DATA)
        self.assertEqual([A[k] for k in ("1", "2", "3", "4", "5", "6", "7", "9", "11", "12", "14", "17", "18", "19", "21", "23")], [5000, 50000, 3750, 1250, 600, 45000, 100, 40000, 40000, 9000, 200, 9200, 1000, 50, 1050, 51500])
        self.assertEqual(itemized(sa, 50000, 600, 300, DATA)["23"], 51200)
        self.assertEqual(itemized(dict(sa, **{"1": 0}), 50000, 600, 0, DATA)["23"], 50250)

    def test_older_medical(self):
        """Leah's $1,542, Kenneth and Sophia's $2,190, and Margaret, who doesn't itemize."""
        from states.or_ import older_medical
        self.assertEqual(older_medical({"taxpayer": 2150}, {"1": 4700, "3": 3375}, 45000, "mfj", DATA), 1542)
        self.assertEqual(older_medical({"taxpayer": 1200, "spouse": 7700}, {"1": 8900, "3": 5850}, 78000, "mfj", DATA), 790 + 1400)
        self.assertEqual(older_medical({"taxpayer": 1200}, None, 20000, "single", DATA), 1200)
        for status, agi, most in (("single", 24999, 1800), ("single", 25000, 1400), ("single", 50000, 1000), ("single", 100000, 1000), ("single", 100001, 0), ("hoh", 49999, 1800), ("mfj", 99999, 1400), ("mfj", 200000, 1000), ("mfj", 200001, 0)):
            self.assertEqual(older_medical({"taxpayer": 9000}, None, agi, status, DATA), most, (status, agi))

    def test_kicker(self):
        """George and Robin, then Duane and Leslie, from the instructions."""
        from states.or_ import kicker
        joint = {"tax_before_credits": 6500, "other_state_credit": 300}
        self.assertEqual(kicker([joint], DATA), 612)
        self.assertEqual([kicker([{**joint, "share": {"own": own, "joint": 90000}}], DATA) for own in (40000, 50000)], [269, 343])
        duane, leslie = {"tax_before_credits": 7500, "other_state_credit": 0, "share": {"own": 32000, "joint": 80000}}, {"tax_before_credits": 2000, "other_state_credit": 200}
        self.assertEqual(kicker([duane, leslie], DATA), 474)
        self.assertEqual(kicker([], DATA), 0)

    def test_kids_credit(self):
        """$1,050 each up to five. $28,000 is 1,450 over: 0.29 of 2,100 is 609."""
        from states.or_ import kids_credit
        for children, income, expected in ((2, 28000, 1491), (1, 26550, 1050), (6, -500, 5250), (1, 31549, 0), (1, 31550, 0), (1, 31400, 31), (0, 100, 0)):
            self.assertEqual(kids_credit(children, income, DATA), expected, (children, income))

    def test_savings_credit(self):
        """Jesse and Stacey put in $4,000 with income of $150,000, and get $360."""
        from states.or_ import savings_credit
        for paid, agi, status, expected in ((4000, 150000, "mfj", 360), (1000, 72000, "single", 180), (100, 30000, "single", 100), (100, 30001, "single", 50), (100, 70001, "hoh", 25), (100, 250001, "mfj", 5), (900, 20000, "hoh", 180)):
            self.assertEqual(savings_credit(paid, agi, status, DATA), expected, (paid, agi))

    def test_retirement_credit(self):
        """$9,000 of pension, $2,000 of Social Security and $16,000 of household income: 7,500 - 2,000 - 1,000 is 4,500, and 9% is $405."""
        from states.or_ import retirement_credit
        for pension, benefits, household, status, expected in ((9000, 2000, 16000, "single", 405), (3000, 2000, 16000, "single", 270), (9000, 7500, 1000, "single", 0), (9000, 2000, 20500, "single", 0), (20000, 0, 31000, "mfj", 1260), (9000, 0, 22500, "hoh", 0)):
            self.assertEqual(retirement_credit(pension, benefits, household, status, DATA), expected, (pension, household))

    def test_care_percent(self):
        """Dan and Ashley: five people, $70,000 and a 4-year-old is 45%. Gary: ten people, $120,000 and a disabled 15-year-old is 30%."""
        from states.or_ import care_percent
        for size, agi, age, expected in ((5, 70000, 4, 45), (10, 120000, 15, 30), (2, 2115, 0, 10), (2, 2116, 2, 20), (2, 63450, 2, 4), (2, 63451, 2, 0), (3, 29315, 6, 70), (8, 162450, 40, 4), (4, 35366, 12, 66), (1, 100, 3, 0)):
            self.assertEqual(care_percent(size, agi, age, DATA), expected, (size, agi, age))


def family(**oregon):
    r = json.loads((ROOT / "examples/states/or.json").read_text())
    r["oregon"].update(oregon)
    return r


def w2(owner, employer, wages, tax=0, state="OR", **more):
    base = min(wages, 176100)
    return {"owner": owner, "employer": employer, "box1": wages, "box2": 0, "box3": base, "box4": round(base * .062, 2), "box5": wages,
            "box6": round(wages * .0145 + max(0, wages - 200000) * .009, 2), "state": [{"state": state, "wages": wages, "tax": tax}], **more}


PLAIN = {"college_savings": 0, "kicker": []}


def single(wages=0, **oregon):
    r = json.loads((ROOT / "examples/single.json").read_text())
    f = family(**PLAIN)
    r.update(address=f["address"], states=f["states"], w2s=[w2("taxpayer", "Example Books", wages)] * bool(wages), estimated_payments={"federal": 0, "oregon": 0}, qbi_loss_carryforward=0)
    r["oregon"] = {**f["oregon"], **oregon}
    return r


def pair(a=0, b=0, children=0, **oregon):
    """A couple with wages of a and b."""
    r = family(**PLAIN)
    r["oregon"].update(oregon)
    kid = r["dependents"][0]
    r.update(dependents=[dict(kid, first=n) for n in ("Ana", "Leo", "Rosa", "Max")[:children]], interest=[], qbi_loss_carryforward=0, w2s=[w2("taxpayer", "A", a)] * bool(a) + [w2("spouse", "B", b)] * bool(b))
    return r


def everything(r):
    x = engine.compute(copy.deepcopy(r))
    if x["state_stops"]:
        raise AssertionError(x["state_stops"])
    return x


def oregon(r):
    return everything(r)["states"]["OR"]


def lines(r, *keys):
    L = oregon(r)["L"]
    return [L.get(k, 0) for k in keys]


def codes(r, section):
    return dict(oregon(r)["C"][section])


def notes(r):
    return " ".join(everything(r)["notes"])


def born(r, day, who="taxpayer"):
    r[who]["birth_date"] = day
    return r


def pension(box1, kind="other", owner="taxpayer", **more):
    return {"owner": owner, "payer": "Example Pension Fund", "kind": "pension", "code": "7", "box1": box1, "box2a": box1, "oregon_kind": kind, **more}


def business(receipts, owner="taxpayer", **more):
    return {"owner": owner, "what": "Repairs", "code": "811490", "started_this_year": False, "cash_method": True, "materially_participates": True, "all_at_risk": True,
            "employees_or_equipment": False, "paid_contractors_600": False, "gross_receipts": receipts, **more}


def retired(benefits=0, *pensions, **more):
    """Someone of 70 without wages."""
    r = born(single(0, **more), "1955-05-05")
    r["retirement_income"], r["ssa_1099"] = list(pensions), [{"owner": "taxpayer", "box5": benefits, "includes_earlier_years": False}] * bool(benefits)
    return r


class Oregon(unittest.TestCase):
    def stops(self, r, words):
        self.assertIn(words, engine.compute(r)["state_stops"].get("OR", "it didn't stop"))

    def missing(self, r, words):
        with self.assertRaises(engine.InputError) as e:
            engine.compute(r)
        self.assertIn(words, str(e.exception))


class Return(Oregon):
    def test_single(self):
        """$58,000, less federal tax of 4,835 and 2,835, is 50,330. Tax 4,065 + 8.75% of 330 = 4,094, less 256."""
        self.assertEqual(lines(single(58000), "7", "9", "10", "14", "15", "16", "17", "18", "19", "20", "24", "25", "28", "29", "31", "40", "42", "46"),
                         [58000, 58000, 4835, 4835, 53165, 0, 2835, 2835, 50330, 4094, 4094, 256, 256, 3838, 3838, 0, 3838, 3838])

    def test_family(self):
        """The example. Federal tax is 3,618 less 2,700 for the children. 65,602 - 918 - 40 - 5,670 is 58,974: 3,756 + 785 = 4,541, less 4 x 256.
        The kicker is 9.863% of 4,200, and half of 1,200 saved for college is held to 360."""
        x = oregon(family())
        self.assertEqual([x["L"].get(k, 0) for k in ("7", "10", "13", "15", "18", "19", "20", "25", "31", "32", "33", "39", "40", "47", "53")], [65602, 918, 40, 64644, 5670, 58974, 4541, 1024, 3517, 414, 4000, 360, 4774, 1257, 1257])
        self.assertEqual((x["C"]["B"], x["C"]["F"], x["refund"], x["owed"]), ([("315", 40)], [("896", 360)], 1257, 0))

    def test_head_of_household_and_surviving_spouse(self):
        """Both use column J. 60,000 less 2,200 of child credit: federal tax is 4,111 or 3,009 before it."""
        r = single(60000)
        r.update(filing_status="hoh", dependents=[dict(family()["dependents"][0])])
        F = everything(r)["federal"]["f1040"]["22"]
        self.assertEqual(lines(r, "17", "19", "20", "25"), [4560, 55440 - F, 3756 + round((5440 - F) * .0875), 512])
        r.update(filing_status="qss", spouse_death_year=2024)
        F = everything(r)["federal"]["f1040"]["22"]
        self.assertEqual(lines(r, "10", "17", "25"), [F, 5670, 512])

    def test_someone_elses_dependent(self):
        """$5,000 of wages and $900 of interest. The standard deduction stops at 2,835, and there's no exemption credit. 5,900 - 46 - 2,835 = 3,019."""
        r = single(5000)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        r["interest"] = [{"payer": "Example Bank", "amount": 900}]
        self.assertEqual(lines(r, "7", "10", "17", "19", "20", "6a", "25", "31"), [5900, 46, 2835, 3019, 145, 0, 0, 145])

    def test_age_and_blind_boxes(self):
        r = born(born(pair(90000, 1000, older_medical={}), "1961-01-01"), "1961-01-02", "spouse")
        self.assertEqual(lines(r, "17"), [6670])
        r["spouse"]["blind"] = True
        self.assertEqual(lines(r, "17"), [7670])

    def test_exemptions(self):
        """The usual credit stops above $100,000 alone or $200,000 together. The disability ones stop above $100,000 for everyone."""
        r = pair(100000, children=2, severe_disability=["spouse"], disabled_children=["Leo"])
        self.assertEqual(lines(r, "6a", "6b", "6c", "6d", "6e", "25"), [1, 2, 2, 1, 6, 1536])
        r["w2s"] = [w2("taxpayer", "A", 100001)]
        self.assertEqual(lines(r, "6e", "25"), [6, 1024])
        r["w2s"] = [w2("taxpayer", "A", 200001)]
        self.assertEqual(lines(r, "25"), [0])
        self.assertEqual([lines(single(x), "25") for x in (100000, 100001)], [[256], [0]])
        self.missing(pair(9000, severe_disability=["James"]), "severe_disability")
        self.missing(pair(9000, children=1, disabled_children=["Zed"]), "disabled_children")
        r = pair(9000, children=1, disabled_children=["Ana"])
        r["dependents"][0].update(birth_date="2003-12-31", qualifying_child=False)
        self.missing(r, "21 or younger")

    def test_payments(self):
        r = pair(50000, 30000, credit_from_last_year=75, extension_payment=40)
        r["w2s"][0]["state"][0]["tax"], r["w2s"][1]["state"][0]["tax"] = 1500.3, 800.4
        r["estimated_payments"]["oregon"] = 200
        r["retirement_income"] = [pension(2000, owner="spouse", oregon_withheld=90)]
        self.assertEqual(lines(r, "33", "34", "35", "40"), [2391, 75, 240, 2706])

    def test_less_than_zero(self):
        r = single(0)
        r["sales"] = [{"broker": "Example Brokerage", "term": "long", "proceeds": 1000, "cost": 11000, "on_1099b": True, "basis_reported_to_irs": True}]
        self.assertEqual(lines(r, "7", "9", "15", "19", "20", "31"), [-3000, -3000, -3000, 0, 0, 0])


class Subtractions(Oregon):
    def test_social_security_and_us_interest(self):
        """Pension 50,000 and benefits of 20,000: 85% is taxed federally and none by Oregon."""
        r = retired(20000, pension(50000), older_medical={})
        r["interest"] = [{"payer": "Treasury", "amount": 500, "us_treasury": 500}]
        self.assertEqual(lines(r, "7", "11", "13"), [67500, 17000, 500])

    def test_oregon_refund(self):
        r = single(60000)
        r["state_refund"] = {"amount": 700, "itemized_last_year": True, "deducted_income_tax_last_year": True, "unusual": False, "line_5a": 3000, "line_5d": 5000, "line_5e": 5000, "line_17": 30000,
                             "filing_status_last_year": "single", "age_or_blind_boxes_last_year": 0}
        self.missing(r, "refund_from_oregon")
        r["oregon"]["refund_from_oregon"] = True
        self.assertEqual(lines(r, "7", "12"), [60700, 700])
        r["oregon"]["refund_from_oregon"] = False
        self.assertEqual(lines(r, "12"), [0])

    def test_federal_pension(self):
        """Jared: 173 of 423 months is 0.409, and 40.9% of 65,000 is 26,585."""
        r = retired(0, pension(65000, "federal", months_before_october_1991=173, months=423), older_medical={})
        self.assertEqual(codes(r, "B"), {"307": 26585})
        r["retirement_income"][0].update(months_before_october_1991=423)
        self.assertEqual(codes(r, "B"), {"307": 65000})
        r["retirement_income"][0].update(months_before_october_1991=424)
        self.missing(r, "months")
        del r["retirement_income"][0]["months"]
        self.missing(r, "months")
        r["oregon"]["household_income"] = 50000
        r["retirement_income"] = [pension(5000, "railroad"), pension(1000)]
        self.assertEqual(codes(r, "B"), {"330": 5000})
        del r["retirement_income"][1]["oregon_kind"]
        self.missing(r, "oregon_kind")

    def test_military_pay(self):
        """Gertrude and Merlin: 21,000 + 8,000 away, and 2,500 of other pay. Then Seth, whose other pay stops at 6,000."""
        r = pair(21000, 10500, military_pay={"taxpayer": {"away": 21000, "other": 0}, "spouse": {"away": 8000, "other": 2500}})
        self.assertEqual(codes(r, "B"), {"319": 31500})
        self.assertEqual(codes(single(20000, military_pay={"taxpayer": {"away": 10000, "other": 8000}}), "B"), {"319": 16000})
        self.missing(single(9000, military_pay={"taxpayer": {"away": 9001, "other": 0}}), "military_pay")
        self.missing(single(9000, military_pay={"taxpayer": 500}), "military_pay")

    def test_other_states_bonds(self):
        r = single(40000)
        r["tax_exempt_interest"] = [{"payer": "Example Bond Fund", "amount": 500, "oregon_exempt": 120}]
        x = oregon(r)
        self.assertEqual((x["C"]["A"], x["L"]["8"], x["L"]["9"]), ([("158", 380)], 380, 40380))
        del r["tax_exempt_interest"][0]["oregon_exempt"]
        self.missing(r, "oregon_exempt")

    def test_new_federal_deductions(self):
        """Tips, overtime and car loan interest count here too. The one for people 65 and older doesn't."""
        r = born(single(60000, older_medical={}), "1955-05-05")
        r["extra_deductions"] = {"qualified_tips": [{"employer": "Example Books", "amount": 3000}], "qualified_overtime": 5000, "car_loans": [{"vin": "1" * 17, "interest": 700}]}
        x = everything(r)
        self.assertEqual(dict(x["states"]["OR"]["C"]["B"]), {"390": 3000, "391": 5000, "392": 700})
        self.assertEqual(x["federal"]["s1a"]["37"], 6000)
        self.assertIn("65 or older", " ".join(x["notes"]))


class Deductions(Oregon):
    def test_itemizing_without_the_federal_return(self):
        """Mortgage interest 6,000 and property tax 4,000 lose to the federal standard deduction and beat Oregon's. Oregon withholding stays out."""
        r = single(80000, local_income_tax=35)
        r["w2s"][0]["state"][0]["tax"] = 5500
        r["itemized_deductions"] = {"mortgage_interest": 6000, "mortgage_within_limits": True, "real_estate_tax": 4000}
        x = everything(r)
        self.assertFalse(x["federal"]["itemized"])
        self.assertEqual([x["states"]["OR"]["L"][k] for k in ("16", "17", "18")], [10035, 2835, 10035])
        self.assertIn("itemizes", " ".join(x["notes"]))

    def test_sales_tax_on_the_federal_return(self):
        """Choosing sales tax on federal Schedule A means no income tax here, and Oregon doesn't take sales tax."""
        r = single(80000, local_income_tax=300)
        r["itemized_deductions"] = {"mortgage_interest": 20000, "mortgage_within_limits": True, "sales_tax": 900}
        self.assertEqual(lines(r, "16"), [20000])
        r["itemized_deductions"]["mortgage_interest"] = 6000
        self.assertEqual(lines(r, "16"), [6300])

    def test_without_a_green_card(self):
        """The booklet gives no standard deduction without permanent residence. ORS 316.695(1)(c)(F) only says that about a nonresident noncitizen."""
        self.stops(single(40000, noncitizen_without_green_card=True), "316.695")
        self.stops(pair(40000, noncitizen_without_green_card=True), "316.695")

    def test_older_medical(self):
        """Age 66 and $60,000 joint, with 7,000 of medical bills, 3,000 of them theirs. The floor is 4,500.
        Itemized: 0.429 x 4,500 is 1,931, held to 1,400, and 2,500 over the floor."""
        r = born(pair(60000, older_medical={"taxpayer": 3000}), "1959-12-31")
        r["itemized_deductions"] = {"medical_expenses": 7000, "mortgage_interest": 8000, "mortgage_within_limits": True}
        x = oregon(r)
        self.assertEqual((dict(x["C"]["B"])["351"], x["L"]["16"], x["A"]["4"]), (1400, 10500, 2500))
        r["itemized_deductions"] = {"medical_expenses": 7000}
        self.assertEqual(lines(r, "16", "17"), [0, 5670 + 1000])
        self.assertEqual(codes(r, "B"), {"351": 1400})
        del r["oregon"]["older_medical"]
        self.missing(r, "older_medical")
        self.missing(born(pair(60000, older_medical={"spouse": 5}), "1959-12-31"), "66")
        self.assertEqual(lines(born(pair(60000), "1960-01-01"), "13"), [0])

    def test_older_medical_can_beat_itemizing(self):
        """Single, 70, $20,000, with 1,600 of bills and 4,000 of gifts. Itemized is 4,100 and 1,500 more. The standard deduction is 4,035, and all 1,600."""
        r = born(single(20000, older_medical={"taxpayer": 1600}), "1955-05-05")
        r["itemized_deductions"] = {"medical_expenses": 1600, "charity_cash": 4000}
        self.assertEqual((lines(r, "16", "17", "18"), codes(r, "B")), ([0, 4035, 4035], {"351": 1600}))
        self.assertIn("special Oregon medical", notes(r))

    def test_cultural_trust(self):
        """$700 to the Cultural Trust alone: a credit of 500, and only the other 200 of it counts as a gift."""
        r = single(60000, cultural_trust=700)
        r["itemized_deductions"] = {"charity_cash": 5000}
        x = oregon(r)
        self.assertEqual((x["C"]["D"], x["L"]["16"]), ([("807", 500)], 4500))
        self.assertEqual(codes(pair(60000, cultural_trust=700), "D"), {"807": 700})


class Credits(Oregon):
    def test_political(self):
        self.assertEqual([lines(single(x, political_contributions=80), "26") for x in (75000, 75001)], [[50], [0]])
        self.assertEqual([lines(pair(x, political_contributions=80), "26") for x in (150000, 150001)], [[80], [0]])

    def test_savings(self):
        self.assertEqual(codes(single(72000, college_savings=1000, able_savings=100), "F"), {"896": 180, "897": 25})

    def test_retirement(self):
        """9% of the smaller of the pension or 7,500 less benefits and household income over 15,000. The federal part that came off doesn't count."""
        r = retired(2000, pension(9000), household_income=16000, older_medical={})
        self.assertEqual(codes(r, "D"), {"811": 405})
        r["retirement_income"][0].update(oregon_kind="federal", months_before_october_1991=10, months=15)
        self.assertEqual(codes(r, "D"), {"811": round((9000 - 6003) * .09)})
        r["retirement_income"] = [pension(4000, "railroad"), pension(1000)]
        self.assertEqual(codes(r, "D"), {"811": 90})
        del r["oregon"]["household_income"]
        self.missing(r, "household_income")
        self.assertEqual(codes(born(r, "1964-01-01"), "D"), {})
        self.assertEqual(codes(retired(0, pension(40000), older_medical={}), "D"), {})

    def test_earned_income(self):
        """9% of the federal credit, or 12% with a dependent under 3 at the end of the year."""
        r = pair(30000, children=2)
        eic = everything(r)["federal"]["f1040"]["27a"]
        self.assertGreater(eic, 5000)
        self.assertEqual(lines(r, "37"), [round(eic * .09)])
        r["dependents"][0]["birth_date"] = "2022-12-31"
        self.assertEqual(lines(r, "37"), [round(eic * .09)])
        r["dependents"][0]["birth_date"] = "2023-01-01"
        self.assertEqual(lines(r, "37"), [round(eic * .12)])

    def test_kids(self):
        """$28,000 is 1,450 over: 0.29 of 1,050 is 305. Overtime comes off income and goes back on. A child who lives elsewhere doesn't count."""
        r = pair(28000, children=2)
        self.assertEqual(lines(r, "38"), [0])
        r["dependents"][0]["birth_date"] = "2020-01-01"
        self.assertEqual(lines(r, "15", "38"), [28000, 745])
        r["extra_deductions"] = {"qualified_overtime": 1000}
        self.assertEqual(lines(r, "15", "38"), [27000, 745])
        r["dependents"][0].update(lived_with_you_over_half_year=False, qualifying_child=True)
        self.assertEqual(lines(r, "38"), [0])

    def test_kids_with_big_losses(self):
        """Wages of 60,000 and a business loss of 35,000: 15,000 of it goes back on, so 25,000 counts as 40,000."""
        r = pair(60000, children=1)
        r["dependents"][0]["birth_date"] = "2021-06-15"
        r["businesses"] = [business(1000, expenses={"supplies": 36000})]
        self.assertEqual(lines(r, "7", "38"), [25000, 0])
        r["businesses"][0]["expenses"]["supplies"] = 35000 + 1000 + 14000
        self.assertEqual(lines(r, "7", "38"), [11000, 0])
        r["w2s"] = [w2("taxpayer", "A", 40000)]
        r["businesses"][0]["expenses"]["supplies"] = 26000
        self.assertEqual(lines(r, "7", "38"), [15000, 1050])

    def test_kicker(self):
        r = single(30000, kicker=[{"tax_before_credits": 6500, "other_state_credit": 300, "share": {"own": 50000, "joint": 90000}}])
        self.assertEqual(lines(r, "32"), [343])
        self.assertIn("2024", notes(single(30000)))
        for bad in ({"tax_before_credits": 6500}, {"tax_before_credits": 100, "other_state_credit": 200}, {"tax_before_credits": 1, "other_state_credit": 0, "share": {"own": 5, "joint": 0}}):
            self.missing(single(30000, kicker=[bad]), "kicker")


def with_care(a=40000, b=30000, cost=6000, **care):
    """Ana is 10, Leo was 3 on January 1, and somebody looks after Leo."""
    r = pair(a, b, 2, care={"student": False, "released_children": 0, "paid_by_others": {}, **care})
    r["dependents"][1]["birth_date"] = "2021-06-15"
    r["care"] = {"providers": [{"name": "Little Sample Preschool", "address": "88 Example Road, Salem, OR 97301", "household_employee": False, "relative_who_cannot_count": False, "paid": cost, "kind": "organization", "phone": "555-555-0142",
                                "oregon_relationship": "none"}], "people": [{"who": "dependent 2", "expenses": cost, "cannot_care_for_self": False}], "paid_for_last_year": 0}
    return r


class Care(Oregon):
    def test_credit(self):
        """Four people and $70,000 is row R. For a 3-year-old that's 38% of 6,000."""
        x = oregon(with_care())
        self.assertEqual([x["W"][k] for k in ("4", "8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19", "20", "21", "22", "23", "24", "29")],
                         [6000, 6000, 0, 6000, 4, 0, 4, 0, 4, 12000, 0, 12000, 6000, 40000, 30000, 6000, 38, 2280, 2280])
        self.assertEqual(x["C"]["F"], [("895", 2280)])

    def test_benefits_from_work(self):
        """$5,000 through work comes off the limit of 12,000, not off the cost: 7,000 of 9,000."""
        r = with_care(cost=9000)
        r["w2s"][0]["box10"] = 5000
        r["care"]["benefits"] = {"carried_in": 0, "forfeited": 0, "expenses_incurred": 9000}
        x = oregon(r)
        self.assertEqual([x["W"][k] for k in ("10", "17", "18", "22", "29")], [9000, 5000, 7000, 7000, 2660])

    def test_household(self):
        """Someone else paid 1,000. A child released to the other parent still counts in the household, so it's row P of five people's table."""
        x = oregon(with_care(released_children=1, paid_by_others={"Leo": 1000}))
        self.assertEqual([x["W"][k] for k in ("8", "9", "10", "11", "12", "15", "23")], [7000, 1000, 6000, 4, 1, 5, 45])
        r = with_care()
        r["dependents"][0]["lived_with_you_over_half_year"] = False
        x = oregon(r)
        self.assertEqual([x["W"][k] for k in ("11", "14", "15", "23")], [4, 1, 3, 6])

    def test_too_much_income(self):
        """The limit for four is $96,450."""
        r = with_care(60000, 40000)
        self.assertEqual((oregon(r)["W"], codes(r, "F")), (None, {}))

    def test_goes_by_the_larger_income(self):
        """ORS 315.264(2) and (4): "Greater of Federal or Oregon Adjusted Gross Income". Other states' bond interest counts only for Oregon. $70,000 is row R and $71,000 is row S, 33%."""
        from states.or_ import care_percent
        r = with_care()
        r["tax_exempt_interest"] = [{"payer": "Example Muni Fund", "amount": 1000, "private_activity_bonds": 0, "oregon_exempt": 0}]
        x = oregon(r)
        self.assertEqual((x["L"]["7"], x["L"]["9"]), (70000, 71000))
        self.assertEqual((x["W"]["23"], x["W"]["29"]), (care_percent(4, 71000, 3, DATA), 6000 * care_percent(4, 71000, 3, DATA) // 100))
        self.assertLess(x["W"]["23"], 38)
        r = with_care(56450, 40000)                                    # right at the limit, then over it for Oregon only
        self.assertIsNotNone(oregon(r)["W"])
        r["tax_exempt_interest"] = [{"payer": "Example Muni Fund", "amount": 1000, "private_activity_bonds": 0, "oregon_exempt": 0}]
        self.assertIsNone(oregon(r)["W"])

    def test_what_it_needs(self):
        self.stops(with_care(student=True), "OR-WFHDC-ST")
        self.missing(with_care(paid_by_others={"Zed": 5}), "paid_by_others")
        r = with_care()
        del r["care"]["providers"][0]["phone"]
        self.missing(r, "phone")
        r = with_care()
        r["care"]["providers"][0]["address"] = "88 Example Road"
        self.missing(r, "address")
        r = with_care()
        del r["oregon"]["care"]
        self.missing(r, "care")


class Warnings(Oregon):
    def test_transit(self):
        """$20,000 of profit, less 400, is 19,600. TriMet takes 0.8237% and Lane 0.8%. The form starts before the 92.35% step."""
        r = single(0)
        r["businesses"] = [business(20000)]
        self.missing(r, "transit_district")
        r["oregon"]["transit_district"] = {}
        self.assertNotIn("OR-TM", notes(r))
        r["oregon"]["transit_district"] = {"taxpayer": "TriMet"}
        for part in ("Form OR-TM", "$161", "isn't in this packet"):
            self.assertIn(part, notes(r))
        r["oregon"]["transit_district"] = {"taxpayer": "Lane"}
        for part in ("Form OR-LTD", "$157"):
            self.assertIn(part, notes(r))
        r["oregon"]["transit_district"] = {"taxpayer": "Bend"}
        self.missing(r, "transit_district")

    def test_statewide_transit(self):
        n = notes(single(30000, wages_without_transit_tax={"taxpayer": 30000}))
        self.assertIn("Form OR-STI", n)
        self.assertIn("$30", n)

    def test_portland_area(self):
        """Taxable income over $125,000 alone, or $200,000 together."""
        self.missing(single(140000), "metro_or_multnomah")
        self.assertIn("portland.gov", notes(single(140000, metro_or_multnomah=True)))
        self.assertNotIn("portland.gov", notes(single(140000, metro_or_multnomah=False)))
        self.assertNotIn("portland.gov", notes(pair(140000)))

    def test_paying_too_little(self):
        self.assertIn("Form OR-10", notes(single(58000)))
        self.assertNotIn("Form OR-10", notes(single(15000)))


class Stops(Oregon):
    def test_what_isnt_done(self):
        self.stops(single(50000, other_adjustments=True), "OR-ASC")
        self.stops(single(50000, other_credits=True), "credit")
        r = single(50000)
        r["w2s"][0]["state"] = [{"state": "WA", "wages": 50000, "tax": 0}]
        self.stops(r, "WA")


PRIVATE = {"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654", "dependent_ssns": ["000-11-2222", "000-11-3333", "000-11-4444", "000-11-5555"], "routing": "021000021", "account": "000123456789", "account_type": "checking", "care_provider_ids": ["00-7654321"]}
FORMS = {"Form OR-40": "or-40", "Schedule OR-A": "or-a", "Schedule OR-ASC": "or-asc", "Schedule OR-ADD-DEP": "or-add-dep", "Schedule OR-WFHDC": "or-wfhdc"}


def blank(form):
    path = setup_state.folder(2025, "oregon") / DATA["forms"][form]["url"].rsplit("/", 1)[-1]
    if not path.exists():
        raise unittest.SkipTest("OR forms not downloaded")
    return path


def parts(r, private=PRIVATE):
    x = everything(r)
    fd = x["federal"]
    return fd, x["states"]["OR"], prepare.clean_private({**private, "dependent_ssns": private["dependent_ssns"][:len(fd["deps"])]}, fd["deps"])


def pages(r, private=PRIVATE):
    from states import STATES
    blank("or-40")
    fd, st, private = parts(r, private)
    return STATES["OR"].forms(r, fd, st, private, setup_state.folder(2025, "oregon"))


def mail(r, private=PRIVATE):
    from states import STATES
    fd, st, private = parts(r, private)
    return STATES["OR"].filing(r, fd, st, private)


def written(page):
    out = []
    page.extract_text(visitor_text=lambda text, cm, tm, *_: out.append((round(tm[4] * cm[0] + cm[4], 1), round(tm[5] * cm[3] + cm[5], 1), text.strip())) if text.strip() else None)
    return out


def shown(form, out):
    """{our name for a box: what was printed inside it}, read back from the filled pages. A checked box shows X."""
    from states.or_ import Oregon as state
    found = {}
    for page, empty in zip(out, PdfReader(str(blank(form))).pages):
        old = set(written(empty))
        new = [x for x in written(page) if x not in old]
        for name, box, options, *_ in pdfkit.widgets(empty):
            text = "".join(t for x, y, t in sorted(new) if box[0] - 1 <= x <= box[2] and box[1] - 1 <= y <= box[3])
            for key in [k for k, v in state.MAPS[form].items() if text and v in ([f"{name}/{o}" for o in options] or [name])]:
                found[key] = text
    return found


def filled(r, private=PRIVATE):
    out = {}
    for name, sheets in pages(r, private):
        if name in FORMS:
            out.setdefault(name, []).append(shown(FORMS[name], sheets))
    return {name: x[0] if len(x) == 1 else x for name, x in out.items()}


def most():
    """Four children, five kinds of subtraction, itemized deductions and the care credit."""
    r = with_care(45000, 38000)
    kid = r["dependents"][0]
    r["dependents"] += [dict(kid, first="Rosa", birth_date="2012-03-04"), dict(kid, first="Max", birth_date="2024-05-06", relationship="Foster son")]
    r["oregon"].update(local_income_tax=100, military_pay={"taxpayer": {"away": 0, "other": 3000}}, college_savings=500, able_savings=100, cultural_trust=50, disabled_children=["Rosa"], severe_disability=["spouse"], us_government_dividends=20,
                       kicker=[{"tax_before_credits": 5000, "other_state_credit": 0}])
    r["interest"] = [{"payer": "US Treasury bills", "owner": "joint", "amount": 40, "us_treasury": 40}]
    r["tax_exempt_interest"] = [{"payer": "Example Bond Fund", "owner": "joint", "amount": 500, "oregon_exempt": 120}]
    r["dividends"] = [{"payer": "Example Fund", "owner": "joint", "ordinary": 200, "qualified": 100}]
    r["extra_deductions"] = {"qualified_tips": [{"employer": "B", "amount": 2000}], "qualified_overtime": 1000, "car_loans": [{"vin": "1" * 17, "interest": 700}]}
    r["itemized_deductions"] = {"mortgage_interest": 9000, "mortgage_within_limits": True, "real_estate_tax": 4000, "charity_cash": 600}
    return r


class Boxes(Oregon):
    def test_lines_run_down_the_page(self):
        """Goes by where each box is, not by its name."""
        from states.or_ import Oregon as state
        orders = {"or-40": ["first last ssn sp_first sp_last sp_ssn street city country", "6a 6b d1_first d1_ssn d2_first d2_ssn d3_first d3_ssn 6c 6d 6e", "7 8 9 10 11 12 13 14 15 16 17 18 19", "20 21 22 23 24 25 26 27 28 29 30 31",
                            "32 33 34 35 36 37 38 39 40 41 42 43 44", "45 46 47 48 49 50 51 52 53 routing"],
                  "or-a": ["1 2 3 4 5 6 7 9 10 11", "12 13 14 16 17 18 19 20 21 22 23"], "or-asc": ["A1 A2 A5 B1 B2 B3 B7", "D1 D2 D3 D4 D5 D16", "F1 F2 F3 F7"], "or-add-dep": ["d1_first d1_ssn d2_first d2_ssn d3_first d4_first d5_first d5_ssn 6 7"],
                  "or-wfhdc": ["first sp_first p1_first p1_business p1_street p1_city p1_ssn p1_phone p1_paid", "p2_first p2_paid p3_first p3_paid 4", "q1_first q1_ssn q1_h q1_i q1_j q2_first q2_j q3_first q3_j", "8 9 10 11 12 13 14 15", "16 17 18 19 20 21 22 23 24 25 26 27 28 29"]}
        for form, runs in orders.items():
            sheets = [{name: box for name, box, *_ in pdfkit.widgets(p)} for p in PdfReader(str(blank(form))).pages]
            for keys in runs:
                spots = [state.MAPS[form][k] for k in keys.split()]
                at = next(s for s in sheets if spots[-1] in s)
                heights = [at[s][1] for s in spots]
                self.assertTrue(all(a > b for a, b in zip(heights, heights[1:])), (form, keys, heights))

    def test_family(self):
        """Capital letters everywhere, and dependents from youngest to oldest."""
        got = filled(family())
        self.assertEqual(list(got), ["Form OR-40", "Schedule OR-ASC"])
        self.assertEqual(got["Form OR-40"], {
            "first": "MARIA", "mi": "T", "last": "SAMPLE", "ssn": "000123456", "dob": "04121985", "sp_first": "JAMES", "sp_last": "SAMPLE", "sp_ssn": "000987654", "sp_dob": "09301983", "street": "100 EXAMPLE STREET, APT 4B", "city": "SALEM",
            "state": "OR", "zip": "97301", "phone": "5555550100", "mfj": "X", "6a": "1", "6a_regular": "X", "6b": "1", "6b_regular": "X", "d1_first": "ANA", "d1_last": "SAMPLE", "d1_dob": "02012015", "d1_ssn": "000112222", "d1_code": "SD",
            "d2_first": "LEO", "d2_last": "SAMPLE", "d2_dob": "06152007", "d2_ssn": "000113333", "d2_code": "SD", "6c": "2", "6d": "0", "6e": "4",
            "7": "65602", "9": "65602", "10": "918", "13": "40", "14": "958", "15": "64644", "16": "0", "17": "5670", "18": "5670", "19": "58974", "20": "4541", "24": "4541", "25": "1024", "28": "1024", "29": "3517", "31": "3517",
            "32": "414", "33": "4000", "39": "360", "40": "4774", "41": "1257", "47": "1257", "53": "1257", "checking": "X", "routing": "021000021", "account": "000123456789"})
        self.assertEqual(got["Schedule OR-ASC"], {"last": "SAMPLE", "ssn": "000123456", "B1_code": "315", "B1": "40", "B7": "40", "F1_code": "896", "F1": "360", "F7": "360"})

    def test_digits_line_up(self):
        """The commas are printed between the boxes, so 65,602 skips one."""
        box = next(b for p in PdfReader(str(blank("or-40"))).pages for n, b, *_ in pdfkit.widgets(p) if n == "or-40-p3-1")
        step = (box[2] - box[0]) / 11
        spots = [int((x + 3 - box[0]) // step) for x, y, text in sorted(written(pages(family())[0][1][2])) if box[0] <= x <= box[2] and box[1] <= y <= box[3] and text.isdigit()]
        self.assertEqual(spots, [5, 6, 8, 9, 10])

    def test_minus_sign(self):
        r = single(0)
        r["sales"] = [{"broker": "Example Brokerage", "term": "long", "proceeds": 1000, "cost": 11000, "on_1099b": True, "basis_reported_to_irs": True}]
        a = filled(r)["Form OR-40"]
        self.assertEqual([a[k] for k in ("7", "9", "15", "19")], ["\u20133000", "\u20133000", "\u20133000", "0"])

    def test_boxes_for_age_and_exemptions(self):
        r = born(pair(50000, severe_disability=["taxpayer"], older_medical={}), "1955-05-05")
        r["spouse"]["blind"] = True
        a = filled(r)["Form OR-40"]
        self.assertEqual({k for k in a if k[:2] in ("6a", "6b", "17")}, {"6a", "6a_regular", "6a_severe", "6b", "6b_regular", "17", "17a", "17d"})
        r = single(5000)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        a = filled(r)["Form OR-40"]
        self.assertEqual((a["6a"], a["6a_claimed"], "6a_regular" in a, a["single"]), ("0", "X", False, "X"))

    def test_most_schedules(self):
        r = most()
        got, st = filled(r), oregon(r)
        self.assertEqual(list(got), ["Form OR-40", "Schedule OR-A", "Schedule OR-ASC", "Schedule OR-ADD-DEP", "Schedule OR-WFHDC"])
        a, first, second = got["Form OR-40"], *got["Schedule OR-ASC"]
        self.assertEqual([a[k] for k in ("d1_first", "d2_first", "d3_first", "d1_code", "d3_code", "6c", "6d", "6e")], ["MAX", "LEO", "ANA", "FC", "SD", "4", "1", "8"])
        d = got["Schedule OR-ADD-DEP"]
        self.assertEqual([d[k] for k in ("d1_first", "d1_ssn", "d1_disabled", "6", "7")], ["ROSA", "000114444", "X", "1", "1"])
        self.assertEqual([(first[f"B{i}_code"], first[f"B{i}"]) for i in (1, 2, 3)] + [(second[f"B{i}_code"], second[f"B{i}"]) for i in (1, 2)], [("315", "60"), ("319", "3000"), ("390", "2000"), ("391", "1000"), ("392", "700")])
        self.assertEqual((first["A1_code"], first["A1"], first["A5"], first["B7"], a["13"]), ("158", "380", "380", "6760", "6760"))
        self.assertNotIn("B7", second)
        self.assertEqual((first["D1_code"], first["D1"], first["D16"]), ("807", "50", "50"))
        self.assertEqual([first[f"F{i}_code"] for i in (1, 2, 3)], ["895", "896", "897"])
        self.assertEqual({k: x for k, x in got["Schedule OR-A"].items()}, {"last": "SAMPLE", "ssn": "000123456", "5": "100", "6": "4000", "9": "4100", "11": "4100", "12": "9000", "17": "9000", "18": "550", "21": "550", "23": "13650"})
        w = got["Schedule OR-WFHDC"]
        self.assertEqual([w[k] for k in ("p1_business", "p1_street", "p1_city", "p1_state", "p1_zip", "p1_ein", "p1_phone", "p1_code", "p1_paid", "q1_first", "q1_ssn", "q1_dob", "q1_code", "q1_j", "15")],
                         ["LITTLE SAMPLE PRESCHOOL", "88 EXAMPLE ROAD", "SALEM", "OR", "97301", "007654321", "5555550142", "NR", "6000", "LEO", "000113333", "06152021", "SD", "6000", "6"])
        self.assertEqual(w["23_ones"] + "." + w["23"], f"0.{st['W']['23']}")

    def test_a_person_who_looks_after_a_child(self):
        r = with_care()
        r["care"]["providers"][0].update(name="Rosa Q Example", kind="person", oregon_relationship="grandmother")
        w = filled(r)["Schedule OR-WFHDC"]
        self.assertEqual([w[k] for k in ("p1_first", "p1_last", "p1_ssn", "p1_code")], ["ROSA Q", "EXAMPLE", "007654321", "GP"])

    def test_federal_copy(self):
        """Oregon wants Form 1040 with Schedules 1, 1-A, 2 and 3, and no others. The federal care credit is on Schedule 3, and Schedule 3's second page is empty."""
        r = most()
        name, copy_pages = pages(r)[-1]
        self.assertIn("federal Form 1040 with Schedules 1-A and 3", name)
        self.assertNotIn("Schedule 8812", name)
        self.assertEqual(len(copy_pages), 5)


class Mailing(Oregon):
    def test_refund(self):
        x = mail(family())
        self.assertEqual(x["address"], ["REFUND", "Oregon Department of Revenue", "PO Box 14700", "Salem OR 97309-0930"])
        for part in ("Actual size", "100%", "black ink", "photocopies", "page 1"):
            self.assertIn(part, x["print"])
        self.assertIn("page 7", x["sign"])
        self.assertIn("staples", x["stack"])
        self.assertIn("W-2", " ".join(map(str, x["attach"])))

    def test_owing(self):
        x = mail(single(58000))
        self.assertEqual(x["address"][1:], ["PO Box 14555", "Salem OR 97309-0940"])
        for part in ("Oregon Department of Revenue", "2025 Form OR-40", "last four digits", "No voucher", "oregon.gov/dor"):
            self.assertIn(part, x["pay"])

    def test_a_dollar(self):
        r = single(58000)
        r["w2s"][0]["state"][0]["tax"] = 3837
        self.assertIn("less than $2", mail(r)["pay"])

    def test_care_provider_number(self):
        r = with_care()
        self.assertNotIn("care provider", " ".join(map(str, mail(r)["write"])))
        self.assertIn("care provider", " ".join(map(str, mail(r, {**PRIVATE, "care_provider_ids": []})["write"])))
        r["care"]["providers"][0]["tax_exempt"] = True
        self.assertIn("Form W-10", " ".join(map(str, mail(r)["attach"])))


if __name__ == "__main__":
    unittest.main()
