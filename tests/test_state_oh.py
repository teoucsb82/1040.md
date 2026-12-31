"""Ohio. The expected numbers come from the 2025 IT 1040 booklet's own examples and tables, or were worked out by hand from the forms."""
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

DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/ohio.json").read_text())
PLAIN = {"college_savings": [], "use_tax": 0}


def family(**ohio):
    r = json.loads((ROOT / "examples/states/oh.json").read_text())
    r["ohio"].update(ohio)
    return r


def w2(owner, employer, wages, tax=0):
    base = min(wages, 176100)
    return {"owner": owner, "employer": employer, "box1": wages, "box2": 0, "box3": base, "box4": round(base * .062, 2), "box5": wages,
            "box6": round(wages * .0145 + max(0, wages - 200000) * .009, 2), "state": [{"state": "OH", "id": "52-000001", "wages": wages, "tax": tax}]}


def single(wages=0, **ohio):
    r = json.loads((ROOT / "examples/single.json").read_text())
    f = family(**PLAIN)
    r.update(address=f["address"], states=f["states"], w2s=[w2("taxpayer", "Example Books", wages)] * bool(wages), estimated_payments={"federal": 0, "ohio": 0}, qbi_loss_carryforward=0)
    r["ohio"] = {**f["ohio"], **ohio}
    return r


def pair(a=0, b=0, children=0, **ohio):
    """A couple with wages of a and b."""
    r = family(**PLAIN)
    r["ohio"].update(ohio)
    r.update(dependents=r["dependents"][:children], interest=[], qbi_loss_carryforward=0, w2s=[w2("taxpayer", "A", a)] * bool(a) + [w2("spouse", "B", b)] * bool(b))
    return r


def everything(r):
    x = engine.compute(copy.deepcopy(r))
    if x["state_stops"]:
        raise AssertionError(x["state_stops"])
    return x


def ohio(r):
    return everything(r)["states"]["OH"]


def lines(r):
    return ohio(r)["L"]


class Ohio(unittest.TestCase):
    def stops(self, r, words):
        self.assertIn(words, engine.compute(r)["state_stops"].get("OH", "it didn't stop"))

    def missing(self, r, words):
        with self.assertRaises(engine.InputError) as e:
            engine.compute(r)
        self.assertIn(words, str(e.exception))


class Tax(Ohio):
    def test_brackets(self):
        """R.C. 5747.02 and the booklet's bracket table. $68,050 is its own example: $1,497."""
        from states.oh import tax
        for income, expected in ((0, 0), (26050, 0), (26051, 342), (68050, 1497), (100000, 2376), (100001, 2394), (150000, 3957)):
            self.assertEqual(tax(income, DATA), expected, income)

    def test_exemptions(self):
        """The booklet's example: three exemptions with $75,000 of income are 3 x $2,150."""
        from states.oh import exemption
        for magi, each in ((-5, 2400), (40000, 2400), (40001, 2150), (75000, 2150), (80000, 2150), (80001, 1900), (749999, 1900), (750000, 0)):
            self.assertEqual(exemption(magi, DATA), each, magi)

    def test_single(self):
        """$58,000 of wages: exemption $2,150, base $55,850, tax 342 + 2.75% of 29,800 = 1,161.50."""
        L = lines(single(58000))
        self.assertEqual([L[k] for k in ("1", "2a", "2b", "3", "4", "5", "6", "7", "8a", "8c")], [58000, 0, 0, 58000, 2150, 55850, 0, 55850, 1162, 1162])

    def test_someone_elses_dependent_has_no_exemption(self):
        r = single(30000)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        L = lines(r)
        self.assertEqual((L["4"], L["exemptions"], L["5"]), (0, 0, 30000))

    def test_family(self):
        L = lines(pair(50000, 25000, children=2))
        self.assertEqual((L["exemptions"], L["4"], L["5"]), (4, 8600, 66400))


def pension(box1, reason=None, kind="pension", code="7", owner="taxpayer", **more):
    x = {"owner": owner, "payer": "Example Pension Fund", "kind": kind, "code": code, "box1": box1, "box2a": box1, **more}
    if kind == "ira":
        x.update(nondeductible_contributions=False, converted_to_roth=False)
    return dict(x, **({"ohio_reason": reason} if reason else {}))


def business(receipts, owner="taxpayer", **more):
    return {"owner": owner, "what": "Repairs", "code": "811490", "started_this_year": False, "cash_method": True, "materially_participates": True, "all_at_risk": True,
            "employees_or_equipment": False, "paid_contractors_600": False, "gross_receipts": receipts, **more}


def born(r, day, who="taxpayer"):
    r[who]["birth_date"] = day
    return r


