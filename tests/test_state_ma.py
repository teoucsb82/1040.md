"""Massachusetts. The expected numbers were worked out by hand from the 2025 Form 1 booklet, the Schedule HC instructions and the forms, and the tax table rows are copied from the booklet."""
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
import setup_state  # noqa: E402

DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/massachusetts.json").read_text())
FULL_YEAR = {"months": 12, "plans": ["private"], "names": ["Example Health Plan"]}


def family(**massachusetts):
    r = json.loads((ROOT / "examples/states/ma.json").read_text())
    r["massachusetts"].update(massachusetts)
    return r


def w2(owner, employer, wages, tax=0, state="MA", **more):
    base = min(wages, 176100)
    return {"owner": owner, "employer": employer, "box1": wages, "box2": 0, "box3": base, "box4": round(base * .062, 2), "box5": wages,
            "box6": round(wages * .0145 + max(0, wages - 200000) * .009, 2), "state": [{"state": state, "wages": wages, "tax": tax}], **more}


PLAIN = {"rent_paid": 0, "commuting": {}, "college_savings": 0, "use_tax": 0}


def single(wages=0, **massachusetts):
    r = json.loads((ROOT / "examples/single.json").read_text())
    f = family(**PLAIN)
    r.update(address=f["address"], states=f["states"], w2s=[w2("taxpayer", "Example Books", wages)] * bool(wages), estimated_payments={"federal": 0, "massachusetts": 0}, qbi_loss_carryforward=0)
    del f["massachusetts"]["health_insurance"]["spouse"]
    r["massachusetts"] = {**f["massachusetts"], **massachusetts}
    return r


def pair(a=0, b=0, children=0, **massachusetts):
    """A couple with wages of a and b, and children of 10."""
    r = family(**PLAIN)
    r["massachusetts"].update(massachusetts)
    kid = r["dependents"][0]
    r.update(dependents=[dict(kid, first=n) for n in ("Ana", "Leo", "Rosa", "Max")[:children]], interest=[], qbi_loss_carryforward=0, w2s=[w2("taxpayer", "A", a)] * bool(a) + [w2("spouse", "B", b)] * bool(b))
    return r


def everything(r):
    x = engine.compute(copy.deepcopy(r))
    if x["state_stops"]:
        raise AssertionError(x["state_stops"])
    return x


def massachusetts(r):
    return everything(r)["states"]["MA"]


def lines(r, *keys, form="L"):
    L = massachusetts(r)[form]
    return [L.get(k, 0) for k in keys]


def born(r, day, who="taxpayer"):
    r[who]["birth_date"] = day
    return r


def pension(box1, kind="other", owner="taxpayer", **more):
    return {"massachusetts_already_taxed": 0, "owner": owner, "payer": "Example Pension Fund", "kind": "pension", "code": "7", "box1": box1, "box2a": box1, "massachusetts_kind": kind, **more}


def renter(**more):
    return {"home": "rent", "moved": False, "subsidized_or_tax_exempt_landlord": False, "landlord": "Example Homes, Boston", "other_income": 0, **more}


def ira(box1, owner="taxpayer", **more):
    return {"owner": owner, "payer": "Example IRA", "kind": "ira", "code": "7", "box1": box1, "box2a": box1, "nondeductible_contributions": False, "converted_to_roth": False, **more}


def business(receipts, owner="taxpayer", **more):
    return {"owner": owner, "what": "Repairs", "code": "811490", "started_this_year": False, "cash_method": True, "materially_participates": True, "all_at_risk": True,
            "employees_or_equipment": False, "paid_contractors_600": False, "gross_receipts": receipts, **more}


def sale(proceeds, cost, term="long"):
    return {"broker": "Example Brokerage", "term": term, "proceeds": proceeds, "cost": cost, "on_1099b": True, "basis_reported_to_irs": True}


def fund(ordinary, gains=0):
    return {"payer": "Example Fund", "owner": "taxpayer", "ordinary": ordinary, "qualified": 0, "capital_gain_distributions": gains}


class Massachusetts(unittest.TestCase):
    def stops(self, r, words):
        self.assertIn(words, engine.compute(r)["state_stops"].get("MA", "it didn't stop"))

    def missing(self, r, words):
        with self.assertRaises(engine.InputError) as e:
            engine.compute(r)
        self.assertIn(words, str(e.exception))


