"""New Jersey. The expected numbers come from the 2025 NJ-1040 booklet, its tax table and GIT-1&2's examples, or were worked out by hand from the forms."""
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
import pdfkit  # noqa: E402
import prepare  # noqa: E402
import setup_state  # noqa: E402

DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/new_jersey.json").read_text())
PLAIN = {"veteran": {"taxpayer": False, "spouse": False}, "college_students": [], "medical": {"expenses": 0}, "njbest": 0, "nj_tuition": 0, "home": {"kind": "none"}, "use_tax": 0, "no_social_security": False}


def family(**nj):
    r = json.loads((ROOT / "examples/states/nj.json").read_text())
    r["new_jersey"].update(copy.deepcopy(nj))
    return r


def w2(owner, employer, wages, tax=0, **row):
    base = min(wages, 176100)
    return {"owner": owner, "employer": employer, "box1": wages, "box2": 0, "box3": base, "box4": round(base * .062, 2), "box5": wages,
            "box6": round(wages * .0145 + max(0, wages - 200000) * .009, 2), "state": [{"state": "NJ", "wages": wages, "tax": tax, **row}]}


def single(wages=0, **nj):
    r = json.loads((ROOT / "examples/single.json").read_text())
    f = family(**PLAIN)
    r.update(address=f["address"], states=f["states"], w2s=[w2("taxpayer", "Example Books", wages)] * bool(wages), estimated_payments={"federal": 0, "new_jersey": 0}, qbi_loss_carryforward=0)
    r["new_jersey"] = {**f["new_jersey"], "disabled": {"taxpayer": False}, "veteran": {"taxpayer": False}, **copy.deepcopy(nj)}
    return r


def pair(a=0, b=0, children=0, **nj):
    """A couple with wages of a and b. The first child is 4 and the second is 19."""
    r = family(**PLAIN)
    r["new_jersey"].update(copy.deepcopy(nj))
    r.update(dependents=r["dependents"][:children], interest=[], qbi_loss_carryforward=0, w2s=[w2("taxpayer", "A", a)] * bool(a) + [w2("spouse", "B", b)] * bool(b))
    return r


def everything(r):
    x = engine.compute(copy.deepcopy(r))
    if x["state_stops"]:
        raise AssertionError(x["state_stops"])
    return x


def jersey(r):
    return everything(r)["states"]["NJ"]


def lines(r):
    return jersey(r)["L"]


def notes(r):
    return " ".join(everything(r)["notes"])


def born(r, day, who="taxpayer"):
    r[who]["birth_date"] = day
    return r


class NewJersey(unittest.TestCase):
    def stops(self, r, words):
        self.assertIn(words, engine.compute(copy.deepcopy(r))["state_stops"].get("NJ", "it didn't stop"))

    def missing(self, r, words):
        with self.assertRaises(engine.InputError) as e:
            engine.compute(copy.deepcopy(r))
        self.assertIn(words, str(e.exception))


class Tax(NewJersey):
    def test_table_and_schedules(self):
        """Rows of the printed table, the booklet's $39,875 example, and the rate schedules from $100,000."""
        from states.nj import tax
        for income, one, two in ((0, 0, 0), (49, 0, 0), (50, 1, 1), (14000, 196, 196), (20000, 280, 280), (37000, 613, 578), (39875, 713, 628), (57049, 1658, 977), (84000, 3226, 1867), (99999, 4242, 2749),
                                 (100000, 4244, 2750), (150000, 7429, 5513), (400000, 23354, 21438), (600000, 38694, 36778), (1200000, 96074, 94158)):
            self.assertEqual((tax(income, "single", DATA), tax(income, "mfj", DATA)), (one, two), income)
            self.assertEqual(tax(income, "hoh", DATA), two)

    def test_the_table_is_a_dollar_under_the_schedule_from_70000_to_80000(self):
        """The joint column was printed with 1,155 where the rate schedule says 1,154.50. The booklet says to use the table under $100,000."""
        from states.nj import tax
        for income, two in ((70050, 1298), (70100, 1299), (70150, 1301), (70200, 1303), (73100, 1404), (78950, 1609), (79950, 1644)):
            self.assertEqual(tax(income, "mfj", DATA), two, income)

    def test_single(self):
        """$58,000 less one $1,000 exemption is $57,000, and the table says $1,658."""
        L = lines(single(58000))
        self.assertEqual([L.get(k) for k in ("15", "27", "29", "13", "30", "38", "39", "42", "43", "45", "50", "54", "67", "79")], [58000, 58000, 58000, 1000, 1000, 1000, 57000, 57000, 1658, 1658, 1658, 1658, 1658, 1658])

    def test_no_tax_at_or_below_the_threshold(self):
        """$10,000 alone, $20,000 for a couple or a head of household. One dollar more is taxed on the whole amount."""
        self.assertEqual([lines(single(n)).get("43", 0) for n in (10000, 10001)], [0, 126])
        self.assertEqual([lines(pair(n)).get("43", 0) for n in (20000, 20001)], [0, 252])
        L = lines(single(10000))
        self.assertFalse({"30", "38", "39", "42", "50"} & set(L))
        self.assertEqual(L["13"], 1000)


class Wages(NewJersey):
    def test_box_16_counts_not_box_1(self):
        r = single(58000)
        r["w2s"][0]["state"][0]["wages"] = 61500.4
        self.assertEqual(lines(r)["15"], 61500)

    def test_box_16_has_to_be_there(self):
        r = single(58000)
        del r["w2s"][0]["state"][0]["wages"]
        self.missing(r, "box 16")
        r["w2s"][0]["state"] = []
        self.missing(r, "New Jersey")

    def test_taxes_paid_elsewhere_stop(self):
        r = single(58000, taxed_elsewhere=True)
        self.stops(r, "NJ-COJ")
        r = single(58000)
        r["w2s"][0]["state"].append({"state": "NY", "wages": 58000, "tax": 2500})
        self.stops(r, "NY")

    def test_pennsylvania_jobs(self):
        """The agreement: only New Jersey taxes the pay. Tax withheld for Pennsylvania comes back from Pennsylvania. Philadelphia's wage tax isn't covered by it."""
        r = single(58000)
        r["w2s"][0]["state"].append({"state": "PA", "wages": 58000, "tax": 1780.6})
        L = lines(r)
        self.assertEqual((L["15"], L.get("55", 0)), (58000, 0))
        self.assertIn("PA-40", notes(r))
        r["w2s"][0]["state"] = [{"state": "PA", "wages": 58000, "tax": 0}]
        self.missing(r, "Add a New Jersey row")
        r = single(58000)
        r["w2s"][0]["state"][0]["local_tax"] = 2100
        self.stops(r, "Philadelphia")

    def test_special_income_stops(self):
        self.stops(single(58000, special_income=True), "special")

    def test_other_credits_stop(self):
        self.stops(single(58000, other_credits=True), "Wounded Warrior")


