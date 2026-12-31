"""Michigan. The expected numbers come from the 2025 MI-1040 booklet's own examples and tables and Treasury's 2025 retirement scenarios, or were worked out by hand from the forms."""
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
from states import STATES  # noqa: E402

DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/michigan.json").read_text())
PLAIN = {"college_savings": [], "use_tax": 0, "property_tax_credit": {}}
OTHER = {"child_support": 0, "gifts": 0, "ssi_and_child_benefits": 0, "public_assistance": 0, "disability_compensation": 0, "other": 0}


def family(**michigan):
    r = json.loads((ROOT / "examples/states/mi.json").read_text())
    r["michigan"].update(michigan)
    return r


def w2(owner, employer, wages, tax=0):
    base = min(wages, 176100)
    return {"owner": owner, "employer": employer, "box1": wages, "box2": 0, "box3": base, "box4": round(base * .062, 2), "box5": wages,
            "box6": round(wages * .0145 + max(0, wages - 200000) * .009, 2), "state": [{"state": "MI", "wages": wages, "tax": tax}]}


def single(wages=0, born="1985-04-12", **michigan):
    r = json.loads((ROOT / "examples/single.json").read_text())
    f = family(**PLAIN)
    r.update(address=f["address"], states=f["states"], w2s=[w2("taxpayer", "Example Books", wages)] * bool(wages), estimated_payments={"federal": 0, "michigan": 0}, qbi_loss_carryforward=0)
    r["taxpayer"]["birth_date"] = born
    r["michigan"] = {**f["michigan"], "late_spouse": {}, **michigan}
    return r


def pair(a=0, b=0, children=0, born=("1985-04-12", "1983-09-30"), **michigan):
    """A couple with wages of a and b."""
    r = family(**PLAIN)
    r["michigan"].update(michigan)
    r["taxpayer"]["birth_date"], r["spouse"]["birth_date"] = born
    r.update(dependents=r["dependents"][:children], interest=[], qbi_loss_carryforward=0, w2s=[w2("taxpayer", "A", a)] * bool(a) + [w2("spouse", "B", b)] * bool(b))
    return r


def pension(amount, kind="private", exempt=None, retired=None, owner="taxpayer", code="7", ira=False, **more):
    x = {"owner": owner, "payer": f"Example {kind} plan", "kind": "ira" if ira else "pension", "code": code, "box1": amount, "box2a": amount, "michigan_kind": kind}
    if ira:
        x.update(nondeductible_contributions=False, converted_to_roth=False)
    if kind in ("public", "fire_police"):
        x["michigan_ssa_exempt"] = bool(exempt)
        if exempt:
            x["michigan_retired_by_2013"] = bool(retired)
    return dict(x, **more)


def late(born, died="2020-05-05", claimed=True):
    return {"birth_date": born, "death_date": died, "claimed_on_last_joint_return": claimed}


def credit(homes=(), rentals=(), other=None, **more):
    """A property tax credit claim."""
    return {"needs_another_form": False, "homes": list(homes), "rentals": list(rentals), "other_income": {**OTHER, **(other or {})}, "medicare_premiums": 0, "health_premiums": 0, **more}


def home(taxes, value=90000, days=365, end=True):
    return {"taxable_value": value, "property_taxes": taxes, "days": days, "home_on_december_31": end}


def rental(rent, months=12, kind="regular"):
    return {"kind": kind, "months": months, "monthly_rent": rent}


def everything(r):
    x = engine.compute(copy.deepcopy(r))
    if x["state_stops"]:
        raise AssertionError(x["state_stops"])
    return x


def michigan(r):
    return everything(r)["states"]["MI"]


class Michigan(unittest.TestCase):
    def stops(self, r, words):
        self.assertIn(words, engine.compute(r)["state_stops"].get("MI", "it didn't stop"))

    def missing(self, r, words):
        with self.assertRaises(engine.InputError) as e:
            engine.compute(r)
        self.assertIn(words, str(e.exception))

    def lines(self, r, part, **expected):
        got = michigan(r)[part]
        self.assertEqual({k: got.get(k[1:], 0) for k in expected}, expected)