class Adjustments(Ohio):
    def adjust(self, r):
        return ohio(r)["A"]

    def test_other_states_bonds_are_added(self):
        r = single(40000)
        r["tax_exempt_interest"] = [{"payer": "Example Bond Fund", "amount": 500, "ohio_exempt": 120}]
        x = ohio(r)
        self.assertEqual((x["A"]["1"], x["A"]["12"], x["L"]["2a"], x["L"]["3"]), (380, 380, 380, 40380))
        del r["tax_exempt_interest"][0]["ohio_exempt"]
        self.missing(r, "ohio_exempt")
        r["tax_exempt_interest"][0]["ohio_exempt"] = 501
        self.missing(r, "ohio_exempt")

    def test_social_security_and_us_interest(self):
        """Benefits of 20,000 with 40,000 of wages: 85% is taxed federally, and none by Ohio."""
        r = born(single(40000), "1950-01-01")
        r["ohio"]["lump_sum_credit_before"] = False
        r["ssa_1099"] = [{"owner": "taxpayer", "box5": 20000, "includes_earlier_years": False}]
        r["interest"] = [{"payer": "US Treasury bills", "amount": 300, "us_treasury": 300}]
        A = self.adjust(r)
        self.assertEqual((A["16"], A["26"], A["47"]), (17000, 300, 17300))

    def test_state_refund(self):
        """A 400 refund that's taxed federally comes off here."""
        r = single(90000)
        r["state_refund"] = {"amount": 400, "itemized_last_year": True, "deducted_income_tax_last_year": True, "unusual": False, "line_5a": 5000, "line_5d": 7000, "line_5e": 7000, "line_17": 22000,
                             "filing_status_last_year": "single", "age_or_blind_boxes_last_year": 0}
        x = ohio(r)
        self.assertEqual((x["L"]["1"], x["A"]["15"], x["L"]["3"]), (90400, 400, 90000))

    def test_retirement_by_reason(self):
        """Joe's example: 10 of his 30 years were military, so 30,000 of his taxable $90,000 comes off."""
        r = single(lump_sum_credit_before=False)
        r["retirement_income"] = [pension(90000, "military", military_part=30000)]
        self.assertEqual(self.adjust(r)["34"], 30000)
        for reason, line in (("military", "34"), ("disability", "42"), ("survivor", "43"), ("railroad", "17"), ("retired", None), ("other", None)):
            r["retirement_income"] = [pension(12000, reason)]
            x = ohio(r)
            self.assertEqual((x["A"].get(line, 0), x["L"]["2b"]), (12000, 12000) if line else (0, 0), reason)
        r["retirement_income"] = [pension(12000)]
        self.missing(r, "ohio_reason")
        r["retirement_income"] = [pension(12000, "military", military_part=12001)]
        self.missing(r, "military_part")

    def test_rollovers_need_no_reason(self):
        r = single(30000)
        r["retirement_income"] = [pension(9000, code="G", box2a=0)]
        self.assertEqual(ohio(r)["L"]["2b"], 0)

    def test_only_the_taxable_part_comes_off(self):
        r = single()
        r["retirement_income"] = [pension(12000, "disability", box2a=9000), pension(5000, "retired", kind="ira", rolled_over=2000)]
        x = ohio(r)
        self.assertEqual((x["L"]["1"], x["A"]["42"], x["L"]["3"]), (12000, 9000, 3000))

    def test_military_pay(self):
        r = single(40000, military_pay={"taxpayer": 25000})
        self.assertEqual(self.adjust(r)["32"], 25000)
        self.missing(single(40000, military_pay={"taxpayer": 40001}), "military_pay")
        self.missing(single(40000, military_pay={"spouse": 1}), "military_pay")

    def test_savings_plans(self):
        """Up to $4,000 for each person the account is for. The rest waits for next year."""
        r = single(60000, college_savings=[{"beneficiary": "Ana", "amount": 3000}, {"beneficiary": "Leo", "amount": 6500}, {"beneficiary": "ana", "amount": 1500}], able_savings=[{"beneficiary": "Ana", "amount": 900}])
        x = everything(r)
        A = x["states"]["OH"]["A"]
        self.assertEqual((A["37"], A["20"]), (8000, 900))
        self.assertTrue(any("$500 for Ana" in n and "$2,500 for Leo" in n for n in x["notes"]))
        self.missing(single(60000, college_savings=[{"amount": 5}]), "beneficiary")
        self.missing(single(60000, college_savings=[{"beneficiary": "Ana"}]), "amount")

    def test_teachers(self):
        """$300 for each teacher, after what the federal return already took off."""
        r = pair(50000, 50000, educator_expenses={"taxpayer": 450, "spouse": 900})
        r["adjustments"] = {"educator_expenses": {"taxpayer": 450, "spouse": 900}}
        self.assertEqual(self.adjust(r)["39"], 150 + 300)
        r["adjustments"] = {}
        self.assertEqual(self.adjust(r)["39"], 600)

    def test_pregnancy_center_gifts(self):
        self.assertEqual(self.adjust(pair(50000, 50000, pregnancy_center_gifts={"taxpayer": 1000, "spouse": 100}))["25"], 850)

    def test_medical_worksheet(self):
        """Dan's example: $600 of his own premiums and $1,000 of Medicare premiums. With $2,000 of care and $20,000 of income, 600 + (3,000 - 1,500)."""
        r = single(20000, medical={"own_premiums": 600, "long_term_care_premiums": 0, "other_premiums": 1000, "care": 2000})
        x = ohio(r)
        self.assertEqual([x["medical"][k] for k in "123456789"], [600, 0, 1000, 2000, 3000, 20000, 1500, 1500, 2100])
        self.assertEqual(x["A"]["44"], 2100)
        r["ohio"]["medical"] = {"own_premiums": 600}
        self.missing(r, "long_term_care_premiums")

    def test_rare_ones_stop(self):
        self.stops(single(40000, other_adjustments=True), "Schedule of Adjustments")