class Exemptions(NewJersey):
    def exemptions(self, r):
        x = jersey(r)
        return [x["E"][k] for k in ("6", "7", "8", "9", "10", "11", "12")], x["L"]["13"]

    def test_family(self):
        """2 x 1,000, veteran 6,000, two children 3,000, one at college 1,000."""
        self.assertEqual(self.exemptions(pair(60000, 0, 2, veteran={"taxpayer": False, "spouse": True}, college_students=["Leo"])), ([2, 0, 0, 1, 2, 0, 1], 12000))

    def test_age_and_disability(self):
        """Born in 1960 counts as 65. Blind and disabled is one exemption for each person."""
        r = born(born(pair(60000, disabled={"taxpayer": True, "spouse": False}), "1960-12-31"), "1961-01-01", "spouse")
        r["taxpayer"]["blind"] = r["spouse"]["blind"] = True
        self.assertEqual(self.exemptions(r), ([2, 1, 2, 0, 0, 0, 0], 5000))

    def test_other_dependents_go_on_line_11(self):
        r = pair(60000, 0, 1)
        r["dependents"].append({**r["dependents"][0], "first": "Rosa", "relationship": "Mother", "birth_date": "1950-01-01", "qualifying_child": False})
        self.assertEqual(self.exemptions(r), ([2, 0, 0, 0, 1, 1, 0], 5000))

    def test_someone_elses_dependent_still_gets_one(self):
        r = single(30000)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(self.exemptions(r), ([1, 0, 0, 0, 0, 0, 0], 1000))

    def test_college_needs_a_dependent_under_22(self):
        self.missing(pair(60000, 0, 2, college_students=["Zed"]), "college_students")
        r = pair(60000, 0, 2, college_students=["Leo"])
        r["dependents"][1]["birth_date"] = "2003-12-31"
        self.missing(r, "under 22")

    def test_answers_are_required_for_each_person(self):
        self.missing(pair(60000, veteran={"taxpayer": True}), "veteran")
        self.missing(pair(60000, disabled={}), "disabled")


class Investments(NewJersey):
    def test_interest(self):
        """1,200.40 with 200 from Treasury bills is 1,000 taxed and 200 not. 720 of other bonds with 520 from New Jersey adds 200 and 520."""
        r = single(58000)
        r["interest"] = [{"payer": "Example Bank", "amount": 1200.4, "us_treasury": 200}]
        L = lines(r)
        self.assertEqual((L["16a"], L["16b"], L["27"]), (1000, 200, 59000))
        r["tax_exempt_interest"] = [{"payer": "Example Bond", "amount": 720, "new_jersey_exempt": 520, "from_fund": False}]
        L = lines(r)
        self.assertEqual((L["16a"], L["16b"], L["27"]), (1200, 720, 59200))
        self.assertEqual(jersey(r)["enclose"], [])
        for key in ("new_jersey_exempt", "from_fund"):
            bad = copy.deepcopy(r)
            del bad["tax_exempt_interest"][0][key]
            self.missing(bad, key)

    def test_funds(self):
        """The taxed part of an exempt-interest dividend is a dividend. Dividends from US bonds move to line 16b, and capital gain distributions to line 19."""
        r = single(58000, us_government_dividends=100)
        r["new_jersey"]["exempt_capital_gains"] = 0
        r["dividends"] = [{"payer": "Example Fund", "ordinary": 640, "qualified": 0, "capital_gain_distributions": 120}]
        r["tax_exempt_interest"] = [{"payer": "Example Muni Fund", "amount": 720, "new_jersey_exempt": 520, "from_fund": True}]
        L = lines(r)
        self.assertEqual([L.get(k, 0) for k in ("16a", "16b", "17", "19", "27")], [0, 620, 740, 120, 58860])
        self.assertIn("$620", str(jersey(r)["enclose"]))          # the federal return has 720 of interest
        del r["new_jersey"]["us_government_dividends"]
        self.missing(r, "us_government_dividends")

    def test_enclosures(self):
        """Over $1,500 taxed needs federal Schedule B, and over $10,000 exempt needs a list."""
        r = single(58000)
        r["interest"] = [{"payer": "Example Bank", "amount": 1501}]
        self.assertTrue(jersey(r)["federal_b"])
        r["interest"] = [{"payer": "Example Bank", "amount": 1500}]
        self.assertFalse(jersey(r)["federal_b"])
        r["interest"] = [{"payer": "US Treasury", "amount": 10001, "us_treasury": 10001}]
        self.assertIn("list", str(jersey(r)["enclose"]))

    def test_health_savings_account(self):
        """New Jersey has no deduction for these accounts, so what they earn is ordinary interest."""
        r = single(58000)
        r["hsa"] = [{"owner": "taxpayer", "coverage_by_month": ["self"] * 12, "contributions": 2000, "distributions": 0, "rolled_over": 0, "medical_expenses": 0, "failed_testing_period": False, "funded_from_ira": False}]
        self.missing(r, "hsa_earnings")
        r["new_jersey"]["hsa_earnings"] = 85
        L = lines(r)
        self.assertEqual((L["16a"], L["29"]), (85, 58085))

    def test_untaxed_income(self):
        """Social Security and unemployment aren't taxed. Crypto rewards and alimony are."""
        r = single(58000, alimony_received=600)
        r["ssa_1099"] = [{"owner": "taxpayer", "box5": 12000, "includes_earlier_years": False}]
        r["unemployment"] = [{"owner": "taxpayer", "amount": 3000}]
        r.update(digital_assets=True, digital_income=[{"source": "Staking", "amount": 412.18}])
        L = lines(r)
        self.assertEqual([L.get(k, 0) for k in ("25", "26", "27")], [600, 412, 59012])


def sale(proceeds, cost, term="long", **k):
    return {"broker": "Example Brokerage", "term": term, "proceeds": proceeds, "cost": cost, "on_1099b": True, "basis_reported_to_irs": True, "owner": "taxpayer", **k}


