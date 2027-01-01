"""Arkansas. The expected numbers were worked out by hand from the 2025 AR1000F booklet, forms and printed tax tables."""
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
from states import STATES  # noqa: E402

DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/arkansas.json").read_text(), parse_float=D)
MAIN, ADJ, OI, GAINS, AR3, AR4, TC, CARE, TUITION, TEACHER, LOAN, IRA = ("AR1000F", "AR1000ADJ", "AR-OI", "AR1000D", "AR3", "AR4", "AR1000TC", "AR2441", "AR1075", "AR1000CE", "Student loan interest worksheet", "IRA worksheet")
PRIVATE = {"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654", "dependent_ssns": ["000-11-2222", "000-11-3333", "000-11-4444", "000-11-5555"], "employer_ids": ["00-1234567", "00-7654321"]}


def family(**arkansas):
    r = json.loads((ROOT / "examples/states/ar.json").read_text())
    r["arkansas"].update(arkansas)
    return r


def w2(owner, employer, wages, tax=0, state="AR", **more):
    base = min(wages, 176100)
    return {"owner": owner, "employer": employer, "box1": wages, "box2": 0, "box3": base, "box4": round(base * .062, 2), "box5": wages,
            "box6": round(wages * .0145 + max(0, wages - 200000) * .009, 2), "state": [{"state": state, "wages": wages, "tax": tax}], **more}


def pair(a=0, b=0, births=(), **arkansas):
    """A couple with wages of a and b, and no gifts or interest."""
    r = family(political_contributions={}, other_untaxed_income=0, filed_in_time=True)
    r["arkansas"].update(arkansas)
    kid = r["dependents"][0]
    r.update(dependents=[dict(kid, first=n, birth_date=d) for n, d in zip(("Ana", "Leo", "Rosa", "Max"), births)], interest=[], qbi_loss_carryforward=0, itemized_deductions={},
             w2s=[w2("taxpayer", "Example Books", a)] * bool(a) + [w2("spouse", "Sample Diner", b)] * bool(b))
    return r


def parent(births=(), wages=0, status="hoh", **arkansas):
    r = pair(wages, births=births, **arkansas)
    del r["spouse"]
    r["filing_status"] = status
    if status == "qss":
        r["spouse_death_year"] = 2024
    return r


def single(wages=0, tax=0, **arkansas):
    r = parent([], wages, "single", **arkansas)
    if wages:
        r["w2s"][0]["state"][0]["tax"] = tax
    return r


def everything(r):
    x = engine.compute(copy.deepcopy(r))
    if x["state_stops"]:
        raise AssertionError(x["state_stops"])
    return x


def arkansas(r):
    return everything(r)["states"]["AR"]


def sheet(r, form, *keys):
    S = arkansas(r)["V"].get(form) or {}
    return [S.get(k, 0) for k in keys]


def lines(r, *keys):
    return sheet(r, MAIN, *keys)


def notes(r):
    return " ".join(everything(r)["notes"])


def born(r, day, *people):
    for who in people or ("taxpayer",):
        r[who]["birth_date"] = day
    return r


def older(r, *people):
    return born(r, "1950-04-12", *people)


def pension(r, amount, owner="taxpayer", kind="employer", code="7", **more):
    r["retirement_income"].append({"payer": "Example Pension", "owner": owner, "kind": "pension", "code": code, "box1": amount, "box2a": amount, "federal_withheld": 0, "arkansas_kind": kind, **more})
    return r


def ira(r, amount, owner="taxpayer", code="7", **more):
    r["retirement_income"].append({"payer": "Example IRA", "owner": owner, "kind": "ira", "code": code, "box1": amount, "nondeductible_contributions": False, "converted_to_roth": False, "federal_withheld": 0, **more})
    return r


def sale(r, term, gain, owner="taxpayer"):
    r["sales"].append({"broker": "Example Brokerage", "owner": owner, "term": term, "proceeds": 50000 + gain, "cost": 50000, "on_1099b": True, "basis_reported_to_irs": True})
    return r


def business(r, owner, gross, expenses=0):
    x = json.loads((ROOT / "examples/reseller.json").read_text())["businesses"][0]
    x.update(owner=owner, what="Bookkeeping", gross_receipts=gross, returns=0, expenses={"supplies": expenses} if expenses else {}, other_expenses=[], inventory=None, vehicle=None, home_office=None)
    r["businesses"].append({k: v for k, v in x.items() if v is not None})
    return r


def care(r, *costs, who=("dependent 1", "dependent 2")):
    r["care"] = {"providers": [{"name": "Little Sample Preschool", "address": "88 Example Road, Little Rock, AR 72201", "household_employee": False, "relative_who_cannot_count": False, "paid": sum(costs)}],
                 "people": [{"who": w, "expenses": c, "cannot_care_for_self": False} for w, c in zip(who, costs)]}
    r["arkansas"].setdefault("early_childhood_care", {})
    return r


