"""Delaware. The expected numbers are rows of the printed tax table, examples from the 2025 booklet, or worked out by hand from it."""
import copy
import json
import re
import shutil
import subprocess
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/do-my-taxes/scripts"))
from pypdf import PdfReader  # noqa: E402

import engine  # noqa: E402
import packet  # noqa: E402
import prepare  # noqa: E402
import setup_state  # noqa: E402
from states import STATES  # noqa: E402
from states import de as delaware  # noqa: E402

DATA = engine.load(2025, "delaware")
FOLDER = setup_state.folder(2025, "delaware")


def example():
    return json.loads((ROOT / "examples/states/de.json").read_text())


def w2(owner, employer, wages, tax=0, state="DE", local=0, **more):
    base = min(wages, 176100)
    return {"owner": owner, "employer": employer, "box1": wages, "box2": 0, "box3": base, "box4": round(base * .062, 2), "box5": wages,
            "box6": round(wages * .0145 + max(0, wages - 200000) * .009, 2), "state": [{"state": state, "wages": wages, "tax": tax, "local_tax": local}], **more}


def single(wages=0, tax=0, born="1994-08-20", **de):
    r, e = json.loads((ROOT / "examples/single.json").read_text()), example()
    r.update(address=e["address"], states=e["states"], w2s=[w2("taxpayer", "Example Books", wages, tax)] * bool(wages), estimated_payments={"federal": 0, "delaware": 0}, qbi_loss_carryforward=0)
    r["taxpayer"]["birth_date"] = born
    r["delaware"] = {**e["delaware"], "college_savings": {}, "retirement_money_for_college": {}, **de}
    return r


def child(first="Ana", born="2015-02-01", **more):
    return dict(example()["dependents"][0], first=first, birth_date=born, **more)


def parent(wages, *kids, **de):
    r = single(wages, **de)
    r.update(filing_status="hoh", dependents=list(kids))
    return r


def pair(a=0, b=0, *kids, born=("1985-04-12", "1983-09-30"), **de):
    r = example()
    r["delaware"].update({"college_savings": {}, "retirement_money_for_college": {}, **de})
    r["taxpayer"]["birth_date"], r["spouse"]["birth_date"] = born
    r.update(dependents=list(kids), interest=[], qbi_loss_carryforward=0, w2s=[w2("taxpayer", "A", a)] * bool(a) + [w2("spouse", "B", b)] * bool(b))
    return r


def everything(r):
    x = engine.compute(copy.deepcopy(r))
    if x["state_stops"]:
        raise AssertionError(x["state_stops"])
    return x


def de(r):
    return everything(r)["states"]["DE"]


def stop(r):
    return engine.compute(copy.deepcopy(r))["state_stops"].get("DE", "")


def notes(r):
    return " ".join(everything(r)["notes"])


def pension(who, amount, kind="pension", code="7", **more):
    return {"payer": "Example Pension", "owner": who, "kind": "pension", "code": code, "box1": amount, "box2a": amount, "delaware_kind": kind, **more}


def ira(who, amount, code="7"):
    return {"payer": "Example Brokerage", "owner": who, "kind": "ira", "code": code, "box1": amount, "nondeductible_contributions": False, "converted_to_roth": False, **({"early_exception": False} if code == "1" else {})}


def business(owner, receipts, supplies=0):
    return {"owner": owner, "what": "Tutoring", "code": "611000", "started_this_year": False, "cash_method": True, "materially_participates": True, "all_at_risk": True, "employees_or_equipment": False,
            "paid_contractors_600": False, "gross_receipts": receipts, "expenses": {"supplies": supplies}}