class Sales(NewJersey):
    def test_gains_and_losses_net(self):
        r = single(58000, sold_exempt_bonds=False)
        r["sales"] = [sale(12000, 9000), sale(5000, 5600, "short")]
        x = jersey(r)
        self.assertEqual((x["L"]["19"], x["DOP"]["4"], [s["f"] for s in x["DOP"]["rows"]]), (2400, 2400, [3000, -600]))

    def test_a_loss_lowers_nothing_and_does_not_carry_over(self):
        r = single(58000, sold_exempt_bonds=False)
        r["capital_loss_carryover"] = {"short": 0, "long": 9000}
        r["sales"] = [sale(5000, 9000)]
        L = lines(r)
        self.assertEqual((L.get("19", 0), L["27"]), (0, 58000))
        r["sales"] = [sale(9000, 5000)]
        self.assertEqual(lines(r)["19"], 4000)

    def test_distributions_offset_a_loss(self):
        """New Jersey nets them on Schedule NJ-DOP: 500 less 300 is 200."""
        r = single(58000, sold_exempt_bonds=False, us_government_dividends=0, exempt_capital_gains=0)
        r["sales"] = [sale(700, 1000)]
        r["dividends"] = [{"payer": "Example Fund", "ordinary": 0, "qualified": 0, "capital_gain_distributions": 500}]
        self.assertEqual(lines(r)["19"], 200)

    def test_distributions_from_government_bonds(self):
        """Booklet page 12: leave out gains from mutual funds to the extent attributable to federal obligations."""
        r = single(58000, us_government_dividends=0)
        r["dividends"] = [{"payer": "Example Bond Fund", "ordinary": 0, "qualified": 0, "capital_gain_distributions": 4000}]
        self.missing(r, "exempt_capital_gains")
        r["new_jersey"]["exempt_capital_gains"] = 3500
        self.assertEqual(lines(r)["19"], 500)
        r["new_jersey"]["exempt_capital_gains"] = 4001
        self.missing(r, "exempt_capital_gains")

    def test_wash_sale_and_corrected_cost(self):
        """The wash sale part of a loss isn't allowed: 5,000 - 5,600 + 400 is a loss of 200."""
        r = single(58000, sold_exempt_bonds=False)
        more = {"description": "50 sh Example Co", "acquired": "2025-02-10", "sold": "2025-06-03"}
        r["sales"] = [sale(5000, 5600, "short", wash_sale_loss=400, **more), sale(5000, 0, "short", correct_cost=4900, **more)]
        self.assertEqual([s["f"] for s in jersey(r)["DOP"]["rows"]], [-200, 100])

    def test_exempt_bonds(self):
        r = single(58000)
        r["sales"] = [sale(12000, 9000)]
        self.missing(r, "sold_exempt_bonds")
        r["new_jersey"]["sold_exempt_bonds"] = True
        self.missing(r, "new_jersey_exempt")
        r["sales"] = [sale(12000, 9000, new_jersey_exempt=True), sale(100, 50, new_jersey_exempt=False)]
        self.assertEqual(lines(r)["19"], 50)

    def test_more_than_six_sales(self):
        r = single(58000, sold_exempt_bonds=False)
        r["sales"] = [sale(100, 50)] * 7
        self.stops(r, "six")


def shop(gross, owner="taxpayer", **k):
    b = next(b for b in json.loads((ROOT / "examples/reseller.json").read_text())["businesses"])
    b.update({"owner": owner, "gross_receipts": gross, "returns": 0, "expenses": {}, "other_expenses": [], "meals": 0, "all_at_risk": True, **k})
    for key in ("inventory", "vehicle", "home_office"):
        b.pop(key, None)
    return b


class Business(NewJersey):
    def test_profit(self):
        """10,000 less 1,000 of supplies and 400 of meals is 8,600. The federal profit is 8,800. The 150 of income tax they deducted comes back: 8,600 + 150."""
        r = single(58000, businesses=[{"income_taxes_deducted": 150}], business_loss_carryforward=0)
        b = shop(10000, meals=400)
        b["expenses"] = {"supplies": 850, "taxes_and_licenses": 150}
        r["businesses"] = [b]
        x = jersey(r)
        self.assertEqual((x["L"]["18"], x["L"]["27"]), (8750, 66750))
        self.assertIsNone(x["BUS2"])
        r["new_jersey"]["businesses"] = [{"income_taxes_deducted": 151}]
        self.missing(r, "more than")
        del r["new_jersey"]["businesses"]
        self.missing(r, "businesses")

    def test_cents_of_income_tax(self):
        r = single(58000, businesses=[{"income_taxes_deducted": 150.4}], business_loss_carryforward=0)
        r["businesses"] = [shop(10000, expenses={"taxes_and_licenses": 150.4})]
        self.assertEqual(lines(r)["18"], 10000)

    def test_a_loss_and_the_alternative_calculation(self):
        """Losses don't lower wages. BUS-2: 9,000 last year's loss against a profit of 5,000 is a loss of 4,000, so line 11 is half of 5,000 and 4,000 carries over."""
        r = single(58000, businesses=[{"income_taxes_deducted": 0}], business_loss_carryforward=9000)
        r["businesses"] = [shop(5000)]
        x = jersey(r)
        self.assertEqual((x["L"]["18"], x["L"]["35"], x["BUS2"]["12"], x["L"]["38"]), (5000, 2500, 4000, 3500))
        self.assertIn("4,000", notes(r))
        b = shop(1000)
        b["expenses"] = {"supplies": 3000}
        r["businesses"], r["new_jersey"]["business_loss_carryforward"] = [b], 0
        x = jersey(r)
        self.assertEqual((x["L"].get("18", 0), x["L"].get("35", 0), x["BUS2"]["12"], x["L"]["27"]), (0, 0, 2000, 58000))
        del r["new_jersey"]["business_loss_carryforward"]
        self.missing(r, "business_loss_carryforward")

    def test_two_businesses_net(self):
        r = single(58000, businesses=[{"income_taxes_deducted": 0}] * 2, business_loss_carryforward=0)
        b = shop(1000)
        b["expenses"] = {"supplies": 3000}
        r["businesses"] = [b, shop(5000, name="Second Shop")]
        self.assertEqual(lines(r)["18"], 3000)


def ira(amount, owner="taxpayer", **k):
    return {"payer": "Example Trust", "owner": owner, "kind": "ira", "code": "7", "box1": amount, "nondeductible_contributions": False, "converted_to_roth": False, **k}


def pension(amount, owner="taxpayer", taxable=None, reason="none", **k):
    return {"payer": "Example Pension Fund", "owner": owner, "kind": "pension", "code": "7", "box1": amount, "box2a": amount, "new_jersey_reason": reason, "new_jersey_taxable": amount if taxable is None else taxable, **k}


