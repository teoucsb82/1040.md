"""Alabama. The expected numbers were worked out by hand from the 2025 Form 40 booklet, its tax table (pages 25 to 30) and the schedules."""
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
from states import FEDERAL_COPY, STATES, al  # noqa: E402

EXAMPLE = json.loads((ROOT / "examples/states/al.json").read_text())
DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/alabama.json").read_text())
KID = EXAMPLE["dependents"][0]
HEAD = {"person": "Ana Sample", "relationship": "Daughter", "kind": "child", "home": "rent", "lived_with_them": True, "paid_over_half_support": True, "ever_married": False}


def w2(wages, owner="taxpayer", here=None, held=0, **more):
    return dict({"owner": owner, "employer": "Example Mill", "box1": wages, "box2": 0, "box3": min(wages, 176100), "box4": round(min(wages, 176100) * .062, 2), "box5": wages, "box6": round(wages * .0145, 2),
                 "state": [{"state": "AL", "wages": wages if here is None else here, "tax": held}]}, **more)


def one(wages=60000, held=2500, status="single", alabama=None, **changes):
    """One person with a job and nothing else. alabama changes answers in that section."""
    r = copy.deepcopy(EXAMPLE)
    if status != "mfj":
        del r["spouse"]
    r.update(filing_status=status, dependents=[], interest=[], retirement_income=[], itemized_deductions={}, extra_deductions={}, w2s=[w2(wages, held=held)] if wages else [])
    if status == "hoh":
        r.update(dependents=[copy.deepcopy(KID)], qualifying_person="Ana Sample", paid_over_half_cost_of_home=True, unmarried_or_lived_apart=True)
        r["alabama"]["head_of_family"] = copy.deepcopy(HEAD)
    if status == "qss":
        r.update(dependents=[copy.deepcopy(KID)], spouse_death_year=2024, paid_over_half_cost_of_home=True)
    r["alabama"].update({"job_expenses": [], "tax_and_investment_costs": [], "college_savings": 0, "untaxed_purchases": {}, **copy.deepcopy(alabama or {})})
    r.update(copy.deepcopy(changes))
    return r


def pension(amount, kind="taxable", **more):
    return dict({"payer": "Example Plan", "owner": "taxpayer", "kind": "pension", "code": "7", "box1": amount, "box2a": amount, "rolled_over": 0, "alabama_kind": kind}, **more)


def ira(amount, kind="taxable", **more):
    return dict({"payer": "Example IRA", "owner": "taxpayer", "kind": "ira", "code": "7", "box1": amount, "rolled_over": 0, "nondeductible_contributions": False, "converted_to_roth": False, "alabama_kind": kind}, **more)


def sale(proceeds, cost, term="long", **more):
    return dict({"broker": "Example Brokerage", "term": term, "proceeds": proceeds, "cost": cost, "on_1099b": True, "basis_reported_to_irs": True}, **more)


def run(r):
    x = engine.compute(copy.deepcopy(r))
    return x, x["states"].get("AL")


def state(r):
    x, st = run(r)
    assert st, x["state_stops"]
    return st


def lines(r, form="Form 40"):
    return {k: v for k, (_, v) in state(r)["sheets"].get(form, {}).items()}


def notes(r):
    x, st = run(r)
    assert st, x["state_stops"]
    return " ".join(n for n in x["notes"] if "Alabama" in n)


def older(r, born="1955-03-04"):
    r["taxpayer"]["birth_date"] = born
    return r


class Base(unittest.TestCase):
    def check(self, got, **want):
        self.assertEqual({k: got.get(k, 0) for k in want}, want)

    def lines(self, r, want, form="Form 40"):
        got = lines(r, form)
        self.assertEqual({k: got.get(k, 0) for k in want}, want)

    def stops(self, r, words):
        x, st = run(r)
        self.assertIsNone(st)
        self.assertRegex(x["state_stops"]["AL"], words)

    def asks(self, r, words):
        with self.assertRaisesRegex(engine.InputError, words):
            run(r)