class Tax(unittest.TestCase):
    @unittest.skipUnless(shutil.which("pdftotext") and (FOLDER / "TY25_taxtable.pdf").exists(), "needs the tax table")
    def test_every_row_of_the_table(self):
        text = subprocess.run(["pdftotext", "-raw", str(FOLDER / "TY25_taxtable.pdf"), "-"], capture_output=True, text=True, check=True).stdout
        rows = {int(a.replace(",", "")): (int(b.replace(",", "")), int(t.replace(",", ""))) for a, b, t in re.findall(r"^\f?([\d,]+) ([\d,]+) ([\d,]+)\f?$", text, re.M)}
        self.assertEqual(sorted(rows), [0, 1000, *range(2000, 60000, 50)])
        for low, (high, tax) in rows.items():
            for income in (low, high - 1):
                self.assertEqual(delaware.tax(income, DATA), tax, income)
        self.assertEqual((delaware.tax(0, DATA), delaware.tax(999, DATA), delaware.tax(-5, DATA)), (0, 0, 0))

    def test_schedule(self):
        self.assertEqual(delaware.tax(67751, DATA), 3455)           # the example under the table: $3,455.06
        self.assertEqual(delaware.tax(60000, DATA), 2944)           # 2,943.50
        self.assertEqual(delaware.tax(59999, DATA), 2942)


class HowTheyFile(unittest.TestCase):
    def test_example(self):
        """James: 27,500 + half of 102.43 of interest = 27,551, less 20 of Treasury interest and 3,250 = 24,281. Tax 963.
        Maria: 38,051 - 20 - 1,000 (college savings) - 3,250 = 33,781. Tax 1,488. Four credits of 110. Together 2,451 - 440 = 2,011.
        On a joint return all 1,200 of the college savings counts: 65,602 - 40 - 1,200 - 6,500 = 57,862. Tax 2,826, less 440 = 2,386."""
        st = de(example())
        A, B = st["L"]["A"], st["L"]["B"]
        self.assertEqual(st["status"], "4")
        self.assertEqual([A[k] for k in ("1", "5", "8b", "12", "20", "23", "24")], [27551, 20, 0, 27531, 3250, 24281, 963])
        self.assertEqual([B[k] for k in ("1", "5", "8b", "12", "20", "23", "24")], [38051, 20, 1000, 37031, 3250, 33781, 1488])
        self.assertEqual(A["27a"] + B["27a"], 440)
        self.assertEqual(A["33"] + B["33"], 2011)
        self.assertEqual((st["refund"], st["owed"]), (851 + 1450 - 2011, 0))
        self.assertIn("$375", notes(example()))

    def test_one_income(self):
        """50,000 - 6,500 = 43,500, tax 2,029 or so on a joint return. Apart, half the deduction is lost."""
        st = de(pair(50000))
        self.assertEqual(st["status"], "2")
        self.assertEqual(st["L"]["B"]["24"], 2029)          # row 43,500 to 43,550: 1,001 + 18,525 x 5.55% = 2,029.14
        self.assertEqual(st["L"]["B"]["27a"], 220)
        self.assertNotIn("A", st["L"])

    def test_statuses(self):
        for status, box in (("single", "1"), ("hoh", "5"), ("qss", "1")):
            r = parent(40000, child())
            r["filing_status"] = status
            if status == "qss":
                r["spouse_death_year"] = 2024
            st = de(r)
            self.assertEqual((st["status"], st["L"]["B"]["20"], st["L"]["B"]["24"], st["L"]["B"]["27a"]), (box, 3250, 1655, 220))       # 36,750: 1,001 + 11,775 x 5.55% = 1,654.51

    def test_owner_is_needed(self):
        r = pair(40000, 30000)
        r["interest"] = [{"payer": "Example Bank", "amount": 100}]
        with self.assertRaisesRegex(engine.InputError, "owner"):
            engine.compute(r)

    def test_a_loss_stays_with_its_owner(self):
        """Apart, one spouse's loss wouldn't lower the other's income. 60,000 - 20,000 = 40,000 together, less 6,500 is 33,500: tax 1,473. Apart: 56,750 is 2,764."""
        r = pair(60000)
        r["businesses"] = [business("spouse", 1000, 21000)]
        st = de(r)
        self.assertEqual((st["status"], st["L"]["B"]["24"]), ("2", 1474))       # row 33,500: 1,001 + 8,525 x 5.55% = 1,474.14

    def test_dependents_go_where_they_help(self):
        """The spouse earns 6,000: 2,750 taxable, tax 17. The taxpayer uses the credits for the children."""
        st = de(pair(60000, 9000, child(), child("Leo")))
        self.assertEqual(st["status"], "4")
        self.assertEqual((st["L"]["A"]["27a"], st["L"]["B"]["27a"]), (110, 330))
        self.assertEqual(st["L"]["A"]["24"], 96)            # 5,750: 66 + 775 x 3.9% = 96.2