HOUSE = {"medical_expenses": 9000, "real_estate_tax": 3000, "personal_property_tax": 500, "mortgage_interest": 8000, "mortgage_within_limits": True, "charity_cash": 1000}


class Case(unittest.TestCase):
    def stops(self, r, *words):
        said = engine.compute(copy.deepcopy(r))["state_stops"].get("AR", "")
        for word in words or ("",):
            self.assertIn(word, said)
        self.assertTrue(said)

    def asks(self, r, *words):
        with self.assertRaises(engine.InputError) as e:
            engine.compute(copy.deepcopy(r))
        for word in words:
            self.assertIn(word, str(e.exception))


class Tables(Case):
    def test_rows_join_up(self):
        """950 rows: 0 to 5,100, then each hundred to 100,001. The low income tables end where the booklet says."""
        rows = DATA["tax_table"]["rows"]
        self.assertEqual((len(rows), rows[0], rows[1], rows[-1]), (950, [5100, 0], [5200, 0], [100001, 3809]))
        self.assertTrue(all(b[0] - a[0] in (100, 101) and b[1] >= a[1] for a, b in zip(rows, rows[1:])))
        ends = {k: (len(v), v[0], v[1], v[-1]) for k, v in DATA["low_income_table"].items()}
        self.assertEqual(ends, {"single": (30, [14643, 0], [14700, 29], [17500, 222]), "head_1": (46, [20820, 0], [20900, 67], [25300, 481]), "head_2": (43, [24818, 0], [24900, 94], [29000, 603]),
                                "joint_1": (45, [24695, 0], [24700, 77], [29000, 524]), "joint_2": (65, [29722, 0], [29800, 111], [36100, 790])})

    def test_regular_table_edges(self):
        """Printed rows: "as much as" the left number, "but less than" the right one."""
        from states.ar import tax_on
        for income, tax in ((0, 0), (5099, 0), (5599, 0), (5600, 1), (17499, 305), (17500, 309), (74899, 2499), (74900, 2503), (75000, 2503), (75001, 2507), (94700, 3271), (94701, 3296), (97900, 3727), (97901, 3731), (100000, 3809)):
            self.assertEqual(tax_on(income, DATA), tax, income)

    def test_over_100000(self):
        """$3,809 + 3.9% of the excess over $100,000. 7,530 x 3.9% is 293.67."""
        from states.ar import tax_on
        self.assertEqual([tax_on(n, DATA) for n in (100001, 100013, 107530, 200000)], [3809, 3810, 4103, 7709])


class Tax(Case):
    def test_single(self):
        """40,000 - 2,470 is 37,530, and the table says 1,044. One $29 credit."""
        self.assertEqual(lines(single(40000), "8A", "23A", "25A", "27A", "28A", "29A", "30", "33", "34", "36", "38", "51"), [40000, 40000, 40000, 2470, 37530, 1044, 1044, 1044, 29, 0, 1015, 1015])

    def test_over_the_table(self):
        self.assertEqual(lines(single(110000), "28A", "29A", "38"), [107530, 4103, 4074])

    def test_additional_credit(self):
        """17,530 of taxable income is under 26,500, so $60. At 27,530 it's $5."""
        self.assertEqual(lines(single(20000), "29A", "34", "36", "38"), [309, 29, 60, 220])
        self.assertEqual(lines(single(30000), "29A", "34", "36", "38"), [654, 29, 5, 620])
        self.assertEqual(sheet(single(30000), TC, "6", "9"), [5, 5])

    def test_late_returns_lose_the_additional_credit(self):
        """Booklet pages 6 and 21: it's only for a return filed on time. 22,530 is 425 with no credit but the $29."""
        r = single(25000, 600)
        on_time = lines(r, "36", "38")
        self.assertEqual(on_time, [60, lines(dict(r, arkansas=dict(r["arkansas"], filed_in_time=False)), "38")[0] - 60])
        r["arkansas"]["filed_in_time"] = False
        self.assertEqual(lines(r, "36"), [0])
        self.assertIn("on time", notes(r))
        del r["arkansas"]["filed_in_time"]
        self.asks(r, "filed_in_time")
        r = single(60000)
        del r["arkansas"]["filed_in_time"]
        self.assertEqual(lines(r, "36"), [0])            # no credit at stake, so no question

    def test_late_couples(self):
        """25,000 each and two children: 842 late, and 722 on time."""
        r = pair(25000, 25000, births=["2015-02-01", "2017-02-01"])
        self.assertEqual(lines(r, "38"), [722])
        r["arkansas"]["filed_in_time"] = False
        self.assertEqual(lines(r, "38"), [842])

    def test_low_income_table(self):
        """15,000: 47 from the low income table, or 153 on 12,530. Credits are 89."""
        r = single(15000)
        self.assertEqual(lines(r, "27A", "28A", "29A", "38"), [0, 15000, 47, 0])
        self.assertTrue(arkansas(r)["low"])
        self.assertEqual(lines(dict(r, arkansas=dict(r["arkansas"], other_untaxed_income=3000)), "27A", "29A", "38"), [2470, 153, 64])
        del r["arkansas"]["other_untaxed_income"]
        self.asks(r, "other_untaxed_income")

    def test_low_income_table_counts_untaxed_income(self):
        """Social Security isn't taxed, but it counts toward the table's $17,500 limit."""
        r = older(single(15000))
        r["ssa_1099"] = [{"owner": "taxpayer", "box5": 3000, "includes_earlier_years": False}]
        self.assertFalse(arkansas(r)["low"])
        r["ssa_1099"][0]["box5"] = 2500
        r["w2s"] = [w2("taxpayer", "Example Books", 15000)]
        self.assertEqual(lines(r, "38"), [0])

    def test_low_income_by_status(self):
        """One child, 22,000: 171 - 87 - 60. Two children, 28,000: 479 - 116. Surviving spouses the same."""
        for status in ("hoh", "qss"):
            self.assertEqual(lines(parent(["2015-02-01"], 22000, status), "29A", "34", "36", "38"), [171, 87, 60, 24], status)
            self.assertEqual(lines(parent(["2015-02-01", "2017-02-01"], 28000, status), "29A", "34", "36", "38"), [479, 116, 0, 363], status)
        self.assertEqual(lines(pair(29900, births=["2015-02-01", "2017-02-01"]), "29A", "34", "36", "38"), [122, 116, 0, 6])

    def test_heads_of_household_get_one_more_credit(self):
        """50,000 - 2,470 is 47,530: 1,434. Three credits with one child."""
        for status in ("hoh", "qss"):
            self.assertEqual(lines(parent(["2015-02-01"], 50000, status), "27A", "29A", "34", "38"), [2470, 1434, 87, 1347])

    def test_someone_who_can_be_claimed(self):
        """They still have the deduction and their own credit."""
        r = single(40000)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        r["arkansas"]["unclaimed_student_loan_interest"] = 0
        self.assertEqual(lines(r, "27A", "34", "38"), [2470, 29, 1015])


