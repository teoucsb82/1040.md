"""Iowa. The expected numbers were worked out by hand from the 2025 instructions and worksheets."""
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

DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/iowa.json").read_text(), parse_float=D)
PLAIN = {"tuition_and_textbooks": {}, "early_childhood_expenses": {}, "volunteer_months": {}, "college_savings": [], "county": "77", "school_district": "6957"}     # West Des Moines, no surtax


def family(**iowa):
    r = json.loads((ROOT / "examples/states/ia.json").read_text())
    r["iowa"].update(iowa)
    return r


def w2(owner, employer, wages, tax=0, state="IA"):
    base = min(wages, 176100)
    return {"owner": owner, "employer": employer, "box1": wages, "box2": 0, "box3": base, "box4": round(base * .062, 2), "box5": wages,
            "box6": round(wages * .0145 + max(0, wages - 200000) * .009, 2), "state": [{"state": state, "wages": wages, "tax": tax}]}


def pair(a=0, b=0, births=(), tax=0, **iowa):
    """A couple with wages of a and b."""
    r = family(**{**PLAIN, **iowa})
    kid = r["dependents"][0]
    r.update(dependents=[dict(kid, first=n, birth_date=d) for n, d in zip(("Ana", "Leo", "Rosa", "Max"), births)], interest=[], qbi_loss_carryforward=0,
             w2s=[w2("taxpayer", "A", a, tax)] * bool(a) + [w2("spouse", "B", b)] * bool(b))
    if not births:
        del r["iowa"]["tuition_and_textbooks"], r["iowa"]["early_childhood_expenses"]
    return r


def parent(births, wages=0, status="hoh", **iowa):
    r = pair(wages, births=births, **iowa)
    del r["spouse"]
    r["filing_status"] = status
    return r


def single(wages=0, claimed="no", tax=0, **iowa):
    r = pair(wages, tax=tax, claimed_as_dependent=claimed, **iowa)
    del r["spouse"]
    r["filing_status"] = "single"
    r["taxpayer"]["can_be_claimed_as_dependent"] = claimed != "no"
    return r


def older(r, *people, day="1950-04-12"):
    for who in people or ("taxpayer",):
        r[who]["birth_date"] = day
        r["iowa"].setdefault("health_premiums", {})
    return r


def pension(r, owner="taxpayer", amount=0, kind="qualified", code="7", **more):
    x = {"payer": "Example Pension", "owner": owner, "kind": "pension", "code": code, "box1": amount, "box2a": amount, "iowa_kind": kind, "payer_address": "9 Sample Road, Ames, IA 50010", **more}
    r["retirement_income"].append(x)
    return r


def everything(r):
    x = engine.compute(copy.deepcopy(r))
    if x["state_stops"]:
        raise AssertionError(x["state_stops"])
    return x


def iowa(r):
    return everything(r)["states"]["IA"]


def sheet(r, form, *keys):
    S = iowa(r)["V"][form]
    return [S.get(k, 0) for k in keys]


def lines(r, *keys):
    return sheet(r, "IA 1040", *keys)


def schedule(r, *keys):
    return sheet(r, "IA 1040 Schedule 1", *keys)


def notes(r):
    return " ".join(everything(r)["notes"])


class Checks(unittest.TestCase):
    def stops(self, r, words=""):
        x = engine.compute(copy.deepcopy(r))
        self.assertIn(words, str(x["state_stops"]))
        self.assertTrue(x["state_stops"], "it didn't stop")

    def asks(self, r, words):
        with self.assertRaises(engine.InputError) as e:
            engine.compute(copy.deepcopy(r))
        self.assertIn(words, str(e.exception))