class Worksheets(unittest.TestCase):
    def test_tax_table(self):
        """Both ends of printed rows. A row is more than its first number and not more than its second."""
        from states.ma import tax
        for low, high, expected in ((9, 50, 1), (50, 100, 4), (100, 150, 6), (4000, 4050, 201), (8050, 8100, 404), (12350, 12400, 619), (16400, 16450, 821), (20400, 20450, 1021), (23900, 23950, 1196), (23950, 24000, 1199)):
            self.assertEqual((tax(low + 1, DATA), tax(high, DATA)), (expected, expected), low)

    def test_tax_outside_the_table(self):
        """Under $10 there's no tax. Over $24,000 it's 5%: 24,001 is 1,200.05, 24,010 is 1,200.50 and 100,000 is 5,000."""
        from states.ma import tax
        for income, expected in ((0, 0), (9, 0), (10, 1), (24001, 1200), (24010, 1201), (100000, 5000)):
            self.assertEqual(tax(income, DATA), expected, income)

    def gains(self, interest, up, down, before, long):
        from states.ma import gains
        B, S = gains(interest, up, down, before, long, DATA)
        return [B.get(k, 0) for k in ("15", "19c", "20", "21", "22", "23", "24", "25", "28", "31", "32", "33", "35", "40")], [S.get(k, 0) for k in ("13", "14", "15", "16", "17", "19", "23")]

    def test_short_loss_against_interest(self):
        """1,000 of gains less 1,500 of losses is a loss of 500. It all comes off the interest."""
        self.assertEqual(self.gains(3000, 1000, 1500, 0, 5000), ([1000, -500, 500, 0, 0, 0, 0, 0, 0, 2500, 0, 2500, 2500, 0], [5000, 0, 0, 0, 5000, 5000, 0]))

    def test_short_loss_against_long_gain(self):
        """5,000: 2,000 against interest, 1,000 against the long-term gain and 2,000 for next year. The loss is this year's 1,000 and last year's 4,000."""
        self.assertEqual(self.gains(3000, 0, 1000, 4000, 1000), ([0, -5000, 2000, -3000, 1000, -2000, 0, 0, 0, 1000, 0, 1000, 1000, -2000], [1000, 1000, 0, 0, 0, 0, 0]))

    def test_long_loss_against_short_gain_and_interest(self):
        """6,500: 4,000 against the short-term gain, 2,000 against interest and 500 for next year."""
        self.assertEqual(self.gains(3000, 4000, 0, 0, -6500), ([4000, 4000, 0, 0, 0, 0, 4000, 4000, 0, 3000, 2000, 1000, 1000, 0], [-6500, 4000, -2500, 2000, -500, 0, -500]))

    def test_the_2000_limit_is_for_both_kinds_of_loss(self):
        """Interest of 1,500 is the limit. The short-term loss takes 500 of it and the long-term loss the other 1,000."""
        self.assertEqual(self.gains(1500, 0, 500, 0, -3000), ([0, -500, 500, 0, 0, 0, 0, 0, 0, 1000, 1000, 0, 0, 0], [-3000, 0, -3000, 1000, -2000, 0, -2000]))
        self.assertEqual(self.gains(9000, 0, 500, 0, -3000)[1], [-3000, 0, -3000, 1500, -1500, 0, -1500])

    def test_two_losses(self):
        """The short-term loss uses all of the 2,000."""
        self.assertEqual(self.gains(5000, 0, 3000, 0, -1000), ([0, -3000, 2000, -1000, 0, -1000, 0, 0, 0, 3000, 0, 3000, 3000, -1000], [-1000, 0, 0, 0, -1000, 0, -1000]))

    def test_short_gain_alone(self):
        self.assertEqual(self.gains(0, 700, 0, 0, 0), ([700, 700, 0, 0, 0, 0, 700, 0, 700, 0, 0, 0, 700, 0], [0, 0, 0, 0, 0, 0, 0]))

    def test_months_of_the_mandate(self):
        """The booklet's own example: a birthday on June 15 means the mandate starts September 1."""
        from states.ma import first_month
        self.assertEqual([first_month(date(*d), 2025) for d in ((1990, 5, 5), (2007, 6, 15), (2007, 1, 1), (2007, 9, 30), (2007, 10, 1), (2010, 1, 1), (2006, 12, 31))], [1, 9, 4, 12, 13, 13, 1])