class Business(Ohio):
    def test_profit_comes_off(self):
        """Profit 60,000, half of self-employment tax 4,239, so federal income is 55,761. The deduction can't be more than that."""
        r = single()
        r["businesses"] = [business(60000)]
        x = ohio(r)
        self.assertEqual({k: x["B"].get(k) for k in ("2", "10", "11", "12", "13", "14")}, {"2": 60000, "10": 60000, "11": 55761, "12": 250000, "13": 55761, "14": None})
        self.assertEqual((x["A"]["13"], x["L"]["3"], x["L"]["4"], x["L"]["8c"]), (55761, 0, 2150, 0))

    def test_loss(self):
        r = single(50000)
        r["businesses"] = [business(1000, expenses={"supplies": 6000})]
        x = ohio(r)
        self.assertEqual((x["B"]["2"], x["B"]["10"], x["B"]["11"], x["A"].get("13", 0), x["L"]["3"]), (-5000, -5000, 0, 0, 45000))

    def test_two_businesses_net(self):
        """The booklet's Sam and Suzy: a loss of 15,000 and a profit of 10,000 are -5,000."""
        r = pair(50000)
        r["businesses"] = [business(0, expenses={"supplies": 15000}), business(10000, owner="spouse")]
        self.assertEqual(ohio(r)["B"]["2"], -5000)

    def test_flat_rate_over_250000(self):
        """Self-employment tax 21,836 + 10,713, half is 16,275. Income 383,725, less 250,000, less two $1,900 exemptions, at 3%."""
        r = pair()
        r["businesses"] = [business(400000)]
        x = ohio(r)
        self.assertEqual([x["B"][k] for k in ("11", "13", "14", "15", "16")], [383725, 250000, 133725, 129925, 3898])
        self.assertEqual([x["L"][k] for k in ("3", "4", "5", "6", "7", "8a", "8b", "8c")], [133725, 3800, 129925, 129925, 0, 0, 3898, 3898])