class Income(unittest.TestCase):
    def test_federal_deductions_after_income_dont_count(self):
        """Tips and overtime come off after adjusted gross income, which is where Delaware starts."""
        r = single(50000)
        r["extra_deductions"] = {"qualified_overtime": 5000}
        self.assertEqual(de(r)["L"]["B"]["23"], 46750)

    def test_social_security_and_railroad(self):
        r = single(born="1950-01-05", three_years_in_delaware={"taxpayer": True})
        r.update(retirement_income=[pension("taxpayer", 30000), pension("taxpayer", 9000, "railroad")], ssa_1099=[{"owner": "taxpayer", "box5": 20000, "includes_earlier_years": False}])
        x = everything(r)
        L, F = x["states"]["DE"]["L"]["B"], x["federal"]["f1040"]
        self.assertEqual(L["8a"], F["6b"] + 9000)
        self.assertEqual((L["6"], L["12"]), (12500, 17500))

    def test_bonds(self):
        r = single(40000)
        r["tax_exempt_interest"] = [{"payer": "A", "amount": 100.4, "private_activity": 0, "delaware_exempt": 0}, {"payer": "B", "amount": 100.4, "private_activity": 0, "delaware_exempt": 50}]
        self.assertEqual(de(r)["L"]["B"]["2"], 151)         # 100.40 + 50.40 = 150.80
        del r["tax_exempt_interest"][0]["delaware_exempt"]
        with self.assertRaisesRegex(engine.InputError, "delaware_exempt"):
            engine.compute(r)

    def test_state_refund(self):
        r = single(60000, state_refund_from="delaware")
        r["state_refund"] = {"amount": 300, "itemized_last_year": True, "deducted_income_tax_last_year": True, "unusual": False, "line_5a": 4100, "line_5d": 7300, "line_5e": 7300, "line_17": 36000, "filing_status_last_year": "single", "age_or_blind_boxes_last_year": 0}
        L = de(r)["L"]["B"]
        self.assertEqual((L["1"], L["7"]), (60300, 300))
        r["delaware"]["state_refund_from"] = "another state"
        self.assertEqual(de(r)["L"]["B"]["7"], 0)
        r["delaware"]["state_refund_from"] = "both"
        self.assertIn("two states", stop(r))
        del r["delaware"]["state_refund_from"]
        with self.assertRaisesRegex(engine.InputError, "state_refund_from"):
            engine.compute(r)

    def test_college_and_able(self):
        L = de(single(60000, college_savings={"taxpayer": 1500}, able_savings={"taxpayer": 6000}))["L"]["B"]
        self.assertEqual(L["8b"], 6000)
        self.assertEqual(de(single(100000, college_savings={"taxpayer": 1500}))["L"]["B"]["8b"], 0)
        self.assertEqual(de(single(99999, college_savings={"taxpayer": 1500}))["L"]["B"]["8b"], 1000)
        # one spouse's $2,000 counts in full on a joint return
        st = de(pair(60000, college_savings={"taxpayer": 2000}))
        self.assertEqual((st["status"], st["L"]["B"]["8b"]), ("2", 2000))
        # each spouse is under $100,000, so filing apart keeps it
        st = de(pair(99000, 99000, college_savings={"taxpayer": 2000, "spouse": 500}))
        self.assertEqual((st["status"], st["L"]["B"]["8b"], st["L"]["A"]["8b"]), ("4", 1000, 500))

    def test_older_or_disabled(self):
        """Line 11: 60 or older, earned under $2,500, and line 10 no more than $10,000."""
        def one(income, born="1964-05-05", **de_):
            r = single(2000, born=born, three_years_in_delaware={"taxpayer": True}, **de_)
            r["unemployment"] = [{"owner": "taxpayer", "amount": income - 2000}]
            return de(r)["L"]["B"]
        self.assertEqual(one(10000)["11"], 2000)
        self.assertEqual(one(10001)["11"], 0)
        self.assertEqual(one(9000, "1980-01-01", disabled={"taxpayer": True})["11"], 2000)
        self.assertEqual(one(9000, "1980-01-01", disabled={})["11"], 0)
        with self.assertRaisesRegex(engine.InputError, "disabled"):
            one(9000, "1980-01-01")
        r = single(2500, born="1964-05-05")
        self.assertEqual(de(r)["L"]["B"]["11"], 0)


