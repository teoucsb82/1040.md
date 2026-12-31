"""Kentucky. The expected numbers were worked out by hand from the 2025 Form 740 booklet, forms and tables."""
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

DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/kentucky.json").read_text(), parse_float=D)
MAIN, M, ITEMIZED, ITC, P, COLLEGE, KW2 = "Form 740", "Schedule M", "Schedule A", "Schedule ITC", "Schedule P", "Form 8863-K", "Schedule KW-2"
PRIVATE = {"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654", "dependent_ssns": ["000-11-2222", "000-11-3333", "000-11-4444", "000-11-5555"], "employer_ids": ["00-1234567", "00-7654321"]}


def family(**kentucky):
    r = json.loads((ROOT / "examples/states/ky.json").read_text())
    r["kentucky"].update(kentucky)
    return r


def w2(owner, employer, wages, tax=0, state="KY", **more):
    base = min(wages, 176100)
    return {"owner": owner, "employer": employer, "box1": wages, "box2": 0, "box3": base, "box4": round(base * .062, 2), "box5": wages,
            "box6": round(wages * .0145 + max(0, wages - 200000) * .009, 2), "state": [{"state": state, "wages": wages, "tax": tax}], **more}


def pair(a=0, b=0, births=(), **kentucky):
    """A couple with wages of a and b."""
    r = family(other_children=[], spouses_lived_together=True)
    r["kentucky"].update(kentucky)
    kid = r["dependents"][0]
    r.update(dependents=[dict(kid, first=n, birth_date=d) for n, d in zip(("Ana", "Leo", "Rosa", "Max"), births)], interest=[], qbi_loss_carryforward=0, itemized_deductions={},
             w2s=[w2("taxpayer", "Example Books", a)] * bool(a) + [w2("spouse", "Sample Diner", b)] * bool(b))
    return r


def parent(births=(), wages=0, status="hoh", **kentucky):
    r = pair(wages, births=births, **kentucky)
    del r["spouse"]
    r["filing_status"] = status
    return r


def single(wages=0, tax=0, **kentucky):
    r = parent([], wages, "single", **kentucky)
    if wages:
        r["w2s"][0]["state"][0]["tax"] = tax
    return r


def everything(r):
    x = engine.compute(copy.deepcopy(r))
    if x["state_stops"]:
        raise AssertionError(x["state_stops"])
    return x


def kentucky(r):
    return everything(r)["states"]["KY"]


def sheet(r, form, *keys):
    S = kentucky(r)["V"].get(form) or {}
    return [S.get(k, 0) for k in keys]


def lines(r, *keys):
    return sheet(r, MAIN, *keys)


def notes(r):
    return " ".join(everything(r)["notes"])


def older(r, *people, day="1950-04-12"):
    for who in people:
        r[who]["birth_date"] = day
    return r


def pension(r, *plans, owner="taxpayer"):
    """plans: (amount, {more answers})"""
    r["retirement_income"] += [{"payer": f"Example Pension {i}", "owner": owner, "kind": "pension", "code": "7", "box1": x, "box2a": x, "federal_withheld": 0, **more} for i, (x, more) in enumerate(plans, 1)]
    return r


def business(owner, gross, expenses):
    """A plain Schedule C, with no car, stock or home office."""
    x = json.loads((ROOT / "examples/reseller.json").read_text())["businesses"][0]
    x.update(owner=owner, what="Bookkeeping", gross_receipts=gross, returns=0, expenses={"supplies": expenses} if expenses else {}, other_expenses=[], inventory=None, vehicle=None, home_office=None)
    return {k: v for k, v in x.items() if v is not None}


OTHER = {"kentucky_kind": "other"}


class Stops(unittest.TestCase):
    def stops(self, r, *words):
        said = engine.compute(copy.deepcopy(r))["state_stops"].get("KY", "")
        for word in words:
            self.assertIn(word, said)

    def asks(self, r, *words):
        with self.assertRaises(engine.InputError) as e:
            engine.compute(copy.deepcopy(r))
        for word in words:
            self.assertIn(word, str(e.exception))


class Tables(unittest.TestCase):
    PRINTED = """15,650 21,150 26,650 32,150 100
                 16,276 21,996 27,716 33,436 90
                 16,902 22,842 28,782 34,722 80
                 17,528 23,688 29,848 36,008 70
                 18,154 24,534 30,914 37,294 60
                 18,780 25,380 31,980 38,580 50
                 19,406 26,226 33,046 39,866 40
                 19,876 26,861 33,846 40,831 30
                 20,345 27,495 34,645 41,795 20
                 20,815 28,130 35,445 42,760 10"""

    def test_family_size(self):
        """Every row and column of the table on page 2 of Schedule ITC, at the top of the row and $1 over it."""
        from states.ky import family_percent
        rows = [[int(x.replace(",", "")) for x in row.split()] for row in self.PRINTED.splitlines()]
        for i, (*tops, share) in enumerate(rows):
            after = rows[i + 1][4] if i + 1 < len(rows) else 0
            for size, top in enumerate(tops, 1):
                self.assertEqual((family_percent(top, size, DATA), family_percent(top + 1, size, DATA)), (share, after), (size, top))
        self.assertEqual([family_percent(0, n, DATA) for n in (1, 2, 3, 4)], [100] * 4)

    def test_booklet_examples(self):
        """Schedule ITC, page 8."""
        from states.ky import family_percent
        self.assertEqual((family_percent(22650, 2, DATA), family_percent(33000, 4, DATA)), (80, 90))

    def test_use_tax_table(self):
        """Page 13 of the booklet. 0.08% of 150,000 is 120."""
        for wages, tax in ((10000, 5), (10001, 15), (20000, 15), (20001, 20), (30000, 20), (30001, 30), (40000, 30), (40001, 40), (50000, 40), (50001, 60), (75000, 60), (75001, 80), (100000, 80), (100001, 80), (150000, 120)):
            with self.subTest(wages):
                self.assertEqual(lines(single(wages, use_tax="table", use_tax_large_items=0), "27"), [tax])