class Tables(unittest.TestCase):
    def test_districts(self):
        """The 2025 table (41-027) has 99 counties. Six add 1% for emergency medical services, so a district there is one point higher than next door."""
        from states.ia import surtax
        self.assertEqual(sorted(DATA["counties"]), [f"{i:02}" for i in range(1, 100)])
        self.assertEqual(DATA["ems_counties"], ["04", "15", "76", "81", "83", "95"])
        for county, district, percent in (("01", "0018", 8), ("03", "5310", 20), ("04", "0081", 2), ("68", "0081", 1), ("05", "2151", 3), ("15", "2151", 4), ("24", "4860", 2), ("81", "4860", 3), ("57", "4086", 4), ("77", "6957", 0), ("85", "0225", 3), ("99", "6867", 5)):
            self.assertEqual(surtax(county, district, DATA), percent, (county, district))
        self.assertTrue(all(set(c["districts"]) <= set(DATA["districts"]) for c in DATA["counties"].values()))


class Example(Checks):
    def test_example(self):
        """60,000 of pay, 62.33 and 40.10 of interest, so 60,102. The federal standard deduction leaves 28,602. Less 40 of Treasury interest and 600 of college savings: 27,962."""
        self.assertEqual(lines(family(), "1a", "1b", "1c", "1d", "1e", "1f", "2", "3", "4"), [60102, 0, 60102, 31500, 0, 0, 28602, -640, 28602 - 640])
        self.assertEqual(schedule(family(), "1B", "12B", "13", "14", "20", "21"), [40, 40, -40, 600, -600, -640])
        # 27,962 x 3.8% = 1,062.56. Credits: 4 x 40, 25% of 700, and 125 for six months as a volunteer.
        self.assertEqual(lines(family(), "5", "7", "8", "9", "10", "11", "12"), [1063, 1063, 160, 175, 125, 160 + 175 + 125, 1063 - 460])
        # Marion's surtax is 4% of 603, or 24.12
        self.assertEqual(lines(family(), "18", "19", "20", "22"), [603, 24, 627, 627])
        # 25% of 800, 15% of the federal 907 (136.05), and 700 + 420.40 withheld
        self.assertEqual(lines(family(), "24", "25", "28", "30", "31a", "32", "34"), [200, 136, 1120, 1456, 1456 - 627, 829, 0])
        self.assertEqual((iowa(family())["refund"], iowa(family())["owed"]), (829, 0))