class Tax(Base):
    def test_against_the_printed_table(self):
        """Booklet pages 25 to 30: (at least, single, married filing jointly)."""
        for low, single, joint in ((0, 0, 0), (49, 0, 0), (50, 1, 1), (99, 1, 1), (100, 3, 3), (400, 9, 9), (500, 12, 11), (900, 28, 19), (1000, 32, 22), (3000, 113, 102), (6000, 263, 223), (23360, 1128, 1088), (99999, 4958, 4918)):
            self.assertEqual((al.income_tax(low, "single", DATA), al.income_tax(low, "hoh", DATA), al.income_tax(low, "mfj", DATA)), (single, single, joint), low)

    def test_worksheet_over_100000(self):
        """Page 30: 5% of what's over 100,000, plus 4,958 or 4,918. 5% of 23,450 is 1,172.50, which rounds up."""
        self.assertEqual(al.income_tax(100000, "single", DATA), 4958)
        self.assertEqual(al.income_tax(123450, "single", DATA), 6131)          # 6,130.50
        self.assertEqual(al.income_tax(123450, "mfj", DATA), 6091)

    def test_nothing_to_tax(self):
        self.assertEqual(al.income_tax(-5000, "single", DATA), 0)


class Deductions(Base):
    def test_standard_deduction_chart(self):
        """Page 9, at the edges of its rows."""
        for status, rows in {"single": ((-900, 3000), (0, 3000), (25999, 3000), (26000, 2975), (26499, 2975), (26500, 2950), (30750, 2750), (35499, 2525), (35500, 2500), (90000, 2500)),
                             "mfj": ((0, 8500), (25999, 8500), (26000, 8325), (26500, 8150), (30750, 6750), (35000, 5175), (35499, 5175), (35500, 5000), (200000, 5000)),
                             "hoh": ((25999, 5200), (26000, 5065), (30750, 3850), (35499, 2635), (35500, 2500))}.items():
            for agi, want in rows:
                self.assertEqual(al.standard_deduction(agi, status, DATA), want, (status, agi))

    def test_a_worker_with_the_standard_deduction(self):
        """20,000 of pay. FICA is 1,240 + 290 = 1,530, less than 3,000. Federal: 20,000 - 15,750 = 4,250, taxed 428.
        15: 3,000 + 428 + 1,500 = 4,928. 16: 15,072. The 15,000 row is 713. Refund 800 - 713 = 87."""
        self.lines(one(20000, 800), {"5a": 800, "5b": 20000, "8": 20000, "10": 20000, "11": 3000, "12": 428, "13": 1500, "15": 4928, "16": 15072, "17": 713, "18": 713, "21": 713, "22": 800, "27": 800, "29": 800, "32": 87, "35": 87})

    def test_fica_alone_can_beat_the_standard_deduction(self):
        """60,000 of pay: 3,720 + 870 = 4,590 of FICA against 2,500. Federal: 44,250 is taxed 5,075.
        15: 4,590 + 5,075 + 1,500 = 11,165. 16: 48,835. The 48,800 row is 10 + 100 + 5% of 45,850 = 2,402.50, so 2,403."""
        self.lines(one(), {"11": 4590, "12": 5075, "15": 11165, "16": 48835, "17": 2403, "35": 97})
        self.lines(one(), {"6": 4590, "9": 4590, "27": 4590}, "Alabama Schedule A")

    def test_deductions_have_to_be_complete(self):
        self.asks(one(alabama={"all_deductions_listed": False}), "all_deductions_listed")

    def test_medical_over_four_percent_and_care_insurance(self):
        """4% of 60,000 is 2,400. 5,000 of medical bills has 1,200 of long-term care premiums in it: 3,800 - 2,400 = 1,400. The premiums really cost 1,500, all on line 26."""
        r = one(alabama={"long_term_care_premiums": 1500, "long_term_care_in_medical_expenses": 1200}, itemized_deductions={"medical_expenses": 5000})
        self.lines(r, {"1": 3800, "2": 60000, "3": 2400, "4": 1400, "26": 1500, "27": 1400 + 4590 + 1500}, "Alabama Schedule A")
        del r["alabama"]["long_term_care_in_medical_expenses"]
        self.asks(r, "long_term_care_in_medical_expenses")

    def test_taxes(self):
        """5: 2,000. 6: 4,590 of FICA and 700 of self-employment tax paid in 2025 for 2024. 7: 300. 8: 150 of property tax and 600 of city occupational tax. State income tax never counts."""
        r = one(alabama={"self_employment_tax_paid": 700, "railroad_tier_1_tax": 300}, itemized_deductions={"real_estate_tax": 2000, "personal_property_tax": 150, "other_state_income_tax": 5000})
        r["w2s"][0]["state"][0]["local_tax"] = 600
        self.lines(r, {"5": 2000, "6": 5290, "7": 300, "8": 750, "9": 8340}, "Alabama Schedule A")

    def test_property_tax_over_the_federal_limit(self):
        self.stops(one(200000, itemized_deductions={"real_estate_tax": 40001}), "property tax")

    def test_two_employers_and_too_much_social_security(self):
        """Two jobs at 120,000 take 14,880 of Social Security tax. The most is 176,100 x 6.2% = 10,918.20, so 3,961.80 comes back on the federal return.
        6: 14,880 + 3,480 of Medicare tax - 3,962 = 14,398."""
        r = one(w2s=[w2(120000), w2(120000, employer="Example Bank")])
        self.lines(r, {"6": 14398}, "Alabama Schedule A")

    def test_extra_medicare_tax_withheld_is_left_out(self):
        """250,000 of pay from one job: 1.45% is 3,625 and the extra 0.9% over 200,000 is 450. The 450 is credited on the federal return."""
        r = one(w2s=[w2(250000, box6=4075)])
        self.lines(r, {"6": 10918 + 3625}, "Alabama Schedule A")
        self.assertIn("extra Medicare tax", notes(r))

    def test_car_loan_interest(self):
        """Page 31. Income 104,500: 4,500 over makes 5 steps of 200. 3,000 - 1,000 = 2,000."""
        r = one(104500, extra_deductions={"car_loans": [{"vin": "1ABCD23EFGH456789", "interest": 3000, "alabama_bought": "2025-03-10"}]})
        self.lines(r, {"11a": 3000, "11c": 2000, "14": 2000}, "Alabama Schedule A")
        self.lines(r, {"1": 3000, "2": 3000, "3": 104500, "4": 100000, "5": 4500, "6": 5, "7": 1000, "8": 2000}, "Qualified Vehicle Loan Interest Worksheet")
        r["extra_deductions"]["car_loans"][0]["alabama_bought"] = "2024-12-10"
        self.asks(r, "alabama_bought")
        del r["extra_deductions"]["car_loans"][0]["alabama_bought"]
        self.asks(r, "alabama_bought")

    def test_car_loan_limit(self):
        r = one(w2s=[w2(70000)], extra_deductions={"car_loans": [{"vin": "1ABCD23EFGH456789", "interest": 7000, "alabama_bought": "2025-03-10"}, {"vin": "2ABCD23EFGH456789", "interest": 4000, "alabama_bought": "2025-04-10"}]})
        self.lines(r, {"11a": 7000, "11b": 4000, "11c": 10000}, "Alabama Schedule A")

    def test_job_costs_over_two_percent(self):
        """2% of 60,000 is 1,200. 900 of union dues and 500 of tax preparation: 1,400 - 1,200 = 200."""
        r = one(alabama={"job_expenses": [{"what": "Union dues", "amount": 899.6}], "tax_and_investment_costs": [{"what": "Tax preparation", "amount": 500, "document": "bill.pdf"}]})
        self.lines(r, {"20": 900, "21": 500, "22": 1400, "23": 1200, "24": 200, "27": 4790}, "Alabama Schedule A")

    def test_gifts_and_mortgage(self):
        r = one(itemized_deductions={"mortgage_interest": 4000, "mortgage_within_limits": True, "points_not_on_1098": 200, "charity_cash": 1000, "charity_noncash": 300})
        self.lines(r, {"10a": 4000, "12": 200, "14": 4200, "15": 1000, "16": 300, "18": 1300, "27": 10090}, "Alabama Schedule A")

    def test_gifts_against_a_small_alabama_income(self):
        """60,000 of pension is exempt, so Alabama income is the 20,000 of pay. 20% of it is 4,000, and the other 1,000 of gifts may be limited."""
        r = one(20000, retirement_income=[pension(60000, "defined_benefit")], itemized_deductions={"charity_cash": 5000})
        self.lines(r, {"15": 5000, "18": 4000, "27": 5530}, "Alabama Schedule A")
        self.assertIn("$1,000", notes(r))

    def test_exemptions(self):
        """Page 10: 1,000 for each dependent up to 50,000, 500 up to 100,000, then 300. A joint return is 3,000."""
        for wages, want in ((50000, 1000), (50001, 500), (100000, 500), (100001, 300)):
            self.lines(one(wages, status="hoh"), {"13": 3000, "14": want, "III 1": 1, "III 2": want})
        self.lines(one(status="mfj"), {"13": 3000, "14": 0})

    def test_a_federal_dependent_who_is_not_an_alabama_one(self):
        r = one(40000, status="hoh")
        r["dependents"][0]["alabama_dependent"] = False
        r["alabama"]["head_of_family"]["paid_over_half_support"] = False
        self.lines(r, {"13": 3000, "14": 0})                    # an unmarried child doesn't have to be a dependent for Head of Family
        del r["dependents"][0]["alabama_dependent"]
        self.asks(r, "alabama_dependent")

    def test_someone_who_can_be_claimed_gets_everything(self):
        """Page 8: a dependent may take the personal exemption and the standard deduction."""
        r = one(9000)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.lines(r, {"11": 3000, "13": 1500})