class Pensions(unittest.TestCase):
    def test_booklets_example(self):
        """Page 6: a $10,000 pension, and joint accounts with 5,000 of interest, 1,000 of dividends and 3,000 of gains. The exclusions are 12,500 and 4,500."""
        r = pair(born=("1955-01-05", "1957-01-05"), three_years_in_delaware={"taxpayer": True, "spouse": True}, us_government_dividends=0)
        r.update(retirement_income=[pension("taxpayer", 10000)], interest=[{"payer": "Example Bank", "owner": "joint", "amount": 5000}], dividends=[{"payer": "Example Fund", "owner": "joint", "ordinary": 1000, "qualified": 0, "capital_gain_distributions": 3000}])
        st = de(r)
        self.assertEqual(st["exclusion"], {"taxpayer": 12500, "spouse": 4500})
        self.assertEqual(st["status"], "2")
        self.assertEqual(st["L"]["B"]["6"], 17000)

    def test_under_60(self):
        for kind, amount, out in (("pension", 9000, 2000), ("pension", 1500, 1500), ("military", 20000, 12500), ("military", 9000, 9000), ("plan", 9000, 0), ("other", 9000, 0)):
            r = single(30000, born="1970-01-05")
            r["retirement_income"] = [pension("taxpayer", amount, kind)]
            self.assertEqual(de(r)["L"]["B"]["6"], out, kind)
        r["retirement_income"] = [pension("taxpayer", 9000), pension("taxpayer", 1200, "military")]
        self.assertEqual(de(r)["L"]["B"]["6"], 2000)            # the greater of the two, not both
        for early in (ira("taxpayer", 9000, "1"), pension("taxpayer", 9000, code="1", early_exception=False)):
            r["retirement_income"] = [early]
            self.assertEqual(de(r)["L"]["B"]["6"], 0)

    def test_60_or_older(self):
        """Turned 60 on December 31, 2025, so it counts. Born a day later, it doesn't."""
        r = single(30000, born="1965-12-31", three_years_in_delaware={"taxpayer": True})
        r["retirement_income"] = [ira("taxpayer", 5000), pension("taxpayer", 3000, "plan"), pension("taxpayer", 1000, "other")]
        self.assertEqual(de(r)["L"]["B"]["6"], 8000)
        r["taxpayer"]["birth_date"] = "1966-01-02"
        self.assertEqual(de(r)["L"]["B"]["6"], 0)

    def test_treasury_interest_isnt_taken_off_twice(self):
        r = single(30000, born="1955-01-05", three_years_in_delaware={"taxpayer": True})
        r["interest"] = [{"payer": "Example Bank", "amount": 3000, "us_treasury": 1000}]
        L = de(r)["L"]["B"]
        self.assertEqual((L["5"], L["6"]), (1000, 2000))
        self.assertIn("Treasury", notes(r))

    def test_losses(self):
        """A stock loss doesn't take away from the interest."""
        r = single(30000, born="1955-01-05", three_years_in_delaware={"taxpayer": True})
        r.update(interest=[{"payer": "Example Bank", "amount": 3000}], capital_loss_carryover={"short": 0, "long": 9000})
        self.assertEqual(de(r)["L"]["B"]["6"], 3000)

    def test_three_years(self):
        r = single(30000, born="1955-01-05")
        r["interest"] = [{"payer": "Example Bank", "amount": 3000}]
        with self.assertRaisesRegex(engine.InputError, "three_years_in_delaware"):
            engine.compute(r)
        r["delaware"]["three_years_in_delaware"] = {"taxpayer": False}
        self.assertIn("three years", stop(r))

    def test_college_costs(self):
        """IRA money spent on college comes off line 8a, and can't be used again on line 6."""
        r = single(30000, born="1964-01-05", three_years_in_delaware={"taxpayer": True}, retirement_money_for_college={"taxpayer": 6000})
        r["retirement_income"] = [ira("taxpayer", 10000)]
        L = de(r)["L"]["B"]
        self.assertEqual((L["8a"], L["6"]), (6000, 4000))
        r["delaware"]["retirement_money_for_college"] = {"taxpayer": 10001}
        with self.assertRaisesRegex(engine.InputError, "retirement_money_for_college"):
            engine.compute(r)

    def test_kind_is_needed(self):
        r = single(30000)
        r["retirement_income"] = [pension("taxpayer", 9000, None)]
        with self.assertRaisesRegex(engine.InputError, "delaware_kind"):
            engine.compute(r)