class Tax(Checks):
    def test_single(self):
        """40,000 less 15,750 is 24,250. 3.8% is 921.50, less the $40 credit."""
        self.assertEqual(lines(single(40000), "4", "5", "8", "12", "box"), [24250, 922, 40, 882, 0])

    def test_negative(self):
        """With no federal taxable income, line 2 goes below zero."""
        r = pair(20000)
        self.assertEqual(lines(r, "2", "4", "5", "20"), [20000 - 31500, -11500, 0, 0])

    def test_single_exempt(self):
        """$9,000 or less, with the standard deduction added back."""
        self.assertEqual(lines(single(9000), "2", "box", "5", "12", "20"), [9000 - 15750, True, 0, 0, 0])
        self.assertEqual(sheet(single(9000), "Low-income test", "Total", "Limit"), [9000, 9000])
        self.assertEqual(lines(single(9001), "box"), [0])

    def test_single_reduction(self):
        """For someone under 65, 15,750 comes off first, so the tax can't be more than what's over 9,000. At 65 the limit is 24,000 and the federal deduction is 15,750 + 2,000 + 6,000."""
        r = older(single(25000))
        # Line 4: 25,000 - 23,750 = 1,250. Tax 47.50 rounds to 48, less 60 of credits, so nothing is left to reduce.
        self.assertEqual(lines(r, "1d", "1f", "4", "5", "8", "12", "box"), [17750, 6000, 1250, 48, 60, 0, 0])
        r = older(single(24000))
        self.assertEqual(lines(r, "box", "20"), [True, 0])

    def test_reduction_binds(self):
        """Somebody could claim them, but nobody did. With only interest, the federal deduction is 1,350. 9,100 less that is 7,750, and 3.8% is 294.50. Less 40 is 255, but only 100 is over 9,000."""
        r = single(0)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        r["interest"] = [{"payer": "Example Bank", "owner": "taxpayer", "amount": 9100}]
        self.assertEqual(lines(r, "1d", "4", "5", "11", "12", "box", "20"), [1350, 7750, 295, 40, 100, True, 100])
        self.assertEqual(sheet(r, "Income Tax Reduction Worksheet", "1a", "1b", "1", "2", "3", "4", "5"), [7750, 1350, 9100, 9000, 100, 255, 100])
        # If another state's return claimed them, the law may not allow that
        r["iowa"]["claimed_as_dependent"] = "other_state_return"
        self.stops(r, "515-281-3114")

    def test_reduction_worksheet(self):
        """The worksheet by itself: 9,030 for the test and tax of 100 after credits leaves 30."""
        from states.ia import reduced
        self.assertEqual([reduced(total, tax, 9000) for total, tax in ((9030, 100), (9100, 100), (9101, 100), (9200, 0))], [30, 100, 100, 0])

    def test_alternate(self):
        """Not single: 4.3% of what's over 13,500, if that's less. A 70-year-old couple with 40,000 of pay gets 32,000 instead."""
        r = older(pair(45000), "taxpayer", "spouse")
        # Federal: 31,500 + 3,200, and 12,000 for seniors. 45,000 - 46,700 is below zero.
        self.assertEqual(lines(r, "4", "5"), [45000 - 46700, 0])
        r = older(pair(60000), "taxpayer", "spouse")
        # 13,300 x 3.8% = 505.40. The other way is 28,000 x 4.3% = 1,204.
        self.assertEqual(lines(r, "4", "5", "box"), [13300, 505, 0])
        r = older(parent(["2010-02-01"], 38000, "hoh"))
        # Federal: 23,625 + 2,000 + 6,000 = 31,625, so 6,375 is taxed. 3.8% is 242.25. The other way is 6,000 x 4.3% = 258.
        self.assertEqual(lines(r, "4", "5", "box"), [6375, 242, 0])
        r = older(parent(["2010-02-01"], 36500, "hoh"))
        # 4,875 x 3.8% = 185.25, and 4,500 x 4.3% = 193.50
        self.assertEqual(lines(r, "4", "5", "box"), [4875, 185, 0])
        r = older(parent(["2010-02-01"], 32500, "hoh"))
        # 875 x 3.8% = 33.25, and 500 x 4.3% = 21.50, which rounds up
        self.assertEqual(lines(r, "4", "5", "box"), [875, 22, True])
        self.assertEqual(sheet(r, "Alternate Tax Worksheet", "1a", "1b", "1c", "1", "2", "3", "4", "5", "6"), [875, 25625, 6000, 32500, 32000, 500, 22, 33, 22])

    def test_exempt_each_status(self):
        """13,500 for a couple, head of household or surviving spouse. 32,000 if either spouse is 65."""
        kid = ["2010-02-01"]
        for make in (pair, lambda w: parent(kid, w), lambda w: parent(kid, w, "qss")):
            self.assertEqual([self.exempt(make(w)) for w in (13500, 13501)], [True, False])
        self.assertEqual([self.exempt(older(pair(w), "spouse")) for w in (32000, 32001)], [True, False])
        self.assertEqual([self.exempt(older(parent(kid, w))) for w in (32000, 32001)], [True, False])
        # A dollar over, 4.3% of $1 is less than 3.8% of 376
        self.assertEqual(lines(older(parent(kid, 32001)), "4", "5", "box"), [376, 0, True])

    def exempt(self, r):
        return "5" not in iowa(r)["V"]["IA 1040"]

    def test_exempt_skips_lines(self):
        """The credits still pay out, and lines 5 to 19 are blank."""
        r = parent(["2015-02-01"], 13000)
        L = iowa(r)["V"]["IA 1040"]
        self.assertTrue(all(k not in L for k in ("5", "7", "8", "11", "12", "18", "19")))
        self.assertEqual(L["3d"], 80 + 40)
        # The federal credit is 34% of 12,730, or 4,328
        self.assertEqual(L["25"], 649)
        self.assertEqual(L["32"], 649)

    def test_new_years_birthday(self):
        """Born January 1, 1961: 65 for the $20 credit, but not yet 65 on December 31, 2025."""
        r = older(single(20000), day="1961-01-01")
        del r["iowa"]["health_premiums"]
        self.assertEqual(lines(r, "3b", "box"), [20, 0])
        self.assertIn("January 1", notes(r))
        r = older(single(20000), day="1960-12-31")
        self.assertEqual(lines(r, "3b", "box"), [20, True])
        r = older(single(20000), day="1961-01-02")
        del r["iowa"]["health_premiums"]
        self.assertEqual(lines(r, "3b", "box"), [0, 0])

    def test_exemption_credits(self):
        """Personal credits: 2 for a couple or head of household, 1 for a surviving spouse. $20 for each 65 or blind box."""
        r = older(pair(90000), "taxpayer")
        r["taxpayer"]["blind"] = r["spouse"]["blind"] = True
        self.assertEqual(lines(r, "3a count", "3b count", "3c count", "3a", "3b", "3c", "3d"), [2, 3, 0, 80, 60, 0, 140])
        self.assertEqual(lines(parent(["2010-02-01", "2012-02-01"], 60000), "3a", "3c", "3d"), [80, 80, 160])
        self.assertEqual(lines(parent(["2010-02-01", "2012-02-01"], 60000, "qss"), "3a", "3c", "3d"), [40, 80, 120])

    def test_dependent(self):
        """Claimed on an Iowa return: no tax with line 4 under 5,000, and no other low-income rule."""
        self.assertEqual(lines(single(20749, "iowa_return"), "4", "box", "20"), [4999, True, 0])
        # 5,000 x 3.8% = 190, less 40
        self.assertEqual(lines(single(20750, "iowa_return"), "4", "5", "12", "box"), [5000, 190, 150, 0])

    def test_dependent_elsewhere(self):
        """The form asks about an Iowa return, and the law about anyone's. It only stops when that changes the tax."""
        self.assertEqual(lines(single(30000, "other_state_return"), "4", "5"), [14250, 542])

    def test_dependent_answers(self):
        self.asks(single(20000, "yes"), "claimed_as_dependent")
        r = single(20000)
        r["iowa"]["claimed_as_dependent"] = "iowa_return"
        self.asks(r, "claimed_as_dependent")
        r = pair(30000)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.asks(r, "claimed_as_dependent")
        r["iowa"]["claimed_as_dependent"] = "iowa_return"
        self.stops(r, "aren't filing as single")
        r["iowa"]["claimed_as_dependent"] = "no"
        self.assertEqual(lines(r, "3a"), [80])

    def test_surtax(self):
        """882 after credits. Postville is 20%, or 176.40. Albia is 1% in Monroe County and 2% in Appanoose."""
        for county, district, tax in (("03", "5310", 176), ("68", "0081", 9), ("04", "0081", 18), ("77", "6957", 0)):
            self.assertEqual(lines(single(40000, county=county, school_district=district), "18", "19", "20"), [882, tax, 882 + tax])

    def test_place(self):
        self.asks(single(40000, county="100"), "county")
        self.asks(single(40000, county=77), "county")
        self.asks(single(40000, school_district="0018"), "6957 West Des Moines")
        self.asks(single(40000, school_district=6957), "school_district")