class Tax(Michigan):
    def test_booklet_example(self):
        """Hunter: $53,000 minus the $5,800 exemption is $47,200, and the tax is $2,006."""
        r = single(50000)
        r["interest"] = [{"payer": "Bank", "amount": 3000, "us_treasury": 0}]
        self.lines(r, "L", _10=53000, _15=5800, _16=47200, _17=2006)

    def test_the_example_by_hand(self):
        """AGI 58,602. Off: Treasury interest 40 and 529 money 1,200. Four exemptions are 23,200, so 34,162 is taxed: 1,451.89. The use tax table says 25.
        Credit: 2,400 of tax minus 3.2% of 58,602 (1,875) is 525, and 60% of that is 315. Federal EITC 1,223 x 30% = 366.90. Withheld 850 and 650: each Schedule W row is in whole dollars."""
        self.lines(family(), "L", _10=58602, _13=1240, _14=57362, _15=23200, _16=34162, _17=1452, _24=25, _25=1477, _26=315, _28a=1223, _28b=367, _31=1500, _34=2182, _37=705, _39=705)

    def test_exemptions(self):
        self.lines(pair(50000, 20000, children=2), "L", _9a=23200, _9f=23200)
        self.lines(pair(50000, 20000, children=2, special_exemptions={"taxpayer": "deaf", "dependent 1": "blind"}, disabled_veterans=["spouse"], stillbirth_certificates=1), "L", _9b=6800, _9c=500, _9d=5800, _9f=36300)

    def test_blind_on_the_federal_return_counts_here(self):
        r = single(30000)
        r["taxpayer"]["blind"] = True
        self.lines(r, "L", _9b=3400, _9f=9200)

    def test_claimed_by_someone_else(self):
        r = single(30000)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.lines(r, "L", _9a=0, _9e=1500, _9f=1500, _16=28500)
        r = pair(30000, 20000)
        r["spouse"]["can_be_claimed_as_dependent"] = True
        self.stops(r, "claim")

    def test_disabled_exemption_stops_at_66(self):
        """Anyone 66 by February 28, 2025 can't use total and permanent disability. Being deaf still counts."""
        self.lines(single(30000, born="1959-03-02", special_exemptions={"taxpayer": "disabled"}), "L", _9b=3400)
        self.missing(single(30000, born="1959-03-01", special_exemptions={"taxpayer": "disabled"}), "66")
        self.lines(single(30000, born="1950-03-01", special_exemptions={"taxpayer": "deaf"}), "L", _9b=3400)

    def test_income_below_zero(self):
        r = single(0)
        r["sales"] = [{"broker": "B", "term": "long", "proceeds": 100, "cost": 9100, "on_1099b": True, "basis_reported_to_irs": True}]
        self.lines(r, "L", _10=-3000, _14=0, _16=0, _17=0, _25=0)

    def test_organ_donation(self):
        """The credit is what it cost, up to $10,000, and it stops at the tax: 44,200 x 4.25% = 1,878.50."""
        self.lines(single(50000, organ_donation_costs=700), "L", _17=1879, _20a=700, _20b=700, _21=1179)
        self.lines(single(50000, organ_donation_costs=12000), "L", _20a=12000, _20b=10000, _21=0)

    def test_payments(self):
        r = single(50000, credit_from_last_year=50, extension_payment=25)
        r["w2s"][0]["state"][0]["tax"] = 1500.4
        r["estimated_payments"]["michigan"] = 100
        self.lines(r, "L", _31=1500, _32=175, _34=1675, _36=204)
        self.assertEqual(michigan(r)["owed"], 204)

    def test_use_tax_table(self):
        """Every row of the booklet's Table 1."""
        for agi, tax in ((0, 2), (10000, 2), (10001, 6), (20000, 6), (20001, 10), (30000, 10), (30001, 14), (40000, 14), (40001, 18), (50000, 18), (50001, 25), (75000, 25), (75001, 35), (100000, 35), (150000, 60)):
            self.assertEqual(STATES["MI"].use_tax({"use_tax": "table"}, agi, DATA["use_tax"]), tax, agi)

    def test_booklet_use_tax_example(self):
        """Ed: $18 from the table plus 6% of $1,437.50 is $104.25."""
        self.lines(single(46500, use_tax="table", use_tax_big_purchases=1437.5), "L", _24=104)
        self.missing({**single(46500, use_tax="table"), "michigan": {k: v for k, v in single(46500, use_tax="table")["michigan"].items() if k != "use_tax_big_purchases"}}, "use_tax_big_purchases")