class Credits(Ohio):
    def credits(self, r):
        return ohio(r)["C"]

    def test_retirement_credit_table(self):
        """Every row of the booklet's Table 2, at both ends."""
        from states.oh import retirement_credit
        for low, high, credit in ((0, 500, 0), (501, 1500, 25), (1501, 3000, 50), (3001, 5000, 80), (5001, 8000, 130), (8001, 90000, 200)):
            self.assertEqual((retirement_credit(low, DATA), retirement_credit(high, DATA)), (credit, credit))

    def older(self, wages=0, **ohio):
        return born(single(wages, **{"lump_sum_credit_before": False, **ohio}), "1955-03-01")

    def test_retirement_and_senior_credits(self):
        r = self.older(30000)
        r["retirement_income"] = [pension(4000, "retired"), pension(3000, "survivor")]
        C = self.credits(r)
        self.assertEqual((C["2"], C["4"]), (80, 50))
        r["ohio"]["lump_sum_credit_before"] = True
        self.stops(r, "lump sum")
        del r["ohio"]["lump_sum_credit_before"]
        self.missing(r, "lump_sum_credit_before")

    def test_military_years_leave_the_rest_for_the_credit(self):
        r = single(30000, lump_sum_credit_before=False)
        r["retirement_income"] = [pension(9000, "military", military_part=6000)]
        self.assertEqual(self.credits(r)["2"], 50)

    def test_older_credits_stop_at_100000(self):
        """$101,899 less one $1,900 exemption is 99,999. A dollar more is too much."""
        self.assertEqual(self.credits(self.older(101899))["4"], 50)
        self.assertEqual(self.credits(self.older(101900)).get("4", 0), 0)
        self.assertEqual(self.credits(born(self.older(50000), "1960-12-31"))["4"], 50)
        self.assertEqual(self.credits(born(self.older(50000), "1961-01-02")).get("4", 0), 0)

    def test_exemption_credit(self):
        """$20 each while income less exemptions is under $30,000. With three people at $2,400, that's $37,199."""
        for wages, credit in ((37199, 60), (37200, 0)):
            C = self.credits(pair(wages, children=1))
            self.assertEqual(C.get("9", 0), credit)

    def test_campaign_gifts(self):
        self.assertEqual(self.credits(single(50000, campaign_gifts=80))["8"], 50)
        self.assertEqual(self.credits(pair(50000, campaign_gifts=80))["8"], 80)
        self.assertEqual(self.credits(pair(50000, campaign_gifts=180))["8"], 100)

    def test_joint_filing_credit_table(self):
        """Every row of the table, at both ends."""
        from states.oh import joint_percent
        for low, high, percent in ((-50, 25000, 20), (25001, 50000, 15), (50001, 75000, 10), (75001, 749999, 5)):
            self.assertEqual((joint_percent(low, DATA), joint_percent(high, DATA)), (percent, percent))

    def test_joint_filing_credit(self):
        """Wages of 50,000 and 25,000, two exemptions of $2,150: base 70,700, tax 342 + 1,227.88 = 1,570, and 10% back."""
        C = self.credits(pair(50000, 25000))
        self.assertEqual((C["1"], C["11"], C["12_percent"], C["12"], C["40"]), (1570, 1570, 10, 157, 157))
        self.assertEqual(self.credits(pair(50000, 499)).get("12", 0), 0)
        self.assertEqual(self.credits(pair(50000, 500))["12"] > 0, True)
        self.assertEqual(self.credits(pair(400000, 100000))["12"], 650)

    def test_kevin_and_krysten(self):
        """The booklet's example: business income doesn't count, so there's no credit."""
        r = pair(50000)
        r["interest"] = [{"payer": "Example Credit Union", "amount": 5000}]
        r["businesses"] = [business(40000, owner="spouse")]
        self.assertEqual(self.credits(r).get("12", 0), 0)

    def test_military_pay_doesnt_count_for_the_joint_credit(self):
        self.assertEqual(self.credits(pair(50000, 25000, military_pay={"spouse": 25000})).get("12", 0), 0)

    def test_unemployment_counts_for_the_joint_credit(self):
        r = pair(50000)
        r["unemployment"] = [{"owner": "spouse", "payer": "Ohio", "amount": 3000, "repaid": 0}]
        self.assertGreater(self.credits(r)["12"], 0)

    def test_pensions_and_the_joint_credit(self):
        """The instructions don't say whether a pension counts, so it isn't claimed, and a note says so."""
        r = pair(50000, lump_sum_credit_before=False)
        r["retirement_income"] = [pension(9000, "retired", owner="spouse")]
        x = everything(r)
        self.assertEqual(x["states"]["OH"]["C"].get("12", 0), 0)
        self.assertTrue(any("joint filing credit" in n for n in x["notes"]))

    def test_large_business_income_and_the_joint_credit(self):
        """What's left over $250,000 belongs to the one spouse with a business. With two, the instructions don't say."""
        r = pair(50000)
        r["businesses"] = [business(300000, owner="spouse")]
        x = ohio(r)
        self.assertEqual(x["own"], {"taxpayer": 50000, "spouse": x["B"]["14"]})
        self.assertEqual(x["C"]["12"], min(650, round(x["C"]["11"] * .05)))
        r = pair()
        r["businesses"] = [business(170000, owner="spouse"), business(170000)]
        self.stops(r, "joint filing credit")

    def test_earned_income_credit(self):
        """30% of the federal credit."""
        r = pair(40000, 5000, children=2)
        x = everything(r)
        federal, C = x["federal"]["f1040"]["27a"], x["states"]["OH"]["C"]
        self.assertGreater(federal, 0)
        self.assertEqual(C["13"], int(federal * .3 + .5))

    def care(self, wages, cost=3000):
        r = pair(wages, wages, children=1)
        r["care"] = {"providers": [{"name": "Example Day Care", "address": "1 Example Road, Columbus, OH 43215", "paid": cost, "tax_exempt": False, "household_employee": False, "relative_who_cannot_count": False}],
                     "people": [{"who": "dependent 1", "expenses": cost, "cannot_care_for_self": False}]}
        r["dependents"][0]["birth_date"] = "2018-02-01"
        return r

    def test_child_care_credit(self):
        """Under $20,000, all of Form 2441 line 9c. Under $40,000, a quarter of line 11."""
        from states.oh import care_credit
        for magi, credit in ((19999, 960), (20000, 200), (39999, 200), (40000, 0)):
            self.assertEqual(care_credit(magi, {"9c": 960, "11": 800}, DATA), credit)
        x = everything(self.care(19900))
        self.assertEqual(x["federal"]["care"]["lines"]["11"], 660)            # 22% of 3,000 at 39,800
        self.assertEqual(x["states"]["OH"]["C"]["6"], 165)
        self.assertEqual(self.credits(self.care(20000)).get("6", 0), 0)

    def test_care_paid_through_work(self):
        """A job's care plan covered it all, so there's no federal credit for Ohio to add to."""
        for wages in (9000, 18000):
            r = self.care(wages)
            r["w2s"][0]["box10"] = 3000
            r["care"]["benefits"] = {"carried_in": 0, "forfeited": 0, "expenses_incurred": 3000}
            self.assertEqual(self.credits(r).get("6", 0), 0)

    def test_schools(self):
        """Home school: $250 a student or the cost. Private: up to $1,000 under $50,000 of income, else $1,500."""
        C = self.credits(pair(90000, home_school={"students": 2, "costs": 430}))
        self.assertEqual(C["14"], 430)
        self.assertEqual(self.credits(pair(90000, home_school={"students": 2, "costs": 900}))["14"], 500)
        for wages, credit in ((49999, 1000), (50000, 1500)):
            self.assertEqual(self.credits(pair(wages, private_school_tuition=6000))["16"], credit)
        self.assertEqual(self.credits(pair(90000, private_school_tuition=700))["16"], 700)

    def test_scholarship_gifts(self):
        self.assertEqual(self.credits(pair(90000, 90000, scholarship_gifts={"taxpayer": 1000, "spouse": 200}))["15"], 950)

    def test_credits_stop_at_the_tax(self):
        """Tax of 370 on $27,050 + $2,400 of wages can't go below zero."""
        r = single(29450, scholarship_gifts={"taxpayer": 750})
        x = ohio(r)
        self.assertEqual((x["C"]["1"], x["C"]["9"], x["C"]["10"], x["C"]["11"], x["C"]["36"], x["C"]["37"], x["C"]["40"], x["L"]["9"], x["L"]["10"]), (370, 20, 20, 350, 750, 0, 770, 770, 0))

    def test_rare_ones_stop(self):
        self.stops(single(40000, other_credits=True), "Schedule of Credits")


