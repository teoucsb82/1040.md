"""Pennsylvania. The expected numbers come from the 2025 PA-40 booklet's own examples and tables, or were worked out by hand from the forms."""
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
import setup_state  # noqa: E402


def blank(name):
    path = setup_state.folder(2025, "pennsylvania") / name
    if not path.exists():
        raise unittest.SkipTest("PA forms not downloaded")
    return path


def family(**pennsylvania):
    r = json.loads((ROOT / "examples/states/pa.json").read_text())
    r["pennsylvania"].update(pennsylvania)
    return r


def w2(owner, employer, wages, tax=0, box1=None):
    base = min(wages, 176100)
    return {"owner": owner, "employer": employer, "box1": wages if box1 is None else box1, "box2": 0, "box3": base, "box4": round(base * .062, 2), "box5": wages,
            "box6": round(wages * .0145 + max(0, wages - 200000) * .009, 2), "state": [{"state": "PA", "wages": wages, "tax": tax}]}


PLAIN = {"military_pay": {}, "job_expenses": [], "college_savings": [], "able_savings": [], "student_loan_interest": {"taxpayer": 0, "spouse": 0}, "use_tax": 0}


def single(wages=58000, **pennsylvania):
    r = json.loads((ROOT / "examples/single.json").read_text())
    f = family()
    r.update(address=f["address"], states=f["states"], w2s=[w2("taxpayer", "Example Books", wages)])
    r["pennsylvania"] = {**f["pennsylvania"], **PLAIN, "student_loan_interest": {"taxpayer": 0}, **pennsylvania}
    return r


def pair(a=0, b=0, **pennsylvania):
    """A couple with no children, and wages of a and b."""
    r = family(**PLAIN)
    r["pennsylvania"].update(pennsylvania)
    r.update(dependents=[], interest=[], w2s=[w2("taxpayer", "A", a)] * bool(a) + [w2("spouse", "B", b)] * bool(b))
    return r


def business(owner, receipts, **more):
    return {"owner": owner, "what": "Repairs", "code": "811490", "started_this_year": False, "cash_method": True, "materially_participates": True, "all_at_risk": True,
            "employees_or_equipment": False, "paid_contractors_600": False, "gross_receipts": receipts, **more}


def sale(proceeds, cost, owner=None, **more):
    x = {"broker": "Example Brokerage", "term": "long", "proceeds": proceeds, "cost": cost, "on_1099b": True, "basis_reported_to_irs": True}
    return dict(x, **({"owner": owner} if owner else {}), **more)


def everything(r):
    x = engine.compute(copy.deepcopy(r))
    if x["state_stops"]:
        raise AssertionError(x["state_stops"])
    return x


def pa(r):
    return everything(r)["states"]["PA"]


def stop(r):
    return engine.compute(copy.deepcopy(r))["state_stops"]["PA"]