class Adjustments(Michigan):
    def test_other_states_bonds(self):
        r = single(50000)
        r["tax_exempt_interest"] = [{"payer": "Muni fund", "amount": 900, "private_activity": 0, "michigan_exempt": 250}]
        self.lines(r, "S", _1=650, _9=650)
        r["tax_exempt_interest"][0].pop("michigan_exempt")
        self.missing(r, "michigan_exempt")

    def test_self_employment_tax_is_added_back(self):
        """10,000 x .9235 x 15.3% = 1,412.96, and half is 706."""
        r = single(20000)
        r["businesses"] = json.loads((ROOT / "examples/family.json").read_text())["businesses"][:1]
        x = everything(r)
        self.assertEqual(x["states"]["MI"]["S"].get("2", 0), (x["federal"]["s1"] or {}).get("15", 0))

    def test_social_security_and_us_interest(self):
        r = single(30000, born="1962-01-01")
        r["ssa_1099"] = [{"owner": "taxpayer", "box5": 20000, "includes_earlier_years": False, "michigan_railroad": False}]
        r["interest"] = [{"payer": "Treasury", "amount": 500, "us_treasury": 500}]
        self.lines(r, "S", _10=500, _14=everything(r)["federal"]["f1040"]["6b"], _11=0)
        r["ssa_1099"][0]["michigan_railroad"] = True
        self.lines(r, "S", _11=everything(r)["federal"]["f1040"]["6b"], _14=0)
        del r["ssa_1099"][0]["michigan_railroad"]
        self.missing(r, "michigan_railroad")

    def test_social_security_and_railroad_together(self):
        r = pair(60000, born=("1955-01-01", "1956-01-01"))
        r["ssa_1099"] = [{"owner": w, "box5": 20000, "includes_earlier_years": False, "michigan_railroad": x} for w, x in (("taxpayer", True), ("spouse", False))]
        self.stops(r, "railroad")
        r = single(60000, born="1955-01-01")
        r["ssa_1099"] = [{"owner": "taxpayer", "box5": 10000, "includes_earlier_years": False, "michigan_railroad": True}]
        self.assertEqual(michigan(r)["sheets"]["Schedule W"]["Table 2, row 1, D"][1], 8500)

    def test_military_pay(self):
        r = pair(40000, 20000, military_w2s=[1])
        self.lines(r, "S", _14=40000)
        self.assertEqual(michigan(r)["sheets"]["Schedule W"]["Table 1, row 1, D"][1], 40000)
        self.missing(pair(40000, military_w2s=[2]), "military_w2s")

    def test_state_refund(self):
        """A refund the federal return taxes comes back off when it's Michigan's, and it isn't in total household resources."""
        r = single(50000, state_refund_from_michigan=True, property_tax_credit=credit([home(3000)]))
        r["state_refund"] = {"amount": 700, "itemized_last_year": True, "deducted_income_tax_last_year": True, "unusual": False, "line_5a": 3000, "line_5d": 5000, "line_5e": 5000, "line_17": 30000,
                             "filing_status_last_year": "single", "age_or_blind_boxes_last_year": 0}
        self.lines(r, "S", _16=700)
        self.lines(r, "L", _10=50700, _13=700)
        self.lines(r, "H", _33=50000)
        r["michigan"]["state_refund_from_michigan"] = False
        self.lines(r, "S", _16=0)
        del r["michigan"]["state_refund_from_michigan"]
        self.missing(r, "state_refund_from_michigan")

    def test_529_limits(self):
        """Each account is net of withdrawals and never below zero. $5,000 for one person, $10,000 for a couple, and ABLE accounts have their own limit."""
        plans = [{"plan": "a", "contributed": 4000, "withdrawn": 0}, {"plan": "b", "contributed": 3000, "withdrawn": 500}, {"plan": "c", "contributed": 0, "withdrawn": 2000}]
        self.lines(single(50000, college_savings=plans), "S", _17=5000)
        self.lines(pair(50000, 10000, college_savings=plans, able_savings=[{"plan": "MiABLE", "contributed": 12000, "withdrawn": 0}]), "S", _17=16500)

    def test_education_trust(self):
        self.lines(single(50000, education_trust=1800), "S", _18=1800, _31=1800)

    def test_what_it_cannot_do(self):
        self.stops(single(50000, other_adjustments=True), "Schedule 1")
        self.stops(single(50000, other_credits=True), "credit")

    def test_tips_and_overtime_are_still_taxed(self):
        """The Michigan deduction starts with 2026 returns (MCL 206.30(1)(ee))."""
        r = single(50000)
        self.assertNotIn("23", michigan(r)["S"])


