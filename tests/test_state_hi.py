"""Hawaii. The expected numbers were worked out by hand from the 2025 Form N-11 booklet, Schedules J and X, Forms N-311 and N-356, and chapter 235 of the Hawaii Revised Statutes."""
import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/do-my-taxes/scripts"))
import engine  # noqa: E402
from states import hi  # noqa: E402

EXAMPLE = json.loads((ROOT / "examples/states/hi.json").read_text())
DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/hawaii.json").read_text())
PLAIN = {"civil_union": False, "untaxed_cola": 0, "reserve_pay": {}, "last_years_refund": {}, "certified_disability": [], "itemized_extras": {}, "not_in_hawaii_nine_months": [], "supported_by_public_agencies": [],
         "rentals": [], "bought_child_car_seat": False, "earned_income_credit_refused": False, "earned_income_credit_left_from_2022": 0, "mails_by_december_31_2026": True, "credit_from_last_year": 0,
         "other_income_or_tax": False, "other_subtractions": False, "other_credits": False}


def job(owner, pay, tax=0, here=None):
    capped = min(pay, 176100)
    return {"owner": owner, "employer": "Example Store", "box1": pay, "box2": 0, "box3": capped, "box4": round(capped * .062, 2), "box5": pay, "box6": round(pay * .0145, 2), "state": [{"state": "HI", "wages": pay if here is None else here, "tax": tax}]}


def one(pay=60000, tax=3000, hawaii=None, **changes):
    """One person with one job and nothing else."""
    r = copy.deepcopy(EXAMPLE)
    del r["spouse"]
    r.update(filing_status="single", dependents=[], interest=[], retirement_income=[], care={}, w2s=[job("taxpayer", pay, tax)] if pay else [], hawaii=dict(PLAIN, **(hawaii or {})))
    r.update(changes)
    return r


def two(pay=60000, hawaii=None, **changes):
    """A couple with one job."""
    r = one(pay, hawaii=hawaii, filing_status="mfj", **changes)
    r["spouse"] = copy.deepcopy(changes.get("spouse", EXAMPLE["spouse"]))
    del r["hawaii"]["civil_union"]
    return r


def parent(status, pay=60000, **changes):
    r = one(pay, dependents=copy.deepcopy(EXAMPLE["dependents"][:1]), filing_status=status, **changes)
    return r


def pension(amount, kind, who="taxpayer", code="7", **more):
    return {"payer": "Example Fund", "owner": who, "kind": "pension", "code": code, "box1": amount, "box2a": amount, "hawaii_kind": kind, **more}


def run(r):
    x = engine.compute(copy.deepcopy(r))
    if "HI" in x["state_stops"]:
        raise engine.Unsupported(x["state_stops"]["HI"])
    return x, x["states"]["HI"]


def lines(r, form="Form N-11"):
    return {k: n for k, (_, n) in run(r)[1]["sheets"].get(form, {}).items()}


