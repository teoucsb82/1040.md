"""Connecticut. The expected numbers were worked out by hand from the 2025 Form CT-1040 booklet (Rev. 12/25), the printed tax tables, and Conn. Gen. Stat. chapter 229."""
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
from states import STATES, ct  # noqa: E402

EXAMPLE = json.loads((ROOT / "examples/states/ct.json").read_text())
DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/connecticut.json").read_text())
KID = EXAMPLE["dependents"][0]


def one(wages=60000, held=2500, status="single", **changes):
    """One person with a job and nothing else."""
    r = copy.deepcopy(EXAMPLE)
    if status != "mfj":
        del r["spouse"]
    r.update(filing_status=status, dependents=[], interest=[], retirement_income=[])
    r["w2s"] = r["w2s"][:1]
    r["w2s"][0].update(box1=wages, box2=0, box3=min(wages, 176100), box4=round(min(wages, 176100) * .062, 2), box5=wages, box6=round(wages * .0145, 2), state=[{"state": "CT", "wages": wages, "tax": held}])
    if status == "hoh":
        r.update(dependents=[copy.deepcopy(KID)], qualifying_person="Ana Sample", paid_over_half_cost_of_home=True, unmarried_or_lived_apart=True)
    if status == "qss":
        r.update(dependents=[copy.deepcopy(KID)], spouse_death_year=2024, paid_over_half_cost_of_home=True)
    r["connecticut"].update(college_savings=0, property_tax={}, use_tax=[])
    r.update(copy.deepcopy(changes))
    return r


def pension(amount, kind="pension", **more):
    return dict({"payer": "Example Plan", "owner": "taxpayer", "kind": "pension", "code": "7", "box1": amount, "box2a": amount, "rolled_over": 0, "connecticut_kind": kind}, **more)


def ira(amount):
    return {"payer": "Example IRA", "owner": "taxpayer", "kind": "ira", "code": "7", "box1": amount, "rolled_over": 0, "nondeductible_contributions": False, "converted_to_roth": False}


def run(r):
    x = engine.compute(copy.deepcopy(r))
    return x, x["states"].get("CT")


def lines(r):
    x, st = run(r)
    assert st, x["state_stops"]
    return st["L"]