class Couples(Case):
    def test_separately_on_the_same_return(self):
        """Apart: 1,434 on 47,530 and 654 on 27,530, less 58 and 5. Joint: 2,507 on 75,060, less 58."""
        r = pair(50000, 30000)
        self.assertEqual(arkansas(r)["way"], "separate")
        self.assertEqual(lines(r, "8A", "8B", "27A", "27B", "28A", "28B", "29A", "29B", "30", "34", "36", "38"), [50000, 30000, 2470, 2470, 47530, 27530, 1434, 654, 2088, 58, 5, 2025])
        self.assertIn("$424", notes(r))

    def test_apart_with_the_cheaper_deduction(self):
        """50,000 and 2,000, with 4,900 of gifts: less than two standard deductions, but most of it goes to the one with the income. 96% of it leaves 45,296: 1,345, less 58 and 60."""
        r = pair(50000, 2000)
        r["itemized_deductions"] = {"charity_cash": 4900}
        st = arkansas(r)
        self.assertEqual((st["way"], lines(r, "38")), ("separate", [1227]))

    def test_joint_with_one_income(self):
        r = pair(80000)
        self.assertEqual(arkansas(r)["way"], "joint")
        self.assertEqual(lines(r, "8A", "8B", "27A", "28A", "29A", "38"), [80000, 0, 4940, 75060, 2507, 2449])

    def test_joint_doubles_the_additional_credit(self):
        """25,000 of wages: 20,060 is taxable. No owner is needed when there's no tax to save."""
        r = pair(35000, births=["2015-02-01"])
        self.assertEqual(lines(r, "28A", "36"), [30060, 0])
        r = pair(29900, other_untaxed_income=9000)
        self.assertEqual(lines(r, "28A", "29A", "36", "38"), [24960, 560, 120, 382])

    def test_owner_is_asked(self):
        r = pair(50000, 30000)
        r["interest"] = [{"payer": "Example Bank", "amount": 1000}]
        self.asks(r, "interest #1", "owner")
        r["interest"][0]["owner"] = "joint"
        self.assertEqual(lines(r, "10A", "10B"), [500, 500])

    def test_a_loss_means_joint(self):
        """Booklet page 12: if one spouse had a total negative income, they must file jointly."""
        r = pair(50000)
        business(r, "spouse", 1000, 9000)
        r["businesses"][0]["all_at_risk"] = True
        self.assertEqual((arkansas(r)["way"], lines(r, "13A", "25A")), ("joint", [-8000, 42000]))

    def test_business_belongs_to_one_spouse(self):
        r = business(pair(50000), "spouse", 30000)
        self.assertEqual(lines(r, "8A", "13A", "8B", "13B", "28B"), [50000, 0, 0, 30000, 27530])


