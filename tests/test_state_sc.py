"""South Carolina. The expected numbers were worked out by hand from the 2025 SC1040 instructions (August 2025), the printed tax tables (SC1040TT, 6/17/25), Information Letter 26-4 and S.C. Code Title 12, chapter 6."""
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
from states import STATES, sc  # noqa: E402

EXAMPLE = json.loads((ROOT / "examples/states/sc.json").read_text())
DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/south_carolina.json").read_text())
KID = EXAMPLE["dependents"][1]          # 13
BABY = EXAMPLE["dependents"][0]         # 4
KEY = "south_carolina"


def job(who, wages, held=0):
    return {"owner": who, "employer": "Example Company", "box1": wages, "box2": 0, "box3": min(wages, 176100), "box4": round(min(wages, 176100) * .062, 2), "box5": wages, "box6": round(wages * .0145, 2),
            "state": [{"state": "SC", "wages": wages, "tax": held}]}


def one(wages=60000, held=0, status="single", born=None, kids=(), state=None, **changes):
    """One person, or a couple, with a job and nothing else."""
    r = copy.deepcopy(EXAMPLE)
    if status != "mfj":
        del r["spouse"]
    r.update(filing_status=status, dependents=copy.deepcopy(list(kids)), interest=[], retirement_income=[], w2s=[job("taxpayer", wages, held)] if wages else [])
    if status == "hoh":
        r.update(qualifying_person=f"{kids[0]['first']} {kids[0]['last']}", paid_over_half_cost_of_home=True, unmarried_or_lived_apart=True)
    if status == "qss":
        r.update(spouse_death_year=2024, paid_over_half_cost_of_home=True)
    if born:
        r["taxpayer"]["birth_date"] = born
    r[KEY].update(college_savings=0, home_insurance=0, use_tax=0, teacher_supplies={})
    r[KEY].update(copy.deepcopy(state or {}))
    r.update(copy.deepcopy(changes))
    return r


def pension(amount, kind="own", who="taxpayer", **more):
    x = {"payer": "Example Plan", "owner": who, "kind": "pension", "code": "7", "box1": amount, "box2a": amount, "rolled_over": 0, KEY + "_kind": kind}
    if kind == "military":
        x.update(guard_reserve_months=0, total_service_months=240)
    return dict(x, **more)


def business(profit, owner="taxpayer"):
    spent = {"supplies": -profit} if profit < 0 else {}
    return {"owner": owner, "what": "Repairs", "code": "811490", "name": "Example Shop", "started_this_year": False, "cash_method": True, "materially_participates": True, "all_at_risk": True, "employees_or_equipment": False,
            "paid_contractors_600": False, "gross_receipts": max(0, profit), "returns": 0, "other_income": 0, "expenses": spent, "meals": 0, "other_expenses": []}


def run(r):
    x = engine.compute(copy.deepcopy(r))
    return x, x["states"].get("SC")


def lines(r):
    x, st = run(r)
    assert st, x["state_stops"]
    return st["L"]


def stop(r):
    return run(r)[0]["state_stops"].get("SC", "")


class Tax(unittest.TestCase):
    def test_printed_table(self):
        """Rows copied from SC1040TT."""
        for low, high, tax in ((0, 50, 0), (3550, 3600, 0), (3600, 3650, 2), (3650, 3700, 3), (3950, 4000, 12), (6000, 6050, 74), (6950, 7000, 102), (7000, 7100, 105), (11000, 11100, 225), (17700, 17800, 426), (17800, 17900, 429),
                               (17900, 18000, 435), (21700, 21800, 663), (85200, 85300, 4473), (98900, 99000, 5295), (99900, 100000, 5355)):
            for x in (low, high - 1):
                self.assertEqual(sc.income_tax(x, DATA), tax, x)

    def test_formula_from_100000(self):
        """The form's own example: 101,000 x 6% = 6,060, less 642 = 5,418. 100,000 x 6% - 642 = 5,358. 100,009 x 6% = 6,000.54 - 642 = 5,358.54."""
        self.assertEqual([sc.income_tax(x, DATA) for x in (100000, 101000, 100008, 100009)], [5358, 5418, 5358, 5359])