class Tables(unittest.TestCase):
    """Each printed row has to agree with the law, which gives a rule instead of a table. Both ends of every row."""

    def both_ends(self, rows, law):
        start = None
        for top, x in rows:
            for agi in ([] if start is None else [start + 1]) + [top]:
                self.assertEqual(x, law(agi), agi)
            start = top

    def test_exemption(self):
        """12-702: less $1,000 for each $1,000, or part of it, above the start."""
        for status, whole, start in (("single", 15000, 30000), ("mfj", 24000, 48000), ("qss", 24000, 48000), ("hoh", 19000, 38000)):
            self.both_ends(DATA["exemption"][status] + [[start + 40000, 0]], lambda agi: max(0, whole - 1000 * max(0, -(-(agi - start) // 1000))))

    def test_add_back(self):
        """12-700(a)(10)(ii): $25, $50 or $40 for each step. 2.5% of $1,000, $2,000 or $1,600."""
        for status, start, step, each in (("single", 56500, 5000, 25), ("mfj", 100500, 5000, 50), ("qss", 100500, 5000, 50), ("hoh", 78500, 4000, 40)):
            most = DATA["low_rate_add_back_most"][status]
            self.assertEqual(most, 10 * each)
            self.both_ends(DATA["low_rate_add_back"][status] + [[start + 90000, most]], lambda agi: min(10 * each, each * max(0, -(-(agi - start) // step))))

    def test_recapture(self):
        """12-700(a)(10)(iii) to (v): three charges, each with its own start and limit."""
        for status, step, parts in (("single", 5000, ((105000, 25, 250), (200000, 90, 2700), (500000, 50, 450))), ("mfj", 10000, ((210000, 50, 500), (400000, 180, 5400), (1000000, 100, 900))),
                                    ("qss", 10000, ((210000, 50, 500), (400000, 180, 5400), (1000000, 100, 900))), ("hoh", 8000, ((168000, 40, 400), (320000, 140, 4200), (800000, 80, 720)))):
            self.both_ends(DATA["recapture"][status] + [[2000000, DATA["recapture_most"][status]]], lambda agi: sum(min(most, each * max(0, -(-(agi - start) // step))) for start, each, most in parts))

    def test_brackets_join_up(self):
        """Each bracket's starting tax is the tax at the top of the one before."""
        for rows in DATA["brackets"].values():
            for (a, tax, rate), (b, after, _) in zip(rows, rows[1:]):
                self.assertEqual(round(tax + (b - a) * rate / 100, 2), after)

    def test_booklet_examples(self):
        """Table B, page 20."""
        for status, income, tax in (("single", 13000, 335), ("single", 525000, 32998), ("mfj", 22500, 513), ("mfj", 1100000, 69490), ("hoh", 20000, 500), ("hoh", 825000, 51748)):
            self.assertEqual(ct.bracket_tax(income, DATA["brackets"][status]), tax)

    def test_against_the_printed_tables(self):
        """Rows of the state's 2025 tax tables. A row is $50 wide and uses its middle, so the exact schedule there can only differ by $1 from rounding."""
        for status, low, tax in (("single", 15000, 0), ("single", 18750, 19), ("single", 18800, 23), ("single", 57000, 2170), ("single", 100000, 4977), ("single", 101500, 5092), ("single", 101950, 5119), ("mfj", 93000, 3318), ("mfj", 97000, 3595),
                                 ("mfj", 100500, 4079), ("mfj", 101950, 4159), ("hoh", 19950, 5), ("hoh", 78500, 3174), ("hoh", 98500, 4459), ("hoh", 101950, 4649)):
            self.assertAlmostEqual(ct.income_tax(low + 25, status, DATA)["10"], tax, delta=1, msg=(status, low))

    def test_no_tax_line(self):
        """Page 2: $15,000 or less for single, $24,000 for joint, $19,000 for head of household. $1,000 more is $1,000 x 2% = 20, less 75% (15) = 5."""
        for status, top in (("single", 15000), ("mfj", 24000), ("qss", 24000), ("hoh", 19000)):
            self.assertEqual([ct.income_tax(n, status, DATA)["10"] for n in (-500, 0, top, top + 1000)], [0, 0, 0, 5])

    def test_personal_credit(self):
        """Table E, page 23: .75 to .01, with one long row at .75, .35, .15 and .10."""
        for status, zero, tops in (("single", 15000, {18800: 75, 22300: 40, 25000: 35, 31300: 15, 60000: 10, 64500: 1}), ("mfj", 24000, {30000: 75, 33500: 40, 40000: 35, 50000: 15, 96000: 10, 100500: 1}),
                                   ("hoh", 19000, {24000: 75, 27500: 40, 34000: 35, 44000: 15, 74000: 10, 78500: 1})):
            rows = DATA["personal_credit_percent"][status]
            self.assertEqual([p for _, p in rows], [0, 75, 70, 65, 60, 55, 50, 45, 40, 35, 30, 25, 20, 15, 14, 13, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1])
            self.assertEqual(rows[0][0], zero)
            for top, p in tops.items():
                self.assertIn([top, p], rows)
            self.assertEqual(DATA["personal_credit_percent"]["qss"], DATA["personal_credit_percent"]["mfj"])

    def test_property_tax_table(self):
        """12-704c(c): 15% for each $10,000 or part of it, and nothing left at the seventh step."""
        for status, start in (("single", 49500), ("mfj", 70500), ("qss", 70500), ("hoh", 54500)):
            self.both_ends(DATA["property_tax"]["reduced_percent"][status], lambda agi: 15 * max(0, -(-(agi - start) // 10000)))


class Returns(unittest.TestCase):
    def test_example(self):
        """65,500 + 102 + 24,000 = 89,602. Off: 40 Treasury interest, 24,000 military, 1,200 CHET = 25,240, so 64,362. Exemption 7,000, taxable 57,362.
        400 + 4.5% x 37,362 = 2,081.29. Less 10% (208) = 1,873. Property tax credit 300. Use tax 200 x 6.35% = 12.70."""
        x, st = run(EXAMPLE)
        self.assertEqual({k: v for k, v in st["L"].items() if v}, {"1": 89602, "3": 89602, "4": 25240, "5": 64362, "6": 1873, "8": 1873, "10": 1873, "11": 300, "12": 1573, "14": 1573, "15": 13, "16": 1586, "17": 1586, "18": 2150, "21": 2150, "22": 564, "25": 564,
                                                                    "18a C": 1250, "18a B": 38000, "18b C": 900, "18b B": 27500, "39": 40, "44": 24000, "48": 1200, "50": 25240, "60": 3900, "61": 411, "63": 4311, "64": 300, "65": 300, "68": 300, "69b": 13, "69": 13})
        self.assertEqual((st["refund"], st["owed"]), (564, 0))
        self.assertEqual(st["sheets"]["Schedule CT-Dependent"]["3"][1], 2)

    def test_owes(self):
        """60,000: no exemption. 2,000 + 5.5% x 10,000 = 2,550. Add-back 25. 2,575 less 10% (257.50, so 258) = 2,317."""
        st = run(one(held=1000))[1]
        self.assertEqual({k: st["T"][k] for k in ("2", "3", "4", "5", "6", "7", "8", "9", "10")}, {"2": 0, "3": 60000, "4": 2550, "5": 25, "6": 0, "7": 2575, "8": ".10", "9": 258, "10": 2317})
        self.assertEqual((st["owed"], st["refund"], st["L"]["26"], st["L"]["30"]), (1317, 0, 1317, 1317))

    def test_higher_income(self):
        """Single, 230,000: 10,750 + 6.5% x 30,000 = 12,700. Add-back 250, recapture 790 (225,000 to 230,000). No personal credit. 13,740."""
        T = run(one(230000))[1]["T"]
        self.assertEqual((T["4"], T["5"], T["6"], T["8"], T["10"]), (12700, 250, 790, ".00", 13740))

    def test_bonds(self):
        """Taxed: 300.40 of 500.40 held directly, and 80 from a fund."""
        r = one(tax_exempt_interest=[{"payer": "A", "amount": 500.40, "connecticut_exempt": 200, "connecticut_fund": False}, {"payer": "B", "amount": 100, "connecticut_exempt": 20, "connecticut_fund": True}])
        L = lines(r)
        self.assertEqual((L["31"], L["32"], L["38"], L["2"], L["5"]), (300, 80, 380, 380, 60380))
        del r["tax_exempt_interest"][1]["connecticut_fund"]
        with self.assertRaisesRegex(engine.InputError, "connecticut_fund"):
            run(r)

    def test_state_refund(self):
        """Last year's Schedule A: 30,000 is 800 over the 2024 joint standard deduction of 29,200, so all of a 700 refund is taxed. Connecticut takes it back off."""
        r = one(status="mfj")
        r["state_refund"] = {"amount": 700, "itemized_last_year": True, "deducted_income_tax_last_year": True, "unusual": False, "line_5a": 3000, "line_5d": 5000, "line_5e": 5000, "line_17": 30000, "filing_status_last_year": "mfj", "age_or_blind_boxes_last_year": 0}
        L = lines(r)
        self.assertEqual((L["1"], L["42"], L["5"]), (60700, 700, 60000))

    def test_government_interest(self):
        """Interest goes on line 39 and fund dividends on line 40."""
        r = one(interest=[{"payer": "US", "owner": "taxpayer", "amount": 90, "us_treasury": 90}], dividends=[{"payer": "Fund", "owner": "taxpayer", "ordinary": 100, "qualified": 0, "capital_gain_distributions": 0}])
        with self.assertRaisesRegex(engine.InputError, "half"):
            run(r)
        r["connecticut"]["us_government_dividends"] = 55
        L = lines(r)
        self.assertEqual((L["39"], L["40"], L["50"], L["5"]), (90, 55, 145, 60045))
        r["connecticut"]["us_government_dividends"] = 101
        with self.assertRaises(engine.InputError):
            run(r)

    def test_college_and_able_savings(self):
        """$5,000 for one person, $10,000 on a joint return. This year's money is used before money carried in."""
        r = one()
        r["connecticut"].update(college_savings=4000, college_savings_carried_in=3000, able_savings=6000)
        x, st = run(r)
        self.assertEqual((st["L"]["48"], st["L"]["48d"], st["L"]["50"]), (5000, 5000, 10000))
        self.assertTrue(any("$2,000" in n and "five years" in n for n in x["notes"]))
        r = one(status="mfj")
        r["connecticut"].update(college_savings=12000, able_savings=6000)
        self.assertEqual([lines(r)[k] for k in ("48", "48d")], [10000, 6000])

    def test_surviving_spouse_savings_stop(self):
        """The booklet says $10,000, and the law gives that only to a joint return."""
        r = one(status="qss")
        r["connecticut"]["college_savings"] = 5000
        self.assertEqual(lines(r)["48"], 5000)
        r["connecticut"]["college_savings"] = 5001
        self.assertIn("surviving spouse", run(r)[0]["state_stops"]["CT"])


class Retirement(unittest.TestCase):
    def test_teacher_below_the_limit(self):
        """Booklet page 10, example 1: Anna subtracts all 68,000 on line 48b and nothing on line 45."""
        L = lines(one(0, 0, retirement_income=[pension(30000, "teachers"), pension(38000)]))
        self.assertEqual((L["48b"], L["45"], L["5"]), (68000, 0, 0))

    def test_teacher_above_the_limit(self):
        """Example 2: Aubrey, over $100,000, subtracts 20,000 on line 45 and nothing on line 48b."""
        L = lines(one(50000, retirement_income=[pension(40000, "teachers"), pension(25000)]))
        self.assertEqual((L["1"], L["45"], L["48b"]), (115000, 20000, 0))

    def test_teacher_in_between(self):
        """AGI 81,000 is 55%: 55% x 50,000 = 27,500 beats 55% x 20,000 + 15,000 = 26,000. AGI 84,000 is 40%: 8,000 + 15,000 = 23,000 beats 20,000."""
        plans = [pension(30000, "teachers"), pension(20000)]
        L = lines(one(31000, retirement_income=plans))
        self.assertEqual((L["48b"], L["45"]), (27500, 0))
        L = lines(one(34000, retirement_income=plans))
        self.assertEqual((L["48b"], L["45"]), (8000, 15000))

    def test_ira_is_75_percent(self):
        """10,001 x 75% = 7,500.75."""
        L = lines(one(30000, retirement_income=[ira(10001), pension(5000)]))
        self.assertEqual(L["48b"], 12501)

    def test_phase_out_rows(self):
        """Every row on page 25, at both ends. 10,000 of pension makes the percentage easy to read."""
        joint = ((99999, 10000), (100000, 8500), (104999, 8500), (105000, 7000), (109999, 7000), (110000, 5500), (114999, 5500), (115000, 4000), (119999, 4000), (120000, 2500), (124999, 2500), (125000, 1000), (129999, 1000), (130000, 500), (139999, 500),
                 (140000, 250), (149999, 250), (150000, 0))
        other = ((74999, 10000), (75000, 8500), (77499, 8500), (77500, 7000), (79999, 7000), (80000, 5500), (82499, 5500), (82500, 4000), (84999, 4000), (85000, 2500), (87499, 2500), (87500, 1000), (89999, 1000), (90000, 500), (94999, 500), (95000, 250),
                 (99999, 250), (100000, 0))
        for status, rows in (("mfj", joint), ("single", other), ("hoh", other)):
            for agi, off in rows:
                self.assertEqual(lines(one(agi - 10000, status=status, retirement_income=[pension(10000)]))["48b"], off, (status, agi))

    def test_military_and_railroad(self):
        """All of both comes off at any income, and neither counts for line 48b."""
        L = lines(one(150000, retirement_income=[pension(20000, "military"), pension(6000, "railroad"), pension(1000, "not_a_pension")]))
        self.assertEqual((L["44"], L["43"], L["48b"], L["5"]), (20000, 6000, 0, 151000))
        L = lines(one(20000, retirement_income=[pension(1000, "not_a_pension")]))
        self.assertEqual((L["48b"], L["50"]), (0, 0))

    def test_kind_is_asked(self):
        r = one(retirement_income=[pension(1000, None)])
        with self.assertRaisesRegex(engine.InputError, "connecticut_kind"):
            run(r)

    def test_surviving_spouse_stops(self):
        """Neither the law nor the booklet's table says which limit a surviving spouse uses. Under $75,000 it's all of it either way, and at $150,000 it's zero."""
        for wages in (66000, 130000):
            self.assertIn("surviving spouse", run(one(wages, status="qss", retirement_income=[pension(9000)]))[0]["state_stops"]["CT"])
        for wages in (30000, 65999):
            self.assertEqual(lines(one(wages, status="qss", retirement_income=[pension(9000)]))["48b"], 9000)
        self.assertEqual(lines(one(150000, status="qss", retirement_income=[pension(9000)]))["48b"], 0)

    def ssa(self, wages, box5=20000, status="single", railroad=None):
        x = {"owner": "taxpayer", "box5": box5, "includes_earlier_years": False}
        if railroad is not None:
            x["connecticut_railroad"] = railroad
        r = one(wages, status=status, ssa_1099=[x])
        r["taxpayer"]["birth_date"] = "1955-04-12"
        return r

    def test_social_security_all_off(self):
        """57,999 + 85% x 20,000 = 74,999, under $75,000."""
        L = lines(self.ssa(57999))
        self.assertEqual((L["1"], L["41"], L["5"]), (74999, 17000, 57999))

    def test_social_security_partly_off(self):
        """At 75,000: A 20,000; B 58,000 + 10,000 - 25,000 = 43,000; 25% of 20,000 = 5,000; 17,000 - 5,000 = 12,000."""
        st = run(self.ssa(58000, railroad=False))[1]
        self.assertEqual((st["L"]["1"], st["L"]["41"], st["L"]["43"]), (75000, 12000, 0))
        self.assertEqual([x for _, x in st["sheets"]["Social Security Benefit Adjustment Worksheet"].values()], [20000, 43000, 20000, 5000, 17000, 12000])

    def test_head_of_household_uses_the_higher_limit(self):
        """$100,000 for Social Security, though pensions use $75,000."""
        self.assertEqual(lines(self.ssa(82999, status="hoh"))["41"], 17000)
        self.assertEqual(lines(self.ssa(83000, status="hoh", railroad=False))["41"], 12000)

    def test_railroad_social_security(self):
        """The 5,000 that line 41 leaves in comes off on line 43 when it's all from a blue RRB-1099."""
        L = lines(self.ssa(58000, railroad=True))
        self.assertEqual((L["41"], L["43"], L["5"]), (12000, 5000, 58000))
        with self.assertRaisesRegex(engine.InputError, "connecticut_railroad"):
            run(self.ssa(58000))
        r = self.ssa(58000, railroad=True)
        r["ssa_1099"].append(dict(r["ssa_1099"][0], connecticut_railroad=False))
        self.assertIn("railroad", run(r)[0]["state_stops"]["CT"])


class Credits(unittest.TestCase):
    CAR = {"town": "Hartford", "car": "2020 Ford", "dates_paid": ["2025-07-01"], "paid": 250}
    HOME = {"town": "Hartford", "address": "1 Main Street", "dates_paid": ["2025-07-01"], "paid": 5000}

    def credit(self, wages, status="single", **tax):
        r = one(wages, status=status)
        r["connecticut"]["property_tax"] = tax
        return lines(r)

    def test_property_tax_credit(self):
        """60,000 is .30: 300 - 90 = 210. A car alone at 250: 250 x .30 = 75, so 175."""
        L = self.credit(60000, home=self.HOME)
        self.assertEqual((L["63"], L["65"], L["66"], L["67"], L["68"], L["11"]), (5000, 300, ".30", 90, 210, 210))
        self.assertEqual(self.credit(60000, cars=[self.CAR])["11"], 175)
        self.assertEqual(self.credit(109501, home=self.HOME)["11"], 0)

    def test_number_of_cars(self):
        """One car for one person: the one with the higher tax. Two on a joint return."""
        small = dict(self.CAR, paid=40)
        L = self.credit(40000, cars=[small, self.CAR])
        self.assertEqual((L["61"], L["62"], L["11"]), (250, 0, 250))
        L = self.credit(60000, "mfj", cars=[small, self.CAR, dict(self.CAR, paid=30)])
        self.assertEqual((L["61"], L["62"], L["11"]), (250, 40, 290))

    def test_no_tax_means_no_schedule(self):
        """Page 2: skip lines 11 and 12 when line 10 is zero."""
        L = self.credit(14000, home=self.HOME)
        self.assertEqual((L["10"], L["11"], L["12"], L["60"]), (0, 0, 0, 0))

    def test_only_this_years_payments(self):
        with self.assertRaisesRegex(engine.InputError, "2025"):
            self.credit(60000, home=dict(self.HOME, dates_paid=["2026-01-02"]))
        with self.assertRaisesRegex(engine.InputError, "town"):
            self.credit(60000, home={"paid": 100})

    def test_credit_larger_than_tax(self):
        """16,000 single is 1,000 x 2% = 20, less 75% = 5. Line 11 still shows the credit and line 12 is zero."""
        L = self.credit(16000, home=self.HOME)
        self.assertEqual((L["10"], L["11"], L["12"], L["14"]), (5, 300, 0, 0))

    def test_stillborn(self):
        """$2,500, up to the tax that's left. 2,317 at 60,000."""
        r = one()
        r["connecticut"]["stillborn_certificates"] = 1
        st = run(r)[1]
        self.assertEqual((st["L"]["13"], st["L"]["14"]), (2317, 0))
        self.assertEqual([x for _, x in st["sheets"]["Schedule CT-IT Credit"].values()], [2317, 2500, 2317, 2317])

    def test_earned_income_credit(self):
        """40% of the federal credit, plus 250 with a child. The federal table gives 4,328 for one child at these wages."""
        x, st = run(one(18000, status="hoh"))
        self.assertEqual(x["federal"]["f1040"]["27a"], 4328)
        E = {k: v for k, (_, v) in st["sheets"]["Schedule CT-EITC"].items()}
        self.assertEqual((E["8"], E["10"], E["15a"], E["16"], st["L"]["20a"]), (4328, 1731, 250, 1981, 1981))       # 1,731.20
        self.assertNotIn("6a C", E)

    def test_no_child_no_250(self):
        x, st = run(one(10000, 0))
        eic = x["federal"]["f1040"]["27a"]
        self.assertGreater(eic, 0)
        self.assertEqual(st["L"]["20a"], round(eic * .4))
        self.assertNotIn("15a", st["sheets"]["Schedule CT-EITC"])
        self.assertEqual(st["sheets"]["Schedule CT-EITC"]["6a C"][1], 10000)            # wages, but nothing withheld

    def test_use_tax(self):
        """1% of 100 = 1. 6.35% of 1,000 = 63.50, less 20 = 43.50. The third one paid more elsewhere, so it's zero and not less. 7.75% of 2,000 = 155. 2.99% of 500 = 14.95."""
        r = one()
        r["connecticut"]["use_tax"] = [dict(kind=k, price=p, sales_tax_paid=t) for k, p, t in (("computer_services", 100, 0), ("general", 1000, 20), ("general", 100, 9), ("luxury", 2000, 0), ("boats", 500, 0))]
        L = lines(r)
        self.assertEqual([L[k] for k in ("69a", "69b", "69c", "69d", "69", "15")], [1, 44, 155, 15, 215, 215])
        r["connecticut"]["use_tax"] = 0
        self.assertEqual(lines(r)["15"], 0)
        for wrong in ("table", 25, [{"kind": "car", "price": 5, "sales_tax_paid": 0}]):
            r["connecticut"]["use_tax"] = wrong
            with self.assertRaisesRegex(engine.InputError, "use_tax"):
                run(r)


class Paperwork(unittest.TestCase):
    def many(self, n):
        r = one(10000, 100.50)
        r["w2s"] = [copy.deepcopy(r["w2s"][0]) for _ in range(n)]
        return r

    def test_more_than_five_w2s(self):
        """Each row is in whole dollars, so 100.50 is 101. Two go on the extra schedule."""
        st = run(self.many(7))[1]
        self.assertEqual((st["L"]["18f"], st["L"]["18"]), (202, 707))
        W = {k: x for k, (_, x) in st["sheets"]["Supplemental Schedule CT-1040WH"].items()}
        self.assertEqual(W, {"1": 2, "2a B": 10000, "2a C": 101, "2b B": 10000, "2b C": 101, "3": 202})
        self.assertNotIn("Supplemental Schedule CT-1040WH", run(self.many(5))[1]["sheets"])
        self.assertIn("twelve", run(self.many(13))[0]["state_stops"]["CT"])

    def test_1099_withholding(self):
        r = one(retirement_income=[pension(9000, connecticut_withheld=300)])
        with self.assertRaisesRegex(engine.InputError, "connecticut_distribution"):
            run(r)
        r["retirement_income"][0]["connecticut_distribution"] = 8800
        L = lines(r)
        self.assertEqual((L["18b B"], L["18b C"], L["18"]), (8800, 300, 2800))

    def test_payments(self):
        r = one(estimated_payments={"federal": 0, "connecticut": 400})
        r["connecticut"].update(credit_from_last_year=50, extension_payment=70)
        L = lines(r)
        self.assertEqual((L["19"], L["20"], L["21"]), (450, 70, 3020))

    def test_stops(self):
        for key in ("taxed_by_another_state", "other_adjustments", "other_credits"):
            r = one()
            r["connecticut"][key] = True
            self.assertIn("CT", run(r)[0]["state_stops"], key)

    def test_loss_shows_zero_where_the_form_wants_it(self):
        """A business loss can take line 5 below zero. Lines 6 to 16 and use tax still need their 0."""
        r = one(0, 0)
        r["connecticut"]["able_savings"] = 700
        st = run(r)[1]
        self.assertEqual((st["L"]["5"], st["T"]["3"]), (-700, 0))
        for line in ("1", "5", "6", "8", "10", "12", "14", "15", "16", "17", "69"):
            self.assertIn(line, st["sheets"]["Form CT-1040"], line)

    def test_lines_are_in_the_forms_order(self):
        order = [k.split()[0] for k in ct.LABELS]
        page = ["1", "2", "3", "4", "5", "6", "8", "10", "11", "12", "13", "14", "15", "16", "17", "18a", "18a", "18b", "18b", "18c", "18c", "18d", "18d", "18e", "18e", "18f", "18", "19", "20", "20a", "21", "22", "25", "26", "30", "31", "32", "38", "39", "40", "41",
                "42", "43", "44", "45", "48", "48b", "48d", "50", "60", "61", "62", "63", "64", "65", "66", "67", "68", "69a", "69b", "69c", "69d", "69"]
        self.assertEqual(order, page)

    def test_relationship_codes(self):
        for word, code in (("Daughter", 1), ("stepson", 1), ("Niece", 2), ("grandson", 3), ("Foster child", 4), ("Mother", 5), ("Sister", 5), ("Adopted son", 1), ("Great-niece", 5)):
            self.assertEqual(ct.relationship(word), code, word)

    def packet(self, r):
        x = engine.compute(r)
        private = prepare.clean_private({"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654"}, x["federal"]["deps"])
        return " ".join(" ".join(p.extract_text() for p in PdfReader(BytesIO(packet.build(r, x, private, lambda key: Path("/nowhere"), date(2026, 3, 1)))).pages).split())

    def test_packet_says_what_to_write(self):
        text = self.packet(copy.deepcopy(EXAMPLE))
        for words in ("PO Box 2976", "blue or black ink", "Ana Sample, 02-01-2015, code 1", "2021 Honda Civic", "07152025", "Married filing jointly", "USA", "no boxes to type in", "Don't use staples"):
            self.assertIn(words, text)
        self.assertNotIn("PO Box 2977", text)

    def test_owing_packet(self):
        text = self.packet(one(held=1000))
        self.assertIn("PO Box 2977", text)
        self.assertIn("Commissioner of Revenue Services", text)

    def test_child_details_on_the_credit_schedule(self):
        text = self.packet(one(18000, status="hoh"))
        self.assertIn("Child 1: Ana Sample, born 2015, code 1, 12 months", text)


if __name__ == "__main__":
    unittest.main()