class Retirement(Case):
    def test_pension(self):
        """20,000 - 6,000 - 2,470 is 11,530: 123. Credits are 29 for the person, 29 for age and 60."""
        r = pension(older(single()), 20000)
        self.assertEqual(lines(r, "18A gross", "18A taxable", "18A", "25A", "29A", "34", "36", "38"), [20000, 20000, 14000, 14000, 123, 58, 60, 5])

    def test_small_pension_and_the_65_special_credit(self):
        """A $500 exemption saves $20 of tax (1,064 - 1,044). The 65 Special credit is $29."""
        r = pension(older(single(40000)), 500)
        self.assertEqual(lines(r, "18A", "28A", "29A", "34", "38"), [500, 38030, 1064, 87, 977])
        self.assertIn("65 Special", notes(r))

    def test_age_for_the_credits(self):
        """65 on January 1, 2026 means born by January 1, 1961."""
        self.assertEqual([lines(born(single(40000), day), "34") for day in ("1961-01-01", "1961-01-02")], [[87], [29]])

    def test_military_retirement(self):
        """30,000 isn't taxed, and it uses up the $6,000. 10,000 - 2,470 is 7,530: 39."""
        r = ira(pension(older(single()), 30000, kind="military"), 10000)
        self.assertEqual(lines(r, "17A", "18A gross", "18A taxable", "18A", "28A", "29A", "34"), [30000, 10000, 10000, 10000, 7530, 39, 87])

    def test_small_military_retirement(self):
        """4,000 of military pay leaves 2,000 of the $6,000. 38,000 - 2,470 is 35,530: 966."""
        r = ira(pension(older(single(30000)), 4000, kind="military"), 10000)
        self.assertEqual(lines(r, "17A", "18A", "28A", "29A", "34", "38"), [4000, 8000, 35530, 966, 58, 908])

    def test_early_ira_money(self):
        """No exemption under 59 and a half, and 10% of the federal extra tax: 10,000 x 10% x 10%."""
        r = ira(born(single(30000), "1975-04-12"), 10000, code="1", early_exception=False)
        self.assertEqual(lines(r, "16A", "18A", "29A", "32", "33", "38"), [10000, 0, 1044, 100, 1144, 1115])
        r = ira(born(single(30000), "1975-04-12"), 10000, code="2")
        self.assertEqual(lines(r, "16A", "32"), [10000, 0])

    def test_early_pension_money(self):
        """A plan at work has the exemption at any age. 34,000 - 2,470 is 31,530: 810."""
        r = pension(born(single(30000), "1975-04-12"), 10000, code="1", early_exception=False)
        self.assertEqual(lines(r, "16A", "18A", "29A", "32", "38"), [0, 4000, 810, 100, 881])

    def test_each_spouse_has_the_exemption(self):
        """24,000 - 2,470 is 21,530: 445. 20,000 - 2,470 is 17,530: 309. Credits are 116 and 120."""
        r = pension(pension(older(pair(), "taxpayer", "spouse"), 30000), 26000, "spouse")
        self.assertEqual(lines(r, "18A", "18B", "29A", "29B", "34", "36", "38"), [24000, 20000, 445, 309, 116, 120, 518])

    def test_one_exemption_for_all_plans(self):
        r = ira(pension(older(single(40000)), 4000), 5000)
        self.assertEqual(lines(r, "18A taxable", "18A"), [9000, 3000])

    def test_inherited(self):
        r = ira(born(single(30000), "1975-04-12"), 10000, code="4")
        self.asks(r, "inherited_from_spouse")
        r["retirement_income"][0]["inherited_from_spouse"] = True
        self.assertEqual(lines(r, "16A", "18A"), [0, 4000])
        r["retirement_income"][0]["inherited_from_spouse"] = False
        self.assertEqual(lines(r, "16A", "18A"), [10000, 0])
        self.assertIn("inherited", notes(r))

    def test_kinds(self):
        """An annuity bought privately has no exemption. Railroad retirement isn't taxed at all."""
        self.assertEqual(lines(pension(older(single(30000)), 10000, kind="annuity"), "16A", "18A", "34"), [10000, 0, 87])
        r = pension(older(single(30000)), 10000, kind="railroad")
        self.assertEqual(lines(r, "16A", "18A", "25A"), [0, 0, 30000])
        self.assertEqual(sheet(r, AR4, "III railroad", "III total"), [10000, 10000])
        self.asks(pension(older(single(30000)), 10000, kind=None), "arkansas_kind")

    def test_social_security_is_not_taxed(self):
        r = older(single(20000))
        r["ssa_1099"] = [{"owner": "taxpayer", "box5": 20000, "includes_earlier_years": False}]
        self.assertEqual(lines(r, "25A", "29A", "34", "38"), [20000, 309, 87, 162])
        self.assertEqual(sheet(r, AR4, "III social security", "III total"), [20000, 20000])