class Payments(Ohio):
    def test_refund(self):
        """Tax 1,162 on $58,000. Withheld 1,300.60, estimated 100, extension 20, and 30 left from 2024."""
        r = single(58000, credit_from_last_year=30, extension_payment=20)
        r["w2s"][0]["state"][0]["tax"] = 1300.6
        r["estimated_payments"]["ohio"] = 100
        x = ohio(r)
        self.assertEqual([x["L"][k] for k in ("10", "12", "13", "14", "15", "16", "17", "19", "20", "22", "23", "26")], [1162, 0, 1162, 1301, 150, 0, 1451, 1451, 0, 0, 289, 289])
        self.assertEqual((x["refund"], x["owed"]), (289, 0))

    def test_owed(self):
        x = everything(single(58000))
        st = x["states"]["OH"]
        self.assertEqual((st["refund"], st["owed"], st["L"]["20"], st["L"]["22"]), (0, 1162, 1162, 1162))
        self.assertTrue(any("2210" in n for n in x["notes"]))

    def test_a_dollar_is_nothing(self):
        """Ohio doesn't collect or refund $1.00 or less."""
        for held, key in ((1161, "22"), (1163, "26")):
            r = single(58000)
            r["w2s"][0]["state"][0]["tax"] = held
            x = ohio(r)
            self.assertEqual((x["refund"], x["owed"], x["L"][key]), (0, 0, 1))

    def test_every_county_rate(self):
        """The booklet's table has 88 counties, and five that have two rates."""
        rates = DATA["use_tax_percent"]
        self.assertEqual((len(rates), len(DATA["school_districts"])), (93, 611))
        r = single(58000, use_tax={"purchases": 1000})
        for county, rate, area in (("Hamilton", 78, None), ("Cuyahoga", 80, None), ("Van Wert", 73, None), ("Wayne", 65, None), ("Licking", 73, False), ("Licking", 83, True), ("Wood", 68, False), ("Wood", 73, True)):
            r["address"]["county"] = county
            r["ohio"]["use_tax"] = {"purchases": 1000, **({} if area is None else {"transit_area": area})}
            self.assertEqual(lines(r)["12"], rate, county)
        r["ohio"]["use_tax"] = {"purchases": 1000}
        self.missing(r, "transit_area")
        r["address"]["county"] = "Cook"
        self.missing(r, "county")
        r["address"]["county"] = "Franklin"
        r["ohio"]["use_tax"] = "table"
        self.missing(r, "purchases")
        r["ohio"]["use_tax"] = 45
        self.assertEqual(lines(r)["12"], 45)

    def test_neighbors(self):
        """Only Ohio taxes pay from its five neighbors, but any other state's tax means a credit this skill doesn't do."""
        r = single(58000)
        r["w2s"][0]["state"] = [{"state": "PA", "wages": 58000, "tax": 500}]
        x = everything(r)
        self.assertEqual(x["states"]["OH"]["L"]["14"], 0)
        self.assertTrue(any("File with PA to get it back" in n for n in x["notes"]))
        r["w2s"][0]["state"] = [{"state": "NY", "wages": 58000, "tax": 500}]
        self.stops(r, "NY")

    def test_withholding_rows(self):
        r = pair(40000, 30000)
        r["w2s"][0]["state"][0]["tax"], r["w2s"][1]["state"][0]["tax"] = 700.4, 300.5
        r["unemployment"] = [{"owner": "spouse", "payer": "Ohio ODJFS", "payer_id": "31-0000001", "ohio_payer_id": "", "amount": 2000, "repaid": 0, "ohio_withheld": 50}]
        r["retirement_income"] = [pension(3000, "other", ohio_withheld=90, payer_id="31-0000002", ohio_payer_id="51-000009", total_distribution=False)]
        x = ohio(r)
        self.assertEqual(x["L"]["14"], 700 + 301 + 50 + 90)
        for section, key in (("unemployment", "payer_id"), ("retirement_income", "payer_id"), ("retirement_income", "total_distribution"), ("retirement_income", "ohio_payer_id")):
            y = copy.deepcopy(r)
            del y[section][0][key]
            self.missing(y, key)
        del r["w2s"][0]["state"][0]["id"]
        self.missing(r, "id")

    def test_what_doesnt_fit_stops(self):
        r = single(58000)
        r["w2s"] = [w2("taxpayer", f"Job {i}", 5000, 100) for i in range(8)]
        self.stops(r, "seven")
        r = single(58000)
        r["interest"] = [{"payer": "Bank", "amount": 100, "ohio_withheld": 5}]
        self.stops(r, "Schedule of Ohio Withholding")

    def test_school_district(self):
        """Hillsdale has a 1.25% tax on earned income, so there's a second return. Columbus has none."""
        x = everything(single(58000, school_district="0302"))
        self.assertTrue(any("SD 100" in n and "Hillsdale" in n for n in x["notes"]))
        x = everything(single(58000))
        self.assertFalse(any("SD 100" in n for n in x["notes"]))
        self.missing(single(58000, school_district="9999"), "school_district")
        self.missing(single(58000, school_district=302), "school_district")