class Retirement(NewJersey):
    def old(self, r, *years):
        for who, y in zip(("taxpayer", "spouse"), years):
            born(r, f"{2025 - y}-06-01", who)
        return r

    def answer(self, r):
        L = lines(r)
        return L.get("28a", 0), L.get("28b", 0)

    def test_ira_worksheet(self):
        """GIT-1&2's example of Worksheet C, first and second year."""
        r = self.old(single(58000, iras={"taxpayer": {"value": 9210, "contributions_already_taxed": 7000}}), 64)
        r["retirement_income"] = [ira(1000)]
        L = lines(r)
        self.assertEqual((L["20a"], L["20b"]), (314, 686))
        self.assertIn("6,314", notes(r))
        r["new_jersey"]["iras"] = {"taxpayer": {"value": 8622, "contributions_already_taxed": 6314}}
        L = lines(r)
        self.assertEqual((L["20a"], L["20b"]), (344, 656))
        r["new_jersey"]["iras"] = {}
        self.missing(r, "iras")

    def test_pensions(self):
        """Military and railroad pensions aren't taxed at any age. Disability pensions are, from the year someone turns 65."""
        r = self.old(single(58000), 60)
        r["retirement_income"] = [pension(20000, taxable=18000)]
        L = lines(r)
        self.assertEqual((L["20a"], L["20b"]), (18000, 2000))
        for reason, age, taxed in (("military", 70, 0), ("railroad", 70, 0), ("disability", 64, 0), ("disability", 65, 20000)):
            r["retirement_income"] = [pension(20000, reason=reason)]
            self.assertEqual(lines(self.old(r, age)).get("20a", 0), taxed, (reason, age))
        r["retirement_income"][0].pop("new_jersey_taxable")
        self.missing(r, "new_jersey_taxable")
        r["retirement_income"] = [pension(20000, reason="early")]
        self.missing(r, "new_jersey_reason")

    def test_rollovers_and_roth(self):
        r = self.old(single(58000), 64)
        r["retirement_income"] = [{**pension(20000), "code": "G", "box2a": 0}, ira(5000, code="Q")]
        self.assertEqual([lines(r).get(k, 0) for k in ("20a", "20b", "27")], [0, 0, 58000])
        r["retirement_income"] = [ira(5000, rolled_over=5000)]
        self.assertEqual(lines(r).get("20a", 0), 0)

    def test_cents(self):
        """Round the total, not the amounts in it: 10,000.60 and 8,000.60 are 18,001. And a part with cents isn't more than its whole."""
        r = single(0)
        r["retirement_income"] = [pension(10000.60), pension(8000.60)]
        self.assertEqual(lines(r)["20a"], 18001)
        r["retirement_income"] = [pension(10000.40)]
        self.assertEqual(lines(r)["20a"], 10000)

    def test_one_older_spouse_and_government_bonds(self):
        """The part from US bonds belongs to whoever owns the dividends. With two owners nobody can tell."""
        r = born(born(pair(0, 0, us_government_dividends=500, exempt_capital_gains=0, no_social_security=False), "1955-04-12"), "1968-04-12", "spouse")
        r["retirement_income"] = [pension(30000)]
        r["interest"] = [{"payer": "Example Bank", "amount": 5000, "owner": "taxpayer"}]
        r["dividends"] = [{"payer": "Example Fund", "ordinary": 2000, "qualified": 0, "capital_gain_distributions": 0, "owner": "taxpayer"}]
        L = lines(r)
        self.assertEqual((L["27"], L["28c"]), (36500, 36500))
        r["dividends"].append({"payer": "Other Fund", "ordinary": 2000, "qualified": 0, "capital_gain_distributions": 0, "owner": "spouse"})
        self.stops(r, "US government bonds")

    def test_gift_from_an_ira_stops(self):
        r = self.old(single(58000, iras={"taxpayer": {"value": 9000, "contributions_already_taxed": 0}}), 75)
        r["retirement_income"] = [ira(5000, charity_direct=1000)]
        self.stops(r, "charity")

    def couple(self, ages, wages=(0, 0), pensions=(0, 0), interest=0, **nj):
        r = self.old(pair(*wages, no_social_security=False, **nj), *ages)
        r["retirement_income"] = [pension(n, who) for who, n in zip(("taxpayer", "spouse"), pensions) if n]
        r["interest"] = [{"payer": "Example Bank", "owner": "joint", "amount": interest}] if interest else []
        return r

    def alone(self, age, wages=0, pay=0, interest=0, **nj):
        r = self.old(single(wages, no_social_security=False, **nj), age)
        r["retirement_income"] = [pension(pay)] if pay else []
        r["interest"] = [{"payer": "Example Bank", "amount": interest}] if interest else []
        return r

    def test_pension_exclusion_examples(self):
        """GIT-1&2: everyone in the examples of the pension exclusion."""
        self.assertEqual(self.answer(self.couple((63, 63), (4000, 0), (40000, 22000)))[0], 62000)
        self.assertEqual(self.answer(self.alone(59, 1000, 30000)), (0, 0))
        self.assertEqual(self.answer(self.couple((67, 67), (4000, 0), (100000, 46450))), (0, 0))
        self.assertEqual(self.answer(self.couple((63, 60), (6000, 0), (40500, 28000)))[0], 40500)
        self.assertEqual(self.answer(self.couple((64, 60), (109000, 0), (10000, 8000)))[0], 2500)

    def test_exclusion_chart(self):
        """Each row and column of the chart on page 20 of the booklet, with a pension of 80,000 of the income."""
        for income, two, one in ((100000, 80000, 75000), (100001, 40000, 30000), (125000, 40000, 30000), (125001, 20000, 15000), (150000, 20000, 15000), (150001, 0, 0)):
            self.assertEqual(self.answer(self.couple((70, 70), (income - 80000, 0), (80000, 0)))[0], two, income)
            self.assertEqual(self.answer(self.alone(70, income - 80000, 80000))[0], one, income)

    def test_unclaimed_exclusion_examples(self):
        """GIT-1&2: the examples of the other retirement income exclusion."""
        self.assertEqual(self.answer(self.alone(69, 0, 3000, 89000)), (3000, 72000))
        self.assertEqual(self.answer(self.couple((63, 63), (3806, 0), (6200, 0), 103994)), (3100, 0))
        r = self.couple((58, 63), (500, 1500), (18000, 6000), 4000)
        self.assertEqual(self.answer(r), (6000, 3500))
        self.assertEqual(lines(r)["29"], 20500)

    def test_earned_income_over_3000(self):
        self.assertEqual(self.answer(self.couple((70, 70), (3000, 0), (10000, 0), 20000)), (10000, 90000))
        self.assertEqual(self.answer(self.couple((70, 70), (3001, 0), (10000, 0), 20000)), (10000, 0))

    def test_special_exclusion(self):
        """GIT-1&2: 59,000 and 47,000 for the Browns, and 6,000 even over 150,000."""
        r = self.couple((65, 62), (0, 0), (59000, 0), 28000)
        r["new_jersey"]["no_social_security"] = True
        self.assertEqual(self.answer(r), (59000, 47000))
        r = self.couple((83, 83), (0, 0), (146000, 0), 8000)
        r["new_jersey"]["no_social_security"] = True
        self.assertEqual(self.answer(r), (0, 6000))
        del r["new_jersey"]["no_social_security"]
        self.missing(r, "no_social_security")

    def test_disabled_before_62(self):
        """The pension exclusion covers disability. The other one needs age 62."""
        r = self.alone(50, 0, 20000, 5000, disabled={"taxpayer": True})
        self.assertEqual(self.answer(r), (20000, 0))

    def test_whose_income_is_asked_only_when_it_matters(self):
        r = self.couple((58, 63), (500, 1500), (18000, 6000), 4000)
        del r["interest"][0]["owner"]
        self.missing(r, "owner")
        r = self.couple((63, 63), (500, 1500), (18000, 6000), 4000)
        del r["interest"][0]["owner"]
        self.answer(r)

    def test_the_older_spouses_loss_does_not_lower_their_other_income(self):
        """They have 3,000 of interest and a sale at a loss, so 3,000 can come off."""
        r = self.couple((58, 63), (0, 0), (18000, 0), 3000, sold_exempt_bonds=False)
        r["interest"][0]["owner"] = "spouse"
        r["sales"] = [sale(5000, 9000, owner="spouse")]
        self.assertEqual(self.answer(r), (0, 3000))
        r["new_jersey"]["alimony_received"] = 100
        self.stops(r, "alimony")