class Return(Massachusetts):
    def test_single(self):
        """$58,000 pays 4,437 to Social Security and Medicare, so 2,000. Less 4,400 is 51,600, and 5% is 2,580."""
        self.assertEqual(lines(single(58000), "3", "10", "11a", "16", "17", "18", "19", "21", "22", "28", "37", "55"), [58000, 58000, 2000, 2000, 56000, 4400, 51600, 51600, 2580, 2580, 2580, 2580])

    def test_family(self):
        """The example. Half of the rent is over the limit of 4,000. Commuting is 1,020 - 150 = 870, so 750. The use tax for income of 65,562 is 44. Only Ana is under 13."""
        x = massachusetts(family())
        self.assertEqual([x["L"].get(k) for k in ("3", "5", "10", "11a", "11b", "14a", "14", "15", "16", "17", "18", "19", "21", "22", "28", "34", "37", "38a", "38", "46a", "46", "48", "51", "52", "54")],
                         [65500, 62, 65562, 2000, 2000, 21600, 4000, 1950, 9950, 55612, 10800, 44812, 44812, 2241, 2241, 44, 2285, 2680, 2680, 1, 440, 440, 3120, 835, 835])
        self.assertEqual([x["Y"][k] for k in ("15", "18a", "19")], [750, 1200, 1950])
        self.assertEqual([x["B"].get(k, 0) for k in ("1", "4", "5", "6a", "7", "9", "38")], [102, 102, 62, 40, 0, 0, 0])
        self.assertEqual((x["refund"], x["owed"]), (835, 0))

    def test_filing_status(self):
        """A surviving spouse is single in Massachusetts: 60,000 - 2,000 - 5,400 = 52,600."""
        r = single(60000)
        r.update(filing_status="hoh", dependents=[dict(family()["dependents"][0])])
        self.assertEqual(lines(r, "2a", "2b", "18", "19", "28"), [6800, 1000, 7800, 50200, 2510])
        r.update(filing_status="qss", spouse_death_year=2024)
        self.assertEqual(lines(r, "2a", "18", "28"), [4400, 5400, 2630])

    def test_age_and_blindness(self):
        r = born(born(pair(200000, 1000), "1960-12-31"), "1961-01-02", "spouse")
        self.assertEqual(lines(r, "2c", "2d", "18"), [700, 0, 9500])
        r["spouse"]["blind"] = True
        self.assertEqual(lines(r, "2d", "18"), [2200, 11700])

    def test_born_on_january_1(self):
        """The booklet says 65 before January 1, 2026. Someone born January 1, 1961 turns 65 on that day."""
        x = everything(born(single(60000), "1961-01-01"))
        self.assertEqual(x["states"]["MA"]["L"].get("2c", 0), 0)
        self.assertIn("January 1, 1961", " ".join(x["notes"]))

    def test_social_security_and_retirement(self):
        """10,000 of wages pays 765. A state pension contribution of 900 makes 1,665. The spouse's 20,000 pays 1,530, and 900 more goes over 2,000."""
        self.assertEqual(lines(pair(10000, 20000, retirement_contributions={"taxpayer": 900, "spouse": 900}), "11a", "11b"), [1665, 2000])

    def test_wages_come_from_box_16(self):
        """A public employee's pension contribution is taxed by the state and not by the IRS."""
        r = single(50000)
        r["w2s"][0]["state"][0]["wages"] = 54000
        self.assertEqual(lines(r, "3"), [54000])
        r["w2s"][0]["state"][0]["wages"] = 49000
        self.stops(r, "box 16")
        r["w2s"][0]["state"] = []
        self.assertEqual(lines(r, "3"), [50000])

    def test_rent_and_deductions(self):
        """1,500 of 3,000 of rent. Tuition over a quarter of income: 15,000 - 10,000. Commuting is by person."""
        r = pair(20000, 20000, rent_paid=3000, college_tuition=15000, commuting={"taxpayer": 400, "spouse": 5000}, college_savings=5000, adoption_fees=2500)
        x = massachusetts(r)
        self.assertEqual([x["Y"].get(k) for k in ("11", "15", "18a", "19")], [5000, 1000, 2000, 8000])
        self.assertEqual([x["L"][k] for k in ("14a", "14", "15", "2f", "18")], [3000, 1500, 8000, 2500, 11300])

    def test_tuition_under_a_quarter_of_income(self):
        self.assertNotIn("11", massachusetts(single(40000, college_tuition=10000))["Y"])

    def test_charity_without_itemizing(self):
        r = single(60000, charity_household_goods=100)
        r["itemized_deductions"] = {"charity_cash": 900, "charity_noncash": 300}
        self.assertEqual(lines(r, "9c", form="Y"), [1100])
        del r["massachusetts"]["charity_household_goods"]
        self.missing(r, "charity_household_goods")
        r["massachusetts"]["charity_household_goods"] = 301
        self.missing(r, "charity_household_goods")

    def test_student_loans(self):
        """Paid 4,000, all for an undergraduate loan: 2,500 on line 10 and the other 1,500 on line 12. With 1,000 of it undergraduate, line 10 already covers part of it: 3,000 of other interest fills line 10, so line 12 is 1,000."""
        r = single(60000, undergraduate_loan_interest=4000)
        r["adjustments"] = {"student_loan_interest": 4000}
        self.assertEqual(lines(r, "10", "12", form="Y"), [2500, 1500])
        r["massachusetts"]["undergraduate_loan_interest"] = 1000
        self.assertEqual(lines(r, "10", "12", form="Y"), [2500, 1000])
        r["massachusetts"]["undergraduate_loan_interest"] = 4001
        self.missing(r, "undergraduate_loan_interest")

    def test_medical_only_when_itemizing(self):
        """Medical costs of 24,500 less 7.5% of 60,000 is 20,000, more than the standard deduction."""
        r = single(60000)
        r["itemized_deductions"] = {"medical_expenses": 24500}
        self.assertEqual(lines(r, "2e", "18"), [20000, 24400])
        r["itemized_deductions"] = {"medical_expenses": 6500}
        self.assertEqual(lines(r, "2e"), [0])

    def test_payments(self):
        r = pair(50000, 30000, credit_from_last_year=75, extension_payment=40)
        r["w2s"][0]["state"][0]["tax"], r["w2s"][1]["state"][0]["tax"] = 1500.5, 800.4
        r["estimated_payments"]["massachusetts"] = 200
        r["retirement_income"] = [pension(2000, owner="spouse", massachusetts_withheld=90)]
        x = massachusetts(r)
        self.assertEqual([x["L"][k] for k in ("38a", "38b", "38", "39", "40", "41", "51")], [2301, 90, 2391, 75, 200, 40, 2706])
        self.assertEqual(x["withholders"], [("Example Pension Fund", 90)])

    def test_use_tax(self):
        """The table goes by Massachusetts income. Above 100,000 it's 0.0625%: 200,000 is 125. A big purchase adds 6.25% of its price."""
        for wages, big, expected in ((25000, 0, 0), (25001, 0, 20), (40000, 0, 20), (60000, 0, 31), (60001, 0, 44), (100000, 0, 56), (200000, 0, 125), (30000, 2000, 145)):
            self.assertEqual(lines(single(wages, use_tax="table", big_purchases=big), "34"), [expected], wages)
        self.assertEqual(lines(single(30000, use_tax=12.5), "34"), [13])