HOUSE = {"mortgage_interest": 9000, "mortgage_within_limits": True, "real_estate_tax": 3000, "charity_cash": 1000}


class Itemized(unittest.TestCase):
    def test_delaware_alone(self):
        """13,000 is under the federal standard deduction. Delaware lets them itemize anyway. 60,000 x 1.25% of Wilmington tax counts, and Delaware's own tax doesn't."""
        r = single(60000, charity_miles=100, union_dues={"taxpayer": 700})
        r["w2s"] = [w2("taxpayer", "Example Books", 60000, 1900, local=750)]
        r["itemized_deductions"] = HOUSE
        x = everything(r)
        st = x["states"]["DE"]
        self.assertFalse(x["federal"]["itemized"])
        self.assertEqual([st["A"][k] for k in ("5a", "5e", "5f", "10", "14", "17a")], [750, 3750, 3750, 9000, 1000, 13750])
        self.assertEqual([st["L"]["B"][k] for k in ("13", "15", "16", "19", "20")], [13750, 26, 500, 14276, 14276])
        self.assertEqual(st["L"]["B"]["21"], 0)

    def test_medical(self):
        r = single(40000, charity_miles=0, union_dues={})
        r["itemized_deductions"] = {"medical_expenses": 9000}
        A = de(r)["A"]
        self.assertEqual([A[k] for k in ("1", "2", "3", "4")], [9000, 40000, 3000, 6000])

    def test_salt_cap(self):
        """Example 1 on page 12: 40,000 of property tax and 30,000 of other income taxes is limited to 40,000."""
        r = single(300000, charity_miles=0, union_dues={}, other_income_tax_not_delaware=30000)
        r["itemized_deductions"] = {"real_estate_tax": 40000, "other_state_income_tax": 30000}
        A = de(r)["A"]
        self.assertEqual((A["5e"], A["5f"]), (70000, 40000))

    def test_which_income_tax(self):
        r = single(60000, charity_miles=0, union_dues={})
        r["itemized_deductions"] = {**HOUSE, "other_state_income_tax": 500}
        with self.assertRaisesRegex(engine.InputError, "other_income_tax_not_delaware"):
            engine.compute(r)
        r["delaware"]["other_income_tax_not_delaware"] = 501
        with self.assertRaisesRegex(engine.InputError, "other_income_tax_not_delaware"):
            engine.compute(r)

    def test_apart(self):
        """70,000 and 30,000, so 30% of 14,000 is the spouse's: 4,200 and 9,800. Tax 1,045 (25,800) and 2,955 (60,200 x schedule)."""
        r = pair(70000, 30000, charity_miles=0, union_dues={}, itemized_split="by_income")
        r["itemized_deductions"] = {**HOUSE, "mortgage_interest": 12000, "real_estate_tax": 0, "charity_cash": 2000}
        st = de(r)
        self.assertEqual((st["status"], st["L"]["A"]["20"], st["L"]["B"]["20"]), ("4", 4200, 9800))
        self.assertEqual((st["L"]["A"]["24"], st["L"]["B"]["24"]), (1047, 2957))     # 1,001 + 825 x 5.55% = 1,046.79, and 2,943.50 + 200 x 6.6% = 2,956.70
        for half in (50, "50%"):
            r["delaware"]["itemized_split"] = half
            self.assertEqual(de(r)["L"]["A"]["20"], 7000)

    def test_salt_cap_apart(self):
        """30,000 of property tax. 80% is 24,000, but nobody can deduct more than 20,000 apart. The property tax can go to either of them, so 4,000 moves over."""
        r = pair(160000, 40000, charity_miles=0, union_dues={}, itemized_split="by_income")
        r["itemized_deductions"] = {"real_estate_tax": 30000}
        st = de(r)
        self.assertEqual((st["L"]["A"]["20"] + st["L"]["B"]["20"], st["A"]["5f"]), (30000, 30000))
        self.assertTrue(19950 <= st["L"]["B"]["20"] <= 20000)       # the tax table goes up in steps, so a few dollars less can cost the same or less

    def test_real_estate_tax_goes_where_it_saves_most(self):
        """Page 12: they can divide real estate tax as they like. 90,000 and 18,000, with 8,000 of it and 10,000 of mortgage interest split in half.
        All 8,000 for the one with more income: 90,000 - 5,000 - 8,000 = 77,000 (4,066), and 18,000 - 5,000 = 13,000 (406). Half each would cost 81 more."""
        r = pair(90000, 18000, charity_miles=0, union_dues={}, itemized_split="50%")
        r["dependents"] = []
        r["itemized_deductions"] = {"real_estate_tax": 8000, "mortgage_interest": 10000, "mortgage_within_limits": True}
        st = de(r)
        self.assertEqual(st["L"]["A"]["20"] + st["L"]["B"]["20"], 18000)
        self.assertLessEqual(st["L"]["A"]["20"], 5050)
        self.assertLessEqual(st["L"]["A"]["24"] + st["L"]["B"]["24"], 4066 + 406)
        self.assertIn("real estate tax", " ".join(engine.compute(copy.deepcopy(r))["notes"]))

    def test_both_the_same_way(self):
        st = de(example())
        self.assertEqual(st["L"]["A"]["how"], st["L"]["B"]["how"])

    def test_65_or_blind(self):
        r = single(40000, born="1960-12-31", three_years_in_delaware={"taxpayer": True})
        r["taxpayer"]["blind"] = True
        L = de(r)["L"]["B"]
        self.assertEqual((L["20"], L["21"], L["27b"]), (3250, 5000, 110))
        r["taxpayer"]["birth_date"] = "1961-01-01"
        self.assertEqual(de(r)["L"]["B"]["21"], 2500)
        self.assertIn("January 1", notes(r))


