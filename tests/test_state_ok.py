"""Oklahoma. The expected numbers were worked out by hand from the 2025 Form 511 packet, Forms 511-EIC, 511-CR, 538-S, 538-H, 561 and 591-D, and Title 68 of the Oklahoma Statutes."""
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
import setup_state  # noqa: E402
from states import FEDERAL_COPY, SCHEDULE_A_COPY, STATES, ok  # noqa: E402

EXAMPLE = json.loads((ROOT / "examples/states/ok.json").read_text())
DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/oklahoma.json").read_text())
KID = EXAMPLE["dependents"][0]
HOME = {"nontaxable_pay": 0, "alimony": 0, "eic_received": 0, "nontaxable_income": 0, "others_income": 0, "dependents_income": []}
PRIVATE = {"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654", "dependent_ssns": ["000-11-2222", "000-11-3333"], "routing": "021000021", "account": "000123456789", "account_type": "checking"}


def job(wages, held=0, owner="taxpayer"):
    return {"owner": owner, "employer": "Sample Company", "box1": wages, "box2": 0, "box3": min(wages, 176100), "box4": round(min(wages, 176100) * .062, 2), "box5": wages, "box6": round(wages * .0145, 2), "state": [{"state": "OK", "wages": wages, "tax": held}]}


def one(wages=60000, held=2500, status="single", oklahoma=None, **changes):
    """One person with a job and nothing else. oklahoma changes answers in that section."""
    r = copy.deepcopy(EXAMPLE)
    if status != "mfj":
        del r["spouse"]
    r.update(filing_status=status, dependents=[], interest=[], retirement_income=[], itemized_deductions={}, w2s=[job(wages, held)] if wages else [])
    if status == "hoh":
        r.update(dependents=[copy.deepcopy(KID)], qualifying_person="Ana Sample", paid_over_half_cost_of_home=True, unmarried_or_lived_apart=True)
    if status == "qss":
        r.update(dependents=[copy.deepcopy(KID)], spouse_death_year=2024, paid_over_half_cost_of_home=True)
    r["oklahoma"].update({"college_savings": 0, "use_tax": 0, "sales_tax_relief": False, "property_tax_relief": False, "last_year_income": False, **copy.deepcopy(oklahoma or {})})
    r.update(copy.deepcopy(changes))
    return r


def pension(amount, kind="other", owner="taxpayer", **more):
    return dict({"payer": "Example Plan", "owner": owner, "kind": "pension", "code": "7", "box1": amount, "box2a": amount, "rolled_over": 0, "oklahoma_kind": kind}, **more)


def benefits(amount, **more):
    return dict({"owner": "taxpayer", "box5": amount, "includes_earlier_years": False, "oklahoma_railroad": False}, **more)


def old(r, *who):
    for p in who or ("taxpayer",):
        r[p]["birth_date"] = "1955-05-05"
    return r


def run(r):
    x = engine.compute(copy.deepcopy(r))
    return x, x["states"].get("OK")


def state(r):
    x, st = run(r)
    assert st, x["state_stops"]
    return st


def lines(r, form="Form 511"):
    return state(r)["V"][form]


def some(r, *names, form="Form 511"):
    L = lines(r, form)
    return [L.get(n, 0) for n in names]


def notes(r):
    x, st = run(r)
    assert st, x["state_stops"]
    return " ".join(x["notes"])


def stop(r):
    return run(r)[0]["state_stops"].get("OK", "")


class Tax(unittest.TestCase):
    def test_against_the_printed_table(self):
        """Packet pages 27 to 38. Columns: single, everyone else. The page 27 example is 325 for $14,793 joint."""
        for low, single, other in ((0, 0, 0), (200, 1, 1), (1000, 3, 3), (2450, 14, 9), (4500, 57, 24), (7200, 155, 66), (14400, 497, 308), (14750, 513, 325), (18650, 699, 510), (42150, 1815, 1626), (52650, 2314, 2125), (99950, 4560, 4372)):
            for x in (low, low + 49):
                self.assertEqual([ok.income_tax(x, s, DATA) for s in ("single", "mfj", "hoh", "qss")], [single, other, other, other], x)

    def test_from_100000(self):
        """Page 38. 100,000 is 4,562 or 4,373. 150,000 adds 50,000 x 0.0475 = 2,375. 100,010 adds 0.475."""
        self.assertEqual([ok.income_tax(100000, s, DATA) for s in ("single", "mfj")], [4562, 4373])
        self.assertEqual([ok.income_tax(150000, s, DATA) for s in ("single", "mfj")], [6937, 6748])
        self.assertEqual(ok.income_tax(100010, "single", DATA), 4562)

    def test_2020_credit_table(self):
        """Form 511-EIC, pages 3 to 10, with the rows its footnotes explain."""
        for amount, status, want in ((1, "single", (2, 9, 10, 11)), (8000, "single", (538, 2729, 3210, 3611)), (12000, "hoh", (290, 3584, 4810, 5411)), (20000, "qss", (0, 3473, 5774, 6514)), (30000, "single", (0, 1875, 3668, 4408)),
                                     (30000, "mfj", (0, 2816, 4908, 5648)), (25200, "mfj", (0, 3584, 5920, 6660)), (16000, "mfj", (435, 3584, 5920, 6660)), (15800, "single", (1, 3584, 5920, 6660)), (15820, "single", (0, 3584, 5920, 6660)),
                                     (47400, "single", (0, 0, 4, 743)), (47600, "mfj", (0, 4, 1202, 1942)), (56800, "mfj", (0, 0, 0, 5)), (56844, "mfj", (0, 0, 0, 0))):
            with self.subTest(f"{amount} {status}"):
                self.assertEqual(tuple(ok.credit_2020(amount, n, status, DATA["earned_income_credit"]) for n in range(4)), want)