PRIVATE = {"taxpayer_ssn": "000123456", "spouse_ssn": "000987654", "dependent_ssns": ["000112222", "000113333"], "employer_ids": ["001234567", "007654321"]}


def form(r, private=PRIVATE):
    """(what goes in each box, [(form, pages)]) without drawing."""
    from states.oh import Ohio

    class Copy(Ohio):
        def fill(self, folder, st, form, values):
            got.update(values)
            return list(range(13))
    got, x = {}, everything(r)
    names = Copy().forms(r, x["federal"], x["states"]["OH"], private, None)
    return got, names


def mail(r, private=PRIVATE):
    from states import STATES
    x = everything(r)
    return STATES["OH"].filing(r, x["federal"], x["states"]["OH"], private)


def built(r, private=PRIVATE):
    """The text of each page of the whole packet."""
    if setup_state.ready(2025, "OH"):
        raise unittest.SkipTest("OH forms not downloaded")
    x = everything(r)
    pdf = packet.build(r, x, prepare.clean_private(dict(private), x["federal"]["deps"]), lambda key: setup_state.folder(2025, key), date(2026, 3, 1))
    return [p.extract_text() for p in PdfReader(BytesIO(pdf)).pages]


class Paper(Ohio):
    def test_boxes_run_down_the_page(self):
        """Check where each box is, not what it's called."""
        from states.oh import Ohio as State
        if setup_state.ready(2025, "OH"):
            self.skipTest("OH forms not downloaded")
        pages = PdfReader(str(setup_state.folder(2025, "ohio") / "1040-bundle-original-fi.pdf")).pages
        orders = {0: "first sp_first street apt city resident_you resident_spouse 1 2a 2b 3 4 5 6 7", 1: "7a 8a 8b 8c 9 10 12 13 14 15 17 19 20 22 23 26 phone",
                  2: "A1 A12 A13 A15 A16 A17 A20", 3: "A25 A26 A32 A34 A37 A39 A42 A43 A44 A47", 4: "B2 B10 B11 B12 B13 B14 B15 B16", 5: "b1_id b1_name b2_id b2_name b3_id b3_name",
                  6: "C1 C2 C4 C6 C8 C9 C10 C11 C12 C13 C14 C15 C16", 7: "C36 C37 C40", 8: "d1_ssn d1_first d2_ssn d2_first d3_ssn d3_first d4_ssn d4_first",
                  10: "WA B1_EIN B1_OHID B2_EIN B2_OHID B7_EIN B7_OHID", 11: "C1_TIN C1_OHID C4_TIN C4_OHID F1_TIN F1_OHID", 12: "pay_year pay_first pay_street pay_city pay_ssn pay_amount"}
        for page, keys in orders.items():
            at = {name: box for name, box, *_ in pdfkit.widgets(pages[page])}
            heights = [at[State.MAPS["it-1040"][k].split("/")[0]][1] for k in keys.split()]
            self.assertTrue(all(a > b for a, b in zip(heights, heights[1:])), (page, heights))

    def test_head(self):
        r = family()
        r["taxpayer"].update(first="José", last="O'Neil-Peña", suffix="Jr.")
        r["address"].update(street="12 N. Main St. #4", apt="Apt. 4B", zip="43215-0001", city="St. Clairsville", county="van wert county")
        got, _ = form(r)
        self.assertEqual({k: got[k] for k in ("first", "last", "street", "apt", "city", "state", "zip", "county", "district", "ssn", "sp_ssn", "phone")},
                         {"first": "JOSE", "last": "O'NEIL-PENA JR", "street": "12 N MAIN ST 4", "apt": "APT 4B", "city": "ST CLAIRSVILLE", "state": "OH", "zip": "43215", "county": "VANW", "district": "2503",
                          "ssn": "000123456", "sp_ssn": "000987654", "phone": "5555550100"})
        self.assertTrue(got["mfj"] and got["resident_you"] and got["resident_spouse"])

    def test_dependents(self):
        got, names = form(family())
        self.assertEqual({k[3:]: v for k, v in got.items() if k.startswith("d1_")}, {"ssn": "000112222", "dob": "02-01-2015", "relationship": "DAUGHTER", "first": "ANA", "last": "SAMPLE"})
        self.assertEqual([n for n, _ in names], ["Form IT 1040", "Schedule of Adjustments", "Schedule of Credits", "Schedule of Dependents", "Schedule of Ohio Withholding", "Statement for Ohio"])
        self.assertEqual([p[:2] for _, p in names[:5]], [[0, 1], [2, 3], [6, 7], [8, 9], [10, 11]])

    def test_simple_return_is_one_form(self):
        """No empty schedules."""
        _, names = form(single(100))
        self.assertEqual([n for n, _ in names], ["Form IT 1040"])

    def test_zeros_that_matter_are_printed(self):
        got, _ = form(single(29450, scholarship_gifts={"taxpayer": 750}))
        self.assertEqual({k: got.get(k, "blank") for k in ("9", "10", "13", "C37")}, {"9": 770, "10": 0, "13": 0, "C37": 0})

    def test_losses_get_a_minus_in_their_own_box(self):
        r = single(1000)
        r["businesses"] = [business(1000, expenses={"supplies": 6000})]
        got, names = form(r)
        self.assertEqual((got["1"], got["1-"], got["3-"], got["B2-"], got["B10"], got["B10-"]), (-4000, "-", "-", "-", -5000, "-"))
        self.assertNotIn("B13", got)
        self.assertIn("a copy of your federal return", [n for n, _ in names])
        self.assertEqual(Ohio_write()(-4000), "4000")
        self.assertEqual(Ohio_write()(12345), "12345")

    def test_business_page(self):
        r = pair(20000)
        r["businesses"] = [business(9000, owner="spouse", name="Sample's Repairs, LLC")]
        got, names = form(r)
        self.assertEqual({k: got.get(k) for k in ("b1_id", "b1_you", "b1_spouse", "b1_name")}, {"b1_id": "000987654", "b1_you": None, "b1_spouse": "100.00", "b1_name": "SAMPLE'S REPAIRS LLC"})
        r["businesses"][0].pop("name")
        self.assertEqual(form(r)[0]["b1_name"], "JAMES SAMPLE")

    def test_withholding_page(self):
        r = family()
        r["retirement_income"] = [pension(3000, "other", ohio_withheld=90.6, federal_withheld=300, payer_id="31-0000002", ohio_payer_id="51-0000099", total_distribution=True)]
        r["unemployment"] = [{"owner": "spouse", "payer": "Ohio ODJFS", "payer_id": "31-0000001", "ohio_payer_id": "", "amount": 2000, "repaid": 0, "ohio_withheld": 50}]
        got, _ = form(r)
        self.assertEqual({k: v for k, v in got.items() if k.startswith("B1_") or k == "WA"}, {"WA": 905 + 575 + 91 + 50, "B1_PS": "P", "B1_EIN": "001234567", "B1_WAGE": 38000, "B1_FITW": 1140, "B1_OHID": "52000001", "B1_OHWAGE": 38000, "B1_OHIT": 905})
        self.assertEqual({k: v for k, v in got.items() if k.startswith("C1_")}, {"C1_PS": "P", "C1_TIN": "310000002", "C1_GROSS": 3000, "C1_DIST": "7", "C1_CHK": True, "C1_OHID": "51000009", "C1_FITW": 300, "C1_OHTW": 91})
        self.assertEqual({k: v for k, v in got.items() if k.startswith("F1_")}, {"F1_PS": "S", "F1_TIN": "310000001", "F1_COMP": 2000, "F1_FITW": 0, "F1_OHTW": 50})

    def test_coupon(self):
        got, names = form(single(58000))
        self.assertEqual({k: got[k] for k in ("pay_year", "pay_first", "pay_last", "pay_street", "pay_city", "pay_three", "pay_ssn", "pay_amount")},
                         {"pay_year": "2025", "pay_first": "SAM", "pay_last": "EXAMPLE", "pay_street": "100 EXAMPLE STREET 4B", "pay_city": "COLUMBUS, OH 43215",
                          "pay_three": "EXA", "pay_ssn": "000123456", "pay_amount": "1162.00"})
        self.assertEqual(names[-1][0], "Ohio Universal Payment Coupon")

    def test_example(self):
        """65,602 less 40 of Treasury interest and 1,200 of college savings is 64,362. Less four $2,150 exemptions, 55,762.
        Tax 342 + 2.75% of 29,712 = 1,159, less 10%, plus 8% of 200 in use tax: 1,059. Withheld 1,480."""
        st = ohio(family())
        self.assertEqual([st["L"][k] for k in ("1", "3", "5", "8c", "9", "10", "12", "13", "14", "26")], [65602, 64362, 55762, 1159, 116, 1043, 16, 1059, 1480, 421])
        self.assertEqual(st["refund"], 421)
        self.assertEqual(dict(st["cover"]), {"Ohio adjusted gross income (line 3)": 64362, "Exemptions (line 4)": 8600, "Taxable income (line 5)": 55762, "Tax before credits (line 8c)": 1159, "Credits (line 9)": 116,
                                             "Use tax (line 12)": 16, "Total tax (line 13)": 1059, "Ohio tax withheld (line 14)": 1480})
        self.assertEqual(st["sheets"]["Form IT 1040"]["26"], ("Refund", 421))
        self.assertEqual(st["sheets"]["Schedule of Adjustments"], {"26": ("US government interest", 40), "37": ("529 plan contributions", 1200), "47": ("Total deductions", 1240)})
        self.assertEqual(st["sheets"]["Schedule of Credits"]["12"], ("Joint filing credit", 116))
        self.assertEqual(list(ohio(single(58000))["sheets"]), ["Form IT 1040"])

    def test_coupon_codes_are_printed_once(self):
        """The blank coupon already says 440, 01 and 54, even though it also has boxes for them."""
        coupon = built(single(58000))[-1]
        self.assertEqual([coupon.count(x) for x in ("440", "54", "1162.00")], [1, 1, 1])

    def test_statement_lists_what_the_state_asks_for(self):
        r = family(medical={"own_premiums": 600, "long_term_care_premiums": 0, "other_premiums": 0, "care": 0})
        text = " ".join(built(r))
        for words in ("Qualifying income for the joint filing credit", "Unreimbursed medical care expenses worksheet", "Maria T Sample", "38,000", "27,500"):
            self.assertIn(words, text)