class FederalLaw(unittest.TestCase):
    """South Carolina follows federal law as of December 31, 2024 (12-6-40). Information Letter 26-4 lists what to add back."""

    def test_standard_deduction(self):
        """60,000 - 15,750 = 44,250. Line e: 15,750 - 15,000 = 750. 45,000 taxed: 45,050 x 6% - 642 = 2,061."""
        L = lines(one())
        self.assertEqual([L[k] for k in ("1", "e", "3", "5", "6")], [44250, 750, 45000, 45000, 2061])
        for status, add, kids in (("mfj", 1500, ()), ("hoh", 1125, (KID,)), ("qss", 1500, (KID,))):
            self.assertEqual(lines(one(status=status, kids=kids))["e"], add)

    def test_dependent_standard_deduction(self):
        """Someone who can be claimed and earned 5,000 gets 5,450 under both laws, so nothing is added. With 15,000 it's 15,450 against 15,000: add 450."""
        r = one(5000)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(lines(r)["e"], 0)
        r["w2s"] = [job("taxpayer", 15000)]
        self.assertEqual(lines(r)["e"], 450)

    def test_senior_deduction_is_added_back(self):
        """Born 1955, wages 60,000: the federal senior deduction is 6,000. Line e: 750 + 6,000."""
        L = lines(one(born="1955-03-01"))
        self.assertEqual([L["e"], L["q-1"]], [6750, 15000])

    def itemized(self, wages=150000, **amounts):
        r = one(wages, held=amounts.pop("held", 0))
        r["itemized_deductions"] = dict(amounts, mortgage_within_limits=True)
        return r

    def test_state_tax_addback(self):
        """State tax 3,000, property tax 2,000, mortgage interest 14,000: itemized 19,000. Over the 15,000 standard by 4,000, state tax 3,000, 10,000 - 2,000 = 8,000. The least is 3,000."""
        L = lines(self.itemized(held=3000, real_estate_tax=2000, mortgage_interest=14000))
        self.assertEqual([L["a"], L["e"]], [3000, 0])

    def test_addback_stops_at_the_standard_deduction(self):
        """State tax 3,000, mortgage interest 14,000: 17,000 - 15,000 = 2,000."""
        self.assertEqual(lines(self.itemized(held=3000, mortgage_interest=14000))["a"], 2000)

    def test_state_taxes_over_the_old_limit(self):
        """State tax 8,000, property tax 6,000, interest 20,000. Federal: 14,000 + 20,000 = 34,000. South Carolina allows 10,000 of the 14,000, so e = 4,000.
        Line a: 30,000 - 15,000 = 15,000; 8,000; 10,000 - 6,000 = 4,000. The least is 4,000. In all: 6,000 of property tax and 20,000 of interest are left."""
        L = lines(self.itemized(held=8000, real_estate_tax=6000, mortgage_interest=20000))
        self.assertEqual([L["1"], L["a"], L["e"], L["3"]], [116000, 4000, 4000, 124000])