class Income(unittest.TestCase):
    def test_flat_tax(self):
        L = pa(single())["L"]
        self.assertEqual((L["1a"], L["9"], L["11"], L["12"]), (58000, 58000, 58000, 1781))        # 58,000 x 3.07% = 1,780.60

    def test_retirement_deferrals_are_taxed(self):
        r = single()
        r["w2s"][0].update(box1=50000, box12={"D": 8000})
        self.assertEqual(pa(r)["L"]["1a"], 58000)

    def test_w2_problems_stop(self):
        r = single()
        r["w2s"][0]["state"] = [{"state": "NJ", "wages": 58000, "tax": 0}]
        self.assertIn("NJ", stop(r))
        r["w2s"][0]["state"] = []
        self.assertIn("Example Books", stop(r))
        r["w2s"][0]["state"] = [{"state": "PA", "tax": 100}]
        with self.assertRaisesRegex(engine.InputError, "wages"):
            engine.compute(r)

    def test_dave_was_paid_back_too_much(self):
        """The booklet's example for line 1b: $30,000 of pay, $3,000 of expenses, $3,500 paid back."""
        r = single(30000)
        r["pennsylvania"]["job_expenses"] = [{"owner": "taxpayer", "employer": "Example Books", "duties": "Sales", "overnight_travel": 3000, "reimbursed": 3500}]
        L = pa(r)["L"]
        self.assertEqual((L["1a"], L.get("1b", 0), L["1c"]), (30500, 0, 30500))

    def test_job_expenses(self):
        r = single()
        cost = {"owner": "taxpayer", "employer": "Example Books", "duties": "Sales", "union": "Local 1", "union_dues": 300.40, "tools": 100, "tools_what": "Cutters", "licenses": 50, "licenses_what": "License",
                "miles": 1000, "parking_and_tolls": 20, "meals": 30, "other": [{"what": "Background check", "amount": 40}], "reimbursed": 100}
        r["pennsylvania"]["job_expenses"] = [cost]
        st = pa(r)
        E = st["expenses"][0]
        self.assertEqual((E["5"], E["6"], E["15"], E["16"], E["H"], E["J"]), (450, 700, 750, 40, 1240, 1140))       # 1,000 miles at 70 cents
        self.assertEqual((st["L"]["1b"], st["L"]["1c"]), (1140, 56860))
        r["pennsylvania"]["job_expenses"] = [cost, cost]
        with self.assertRaisesRegex(engine.InputError, "one entry"):
            engine.compute(r)
        r["pennsylvania"]["job_expenses"] = [dict(cost, employer="Nobody")]
        with self.assertRaisesRegex(engine.InputError, "employer"):
            engine.compute(r)
        r["pennsylvania"]["job_expenses"] = [dict(cost, home_office=5)]
        with self.assertRaisesRegex(engine.InputError, "home_office"):
            engine.compute(r)
        r["pennsylvania"]["job_expenses"] = [dict(cost, overnight_travel=60000)]
        self.assertIn("more than", stop(r))

    def test_mary_and_ben(self):
        """The booklet's example of what spouses can't net: lines 4 and 5."""
        r = pair()
        r["businesses"] = [business("taxpayer", 5000), business("taxpayer", 0, expenses={"supplies": 4000}), business("spouse", 35000), business("spouse", 0, expenses={"supplies": 4000})]
        r["sales"] = [sale(9000, 0, "taxpayer"), sale(1000, 4000, "taxpayer"), sale(1000, 7000, "spouse")]
        r["qbi_loss_carryforward"] = 0
        r["pennsylvania"]["businesses"] = [{"income_taxes_deducted": 0, "home_office_costs": 0}] * 4
        L = pa(r)["L"]
        self.assertEqual((L["4"], L["5"], L["9"]), (32000, 6000, 38000))

    def test_losses_stay_in_their_line(self):
        r = single(40000)
        r["sales"] = [sale(1000, 9000)]
        L = pa(r)["L"]
        self.assertEqual((L["5"], L["9"]), (-8000, 40000))
        r = pair(40000)
        r["sales"] = [sale(1000, 3000, "taxpayer"), sale(1000, 2500, "spouse")]
        self.assertEqual(pa(r)["L"]["5"], -3500)
        r["sales"] = [sale(1000, 3000, "joint"), sale(5000, 2500, "joint")]
        self.assertEqual(pa(r)["L"]["5"], 500)
        r["sales"][1]["owner"] = "taxpayer"                     # 2,500 - 1,000 for one, a loss of 1,000 for the other
        self.assertEqual(pa(r)["L"]["5"], 1500)
        del r["sales"][0]["owner"]
        with self.assertRaisesRegex(engine.InputError, "owner"):
            engine.compute(r)

    def test_wash_sales_count_and_old_stock_stops(self):
        r = single()
        r["sales"] = [sale(1000, 3000, wash_sale_loss=2000, description="10 sh Example Co", acquired="2020-01-02", sold="2025-05-05")]
        self.assertEqual(pa(r)["L"]["5"], -2000)
        r["sales"][0]["acquired"] = "1970-01-02"
        self.assertIn("1971", stop(r))

    def test_corrected_cost(self):
        r = single()
        r["sales"] = [sale(5000, 0, correct_cost=4900, description="50 sh Example Co (RSU)", acquired="2020-01-02", sold="2025-05-05")]
        self.assertEqual(pa(r)["L"]["5"], 100)

    def test_interest(self):
        """Schedule A: Treasury interest comes out, other states' bonds go in."""
        r = single()
        r["interest"] = [{"payer": "Bank", "amount": 500}, {"payer": "Treasury", "amount": 300, "us_treasury": 300}]
        r["tax_exempt_interest"] = [{"payer": "Ohio bond", "amount": 200, "pennsylvania_exempt": 0, "from_fund": False}, {"payer": "Pittsburgh bond", "amount": 150, "pennsylvania_exempt": 150, "from_fund": False}]
        st = pa(r)
        self.assertEqual(st["L"]["2"], 700)
        A = st["A"]["taxpayer"]
        self.assertEqual([A.get(k) for k in ("1", "2", "4", "6", "7", "9", "10", "16")], [800, 350, 1150, 150, 300, 450, 700, 700])
        r["interest"], r["tax_exempt_interest"] = r["interest"][:1], []
        self.assertEqual((pa(r)["L"]["2"], pa(r)["A"]), (500, {}))
        r["tax_exempt_interest"] = [{"payer": "Ohio bond", "amount": 200}]
        with self.assertRaisesRegex(engine.InputError, "from_fund"):
            engine.compute(r)

    def test_dividends(self):
        """Schedule B: capital gain distributions are dividends here, and the government bond part of a fund comes out."""
        r = single()
        r["dividends"] = [{"payer": "Fund", "ordinary": 1000, "qualified": 400, "capital_gain_distributions": 600, "pennsylvania_exempt": 250}]
        r["tax_exempt_interest"] = [{"payer": "Muni fund", "amount": 400, "pennsylvania_exempt": 100, "from_fund": True}]
        st = pa(r)
        B = st["B"]["taxpayer"]
        self.assertEqual([B.get(k) for k in ("1", "3", "5", "6", "7", "10", "12")], [1000, 350, 350, 650, 400, 600, 1650])
        self.assertEqual((st["L"]["3"], st["L"].get("5", 0), st["L"]["9"]), (1650, 0, 59650))
        del r["dividends"][0]["pennsylvania_exempt"]
        with self.assertRaisesRegex(engine.InputError, "pennsylvania_exempt"):
            engine.compute(r)

    def test_spouses_split_joint_interest(self):
        r = pair(40000)
        r["interest"] = [{"payer": "Bank", "owner": "joint", "amount": 101}, {"payer": "Treasury", "owner": "spouse", "amount": 50, "us_treasury": 50}]
        st = pa(r)
        self.assertEqual((st["A"]["taxpayer"]["1"], st["A"]["spouse"]["1"], st["A"]["spouse"]["16"], st["L"]["2"]), (51, 100, 50, 101))
        r["interest"][1]["owner"] = "joint"
        self.assertEqual(list(pa(r)["A"]), ["joint"])

    def test_retirement(self):
        r = single(retirement_plans_qualify=True)
        r["retirement_income"] = [{"payer": "Fund", "owner": "taxpayer", "kind": "pension", "code": "7", "box1": 20000, "box2a": 20000, "pennsylvania_withheld": 100}]
        L = pa(r)["L"]
        self.assertEqual((L["1a"], L["13"]), (58000, 100))
        r["pennsylvania"]["retirement_plans_qualify"] = False
        self.assertIn("annuit", stop(r))
        del r["pennsylvania"]["retirement_plans_qualify"]
        with self.assertRaisesRegex(engine.InputError, "retirement_plans_qualify"):
            engine.compute(r)

    def test_early_withdrawal_is_pay(self):
        r = single()
        r["retirement_income"] = [{"payer": "Fund", "owner": "taxpayer", "kind": "pension", "code": "1", "box1": 9000, "box2a": 9000, "early_exception": False}]
        with self.assertRaisesRegex(engine.InputError, "pennsylvania_taxable"):
            engine.compute(r)
        r["retirement_income"][0]["pennsylvania_taxable"] = 2500
        self.assertEqual(pa(r)["L"]["1a"], 60500)
        r["retirement_income"][0]["pennsylvania_taxable"] = 9500
        with self.assertRaisesRegex(engine.InputError, "more than"):
            engine.compute(r)

    def test_not_taxed(self):
        r = single()
        r["ssa_1099"] = [{"owner": "taxpayer", "box5": 20000, "includes_earlier_years": False}]
        r["unemployment"] = [{"owner": "taxpayer", "amount": 4000}]
        self.assertEqual(pa(r)["L"]["9"], 58000)

    def test_job_expenses_stop_when_the_pay_is_not_taxed(self):
        """Booklet, PDF page 15: spouses can't use each other's expenses."""
        cost = {"owner": "taxpayer", "employer": "A", "duties": "Sales", "union": "Local 1", "union_dues": 540, "reimbursed": 0}
        r = pair(30000, 50000, military_pay={"taxpayer": 30000}, job_expenses=[cost])
        self.assertIn("job expenses are more than", engine.compute(r)["state_stops"]["PA"])
        r["pennsylvania"]["military_pay"] = {"taxpayer": 29000}
        self.assertEqual(engine.compute(r)["states"]["PA"]["L"]["1c"], 50460)

    def test_military_pay(self):
        r = single()
        r["pennsylvania"]["military_pay"] = {"taxpayer": 8000}
        L = pa(r)["L"]
        self.assertEqual(L["1a"], 50000)

    def test_business_differences(self):
        """Meals count in full, and income taxes and the federal flat home office amount don't."""
        r = single(20000)
        r["businesses"] = [business("taxpayer", 30000, expenses={"taxes_and_licenses": 700, "supplies": 1000, "contract_labor": 500}, meals=400, other_expenses=[{"description": "Postage", "amount": 60}],
                                    home_office={"home_square_feet": 1000, "office_square_feet": 100, "regular_exclusive_all_year": True})]
        r["qbi_loss_carryforward"] = 0
        with self.assertRaisesRegex(engine.InputError, "businesses"):
            engine.compute(r)
        r["pennsylvania"]["businesses"] = [{"income_taxes_deducted": 200, "home_office_costs": 900}]
        st = pa(r)
        C = st["C"][0]
        self.assertEqual((C["27"], C["28"], C["29"], C["31"], C["37"], C["38"], C["39"]), (500, 1000, 500, 400, 960, 3360, 26640))
        self.assertEqual((st["L"]["4"], st["L"]["9"]), (26640, 46640))

    def test_crypto_rewards_stop(self):
        r = single()
        r.update(digital_assets=True, digital_income=[{"source": "Staking", "amount": 40}])
        self.assertIn("ewards", stop(r))

    def test_flags_stop(self):
        self.assertIn("1971", stop(family(special_income=True)))
        self.assertIn("another state", stop(family(other_credits=True)))