class Status(Base):
    def test_head_of_family_who_does_not_fit(self):
        for change in ({"kind": "other"}, {"kind": "relative", "paid_over_half_support": False}, {"kind": "parent", "paid_over_half_support": False}, {"kind": "married_child", "paid_over_half_support": False},
                       {"kind": "relative", "lived_with_them": False}):
            r = one(40000, status="hoh")
            r["alabama"]["head_of_family"].update(change)
            self.lines(r, {"13": 1500})
            self.assertIn("Single", notes(r))
        for change in ({"kind": "parent", "lived_with_them": False}, {"kind": "relative"}, {"kind": "married_child"}):
            r = one(40000, status="hoh")
            r["alabama"]["head_of_family"].update(change)
            self.lines(r, {"13": 3000})

    def test_head_of_family_is_needed(self):
        r = one(status="hoh")
        del r["alabama"]["head_of_family"]
        self.asks(r, "head_of_family")
        for key in HEAD:
            r = one(status="hoh")
            del r["alabama"]["head_of_family"][key]
            self.asks(r, key)

    def test_married_but_lived_apart(self):
        self.stops(one(status="hoh", married_but_lived_apart=True), "still married")

    def test_surviving_spouse_is_single(self):
        r = one(40000, status="qss")
        self.lines(r, {"13": 1500, "14": 1000})
        self.assertIn("surviving spouse", notes(r))