def Ohio_write():
    from states.oh import Ohio as State
    return State.WRITE


class Mailing(Ohio):
    def test_no_payment(self):
        x = mail(family())
        self.assertEqual(x["address"][1], "P.O. Box 2679")
        self.assertIn("SD 100", x["warning"])
        self.assertIn("city", x["warning"])

    def test_payment(self):
        x = mail(single(58000))
        self.assertEqual(x["address"][1], "P.O. Box 2057")
        for words in ("P.O. Box 2679, Columbus, OH 43270-2679", "not the one on the coupon", "Ohio Treasurer of State", "tax.ohio.gov/pay", '"2025 IT 1040"', "last four digits"):
            self.assertIn(words, x["pay"])

    def test_no_bank_details_and_no_staples(self):
        x = mail(family())
        self.assertFalse(x.get("bank_where"))
        self.assertIn("staple", x["stack"])
        self.assertIn("check", x["online"])

    def test_taxing_district_warns(self):
        self.assertIn("Hillsdale LSD", mail(family(school_district="0302"))["warning"])

    def test_papers_to_add(self):
        r = family(home_school={"students": 1, "costs": 100}, scholarship_gifts={"taxpayer": 100}, private_school_tuition=100, lump_sum_credit_before=False)
        r["retirement_income"] = [pension(9000, "retired")]
        text = " ".join(str(t) for t in mail(r)["attach"])
        for words in ("W-2", "1099-R", "superintendent", "scholarship", "tuition"):
            self.assertIn(words, text)

    def test_numbers_must_be_typed(self):
        """Ohio's scanners skip handwriting on a return filled by computer."""
        text = " ".join(built(family(), {})).replace("\n", " ")
        ohio_page = text[text.index("How to file your Ohio return"):]
        self.assertIn("scanners don't pick up handwriting", ohio_page)
        self.assertNotIn("Write in the Social Security numbers by hand", ohio_page)

    def test_everything_fits_in_plain_words(self):
        for r in (family(), single(58000)):
            x = mail(r, {})
            text = json.dumps(x, ensure_ascii=False)
            self.assertFalse(any(c in text for c in "\u2013\u2014"), text)


if __name__ == "__main__":
    unittest.main()