class Deductions(NewJersey):
    def test_medical(self):
        """4,100 less 2% of 58,000 is 2,940."""
        L = lines(single(58000, medical={"expenses": 4100}))
        self.assertEqual((L["31"], L["38"]), (2940, 3940))
        self.assertEqual(lines(single(58000, medical={"expenses": 1160})).get("31", 0), 0)
        self.missing(single(58000, medical={}), "medical")

    def test_alimony_paid(self):
        self.assertEqual(lines(single(58000, alimony_paid=1200))["32"], 1200)

    def test_college(self):
        """Up to 10,000, 2,500 and 10,000, only with income of 200,000 or less."""
        college = {"njbest": 12000, "njclass": 3000, "nj_tuition": 5200}
        L = lines(single(200000, **college))
        self.assertEqual([L[k] for k in ("37a", "37b", "37c", "38")], [10000, 2500, 5200, 18700])
        L = lines(single(200001, **college))
        self.assertEqual([L.get(k, 0) for k in ("37a", "37b", "37c", "38")], [0, 0, 0, 1000])


class PropertyTax(NewJersey):
    def answer(self, r):
        L = lines(r)
        return [L.get(k, 0) for k in ("40a", "41", "42", "43", "56")]

    def test_the_better_one(self):
        """8,000 lowers the tax from 1,658 to 1,216. 180 lowers it by 11, so the 50 credit is better."""
        self.assertEqual(self.answer(single(58000, home={"kind": "owner", "qualifies": True, "property_tax": 8000})), [8000, 8000, 49000, 1216, 0])
        self.assertEqual(self.answer(single(58000, home={"kind": "renter", "qualifies": True, "rent": 1000})), [180, 0, 57000, 1658, 50])

    def test_amounts(self):
        """18% of rent counts, at most 15,000 comes off, and Senior Freeze households use their base year's tax."""
        self.assertEqual(self.answer(single(58000, home={"kind": "both", "qualifies": True, "property_tax": 2000, "rent": 10000}))[:2], [3800, 3800])
        self.assertEqual(self.answer(single(58000, home={"kind": "owner", "qualifies": True, "property_tax": 20000}))[:2], [20000, 15000])
        self.assertEqual(self.answer(single(58000, home={"kind": "owner", "qualifies": True, "property_tax": 9000, "senior_freeze_base": 6000}))[:2], [9000, 6000])

    def test_homes_that_do_not_count(self):
        for home in ({"kind": "none"}, {"kind": "renter", "qualifies": False, "rent": 12000}):
            self.assertEqual(self.answer(single(58000, home=home))[:2], [0, 0])
        self.missing(single(58000, home={}), "home")
        self.missing(single(58000, home={"kind": "owner", "qualifies": True}), "property_tax")

    def test_below_the_threshold(self):
        """Only people 65 or older, blind or disabled get the 50 credit there."""
        home = {"kind": "renter", "qualifies": True, "rent": 9000}
        self.assertEqual(self.answer(single(9000, home=home)), [0, 0, 0, 0, 0])
        self.assertEqual(self.answer(born(single(9000, home=home), "1960-12-31")), [1620, 0, 0, 0, 50])
        self.assertEqual(self.answer(single(9000, home=home, disabled={"taxpayer": True}))[4], 50)

    def test_other_credits_count_in_the_choice(self):
        """600 off 30,500 saves 10 of tax, but it brings taxable income under 30,000, where the child tax credit is 1,000 and not 800."""
        r = pair(34000, 0, 1, home={"kind": "owner", "qualifies": True, "property_tax": 600})
        L = lines(r)
        self.assertEqual([L.get(k, 0) for k in ("39", "41", "42", "43", "56", "65")], [30500, 600, 29900, 454, 0, 1000])
        self.assertIn("Worksheet H", notes(r))


class UseTax(NewJersey):
    def test_chart(self):
        """Every row of the chart on page 36 of the booklet."""
        from states.nj import NewJersey as state
        for income, tax in ((0, 14), (15000, 14), (15001, 44), (30000, 44), (30001, 64), (50000, 64), (50001, 84), (75000, 84), (75001, 106), (100000, 106), (100001, 134), (150000, 134), (150001, 170), (200000, 170), (300000, 256), (580000, 494), (900000, 494)):
            self.assertEqual(state().use_tax({"use_tax": "table"}, income, DATA["use_tax"]), tax, income)

    def test_big_purchases_are_added(self):
        """84 from the chart and 6.625% of 2,000."""
        r = single(58000, use_tax="table", big_purchases=2000)
        L = lines(r)
        self.assertEqual((L["51"], L["54"]), (217, 1658 + 217))
        del r["new_jersey"]["big_purchases"]
        self.missing(r, "big_purchases")
        self.assertEqual(lines(single(58000, use_tax=12))["51"], 12)

    def test_owed_below_the_threshold_too(self):
        self.assertEqual(lines(single(9000, use_tax=12))["54"], 12)


ALL, HALF = list(range(1, 13)), [1, 2, 3, 4, 5, 6]