class Retirement(unittest.TestCase):
    """Examples 1 to 5 in the booklet, page 11, and Revenue Ruling 22-11."""

    def off(self, *plans, born="1955-03-01", **more):
        L = lines(one(60000, born=born, retirement_income=list(plans), **more))
        return [L[k] for k in ("p-1", "p-4", "q-1")]

    def test_booklet_examples(self):
        self.assertEqual(self.off(), [0, 0, 15000])
        self.assertEqual(self.off(pension(14000)), [10000, 0, 5000])
        self.assertEqual(self.off(pension(13000, "military")), [0, 13000, 2000])
        self.assertEqual(self.off(pension(36000, "military")), [0, 36000, 0])
        self.assertEqual(self.off(pension(16000, "military"), pension(8000)), [0, 16000, 0])

    def test_under_65(self):
        """At most 3,000, less military retirement of 1,000."""
        self.assertEqual(self.off(pension(14000), born="1970-01-01"), [3000, 0, 0])
        self.assertEqual(self.off(pension(14000), pension(1000, "military"), born="1970-01-01"), [2000, 1000, 0])

    def test_early_withdrawal_gets_nothing(self):
        self.assertEqual(self.off(pension(5000, code="1", early_exception=False), born="1970-01-01"), [0, 0, 0])

    def test_late_spouse(self):
        """The late spouse would be 70, so 10,000, on top of their own 10,000. It doesn't lower line q."""
        r = one(60000, born="1955-03-01", retirement_income=[pension(14000), pension(12000, "late_spouse", code="4", late_spouse_birth_date="1955-06-01")])
        L = lines(r)
        self.assertEqual([L[k] for k in ("p-1", "p-3", "q-1")], [10000, 10000, 5000])
        r["retirement_income"][1]["late_spouse_birth_date"] = "1970-06-01"
        self.assertEqual(lines(r)["p-3"], 3000)

    def test_two_late_spouses(self):
        """Each has a limit of their own: 10,000 + 3,000. Two plans of one late spouse share one."""
        plans = [pension(12000, "late_spouse", code="4", late_spouse_birth_date="1950-06-01"), pension(4000, "late_spouse", code="4", late_spouse_birth_date="1965-06-01"), pension(4000, "late_spouse", code="4", late_spouse_birth_date="1965-06-01")]
        x, st = run(one(60000, retirement_income=plans))
        self.assertEqual(st["L"]["p-3"], 13000)
        self.assertIn("born 06/01/1965, received $8,000, deduction $3,000", " ".join(STATES["SC"].fill_in(one(60000, retirement_income=plans), x["federal"], st)))

    def test_late_military_spouse(self):
        L = lines(one(60000, born="1955-03-01", retirement_income=[pension(20000, "military_late_spouse", code="4", late_spouse_birth_date="1950-06-01")]))
        self.assertEqual([L["p-6"], L["q-1"]], [20000, 15000])

    def test_guard_time(self):
        """20,000 x 60/240 months = 5,000 on line v. The other 15,000 is on p-4, and it uses up line q."""
        L = lines(one(60000, born="1955-03-01", retirement_income=[pension(20000, "military", guard_reserve_months=60)]))
        self.assertEqual([L["v"], L["p-4"], L["q-1"]], [5000, 15000, 0])

    def test_money_from_others_and_other_kinds(self):
        L = lines(one(60000, retirement_income=[pension(4000, "inherited_other", code="4"), pension(3000, "railroad"), pension(2000, "disability"), pension(1000, "not_qualified")]))
        self.assertEqual([L[k] for k in ("p-1", "o", "g")], [0, 3000, 2000])

    def test_social_security(self):
        """All of what the federal return taxes comes off."""
        x, st = run(one(60000, born="1955-03-01", ssa_1099=[{"owner": "taxpayer", "box5": 20000, "includes_earlier_years": False}]))
        self.assertEqual(x["federal"]["f1040"]["6b"], 17000)
        self.assertEqual(st["L"]["o"], 17000)

    def test_born_january_1(self):
        x, st = run(one(60000, born="1961-01-01"))
        self.assertEqual(st["L"]["q-1"], 0)
        self.assertIn("January 1, 2026", str(x))

    def test_couple(self):
        """Each spouse's own: 10,000 and 5,000 for one; 2,000 and 0 for the other, who's 60."""
        r = one(60000, status="mfj", born="1955-03-01", retirement_income=[pension(14000), pension(2000, who="spouse")])
        r["spouse"]["birth_date"] = "1965-01-01"
        L = lines(r)
        self.assertEqual([L[k] for k in ("p-1", "q-1", "p-2", "q-2")], [10000, 5000, 2000, 0])

    def test_bad_answers(self):
        for change in ({KEY + "_kind": None}, {"code": "4"}, {KEY + "_kind": "military", "guard_reserve_months": None}, {KEY + "_kind": "late_spouse", "code": "4"}, {KEY + "_kind": "disability", "code": "1"}):
            with self.assertRaises(engine.InputError):
                run(one(retirement_income=[dict(pension(5000), **change)]))