NOTHING = {"alimony": 0, "insurance_and_inheritances": 0, "gifts_and_prizes": 0, "other_military_pay": 0, "home_sale_gain": 0, "education_grants": 0, "pretax_health_plan": 0, "other_support": 0}
CHILD = {"first": "Ana", "last": "Sample", "relationship": "Daughter", "birth_date": "2018-02-01", "qualifying_child": True, "lived_with_you_over_half_year": True, "in_us": True,
         "full_time_student": False, "disabled": False, "months_lived_with_you": 12}


class Credits(unittest.TestCase):
    def test_example(self):
        """Worked by hand on the blank forms."""
        x = everything(family())
        st = x["states"]["PA"]
        L, S = st["L"], st["S"]
        self.assertEqual((L["1a"], L["1b"], L["1c"], L["2"], L["9"]), (33500, 540, 32960, 62, 33022))
        self.assertEqual((L["10"], st["O"]["code"], L["11"], L["12"]), (600, "T", 32422, 995))       # 995.36
        self.assertEqual((S["2"], S["5"], S["11"], S["15"], L["21"]), (40, 300, 33362, 40, 398))      # over $33,250, not over $33,500
        self.assertEqual((L["13"], L["24"], L["25"], L["29"]), (1028, 1426, 17, 414))
        self.assertEqual((st["refund"], st["owed"]), (414, 0))

    def test_forgiveness_tables(self):
        """Every row of both printed tables in the Schedule SP instructions."""
        from states.pa import forgiven
        table = engine.load(2025, "pennsylvania")["forgiveness"]
        one = [6500, 16000, 25500, 35000, 44500, 54000, 63500, 73000, 82500, 92000]
        two = [13000, 22500, 32000, 41500, 51000, 60500, 70000, 79500, 89000, 98500]
        for married, firsts in ((False, one), (True, two)):
            for children, first in enumerate(firsts):
                for step in range(10):
                    top = first + 250 * step
                    self.assertEqual(forgiven(top, married, children, table), 100 - 10 * step, (married, children, top))
                    self.assertEqual(forgiven(top + 1, married, children, table), 90 - 10 * step, (married, children, top + 1))

    def test_forgiveness_questions_only_when_it_could_help(self):
        r = single(8751)
        del r["pennsylvania"]["forgiveness"]
        self.assertEqual(pa(r)["L"].get("21", 0), 0)
        r = single(8750)
        del r["pennsylvania"]["forgiveness"]
        with self.assertRaisesRegex(engine.InputError, "forgiveness"):
            engine.compute(r)
        r["pennsylvania"]["forgiveness"] = dict(NOTHING)
        self.assertEqual(pa(r)["L"]["21"], 27)                  # 268.63 is 269, and a tenth of it
        r["pennsylvania"]["forgiveness"]["pretax_health_plan"] = 1
        self.assertEqual(pa(r)["L"].get("21", 0), 0)

    def test_forgiveness_when_someone_claims_you(self):
        r = single(5000, forgiveness=dict(NOTHING))
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        with self.assertRaisesRegex(engine.InputError, "parents_get_forgiveness"):
            engine.compute(r)
        r["pennsylvania"]["forgiveness"]["parents_get_forgiveness"] = False
        self.assertEqual(pa(r)["L"].get("21", 0), 0)
        r["pennsylvania"]["forgiveness"]["parents_get_forgiveness"] = True
        self.assertIn("Schedule SP", stop(r))

    def test_only_children_count(self):
        r = pair(20000, 0, forgiveness=dict(NOTHING))
        r["dependents"] = [dict(CHILD, relationship=x) for x in ("Stepson", "Niece")]
        S = pa(r)["S"]
        self.assertEqual((len(S["children"]), S["15"]), (1, 100))
        r["dependents"] = [dict(CHILD, relationship="Niece")]
        self.assertEqual(pa(r)["L"].get("21", 0), 0)

    def test_death_benefit_counts_for_forgiveness(self):
        r = single(6000, forgiveness=dict(NOTHING), retirement_plans_qualify=True)
        r["retirement_income"] = [{"payer": "Fund", "owner": "taxpayer", "kind": "pension", "code": "4", "box1": 1000, "box2a": 1000}]
        S = pa(r)["S"]
        self.assertEqual((S["4"], S["11"], S["15"]), (1000, 7000, 80))

    def test_separated_parent_stops(self):
        r = family(forgiveness=dict(NOTHING))
        r.update(filing_status="hoh", married_but_lived_apart=True, w2s=r["w2s"][:1])
        r["pennsylvania"]["student_loan_interest"] = {"taxpayer": 0}
        del r["spouse"]
        r["retirement_savings"].pop("spouse")
        self.assertIn("separate", stop(r))

    def test_other_deductions(self):
        """Schedule O: each spouse has their own limits, and can't deduct more than their own income."""
        r = pair(50000, 1200)
        r["pennsylvania"].update(college_savings=[{"beneficiary": "Ana Sample", "taxpayer": 25000, "spouse": 1000}], student_loan_interest={"taxpayer": 4000, "spouse": 700})
        st = pa(r)
        O = st["O"]
        self.assertEqual((O["taxpayer"]["2"], O["taxpayer"]["7"], O["taxpayer"]["8"], O["taxpayer"]["10"]), (19000, 2500, 21500, 21500))
        self.assertEqual((O["spouse"]["2"], O["spouse"]["7"], O["spouse"]["8"], O["spouse"]["9"], O["spouse"]["10"]), (1000, 700, 1700, 1200, 1200))
        self.assertEqual((O["code"], st["L"]["10"], st["L"]["11"]), ("C", 22700, 51200 - 22700))

    def test_able_and_hsa(self):
        r = single()
        r["pennsylvania"]["able_savings"] = [{"beneficiary": "Leo Sample", "taxpayer": 3000}]
        self.assertEqual((pa(r)["L"]["10"], pa(r)["O"]["code"]), (3000, "A"))
        r["hsa"] = [{"owner": "taxpayer", "coverage_by_month": ["self"] * 12, "contributions": 2000, "distributions": 500, "medical_expenses": 100, "failed_testing_period": False, "funded_from_ira": False, "disabled": False}]
        st = pa(r)
        self.assertEqual((st["O"]["taxpayer"]["6"], st["L"]["10"], st["O"]["code"]), (2000, 5000, "C"))
        self.assertEqual((st["A"]["taxpayer"]["14"], st["L"]["2"]), (400, 400))
        r["pennsylvania"]["able_savings"][0]["taxpayer"] = 19001
        self.assertIn("19,000", stop(r))

    def test_child_care(self):
        """$6,000 of care for two children: the federal percent is 20% at higher incomes, and 22% at $40,000."""
        def couple(a, b, children=2, cost=3000):
            r = pair(a, b, forgiveness=dict(NOTHING))
            r["dependents"] = [dict(CHILD, first=n) for n in ("Ana", "Leo")[:children]]
            r["care"] = {"providers": [{"name": "Example Daycare", "address": "1 Example Rd, Carlisle PA 17013", "paid": cost * children, "tax_exempt": False, "household_employee": False, "relative_who_cannot_count": False}],
                         "people": [{"who": f"dependent {i + 1}", "expenses": cost, "cannot_care_for_self": False} for i in range(children)]}
            return pa(r)
        st = couple(60000, 40000)
        self.assertEqual((st["K"]["2"], st["L"]["23"]), (1200, 1200))              # 20% of 6,000
        self.assertEqual(couple(20000, 20000)["L"]["23"], 1320)                    # 22% of 6,000
        self.assertEqual(couple(13000, 10000)["L"].get("23", 0), 0)                # no federal credit, so none here
        self.assertEqual(couple(60000, 40000, 1)["L"]["23"], 600)
        self.assertEqual(couple(60000, 40000, 1, 1000)["L"]["23"], 200)

    def test_use_tax_table(self):
        """Table 1 in the booklet, every row and its top amounts."""
        from states import STATES
        tables = engine.load(2025, "pennsylvania")["use_tax_tables"]
        tops = (15000, 30000, 50000, 75000, 100000, 150000, 200000)
        for area, want, most in (("philadelphia", (8, 17, 22, 30, 43, 59, 76), 100), ("allegheny", (7, 14, 19, 26, 37, 52, 66), 88), ("other", (6, 12, 17, 23, 32, 44, 57), 75)):
            got = [STATES["PA"].use_tax({"use_tax": "table"}, x, tables[area]) for x in tops]
            self.assertEqual(got, list(want))
            self.assertEqual([STATES["PA"].use_tax({"use_tax": "table"}, x + 1, tables[area]) for x in tops[:-1]], list(want[1:]))
            self.assertEqual(STATES["PA"].use_tax({"use_tax": "table"}, 900000, tables[area]), most)
        r = single(use_tax="table")
        for county, want in (("Philadelphia", 30), ("Allegheny", 26), ("Erie", 23)):
            r["address"]["county"] = county
            self.assertEqual(pa(r)["L"]["25"], want)
        r["address"]["county"] = ""
        with self.assertRaisesRegex(engine.InputError, "county"):
            engine.compute(r)

    def test_payments(self):
        r = single(credit_from_last_year=40)
        r["w2s"][0]["state"][0]["tax"] = 1500
        r["estimated_payments"]["pennsylvania"] = 200
        r["interest"] = [{"payer": "Bank", "amount": 0, "pennsylvania_withheld": 3}]
        r["pennsylvania"]["extension_payment"] = 10
        st = pa(r)
        self.assertEqual([st["L"][k] for k in ("13", "14", "15", "16", "18", "24", "26", "28")], [1503, 40, 200, 10, 250, 1753, 28, 28])
        self.assertEqual((st["owed"], st["refund"]), (28, 0))

    def test_a_dollar_is_left_alone(self):
        for tax, line in ((1780, "28"), (1782, "29")):
            r = single()
            r["w2s"][0]["state"][0]["tax"] = tax
            st = pa(r)
            self.assertEqual((st["L"][line], st["owed"], st["refund"]), (1, 0, 0))

    def test_big_payment_warning(self):
        self.assertTrue(any("electronic" in n for n in everything(single(500000))["notes"]))

    def test_working_pennsylvanians_credit(self):
        """10% of the federal earned income credit. The state adds it, so it isn't on the form."""
        r = family()
        x = everything(r)
        credit = x["federal"]["f1040"]["27a"]
        self.assertGreater(credit, 1000)
        self.assertEqual(x["states"]["PA"]["working"], int(credit / 10 + .5))
        self.assertTrue(any("Working Pennsylvanians" in n for n in x["notes"]))
        self.assertEqual(pa(single())["working"], 0)