class FederalTax(Base):
    def test_refundable_credits_come_off(self):
        """Page 31: line 22, plus the investment income tax, less the credits paid as refunds."""
        r = one(30000, status="hoh")
        F = run(r)[0]["federal"]["f1040"]
        self.assertGreater(F["27a"], 0)
        self.assertEqual(F["22"], 0)
        self.lines(r, {"12": 0})
        self.lines(r, {"4a": F["27a"], "4b": F["28"], "5": F["27a"] + F["28"], "6": 0}, "Federal Income Tax Deduction Worksheet")

    def test_self_employment_and_investment_taxes(self):
        """250,000 of pay and 20,000 of interest: 3.8% of 20,000 is 760, which counts. The extra Medicare tax of 450 doesn't."""
        r = one(250000, interest=[{"payer": "Example Bank", "owner": "taxpayer", "amount": 20000}])
        F = run(r)[0]["federal"]["f1040"]
        self.assertEqual(F["23"], 760 + 450)
        self.lines(r, {"12": F["22"] + 760})

    def test_marketplace_credit_gets_a_note(self):
        """The worksheet leaves this credit out, so line 12 is line 22 and nothing comes off."""
        plan = {"policies": [{"months": [[600, 640, 100]] * 12}], **dict.fromkeys(("shared_with_another_family", "other_coverage_offered", "changes_not_reported", "someone_not_lawfully_present", "married_this_year"), False)}
        r = one(58000, marketplace=plan)
        F = run(r)[0]["federal"]
        self.assertGreater(F["s3"]["9"], 0)
        self.lines(r, {"12": F["f1040"]["22"]})
        self.assertIn("Marketplace", notes(r))
        self.assertNotIn("Marketplace", notes(one(58000)))