class Health(NewJersey):
    def pays(self, r):
        return lines(r).get("53c", 0)

    def cover(self, **months):
        return {"all_year": False, "uninsured_now": [], "months": months}

    def test_covered_all_year(self):
        x = jersey(single(58000))
        self.assertEqual((x["L"].get("53c", 0), x["HCC"]["yes"]), (0, True))

    def test_alone(self):
        """2.5% of 58,000 - 10,000 is 1,200, more than 695. Six months is half of that. 300,000 reaches the cap of 4,908."""
        self.assertEqual(self.pays(single(58000, health_coverage=self.cover(taxpayer=[]))), 1200)
        self.assertEqual(self.pays(single(58000, health_coverage=self.cover(taxpayer=HALF))), 600)
        self.assertEqual(self.pays(single(300000, health_coverage=self.cover(taxpayer=[]))), 4908)

    def test_family(self):
        """Two adults with none: 1,390 is more than 2.5% of 40,000. Three adults for 12 months at 57.92 stops at 2,085. Leo was 18 on January 1."""
        self.assertEqual(self.pays(pair(60000, health_coverage=self.cover(taxpayer=[], spouse=[]))), 1390)
        self.assertEqual(self.pays(pair(60000, 0, 2, college_students=["Leo"], health_coverage={**self.cover(taxpayer=[], spouse=[], Ana=ALL, Leo=[]), "dependents_income": 0})), 2085)
        # Ana missed 12 months at 28.96: 347.52. Income: 1,000 x 12/36 = 333.33.
        self.assertEqual(self.pays(pair(60000, 0, 1, health_coverage={**self.cover(taxpayer=ALL, spouse=ALL, Ana=[]), "dependents_income": 0})), 348)
        # With 20,000 of dependents' income: 2.5% of 60,000 is 1,500, and a third of it is 500.
        self.assertEqual(self.pays(pair(60000, 0, 1, health_coverage={**self.cover(taxpayer=ALL, spouse=ALL, Ana=[]), "dependents_income": 20000})), 500)

    def test_who_does_not_pay(self):
        """Low income, someone else's dependent, or asking Get Covered New Jersey for help."""
        self.assertEqual(self.pays(single(10000, health_coverage=self.cover(taxpayer=[]))), 0)
        r = single(58000, health_coverage=self.cover(taxpayer=[]))
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        x = jersey(r)
        self.assertEqual((x["L"].get("53c", 0), x["HCC"]["yes"]), (0, True))
        r = single(58000, health_coverage={**self.cover(taxpayer=[]), "uninsured_now": ["taxpayer"], "get_covered_help": True})
        x = jersey(r)
        self.assertEqual((x["L"].get("53c", 0), x["HCC"]["yes"]), (0, False))
        self.assertIn("NJ-EZ Enroll", notes(r))

    def test_answers(self):
        self.missing(single(58000, health_coverage={}), "health_coverage")
        self.missing(single(58000, health_coverage=self.cover()), "taxpayer")
        self.missing(single(58000, health_coverage=self.cover(taxpayer=[13])), "1 to 12")
        self.missing(single(58000, health_coverage={"all_year": True, "uninsured_now": ["taxpayer"]}), "get_covered_help")
        self.missing(pair(60000, 0, 1, health_coverage=self.cover(taxpayer=ALL, spouse=ALL, Ana=[])), "dependents_income")

    def test_names_have_to_match(self):
        self.missing(single(58000, health_coverage={"all_year": True, "uninsured_now": ["Sam"], "get_covered_help": False}), "uninsured_now")
        r = pair(60000, 0, 2, college_students=["Leo"])
        r["dependents"][0]["first"] = "Leo"
        self.missing(r, "middle initial")

    def test_exemptions_are_pointed_out(self):
        self.assertIn("exemptions.shtml", notes(single(58000, health_coverage=self.cover(taxpayer=HALF))))


class Credits(NewJersey):
    def test_earned_income_credit(self):
        """40% of the federal 7,152 for a couple with two children and 30,000 of pay."""
        self.assertEqual(lines(pair(30000, 0, 2, college_students=["Leo"]))["58"], 2861)

    def test_flat_credit_for_the_ages_federal_leaves_out(self):
        """260 for people 18 or older without children who miss only the federal age test."""
        self.assertEqual([lines(born(single(15000), day)).get("58", 0) for day in ("2003-06-01", "1955-06-01", "2007-12-31", "2008-01-01")], [260, 260, 260, 0])
        self.assertEqual([lines(born(single(n), "2003-06-01")).get("58", 0) for n in (0, 40000)], [0, 0])
        r = born(single(15000), "2003-06-01")
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(lines(r).get("58", 0), 0)
        r = born(single(15000), "2003-06-01")
        r["eitc"] = {"qualifying_child_of_another": True, "other_children": []}
        self.assertEqual(lines(r).get("58", 0), 0)

    def test_flat_credit_counts_exempt_interest(self):
        """The federal investment income limit includes Form 1040 line 2a."""
        r = born(single(12000), "2003-06-01")
        r["tax_exempt_interest"] = [{"payer": "Example Muni Fund", "amount": 12500, "new_jersey_exempt": 0, "from_fund": False}]
        self.assertEqual(lines(r).get("58", 0), 0)

    def test_flat_credit_for_a_couple_someone_could_claim(self):
        """The federal credit doesn't ask a joint return if someone could claim them. New Jersey asks if anyone did."""
        r = born(born(pair(12000), "2003-06-01"), "2003-06-01", "spouse")
        r["spouse"]["can_be_claimed_as_dependent"] = True
        self.missing(r, "listed_as_dependent")
        for listed, credit in ((False, 260), (True, 0)):
            r["new_jersey"]["listed_as_dependent"] = listed
            self.assertEqual(lines(r).get("58", 0), credit)

    def test_child_care(self):
        """A federal credit of 600 with taxable income of 56,500 is 40%."""
        r = pair(40000, 20000, 1)
        r["care"] = json.loads((ROOT / "examples/parents.json").read_text())["care"]
        r["care"]["people"][0]["who"] = "dependent 1"
        L = lines(r)
        self.assertEqual((L["42"], L["64"]), (56500, 240))

    def test_child_care_percents(self):
        """All six rows of Worksheet J, on a federal credit of 1,000."""
        from states.nj import care_and_child_credits
        for taxable, credit in ((0, 500), (30000, 500), (30001, 400), (60000, 400), (60001, 300), (90000, 300), (90001, 200), (120000, 200), (120001, 100), (150000, 100), (150001, 0)):
            self.assertEqual(care_and_child_credits({"s3": {"2": 1000}, "deps": []}, taxable, DATA)[0], credit, taxable)

    def test_child_tax_credit(self):
        """The booklet's five rows and both edges, for one child born in 2021. Leo is too old."""
        for taxable, credit in ((30000, 1000), (30001, 800), (40000, 800), (40001, 600), (50000, 600), (50001, 400), (60000, 400), (60001, 200), (80000, 200), (80001, 0)):
            self.assertEqual(lines(pair(taxable + 6000, 0, 2, college_students=["Leo"])).get("65", 0), credit, taxable)

    def contributions(self, *rows, owners=("taxpayer",) * 9):
        r = pair(0, 0)
        r["w2s"] = [w2(who, f"Employer {i}", 20000, ui_wf_swf=a, disability_insurance=b, family_leave=c) for i, (who, (a, b, c)) in enumerate(zip(owners, rows), 1)]
        return r

    def test_too_much_withheld_by_two_employers(self):
        """150 + 100 - 184.02, 200 + 200 - 380.42, and 300 + 545.82 (not 600) - 545.82."""
        r = self.contributions((150, 200, 300), (100, 200, 600))
        x = jersey(r)
        self.assertEqual([x["L"][k] for k in ("59", "60", "61")], [66, 20, 300])
        self.assertEqual(list(x["2450"]), ["taxpayer"])
        self.assertIn("Employer 2", notes(r))
        del r["w2s"][0]["state"][0]["family_leave"]
        self.missing(r, "family_leave")

    def test_one_employer_each_is_not_excess(self):
        r = self.contributions((300, 200, 300), (100, 200, 545), owners=("taxpayer", "spouse"))
        x = jersey(r)
        self.assertEqual((x["L"].get("59", 0), x["2450"]), (0, {}))