class Income(Massachusetts):
    def test_pensions(self):
        """A government pension is exempt. From another state, the part they'd exempt comes off on Schedule Y."""
        r = single(0)
        r["retirement_income"] = [pension(20000, "exempt"), pension(15000, "other_state", massachusetts_deduction=12000), pension(8000)]
        x = massachusetts(r)
        self.assertEqual((x["L"]["4"], x["Y"]["13"], x["L"]["17"]), (23000, 12000, 11000))
        del r["retirement_income"][1]["massachusetts_deduction"]
        self.missing(r, "massachusetts_deduction")
        r["retirement_income"][1]["massachusetts_deduction"] = 15001
        self.missing(r, "massachusetts_deduction")
        del r["retirement_income"][0]["massachusetts_kind"]
        self.missing(r, "massachusetts_kind")

    def test_ira(self):
        """20,000 came out, 3,000 of it was already taxed, and 2,000 went to a charity: 20,000 - 3,000 - 2,000."""
        r = born(single(0, ira_already_taxed={"taxpayer": 3000}, circuit_breaker={}), "1950-05-05")
        r["retirement_income"] = [ira(20000, charity_direct=2000)]
        self.assertEqual(lines(r, "2", "7", form="X"), [15000, 15000])
        self.assertEqual(lines(r, "4", "9", "10"), [0, 15000, 15000])
        r["massachusetts"]["ira_already_taxed"] = {"taxpayer": 50000}
        self.assertEqual(lines(r, "9"), [0])
        del r["massachusetts"]["ira_already_taxed"]
        self.missing(r, "ira_already_taxed")

    def test_paid_family_leave_goes_on_schedule_x(self):
        """Form 1 instructions, page 21: Schedule X line 5, not Form 1 line 8a."""
        r = single(40000)
        r["unemployment"] = [{"owner": "taxpayer", "amount": 6000}]
        with self.assertRaisesRegex(engine.InputError, "paid_family_leave"):
            engine.compute(r)
        r["unemployment"] = [{"owner": "taxpayer", "amount": 6000, "paid_family_leave": True}, {"owner": "taxpayer", "amount": 1000, "paid_family_leave": False}]
        self.assertEqual(lines(r, "8a", "9", "10"), [1000, 6000, 47000])
        self.assertEqual(lines(r, "5", "7", form="X"), [6000, 6000])

    def test_contributions_already_taxed_come_back_first(self):
        """Page 10: take them off what was paid until they're used up. It never adds to the federal taxable amount."""
        r = single(0)
        r["retirement_income"] = [pension(30000, massachusetts_already_taxed=12000)]
        self.assertEqual(lines(r, "4"), [18000])
        r["retirement_income"] = [pension(30000, massachusetts_already_taxed=40000)]
        self.assertEqual(lines(r, "4"), [0])
        r["retirement_income"] = [pension(30000, massachusetts_already_taxed=1000, box2a=28000)]
        self.assertEqual(lines(r, "4"), [28000])
        del r["retirement_income"][0]["massachusetts_already_taxed"]
        with self.assertRaisesRegex(engine.InputError, "massachusetts_already_taxed"):
            engine.compute(r)

    def test_railroad_retirement_is_exempt(self):
        """45 USC 231m."""
        r = single(0)
        r["retirement_income"] = [pension(30000, payer="U.S. Railroad Retirement Board")]
        with self.assertRaisesRegex(engine.InputError, "ailroad"):
            engine.compute(r)
        r["retirement_income"][0]["massachusetts_kind"] = "exempt"
        self.assertEqual(lines(r, "4"), [0])

    def test_cents_in_another_states_pension(self):
        for cents in (.40, .60):
            r = single(0)
            r["retirement_income"] = [pension(30000 + cents, "other_state", massachusetts_deduction=30000 + cents)] * 2
            whole = 2 * round(30000 + cents)
            self.assertEqual((lines(r, "4"), lines(r, "13", form="Y")), ([whole], [min(whole, round(60000 + 2 * cents))]))
        r["retirement_income"] = [pension(30000, "other_state", massachusetts_deduction=30001)]
        with self.assertRaisesRegex(engine.InputError, "whole amount"):
            engine.compute(r)

    def test_circuit_breaker_asks_who_was_claimed(self):
        """Page 32: "must not be the dependent of another taxpayer". Being able to be claimed isn't the same."""
        r = born(single(0, rent_paid=18000, circuit_breaker=renter()), "1950-05-05")
        r["retirement_income"], r["ssa_1099"] = [pension(2000)], [{"owner": "taxpayer", "box5": 24000, "includes_earlier_years": False}]
        self.assertEqual(lines(r, "44"), [1970])
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        with self.assertRaisesRegex(engine.InputError, "claimed_as_dependent"):
            engine.compute(r)
        r["massachusetts"]["circuit_breaker"]["claimed_as_dependent"] = False
        self.assertEqual(lines(r, "44"), [1970])
        r["massachusetts"]["circuit_breaker"]["claimed_as_dependent"] = True
        self.assertEqual(lines(r, "44"), [0])

    def test_every_business_has_its_own_sheet(self):
        r = single(60000)
        r["businesses"] = [business(9000), business(5000), dict(business(3000), what="Tutoring")]
        self.assertEqual([k for k in massachusetts(r)["sheets"] if k.startswith("Schedule C,")], ["Schedule C, Repairs", "Schedule C, Repairs (2)", "Schedule C, Tutoring"])

    def test_unemployment_and_state_refund(self):
        r = single(40000)
        r["unemployment"] = [{"owner": "taxpayer", "amount": 3000, "paid_family_leave": False}]
        r["state_refund"] = {"amount": 700, "itemized_last_year": True, "deducted_income_tax_last_year": True, "unusual": False, "line_5a": 3000, "line_5d": 5000, "line_5e": 5000, "line_17": 30000,
                             "filing_status_last_year": "single", "age_or_blind_boxes_last_year": 0}
        self.assertEqual(lines(r, "8a", "10"), [3000, 43000])

    def test_social_security_is_not_taxed(self):
        r = born(single(0), "1955-01-01")
        r["retirement_income"], r["ssa_1099"] = [pension(50000)], [{"owner": "taxpayer", "box5": 20000, "includes_earlier_years": False}]
        r["massachusetts"]["circuit_breaker"] = {}
        self.assertEqual(lines(r, "10"), [50000])

    def test_interest_and_dividends(self):
        """Bank interest here goes on Form 1. Interest from elsewhere and dividends are 800 + 1,000, less 300 the fund got from US bonds."""
        r = single(50000, us_government_dividends=300)
        r["interest"] = [{"payer": "Boston Bank", "amount": 500, "massachusetts_bank": True}, {"payer": "Online Bank", "amount": 800, "massachusetts_bank": False}, {"payer": "Treasury", "amount": 200, "us_treasury": 200}]
        r["dividends"] = [fund(1000)]
        x = massachusetts(r)
        self.assertEqual([x["B"].get(k, 0) for k in ("1", "2", "4", "5", "6a", "7", "9", "35", "38", "39")], [1500, 1000, 2500, 500, 500, 1500, 1500, 1500, 1500, 0])
        self.assertEqual([x["L"][k] for k in ("5", "10", "17", "19", "20", "21")], [500, 50500, 48500, 44100, 1500, 45600])
        del r["interest"][1]["massachusetts_bank"]
        self.missing(r, "massachusetts_bank")

    def test_municipal_bonds(self):
        """Interest of 1,000 on bonds, 400 of them from Massachusetts."""
        r = single(50000)
        r["tax_exempt_interest"] = [{"payer": "Example Muni Fund", "amount": 1000, "private_activity": 0, "massachusetts_exempt": 400}]
        self.assertEqual(lines(r, "1", "6a", "9", form="B"), [1000, 400, 600])

    def test_short_term_gains(self):
        """2,000 at 8.5% is 170. The rest is 50,000 - 2,000 - 4,400 + 1,000 of dividends = 44,600, taxed 2,230."""
        r = single(50000, us_government_dividends=0)
        r["dividends"], r["sales"] = [fund(1000)], [sale(5000, 3000, "short")]
        x = massachusetts(r)
        self.assertEqual([x["B"].get(k, 0) for k in ("9", "10", "28", "35", "37", "38", "39")], [1000, 2000, 2000, 3000, 3000, 1000, 2000])
        self.assertEqual([x["L"][k] for k in ("20", "23a_income", "23a", "23", "28")], [1000, 2000, 170, 170, 2400])

    def test_long_term_gains(self):
        """A gain of 4,000, 500 from a fund and an old Massachusetts loss of 1,500 make 3,000, taxed 150."""
        r = single(50000, us_government_dividends=0, loss_carryover={"short": 0, "long": 1500})
        r["dividends"], r["sales"] = [fund(500, 500)], [sale(9000, 5000)]
        x = massachusetts(r)
        self.assertEqual([x["D"].get(k, 0) for k in ("1", "6", "8", "9", "11", "13", "17", "19", "21", "22", "23")], [4000, 500, -1500, 3000, 3000, 3000, 3000, 3000, 3000, 150, 0])
        self.assertEqual([x["L"][k] for k in ("24", "28")], [150, 2180 + 25 + 150])

    def test_excess_exemptions(self):
        """No wages: the whole 4,400 comes off dividends of 10,000. Income of 10,000 is 2,000 over the no tax limit, so the limited income credit leaves 200 of the 279."""
        r = single(0, us_government_dividends=0)
        r["dividends"] = [fund(10000)]
        x = massachusetts(r)
        self.assertEqual([x["B"].get(k, 0) for k in ("35", "36", "37", "38", "39")], [10000, 4400, 5600, 5600, 0])
        self.assertEqual([x["L"].get(k, 0) for k in ("19", "20", "21", "22", "28", "29", "32")], [0, 5600, 5600, 279, 279, 79, 200])
        self.assertTrue(x["excess"])

    def test_excess_exemptions_reach_long_term_gains(self):
        """1,000 comes off the dividends and the other 3,400 off the gain of 20,000: 16,600 at 5% is 830."""
        r = single(0, us_government_dividends=0)
        r["dividends"], r["sales"] = [fund(1000)], [sale(50000, 30000)]
        x = massachusetts(r)
        self.assertEqual((x["B"]["36"], x["D"]["20"], x["D"]["21"], x["D"]["22"], x["L"]["28"]), (1000, 3400, 16600, 830, 830))

    def test_business(self):
        """10,000 less 1,000 of supplies. Its self-employment tax is 9,000 x .9235 x .153 = 1,271.66."""
        r = single(0)
        r["businesses"] = [business(10000, expenses={"supplies": 1000})]
        x = massachusetts(r)
        self.assertEqual([x["L"][k] for k in ("6a", "10", "11a")], [9000, 9000, 1272])
        self.assertEqual([x["C"][0][k] for k in ("1", "20", "27", "28", "31", "37")], [10000, 1000, 1000, 9000, 9000, 9000])

    def test_business_loss(self):
        r = single(30000)
        r["businesses"] = [business(1000, expenses={"supplies": 6000})]
        x = massachusetts(r)
        self.assertEqual([x["L"][k] for k in ("6a", "10", "17")], [-5000, 25000, 23000])
        self.assertEqual([x["C"][0].get(k, 0) for k in ("28", "31", "32", "34", "35", "37")], [-5000, -5000, -5000, 0, -5000, -5000])

    def test_digital_income_and_hsa(self):
        r = single(50000)
        r["digital_income"], r["digital_assets"] = [{"source": "Staking", "amount": 250, "owner": "taxpayer"}], True
        self.assertEqual(lines(r, "4", "7", form="X"), [250, 250])