class Returns(unittest.TestCase):
    def test_example(self):
        """38,000 + 22,000 + 102 + 12,000 = 72,102. Off: 40 Treasury + 12,000 Army = 12,040, so 60,062. Less 1,200 for the 529 plan, 58,862.
        12,700 + 4 x 1,000 = 16,700, so 42,162. Table 1,626.
        Child tax credit: 2,200 for Ana x 5% = 110. 60,062 / 72,102 = 83.30%. 91.63 is 92. Tax 1,534, and 25 use tax, 1,559. Withheld 1,970. Refund 411."""
        st = state(EXAMPLE)
        want = {"1": 72102, "2": 12040, "3": 60062, "5": 60062, "7": 60062, "8": 1200, "9": 58862, "10": 12700, "11": 4000, "12": 16700, "13": 42162, "14a": 1626, "14": 1626, "15": 92, "18": 1534, "19": 25, "20": 1559, "21": 1970, "31": 1970, "33": 1970, "34": 411, "38": 411}
        L = st["V"]["Form 511"]
        self.assertEqual({k: v for k, v in L.items() if v and k[0].isdigit()}, want)
        self.assertEqual({k: v for k, v in st["V"]["Schedule 511-A"].items() if v}, {"1": 40, "4": 12000, "18": 12040})
        self.assertEqual({k: v for k, v in st["V"]["Schedule 511-F"].items() if v}, {"3": 2200, "4": 110, "5": 110, "6": "83.30", "7": 92})
        self.assertEqual((st["refund"], st["owed"]), (411, 0))

    def test_owes(self):
        """60,000 - 6,350 - 1,000 = 52,650, table 2,314. Withheld 2,000."""
        st = state(one(held=2000))
        L = {k: v for k, v in st["V"]["Form 511"].items() if v and k[0].isdigit()}
        self.assertEqual(L, {"1": 60000, "3": 60000, "5": 60000, "7": 60000, "9": 60000, "10": 6350, "11": 1000, "12": 7350, "13": 52650, "14a": 2314, "14": 2314, "18": 2314, "20": 2314, "21": 2000, "31": 2000, "33": 2000, "39": 314, "42": 314})
        self.assertEqual((st["refund"], st["owed"]), (0, 314))
        self.assertEqual(set(st["sheets"]), {"Form 511"})

    def test_head_of_household(self):
        """30,000 - 9,350 - 2,000 = 18,650, table 510. Child: 5% of 2,200 = 110. Tax 400.
        2020 credit for one child at 30,000: 1,875 x 5% = 93.75. Withheld 800 + 94 - 400 = 494."""
        self.assertEqual(some(one(30000, 800, "hoh"), "10", "11", "13", "14", "15", "18", "28", "38"), [9350, 2000, 18650, 510, 110, 400, 94, 494])

    def test_surviving_spouse(self):
        """60,000 - 12,700 - 2,000 = 45,300. 307 + (45,325 - 14,400) x 4.75% = 307 + 1,468.94 = 1,775.94."""
        self.assertEqual(some(one(status="qss"), "10", "11", "13", "14"), [12700, 2000, 45300, 1776])

    def test_payments(self):
        r = one(held=2000, oklahoma={"credit_from_last_year": 30, "extension_payment": 50})
        r["estimated_payments"]["oklahoma"] = 100
        r["interest"] = [{"payer": "Example Bank", "owner": "taxpayer", "amount": 0.4, "oklahoma_withheld": 4}]
        self.assertEqual(some(r, "21", "22", "23", "31"), [2004, 130, 50, 2184])

    def test_state_refund(self):
        """Packet page 19: the refund the federal return taxed comes off."""
        r = one(state_refund={"amount": 300, "itemized_last_year": True, "deducted_income_tax_last_year": True, "unusual": False, "line_5a": 3000, "line_5d": 5000, "line_5e": 5000, "line_17": 32000, "filing_status_last_year": "single", "age_or_blind_boxes_last_year": 0})
        self.assertEqual(some(r, "13", "18", form="Schedule 511-A"), [300, 300])

    def test_use_tax(self):
        """Page 14: at least 58,000 is over the table, x 0.00056. 54,670 x 0.00056 = 30.6. 54,669 is 30. 2,090 starts the second row."""
        for wages, want in ((60000, 34), (54670, 31), (54669, 30), (2090, 2), (2089, 1)):
            self.assertEqual(some(one(wages, 0, oklahoma={"use_tax": "table"}), "19"), [want], wages)