class Payments(NewJersey):
    def test_payments(self):
        r = single(58000, credit_from_last_year=100, extension_payment=40)
        r["w2s"][0]["state"][0]["tax"] = 1500.5
        r["estimated_payments"]["new_jersey"] = 200
        L = lines(r)
        self.assertEqual([L[k] for k in ("55", "57", "66", "68", "80")], [1501, 340, 1841, 183, 183])

    def test_withholding_on_a_1099(self):
        r = single(58000)
        r["interest"] = [{"payer": "Example Bank", "amount": 100, "new_jersey_withheld": 12.2}]
        self.assertEqual(lines(r)["55"], 12)

    def test_town_code(self):
        self.missing(single(58000, municipality_code="9999"), "municipality_code")
        self.assertEqual(len(DATA["municipalities"]), 564)

    def test_underpayment_note(self):
        """NJ-2210 starts at $400 after withholding and credits."""
        self.assertIn("NJ-2210", notes(single(58000)))
        r = single(58000)
        r["w2s"][0]["state"][0]["tax"] = 1259
        self.assertNotIn("NJ-2210", notes(r))

    def test_property_tax_relief_is_mentioned(self):
        said = notes(single(58000))
        for word in ("ANCHOR", "Senior Freeze", "Stay NJ", "nj.gov/treasury/taxation/relief.shtml"):
            self.assertIn(word, said)


PRIVATE = {"taxpayer_ssn": "000123456", "spouse_ssn": "000654321", "dependent_ssns": ["000111222", "000333444"], "employer_ids": ["21-0000001", "21-0000002", "21-0000003", "21-0000004", "21-0000005"]}


def blank(form):
    path = setup_state.folder(2025, "new_jersey") / DATA["forms"][form]["url"].rsplit("/", 1)[-1]
    if not path.exists():
        raise unittest.SkipTest("NJ forms not downloaded")
    return path


def parts(r, private=PRIVATE):
    """(the federal result, the state result, cleaned private numbers) for the pieces that make pages."""
    x = everything(r)
    fd = x["federal"]
    return fd, x["states"]["NJ"], prepare.clean_private(private, fd["deps"])


def pages(r, private=PRIVATE):
    from states import STATES
    blank("nj-1040")
    fd, st, private = parts(r, private)
    return STATES["NJ"].forms(r, fd, st, private, setup_state.folder(2025, "new_jersey"))


def mail(r, private=PRIVATE):
    from states import STATES
    fd, st, private = parts(r, private)
    return STATES["NJ"].filing(r, fd, st, private)


def written(page):
    """[(x, y, text)] of what was printed on a page."""
    out = []
    page.extract_text(visitor_text=lambda text, cm, tm, *_: out.append((tm[4] * cm[0] + cm[4], tm[5] * cm[3] + cm[5], text.strip())) if text.strip() else None)
    return out


def in_box(found, rect):
    return "".join(text for x, y, text in sorted(found) if rect[0] - 1 <= x <= rect[2] and rect[1] - 1 <= y <= rect[3])


def digit_rows(page):
    """Every row of small boxes on a blank page, from the top down: [[(name, box)]]."""
    rows = []
    for name, box, options, *_ in sorted(pdfkit.widgets(page), key=lambda w: -w[1][1]):
        if options or box[2] - box[0] > 25:
            continue
        if rows and abs(rows[-1][0][1][1] + rows[-1][0][1][3] - box[1] - box[3]) < 14:
            rows[-1].append((name, box))
        else:
            rows.append([(name, box)])
    return [sorted(r, key=lambda b: b[1][0]) for r in rows]


class Boxes(NewJersey):
    """The names of the boxes are often wrong or used twice, so these go by where each box is."""

    def test_every_money_row_is_the_right_line(self):
        """The rows of boxes on pages 2 to 4, counted against the line numbers printed on the form."""
        from states.nj import NewJersey as state
        fields, blanks = state.MAPS["nj-1040"], PdfReader(str(blank("nj-1040"))).pages
        printed = {1: "15 16a 16b 17 18 19 20a 20b 21 22 23 24 25 26 27 28a 28b 28c 29 30 31 32 33 34 35 36 37a 38 39 40a 41", 2: "42 43 44 45 46 47 48 49 50 51 52 53c 54 55 56 57 58 59 60 61 62 63 64 65 66 67",
                   3: "68 69 70 71 72 73 74 75 76 77 78 79 80"}
        for n, labels in printed.items():
            rows = [r for r in digit_rows(blanks[n]) if len(r) > 3 and (n < 3 or r[0][1][1] > 350)]
            self.assertEqual(len(rows), len(labels.split()))
            for label, row in zip(labels.split(), rows):
                if label in fields:
                    first, last = fields[label]
                    names = [name for name, _ in row]
                    self.assertEqual((label, first in names, last in names), (label, True, True))
                    if label not in ("37a", "65"):
                        self.assertEqual((label, first, last), (label, names[0], names[-1]))

    def test_every_line_prints_alone_in_its_row(self):
        """Each money line gets its own number, and each row has to show exactly that number with 00 cents."""
        from states import STATES
        s, form = STATES["NJ"], blank("nj-1040")
        amounts = {k: 1100 + i for i, (k, v) in enumerate(s.MAPS["nj-1040"].items()) if isinstance(v, tuple) and k[0].isdigit()}
        amounts["56"] = 50
        out = s.fill(form.parent, {"data": DATA}, "nj-1040", amounts)
        blanks, seen, found = PdfReader(str(form)).pages, {}, [written(p) for p in out]
        for key, number in amounts.items():
            first, last = s.MAPS["nj-1040"][key]
            n, row = next((i, r) for i, p in enumerate(blanks) for r in digit_rows(p) if first in [name for name, _ in r])
            names = [name for name, _ in row]
            boxes = row[names.index(first):names.index(last) + 1]
            seen[key] = "".join(in_box(found[n], box) for _, box in boxes)
        self.assertEqual(seen, {k: f"{v}00" for k, v in amounts.items()})
        self.assertEqual(sum(len(text) for p in found for _, _, text in p if text.isdigit() and len(text) == 1) - sum(len(text) for p in blanks for _, _, text in written(p) if text.isdigit() and len(text) == 1), sum(len(f"{v}00") for v in amounts.values()))

    def test_a_number_too_big_for_its_boxes_stops(self):
        from states import STATES
        form = blank("nj-1040")
        with self.assertRaises(RuntimeError):
            STATES["NJ"].fill(form.parent, {"data": DATA}, "nj-1040", {"56": 100})
        with self.assertRaises(KeyError):
            STATES["NJ"].fill(form.parent, {"data": DATA}, "nj-1040", {"nope": 100})

    def test_schedules_run_down_the_page(self):
        from states.nj import NewJersey as state
        orders = {"schedule-nj-dop": ("d1 d2 d3 d4 d5 d6", "f1 f2 f3 f4 f5 f6 2 4"), "schedule-nj-bus-1": ("name1 name2 name3", "p1 p2 p3 4"), "schedule-nj-bus-2": ("1a 6a 7 8 9 11", "1b 5b 6b 12"),
                  "nj-2450": ("name1 id1 plan1 name2 id2 plan2 name3 id3 plan3 name4 id4 plan4 name5 id5 plan5", "A1 A2 A3 A4 A5 2A", "B1 B2 B3 B4 B5 2B", "C1 C2 C3 C4 C5 2C 61")}
        for form, runs in orders.items():
            at = {name: box for name, box, *_ in pdfkit.widgets(PdfReader(str(blank(form))).pages[0])}
            for keys in runs:
                spots = [state.MAPS[form][k] for k in keys.split()]
                heights = [at[s if isinstance(s, str) else s[0]][1] for s in spots]
                self.assertTrue(all(a > b for a, b in zip(heights, heights[1:])), (form, keys, heights))

    def test_names_used_twice(self):
        """Form NJ-2450 has one name for the wages of employers 2 and 3, and one for lines 4 and 5."""
        from states import STATES
        form = blank("nj-2450")
        page = STATES["NJ"].fill(form.parent, {"data": DATA}, "nj-2450", {"wages1": "111.00", "wages2": "222.00", "wages3": "333.00", "59": "4.00", "60": "5.00"})[0]
        at = {text: (round(x), round(y)) for x, y, text in written(page)}
        self.assertGreater(at["222.00"][1], at["333.00"][1])
        self.assertAlmostEqual(at["111.00"][0], at["222.00"][0], delta=1)          # both start at the left
        self.assertGreater(at["4.00"][1], at["5.00"][1])
        self.assertLess(at["4.00"][0], at["5.00"][0])