class Income(Checks):
    def test_social_security_and_pension(self):
        """Nothing is left to tax."""
        r = pension(older(pair()), amount=50000)
        r["ssa_1099"] = [{"owner": "taxpayer", "box5": 30000, "includes_earlier_years": False}]
        F = everything(r)["federal"]["f1040"]
        self.assertEqual(schedule(r, "5B", "7B", "12B", "21"), [F["6b"], 50000, 50000 + F["6b"], -50000 - F["6b"]])
        self.assertGreater(F["6b"], 0)

    def test_each_owner(self):
        """Only the one who gets the money has to be 55. Born December 31, 1970 counts, and January 1, 1971 doesn't."""
        for day, out in (("1970-12-31", 9000), ("1971-01-01", 0)):
            r = pension(pair(50000), amount=9000, iowa_under_55="no")
            r["taxpayer"]["birth_date"] = day
            self.assertEqual(schedule(r, "7B"), [out], day)
        self.assertEqual(schedule(pension(older(pair(50000), "spouse"), amount=9000, iowa_under_55="no"), "7B"), [0])
        self.assertEqual(schedule(pension(older(pair(50000), "spouse"), "spouse", 9000), "7B"), [9000])

    def test_under_55(self):
        for why, seven, four in (("no", 0, 0), ("disabled", 9000, 0), ("survivor", 9000, 0), ("guard_duty", 0, 9000)):
            self.assertEqual(schedule(pension(single(50000), amount=9000, iowa_under_55=why), "7B", "4B"), [seven, four], why)
        self.asks(pension(single(50000), amount=9000), "iowa_under_55")
        self.asks(pension(single(50000), amount=9000, kind=None), "iowa_kind")

    def test_kinds(self):
        """Military and railroad at any age. A plan the tax code doesn't treat as a retirement plan never."""
        self.assertEqual(schedule(pension(single(50000), amount=9000, kind="military"), "4B", "7B"), [9000, 0])
        self.assertEqual(schedule(pension(single(50000), amount=9000, kind="railroad"), "4B", "7B"), [0, 9000])
        self.assertEqual(schedule(pension(older(single(50000)), amount=9000, kind="not_excluded"), "4B", "7B"), [0, 0])

    def test_interest(self):
        """Other states' bonds are added, funds on their own line. Cents are added before rounding."""
        r = single(50000)
        r["interest"] = [{"payer": "US Treasury", "owner": "taxpayer", "amount": 100.3, "us_treasury": 100.3}, {"payer": "Bank", "owner": "taxpayer", "amount": 50}, {"payer": "US savings bonds", "owner": "taxpayer", "amount": 20.3, "us_treasury": 20.3}]
        r["tax_exempt_interest"] = [{"payer": "Ohio bond", "amount": 200.4, "private_activity": 0, "iowa_exempt": 0, "iowa_fund": False}, {"payer": "Iowa bond", "amount": 80.4, "private_activity": 0, "iowa_exempt": 80, "iowa_fund": False},
                                    {"payer": "Bond fund", "amount": 300, "private_activity": 0, "iowa_exempt": 25, "iowa_fund": True}]
        self.assertEqual(schedule(r, "1A", "2A", "12A", "1B", "13", "21"), [201, 275, 476, 121, 476 - 121, 355])
        del r["tax_exempt_interest"][0]["iowa_exempt"]
        self.asks(r, "iowa_exempt")

    def test_dividends(self):
        r = single(50000, us_government_dividends=120)
        r["dividends"] = [{"payer": "Fund", "owner": "taxpayer", "ordinary": 400, "qualified": 0, "capital_gain": 0}]
        self.assertEqual(schedule(r, "1B", "2B", "12B"), [0, 120, 120])
        del r["iowa"]["us_government_dividends"]
        self.asks(r, "us_government_dividends")

    def test_active_duty(self):
        self.assertEqual(schedule(pair(50000, 30000, active_duty_pay={"spouse": 30000}), "6B"), [30000])
        self.asks(pair(50000, 30000, active_duty_pay={"spouse": 30001}), "active_duty_pay")
        r = pair(50000)
        del r["iowa"]["active_duty_pay"]
        self.asks(r, "active_duty_pay")

    def test_college_savings(self):
        """5,800 for each parent and each child: page 71's couple gets 23,200."""
        x = [{"participant": p, "beneficiary": c, "amount": 7000} for p in ("taxpayer", "spouse") for c in ("Charlie", "Ruth")]
        self.assertEqual(schedule(pair(90000, college_savings=x), "14"), [23200])
        x = [{"participant": "taxpayer", "beneficiary": c, "amount": a} for c, a in (("Ruth", 3000), ("ruth ", 3000), ("Charlie", 100.6))]
        self.assertEqual(schedule(pair(90000, college_savings=x), "14"), [5901])
        self.asks(pair(90000, college_savings=[{"participant": "Ana", "beneficiary": "Ana", "amount": 1}]), "participant")

    def test_other_adjustments(self):
        """Teachers: up to 200 after the federal 300, each. ABLE accounts: 5,800 for each person. Student loans an employer paid."""
        r = pair(50000, 40000, able_savings=[{"beneficiary": "Ana", "amount": 9000}, {"beneficiary": "Leo", "amount": 50}], employer_student_loan_payments=1000)
        r["adjustments"] = {"educator_expenses": {"taxpayer": 450, "spouse": 900}}
        self.assertEqual(schedule(r, "19", "20", "21"), [150 + 200 + 5850 + 1000, -7200, -7200])
        self.assertEqual(iowa(r)["codes"], "ee, ii, pp")
        r["adjustments"] = {"educator_expenses": {"taxpayer": 300}}
        self.assertEqual(schedule(r, "19"), [6850])

    def health(self, r, premiums, **more):
        r["iowa"].update(health_premiums=premiums, **more)
        return schedule(r, "15")[0]

    def test_health_premiums(self):
        """Whoever is 65 or older, with income under 100,000 for this test."""
        self.assertEqual(self.health(older(pair(40000)), {"taxpayer": 2220.5}), 2221)
        self.asks(older(pair(40000, health_premiums={"spouse": 900})), "health_premiums")
        r = older(pair(40000))
        del r["iowa"]["health_premiums"]
        self.asks(r, "health_premiums")

    def test_health_limit(self):
        """The federal deductions come back in, and so do pensions. 60,000 of pay and a pension of 39,999 is 99,999."""
        for amount, out in ((39999, 2000), (40000, 0)):
            self.assertEqual(self.health(pension(older(pair(60000)), amount=amount), {"taxpayer": 2000}), out, amount)

    def test_health_itemized(self):
        """Page 72: 10,000 of medical bills, 8,000 of it premiums, and 1,950 not deducted. 7.5% of 26,000 is 1,950."""
        r = older(single(26000))
        r["itemized_deductions"] = {"medical_expenses": 10000, "real_estate_tax": 6000, "charity_cash": 5000}
        self.assertEqual(self.health(r, {"taxpayer": 8000}, premiums_in_medical=8000), 1560)
        self.assertEqual(self.health(r, {"taxpayer": 8000}, premiums_in_medical=7000), 1365 + 1000)
        del r["iowa"]["premiums_in_medical"]
        self.asks(r, "premiums_in_medical")