class Retirement(Michigan):
    """Treasury's 2025 scenarios. A letter is the section of Form 4884."""

    def picks(self, r, choice, amount):
        st = michigan(r)
        self.assertEqual((st["choice"], st["S"].get({"25": "25", "26": "26"}.get(choice, "27"), 0)), (choice, amount))

    def test_mary(self):
        """Born 1952, late spouse born 1944: $53,000 of pensions beats the $20,000 standard deduction."""
        r = single(0, born="1952-06-01", late_spouse=late("1944-02-01"))
        r["retirement_income"] = [pension(46000, "public"), pension(7000)]
        self.picks(r, "A", 53000)

    def test_liam(self):
        r = single(30000, born="1947-06-01", late_spouse=late("1942-02-01"))
        r["retirement_income"] = [pension(12000)]
        self.picks(r, "25", 20000)

    def test_leigh(self):
        """75% of (65,897 - 40,000) is 19,422.75. The SSA-exempt choice is only 15,000."""
        r = single(0, born="1961-01-31")
        r["retirement_income"] = [pension(8000, "public", exempt=True), pension(12000), pension(40000, "military")]
        self.picks(r, "D", 19423)
        self.lines(r, "S", _11=40000)

    def test_zaria(self):
        """Fire and police: all $50,000 of the public pension, then private up to the $65,897 limit."""
        r = single(0, born="1965-01-31")
        r["retirement_income"] = [pension(50000, "fire_police"), pension(40000)]
        self.picks(r, "A", 65897)

    def test_jerry_and_beverly(self):
        r = pair(born=("1943-03-03", "1946-04-04"))
        r["retirement_income"] = [pension(55000, "public"), pension(70000, owner="spouse")]
        self.picks(r, "A", 125000)

    def test_john_and_susan(self):
        """$130,000 of public pensions beats $40,000 + $15,000."""
        r = pair(born=("1948-03-03", "1951-04-04"))
        r["retirement_income"] = [pension(45000, "public"), pension(60000, "public", owner="spouse"), pension(25000, "fire_police", exempt=True, retired=True, owner="spouse")]
        self.picks(r, "A", 130000)

    def test_william_and_betty(self):
        r = pair(20000, born=("1948-03-03", "1951-04-04"))
        r["retirement_income"] = [pension(37500)]
        self.picks(r, "25", 40000)

    def test_tier_3_gives_up_social_security_and_exemptions(self):
        """Born 1953 to 1958: 20,000 minus the 5,800 exemption. Then 50,000 - 14,200 - 5,800 = 30,000, taxed 1,275."""
        r = single(50000, born="1957-05-05")
        self.picks(r, "26", 14200)
        self.lines(r, "L", _16=30000, _17=1275)

    def test_tier_2_only_gives_up_military_and_railroad(self):
        r = pair(30000, 9000, born=("1949-01-01", "1960-01-01"), military_w2s=[2])
        r["retirement_income"] = [pension(5000, "railroad")]
        self.picks(r, "25", 26000)

    def test_67_is_the_day_before_the_birthday(self):
        self.picks(single(50000, born="1959-01-01"), "26", 14200)
        self.picks(single(50000, born="1959-01-02"), "", 0)

    def test_born_1953_and_retired_by_2013_without_social_security(self):
        """$20,000 + $15,000, and it's Tier 2, so exemptions don't reduce it. Two such spouses get $70,000."""
        r = single(40000, born="1955-05-05")
        r["retirement_income"] = [pension(10000, "public", exempt=True, retired=True)]
        self.picks(r, "25", 35000)
        r = pair(60000, born=("1955-05-05", "1956-05-05"))
        r["retirement_income"] = [pension(10000, "public", exempt=True, retired=True, owner=w) for w in ("taxpayer", "spouse")]
        self.picks(r, "25", 70000)

    def test_born_1953_exempt_but_still_working_in_2013(self):
        """No extra $15,000: that needs box 24D too."""
        r = single(40000, born="1955-05-05")
        r["retirement_income"] = [pension(10000, "public", exempt=True, retired=False)]
        self.picks(r, "26", 14200)

    def test_section_b(self):
        """Born 1970, retired by 2013 from a job without Social Security: up to $35,000."""
        r = single(0, born="1970-05-05")
        r["retirement_income"] = [pension(60000, "public", exempt=True, retired=True)]
        self.picks(r, "B", 35000)
        r = pair(born=("1970-05-05", "1971-05-05"))
        r["retirement_income"] = [pension(60000, "public", exempt=True, retired=True)]
        self.picks(r, "B", 55000)

    def test_section_b_beats_d_after_military_pay(self):
        """75% of (65,897 - 60,000) is 4,423, but Section B still counts the public pension: 35,000."""
        r = single(0, born="1960-05-05")
        r["retirement_income"] = [pension(60000, "public", exempt=True, retired=True), pension(60000, "military")]
        self.picks(r, "B", 35000)

    def test_section_c(self):
        """Section C still allows 15,000 of a public pension when military pay uses up the limit."""
        r = single(0, born="1963-05-05")
        r["retirement_income"] = [pension(20000, "public", exempt=True), pension(70000, "military")]
        self.picks(r, "C", 15000)

    def test_section_d_limits(self):
        for born, amount in (("1959-01-02", 49423), ("1966-12-31", 49423), ("1967-01-01", 0)):
            r = single(0, born=born)
            r["retirement_income"] = [pension(80000, ira=born == "1959-01-02")]
            self.picks(r, "D" if amount else "", amount)
        r = pair(born=("1960-05-05", "1970-05-05"))
        r["retirement_income"] = [pension(120000, owner="spouse")]
        self.picks(r, "D", 98846)

    def test_older_spouse_decides(self):
        r = pair(born=("1944-05-05", "1970-05-05"))
        r["retirement_income"] = [pension(150000, owner="spouse")]
        self.picks(r, "A", 131794)

    def test_widow_uses_the_late_spouses_year(self):
        """Late spouse born 1964 opens Section D for someone born in 1970. Without a claim on their last joint return, nothing does."""
        r = single(0, born="1970-05-05", late_spouse=late("1964-05-05"))
        r["retirement_income"] = [pension(30000, code="4", michigan_from_late_spouse=True)]
        self.picks(r, "D", 30000)
        r["michigan"]["late_spouse"]["claimed_on_last_joint_return"] = False
        self.stops(r, "survivor")

    def test_widow_of_someone_born_1950_who_died_before_67(self):
        r = single(0, born="1970-05-05", late_spouse=late("1950-05-05", "2015-05-05"))
        r["retirement_income"] = [pension(30000)]
        self.picks(r, "D", 30000)
        r["retirement_income"].append(pension(65000, "military"))
        r["retirement_income"][0].update(michigan_kind="public", michigan_ssa_exempt=False)
        self.picks(r, "B", 20000)

    def test_late_spouse_has_to_be_answered(self):
        r = single(30000)
        del r["michigan"]["late_spouse"]
        self.missing(r, "late_spouse")
        self.missing(single(30000, late_spouse=late("1950-01-01", "2025-02-02")), "2025")

    def test_not_qualifying(self):
        r = single(0, born="1961-01-31")
        r["retirement_income"] = [pension(20000, "not_qualifying")]
        self.picks(r, "", 0)
        r["retirement_income"][0]["michigan_kind"] = "pension"
        self.missing(r, "michigan_kind")

    def test_investment_income(self):
        """Treasury's own answer: 14,688 less a 5,000 pension is 9,688."""
        r = single(0, born="1943-05-05")
        r["interest"] = [{"payer": "Bank", "amount": 12000, "us_treasury": 0}]
        r["retirement_income"] = [pension(5000)]
        self.lines(r, "S", _27=5000, _28=9688)
        r["retirement_income"] = [pension(8000)]
        self.lines(r, "S", _27=8000, _28=6688)
        r["interest"][0]["us_treasury"] = 11000
        r["retirement_income"] = []
        self.lines(r, "S", _10=11000, _28=1000)

    def test_widow_keeps_both(self):
        """Lines 25 and 28 together, for the unremarried widow of someone born before 1946 who died at 65 or older."""
        r = single(20000, born="1948-05-05", late_spouse=late("1942-05-05", claimed=False))
        r["interest"] = [{"payer": "Bank", "amount": 16000, "us_treasury": 0}]
        self.lines(r, "S", _25=20000, _28=14688)
        r["michigan"]["late_spouse"]["death_date"] = "2005-05-05"
        self.lines(r, "S", _25=20000, _28=0)

    def test_widow_compares_the_whole_schedule(self):
        """Booklet page 17: a retirement deduction on line 27 uses up line 28's limit, and the standard deduction on line 26 doesn't."""
        r = single(0, born="1957-05-05", late_spouse=late("1942-05-05", claimed=False))
        r["interest"] = [{"payer": "Bank", "amount": 12000, "us_treasury": 0}]
        r["retirement_income"] = [pension(16000)]
        self.lines(r, "S", _26=14200, _27=0, _28=12000)         # 26,200, not 16,000
        r["interest"] = []
        self.lines(r, "S", _26=0, _27=16000, _28=0)

    def test_the_form_lists_each_payer(self):
        r = single(0, born="1960-05-05")
        r["retirement_income"] = [pension(1000 + i, payer=f"Plan {i}") for i in range(10)] + [pension(5, payer="Plan 0")]
        s = michigan(r)["sheets"]
        self.assertEqual(s["Form 4884"]["Row 1, F"][1], 1005)
        self.assertEqual([s["Form 4973"][f"Row {i}, F"][1] for i in (1, 2)], [1008, 1009])