class Exemptions(unittest.TestCase):
    def count(self, r):
        return lines(r)["exemptions"]

    def test_dependent_of_someone_else(self):
        """Page 8: that person's regular exemption is 0, but the standard deduction stays. On a joint return it's one person at a time."""
        r = one(20000)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(some(r, "10", "11"), [6350, 0])
        r = one(status="mfj")
        r["spouse"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(some(r, "10", "11"), [12700, 1000])
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(some(r, "11"), [0])

    def test_blind(self):
        r = one(status="mfj")
        r["taxpayer"]["blind"] = r["spouse"]["blind"] = True
        self.assertEqual(some(r, "11"), [4000])

    def test_older(self):
        """Page 9: 15,000 single, 25,000 joint, 19,000 head of household, and no line for a surviving spouse."""
        for status, limit in (("single", 15000), ("mfj", 25000), ("hoh", 19000)):
            regular = 1 if status == "single" else 2
            for wages, extra in ((limit, 1), (limit + 1, 0)):
                with self.subTest(f"{status} {wages}"):
                    self.assertEqual(self.count(old(one(wages, 0, status))), regular + extra)
        self.assertEqual(self.count(old(one(20000, 0, "mfj"), "taxpayer", "spouse")), 4)
        r = old(one(12000, 0, "qss"))
        self.assertEqual(self.count(r), 2)
        self.assertIn("surviving spouse", notes(r))

    def test_birthday(self):
        r = one(12000, 0)
        for born, n in (("1961-01-01", 2), ("1961-01-02", 1)):
            r["taxpayer"]["birth_date"] = born
            self.assertEqual(self.count(r), n)

    def test_absent_spouse(self):
        """Page 8: a married head of household can count a spouse with no income who isn't filing."""
        r = one(30000, 0, "hoh", married_but_lived_apart=True)
        with self.assertRaisesRegex(engine.InputError, "absent_spouse"):
            run(r)
        r["oklahoma"]["absent_spouse"] = False
        self.assertEqual(self.count(r), 2)
        r["oklahoma"]["absent_spouse"] = {"name": "Pat Sample"}
        self.assertEqual(self.count(r), 3)


class Income(unittest.TestCase):
    def test_social_security(self):
        """Every taxed dollar of it comes off, whatever the income."""
        r = old(one(60000, ssa_1099=[benefits(20000)]))
        F = run(r)[0]["federal"]["f1040"]
        self.assertEqual(F["6b"], 17000)
        self.assertEqual(some(r, "2", "18", form="Schedule 511-A"), [17000, 17000])

    def test_railroad(self):
        """Half of the benefits are from the Railroad Retirement Board: 8,500 on line 7."""
        r = old(one(60000, ssa_1099=[benefits(10000), benefits(10000, oklahoma_railroad=True)]))
        self.assertEqual(some(r, "2", "7", form="Schedule 511-A"), [8500, 8500])

    def test_retirement(self):
        """Each person has 10,000 for lines 5 and 6 together. Military, civil service in place of Social Security and railroad pensions have no limit."""
        A = "Schedule 511-A"
        r = old(one(30000, status="mfj"), "spouse")
        for rows, want in (([pension(15000)], [0, 0, 0, 10000, 0]), ([pension(7000, "public"), pension(9000)], [0, 0, 7000, 3000, 0]), ([pension(12000, "public"), pension(9000)], [0, 0, 10000, 0, 0]),
                           ([pension(12000, "public"), pension(9000, owner="spouse")], [0, 0, 10000, 9000, 0]), ([pension(30000, "military"), pension(9000)], [0, 30000, 0, 9000, 0]), ([pension(20000, "railroad")], [0, 0, 0, 0, 20000]),
                           ([pension(40000, "civil_service", oklahoma_part=25000)], [25000, 0, 10000, 0, 0]), ([pension(8000, "none")], [0, 0, 0, 0, 0])):
            r["retirement_income"] = rows
            with self.subTest(rows):
                self.assertEqual(some(r, "3", "4", "5", "6", "7", form=A), want)

    def test_early_public_money(self):
        """Page 17: code 1 doesn't count as government retirement, but it can go on line 6."""
        self.assertEqual(some(one(retirement_income=[pension(6000, "public", code="1", early_exception=False)]), "5", "6", form="Schedule 511-A"), [0, 6000])

    def test_retirement_kind_is_asked(self):
        r = one(retirement_income=[pension(6000)])
        del r["retirement_income"][0]["oklahoma_kind"]
        with self.assertRaisesRegex(engine.InputError, "oklahoma_kind"):
            run(r)

    def test_bonds(self):
        """1,000 of tax-exempt interest, 400 of it from Oklahoma."""
        r = one(tax_exempt_interest=[{"payer": "Example Fund", "amount": 1000.4, "private_activity": 0, "oklahoma_exempt": 400}])
        self.assertEqual(some(r, "1", "10", form="Schedule 511-B"), [600, 600])
        self.assertEqual(some(r, "5", "6", "7"), [60000, 600, 60600])

    def test_treasury_funds(self):
        r = one(dividends=[{"payer": "Example Fund", "owner": "taxpayer", "ordinary": 500, "qualified": 0}])
        with self.assertRaisesRegex(engine.InputError, "us_government_dividends"):
            run(r)
        r["oklahoma"]["us_government_dividends"] = 300
        self.assertEqual(some(r, "1", form="Schedule 511-A"), [300])


class Adjustments(unittest.TestCase):
    C = "Schedule 511-C"

    def test_military_pay(self):
        r = one(status="mfj", oklahoma={"military_pay": {"taxpayer": 45000}})
        self.assertEqual(some(r, "1", "7", form=self.C), [45000, 45000])
        r["oklahoma"]["military_pay"] = {"spouse": 100}
        with self.assertRaisesRegex(engine.InputError, "military_pay"):
            run(r)

    def test_savings(self):
        """10,000 a return, 20,000 joint, for each kind of account."""
        for status, want in (("single", 10000), ("hoh", 10000), ("qss", 10000), ("mfj", 20000)):
            r = one(status=status, oklahoma={"college_savings": 25000, "able_savings": 21000})
            self.assertEqual(some(r, "3", "6", "7", form=self.C), [want, want, 2 * want], status)
        self.assertIn("five years", notes(r).replace("5 years", "five years"))

    def test_foster_care(self):
        """5,000 with six months in the year. With three, 3/6 x 5,000 = 2,500, as in OAC 710:50-15-69."""
        for spent, months, want in ((7000, 6, 5000), (7000, 12, 5000), (7000, 3, 2500), (1800, 3, 1800), (7000, 1, 833)):
            self.assertEqual(some(one(oklahoma={"foster_care": {"spent": spent, "months": months}}), "4", form=self.C), [want])
        with self.assertRaisesRegex(engine.InputError, "foster_care"):
            run(one(oklahoma={"foster_care": {"spent": 100, "months": 13}}))

    def test_never_below_zero(self):
        self.assertEqual(some(one(9000, oklahoma={"military_pay": {"taxpayer": 9000}}), "9", "13", "14"), [0, 0, 0])


class Itemized(unittest.TestCase):
    D = "Schedule 511-D"

    def test_under_the_limit(self):
        """12,000 mortgage + 4,000 property + 2,500 state tax + 1,000 gifts = 19,500. Without the 2,500: 17,000. Line 6 is 16,000, so no limit."""
        r = one(itemized_deductions={"mortgage_interest": 12000, "mortgage_within_limits": True, "real_estate_tax": 4000, "charity_cash": 1000})
        self.assertEqual(some(r, "1", "2", "3", "4", "5", "6", "11", form=self.D), [19500, 2500, 17000, 0, 1000, 16000, 17000])
        self.assertEqual(some(r, "10", "13"), [17000, 42000])

    def test_limit(self):
        """20,000 mortgage + 4,000 property + 2,500 tax + 1,000 gifts + medical 10,000 - 4,500 = 5,500, in all 33,000.
        Line 3 is 30,500. Line 6: 30,500 - 5,500 - 1,000 = 24,000. 17,000 + 5,500 + 1,000 = 23,500."""
        r = one(itemized_deductions={"mortgage_interest": 20000, "mortgage_within_limits": True, "real_estate_tax": 4000, "charity_cash": 1000, "medical_expenses": 10000})
        self.assertEqual(some(r, "1", "2", "3", "4", "5", "6", "9", "10", "11", form=self.D), [33000, 2500, 30500, 5500, 1000, 24000, 5500, 1000, 23500])

    def test_federal_cap(self):
        """Property 45,000 + tax 2,500 is over the federal 40,000. Line 6 is over 17,000 either way, so the split doesn't matter."""
        r = one(300000, itemized_deductions={"real_estate_tax": 45000, "charity_cash": 1000})
        self.assertEqual(some(r, "11", form=self.D), [18000])
        r = one(400000, 39000, itemized_deductions={"real_estate_tax": 10000, "charity_cash": 1000})
        self.assertIn("5e", stop(r))

    def test_has_to_match_the_federal_choice(self):
        """Page 10. 15,000 of mortgage interest is under the federal 15,750, so Oklahoma's 6,350 applies. The note says itemizing could be worth it."""
        r = one(held=0, itemized_deductions={"mortgage_interest": 15000, "mortgage_within_limits": True})
        self.assertEqual(some(r, "10"), [6350])
        self.assertIn("itemiz", notes(r))
        self.assertNotIn("itemizing", notes(one(held=0)))


class ChildCredit(unittest.TestCase):
    F = "Schedule 511-F"

    def test_child_care(self):
        """The federal care credit at 60,000 of income is 20% of 3,000 = 600, and 20% of that is 120. The child tax credit gives 110."""
        r = one(status="hoh", care={"providers": [{"name": "Sample Care", "address": "1 Sample Road, Tulsa, OK 74103", "paid": 3000, "household_employee": False, "relative_who_cannot_count": False, "tax_exempt": False}],
                                             "people": [{"who": "dependent 1", "expenses": 3000, "cannot_care_for_self": False}]})
        self.assertEqual(some(r, "1", "2", "3", "4", "5", "7", form=self.F), [600, 120, 2200, 110, 120, 120])

    def test_other_dependents_are_left_out(self):
        """A dependent of 18 brings a $500 federal credit under the same section. Line 3 asks for the child tax credit, so it's left out, with a note."""
        r = one(status="mfj", dependents=[copy.deepcopy(EXAMPLE["dependents"][1])])
        self.assertEqual(some(r, "15"), [0])
        self.assertIn("other dependents", notes(r))

    def test_income_limit(self):
        """100,000 of federal income is fine, 100,001 isn't."""
        self.assertEqual([some(one(x, status="qss"), "15") for x in (100000, 100001)], [[110], [0]])

    def test_refundable_part_counts(self):
        """At 24,000 the federal tax on 375 is 39, and 1,700 more is paid out, the most for one child: 5% of 1,739 = 86.95."""
        self.assertEqual(some(one(24000, 0, "hoh"), "3", "7", form=self.F), [1739, 87])

    def test_not_more_than_the_tax(self):
        """13,000 - 11,350 = 1,650. Joint table: 4. The credit is 5% of 1,575 (15% of 13,000 - 2,500) = 78.75."""
        self.assertEqual(some(one(13000, 0, "hoh"), "14", "15", "18"), [4, 79, 0])


class EarnedIncome(unittest.TestCase):
    E, G = "Form 511-EIC", "Schedule 511-G"

    def test_prorated(self):
        """20,000 of pay and 5,000 of military retirement. 2020 table for one child at 20,000: 3,473, and at 25,000: 3,584 - 15.98% x (25,025 - 19,330) = 2,674. 5% is 133.70.
        20,000 / 25,000 = 80%. 134 x 80% = 107.2."""
        r = one(20000, 0, "hoh", retirement_income=[pension(5000, "military")])
        self.assertEqual(some(r, "16 this year", "17 this year", "19 this year", "20 this year", form=self.E), [3473, 25000, 2674, 2674])
        self.assertEqual(some(r, "1", "2", "3", "4", form=self.G), [2674, 134, "80.00", 107])

    def test_no_children(self):
        """9,000 of pay: 520 in the table (over 8,800, so income counts too). 5% = 26. At 24 or 65 there's none."""
        r = one(9000, 0)
        self.assertEqual(some(r, "28"), [26])
        for born in ("2001-06-01", "1960-06-01"):
            r["taxpayer"]["birth_date"] = born
            self.assertEqual(some(r, "28"), [0])

    def test_last_years_income(self):
        """8,000 this year gives 2,729 and last year's 20,000 gives 3,473. 5% of that is 173.65."""
        r = one(8000, 0, "hoh")
        self.assertEqual(some(r, "28"), [136])      # 2,729 x 5% = 136.45
        r["oklahoma"]["last_year_income"] = {"wages": 20000, "self_employment": 0, "half_se_tax": 0, "agi": 20000}
        self.assertEqual(some(r, "28"), [174])
        self.assertEqual(some(r, "15 last year", "20 last year", "20 this year", form=self.E), [20000, 3473, 2729])
        del r["oklahoma"]["last_year_income"]
        with self.assertRaisesRegex(engine.InputError, "last_year_income"):
            run(r)

    def test_a_raise(self):
        """The form would let last year's lower pay raise the credit: 24,000 gives 2,833 and this year's 30,000 gives 1,875. The 2020 federal rule only looked back when pay fell. So it's left out, with a note: 142 - 94 = 48."""
        r = one(30000, 0, "hoh", oklahoma={"last_year_income": {"wages": 24000, "self_employment": 0, "half_se_tax": 0, "agi": 24000}})
        self.assertEqual(some(r, "28"), [94])
        self.assertNotIn("20 last year", state(r)["V"][self.E])
        self.assertIn("$48", notes(r))

    def test_investment_income(self):
        """The 2020 limit was 3,650 (Rev. Proc. 2019-44). The 2025 federal one is 11,950."""
        for interest, want in ((3650, True), (3651, False)):
            r = one(15000, 0, "hoh", interest=[{"payer": "Example Bank", "owner": "taxpayer", "amount": interest}])
            self.assertEqual(some(r, "28") != [0], want)
        self.assertIn("3,650", notes(r))

    def test_self_employed(self):
        """The federal earned income: pay and profit, less half of the self-employment tax. The form gets there on lines 6 to 10."""
        r = one(12000, 0, "hoh", businesses=json.loads((ROOT / "examples/reseller.json").read_text())["businesses"], qbi_loss_carryforward=0)
        x, st = run(r)
        E, F = st["V"][self.E], x["federal"]
        self.assertEqual((E["6 this year"], E["9 this year"]), (F["se"]["taxpayer"]["3"], F["se"]["taxpayer"]["13"]))
        self.assertEqual(E["15 this year"], F["earned"])


class Relief(unittest.TestCase):
    S, H = "Form 538-S", "Form 538-H"

    def claim(self, wages=18000, status="single", home=None, left_out=(), disability=False, **changes):
        n = 0 if status in ("single", "mfj") else 1
        return one(wages, 0, status, oklahoma={"sales_tax_relief": {"left_out": list(left_out), "disability": disability, "filed_in_time": True}, "household": {**HOME, "dependents_income": [0] * n, **(home or {})}}, **changes)

    def test_amount(self):
        """$40 each: 1, 2 and 2 people."""
        for status, want in (("single", 40), ("mfj", 80), ("hoh", 80), ("qss", 80)):
            self.assertEqual(some(self.claim(status=status), "25"), [want], status)

    def test_income_limits(self):
        """20,000, or 50,000 with a dependent, someone 65 or a disability."""
        self.assertEqual(some(self.claim(20000), "25"), [40])
        self.assertEqual(some(self.claim(19000, home={"nontaxable_income": 1001, "nontaxable_from": "Child support"}), "25"), [0])
        self.assertEqual(some(self.claim(50000, "hoh"), "25"), [80])
        self.assertEqual(some(self.claim(49000, "hoh", home={"others_income": 1001, "others_from": "A brother's pay"}), "25"), [0])
        self.assertEqual(some(self.claim(30000, disability=True), "25"), [40])
        self.assertEqual(some(old(self.claim(30000)), "25"), [40])

    def test_who_counts(self):
        """No extras for age or blindness, and nobody who can be claimed by someone else. A dependent who is left out doesn't raise the income limit."""
        r = old(self.claim(status="mfj"))
        r["taxpayer"]["blind"] = True
        self.assertEqual(some(r, "25"), [80])
        r["spouse"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(some(r, "25"), [40])
        self.assertEqual(some(self.claim(status="hoh", left_out=["dependent 1"]), "25"), [40])
        self.assertEqual(some(self.claim(30000, status="hoh", left_out=["dependent 1"]), "25"), [0])
        r = self.claim()
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(some(r, "25"), [0])

    def test_all_the_income_counts(self):
        """10,000 + 200 untaxed pay, 100 + 50 interest, 3,000 for the child, 2,000 benefits, 4,000 pension, 90 credit, 5 + 6: 19,451."""
        r = self.claim(10000, "hoh", home={"nontaxable_pay": 200, "eic_received": 90, "nontaxable_income": 5, "nontaxable_from": "Support", "others_income": 6, "others_from": "A brother", "dependents_income": [3000]},
                       interest=[{"payer": "Example Bank", "owner": "taxpayer", "amount": 100}], tax_exempt_interest=[{"payer": "Example Fund", "amount": 50, "private_activity": 0, "oklahoma_exempt": 0}],
                       ssa_1099=[benefits(2000)], retirement_income=[pension(4000)])
        self.assertEqual(some(old(r), *[str(i) for i in range(1, 15)], form=self.S), [10200, 150, 3000, 2000, 0, 4000, 0, 0, 90, 5, 0, 0, 6, 19451])

    def test_it_is_asked(self):
        r = one(18000, 0)
        del r["oklahoma"]["sales_tax_relief"]
        with self.assertRaisesRegex(engine.InputError, "sales_tax_relief"):
            run(r)
        r = one(50001, 0)
        del r["oklahoma"]["sales_tax_relief"]
        self.assertEqual(some(r, "25"), [0])

    def test_property_tax(self):
        """6,000 pension + 4,000 of Social Security = 10,000. 1% is 100. 250 - 100 = 150. 500 - 100 is over 200."""
        def r(paid, **more):
            return dict(one(0, 0, oklahoma={"property_tax_relief": {"paid": paid, "disabled": False, "filed_in_time": True, **more}, "household": HOME}), retirement_income=[pension(6000)], ssa_1099=[benefits(4000)])
        self.assertEqual(some(old(r(250)), "24"), [150])
        self.assertEqual(some(old(r(500)), "24"), [200])
        self.assertEqual(some(old(r(90)), "24"), [0])
        self.assertEqual(some(r(250), "24"), [0])                   # not 65 or disabled
        self.assertEqual(some(r(250, disabled=True), "24"), [150])
        self.assertEqual(some(old(r(500)), "14", "15", "16", "17", form=self.H), [10000, 500, 100, 200])
        rich = old(r(500))
        rich["oklahoma"]["household"] = {**HOME, "others_income": 2001, "others_from": "A sister"}
        self.assertEqual(some(rich, "24"), [0])                     # 12,001

    def test_too_late(self):
        """Form 538-S: on or before the due date, with extensions. Form 538-H: on or before June 30. Late means nothing, and no form."""
        sales = self.claim()
        home = old(dict(one(0, 0, oklahoma={"property_tax_relief": {"paid": 500, "disabled": False, "filed_in_time": True}, "household": HOME}), retirement_income=[pension(6000)]))
        for r, key, line, form in ((sales, "sales_tax_relief", "25", self.S), (home, "property_tax_relief", "24", self.H)):
            self.assertGreater(some(r, line)[0], 0, key)
            r["oklahoma"][key]["filed_in_time"] = False
            self.assertEqual(some(r, line), [0], key)
            self.assertNotIn(form, state(r)["sheets"])
            self.assertIn("too late", notes(r))
            del r["oklahoma"][key]["filed_in_time"]
            with self.assertRaisesRegex(engine.InputError, "filed_in_time"):
                run(r)


class Credits(unittest.TestCase):
    CR = "Form 511-CR"

    def test_adoption(self):
        """10%: 1,500. The limit is 2,000, or 4,000 joint. The form gives a head of household 4,000, but the law and rule only give it to a couple."""
        for status, spent, want in (("single", 15000, 1500), ("single", 30000, 2000), ("mfj", 30000, 3000), ("mfj", 50000, 4000), ("hoh", 30000, 2000), ("qss", 30000, 2000)):
            self.assertEqual(some(one(status=status, oklahoma={"adoption_expenses": spent}), "11B", form=self.CR), [want])
        self.assertIn("adoption", notes(one(status="hoh", oklahoma={"adoption_expenses": 30000})))

    def test_firefighters(self):
        r = one(status="mfj", oklahoma={"volunteer_firefighters": {"taxpayer": "basic", "spouse": "advanced"}})
        self.assertEqual(some(r, "17", "credit code"), [900, "12"])
        r["oklahoma"]["volunteer_firefighters"] = {"taxpayer": True}
        with self.assertRaisesRegex(engine.InputError, "volunteer_firefighters"):
            run(r)

    def test_research(self):
        """Half of 1,500 and half of 3,000, up to 1,000 each. More than one credit is code 99."""
        r = one(oklahoma={"biomedical_donations": 1500, "cancer_donations": 3000})
        self.assertEqual(some(r, "17", "credit code"), [1750, "99"])
        self.assertEqual(some(r, "15B", "18B", "30", form=self.CR), [750, 1000, 1750])

    def test_unused(self):
        """12,000 - 7,350 = 4,650, table 61. The other 939 of the gift credit can be used later."""
        r = one(12000, 0, oklahoma={"cancer_donations": 2000})
        self.assertEqual(some(r, "14", "17", "18"), [61, 1000, 0])
        self.assertIn("$939", notes(r))

    def test_homeschool(self):
        """700.50 + 200.25 = 900.75 for Ana, and 1,400 stops at 1,000 for another child."""
        def buy(x):
            return {"type": 3, "vendor": "Sample Books", "what": "Textbooks", "date": "2025-09-02", "amount": x}
        student = {"student": "dependent 1", "you_are": "biological_parent", "public_school_age": True, "expenses": [buy(700.50), buy(200.25)]}
        other = {"student": {"first": "Eli", "last": "Sample", "birth_date": "2016-03-04"}, "you_are": "grandparent", "public_school_age": True, "expenses": [buy(1400)]}
        r = one(status="mfj", dependents=[copy.deepcopy(KID)], oklahoma={"homeschool": [student, other]})
        self.assertEqual(some(r, "29", "students"), [1901, 2])
        self.assertEqual(some(r, "5 1", "5 2", form="Form 591-D"), [901, 1000])
        r["oklahoma"]["homeschool"][1]["public_school_age"] = False
        with self.assertRaisesRegex(engine.InputError, "public school"):
            run(r)
        r["oklahoma"]["homeschool"][1]["public_school_age"] = True
        r["oklahoma"]["homeschool"][0]["expenses"] = [buy(10)] * 11
        self.assertIn("10", stop(r))
        r["oklahoma"]["homeschool"][0]["expenses"] = [dict(buy(10), date="2024-12-30")]
        with self.assertRaisesRegex(engine.InputError, "2025"):
            run(r)


class CapitalGain(unittest.TestCase):
    F = "Form 561"

    def sale(self, gain, kind="stock", bought="2020-02-03", term="long", **more):
        return {"broker": "Example Brokerage", "description": "100 sh Example Oil", "term": term, "proceeds": 10000 + gain, "cost": 10000, "on_1099b": True, "basis_reported_to_irs": True,
                "oklahoma_company": kind and {"kind": kind, "bought": bought, "sold": "2025-06-10"}, **more}

    def test_deduction(self):
        """5,000 from an Oklahoma company and 2,000 from others: line 8 is 5,000, line 9 is 7,000."""
        r = one(sales=[self.sale(5000), self.sale(2000, False)])
        self.assertEqual(some(r, "6", "8", "9", "10", form=self.F), [5000, 5000, 7000, 5000])
        self.assertEqual(some(r, "12", form="Schedule 511-A"), [5000])

    def test_losses_hold_it_down(self):
        """5,000 - 3,500 of long-term loss = 1,500, less 600 of short-term loss = 900."""
        short = self.sale(-600, False, term="short")
        r = one(sales=[self.sale(5000), self.sale(-3500, False), short])
        self.assertEqual(some(r, "8", "9", "10", form=self.F), [5000, 900, 900])
        r["sales"][2].update(proceeds=10900)               # a short-term gain doesn't add
        self.assertEqual(some(r, "9", form=self.F), [1500])

    def test_qualifying_loss_and_carryover(self):
        """5,000 - 1,000 of qualifying loss, less 700 carried over from last year = 3,300. Line 9: 4,000 - 700."""
        r = one(sales=[self.sale(5000), self.sale(-1000)], capital_loss_carryover={"short": 0, "long": 700}, oklahoma={"company_loss_carryover": 700})
        self.assertEqual(some(r, "6", "7", "8", "9", "10", form=self.F), [4000, 700, 3300, 3300, 3300])

    def test_two_years(self):
        for bought, fine in (("2023-06-10", True), ("2023-06-11", False)):
            r = one(sales=[self.sale(5000, bought=bought)])
            if fine:
                self.assertEqual(some(r, "10", form=self.F), [5000])
            else:
                with self.assertRaisesRegex(engine.InputError, "two years|2 years"):
                    run(r)

    def test_it_is_asked(self):
        r = one(sales=[self.sale(5000)])
        del r["sales"][0]["oklahoma_company"]
        with self.assertRaisesRegex(engine.InputError, "oklahoma_company"):
            run(r)


class Stops(unittest.TestCase):
    def test_answers(self):
        for key in ("out_of_state_property", "tribal_income", "other_lines", "other_credits"):
            self.assertTrue(stop(one(oklahoma={key: True})), key)

    def test_too_many_sales(self):
        self.assertIn("561", stop(one(sales=[CapitalGain().sale(100)] * 4)))


class Paper(unittest.TestCase):
    def pages(self, r, private=PRIVATE):
        if setup_state.ready(2025, "OK"):
            self.skipTest("forms not downloaded")
        x = engine.compute(copy.deepcopy(r))
        private = prepare.clean_private(private, x["federal"]["deps"]) if private else {}
        st = x["states"]["OK"]
        return STATES["OK"].forms(r, x["federal"], st, private, setup_state.folder(2025, "oklahoma")), STATES["OK"].filing(r, x["federal"], st, private)

    def test_only_the_pages_with_amounts(self):
        """Pages 1 to 3 always. The schedule pages say to leave them out when they're empty."""
        forms, _ = self.pages(one(held=2000))
        self.assertEqual([(name, len(p or [])) for name, p in forms], [("Form 511", 3)])
        forms, _ = self.pages(EXAMPLE)
        self.assertEqual([(name, len(p or [])) for name, p in forms], [("Form 511", 6), (FEDERAL_COPY, 0)])

    def test_schedule_a(self):
        forms, _ = self.pages(one(itemized_deductions={"mortgage_interest": 20000, "mortgage_within_limits": True}))
        self.assertIn((SCHEDULE_A_COPY, None), forms)

    def test_everything_at_once(self):
        buy = {"type": 3, "vendor": "Sample Books", "what": "Textbooks", "date": "2025-09-02", "amount": 700.5}
        r = one(10000, 0, "hoh", retirement_income=[pension(500, "public")], sales=[CapitalGain().sale(100)], oklahoma={
            "sales_tax_relief": {"left_out": [], "disability": False, "filed_in_time": True}, "property_tax_relief": {"paid": 300, "disabled": True, "filed_in_time": True}, "household": {**HOME, "dependents_income": [0]},
            "homeschool": [{"student": "dependent 1", "you_are": "biological_parent", "public_school_age": True, "expenses": [buy]}], "volunteer_firefighters": {"taxpayer": "basic"}})
        forms, how = self.pages(r)
        self.assertEqual([name for name, _ in forms], ["Form 511", "Form 511-CR", "Form 561", "Form 538-H", "Form 538-S", "Form 511-EIC", "Form 591-D", FEDERAL_COPY])
        self.assertIn("Form 591-D", how["sign"])
        self.assertIn("PO Box 26800", " ".join(how["address"]))

    def test_whole_packet(self):
        if setup_state.ready(2025, "OK"):
            self.skipTest("forms not downloaded")
        x = engine.compute(copy.deepcopy(EXAMPLE))
        pdf = packet.build(EXAMPLE, x, prepare.clean_private(PRIVATE, x["federal"]["deps"]), lambda key: setup_state.folder(2025, key), date(2026, 3, 1))
        text = " ".join(p.extract_text() for p in PdfReader(BytesIO(pdf)).pages)
        for want in ("How to file your Oklahoma return", "paper clip", "83.30", "42,162"):
            self.assertIn(want, text)


class Extension(unittest.TestCase):
    def test_federal_extension(self):
        """It has to be on the return, even when nothing was paid with it."""
        for yes in (False, True):
            r = json.loads((ROOT / "examples/states/ok.json").read_text())
            r["oklahoma"]["federal_extension"] = yes
            x = engine.compute(copy.deepcopy(r))
            st = x["states"]["OK"]
            self.assertEqual("Form 4868" in str(STATES["OK"].filing(r, x["federal"], st, {})["attach"]), yes)


if __name__ == "__main__":
    unittest.main()