class LowIncome(Massachusetts):
    def test_no_tax_status(self):
        """Single up to 8,000. At 8,001 the limited income credit takes all but 10% of $1."""
        x = massachusetts(single(8000))
        self.assertEqual((x["agi"], x["nts"], x["L"]["28"], x["L"]["32"]), (8000, True, 0, 0))
        self.assertEqual(lines(single(8001), "22", "28", "29", "32"), [149, 149, 149, 0])

    def test_limited_income_credit(self):
        """9,400 less 719 and 4,400 is 4,281, taxed 214. The most they pay is 10% of 1,400."""
        self.assertEqual(lines(single(9400), "19", "28", "29", "32"), [4281, 214, 74, 140])

    def test_limited_income_ends(self):
        """14,000: 600 is more than the tax of 14,000 - 1,071 - 4,400 = 8,529, which is 426."""
        self.assertEqual(lines(single(14000), "28", "29", "32"), [426, 0, 426])

    def test_family_limits(self):
        """Two children: no tax up to 18,400. The credit is 40% of 7,152 and 440 for each child."""
        x = massachusetts(pair(18400, 0, 2))
        self.assertEqual((x["nts"], [x["L"][k] for k in ("28", "43a", "43b", "43", "46", "48", "54")]), (True, [0, 2, 7152, 2861, 880, 3741, 3741]))
        self.assertFalse(massachusetts(pair(18401, 0, 2))["nts"])

    def test_deductions_that_count(self):
        """Student loan interest lowers income for this. Social Security tax and rent don't."""
        r = single(9000, rent_paid=6000)
        r["adjustments"] = {"student_loan_interest": 1000}
        x = massachusetts(r)
        self.assertEqual((x["agi"], x["nts"]), (8000, True))