class PropertyTax(Michigan):
    def test_general(self):
        """3,000 - 3.2% of 40,000 (1,280) = 1,720, and 60% is 1,032."""
        self.lines(single(40000, property_tax_credit=credit([home(3000)])), "H", _10=3000, _13=3000, _33=40000, _34=1280, _35=1720, _41=1032, _42=1032, _43=100, _44=1032)

    def test_renter(self):
        """1,200 x 12 x 23% = 3,312. Minus 1,280 is 2,032, and 60% is 1,219.20."""
        self.lines(single(40000, property_tax_credit=credit(rentals=[rental(1200)])), "H", _11=14400, _12=3312, _35=2032, _44=1219)

    def test_limits(self):
        self.lines(single(20000, property_tax_credit=credit([home(9000)])), "L", _26=1900)
        for r in (single(71501, property_tax_credit=credit([home(9000)])), single(40000, property_tax_credit=credit([home(9000, value=165401)]))):
            self.assertNotIn("MI-1040CR", michigan(r)["sheets"])
        self.assertIn("MI-1040CR", michigan(single(40000, property_tax_credit=credit([home(9000, value=165400)])))["sheets"])

    def test_phase_out_table(self):
        """Every row of Table B."""
        for thr, percent in ((62500, 100), (62501, 90), (63500, 90), (63501, 80), (64501, 70), (65501, 60), (66501, 50), (67501, 40), (68501, 30), (69501, 20), (70501, 10), (71500, 10)):
            self.lines(single(thr, property_tax_credit=credit([home(9000)])), "H", _42=1900, _43=percent, _44=19 * percent)

    def test_senior_table(self):
        """Every row of Table A."""
        from states.base import up_to
        rows = DATA["property_tax_credit"]["senior_percent"]
        for thr, percent in ((0, 100), (21000, 100), (21001, 96), (22001, 92), (23001, 88), (24001, 84), (25001, 80), (26001, 76), (27001, 72), (28001, 68), (29001, 64), (30000, 64), (30001, 60), (71500, 60)):
            self.assertEqual(up_to(rows, thr, rows[-1][1]), percent, thr)

    def test_low_income_table(self):
        """Table 2: a senior with 3,500 loses 1% of it (35), while everyone else loses 3.2% (112)."""
        self.lines(single(3500, born="1961-01-01", property_tax_credit=credit([home(1000)])), "H", _34=35, _38=965)
        self.lines(single(3500, born="1961-01-02", property_tax_credit=credit([home(1000)])), "H", _34=112, _41=533)
        self.lines(single(3000, property_tax_credit=credit([home(1000)]), special_exemptions={"taxpayer": "deaf"}), "H", _34=0, _39=1000)

    def test_senior_renter(self):
        """THR 22,500, rent 9,000: 23% is 2,070, minus 720 is 1,350, x 92% is 1,242. The other way gives 9,000 - 9,000 = 0."""
        self.lines(single(22500, born="1955-05-05", property_tax_credit=credit(rentals=[rental(750)], rent_before_moving=0)), "H", _38=1242, _44=1242)

    def test_senior_renter_with_the_alternate_credit(self):
        """THR 15,000, rent 7,400: 1,702 - 480 = 1,222. Rent above 40% of THR is 1,400, so that's the credit."""
        r = single(15000, born="1955-05-05", property_tax_credit=credit(rentals=[rental(740, 10)], rent_before_moving=0))
        self.lines(r, "H", _42=1222, _44=1400)
        r["michigan"]["property_tax_credit"]["rent_before_moving"] = 500      # 500 x 12 = 6,000, exactly 40%
        self.lines(r, "H", _44=1222)
        del r["michigan"]["property_tax_credit"]["rent_before_moving"]
        self.missing(r, "rent_before_moving")

    def test_moved_between_homes(self):
        """150 days is 41.10% of 3,000 = 1,233, and 215 days is 58.90% of 2,400 = 1,413.60."""
        r = single(40000, property_tax_credit=credit([home(3000, days=150), home(2400, days=215, end=False)]))
        self.lines(r, "H", _10=2647, _50A=1233, _50B=1414, _51=2647)

    def test_booklet_day_count(self):
        """The booklet's Karl and Cathy: 275 days of 1,860 is 1,401."""
        r = single(40000, property_tax_credit=credit([home(1860, days=275)]))
        self.lines(r, "H", _50A=1401)

    def test_a_home_worth_too_much_is_left_out(self):
        r = single(40000, property_tax_credit=credit([home(9000, days=150, value=200000), home(6000, days=215, end=False)]))
        self.lines(r, "H", _9=90000, _10=3534, _50A=0)

    def test_other_housing(self):
        """A mobile home lot has $3 a month of property tax. Service fee housing counts 10% of the rent."""
        self.lines(single(20000, property_tax_credit=credit(rentals=[rental(400, kind="mobile_home_lot")])), "H", _10=36, _11=4764, _12=1096, _53=4764)
        self.lines(single(20000, property_tax_credit=credit(rentals=[rental(600, kind="service_fee")])), "H", _10=720, _11=0, _55=7200, _56=720)
        self.lines(single(20000, property_tax_credit=credit(rentals=[rental(600, 5), rental(300, 7, "subsidized")])), "H", _11=5100, _53=3000, _55=2100)

    def test_public_assistance(self):
        """5,000 of 20,000 came from MDHHS, so 75% of the credit is left. 1,500 - 640 = 860, x 60% = 516, x 75% = 387."""
        self.lines(single(15000, property_tax_credit=credit([home(1500)], other={"public_assistance": 5000})), "H", _27=5000, _33=20000, _41=516, _42=387)

    def test_all_resources(self):
        """Capital losses count down to -3,000, a state refund doesn't count, and Social Security counts in full, less Medicare."""
        r = single(20000, born="1955-05-05", property_tax_credit=credit([home(3000)], other={"child_support": 100, "gifts": 700, "disability_compensation": 40, "other": 60}, medicare_premiums=2220, health_premiums=900))
        r["ssa_1099"] = [{"owner": "taxpayer", "box5": 18000, "includes_earlier_years": False, "michigan_railroad": False}]
        r["tax_exempt_interest"] = [{"payer": "M", "amount": 30, "private_activity": 0, "michigan_exempt": 30}]
        r["interest"] = [{"payer": "Bank", "amount": 70, "us_treasury": 0}]
        r["sales"] = [{"broker": "B", "term": "long", "proceeds": 100, "cost": 9100, "on_1099b": True, "basis_reported_to_irs": True}]
        self.lines(r, "H", _14=20000, _15=100, _19=-3000, _21=15780, _22=100, _24=400, _25=60, _26=40, _28=33480, _31=900, _33=32580)

    def test_stops(self):
        self.stops(single(40000, property_tax_credit=credit([home(3000)], needs_another_form=True)), "MI-1040CR-2")
        r = single(40000, property_tax_credit=credit([home(3000)]))
        r["taxpayer"]["blind"] = True
        self.stops(r, "blind")
        self.missing(single(40000, property_tax_credit=credit([home(3000)], rentals=[rental(900, 3)])), "days")
        r = single(40000, property_tax_credit=credit(rentals=[rental(900)]))
        del r["michigan"]["property_tax_credit"]["rentals"][0]["months"]
        self.missing(r, "months")
        for key in ("homes", "rentals", "other_income", "medicare_premiums", "health_premiums", "needs_another_form"):
            r = single(40000, property_tax_credit=credit([home(3000)]))
            del r["michigan"]["property_tax_credit"][key]
            self.missing(r, key)