class Subtractions(unittest.TestCase):
    def test_dependents(self):
        """Two children, one under 6: 4,930 x 2 = 9,860 and 4,930."""
        L = lines(one(status="hoh", kids=[KID, BABY]))
        self.assertEqual([L["w"], L["t"]], [9860, 4930])

    def test_turning_six(self):
        for born, off in (("2019-12-31", 0), ("2020-01-01", 4930)):
            self.assertEqual(lines(one(status="hoh", kids=[dict(BABY, birth_date=born)]))["t"], off)

    def test_capital_gain(self):
        """The booklet's example: 7,000 long-term less 5,000 short-term loss = 2,000 x 44% = 880."""
        r = one()
        r["capital_loss_carryover"] = {"short": 5000, "long": 3000}
        r["dividends"] = [{"payer": "Example Fund", "owner": "taxpayer", "ordinary": 0, "qualified": 0, "capital_gain_distributions": 10000}]
        r[KEY]["us_government_dividends"] = 0
        self.assertEqual(lines(r)["i"], 880)
        r["capital_loss_carryover"] = {"short": 0, "long": 0}
        self.assertEqual(lines(r)["i"], 4400)
        r["capital_loss_carryover"] = {"short": 0, "long": 12000}
        self.assertEqual(lines(r)["i"], 0)

    def test_smaller_lines(self):
        """6,000 for one volunteer. 230 days x 16 = 3,680. Guard pay, Future Scholar and ABLE in full. Identity protection is at most 300 for one person."""
        L = lines(one(state={"volunteer": {"taxpayer": "firefighter"}, "subsistence": {"taxpayer": {"days": 230}}, "guard_reserve_pay": {"taxpayer": 4100}, "college_savings": 2500, "able_savings": 700, "identity_protection": 420}))
        self.assertEqual([L[k] for k in ("j", "s", "n", "k", "v", "u")], [6000, 3680, 4100, 2500, 700, 300])
        L = lines(one(status="mfj", state={"volunteer": {"taxpayer": "firefighter", "spouse": "constable"}, "identity_protection": 420}))
        self.assertEqual([L["j"], L["u"]], [12000, 420])

    def test_adopted_child_with_special_needs(self):
        self.assertEqual(lines(one(status="hoh", kids=[KID], state={"special_needs_adopted_children": 1}))["v"], 2000)

    def test_negative_taxable_income(self):
        """Wages 10,000: 10,000 - 15,750 is 5,750 below zero. Line 1 is 0, line r is 5,750."""
        L = lines(one(10000))
        self.assertEqual([L["1"], L["e"], L["r"], L["5"]], [0, 750, 5750, 0])

    def test_interest(self):
        """1,000 from bonds, 300 of it South Carolina's: 700 is added. Treasury interest comes off."""
        L = lines(one(interest=[{"payer": "US Treasury bills", "owner": "taxpayer", "amount": 250, "us_treasury": 250}], tax_exempt_interest=[{"payer": "Example Fund", "owner": "taxpayer", "amount": 1000, KEY + "_exempt": 300}]))
        self.assertEqual([L["d"], L["m"]], [700, 250])


class FlatRate(unittest.TestCase):
    """Form I-335. SE tax on 40,000: 40,000 x .9235 = 36,940 x 15.3% = 5,652, and half is 2,826."""

    def business(self, *profits, choice="safe_harbor", wages=60000):
        return one(wages, businesses=[business(p) for p in profits], qbi_loss_carryforward=0, state={"active_business": choice})

    def test_safe_harbor(self):
        """40,000 - 2,826 = 37,174. Half, 18,587, is pay. The other 18,587 is taxed at 3%: 557.61."""
        x, st = run(self.business(40000))
        S = st["sheets"]
        self.assertEqual({k: v for k, (_, v) in S["I-335"].items()}, {"1a": 37174, "1c": 37174, "3": 37174, "4": 18587, "5": 18587, "7": 18587, "9": 558})
        self.assertEqual([st["L"]["l"], st["L"]["8"]], [18587, 558])
        F = x["federal"]["f1040"]
        taxed = F["15"] + 750 + F["13a"] - 18587
        self.assertEqual(st["L"]["5"], taxed)
        self.assertEqual(st["L"]["10"], sc.income_tax(taxed, DATA) + 558)

    def test_loss_is_left_out_of_the_half(self):
        """Ruling 08-2, Example A. Profit 40,000 and loss 10,000. Schedule SE on 30,000: 27,705 x 12.4% = 3,435 and x 2.9% = 803, so 4,238, and half is 2,119.
        Line 3 is 30,000 - 2,119 = 27,881. Pay is half of 40,000 - 2,119 = 37,881: 18,941 (18,940.5). Line 5 is 8,940."""
        S = run(self.business(40000, -10000))[1]["sheets"]["I-335"]
        self.assertEqual([S[k][1] for k in ("3", "4", "5")], [27881, 18941, 8940])

    def test_own_number(self):
        """37,174 - 10,000 = 27,174 at 3% is 815."""
        S = run(self.business(40000, choice=10000))[1]["sheets"]["I-335"]
        self.assertEqual([S["5"][1], S["9"][1]], [27174, 815])

    def test_not_used_when_it_cant_help(self):
        """Under 17,830 the regular rate is already 3% or nothing."""
        self.assertNotIn("I-335", run(self.business(20000, wages=0))[1]["sheets"])
        self.assertNotIn("I-335", run(self.business(40000, choice=False))[1]["sheets"])

    def test_over_the_safe_harbor(self):
        x, st = run(self.business(101000, wages=0))
        self.assertNotIn("I-335", st["sheets"])