class Credits(Massachusetts):
    def test_family_credit(self):
        """Children under 13, anyone who can't care for themselves, and a disabled or older dependent."""
        r = pair(60000, 60000, 3)
        r["dependents"][1]["birth_date"], r["dependents"][2]["birth_date"] = "2012-12-31", "2013-01-01"
        self.assertEqual(lines(r, "46a", "46"), [2, 880])
        r["massachusetts"]["cannot_care_for_self"] = ["spouse", "Leo"]
        self.assertEqual(lines(r, "46a", "46"), [4, 1760])
        r["massachusetts"]["cannot_care_for_self"] = ["Nobody"]
        self.missing(r, "cannot_care_for_self")
        r["massachusetts"]["cannot_care_for_self"] = []
        r["dependents"][1]["disabled"] = True
        self.assertEqual(lines(r, "46a"), [3])

    def test_family_leave(self):
        """Two jobs of 100,000 with 460 each. The most for a person is 176,100 x 0.46% = 810.06, so 109.94 comes back."""
        r = pair(0, 0)
        r["w2s"] = [w2("taxpayer", "A", 100000), w2("taxpayer", "B", 100000), w2("spouse", "C", 50000)]
        self.missing(r, "family_leave_withheld")
        r["massachusetts"]["family_leave_withheld"] = {"taxpayer": 920}
        self.assertEqual(lines(r, "49"), [110])
        r["massachusetts"]["family_leave_withheld"] = {"taxpayer": 800}
        self.assertEqual(lines(r, "49"), [0])

    def renter(self, **more):
        r = born(single(0, rent_paid=18000), "1950-05-05")
        r["retirement_income"], r["ssa_1099"] = [pension(10000)], [{"owner": "taxpayer", "box5": 24000, "includes_earlier_years": False}]
        r["massachusetts"]["circuit_breaker"] = {"home": "rent", "moved": False, "subsidized_or_tax_exempt_landlord": False, "landlord": "Example Homes, 1 Sample Road, Boston", "other_income": 0, **more}
        return r

    def owner(self, **more):
        r = self.renter()
        r["massachusetts"].update(rent_paid=0, circuit_breaker={"home": "own", "moved": False, "assessed_value": 700000, "property_tax": 6000, "abatements_interest_betterments": 300, "water_and_sewer": 800,
                                                                "multi_unit": False, "over_one_acre": False, "other_income": 0, **more})
        return r

    def test_circuit_breaker_renter(self):
        """10,000 + 24,000 - 700 is 33,300. A quarter of 18,000 less a tenth of that is 1,170."""
        x = massachusetts(self.renter())
        self.assertEqual([x["CB"][k] for k in ("3", "4", "7", "8", "9", "18a", "18", "19", "20", "21")], [10000, 24000, 34000, 700, 33300, 18000, 4500, 3330, 1170, 1170])
        self.assertEqual(x["L"]["44"], 1170)

    def test_circuit_breaker_owner(self):
        """6,000 - 300 + 400 is 6,100. Less 3,330 is 2,770. With 8,000 of tax it stops at 2,820."""
        self.assertEqual(lines(self.owner(), "10", "11", "12", "13", "14", "15", "16", "17", form="CB"), [6000, 300, 5700, 400, 6100, 3330, 2770, 2770])
        self.assertEqual(lines(self.owner(property_tax=8000), "44"), [2820])
        self.assertEqual(lines(self.owner(assessed_value=1298000), "44"), [2770])
        self.assertEqual(lines(self.owner(assessed_value=1298001), "44"), [0])

    def test_circuit_breaker_income(self):
        """Income that isn't taxed counts too: a government pension, bond interest, gifts, and what sold stock had cost.
        10,000 + 5,000 + 24,000, gains of 500 only, and 1,000 + 800 of cost. The loss sale brought in 800, so that's all it returned."""
        r = self.renter(other_income=2000)
        r["retirement_income"].append(pension(5000, "exempt"))
        r["sales"] = [sale(1500, 1000), sale(800, 900)]
        x = massachusetts(r)
        self.assertEqual([x["CB"].get(k) for k in ("3", "4", "5", "6", "7", "9")], [10500, 24000, 5000, 3800, 43300, 42600])

    def test_circuit_breaker_limits(self):
        r = self.renter(other_income=41700)
        self.assertEqual(massachusetts(r)["CB"], {})        # 75,000 counts, but a tenth of it is more than the rent allows
        r = self.owner(property_tax=12000, other_income=41700)
        self.assertEqual(lines(r, "44"), [2820])
        r["massachusetts"]["circuit_breaker"]["other_income"] = 41701
        self.assertEqual(lines(r, "44"), [0])

    def test_circuit_breaker_is_asked_about(self):
        r = self.renter()
        del r["massachusetts"]["circuit_breaker"]
        self.missing(r, "circuit_breaker")
        r["massachusetts"]["circuit_breaker"] = {}
        self.assertEqual(lines(r, "44"), [0])
        self.stops(self.renter(moved=True), "moved")
        r = self.renter()
        r["businesses"] = [business(5000, inventory={"start": 0, "purchases": 1000, "end": 0})]
        self.stops(r, "return of capital")
        self.assertEqual(lines(self.renter(subsidized_or_tax_exempt_landlord=True), "44"), [0])