class Income(Base):
    def test_overtime_through_june(self):
        """Box 16 leaves out 1,000 of exempt overtime, and the box 14 amount explains it."""
        r = one(w2s=[w2(40000, here=39000)])
        self.asks(r, "alabama_exempt_pay")
        r["w2s"][0]["alabama_exempt_pay"] = 1000
        self.lines(r, {"5b": 39000})
        self.lines(r, {"18 H": 40000, "18 I": 39000, "18 J": 0}, "Schedule W-2")

    def test_pay_from_a_state_without_an_income_tax(self):
        """Page 8 and Schedule W-2, column J: a resident pays on all of it."""
        r = one(w2s=[dict(w2(30000), state=[], alabama_exempt_pay=0), w2(40000, here=25000, alabama_exempt_pay=500)])
        self.lines(r, {"5b": 30000 + 25000 + 14500})
        self.lines(r, {"18 I": 25000, "18 J": 44500}, "Schedule W-2")
        r["w2s"][1]["alabama_exempt_pay"] = 15002
        self.asks(r, "alabama_exempt_pay")

    def test_state_workers_pay_on_pension_contributions(self):
        self.lines(one(w2s=[w2(40000, here=43000)]), {"5b": 43000})

    def test_pay_another_state_taxed(self):
        r = one()
        r["w2s"][0]["state"].append({"state": "GA", "wages": 100, "tax": 5})
        self.stops(r, "GA")

    def test_exempt_income(self):
        """Social Security, unemployment, state refunds and exempt pensions aren't taxed."""
        r = older(one(30000, unemployment=[{"payer": "State of Alabama", "owner": "taxpayer", "amount": 3000}], retirement_income=[pension(20000, "defined_benefit"), pension(5000, "federal_government")],
                      ssa_1099=[{"owner": "taxpayer", "box5": 24000, "includes_earlier_years": False}]))
        self.lines(r, {"7": 0, "10": 30000})

    def test_retirement_exclusion(self):
        """Up to 6,000 for each person 65 or older, and no more than they got. Schedule RS, line 10."""
        self.lines(older(one(30000, retirement_income=[ira(9000)])), {"I 4": 3000, "7": 3000, "10": 33000})
        self.lines(older(one(30000, retirement_income=[ira(4000)])), {"I 4": 0, "10": 30000})
        self.lines(one(30000, retirement_income=[ira(9000)]), {"I 4": 9000})
        r = one(30000, status="mfj", retirement_income=[ira(9000), ira(2000, owner="spouse"), pension(3000, owner="spouse")])
        r["taxpayer"]["birth_date"], r["spouse"]["birth_date"] = "1955-03-04", "1960-12-31"
        self.lines(r, {"II 9": 9000, "II 10": 6000, "II 11": 3000, "III 9": 5000, "III 10": 5000, "III 11": 0, "IV 1": 3000, "IV 2": 0, "IV 3": 3000}, "Schedule RS")

    def test_born_on_january_1(self):
        r = older(one(30000, retirement_income=[ira(9000)]), "1961-01-01")
        self.lines(r, {"I 4": 9000})
        self.assertIn("January 1", notes(r))

    def test_kind_of_pension(self):
        r = one(retirement_income=[pension(9000)])
        del r["retirement_income"][0]["alabama_kind"]
        self.asks(r, "alabama_kind")
        self.stops(one(retirement_income=[pension(9000, "already_taxed")]), "already taxed")
        r = one(retirement_income=[pension(9000, "thrift_savings_plan")])
        self.lines(r, {"I 4": 9000})
        self.assertIn("Thrift Savings Plan", notes(r))

    def test_rollovers_go_in_part_one(self):
        r = one(30000, 0, retirement_income=[dict(pension(9000, code="G"), box2a=0, alabama_withheld=0), pension(8000, "alabama_public", alabama_withheld=120), pension(1000, alabama_withheld=50.6)])
        del r["retirement_income"][0]["alabama_kind"]
        self.lines(r, {"I 8": 120, "II 8": 51, "V 1": 120, "V 2": 51, "V 4": 171, "IV 3": 1000}, "Schedule RS")
        self.lines(r, {"17": 171, "18 G": 171}, "Schedule W-2")
        self.assertIn("Rollover", " ".join(map(str, state(r)["fill_in"])))

    def test_interest_and_dividends(self):
        """Bank 700.40, a Treasury bill 300 exempt, another state's bond 200 taxed and an Alabama bond 150 exempt. Dividends 500 with 40 from US bonds."""
        r = one(interest=[{"payer": "Example Bank", "owner": "taxpayer", "amount": 700.4}, {"payer": "US Treasury bills", "owner": "taxpayer", "amount": 300, "us_treasury": 300}],
                tax_exempt_interest=[{"payer": "Example Bond Fund", "amount": 350, "private_activity": 0, "alabama_exempt": 150}],
                dividends=[{"payer": "Example Fund", "owner": "taxpayer", "ordinary": 500, "qualified": 100}], alabama={"us_government_dividends": 40})
        self.lines(r, {"6": 700 + 200 + 460})
        self.lines(r, {"1 A": 490, "1 B": 900, "2": 460, "3": 1360}, "Alabama Schedule B")
        r["interest"][0]["amount"] = 349.4                      # 349 + 300 + 350 + 500 = 1,499, so no schedule
        self.assertEqual(lines(r, "Alabama Schedule B"), {})
        self.lines(r, {"6": 1009})

    def test_whole_loss_counts_and_old_losses_do_not(self):
        """Page 23. A 10,000 loss this year, and 5,000 left from last year that Alabama ignores. The federal return stops at 3,000."""
        r = one(sales=[sale(5000, 15000)], capital_loss_carryover={"short": 0, "long": 5000})
        self.lines(r, {"I 3": -10000, "7": -10000, "10": 50000})
        self.lines(r, {"1": -10000}, "Alabama Schedule D")
        r = one(sales=[sale(9000, 4000)], capital_loss_carryover={"short": 0, "long": 5000})
        self.lines(r, {"I 3": 5000, "10": 65000})
        self.assertIn("carry", notes(r))

    def test_fund_distributions_go_on_schedule_d(self):
        r = one(dividends=[{"payer": "Example Fund", "owner": "taxpayer", "ordinary": 100, "qualified": 100, "capital_gain_distributions": 250}], alabama={"us_government_dividends": 0})
        self.lines(r, {"6": 100, "I 3": 250})

    def test_business(self):
        shop = {"owner": "taxpayer", "what": "Lawn care", "code": "561730", "started_this_year": False, "cash_method": True, "materially_participates": True, "employees_or_equipment": False, "paid_contractors_600": False, "gross_receipts": 12000, "expenses": {"supplies": 2000}}
        r = one(businesses=[shop], qbi_loss_carryforward=0)
        self.lines(r, {"I 2": 10000, "10": 70000})              # nothing off for half of the self-employment tax

    def test_crypto_rewards(self):
        self.lines(one(digital_assets=True, digital_income=[{"source": "Staking", "amount": 400}]), {"I 7": 400, "10": 60400})

    def test_federal_deductions_alabama_does_not_have(self):
        r = one(adjustments={"student_loan_interest": 1000, "educator_expenses": {"taxpayer": 200}}, extra_deductions={"qualified_tips": [{"employer": "Example Mill", "amount": 3000}], "qualified_overtime": 900})
        self.lines(r, {"9": 0, "10": 60000})