class Credits(unittest.TestCase):
    def test_two_wage_earners(self):
        """The booklet's example: 40,000, and 17,000 less a 1,000 IRA deduction. 16,000 x .007 = 112."""
        r = one(40000, status="mfj")
        r["w2s"].append(job("spouse", 17000))
        r["adjustments"] = {"ira": {"taxpayer": {"traditional": 0, "roth": 0, "covered_by_work_plan": False}, "spouse": {"traditional": 1000, "roth": 0, "covered_by_work_plan": False}}}
        r["retirement_savings"] = {who: {"full_time_student": False, "distributions": 0} for who in ("taxpayer", "spouse")}
        self.assertEqual(lines(r)["12"], 112)
        r["w2s"] = [job("taxpayer", 90000), job("spouse", 70000)]
        self.assertEqual(lines(r)["12"], 350)
        r["w2s"] = [job("taxpayer", 90000)]
        r["adjustments"] = {}
        self.assertEqual(lines(r)["12"], 0)

    def care(self, cost, kids):
        r = one(status="hoh", kids=kids)
        each = cost / len(kids)
        r["care"] = {"paid_for_last_year": 0, "providers": [{"name": "Example Day Care", "address": "1 Example Street, Columbia SC 29201", "paid": cost, "household_employee": False, "relative_who_cannot_count": False, "tax_exempt": False}],
                     "people": [{"who": f"dependent {i}", "expenses": each, "cannot_care_for_self": False} for i, _ in enumerate(kids, 1)]}
        return r

    def test_child_care(self):
        """The booklet's example: 2,000 x 7% = 140. At most 210 for one child and 420 for two."""
        kid = dict(KID, birth_date="2015-06-15")
        self.assertEqual(lines(self.care(2000, [BABY]))["11"], 140)
        self.assertEqual(lines(self.care(9000, [BABY]))["11"], 210)
        self.assertEqual(lines(self.care(9000, [BABY, kid]))["11"], 420)

    def test_earned_income_credit(self):
        """125% of the federal credit, and only down to zero tax."""
        x, st = run(one(24000, status="hoh", kids=[KID]))
        federal = x["federal"]["f1040"]["27a"]
        self.assertGreater(federal, 1000)
        self.assertEqual(st["sheets"]["TC-60"]["3"][1], (federal * 125 + 50) // 100) if "TC-60" in st["sheets"] else self.assertEqual(st["L"]["10"], 0)
        self.assertEqual(st["L"]["15"], 0)

    def test_insurance_premium(self):
        """AGI 60,000 x 5% = 3,000. A 3,500 premium gives 500. At most 1,250 a year, plus 400 carried in. Tax is 2,061."""
        S = run(one(state={"home_insurance": 3500}))[1]
        self.assertEqual([S["sheets"]["TC-44"]["10"][1], S["L"]["13"], S["L"]["15"]], [500, 500, 1561])
        S = run(one(state={"home_insurance": 5000, "home_insurance_carried_in": 1000}))[1]
        self.assertEqual([S["sheets"]["TC-44"]["8"][1], S["sheets"]["TC-44"]["9"][1], S["L"]["13"], S["L"]["15"], S["sheets"]["TC-44"]["11"][1]], [2250, 2061, 2061, 0, 189])

    def test_nursing_home_and_premarital_course(self):
        """20% of 1,000 is 200, at most 300. The course is 25 for one person and 50 for two."""
        self.assertEqual(lines(one(state={"nursing_home": 1000, "premarital_course": True}))["13"], 225)
        self.assertEqual(lines(one(status="mfj", state={"nursing_home": 9000, "premarital_course": True}))["13"], 350)

    def student(self, **more):
        return dict({"student": "Leo Sample", "college": "Clemson University", "eligible": True, "one_semester": False, "independent_college": False, "life_or_palmetto": [], "paid": {"spring": 2500, "fall": 3200}, "scholarships": 2500, "paid_by_others": 0}, **more)

    def credit(self, **more):
        return lines(one(state={"tuition": [self.student(**more)]}))["21"]

    def test_tuition(self):
        """Ruling 24-3: 5,700 - 2,500 = 3,200, half is 1,600, at most 1,500."""
        self.assertEqual(self.credit(), 1500)
        self.assertEqual(self.credit(scholarships=3700), 1000)
        self.assertEqual(self.credit(eligible=False), 0)
        self.assertEqual(self.credit(scholarships=9000), 0)

    def test_independent_college(self):
        """One semester: 12,268 x 15/30 = 6,134, less 3,500 = 2,634, half is 1,317 (Ruling 24-3). The full-year limit is 12,268: less 10,000 = 2,268, half is 1,134.
        Converse with an interim term: 12,268 x 18/30 = 7,361 (Form I-319). Less 5,000 = 2,361, half is 1,181. Without one, 12,268 x 12/30 = 4,907, less 4,000 = 907, half is 454."""
        self.assertEqual(self.credit(college="Furman University", independent_college=True, one_semester=True, paid={"spring": 20000}, scholarships=3500), 1317)
        self.assertEqual(self.credit(college="Furman University", independent_college=True, paid={"spring": 20000, "fall": 20000}, scholarships=10000), 1134)
        self.assertEqual(self.credit(college="Converse University", independent_college=True, one_semester=True, paid={"spring": 20000, "interim": 3000}, scholarships=5000), 1181)
        self.assertEqual(self.credit(college="Converse University", independent_college=True, one_semester=True, paid={"spring": 20000}, scholarships=4000), 454)

    def test_a_term_with_a_life_scholarship(self):
        """Only the fall's 3,200 counts: 3,200 - 1,200 = 2,000, half is 1,000."""
        self.assertEqual(self.credit(life_or_palmetto=["spring"], scholarships=1200), 1000)

    def test_two_people_paid(self):
        """Form I-319's example: a 1,500 credit, 6,000 of 8,000 paid by the parent. 1,125."""
        self.assertEqual(self.credit(paid={"spring": 4000, "fall": 4000}, scholarships=0, paid_by_others=2000), 1125)

    def test_two_students_with_one_name(self):
        S = run(one(state={"tuition": [self.student(), self.student(scholarships=3700)]}))[1]
        self.assertEqual(S["L"]["21"], 2500)
        self.assertIn("I-319, Leo Sample (2)", S["sheets"])

    def test_teacher_supplies(self):
        """At most 400 for each teacher, and only by June 30, 2026."""
        r = one(status="mfj", state={"teacher_supplies": {"taxpayer": 520, "spouse": 150}})
        self.assertEqual(lines(r)["22c"], 550)
        r[KEY]["teacher_claim_in_time"] = False
        self.assertEqual(lines(r)["22c"], 0)

    def test_parental_credit(self):
        """14,000 of tuition counts as 11,000, less a 4,000 grant = 7,000, and the state approved 6,500."""
        x = {"student": "Leo Sample", "tuition": 14000, "grants": 4000, "approved": 6500}
        self.assertEqual(lines(one(state={"parental_credit": [x]}))["22d"], 6500)
        self.assertEqual(lines(one(state={"parental_credit": [dict(x, approved=9000)]}))["22d"], 7000)
        self.assertEqual(lines(one(state={"parental_credit": [dict(x, grants=12000)]}))["22d"], 0)


class WholeReturn(unittest.TestCase):
    def test_example(self):
        """Wages 63,000, interest 102.43, military pension 12,000 = 75,102. Less 31,500 = 43,602. Line e adds 1,500: 45,102.
        Off: Future Scholar 1,200, Treasury interest 40, military pension 12,000, one child under 6 4,930, two dependents 9,860 = 28,030. Left: 17,072, and the table says 405.
        Two wage earners: 17,000 x .007 = 119. 405 - 119 = 286. Withheld 800, teacher's supplies 250: 1,050 - 286 = 764. Use tax 14: refund 750."""
        L = lines(EXAMPLE)
        want = {"1": 43602, "e": 1500, "3": 45102, "k": 1200, "m": 40, "p-5": 12000, "t": 4930, "w": 9860, "4": 28030, "5": 17072, "6": 405, "10": 405, "12": 119, "15": 286, "16": 800, "22c": 250, "23": 1050, "24": 764, "26": 14, "29": 14, "30": 750, "34": 0}
        self.assertEqual({k: L[k] for k in want}, want)

    def test_use_tax_bigger_than_the_refund(self):
        """Tax 2,061, withheld 2,100: 39 over. Use tax 50: they owe 11."""
        L = lines(one(held=2100, state={"use_tax": 50}))
        self.assertEqual([L["24"], L["30"], L["31"], L["34"]], [39, 0, 11, 11])
        L = lines(one(held=2000, state={"use_tax": 50}))
        self.assertEqual([L["25"], L["34"]], [61, 111])

    def test_payments(self):
        """Tax on a 1099 goes on line 20. Last year's refund goes with estimated tax."""
        L = lines(one(retirement_income=[pension(10000, **{KEY + "_withheld": 300.4})], estimated_payments={"federal": 0, KEY: 500}, state={"credit_from_last_year": 45, "extension_payment": 60}))
        self.assertEqual([L[k] for k in ("16", "17", "18", "20", "23")], [0, 545, 60, 300, 905])

    def test_withholding_on_a_joint_account(self):
        L = lines(one(status="mfj", interest=[{"payer": "Example Bank", "owner": "joint", "amount": 500, KEY + "_withheld": 21.6}]))
        self.assertEqual(L["20"], 22)

    def test_stops(self):
        for key in ("taxed_by_another_state", "other_adjustments", "other_credits"):
            self.assertTrue(stop(one(state={key: True})))
        r = one()
        r["w2s"][0]["state"][0]["state"] = "NC"
        self.assertIn("NC", stop(r))

    def test_bad_answers(self):
        for state in ({"county": "Fulton"}, {"use_tax": "table"}, {"volunteer": {"taxpayer": "scout leader"}}, {"guard_reserve_pay": {"taxpayer": 99999}}, {"subsistence": {"taxpayer": 230}}, {"tuition": None}, {"parental_credit": [{}]}, {"tuition": [{"student": "Leo Sample"}]},
                      {"teacher_supplies": {"taxpayer": 100}, "teacher_claim_in_time": None}):
            with self.assertRaises(engine.InputError, msg=state):
                run(one(state=state))


class Paper(unittest.TestCase):
    PRIVATE = {"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654", "dependent_ssns": ["000-11-2222", "000-11-3333"]}

    def text(self, r):
        x = engine.compute(copy.deepcopy(r))
        private = prepare.clean_private({**self.PRIVATE, "dependent_ssns": self.PRIVATE["dependent_ssns"][:len(r["dependents"])]}, x["federal"]["deps"])
        pages = [" ".join(p.extract_text().split()) for p in PdfReader(BytesIO(packet.build(r, x, private, lambda key: Path("/none"), date(2026, 3, 1)))).pages]
        at = next(i for i, t in enumerate(pages) if "How to file your South Carolina return" in t)
        return " ".join(pages[at:])

    def test_pages(self):
        t = self.text(EXAMPLE)
        for words in ("code: 40 (Richland)", "dependents: 2. Under age 6: 1. Taxpayers 65 or older: 0.", "PO Box 101100", "Line e needs a sheet to mail with the return. Write: \"Line e: Federal standard deduction above the amount in South Carolina's law $1,500. Total $1,500.\"", "the sheet for line e", "I-360, Maria Sample", "I360_2025.pdf", "Print the forms", "the state's forms have no boxes to type in"):
            self.assertIn(words, t)
        self.assertNotIn("000-12-3456", t)

    def test_sheets_to_mail_are_not_called_worksheets(self):
        t = self.text(EXAMPLE)
        page = t[t.index("Explanation of line e"):]
        self.assertTrue(page.startswith("Explanation of line e Copy this onto a sheet of paper and mail it with the return."), page[:120])

    def test_owing(self):
        t = self.text(one())
        self.assertIn("PO Box 101105", t)
        self.assertNotIn("file and pay electronically", t)
        self.assertIn("file and pay electronically", self.text(one(320000)))


if __name__ == "__main__":
    unittest.main()