class Health(Massachusetts):
    def health(self, r, **answer):
        r["massachusetts"]["health_insurance"]["taxpayer"] = {"months": 12, "plans": ["private"], "names": ["Example Health Plan"], **answer}
        return r

    def test_full_year(self):
        H = massachusetts(single(60000))["HC"]
        self.assertEqual((H["size"], H["taxpayer"]["enrolled"], H["poor"]), (1, "full", None))

    def test_a_gap_of_three_months(self):
        r = self.health(single(60000), months=["jan", "feb", "mar", "apr", "may", "sep", "oct", "nov", "dec"])
        H = massachusetts(r)["HC"]
        self.assertEqual((H["taxpayer"]["enrolled"], H["poor"], H["taxpayer"]["months"]), ("part", False, [1, 2, 3, 4, 5, 9, 10, 11, 12]))
        self.stops(self.health(r, months=["jan", "feb", "mar", "apr", "sep", "oct", "nov", "dec"]), "penalty")
        self.stops(self.health(r, months=0, plans=[], names=[]), "penalty")

    def test_low_income_has_no_penalty(self):
        """150% of the poverty level is 22,590 for one person."""
        self.assertTrue(massachusetts(self.health(single(22590), months=0, plans=[], names=[]))["HC"]["poor"])
        self.stops(self.health(single(22591), months=0, plans=[], names=[]), "penalty")

    def test_medicare_for_one_month(self):
        """Medicare, the military or another government plan at any time in the year means no penalty. MassHealth doesn't."""
        self.assertIsNone(massachusetts(self.health(single(60000), months=["dec"], plans=["medicare"], names=[]))["HC"]["poor"])
        self.stops(self.health(single(60000), months=["dec"], plans=["masshealth"], names=[]), "penalty")

    def test_turned_18(self):
        """Born August 10, 2007: only November and December count."""
        r = self.health(born(single(60000), "2007-08-10"), months=["nov", "dec"])
        self.assertEqual(massachusetts(r)["HC"]["taxpayer"]["enrolled"], "full")
        r = born(single(60000), "2007-10-01")
        r["massachusetts"]["health_insurance"] = {}
        self.assertIsNone(massachusetts(r)["HC"]["taxpayer"]["enrolled"])

    def test_answers(self):
        self.missing(self.health(single(60000), plans=["dental"]), "plans")
        self.missing(self.health(single(60000), months=13), "months")
        self.missing(self.health(single(60000), names=[]), "names")
        self.stops(self.health(single(60000), names=["A", "B", "C"]), "HC-CS")
        r = single(60000)
        r["massachusetts"]["health_insurance"] = {}
        self.missing(r, "health_insurance")