class Income(Case):
    def test_long_term_gain(self):
        """Half of 10,000 is taxed. 45,000 - 2,470 is 42,530: 1,239."""
        r = sale(single(40000), "long", 10000)
        self.assertEqual(sheet(r, GAINS, "1", "3A", "7aA", "7bA", "8A", "12A"), [10000, 10000, 10000, 10000, 5000, 5000])
        self.assertEqual(lines(r, "14A", "28A", "29A"), [5000, 42530, 1239])

    def test_short_loss_comes_off_before_the_half(self):
        r = sale(sale(single(40000), "long", 10000), "short", -4000)
        self.assertEqual(sheet(r, GAINS, "4", "6A", "7aA", "8A", "12A"), [-4000, -4000, 6000, 3000, 3000])

    def test_long_loss_against_a_short_gain(self):
        r = sale(sale(single(40000), "long", -8000), "short", 2000)
        self.assertEqual(sheet(r, GAINS, "3A", "7aA", "8A", "9", "11A", "12A"), [-8000, -8000, -8000, 2000, 2000, -3000])
        self.assertIn("$3,000", notes(r))

    def test_fund_distributions(self):
        r = single(40000)
        r["dividends"] = [{"payer": "Example Fund", "ordinary": 100, "qualified": 0, "capital_gain_distributions": 501}]
        r["arkansas"]["us_government_dividends"] = 0
        self.assertEqual(lines(r, "11A", "14A"), [100, 251])

    def test_ten_million(self):
        from states.ar import taxable_gain
        self.assertEqual(taxable_gain(D(12000000), D(0), 3000, DATA)["12"], 5000000)

    def test_loss_limit_is_1500_each(self):
        """28,500 - 2,470 is 26,030: 598, and 1,434 on 47,530. Less 58 and 60."""
        r = sale(pair(50000, 30000), "long", -8000, "spouse")
        self.assertEqual(lines(r, "14A", "14B", "29B", "36", "38"), [0, -1500, 598, 60, 1914])

    def test_loss_carryover(self):
        r = single(40000)
        r["capital_loss_carryover"] = {"short": 0, "long": 2000}
        self.asks(r, "loss_carryover_same")
        r["arkansas"]["loss_carryover_same"] = True
        self.assertEqual(lines(r, "14A"), [-2000])
        r["arkansas"]["loss_carryover_same"] = False
        self.stops(r, "carryover")

    def test_business_has_no_half_of_self_employment_tax(self):
        """30,000 - 2,470 is 27,530: 654."""
        r = business(single(), "taxpayer", 30000)
        self.assertEqual(lines(r, "13A", "24A", "25A", "29A"), [30000, 0, 30000, 654])

    def test_interest(self):
        """US interest and Arkansas bonds aren't taxed. Other states' bonds are."""
        r = single(40000)
        r["interest"] = [{"payer": "Example Bank", "amount": 1600, "us_treasury": 200}]
        r["tax_exempt_interest"] = [{"payer": "Example Bond Fund", "amount": 500, "private_activity": 0, "arkansas_exempt": 100}]
        self.assertEqual(lines(r, "10A"), [1800])
        self.assertEqual(sheet(r, AR4, "I totalA", "III other", "III total"), [1800, 300, 300])

    def test_fund_interest_from_the_us(self):
        r = pair(50000, 30000)
        r["dividends"] = [{"payer": "Example Fund", "owner": "taxpayer", "ordinary": 1000, "qualified": 0}, {"payer": "Sample Fund", "owner": "spouse", "ordinary": 900, "qualified": 0}]
        self.asks(r, "us_government_dividends")
        r["arkansas"]["us_government_dividends"] = 300
        self.asks(r, "us_government_dividends_spouse")
        r["arkansas"]["us_government_dividends_spouse"] = 200
        self.assertEqual(lines(r, "11A", "11B"), [900, 700])

    def test_other_income(self):
        """Money from an HSA that wasn't for medical care, and crypto rewards."""
        r = single(40000)
        r["hsa"] = [{"owner": "taxpayer", "coverage_by_month": ["self"] * 12, "contributions": 2000, "distributions": 1000, "medical_expenses": 400, "failed_testing_period": False, "funded_from_ira": False, "disabled": False}]
        r["digital_income"], r["digital_assets"] = [{"source": "Staking", "amount": 250}], True
        self.assertEqual(sheet(r, OI, "2A", "10A", "11A", "20A"), [600, 250, 850, 850])
        self.assertEqual(sheet(r, ADJ, "5A", "19A"), [2000, 2000])
        self.assertEqual(lines(r, "22A", "24A", "25A"), [850, 2000, 38850])

    def test_active_duty_pay(self):
        """10,000 of 40,000 isn't taxed: 30,000 - 2,470 is 27,530."""
        r = single(40000, military_pay={"taxpayer": 10000})
        self.assertEqual(lines(r, "8A", "9A", "29A"), [30000, 10000, 654])
        self.asks(single(5000, military_pay={"taxpayer": 10000}), "military_pay")

    def test_giving_up_an_exclusion_for_the_low_income_table(self):
        """HOH, one child, 20,800 of wages with 500 of it active duty: 0 on the table. Regular: 319 on 17,830, less 147."""
        r = parent(["2015-02-01"], 20800, military_pay={"taxpayer": 500})
        self.assertEqual(lines(r, "8A", "9A", "29A", "38"), [20800, 0, 0, 0])

    def test_unemployment(self):
        r = single(30000)
        r["unemployment"] = [{"owner": "taxpayer", "amount": 5000, "repaid": 0, "arkansas_withheld": 150}]
        self.assertEqual(lines(r, "21A", "25A", "39B"), [5000, 35000, 150])

    def test_taxable_care_benefits(self):
        """5,000 from the job and 3,000 of costs: 2,000 is taxed."""
        r = care(family(), 3000, who=("dependent 1",))
        r["w2s"][0]["box10"] = 5000
        r["care"]["benefits"] = {"carried_in": 0, "forfeited": 0, "expenses_incurred": 3000}
        self.assertEqual(lines(r, "8A", "8B", "35"), [38000, 24000, 0])
        self.assertEqual(sheet(r, CARE, "11", "14", "24", "25"), [5000, 5000, 3000, 2000])