class Hawaii(unittest.TestCase):
    def check(self, got, **want):
        self.assertEqual({k: got.get(k[1:] if k[0] == "L" else k) for k in want}, want)

    # ------------------------------------------------ tax

    def test_tax_table(self):
        """Rows copied from pages 36 to 47 of the booklet: single, joint, head of household. 23,250 is its own example."""
        for income, single, joint, hoh in ((0, 0, 0, 0), (49, 0, 0, 0), (50, 1, 1, 1), (2500, 35, 35, 35), (5099, 71, 71, 71), (23250, 813, 399, 524), (23299, 813, 399, 524), (23300, 816, 401, 527)):
            for status, tax in (("single", single), ("mfj", joint), ("qss", joint), ("hoh", hoh)):
                self.assertEqual(hi.tax_on(income, status, DATA), tax, (income, status))

    def test_rate_schedules(self):
        """Page 48. 114,456: 2,539 + 7.6% of 66,456 = 7,589.66. At the edges the next schedule row starts at its printed amount."""
        for income, status, tax in ((114456, "single", 7590), (125000, "single", 8391), (175000, "single", 12341), (225000, "single", 16466), (275000, "single", 20966), (325000, "single", 25966), (325100, "single", 25977),
                                    (100000, "mfj", 5382), (250000, "mfj", 16782), (350000, "qss", 24682), (450000, "mfj", 32932), (100000, "hoh", 5937), (187500, "hoh", 12587), (262500, "hoh", 18512), (337500, "hoh", 24699), (412500, "hoh", 31449), (487500, "hoh", 38949)):
            self.assertEqual(hi.tax_on(income, status, DATA), tax, (income, status))

    def test_each_filing_status(self):
        """60,000 of wages. Single: less 4,400 and 1,144 = 54,456. Joint, and surviving spouse with a child: less 8,800 and 2,288 = 48,912. Head of household with a child: less 6,424 and 2,288 = 51,288."""
        single = lines(one())
        self.check(single, L7=60000, L20=60000, L23=4400, L24=55600, L25=1144, L26=54456, L27=3031, L36=3031, L37=3000, L48=31, L49=31)
        self.check(lines(two()), L23=8800, L25=2288, L26=48912, L27=1781)
        self.check(lines(parent("qss")), L23=8800, L25=2288, L26=48912, L27=1781)
        self.check(lines(parent("hoh")), L23=6424, L25=2288, L26=51288, L27=2328)

    def test_capital_gains(self):
        """Wages 60,000 and a 10,000 long-term gain. 3,031 on 54,456 plus 7.25% of 10,000 is 3,756. The table says 3,791."""
        gain = [{"broker": "Example Broker", "description": "Example shares", "term": "long", "acquired": "2020-01-02", "sold": "2025-03-03", "proceeds": 20000, "cost": 10000, "on_1099b": True, "basis_reported_to_irs": True}]
        r = one(sales=gain)
        self.check(lines(r), L26=64456, L27=3756, L27a=10000)
        self.check(lines(r, "Tax on Capital Gains Worksheet"), L1=64456, L2=10000, L5=10000, L8=10000, L10=10000, L11=54456, L12=24000, L13=54456, L14=10000, L15=3031, L16=725, L17=3756, L18=3791, L19=3756)

    def test_capital_gains_when_the_table_is_better(self):
        """Wages 20,000: taxable 24,456. 861 on 24,000 plus 33 on the last 456 is 894, and the table says 891."""
        gain = [{"payer": "Example Fund", "owner": "taxpayer", "ordinary": 0, "qualified": 0, "capital_gain_distributions": 10000}]
        got = lines(one(20000, dividends=gain))
        self.check(got, L26=24456, L27=891, L27a=None)
        self.assertNotIn("Tax on Capital Gains Worksheet", run(one(19000, dividends=gain))[1]["sheets"])      # 23,456 is too low for it

    # ------------------------------------------------ income

    def test_state_wages(self):
        """Box 16 over box 1 counts for each W-2 by itself, and a W-2 where it's lower doesn't bring the others down."""
        r = one()
        r["w2s"] = [job("taxpayer", 40000, 0, 42400), job("taxpayer", 20000, 0, 19000)]
        self.check(lines(r), L8=2400, L11=2400, L12=62400, L20=62400)
        r["hawaii"]["untaxed_cola"] = 1500
        self.check(lines(r), L8=3900)

    def test_bonds_and_treasury(self):
        r = one(tax_exempt_interest=[{"payer": "Example Bonds", "amount": 900, "private_activity": 0, "hawaii_exempt": 250}], interest=[{"payer": "US Treasury", "owner": "taxpayer", "amount": 300, "us_treasury": 300}])
        self.check(lines(r), L7=60300, L9=650, L18=300, L20=60650)

    def test_reserve_pay(self):
        """Up to 8,636 for each person."""
        r = two()
        r["w2s"] = [job("taxpayer", 60000), job("spouse", 5000)]
        r["hawaii"]["reserve_pay"] = {"taxpayer": 9000, "spouse": 5000}
        self.check(lines(r), L15=13636)
        r["hawaii"]["reserve_pay"] = {"spouse": 5001}
        with self.assertRaisesRegex(engine.InputError, "reserve_pay"):
            run(r)

    def test_pensions(self):
        """Social Security, railroad pensions and pensions the employer paid for aren't taxed. An IRA is. Federally 18,950 of the 24,000 is taxed: 4,500 plus 85% of 17,000."""
        r = one(0, retirement_income=[pension(30000, "employer_funded"), pension(4000, "railroad"), dict(pension(5000, "taxable"), kind="ira", nondeductible_contributions=False, converted_to_roth=False)],
                ssa_1099=[{"owner": "taxpayer", "box5": 24000, "includes_earlier_years": False}])
        r["taxpayer"]["birth_date"] = "1950-04-12"
        got = lines(r)
        self.check(got, L13=34000, L14=18950, L20=5000, L25=2288, L27=0)
        r["retirement_income"][0]["code"] = "1"
        r["retirement_income"][0]["early_exception"] = False
        r["taxpayer"]["birth_date"] = "1980-04-12"
        with self.assertRaisesRegex(engine.InputError, "10%"):
            run(r)

    def test_schedule_j(self):
        """They paid in 60,000 and the employer 40,000. 40% of the 20,000 they took out isn't taxed."""
        r = one(0, retirement_income=[pension(20000, "mixed", hawaii_schedule_j={"yearly_amount": 0, "own_contributions": 60000, "after_tax_contributions": 0, "employer_contributions": 40000})])
        self.check(lines(r, "Schedule J"), L4b=60000, L4c=60000, L5=40000, L6=100000, L8="0.60", L9="0.40", L15=20000, L17=12000, L18=12000, L20=12000, L22=12000, L23=20000, L24=8000)
        self.check(lines(r), L13=8000)
        """12,000 a year that started in July: 6,000 this year, and half of the 4,800 yearly part."""
        r["retirement_income"][0].update(box1=6000, box2a=6000, hawaii_schedule_j={"yearly_amount": 12000, "months": 6, "own_contributions": 60000, "after_tax_contributions": 0, "employer_contributions": 40000})
        self.check(lines(r, "Schedule J"), L1=12000, L10=4800, L12=6000, L13=2400, L14=3600, L22=3600, L24=2400)
        r["retirement_income"][0]["hawaii_schedule_j"]["after_tax_contributions"] = 100
        x, st = run(r)
        self.assertNotIn("Schedule J", st["sheets"])
        self.assertIn("after-tax", " ".join(x["notes"]))

    def test_the_states_own_examples(self):
        """Rule 18-235-7-03, example 1, with their part paid before tax: 6,000 of 10,000 came from the employer, so 60% of 1,200 isn't taxed. Booklet page 36: a couple's tax on 23,275 is 399."""
        r = one(0, retirement_income=[pension(1200, "mixed", hawaii_schedule_j={"yearly_amount": 1200, "own_contributions": 4000, "after_tax_contributions": 0, "employer_contributions": 6000})])
        self.check(lines(r, "Schedule J"), L9="0.60", L13=720, L24=720)
        self.assertEqual(hi.tax_on(23275, "mfj", DATA), 399)

    def test_camp_note(self):
        """The booklet leaves out day camps too, and the law may not. The return says so when there are camp costs."""
        r = copy.deepcopy(EXAMPLE)
        r["care"]["people"][0]["hawaii_camp_costs"] = 100
        self.assertIn("day camp", " ".join(run(r)[0]["notes"]))
        for p in r["care"]["people"]:
            p["hawaii_camp_costs"] = 0
        self.assertNotIn("day camp", " ".join(run(r)[0]["notes"]))

    def test_last_years_refund(self):
        """Not taxed federally, but they itemized in Hawaii. 900 less 100 of credits is 800, under 9,500 - 4,400."""
        r = one(hawaii={"last_years_refund": {"line_42": 900, "worksheet_a2_line_5": 3000, "refundable_credits": 100, "line_22": 9500, "filing_status": "single"}})
        self.check(lines(r), L10=800, L20=60800)
        r["hawaii"]["last_years_refund"].update(line_22=5000)
        self.check(lines(r), L10=600)
        r["hawaii"]["last_years_refund"].update(worksheet_a2_line_5=500, line_22=9500)
        self.check(lines(r), L10=400)
        """Taxed federally but not in Hawaii: it comes off."""
        r = one(state_refund={"amount": 420, "itemized_last_year": True, "deducted_income_tax_last_year": True, "unusual": False, "line_5a": 4100, "line_5d": 7300, "line_5e": 7300, "line_17": 36000, "filing_status_last_year": "single", "age_or_blind_boxes_last_year": 0})
        self.check(lines(r), L7=60420, L18=420, L20=60000)

    def test_student_loan(self):
        """2,500 federally. Hawaii starts cutting it at 50,000: 2,500 less two thirds is 833, so 1,667 goes back."""
        r = one(adjustments={"student_loan_interest": 2500})
        self.check(lines(r), L7=57500, L10=1667, L20=59167)
        self.check(lines(r, "Student Loan Interest Deduction Worksheet"), L1=2500, L2=60000, L3=50000, L4=10000, L6=1667, L7=833, L8=2500, L9=1667)
        r["w2s"] = [job("taxpayer", 65000)]
        self.check(lines(r), L10=2500)

    # ------------------------------------------------ deductions and exemptions

    def test_65_and_dependents(self):
        r = two(spouse=dict(EXAMPLE["spouse"], birth_date="1961-01-01"), dependents=copy.deepcopy(EXAMPLE["dependents"]))
        r["taxpayer"]["birth_date"] = "1961-01-02"
        self.check(lines(r), L6e=5, L25=5720)

    def test_disability(self):
        """7,000 replaces every other exemption, so it's used only when that comes to more."""
        self.check(lines(one(hawaii={"certified_disability": ["taxpayer"]})), L25=7000)
        r = two(hawaii={"certified_disability": ["spouse"]})
        self.check(lines(r), L25=8144)
        r["taxpayer"]["birth_date"] = "1950-01-02"
        self.check(lines(r), L25=9288)
        r["hawaii"]["certified_disability"] = ["taxpayer", "spouse"]
        self.check(lines(r), L25=14000)
        """With six dependents, eight regular exemptions come to 9,152."""
        fd = {"people": run(r)[0]["federal"]["people"], "deps": [{}] * 6, "claimed": False}
        fd["people"]["taxpayer"]["_born"] = fd["people"]["spouse"]["_born"]
        self.assertEqual(hi.Hawaii().exemptions(fd, {"certified_disability": ["spouse"]}, DATA, []), (8, 9152, []))

    def test_claimable(self):
        """Their standard deduction is what they earned, from 500 up to 4,400, and there's no exemption or food credit. 5,600 is taxed 79."""
        for pay, standard, tax in ((300, 500, 0), (3000, 3000, 0), (10000, 4400, 79)):
            r = one(pay, 0)
            r["taxpayer"].update(can_be_claimed_as_dependent=True, birth_date="2006-02-02")
            self.check(lines(r), L23=standard, L25=None, L27=tax, L28=None)
        r = two()
        r["spouse"]["can_be_claimed_as_dependent"] = True
        with self.assertRaisesRegex(engine.Unsupported, "joint"):
            run(r)

    def test_itemized(self):
        """Medical 6,000 less 4,500; taxes 3,000 withheld, 12,000 on the home and 400; interest 9,000 and 700; gifts 1,000; fees and dues 1,500 less 1,200. In all 27,900. There's no federal limit on taxes."""
        r = one(itemized_deductions={"medical_expenses": 6000, "real_estate_tax": 12000, "personal_property_tax": 400, "mortgage_interest": 9000, "mortgage_within_limits": True, "charity_cash": 1000},
                hawaii={"itemized_extras": {"home_equity_interest": 700, "job_expenses": 1000, "tax_preparation_fees": 200, "investment_expenses": 300}})
        self.check(lines(r), L21a=1500, L21b=15400, L21c=9700, L21d=1000, L21f=300, L22=27900, L23=None, L24=32100)
        self.assertEqual(run(r)[1]["sheets"]["Itemized Deductions Worksheet"]["28"][1], 1200)

    def test_income_tax_deduction_stops_at_an_income(self):
        """Under 100,000 single, 150,000 head of household and 200,000 joint, by federal income."""
        for r, pay in ((one(), 100000), (parent("hoh"), 150000), (two(), 200000), (parent("qss"), 200000)):
            r["itemized_deductions"] = {"real_estate_tax": 12000}
            r["w2s"] = [job("taxpayer", pay - 1, 4000)]
            self.check(lines(r), L21b=16000)
            r["w2s"] = [job("taxpayer", pay, 4000)]
            self.check(lines(r), L21b=12000)

    def test_limit_on_itemized(self):
        """Income 200,000 is 33,200 over 166,800, and 3% is 996. 80% of 35,000 is more."""
        r = two(200000, itemized_deductions={"real_estate_tax": 10000, "mortgage_interest": 20000, "mortgage_within_limits": True, "charity_cash": 5000})
        self.check(lines(r), L22=34004)
        self.check(lines(r, "Total Itemized Deductions Worksheet"), L1=35000, L4=35000, L5=28000, L6=200000, L7=166800, L8=33200, L9=996, L10=996, L11=34004)

    def test_charity_over_30_percent(self):
        """A pension Hawaii doesn't tax leaves 20,000 of income there, and 7,000 of gifts is over 30% of it."""
        r = one(20000, 0, retirement_income=[pension(30000, "employer_funded")], itemized_deductions={"charity_cash": 7000})
        x, st = run(r)
        self.assertEqual(st["sheets"]["Form N-11"]["21d"][1], 6000)
        self.assertIn("30%", " ".join(x["notes"]))

    # ------------------------------------------------ credits

    def test_example(self):
        """Federal income 33,302. Hawaii adds 1,200 of retirement contributions and takes off 3,000 pension, 2,400 reserve pay and 40 Treasury interest: 29,062.
        Less 8,800 and four exemptions is 15,686, taxed 219. Credits: food 4 x 110, rent 4 x 50, care 24% of 4,700, car seat 25, earned income 40% of 6,551."""
        x, st = run(EXAMPLE)
        self.assertEqual(x["federal"]["f1040"]["27a"], 6551)
        self.check(lines(EXAMPLE), L7=33302, L8=1200, L12=34502, L13=3000, L15=2400, L18=40, L19=5440, L20=29062, L23=8800, L24=20262, L25=4576, L26=15686, L27=219, L28=440, L29=200, L30=1128, L31=25, L32=2620, L33=4413, L34=-4194, L36=-4194,
                   L37=750, L41=750, L42=4944, L45=4944, L47a=4944)
        self.check(lines(EXAMPLE, "Schedule X Part II"), L22=4700, L23=18800, L24=11400, L25=4700, L26=29062, L27="0.24", L28=1128)
        self.assertEqual((st["refund"], st["owed"]), (4944, 0))

    def test_food_credit(self):
        """By federal income: under 15,000 it's 220 each, and it ends at 40,000 single and 60,000 for everyone else."""
        for pay, each in ((14999, 220), (15000, 200), (19999, 200), (20000, 170), (25000, 140), (30000, 110), (39999, 110), (40000, None)):
            self.check(lines(one(pay)), L28=each)
        for pay, each in ((39999, 110), (40000, 90), (49999, 90), (50000, 70), (59999, 70), (60000, None)):
            for r in (two(pay), parent("hoh", pay), parent("qss", pay)):
                self.check(lines(r), L28=each and 2 * each)
        r = parent("hoh", 30000, hawaii={"supported_by_public_agencies": ["dependent 1"]})
        self.check(lines(r, "Form N-311"), L2=1, L3=1, L8=2, L9=220)
        r["hawaii"]["not_in_hawaii_nine_months"] = ["dependent 1"]
        self.check(lines(r, "Form N-311"), L2=1, L3=None, L9=110)

    def test_rent_credit(self):
        """50 for each person, and 50 more for each spouse who's 65. Rent has to be over 1,000 and Hawaii income under 30,000."""
        home = dict(EXAMPLE["hawaii"]["rentals"][0], paid=2200, exclusions=1199)
        r = two(29999, hawaii={"rentals": [home]})
        r["spouse"]["birth_date"] = "1950-01-01"
        self.check(lines(r), L29=150)
        r["hawaii"]["rentals"][0]["exclusions"] = 1200
        self.check(lines(r), L29=None)
        self.check(lines(two(30000, hawaii={"rentals": [home]})), L29=None)

    def test_care_rates(self):
        """One child, 12,000 paid, 10,000 counted."""
        for pay, credit in ((25000, 2500), (25001, 2400), (30001, 2300), (35001, 2200), (40001, 2100), (45001, 2000), (50000, 2000), (50001, 1500)):
            r = parent("hoh", pay, care={"providers": [dict(EXAMPLE["care"]["providers"][0], paid=12000)], "people": [dict(EXAMPLE["care"]["people"][1], who="dependent 1", expenses=12000)]})
            self.check(lines(r), L30=credit)

    def test_care_with_benefits_and_a_student(self):
        """Nine months of school count as 1,800 here and 2,250 federally. So 3,200 of the 5,000 in benefits is taxed, 450 more than the federal 2,750."""
        r = two(50000, care={"providers": [dict(EXAMPLE["care"]["providers"][0], paid=9000)], "people": [dict(EXAMPLE["care"]["people"][1], who="dependent 1", expenses=9000)],
                             "student_or_disabled": {"spouse": [0] * 9}, "benefits": {"carried_in": 0, "forfeited": 0, "expenses_incurred": 9000}}, hawaii={"pays_over_half_of_home": True})
        r["dependents"] = copy.deepcopy(EXAMPLE["dependents"][:1])
        r["w2s"][0]["box10"] = 5000
        self.check(lines(r), L7=52750, L10=450, L20=53200, L30=270)
        self.check(lines(r, "Schedule X Part II"), L2=5000, L5=5000, L6=9000, L7=5000, L8=50000, L9=1800, L10=1800, L11=5000, L13=5000, L15=1800, L16=3200, L17=10000, L18=1800, L19=8200, L20=7200, L22=7200, L24=1800, L25=1800, L28=270)
        r["hawaii"]["pays_over_half_of_home"] = False
        self.check(lines(r), L10=450, L30=None)

    def test_old_earned_income_credit(self):
        """It can't take the tax below zero, and 2025 is the last year for it."""
        r = one(hawaii={"earned_income_credit_left_from_2022": 500})
        self.check(lines(r), L34=3031, L35=500, L36=2531)
        r["hawaii"]["earned_income_credit_left_from_2022"] = 4000
        self.check(lines(r), L35=3031, L36=None)
        self.check(lines(r, "Form N-356"), L8=3031, L10=3031, L11=4000, L12=3031)

    def test_credits_deadline(self):
        """Sent after December 31, 2026, the credits are gone but the withholding isn't."""
        r = copy.deepcopy(EXAMPLE)
        r["hawaii"]["mails_by_december_31_2026"] = False
        x, st = run(r)
        self.assertEqual((st["refund"], st["sheets"]["Form N-11"].get("33")), (750 - 219, None))
        self.assertIn("December 31, 2026", " ".join(x["notes"]))
        self.assertIn("December 31, 2026", hi.Hawaii().filing(EXAMPLE, *[run(EXAMPLE)[0]["federal"], run(EXAMPLE)[1], {}])["warning"])

    # ------------------------------------------------ payments and stops

    def test_payments(self):
        r = one(estimated_payments={"federal": 0, "hawaii": 200}, hawaii={"credit_from_last_year": 50, "extension_payment": 25})
        self.check(lines(r), L38=200, L39=50, L40=25, L41=3275, L42=244, L47a=244)

    def test_stops(self):
        for key, value in (("civil_union", True), ("other_income_or_tax", True)):
            with self.subTest(key), self.assertRaises(engine.Unsupported):
                run(one(hawaii={key: value}))
        r = one(0, 0, interest=[{"payer": "Example Bank", "owner": "taxpayer", "amount": 1001}])
        r["taxpayer"]["birth_date"] = "2012-01-02"
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        with self.assertRaisesRegex(engine.Unsupported, "N-615"):
            run(r)
        r["taxpayer"]["birth_date"] = "2012-01-01"          # counts as 14 already
        run(r)

    def test_smaller_refund_with_a_note(self):
        for key in ("other_subtractions", "other_credits"):
            x, st = run(one(hawaii={key: True}))
            self.assertEqual(st["owed"], 31)
            self.assertIn("claim", " ".join(x["notes"]))

    def test_missing_answers(self):
        for key in PLAIN:
            r = one(30000)
            del r["hawaii"][key]
            if key not in ("supported_by_public_agencies", "earned_income_credit_refused", "rentals"):
                with self.subTest(key), self.assertRaisesRegex(engine.InputError, key):
                    run(r)

    def test_uncertified_blind_person(self):
        r = one()
        r["taxpayer"]["blind"] = True
        self.assertIn("N-172", " ".join(run(r)[0]["notes"]))


if __name__ == "__main__":
    unittest.main()