class Forms(NewJersey):
    def names(self, r):
        return [n for n, _ in pages(r)]

    def test_example(self):
        r = family()
        got = pages(r)
        self.assertEqual([n for n, _ in got], ["Form NJ-1040", "Schedule NJ-HCC", "Form NJ-2450 (James)"][:len(got)])
        text = " ".join(" ".join(t for _, _, t in written(p)) for p in got[0][1])
        for want in ("SAMPLE, MARIA T & JAMES", "100 EXAMPLE STREET APT 4B", "CHERRY HILL", "NJ", "08002", "SAMPLE, ANA", "SAMPLE, LEO"):
            self.assertIn(want, text)

    def test_ovals(self):
        """Ovals are filled in, not crossed."""
        from states.nj import NewJersey as state
        first = pages(family())[0][1]
        fields, blanks = state.MAPS["nj-1040"], PdfReader(str(blank("nj-1040"))).pages
        self.assertNotIn("X", [t for p in first for _, _, t in written(p)])
        self.assertIsInstance(fields["mfj"], str)
        self.assertEqual(len(blanks), 4)

    def test_which_forms(self):
        r = single(58000, sold_exempt_bonds=False, businesses=[{"income_taxes_deducted": 0}], business_loss_carryforward=100)
        r["sales"], r["businesses"] = [sale(9000, 5000)], [shop(5000)]
        self.assertEqual(self.names(r), ["Form NJ-1040", "Schedule NJ-DOP", "Schedule NJ-BUS-1", "Schedule NJ-BUS-2", "Schedule NJ-HCC", "a copy of your federal return", "Payment voucher NJ-1040-V"])
        self.assertEqual(self.names(single(9000)), ["Form NJ-1040"])
        r = TWO_JOBS()
        self.assertEqual(self.names(r)[:4], ["Form NJ-1040", "Schedule NJ-HCC", "Form NJ-2450 (Maria)", "Form NJ-2450 (James)"])
        r = single(58000)
        r["interest"] = [{"payer": "US Treasury", "amount": 10001, "us_treasury": 10001}]
        self.assertIn("Statement for New Jersey", self.names(r))

    def test_surviving_spouse(self):
        """The form asks for the year of the death. A number left over from last year's joint return doesn't print."""
        r = single(60000)
        r.update(filing_status="qss", spouse_death_year=2024, dependents=family()["dependents"][:1])
        first = pages(r)[0][1][0]
        fields = {name: box for name, box, *_ in pdfkit.widgets(PdfReader(str(blank("nj-1040"))).pages[0])}
        self.assertEqual(in_box(written(first), fields["undefined_3"]), "")
        del r["spouse_death_year"]
        self.missing(r, "spouse_death_year")

    def test_use_tax_line_is_never_blank(self):
        from states.nj import NewJersey as state
        found = written(pages(single(58000))[0][1][2])
        row = next(r for r in digit_rows(PdfReader(str(blank("nj-1040"))).pages[2]) if state.MAPS["nj-1040"]["51"][0] in [n for n, _ in r])
        self.assertEqual("".join(in_box(found, b) for _, b in row), "000")

    def test_mailing(self):
        """Refunds and returns with nothing due go to PO Box 555, and payments to 111."""
        owes = mail(single(58000))
        self.assertIn("PO Box 111", owes["address"])
        self.assertIn("State of New Jersey - TGI", owes["pay"])
        r = single(58000)
        r["w2s"][0]["state"][0]["tax"] = 1658
        self.assertIn("PO Box 555", mail(r)["address"])
        r["w2s"][0]["state"][0]["tax"] = 1800
        x = mail(r)
        self.assertIn("PO Box 555", x["address"])
        self.assertIn("W-2", json.dumps(x["attach"]))
        self.assertFalse(x.get("bank_where"))

    def test_mailing_steps(self):
        def steps(r):
            x = mail(r)
            return json.dumps([x.get("attach"), x.get("write")])
        self.assertNotIn("proof", steps(single(58000)))
        self.assertIn("proof of age", steps(born(single(58000), "1950-01-01")))
        self.assertIn("DD-214", steps(single(58000, veteran={"taxpayer": True})))
        self.assertIn("doctor", steps(single(58000, disabled={"taxpayer": True})))
        r = single(58000)
        r["w2s"][0]["state"][0]["tax"] = 1659
        self.assertIn("$1 or less", steps(r))
        self.assertIn("NJ-EZ Enroll", steps(single(58000, health_coverage={"all_year": True, "uninsured_now": ["taxpayer"], "get_covered_help": False})))


def TWO_JOBS():
    r = pair(0, 0)
    r["w2s"] = [w2(who, f"Employer {i}", 20000, ui_wf_swf=150, disability_insurance=200, family_leave=300) for i, who in enumerate(("taxpayer", "taxpayer", "spouse", "spouse"), 1)]
    return r


if __name__ == "__main__":
    unittest.main()