class Adjustments(Case):
    def test_student_loans(self):
        """90,000 is 5,000 over 85,000: a third of 2,500 is lost. 88,333 - 2,470 is 85,863: 2,928."""
        r = single(90000)
        r["adjustments"] = {"student_loan_interest": 3000}
        self.assertEqual(lines(r, "24A", "28A", "29A"), [1667, 85863, 2928])
        self.assertEqual(sheet(r, LOAN, "2", "3", "5", "7", "9", "10"), [2500, 90000, 90000, 5000, 833, 1667])

    def test_student_loans_of_a_couple(self):
        r = pair(50000, 30000)
        r["adjustments"] = {"student_loan_interest": 1000}
        self.asks(r, "student_loan_owner")
        r["arkansas"]["student_loan_owner"] = "spouse"
        self.assertEqual(lines(r, "24A", "24B"), [0, 1000])

    def test_student_loans_of_someone_nobody_claimed(self):
        """The federal form asks if they can be claimed. Arkansas asks if they were."""
        r = single(40000)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.asks(r, "unclaimed_student_loan_interest")
        r["arkansas"]["unclaimed_student_loan_interest"] = 700
        self.assertEqual(lines(r, "24A"), [700])

    def test_ira(self):
        r = single(40000)
        r["adjustments"] = {"ira": {"taxpayer": {"traditional": 7000, "roth": 0, "covered_by_work_plan": True}}}
        r["retirement_savings"] = {"taxpayer": {"full_time_student": False, "distributions": 0}}
        self.assertEqual(lines(r, "24A"), [7000])

    def test_ira_limit_uses_arkansas_income(self):
        """81,000 here, with nothing off for self-employment tax. (89,000 - 81,000) / 10,000 x 7,000 is 5,600."""
        r = business(single(40000), "taxpayer", 41000)
        r["adjustments"] = {"ira": {"taxpayer": {"traditional": 7000, "roth": 0, "covered_by_work_plan": True}}}
        r["retirement_savings"] = {"taxpayer": {"full_time_student": False, "distributions": 0}}
        self.assertEqual(lines(r, "24A", "28A", "29A"), [5600, 72930, 2425])
        self.assertIn("$1,400", notes(r))

    def test_ira_limit_rounds_up(self):
        """(89,000 - 80,994) / 10,000 x 7,000 is 5,604.20. It goes up to the next 10 (Publication 590-A)."""
        r = business(single(40000), "taxpayer", 40994)
        r["adjustments"] = {"ira": {"taxpayer": {"traditional": 7000, "roth": 0, "covered_by_work_plan": True}}}
        r["retirement_savings"] = {"taxpayer": {"full_time_student": False, "distributions": 0}}
        self.assertEqual(lines(r, "24A"), [5610])

    def test_college_savings(self):
        """5,000 for an Arkansas plan, 3,000 for another state's, 7,500 rolled in."""
        r = single(40000, tuition_savings={"taxpayer": {"arkansas_plan": 6000, "other_state_plan": 4000, "rolled_into_arkansas": 9000}})
        self.assertEqual(sheet(r, ADJ, "2A", "19A"), [15500, 15500])
        self.assertIn("$1,000", notes(r))

    def test_the_rest(self):
        r = single(60000, able_contributions={"taxpayer": 5500}, moving_expenses={"taxpayer": 1200}, disabled_people=2)
        self.assertEqual(sheet(r, ADJ, "8A", "13A", "18A", "19A"), [1200, 1000, 5000, 7200])

    def test_teachers(self):
        """The limit went from $500 to $1,000 for 2025 (Act 878 of 2025)."""
        r = pair(50000, 30000, teacher_expenses={"taxpayer": {"books": 700, "supplies": 600}, "spouse": {"food": 250}})
        self.assertEqual(sheet(r, TEACHER, "1A", "2A", "7A", "5B", "7B"), [700, 600, 1000, 250, 250])
        self.assertEqual(sheet(r, ADJ, "17A", "17B"), [1000, 250])
        self.asks(single(40000, teacher_expenses={"taxpayer": 500}), "teacher_expenses")