class Adjustments(Base):
    def test_savings(self):
        """529 and PACT: 5,000, or 10,000 on a joint return. ABLE: 5,000 each. Retrofit: half of the cost, up to 3,000."""
        self.lines(one(alabama={"college_savings": 7000, "able_savings": {"taxpayer": 6000}, "storm_retrofit_cost": 5001}), {"II 8": 5000, "II 15": 5000, "II 10": 2501, "II 16": 12501, "9": 12501, "10": 47499})
        self.lines(one(status="mfj", alabama={"college_savings": 12000, "able_savings": {"taxpayer": 6000, "spouse": 200}, "storm_retrofit_cost": 9000}), {"II 8": 10000, "II 15": 5200, "II 10": 3000})

    def test_health_premiums_at_a_small_employer(self):
        """Page 16: pay of up to 50,000 and income of up to 75,000."""
        self.lines(one(50000, alabama={"health_premiums_at_small_employer": {"taxpayer": 2400}}), {"II 9": 2400, "10": 47600})
        r = one(50001, alabama={"health_premiums_at_small_employer": {"taxpayer": 2400}})
        self.lines(r, {"II 9": 0})
        self.assertIn("small employer", notes(r))
        r = one(50000, interest=[{"payer": "Example Bank", "owner": "taxpayer", "amount": 25001}], alabama={"health_premiums_at_small_employer": {"taxpayer": 2400}})
        self.lines(r, {"II 9": 0})

    def test_ira(self):
        """Each spouse's own line. Covered by a plan at work, the deduction for one person shrinks from 79,000 to 89,000 of Alabama income (page 16)."""
        plan = {"taxpayer": {"traditional": 3000, "roth": 0, "covered_by_work_plan": False}, "spouse": {"traditional": 2000, "roth": 0, "covered_by_work_plan": False}}
        self.lines(one(status="mfj", adjustments={"ira": plan}, retirement_savings={w: {"full_time_student": True, "distributions": 0} for w in ("taxpayer", "spouse")}), {"II 1a": 3000, "II 1b": 2000, "10": 55000})
        covered = {"ira": {"taxpayer": {"traditional": 7000, "roth": 0, "covered_by_work_plan": True}}}
        self.lines(one(78000, adjustments=covered), {"II 1a": 7000})
        self.stops(one(w2s=[w2(78000, here=84000)], adjustments=covered), "IRA")

    def test_health_savings(self):
        """Their own deposits count. What went in through the W-2 was never taxed."""
        r = one(hsa=[{"owner": "taxpayer", "coverage_by_month": ["self"] * 12, "contributions": 1000, "failed_testing_period": False, "funded_from_ira": False}])
        r["w2s"][0]["box12"] = {"W": 500}
        self.lines(r, {"II 12": 1000, "10": 59000})
        r["hsa"][0].update(distributions=600, medical_expenses=100, disabled=False)
        self.stops(r, "health savings")