class Tax(Stops):
    def test_one_flat_rate(self):
        """(40,000 - 3,270) x 4% is 1,469.20."""
        self.assertEqual(lines(single(40000), "5B", "9B", "10B", "11B", "12B", "19", "28", "36"), [40000, 40000, 3270, 36730, 1469, 1469, 1469, 1469])
        self.assertEqual(lines(single(3000), "11B", "12B"), [0, 0])

    def test_unmarried_parents_get_the_same_deduction(self):
        """The booklet counts head of household and surviving spouse as single. (50,000 - 3,270) x 4% is 1,869.20."""
        for status in ("hoh", "qss"):
            r = parent(["2015-02-01"], 50000, status)
            self.assertEqual(lines(r, "10B", "12B"), [3270, 1869], status)
            self.assertEqual(kentucky(r)["way"], "single")

    def test_joint_return_has_one_deduction(self):
        r = pair(50000)
        self.assertEqual(lines(r, "5B", "5A", "10B", "12B"), [50000, 0, 3270, 1869])
        self.assertEqual(kentucky(r)["way"], "joint")

    def test_claimed_by_a_parent(self):
        """The deduction isn't smaller, and Schedule ITC says they can still have the family size credit.
        (18,000 - 3,270) x 4% is 589. 18,000 is in the 60% row: 353.40 off."""
        r = single(18000)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(lines(r, "10B", "12B", "21", "26"), [3270, 589, 353, 236])
        """On a joint return too. (24,000 - 3,270) x 4% is 829.20, and 24,000 is in the 60% row for two: 497.40 off."""
        r = pair(24000)
        r["spouse"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(lines(r, "10B", "12B", "21", "26"), [3270, 829, 497, 332])


class Couples(Stops):
    def test_example(self):
        """Interest is 102, and 40 of it is from the Treasury. Half of each is the spouse's: 24,000 + 51 = 24,051 and 20.
        A: (24,031 - 3,270) x 4% = 830.44. B: (36,031 - 3,270) x 4% = 1,310.44. Together 2,140. Tax withheld is 1,450 + 890.
        One joint return: (60,062 - 3,270) x 4% = 2,271.68."""
        r = family()
        self.assertEqual(lines(r, "5A", "5B", "8A", "8B", "9A", "9B", "10A", "10B", "12A", "12B", "19", "31a", "37", "41"), [24051, 36051, 20, 20, 24031, 36031, 3270, 3270, 830, 1310, 2140, 2340, 200, 200])
        self.assertEqual(kentucky(r)["way"], "combined")
        self.assertIn("$132", notes(r))

    def test_two_deductions_on_a_combined_return(self):
        """(20,000 - 3,270) x 4% = 669.20 and (30,000 - 3,270) x 4% = 1,069.20."""
        self.assertEqual(lines(pair(30000, 20000), "12A", "12B", "19"), [669, 1069, 1738])
        """A second income under 3,270 still helps: (48,000 - 3,270) x 4% = 1,789.20, and joint is 1,869."""
        self.assertEqual(lines(pair(48000, 2000), "11A", "12A", "12B", "19"), [0, 0, 1789, 1789])

    def test_a_joint_return_can_win(self):
        """The spouse's pension isn't taxed, so a second deduction is worth nothing, and their $40 credit would be lost in a column with no tax. 1,869 - 40."""
        r = pension(older(pair(50000), "spouse"), (5000, {}), owner="spouse")
        self.assertEqual(kentucky(r)["way"], "joint")
        self.assertEqual(lines(r, "17B", "18B", "19"), [40, 1829, 1829])

    def test_one_spouses_loss(self):
        """A loss helps the other spouse only on a joint return. Joint: (50,000 - 5,000 - 3,270) x 4% = 1,669.20. Combined is 1,869."""
        r = pair(50000)
        r["businesses"] = [business("spouse", 1000, 6000)]
        self.assertEqual(lines(r, "5A", "5B", "19"), [0, 45000, 1669])
        self.assertEqual(kentucky(r)["way"], "joint")

    def test_credits_stay_in_their_column(self):
        """A: (4,000 - 3,270) x 4% = 29, less their 40 is 0. B: (46,000 - 3,270) x 4% = 1,709."""
        self.assertEqual(lines(older(pair(46000, 4000), "spouse"), "12A", "17A", "18A", "12B", "17B", "18B", "19"), [29, 40, 0, 1709, 0, 1709, 1709])

    def test_itemizing(self):
        """12,000 is more than two standard deductions, so a combined return can't be lower, and nobody has to say whose the interest is. (50,000 - 12,000) x 4%."""
        r = pair(30000, 20000)
        r["itemized_deductions"] = {"mortgage_interest": 10000, "mortgage_within_limits": True, "charity_cash": 2000}
        r["interest"] = [{"payer": "Example Bank", "amount": 100}]
        self.assertEqual(lines(r, "10B", "11B", "19"), [12000, 38100, 1524])
        self.assertEqual(sheet(r, ITEMIZED, "1", "6", "7", "11", "15"), [10000, 10000, 2000, 2000, 12000])
        """5,000 is less than two: a combined return with 3,270 each still wins."""
        r["itemized_deductions"] = {"charity_cash": 5000}
        self.asks(r, "interest #1", "owner")
        r["interest"] = []
        self.assertEqual((lines(r, "10A", "10B", "19"), sheet(r, ITEMIZED, "15")), ([3270, 3270, 1738], [0]))

    def test_whose_income(self):
        """The spouse's business makes 10,000. Self-employment tax is 9,235 x 15.3% = 1,412.96, and half of 1,413 is 707 with rounding. The taxpayer's stock gain is 1,000,
        and the spouse lost 5,000. Only 3,000 of the joint 4,000 loss counts, so the spouse's loss is 4,000. Dividends of 301 are half each, 150.50.
        A: 20,000 + 10,000 - 707 - 4,000 + 150.50 = 25,443.50, or 25,444. B: 40,000 + 1,000 + 150.50, the rest of 66,594 (which is 41,150)."""
        r = pair(40000, 20000)
        r["businesses"] = [business("spouse", 10000, 0)]
        sale = {"broker": "Example Brokerage", "term": "long", "on_1099b": True, "basis_reported_to_irs": True}
        r["sales"] = [dict(sale, owner="taxpayer", proceeds=3000, cost=2000), dict(sale, owner="spouse", proceeds=1000, cost=6000)]
        r["dividends"] = [{"payer": "Example Fund", "owner": "joint", "ordinary": 301, "qualified": 0}]
        r["kentucky"]["us_government_dividends"] = 101
        self.assertEqual(lines(r, "5A", "5B"), [25444, 41150])
        self.assertEqual(sheet(r, M, "8A", "8B"), [51, 50])
        for section in ("dividends", "sales"):
            bad = copy.deepcopy(r)
            del bad[section][0]["owner"]
            self.asks(bad, section, "owner")

    def test_rest_of_the_split(self):
        """Unemployment, Social Security, an IRA deduction and student loan interest go to the person they belong to.
        Taxpayer: 40,000 wages - 1,000 student loan interest. Spouse: 20,000 + 3,000 unemployment - 2,000 IRA."""
        r = pair(40000, 20000, student_loan_owner="taxpayer")
        r["unemployment"] = [{"owner": "spouse", "amount": 3000}]
        r["adjustments"] = {"student_loan_interest": 1000, "ira": {"taxpayer": {"traditional": 0, "roth": 0, "covered_by_work_plan": False}, "spouse": {"traditional": 2000, "roth": 0, "covered_by_work_plan": False}}}
        r["retirement_savings"] = {who: {"full_time_student": False, "distributions": 0} for who in ("taxpayer", "spouse")}
        self.assertEqual(lines(r, "5A", "5B"), [21000, 39000])
        del r["kentucky"]["student_loan_owner"]
        self.asks(r, "student_loan_owner")

    def test_losses_from_last_year(self):
        """A carryover of 2,000 that was the spouse's."""
        r = pair(40000, 20000)
        r["capital_loss_carryover"] = {"short": 0, "long": 2000}
        self.asks(r, "loss_carryover_owner")
        r["kentucky"]["loss_carryover_owner"] = "spouse"
        self.assertEqual(lines(r, "5A", "5B"), [18000, 40000])

    def test_no_questions_when_there_is_no_tax(self):
        """20,000 is under 21,150, so the family size credit takes all of it."""
        r = pair(10000, 10000)
        r["interest"] = [{"payer": "Example Bank", "amount": 100}]
        self.assertEqual(lines(r, "26"), [0])


class Changes(Stops):
    def test_bonds(self):
        """1,000 of tax-exempt interest, 300 of it from Kentucky. The other 700 is taxed. 100 of the 500 of interest is from the Treasury."""
        r = single(40000)
        r["tax_exempt_interest"] = [{"payer": "Example Fund", "amount": 1000}]
        self.asks(r, "kentucky_exempt")
        r["tax_exempt_interest"][0]["kentucky_exempt"] = 300
        r["interest"] = [{"payer": "Example Bank", "amount": 500, "us_treasury": 100}]
        self.assertEqual(sheet(r, M, "1B", "6B", "8B", "15B", "17B"), [700, 700, 100, 100, 100])
        self.assertEqual(lines(r, "5B", "6B", "7B", "8B", "9B"), [40500, 700, 41200, 100, 41100])

    def test_social_security(self):
        """Kentucky doesn't tax any of it."""
        r = older(single(40000), "taxpayer")
        r["ssa_1099"] = [{"owner": "taxpayer", "box5": 20000, "includes_earlier_years": False}]
        self.assertEqual(sheet(r, M, "10B"), [17000])
        self.assertEqual(lines(r, "5B", "9B"), [57000, 40000])

    def test_military_and_election_pay(self):
        r = pair(40000, 20000, military_pay={"taxpayer": 12000}, election_work_pay={"spouse": 250})
        self.assertEqual(sheet(r, M, "13A", "13B", "14A", "14B", "17A", "17B"), [0, 12000, 250, 0, 250, 12000])
        self.asks(single(5000, military_pay={"taxpayer": 5001}), "military_pay", "more than")

    def test_new_federal_deductions_do_not_carry_over(self):
        """Tips, overtime and the senior deduction come after adjusted gross income, and Kentucky follows the federal law of 2024."""
        r = older(single(40000), "taxpayer")
        self.assertTrue(everything(r)["federal"]["f1040"]["13b"])
        self.assertEqual(lines(r, "11B"), [36730])

    def test_state_refund(self):
        """Last year they itemized 20,000, with 5,000 of income tax. The federal return taxes the 400 refund and Kentucky doesn't."""
        r = single(40000)
        r["state_refund"] = {"amount": 400, "itemized_last_year": True, "deducted_income_tax_last_year": True, "unusual": False, "line_5a": 5000, "line_5d": 5000, "line_5e": 5000, "line_17": 20000,
                             "filing_status_last_year": "single", "age_or_blind_boxes_last_year": 0}
        self.assertEqual((lines(r, "5B", "9B"), sheet(r, M, "7B")), ([40400, 40000], [400]))


class Pensions(Stops):
    def test_first_31110(self):
        """40,000 - 31,110 = 8,890. (8,890 - 3,270) x 4% = 224.80, less 40 for being 65."""
        r = pension(older(single(), "taxpayer"), (40000, OTHER))
        self.assertEqual((sheet(r, M, "9B"), lines(r, "9B", "12B", "17B", "19")), ([31110], [8890, 225, 40, 185]))
        self.assertEqual(sheet(r, P, "4 B"), [0])
        self.assertEqual(sheet(pension(single(), (31110, {})), M, "9B"), [31110])

    def test_more_than_that_has_to_be_named(self):
        self.asks(pension(single(), (31111, {})), "kentucky_kind")
        self.asks(pension(single(), (20000, {}), (20000, {})), "kentucky_kind")

    def test_each_spouse_has_their_own(self):
        """8,890 taxed in each column: 225 - 40 each. A joint return would be (17,780 - 3,270) x 4% - 80 = 500."""
        r = pension(pension(older(pair(), "taxpayer", "spouse"), (40000, OTHER)), (40000, OTHER), owner="spouse")
        self.assertEqual((sheet(r, M, "9A", "9B"), lines(r, "18A", "18B", "19")), ([31110, 31110], [185, 185, 370]))
        """One spouse can't use what the other didn't. 50,000 and 5,000 is 36,110 off, added together on a joint return when the second spouse has nothing left to tax."""
        r = pension(pension(older(pair(), "taxpayer", "spouse"), (50000, OTHER)), (5000, {}), owner="spouse")
        self.assertEqual(sheet(r, M, "9A", "9B"), [0, 36110])

    def test_government_before_1998(self):
        """Retired in 1995: all of it is exempt, with 31,110 more for the IRA."""
        r = pension(single(), (50000, {"kentucky_kind": "government", "retired_on": "1995-06-30"}))
        r["retirement_income"].append({"payer": "Example Trust", "owner": "taxpayer", "kind": "ira", "code": "7", "box1": 40000, "nondeductible_contributions": False, "converted_to_roth": False, "charity_direct": 0, "federal_withheld": 0})
        self.assertEqual(sheet(r, P, "1a B", "1c B", "2 B", "3 B", "4 B"), [50000, 50000, 40000, 31110, 81110])
        self.assertEqual(lines(r, "9B"), [8890])

    def test_government_after_1997(self):
        """120 of 360 months came before 1998: 33.33% of 80,000 is 26,664. The other 53,336 is over 31,110. 26,664 + 31,110 = 57,774."""
        r = pension(older(single(), "taxpayer"), (80000, {"kentucky_kind": "government", "retired_on": "2017-12-31", "all_service_months": 360, "after_1997_service_months": 240}))
        self.assertEqual(sheet(r, P, "1b B", "1c B", "2 B", "3 B", "4 B"), [26664, 26664, 53336, 31110, 57774])
        """(80,000 - 57,774 - 3,270) x 4% = 758.24, less 40."""
        self.assertEqual(lines(r, "9B", "19"), [22226, 718])
        """Their plan may have already worked out the percentage."""
        plan = r["retirement_income"][0]
        del plan["all_service_months"], plan["after_1997_service_months"]
        self.asks(r, "exempt_percent")
        plan["exempt_percent"] = "33.33"
        self.assertEqual(sheet(r, P, "4 B"), [57774])
        plan["exempt_percent"] = "101"
        self.asks(r, "exempt_percent")

    def test_no_service_before_1998(self):
        r = pension(single(), (40000, {"kentucky_kind": "government", "retired_on": "2020-01-01", "all_service_months": 200, "after_1997_service_months": 200}))
        self.assertEqual((sheet(r, M, "9B"), sheet(r, P, "4 B")), ([31110], [0]))

    def test_railroad(self):
        """Federal law doesn't let a state tax it (45 USC 231m), whenever they retired."""
        r = pension(single(), (45000, {"kentucky_kind": "railroad", "retired_on": "2015-01-01"}), (40000, OTHER))
        self.assertEqual(sheet(r, P, "1b B", "2 B", "4 B"), [45000, 40000, 76110])

    def test_too_many_rows(self):
        old = {"kentucky_kind": "government", "retired_on": "1990-01-01"}
        self.stops(pension(single(), (20000, old), (20000, old), (20000, old)), "Schedule P")

    def test_family_credit_counts_the_whole_pension(self):
        """Kentucky income is 8,890, but modified gross income is the larger federal 40,000. So there's no credit."""
        self.assertEqual(lines(pension(single(), (40000, OTHER)), "19", "21"), [225, 0])


class Itemizing(Stops):
    def test_without_itemizing_on_the_federal_return(self):
        """Property tax and medical bills don't count. 6,000 + 400 + 500 of interest and gifts. (50,000 - 6,900) x 4%."""
        r = single(50000)
        r["itemized_deductions"] = {"mortgage_interest": 6000, "points_not_on_1098": 400, "mortgage_within_limits": True, "charity_cash": 300, "charity_noncash": 200, "real_estate_tax": 3000, "medical_expenses": 9000}
        self.assertFalse(everything(r)["federal"]["itemized"])
        self.assertEqual(sheet(r, ITEMIZED, "1", "3", "6", "7", "8", "11", "15"), [6000, 400, 6400, 300, 200, 500, 6900])
        self.assertEqual(lines(r, "10B", "19"), [6900, 1724])

    def test_smaller_than_the_standard_deduction(self):
        r = single(50000)
        r["itemized_deductions"] = {"charity_cash": 3270}
        self.assertEqual((lines(r, "10B"), sheet(r, ITEMIZED, "15")), ([3270], [0]))

    def test_gifts_limited_by_kentucky_income(self):
        """The pension isn't taxed, so Kentucky income is 10,000. Gifts of cash can be 60% of it, and used goods bring the total up to 50%.
        4,800 in cash leaves 200 of the 500 of goods."""
        r = pension(older(single(10000), "taxpayer"), (31110, {}))
        r["itemized_deductions"] = {"charity_cash": 4800, "charity_noncash": 500}
        self.asks(r, "public_charities_only")
        r["kentucky"]["public_charities_only"] = True
        self.assertEqual((sheet(r, ITEMIZED, "7", "8", "15"), lines(r, "19")), ([4800, 200, 5000], [160]))
        self.assertIn("$300", notes(r))
        """7,000 in cash is over 60%."""
        r["itemized_deductions"] = {"charity_cash": 7000}
        self.assertEqual(sheet(r, ITEMIZED, "7", "15"), [6000, 6000])
        """With other kinds of charities, only 20% is sure: 2,000 is under the standard deduction."""
        r["kentucky"]["public_charities_only"] = False
        self.assertEqual(lines(r, "10B"), [3270])

    def test_all_of_them_have_to_be_listed(self):
        self.asks(single(50000, all_deductions_listed=False), "all_deductions_listed")


class Credits(Stops):
    def test_personal(self):
        """40 for being 65, 40 for blindness and 20 for the National Guard."""
        r = older(pair(50000, national_guard={"taxpayer": True}), "taxpayer", "spouse")
        r["taxpayer"]["blind"] = True
        self.assertEqual(sheet(r, ITC, "1", "2", "3", "4", "5", "8", "12"), [40, 40, 20, 100, 40, 40, 140])
        self.assertEqual(lines(r, "17B", "19"), [140, 1729])
        r = older(single(50000), "taxpayer")
        self.assertEqual(sheet(r, ITC, "9", "12"), [40, 0])
        r = older(pair(30000, 20000), "spouse")
        self.assertEqual(sheet(r, ITC, "10", "11"), [0, 40])

    def test_turning_65(self):
        """The form says on or before December 31, 2025."""
        self.assertEqual(lines(older(single(50000), "taxpayer", day="1960-12-31"), "17B"), [40])
        r = older(single(50000), "taxpayer", day="1961-01-01")
        self.assertEqual(lines(r, "17B"), [0])
        self.assertIn("January 1, 1961", notes(r))

    def test_family_size(self):
        """(20,000 - 3,270) x 4% = 669. 20,000 is in the 20% row for one: 133.80."""
        self.assertEqual(lines(single(20000), "20", "19", "21", "22"), [1, 669, 134, 535])
        """One child, 22,650: 775 x 80%."""
        self.assertEqual(lines(parent(["2015-02-01"], 22650), "20", "19", "21", "22"), [2, 775, 620, 155])
        """A couple with two children, 33,000: 1,189 x 90% = 1,070.10."""
        self.assertEqual(lines(pair(33000, births=["2015-02-01", "2017-02-01"]), "20", "19", "21", "22"), [4, 1189, 1070, 119])
        """Four is the most, with a surviving spouse and four children at 42,760: 1,579.60 x 10%."""
        self.assertEqual(lines(parent(["2015-02-01", "2016-02-01", "2017-02-01", "2018-02-01"], 42760, "qss"), "20", "19", "21"), [4, 1580, 158])
        self.assertEqual(lines(parent(["2015-02-01"], 42761), "20", "21"), [0, 0])

    def test_family_size_on_a_combined_return(self):
        """Their incomes are added: 26,000 is in the 40% row for two. (309 + 469) x 40% = 311.20."""
        self.assertEqual(lines(pair(15000, 11000), "12A", "12B", "20", "21", "26"), [309, 469, 2, 311, 467])

    def test_who_is_in_the_family(self):
        """A parent who depends on them doesn't count, and neither does a child who lived somewhere else."""
        r = parent(["2015-02-01"], 22650)
        r["dependents"][0].update(relationship="Mother", birth_date="1950-01-01", qualifying_child=False)
        self.assertEqual(lines(r, "20", "21"), [0, 0])
        """Their own child whose other parent claims them does. 22,650 in the 80% row for two."""
        r = single(22650, other_children=[{"first": "Ana", "last": "Sample", "relationship": "Daughter"}])
        self.assertEqual(lines(r, "20", "21"), [2, 620])
        r = single(22650)
        del r["kentucky"]["other_children"]
        self.asks(r, "other_children")
        """Too much income for any size: no question."""
        r = single(42761)
        del r["kentucky"]["other_children"]
        self.assertEqual(lines(r, "21"), [0])

    def test_living_apart(self):
        r = pair(24000, spouses_lived_together=False)
        self.assertEqual(lines(r, "19", "21"), [829, 0])
        self.assertIn("141.066", notes(r))
        del r["kentucky"]["spouses_lived_together"]
        self.asks(r, "spouses_lived_together")

    def test_income_for_the_family_size_credit(self):
        """Other states' bond interest counts, and so does tax-free Kentucky income such as military pay. 21,000 + 200 is over 21,150, so 90%."""
        r = pair(21000, military_pay={"taxpayer": 5000})
        r["tax_exempt_interest"] = [{"payer": "Example Fund", "owner": "taxpayer", "amount": 200, "kentucky_exempt": 0}]
        """(21,000 + 200 - 5,000 - 3,270) x 4% = 517.20. 90% is 465.30."""
        self.assertEqual(lines(r, "19", "21"), [517, 465])

    def test_child_care(self):
        """20% of 3,000 is 600 on Form 2441, and 20% of that is 120."""
        r = pair(40000, 40000, births=["2020-02-01"])
        r["care"] = {"providers": [{"name": "Example Day Care", "address": "1 Example Street, Lexington, KY 40507", "paid": 5000, "household_employee": False, "relative_who_cannot_count": False, "kind": "organization", "phone": "555-555-0142",
                                    "care_address": "1 Example Street, Lexington, KY 40507"}],
                     "people": [{"who": "dependent 1", "expenses": 5000, "cannot_care_for_self": False}], "benefits": {"carried_in": 0, "forfeited": 0, "expenses_incurred": 5000}}
        x = everything(r)
        self.assertEqual(x["federal"]["s3"]["2"], 600)
        self.assertEqual(lines(r, "24 form", "24"), [600, 120])


def student(r, paid, american=True, address="1 College Road, Lexington, KY 40506", who="dependent 1"):
    r["education"].append({"student": who, "paid": paid, "other_books": 0, "tax_free_help": 0, "earlier_american_opportunity_years": 0 if american else 4, "half_time_in_degree_program": True,
                           "finished_four_years_before": False, "drug_felony": False, "schools": [{"name": "Example College", "address": address, "ein": "00-7654321", "form_1098t_this_year": True, "form_1098t_last_year_box_7": False}]})
    return r


def college(births=("2005-02-01",), wages=60000, **more):
    r = parent(list(births), wages, **more)
    for d in r["dependents"]:
        d["full_time_student"] = True
    return r


class College(Stops):
    def test_american_opportunity(self):
        """4,000 of costs: 2,000 + 25% of 2,000 = 2,500. A quarter of that is 625. (60,000 - 3,270) x 4% = 2,269."""
        r = student(college(kentucky_college={"dependent 1": 5000}), 5000)
        self.assertEqual(sheet(r, COLLEGE, "1c 1", "1d 1", "1e 1", "1f 1", "2", "4", "11", "12", "13", "15", "16", "17", "18"), [4000, 2000, 500, 2500, 2500, 2500, 2500, 625, 2269, 2269, 625, 625, 0])
        self.assertEqual(lines(r, "23", "26"), [625, 1644])

    def test_only_kentucky_undergraduate_costs(self):
        """1,500 of the 5,000: 375. None of it: no credit."""
        self.assertEqual(lines(student(college(kentucky_college={"dependent 1": 1500}), 5000), "23"), [375])
        self.assertEqual(lines(student(college(kentucky_college={}), 5000), "23"), [0])
        self.asks(student(college(), 5000), "kentucky_college")
        self.asks(student(college(kentucky_college={"dependent 1": 5001}), 5000), "kentucky_college", "more than")
        self.asks(student(college(kentucky_college={"dependent 1": 500}), 5000, address="1 College Road, Nashville, TN 37201"), "address")

    def test_lifetime_learning(self):
        """20% of 3,000 is 600. A quarter is 150."""
        r = student(college(kentucky_college={"dependent 1": 3000}), 3000, False)
        self.assertEqual(sheet(r, COLLEGE, "5d 1", "6", "7", "8", "10", "11", "12"), [3000, 3000, 3000, 600, 600, 600, 150])
        """12,000 stops at 10,000: 500 is the most."""
        self.assertEqual(lines(student(college(kentucky_college={"dependent 1": 12000}), 12000, False), "23"), [500])

    def test_income_limit(self):
        """85,000 is halfway from 80,000 to 90,000: 2,500 x 0.500 = 1,250, and a quarter is 312.50."""
        r = student(college(wages=85000, kentucky_college={"dependent 1": 4000}), 4000)
        self.assertEqual(sheet(r, COLLEGE, "3", "4", "12"), ["0.500", 1250, 313])
        self.assertEqual(lines(student(college(wages=90000, kentucky_college={"dependent 1": 4000}), 4000), "23"), [0])

    def test_what_is_left_over(self):
        """24,000 is in the 60% row for two: 829 - 497 = 332 of tax, so 293 of the 625 waits."""
        r = student(college(wages=24000, kentucky_college={"dependent 1": 4000}), 4000)
        self.assertEqual(sheet(r, COLLEGE, "13", "15", "16", "17", "18"), [332, 332, 332, 332, 293])
        self.assertIn("$293", notes(r))

    def test_no_federal_tax_left(self):
        """At 20,000 there's no federal tax for the lifetime learning credit to lower, and no Kentucky tax. The 150 still carries over."""
        r = student(college(wages=20000, kentucky_college={"dependent 1": 3000}), 3000, False)
        self.assertIsNone(everything(r)["federal"]["s8863"])
        self.assertEqual(sheet(r, COLLEGE, "12", "17", "18"), [150, 0, 150])

    def test_earlier_years(self):
        """Tax of 332 pays for 2020's 100 and 2023's 200 first, then 32 of this year's 625."""
        r = student(college(wages=24000, kentucky_college={"dependent 1": 4000}, education_credit_left_over={"2020": 100, "2023": 200}), 4000)
        self.assertEqual(sheet(r, COLLEGE, "19", "20", "23", "25", "26", "28", "30", "31", "32", "33", "34", "14", "15", "16", "17", "18"), [332, 100, 200, 300, 232, 232, 232, 0, 32, 0, 300, 300, 32, 32, 332, 593])
        """Without tuition this year, 829 of old credit: 2021's 300 is used, and 32 of 2024's. 497 of it waits."""
        r = parent(["2015-02-01"], 24000, education_credit_left_over={"2021": 300, "2024": 529})
        self.assertEqual(sheet(r, COLLEGE, "25", "26", "27", "28", "30", "32", "33", "34", "17", "18"), [829, 332, 0, 32, 32, 32, 497, 332, 332, 0])
        self.asks(single(50000, education_credit_left_over={"2019": 100}), "education_credit_left_over", "2020")

    def test_room_for_two_students(self):
        r = college(["2005-02-01", "2005-02-01", "2006-02-01"], 80000, kentucky_college={f"dependent {i}": 1000 for i in (1, 2, 3)})
        for i in (1, 2, 3):
            student(r, 1000, who=f"dependent {i}")
        self.stops(r, "two students")


class PaymentsAndStops(Stops):
    def test_use_tax(self):
        """6% of 2,000 for the big purchase, and 40 from the table for income of 45,000."""
        self.assertEqual(lines(single(45000, use_tax="table", use_tax_large_items=2000), "27"), [160])
        """Cents count until the end: 6% of 2,008.40 is 120.50."""
        self.assertEqual(lines(single(45000, use_tax="table", use_tax_large_items=2008.40), "27"), [161])
        self.assertEqual(lines(single(45000, use_tax=12.4), "27", "28"), [12, 1681])
        self.asks(single(45000, use_tax="table"), "use_tax_large_items")

    def test_payments(self):
        """1,469 of tax. 1,000 withheld + (100 + 50 + 25) + 80 for the West End = 1,255."""
        r = single(40000, 1000, credit_from_last_year=50, extension_payment=25, west_end_credit=80)
        r["estimated_payments"]["kentucky"] = 100
        self.assertEqual(lines(r, "31a", "31b", "31e", "32", "33", "36", "41"), [1000, 175, 80, 1255, 214, 214, 0])
        self.assertEqual(kentucky(r)["owed"], 214)

    def test_louisville(self):
        r = single(40000)
        r["address"]["city"] = "Louisville"
        self.asks(r, "west_end_credit")

    def test_withholding_is_rounded_row_by_row(self):
        """Schedule KW-2 adds whole dollars: 101 + 101 + 11."""
        r = single(40000)
        r["w2s"] = [w2("taxpayer", "A", 20000, 100.5), w2("taxpayer", "B", 20000, 100.5)]
        r["unemployment"] = [{"owner": "taxpayer", "payer": "Kentucky Office of Unemployment Insurance", "amount": 1000, "kentucky_withheld": 10.5}]
        self.assertEqual(sheet(r, KW2, "11E", "11F", "17E", "17F", "18"), [40000, 202, 1000, 11, 213])
        self.assertEqual(lines(r, "31a"), [213])
        r["w2s"] = [w2("taxpayer", f"Example {i}", 4000, 10) for i in range(11)]
        self.stops(r, "KW-2")

    def test_other_states(self):
        r = single(40000)
        r["w2s"][0]["state"][0].update(state="TN")
        self.stops(r, "TN")
        r["w2s"][0]["state"][0].update(state="IN", tax=900)
        self.assertEqual(lines(r, "19", "31a"), [1469, 0])
        self.assertIn("IN", notes(r))

    def test_yes_means_stop(self):
        for key in ("taxed_by_another_state", "other_adjustments", "other_credits"):
            self.stops(single(40000, **{key: True}), "")
            self.assertIn("KY", engine.compute(single(40000, **{key: True}))["state_stops"])

    def test_notes(self):
        self.assertIn("Form 2210-K", notes(single(40000)))
        self.assertNotIn("Form 2210-K", notes(single(40000, 969)))      # 500 isn't more than 500
        self.assertIn("city", notes(single(40000)))


class Packet(unittest.TestCase):
    def packet(self, r):
        x = everything(r)
        pdf = packet.build(r, x, prepare.clean_private(PRIVATE, x["federal"]["deps"]), lambda key: setup_state.folder(2025, key), date(2026, 3, 1))
        pages = PdfReader(BytesIO(pdf)).pages
        return pages[next(i for i, p in enumerate(pages) if "How to file your Kentucky return" in p.extract_text()):]

    def pages(self, r):
        return [" ".join(p.extract_text().split()) for p in self.packet(r)]

    def setUp(self):
        if setup_state.ready(2025, "KY"):
            self.skipTest("KY forms not downloaded")

    def test_refund(self):
        t = self.pages(family())
        self.assertIn("40618-0006", t[0])
        for words in ("page 3", "driver's license", "political party", "state ID number"):
            self.assertIn(words, t[0])
        self.assertIn("Sample, Maria T & Sample, James", t[1])
        self.assertEqual(sum("42A740 (10-25)" in x for x in t), 3)
        self.assertEqual(sum("42A740-KW2" in x for x in t), 1)
        self.assertFalse(any("Instructions for Schedule" in x or "Page 4 of 4" in x for x in t))

    def test_payment(self):
        t = self.pages(single(40000))
        self.assertIn("40619-0008", t[0])
        self.assertIn("Kentucky State Treasurer", t[0])
        self.assertFalse(any("42A740-KW2" in x for x in t))

    def marks(self, page):
        at = []
        page.extract_text(visitor_text=lambda text, cm, tm, *_: at.append((round(tm[4]), round(tm[5]))) if text.strip() == "X" else None)
        return at

    def test_right_filing_box(self):
        """The four boxes are 496, 481, 462 and 447 points up."""
        for r, up in ((single(40000), 496), (parent(["2015-02-01"], 40000), 496), (parent(["2015-02-01"], 40000, "qss"), 496), (pair(30000, 20000), 481), (pair(50000), 462)):
            (x, y), = self.marks(self.packet(r)[1])
            self.assertTrue(41 < x < 54 and up < y < up + 13, (up, x, y))

    def test_every_form(self):
        r = college(["2005-02-01", "2006-02-01"], 40000, kentucky_college={"dependent 1": 4000, "dependent 2": 3000}, education_credit_left_over={"2024": 40}, national_guard={"taxpayer": True}, political_party={"taxpayer": "none"})
        student(student(r, 4000), 3000, False, who="dependent 2")
        r["itemized_deductions"] = {"charity_cash": 4000}
        pension(r, (45000, {"kentucky_kind": "government", "retired_on": "2017-12-31", "all_service_months": 360, "after_1997_service_months": 240}))
        r["w2s"][0]["state"][0]["tax"] = 2000
        t = " ".join(self.pages(r))
        for code in ("42A740-M", "42A740-A", "42A740ITC", "42A740-P", "42A740-S24", "42A740-KW2"):
            self.assertIn(code, t)


if __name__ == "__main__":
    unittest.main()