class Credits(unittest.TestCase):
    def test_claimed_by_someone(self):
        """The booklet takes the credit away from someone who was listed on another return, not from everyone who could have been."""
        r = single(20000)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        with self.assertRaisesRegex(engine.InputError, "listed_as_dependent"):
            engine.compute(r)
        r["delaware"]["listed_as_dependent"] = {"taxpayer": True}
        L = de(r)["L"]["B"]
        self.assertEqual((L["27a"], L["20"]), (0, 3250))        # Delaware's standard deduction doesn't shrink
        r["delaware"]["listed_as_dependent"] = {}
        self.assertEqual(de(r)["L"]["B"]["27a"], 110)

    def test_claimed_on_a_joint_return(self):
        r = pair(20000, 12000, listed_as_dependent={"spouse": True})
        r["spouse"]["can_be_claimed_as_dependent"] = True
        st = de(r)
        self.assertEqual((st["status"], st["L"]["A"]["27a"], st["L"]["B"]["27a"]), ("4", 0, 110))

    def test_firefighter(self):
        st = de(pair(40000, 30000, volunteer_firefighter={"taxpayer": "12", "spouse": "12"}))
        self.assertEqual((st["L"]["A"]["29"], st["L"]["B"]["29"]), (1000, 1000))
        L = de(single(20000, volunteer_firefighter={"taxpayer": "7"}))["L"]["B"]
        self.assertEqual((L["24"], L["32"], L["33"]), (586, 586, 0))        # 16,750: 261 + 6,775 x 4.8% = 586.2. It can't pay back more than the tax

    def care(self, r, paid=4000):
        r["care"] = {"providers": [{"name": "Example Day Care", "address": "1 Example Road, Dover, DE 19901", "household_employee": False, "relative_who_cannot_count": False, "paid": paid}],
                     "people": [{"who": "dependent 1", "expenses": paid, "cannot_care_for_self": False}]}
        return r

    def test_child_care(self):
        r = self.care(parent(60000, child()))
        x = everything(r)
        self.assertEqual(x["federal"]["s3"]["2"], 600)          # 20% of 3,000
        self.assertEqual(x["states"]["DE"]["L"]["B"]["31"], 300)

    def test_child_care_goes_to_the_lower_income(self):
        st = de(self.care(pair(60000, 40000, child())))
        self.assertEqual((st["L"]["A"]["31"], st["L"]["B"]["31"]), (300, 0))

    def test_earned_income_credit(self):
        """20% when there's tax to take it from, and 4.5% in cash when there isn't."""
        r = parent(30000, child(), child("Leo", "2017-01-01"))
        x = everything(r)
        eic, L = x["federal"]["f1040"]["27a"], x["states"]["DE"]["L"]["B"]
        self.assertEqual(L["24"], 1100)                         # 26,750: 1,001 + 1,775 x 5.55% = 1,099.51
        self.assertEqual(L["33"], L["24"] - 330)
        self.assertEqual((L["34"], x["states"]["DE"]["E"]["17"]), (min(L["33"], engine.dollars(eic * engine.D("0.2"))),) * 2)
        r = parent(11000, child(), child("Leo", "2017-01-01"))
        x = everything(r)
        eic, st = x["federal"]["f1040"]["27a"], x["states"]["DE"]
        self.assertEqual(st["L"]["B"]["33"], 0)                 # 7,750: 66 + 2,775 x 3.9% = 174, less 330
        self.assertEqual((st["L"]["B"]["34"], st["refund"]), (engine.dollars(eic * engine.D("0.045")),) * 2)
        self.assertTrue(st["E"]["refundable"])

    def test_earned_income_credit_apart(self):
        """It goes to the spouse with more tax."""
        st = de(pair(26000, 18000, child(), child("Leo", "2017-01-01")))
        self.assertEqual(st["status"], "4")
        self.assertGreater(st["L"]["B"]["34"], 0)
        self.assertEqual(st["L"]["A"]["34"], 0)