class Itemized(Case):
    def test_lines(self):
        """9,000 - 10% of 60,000 is 3,000. With 3,500 of tax, 8,000 of interest and 1,000 of gifts it's 15,500."""
        r = single(60000)
        r["itemized_deductions"] = dict(HOUSE)
        self.assertEqual(sheet(r, AR3, "1", "2", "3", "4", "5", "6", "7", "8", "12", "13", "17", "30"), [9000, 60000, 6000, 3000, 3000, 500, 3500, 8000, 8000, 1000, 1000, 15500])
        self.assertEqual(lines(r, "27A", "28A", "29A", "38"), [15500, 44500, 1317, 1288])

    def test_split_between_spouses(self):
        """50,000 of 80,000 is 62.5%, so 63%. 63% of 13,500 is 8,505. 1,197 on 41,495 and 564 on 25,005."""
        r = pair(50000, 30000)
        r["itemized_deductions"] = dict(HOUSE)
        self.assertEqual(sheet(r, AR3, "4", "30", "31A", "31B", "32", "34", "35"), [1000, 13500, 50000, 30000, 80000, 8505, 4995])
        self.assertEqual(lines(r, "27A", "27B", "29A", "29B", "36", "38"), [8505, 4995, 1197, 564, 60, 1643])

    def test_tuition(self):
        """Half of 12,000 is over the $5,191 limit. Half of 4,000 isn't over $2,646. Half of 5,000 is over $1,635."""
        def paid(*rows):
            return single(60000, college_tuition=[{"student": "taxpayer", "school": "Example College", "kind": kind, "tuition": n} for kind, n in rows])
        self.assertEqual(sheet(paid(("four_year", 12000)), AR3, "19", "30"), [5191, 5191])
        self.assertEqual(lines(paid(("four_year", 12000)), "28A", "29A"), [54809, 1719])
        self.assertEqual(sheet(paid(("two_year", 4000), ("technical", 5000)), TUITION, "2 1", "3 1", "4 1", "5 1", "5 2"), [4000, 2000, 2646, 2000, 1635])
        self.asks(paid(("college", 100)), "kind")

    def test_work_costs(self):
        """2,500 less 2% of 60,000 is 1,300. A volunteer firefighter has up to $1,000."""
        r = single(60000, more_itemized_deductions={"work_costs": 1500, "other_costs": [{"what": "Tax software", "amount": 1000}], "volunteer_firefighter": {"taxpayer": 1400}})
        r["itemized_deductions"] = {"mortgage_interest": 5000, "mortgage_within_limits": True}
        self.assertEqual(sheet(r, AR3, "20", "21", "22", "24", "25", "26", "29", "30"), [1500, 1000, 2500, 1200, 1300, 1000, 1000, 7300])
        self.assertEqual(lines(r, "29A"), [1637])

    def test_gifts_over_the_limit(self):
        """60% of 20,000 of Arkansas income is 12,000. The pension of 45,000 is in federal income, but it's from the military. 8,000 is left: 59 on the table, less 89."""
        r = pension(born(single(20000), "1975-04-12"), 45000, kind="military")
        r["itemized_deductions"] = {"charity_cash": 13000}
        self.asks(r, "public_charities_only")
        r["arkansas"]["public_charities_only"] = True
        self.assertEqual(sheet(r, AR3, "13", "30"), [12000, 12000])
        self.assertIn("$1,000", notes(r))
        r["arkansas"]["public_charities_only"] = False
        self.assertEqual(sheet(r, AR3, "13", "30"), [4000, 4000])

    def test_all_listed(self):
        self.asks(single(40000, all_deductions_listed=False), "all_deductions_listed", "2,470")

    def test_foreign_tax(self):
        r = single(60000)
        r["dividends"] = [{"payer": "Example Fund", "ordinary": 100, "qualified": 0, "foreign_tax_paid": 40}]
        r["itemized_deductions"], r["arkansas"]["us_government_dividends"] = dict(HOUSE), 0
        self.assertEqual(sheet(r, AR3, "6"), [540])