class Credits(Checks):
    def test_tuition(self):
        """Page 14: 2,400 and 1,700 make 500 + 425. Then 25% of 1,365 is 341.25."""
        kids = ["2010-02-01", "2012-02-01"]
        self.assertEqual(lines(pair(90000, births=kids, tuition_and_textbooks={"dependent 1": 2400, "dependent 2": 1700}), "9"), [925])
        self.assertEqual(lines(pair(90000, births=kids, tuition_and_textbooks={"dependent 1": 1365}), "9"), [341])
        self.asks(pair(90000, births=kids, tuition_and_textbooks={"dependent 3": 1365}), "tuition_and_textbooks")

    def test_volunteer(self):
        self.assertEqual([lines(single(60000, volunteer_months={"taxpayer": m}), "10")[0] for m in range(1, 13)], [21, 42, 63, 83, 104, 125, 146, 167, 188, 208, 229, 250])
        self.assertEqual(lines(pair(60000, volunteer_months={"taxpayer": 12, "spouse": 5}), "10"), [354])
        for bad in (13, -1, 2.5, True):
            self.asks(single(60000, volunteer_months={"taxpayer": bad}), "volunteer_months")

    def care(self, r, paid=6000):
        r["care"] = {"providers": [{"name": "Example Day Care", "address": "5 Sample Road, Ames, IA 50010", "paid": paid, "tax_exempt": False, "household_employee": False, "relative_who_cannot_count": False}],
                     "people": [{"who": "dependent 1", "expenses": paid, "cannot_care_for_self": False}]}
        return r

    def test_care_percent(self):
        """The percentages on page 44, by line 4."""
        from states.ia import care_percent
        for income, percent in ((-5, 75), (9999, 75), (10000, 65), (19999, 65), (20000, 55), (24999, 55), (25000, 50), (34999, 50), (35000, 40), (39999, 40), (40000, 30), (89999, 30), (90000, 0)):
            self.assertEqual(care_percent(income, DATA), percent, income)

    def test_care_or_early(self):
        """Federal: 20% of 3,000 is 600, even when it's more than the federal tax. Line 4 is 100,000 - 31,500, so 30% of it is 180. 25% of 1,000 is 250."""
        r = self.care(pair(60000, 40000, ["2021-06-15"], early_childhood_expenses={"dependent 1": 100}))
        self.assertEqual(lines(r, "24"), [180])
        self.assertEqual(iowa(r)["credit_24"], "care")
        r["iowa"]["early_childhood_expenses"] = {"dependent 1": 1500}
        self.assertEqual(lines(r, "24"), [250])
        self.assertEqual(iowa(r)["credit_24"], "early")

    def test_early_ages(self):
        """Three, four or five at some time in 2025. Someone who turned six on January 1 is too old."""
        for born, ok in (("2019-01-01", False), ("2019-01-02", True), ("2022-12-31", True), ("2023-01-01", False)):
            r = pair(60000, births=[born], early_childhood_expenses={"dependent 1": 400})
            if ok:
                self.assertEqual(lines(r, "24"), [100], born)
            else:
                self.asks(r, "early_childhood_expenses")
                del r["iowa"]["early_childhood_expenses"]
                self.assertEqual(lines(r, "24"), [0], born)

    def test_early_limit(self):
        """Line 4 has to be under 90,000: 121,499 less 31,500 is 89,999."""
        for wages, out in ((121499, 100), (121500, 0)):
            self.assertEqual(lines(pair(wages, births=["2021-06-15"], early_childhood_expenses={"dependent 1": 400}), "24"), [out], wages)

    def test_payments(self):
        r = single(40000, credit_from_last_year=30, extension_payment=20, tax=800.6)
        r["estimated_payments"]["iowa"] = 40
        self.assertEqual(lines(r, "28", "29", "30", "31a", "34"), [801, 90, 891, 9, 0])

    def test_owed(self):
        """The penalty line stays blank, with a note at 200 or more."""
        self.assertEqual(lines(single(40000, tax=682), "34", "37", "35"), [200, 200, 0])
        self.assertIn("IA 2210", notes(single(40000, tax=682)))
        self.assertNotIn("IA 2210", notes(single(40000, tax=683)))

    def test_gifts(self):
        r = single(40000, tax=900, donations={"fish_wildlife": 5, "child_abuse_prevention": 10})
        self.assertEqual(lines(r, "20", "21", "22", "32"), [882, 15, 897, 3])
        self.asks(single(40000, donations={"child_abuse_prevention": 0.5}), "child_abuse_prevention")
        self.asks(single(40000, donations={"parks": 5}), "donations")

    def test_stops(self):
        for key in ("taxed_by_another_state", "other_additions", "other_subtractions", "other_credits"):
            self.stops(single(40000, **{key: True}))
        r = single(40000)
        r["w2s"][0]["state"][0]["state"] = "NE"
        self.stops(r, "NE")

    def test_illinois(self):
        """Iowa taxes an Iowan's Illinois pay, and Illinois doesn't."""
        r = single(40000, tax=100)
        r["w2s"][0]["state"][0]["state"] = "IL"
        self.assertEqual(lines(r, "4", "28"), [24250, 0])
        self.assertIn("IL", notes(r))