PRIVATE = {"taxpayer_ssn": "000123456", "spouse_ssn": "000987654", "dependent_ssns": ["000112222", "000113333"], "employer_ids": ["001234567", "007654321"], "care_provider_ids": ["001112222"]}


def pages(r):
    """{form name: text of its pages}, with our values printed on them."""
    from states import STATES
    blank("2025_pa-40.pdf")
    x = everything(r)
    out = STATES["PA"].forms(r, x["federal"], x["states"]["PA"], PRIVATE, setup_state.folder(2025, "pennsylvania"))
    return [(name, " ".join(p.extract_text() for p in ps or [])) for name, ps in out], x


def mail(r):
    from states import STATES
    x = everything(r)
    return STATES["PA"].filing(r, x["federal"], x["states"]["PA"], PRIVATE)


def boxes(r):
    """{form: the values that go on it}, without drawing them."""
    from states.pa import Pennsylvania

    class Copy(Pennsylvania):
        def fill(self, folder, st, form, values):
            got[form] = values
            return []
    got, x = {}, everything(r)
    Copy().forms(r, x["federal"], x["states"]["PA"], PRIVATE, None)
    return got


class Paper(unittest.TestCase):
    def test_found_by_looking_at_the_pages(self):
        r = pair(60000, 40000, extension_payment=5)
        r["address"]["apt"] = "4B"
        r["dependents"] = [dict(CHILD)]
        r["care"] = {"providers": [{"name": "Example Daycare", "address": "1 Example Rd, Carlisle PA 17013", "paid": 3000, "tax_exempt": False, "household_employee": False, "relative_who_cannot_count": False}],
                     "people": [{"who": "dependent 1", "expenses": 3000, "cannot_care_for_self": False}]}
        got = boxes(r)
        self.assertNotIn("30", got["pa-40"])                    # no 0 refund when they owe
        self.assertEqual(got["pa-40"]["street"], "100 EXAMPLE STREET 4B")
        self.assertTrue(got["pa-40"]["extension"])
        self.assertEqual(got["schedule-dc"]["p1_address"], ["", "1 Example Rd", "Carlisle PA 17013", ""])      # the box is taller than its two ruled rows
        self.assertIn('"2025 PA-40 V"', mail(r)["pay"])
        got = boxes(family())
        self.assertNotIn("12", got["schedule-ue"])              # no stray zeros
        self.assertEqual([got["schedule-sp"][k] for k in ("3", "4", "7", "8", "9", "10")], [0] * 6)         # Schedule SP asks for zeros
        self.assertFalse(got["pa-40"].get("extension"))
        self.assertFalse(boxes(single())["pa-40"]["sp_ssn"])    # a leftover number in the private file stays off

    def test_boxes_run_down_the_page(self):
        """Some of Pennsylvania's box names describe a different line. So check where each box is, not what it's called."""
        from states.pa import Pennsylvania
        orders = {("pa-40", 0): "1a 1b 1c 2 3 4 5 9 10 11", ("pa-40", 1): "12 13 14 15 16 18 20 21 23 24 25 26 28 29 30", ("schedule-a", 0): "1 2 4 6 7 9 10 14 16", ("schedule-b", 0): "1 3 5 6 7 10 12",
                  ("schedule-sp", 1): "1 2 3 4 5 7 8 9 10 11 12 14 15 16", ("schedule-o", 0): "t2 t4 t6 t7 t8 t9 t10", ("schedule-dc", 0): "1 2", ("schedule-d", 0): "3 12",
                  ("schedule-ue", 0): "1 2 3 4 5 6 11 12 13 15 16 A B C H I J", ("schedule-c", 0): "1a 1b 1c 2 3 4 5", ("schedule-c", 1): "c1 c2a c2c c4 c5 c6 c7 c8"}
        for (form, page), keys in orders.items():
            path = blank(json.loads((ROOT / "skills/do-my-taxes/data/2025/pennsylvania.json").read_text())["forms"][form]["url"].rsplit("/", 1)[-1])
            at = {name: box for name, box, *_ in pdfkit.widgets(PdfReader(str(path)).pages[page], full=True)}
            heights = [at[Pennsylvania.MAPS[form][k]][1] for k in keys.split()]
            self.assertTrue(all(a > b for a, b in zip(heights, heights[1:])), (form, heights))
        o = Pennsylvania.MAPS["schedule-o"]
        at = {name: box for name, box, *_ in pdfkit.widgets(PdfReader(str(blank("2025_pa-40o.pdf"))).pages[0], full=True)}
        for k in ("2", "4", "6", "7", "8", "9", "10"):
            self.assertLess(at[o[f"t{k}"]][0], at[o[f"s{k}"]][0])
            self.assertAlmostEqual(at[o[f"t{k}"]][1], at[o[f"s{k}"]][1], delta=3)

    def test_example_forms(self):
        got, _ = pages(family())
        self.assertEqual([n for n, _ in got], ["Form PA-40", "Schedule UE (Maria, Example Hospital)", "Schedule A", "Schedule O", "Schedule SP", "a copy of your federal return"])
        text = dict(got)
        for want in ("SAMPLE", "MARIA", "CARLISLE", "000123456", "21110", "33,022", "32,422", "995", "398", "1,028", "414"):
            self.assertIn(want, text["Form PA-40"])
        self.assertIn("33,362", text["Schedule SP"])
        self.assertIn(".40", text["Schedule SP"])

    def test_spouses_get_their_own_schedules(self):
        r = pair(40000, 30000)
        r["interest"] = [{"payer": "Treasury", "owner": "spouse", "amount": 50, "us_treasury": 50}, {"payer": "Bank", "owner": "joint", "amount": 100}]
        r["sales"] = [sale(1000, 3000, "taxpayer"), sale(9000, 2500, "spouse")]
        got, _ = pages(r)
        self.assertEqual([n for n, _ in got], ["Form PA-40", "Schedule A (Maria)", "Schedule A (James)", "Schedule D (Maria)", "Schedule D (James)", "Form PA-40 V"])
        text = dict(got)
        self.assertIn("2,000", text["Schedule D (Maria)"])
        self.assertNotIn("(2,000)", text["Schedule D (Maria)"])         # the oval says it's a loss
        self.assertIn("6,500", text["Form PA-40"])

    def test_mailing(self):
        x = mail(family())
        self.assertEqual(x["address"][2], "3 REVENUE PLACE")
        self.assertEqual(mail(single())["address"][2], "1 REVENUE PLACE")
        r = single()
        r["w2s"][0]["state"][0]["tax"] = 1781
        self.assertEqual(mail(r)["address"][2], "2 REVENUE PLACE")
        steps = json.dumps(x)
        self.assertIn("W-2", steps)
        self.assertFalse(x.get("bank_where"))           # no direct deposit from a paper return

    def test_mailing_steps(self):
        def steps(r):
            x = mail(r)
            return json.dumps([x.get("attach"), x.get("write")])
        r = single()
        r["w2s"][0].update(state=[{"state": "PA", "wages": 50000, "tax": 1700}])
        self.assertIn("RW", steps(r))                   # box 16 is under box 5
        self.assertIn("3.07%", steps(r))                # 1,700 is over 1,535
        self.assertNotIn("RW", steps(single()))
        r = single(retirement_plans_qualify=True)
        r["retirement_income"] = [{"payer": "Fund", "owner": "taxpayer", "kind": "pension", "code": "7", "box1": 20000, "box2a": 20000}]
        self.assertIn("1099-R", steps(r))
        r = single()
        r["pennsylvania"]["military_pay"] = {"taxpayer": 100}
        self.assertIn("orders", steps(r))


class FullNames(unittest.TestCase):
    """Pennsylvania's box names have periods, which PDF readers split. Three boxes end up called " Loss"."""

    def test_each_loss_oval_fills_alone(self):
        path = blank("2025_pa-40.pdf")
        names = [n for n, *_ in pdfkit.widgets(PdfReader(str(path)).pages[0], full=True)]
        self.assertEqual([names.count(f"{i}. Loss") for i in (4, 5, 6)], [1, 1, 1])
        page = pdfkit.fill(path, {"x": "5. Loss/none"}, {"x": True}, full=True)[0]
        self.assertEqual(page.extract_text().count("X"), PdfReader(str(path)).pages[0].extract_text().count("X") + 1)


if __name__ == "__main__":
    unittest.main()