class Credits(Case):
    def test_example(self):
        """888 on 33,561 and 445 on 21,561, less 116 for four people, 25 for a gift to a campaign and 60. Withheld: 1,330."""
        self.assertEqual(lines(family(), "10A", "10B", "28A", "28B", "29A", "29B", "34", "36", "38", "39A", "50"), [31, 31, 33561, 21561, 888, 445, 116, 85, 1132, 1330, 198])

    def test_small_credits(self):
        r = pair(50000, 30000, births=["2015-02-01"], political_contributions={"taxpayer": 80, "spouse": 30}, developmentally_disabled={"dependent 1": True}, stillborn_children=1, deaf={"spouse": True})
        self.assertEqual(sheet(r, TC, "1", "5", "6", "7", "9"), [80, 500, 5, 500, 1085])
        self.assertEqual(lines(r, "34"), [116])

    def test_blind(self):
        r = single(40000)
        r["taxpayer"]["blind"] = True
        self.assertEqual(lines(r, "34"), [58])

    def test_child_care(self):
        """Federal income is over 43,000: 20% of 6,000 is 1,200, and Arkansas gives 20% of that."""
        r = care(family(), 3500, 3500)
        self.assertEqual(sheet(r, CARE, "3", "4", "5", "6", "7", "8", "9", "10"), [6000, 36000, 24000, 6000, 60102, ".20", 1200, 240])
        self.assertEqual(lines(r, "35", "43", "38"), [240, 0, 892])

    def test_early_childhood_credit(self):
        """3,000 of the 6,000 was at an approved school: 20% of 3,000 is 600, and 20% of that is 120. It's paid even without tax."""
        r = care(family(early_childhood_care={"cost": 3000, "certification_number": "EX-100"}), 3500, 3500)
        self.assertEqual(lines(r, "35", "43", "38", "44", "50"), [120, 120, 1012, 1450, 438])
        r["w2s"] = [w2("taxpayer", "Example Hospital", 12000), w2("spouse", "Sample Diner", 9000)]
        r["arkansas"]["other_untaxed_income"] = 0
        self.assertEqual(lines(r, "38", "43", "50"), [0, 186, 186])        # 31% of 3,000 is 930

    def test_early_childhood_is_asked(self):
        r = care(family(), 3500, 3500)
        del r["arkansas"]["early_childhood_care"]
        self.asks(r, "early_childhood_care")

    def test_payments(self):
        r = single(40000, 900, credit_from_last_year=30, extension_payment=20)
        r["estimated_payments"]["arkansas"] = 100
        self.assertEqual(lines(r, "39A", "40", "41", "44", "46", "47", "50"), [900, 130, 20, 1050, 1050, 35, 35])

    def test_underpayment_note(self):
        self.assertIn("penalty", notes(single(60000, 100)))
        self.assertNotIn("AR2210", notes(single(40000, 1000)))


class Stop(Case):
    def test_answers(self):
        for key in ("taxed_by_another_state", "other_adjustments", "other_credits"):
            self.stops(single(40000, **{key: True}))
        r = single(40000)
        r["w2s"][0]["state"][0]["state"] = "TN"
        self.stops(r, "TN")

    def test_texarkana(self):
        r = single(40000)
        r["address"]["city"] = "Texarkana"
        self.asks(r, "texarkana_city_limits")
        r["arkansas"]["texarkana_city_limits"] = True
        self.stops(r, "AR-TX")
        r["arkansas"]["texarkana_city_limits"] = False
        self.assertEqual(lines(r, "38"), [1015])

    def test_part_year(self):
        r = single(40000)
        r["states"][0]["residency"] = "part_year"
        self.stops(r)


class Packet(unittest.TestCase):
    def packet(self, r):
        x = everything(r)
        pdf = packet.build(r, x, prepare.clean_private(PRIVATE, x["federal"]["deps"]), lambda key: setup_state.folder(2025, key), date(2026, 3, 1))
        pages = PdfReader(BytesIO(pdf)).pages
        return pages[next(i for i, p in enumerate(pages) if "How to file your Arkansas return" in p.extract_text()):]

    def pages(self, r):
        return [" ".join(p.extract_text().split()) for p in self.packet(r)]

    def setUp(self):
        if setup_state.ready(2025, "AR"):
            self.skipTest("AR forms not downloaded")

    def test_refund_goes_to_box_1000(self):
        t = self.pages(family())
        self.assertIn("72203-1000", t[0])
        self.assertIn("AR1000F, page 3", t[0])
        self.assertIn("000-12-3456", t[1])

    def test_payment_goes_to_box_2144(self):
        t = self.pages(single(40000))
        self.assertIn("72203-2144", t[0])
        self.assertIn("Department of Finance and Administration", t[0])

    def test_right_filing_box(self):
        """A surviving spouse whose child isn't a dependent uses box 3: box 6 needs a dependent child (booklet page 12). The tax is the same."""
        other = dict(parent([], 70000, "qss"), qualifying_person_name="Ana Sample")
        for r, box in ((single(40000), 1), (pair(80000), 2), (parent(["2015-02-01"], 40000), 3), (other, 3), (pair(50000, 30000), 4), (parent(["2015-02-01"], 40000, "qss"), 6)):
            x = everything(r)
            v = STATES["AR"].page_one(r, x["federal"], x["states"]["AR"], {})
            self.assertEqual([n for n in range(1, 7) if v.get(f"status{n}")], [box])
            self.assertEqual(v["spouse_died"], "2024" if box == 6 else "")
            self.assertEqual(v["child"], "Ana Sample" if r is other else "")

    def test_extension_box(self):
        """Booklet page 10: without the box on page 1, the state doesn't count the extension."""
        for more, box in (({}, False), ({"federal_extension": False}, False), ({"federal_extension": True}, True), ({"extension_payment": 50}, True)):
            r = pair(50000, 30000, **more)
            x = everything(r)
            self.assertEqual(STATES["AR"].page_one(r, x["federal"], x["states"]["AR"], {})["extended"], box)


if __name__ == "__main__":
    unittest.main()