class Stops(unittest.TestCase):
    def test_questions(self):
        for key in ("other_adjustments", "other_credits"):
            self.assertTrue(stop(single(30000, **{key: True})))

    def test_neighbors(self):
        """Delaware has no agreement with its neighbors."""
        for state in ("PA", "NJ", "MD"):
            r = single(30000)
            r["w2s"] = [w2("taxpayer", "Example Books", 30000, state=state)]
            self.assertIn(state, stop(r))


@unittest.skipIf(setup_state.ready(2025, "DE"), "forms not downloaded")
class Paper(unittest.TestCase):
    def pages(self, r, private=None):
        x = everything(r)
        private = prepare.clean_private({"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654", "routing": "021000021", "account": "000123456789", "account_type": "checking"} if private is None else private, x["federal"]["deps"])
        s = STATES["DE"]
        return [(n, None if p is None else " ".join(q.extract_text() for q in p)) for n, p in s.forms(r, x["federal"], x["states"]["DE"], private, FOLDER)], s.filing(r, x["federal"], x["states"]["DE"], private)

    def test_example(self):
        r = example()
        forms, how = self.pages(r)
        self.assertEqual([n for n, _ in forms], ["Form PIT-RES", "Form PIT-RSS", "a copy of your federal return"])
        self.assertIn("27551", forms[0][1])                     # no commas, like the form's own boxes
        self.assertNotIn("27,551", forms[0][1])
        self.assertIn("MARIA", forms[0][1])
        self.assertIn("EXAMPLE HOSPITAL", forms[1][1])
        self.assertIn("8710", " ".join(how["address"]))
        self.assertIn("who paid the US government interest", " ".join(how["attach"]))
        self.assertNotIn("outside the United States", " ".join(how["write"]))
        self.assertIn("outside the United States", " ".join(self.pages(r, {})[1]["write"]))

    def test_the_forms_own_mark_is_kept(self):
        """A small black box the form prints on page 1 when a computer filled it in."""
        x = everything(example())
        page = STATES["DE"].forms(example(), x["federal"], x["states"]["DE"], {}, FOLDER)[0][1][0]
        self.assertRegex(page.get_contents().get_data().decode("latin1"), r"511\.2 696 7\.2 12 re")

    def test_addresses(self):
        self.assertIn("508", " ".join(self.pages(single(60000))[1]["address"]))
        self.assertIn("8711", " ".join(self.pages(single(4000, born="2003-05-05"))[1]["address"]))


if __name__ == "__main__":
    unittest.main()