PRIVATE = {"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654", "dependent_ssns": ["000-11-2222", "000-11-3333", "000-11-4444", "000-11-5555"], "routing": "111000025", "account": "000123456", "account_type": "savings"}


@unittest.skipIf(setup_state.ready(2025, "IA") if "IA" in setup_state.KEYS else True, "Iowa forms not downloaded")
class Packet(unittest.TestCase):
    def packet(self, r):
        """The pages from the Iowa mailing page on."""
        x = everything(r)
        pdf = packet.build(r, x, prepare.clean_private(PRIVATE, x["federal"]["deps"]), lambda key: setup_state.folder(2025, key), date(2026, 3, 1))
        pages = PdfReader(BytesIO(pdf)).pages
        return pages[next(i for i, p in enumerate(pages) if "How to file your Iowa return" in p.extract_text()):]

    def pages(self, r):
        return [" ".join(p.extract_text().split()) for p in self.packet(r)]

    def test_refund(self):
        t = self.pages(family())
        for words in ("PO Box 9187", "actual size", "black ink", "4086 is Marion", "57 is Linn", "staple"):
            self.assertIn(words, t[0])
        self.assertIn("100 Example Street 4B", t[1])
        self.assertIn("111000025", re.sub(" ", "", t[3]))

    def test_payment(self):
        """No bank account on a return that owes."""
        t = self.pages(single(40000))
        self.assertIn("IA 1040V", t[0])
        self.assertNotIn("111000025", re.sub(" ", "", t[3]))

    def test_right_boxes(self):
        """The five status boxes are 66 points from the left, at 344, 326, 308, 290 and 272 from the bottom. Yes is at 445 and No at 508."""
        kid = ["2015-02-01"]
        for r, want in ((single(40000), [(66, 344), (508, 344)]), (single(40000, "iowa_return"), [(66, 344), (445, 344)]), (pair(40000), [(66, 326)]), (parent(kid, 40000), [(66, 290)]), (parent(kid, 40000, "qss"), [(66, 272)])):
            at, page = [], self.packet(r)[1]
            page.extract_text(visitor_text=lambda text, cm, tm, *_: at.append((tm[4], tm[5])) if text.strip() == "X" else None)
            self.assertEqual(len(at), len(want))
            for (x, y), (left, bottom) in zip(sorted(at), want):
                self.assertTrue(left < x < left + 15 and bottom < y < bottom + 15, (r["filing_status"], at))

    def test_child_who_is_not_a_dependent(self):
        """A head of household's child can be someone else's dependent. Iowa wants the name in Step 2."""
        r = parent([], 40000)
        r["qualifying_person_name"] = "Rosa Maria Example"
        r["eitc"]["other_children"] = [{"first": "Rosa", "last": "Example", "relationship": "Daughter", "birth_date": "2015-02-01", "in_us": True, "lived_with_you_over_half_year": True, "full_time_student": False, "disabled": False, "months_lived_with_you": 12}]
        self.assertIn("Example Rosa Maria", self.pages(r)[1])

    def test_explanation(self):
        """Line 19 needs a page that says what's in it."""
        t = self.pages(pair(50000, able_savings=[{"beneficiary": "Ana", "amount": 9000}]))
        self.assertTrue(any("line 19" in p and "ABLE" in p and "5,800" in p for p in t[2:]))


if __name__ == "__main__":
    unittest.main()