class UseTax(Base):
    def test_every_row_of_the_table(self):
        """Page 11: 1 for under 50, then 2 more for each 50."""
        for i in range(50):
            self.assertEqual([al.use_tax({"general": x}, DATA)["6"] for x in (i * 50 or 1, i * 50 + 49.99)], [1 + 2 * i] * 2)

    def test_worksheet(self):
        """Page 9: 4% of 2,500 is 100. With 1,000 of ATV, 100 and 200 of groceries, and 400 of farm parts: 100 + 20 + 3 + 4 + 6 = 133."""
        self.assertEqual(al.use_tax({"general": 2500}, DATA)["6"], 100)
        self.assertEqual(al.use_tax({"general": 2500, "vehicles_not_titled": 1000, "groceries_before_september": 100, "groceries_from_september": 200, "farm_equipment": 400}, DATA)["6"], 133)

    def test_on_the_return(self):
        self.lines(one(20000, 800, alabama={"untaxed_purchases": {"general": 230}}), {"18": 713, "19": 9, "21": 722, "35": 78})
        self.lines(one(20000, 800, alabama={"untaxed_purchases": {"general": 230}}), {"1": 9, "3": 9}, "Schedule ATP")
        r = one(20000, 800)
        self.lines(r, {"19": 0})
        self.assertRegex(" ".join(map(str, state(r)["fill_in"])), "no use tax is due")
        self.asks(one(alabama={"untaxed_purchases": {"boats": 5}}), "untaxed_purchases")