class Packet(Michigan):
    def pages(self, r):
        x = everything(r)
        private = prepare.clean_private({"taxpayer_ssn": "000-12-3456", **({"spouse_ssn": "000-98-7654"} if "spouse" in r else {})}, x["federal"]["deps"])
        pdf = packet.build(r, x, private, lambda key: Path("/nowhere"), date(2026, 3, 1))
        out = [" ".join(p.extract_text().split()) for p in PdfReader(BytesIO(pdf)).pages]
        return out[next(i for i, t in enumerate(out) if "How to file your Michigan return" in t):]

    def test_pages(self):
        r = pair(50000, 20000, born=("1950-05-05", "1952-05-05"), special_exemptions={"spouse": "deaf"}, property_tax_credit=credit(rentals=[rental(1500)], rent_before_moving=0))
        r["retirement_income"] = [pension(1000, michigan_withheld=40)]
        text = " ".join(self.pages(r))
        for words in ("Lansing, MI 48929", "State of Michigan", "7b", "33020", "Schedule W", "city", "MI-1040CR"):
            self.assertIn(words, text)
        self.assertNotIn("000-12-3456", text)
        self.assertNotIn("\u2014", text)

    def test_no_answer_looks_like_a_private_number(self):
        r = single(30000, born="1955-05-05", late_spouse=late("1950-05-05"), property_tax_credit=credit([home(3000, days=100)], [rental(900, 8)], rent_before_moving=0))
        r["retirement_income"] = [pension(1000, "public", exempt=True, retired=True, michigan_from_late_spouse=False)]
        prepare.stop_if_private(r)

    def test_refund_address(self):
        self.assertIn("Lansing, MI 48956", self.pages(family())[0])

    def test_too_many_w2s(self):
        r = single(1000)
        r["w2s"] = [w2("taxpayer", f"E{i}", 1000, 10) for i in range(6)]
        self.stops(r, "Schedule W")

    def test_reciprocal_states(self):
        r = single(50000)
        r["w2s"][0]["state"] = [{"state": "OH", "wages": 50000, "tax": 900}]
        x = everything(r)
        self.assertEqual(x["states"]["MI"]["L"].get("31", 0), 0)
        self.assertTrue(any("OH" in n and "back" in n for n in x["notes"]))


if __name__ == "__main__":
    unittest.main()