class Stops(Massachusetts):
    def test_other_things(self):
        self.stops(single(50000, other_adjustments=True), "Schedule Y")
        self.stops(single(50000, other_credits=True), "credit")

    def test_too_many_payers(self):
        r = single(50000)
        r["retirement_income"] = [pension(100, massachusetts_withheld=5, payer=f"Fund {i}") for i in range(19)]
        self.stops(r, "62-WH")


@unittest.skipIf(setup_state.ready(2025, "MA"), "needs the Massachusetts forms")
class Forms(Massachusetts):
    def printed(self, r, form):
        x = everything(r)
        folder = setup_state.folder(2025, "massachusetts")
        private = {"taxpayer_ssn": "000123456", "spouse_ssn": "000123457", "dependent_ssns": ["000123458", "000123459"], "routing": "011000015", "account": "123456", "account_type": "checking"}
        from states import STATES
        pages = dict(STATES["MA"].forms(r, x["federal"], x["states"]["MA"], private, folder))
        return pages, form and " ".join("".join(p.extract_text() for p in pages[form]).split())

    def test_which_forms(self):
        pages, _ = self.printed(family(), None)
        self.assertEqual(list(pages), ["Form 1", "Schedule HC", "Schedule DI", "Schedule Y", "Schedule B"])
        self.assertEqual([len(p) for p in pages.values()], [4, 3, 1, 1, 2])

    def test_a_loss_is_a_box(self):
        """No minus signs and no parentheses, apart from those already printed on the blank form."""
        r = single(3000)
        r["businesses"] = [business(1000, expenses={"supplies": 26000})]
        pages, text = self.printed(r, "Form 1")
        self.assertEqual(list(pages), ["Form 1", "Schedule HC", "Schedule C"])
        blank = " ".join("".join(p.extract_text() for p in PdfReader(str(setup_state.folder(2025, "massachusetts") / "ma-dor-2025-inc-form-1.pdf")).pages).split())
        for mark in "(-":
            self.assertEqual(text.count(mark), blank.count(mark))

    def test_every_box_name_is_used_once(self):
        """Two of our names must not print in the same box."""
        from states.ma import MAPS
        for form, names in MAPS.items():
            seen = [n for v in names.values() for n in ((v,) if isinstance(v, str) else v)]
            self.assertEqual(len(seen), len(set(seen)), form)


if __name__ == "__main__":
    unittest.main()