class Payments(Base):
    def test_every_payment(self):
        r = one(20000, 300, alabama={"credit_from_last_year": 40, "extension_payment": 60}, estimated_payments={"federal": 0, "alabama": 100})
        self.lines(r, {"22": 300, "23": 200, "27": 500, "30": 213, "35": 0})
        self.assertEqual(state(r)["owed"], 213)

    def test_underpayment(self):
        self.assertNotIn("2210AL", notes(one(20000, 300)))
        self.assertIn("2210AL", notes(one(20000, 100)))         # owes 613

    def test_mail(self):
        s = STATES["AL"]
        for held, box in ((800, "154"), (100, "2401"), (713, "327469")):
            r = one(20000, held)
            x, st = run(r)
            self.assertEqual(s.filing(r, x["federal"], st, {})["address"][1], f"P.O. Box {box}")

    def test_address_from_2027(self):
        """Booklet page 12: a prior year's return goes to another P.O. box."""
        r = one(20000, 800)
        x, st = run(r)
        for today, box in ((date(2026, 12, 31), "P.O. Box 154"), (date(2027, 1, 1), "P.O. Box 327464")):
            page = packet.mailing(r, x["federal"], "AL", st, "1", [], prepare.clean_private({"taxpayer_ssn": "000-12-3456"}, []), today)[0].extract_text()
            self.assertIn(box, page)
            self.assertEqual("P.O. Box 154" in page, today.year == 2026)


class Stops(Base):
    def test_answers(self):
        for key in ("exempt_pay_in_box_16", "irs_changed_another_year", "taxed_by_another_state", "other_dependents", "other_itemized_deductions", "other_adjustments", "other_credits"):
            self.stops(one(alabama={key: True}), ".")
        self.stops(one(status="mfj", alabama={"spouse_lives_elsewhere": True}), "joint")

    def test_bad_answers(self):
        for key, x in (("job_expenses", [{"amount": 5}]), ("job_expenses", None), ("tax_and_investment_costs", [{"what": "Safe deposit box"}]), ("untaxed_purchases", 5), ("able_savings", 7), ("college_savings", None)):
            self.asks(one(alabama={key: x}), key)


class Example(Base):
    def test_example(self):
        """5b: 42,000 + 35,100. 6: 62 of bank interest. The Treasury bill and the Army pension are exempt. 9: 600 into a 529 plan.
        Schedule A: 780 of land tax; FICA 2,604 + 609 + 2,232 + 522 = 5,967; 145 + 360 of other tax; 5,100 of mortgage interest; 1,350 of gifts; job costs of 345 are under 2%.
        27: 7,252 + 5,100 + 1,350 = 13,702. 14: two children at 500.
        Federal: 90,402 - 31,500 - 600 of overtime = 58,302. Tax 2,385 + 12% of 34,475 = 6,522, less 2,200 and 500 for the children = 3,822.
        16: 76,562 - 13,702 - 3,822 - 4,000 = 55,038. The 55,000 row is 20 + 200 + 5% of 49,050 = 2,672.50. Refund: 2,830 - 2,673 - 9 of use tax."""
        L = lines(EXAMPLE)
        self.check(L, **{"5a": 2830, "5b": 77100, "6": 62, "7": 0, "8": 77162, "9": 600, "10": 76562, "11": 13702, "12": 3822, "13": 3000, "14": 1000, "19": 9})
        self.check(L, **{"16": 55038, "17": 2673, "21": 2682, "35": 148})

    def test_paper(self):
        private = {"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654", "dependent_ssns": ["000-11-2222", "000-11-3333"]}
        x = engine.compute(copy.deepcopy(EXAMPLE))
        private = prepare.clean_private(private, x["federal"]["deps"])
        pages = [" ".join(p.extract_text().split()) for p in PdfReader(BytesIO(packet.build(copy.deepcopy(EXAMPLE), x, private, lambda key: Path("/nowhere"), date(2026, 3, 1)))).pages]
        at = next(i for i, t in enumerate(pages) if "How to file your Alabama return" in t)
        for words in ("Adobe Reader", "Type in the numbers", "green Print button", "black ink", "P.O. Box 154", "front of Form 40"):
            self.assertIn(words.lower(), pages[at].lower())
        table = " ".join(t for t in pages[at + 1:] if "Numbers to copy. Do not mail" in t)
        for words in ("Ana Sample", "Example military retired pay", "Military retired pay", "Sample Tool and Die", "Tax preparation fee"):
            self.assertIn(words, table)
        self.assertNotIn("000-12-3456", pages[at] + table)

    def test_federal_copy(self):
        self.assertEqual(STATES["AL"].forms(EXAMPLE, None, None, None, None), [(FEDERAL_COPY, None)])


if __name__ == "__main__":
    unittest.main()
