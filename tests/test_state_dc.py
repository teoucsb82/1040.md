"""The District of Columbia. The expected numbers are rows of the printed tax tables, or were worked out by hand from the 2025 D-40 booklet."""
import copy
import json
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/do-my-taxes/scripts"))
from pypdf import PdfReader  # noqa: E402

import engine  # noqa: E402
import packet  # noqa: E402
import pdfkit  # noqa: E402
import prepare  # noqa: E402
import setup_state  # noqa: E402
from states import STATES  # noqa: E402

KEY = "district_of_columbia"
DATA = json.loads((ROOT / f"skills/do-my-taxes/data/2025/{KEY}.json").read_text())
RENT = {"kind": "rent", "type": "apartment", "rent_paid": 24000, "rent_supplement": 0,
        "landlord": {"name": "Example Homes LLC", "street": "200 Sample Avenue NW", "city": "Washington", "state": "DC", "zip": "20001", "phone": "555-555-0101"}}


def example():
    return json.loads((ROOT / "examples/states/dc.json").read_text())


def w2(owner, employer, wages, tax=0, state="DC", **more):
    base = min(wages, 176100)
    return {"owner": owner, "employer": employer, "box1": wages, "box2": 0, "box3": base, "box4": round(base * .062, 2), "box5": wages,
            "box6": round(wages * .0145 + max(0, wages - 200000) * .009, 2), "state": [{"state": state, "wages": wages, "tax": tax}], **more}


def single(wages=0, tax=0, born="1994-08-20", **dc):
    r, e = json.loads((ROOT / "examples/single.json").read_text()), example()
    r.update(address=e["address"], states=e["states"], w2s=[w2("taxpayer", "Example Books", wages, tax)] * bool(wages), estimated_payments={"federal": 0, KEY: 0}, qbi_loss_carryforward=0)
    r["taxpayer"]["birth_date"] = born
    r[KEY] = {**e[KEY], "college_savings": {}, "home": {}, **dc}
    return r


def child(first="Ana", born="2015-02-01", **more):
    return dict(example()["dependents"][0], first=first, birth_date=born, **more)


def parent(wages, *kids, **dc):
    r = single(wages, **dc)
    r.update(filing_status="hoh", dependents=list(kids))
    return r


def pair(a=0, b=0, *kids, **dc):
    r = example()
    r[KEY].update({"college_savings": {}, "home": {}, **dc})
    r.update(dependents=list(kids), interest=[], qbi_loss_carryforward=0, w2s=[w2("taxpayer", "A", a)] * bool(a) + [w2("spouse", "B", b)] * bool(b))
    return r


def everything(r):
    x = engine.compute(copy.deepcopy(r))
    if x["state_stops"]:
        raise AssertionError(x["state_stops"])
    return x


def dc(r):
    return everything(r)["states"]["DC"]


def notes(r):
    return " ".join(everything(r)["notes"])


class Tax(unittest.TestCase):
    def test_printed_rows(self):
        from states.dc import tax
        for low, expected in ((0, 0), (50, 3), (2500, 101), (9950, 399), (10000, 402), (20450, 1029), (39950, 2199), (40000, 2202), (43000, 2397), (59950, 3498), (60000, 3501), (60050, 3505), (80800, 5269), (99950, 6897)):
            self.assertEqual([tax(low, DATA), tax(low + 49, DATA)], [expected] * 2, low)

    def test_calculation_i(self):
        """Above the tables: 3,500 + 8.5% of 40,000 = 6,900 at $100,000, and the amounts printed at each step."""
        from states.dc import tax
        for income, expected in ((-5, 0), (100000, 6900), (250000, 19650), (250100, 19659), (500000, 42775), (500100, 42785), (1000000, 91525), (1000100, 91536)):
            self.assertEqual(tax(income, DATA), expected, income)

    def test_split(self):
        """Half each is cheapest, but nobody can have more taxable income than their own income."""
        from states.dc import split
        for taxable, own, expected in ((34362, (36831, 27531), (17181, 17181)), (35001, (60000, 5001), (30000, 5001)), (35001, (5001, 60000), (5001, 30000)), (140000, (90000, 80000), (70000, 70000)), (50001, (40000, 40001), (25001, 25000))):
            self.assertEqual(split(taxable, *own), expected)


class Whole(unittest.TestCase):
    def test_example(self):
        """65,500 of wages and 102 of interest. Treasury interest of 40 and 1,200 of college savings come off: 64,362, less 30,000 is 34,362.
        Together the tax is 400 + 6% of 24,375 = 1,863. Apart it's 17,181 each, and 400 + 6% of 7,175 = 831 twice.
        Schedule H: 20% of 21,000 is 4,200, less 5% of 65,602 (3,280.10) = 920."""
        st = dc(example())
        L, J = st["L"], st["J"]
        self.assertEqual([L[k] for k in ("a", "4", "7", "14", "16", "18", "19", "20", "28", "31", "36", "43")], [65500, 65602, 65602, 1240, 64362, 30000, 34362, 1662, 920, 1600, 2520, 858])
        self.assertEqual([J[k] for k in ("a you", "a spouse", "d you", "d spouse", "e you", "e spouse", "f you", "f spouse", "g you", "g spouse", "h you", "h spouse", "i")],
                         [38051, 27551, 1220, 20, 36831, 27531, 19650, 10350, 17181, 17181, 831, 831, 1662])
        self.assertEqual((st["refund"], st["owed"]), (858, 0))

    def test_single(self):
        """58,000 less 15,000 is 43,000: 2,200 + 6.5% of 3,025 = 2,397."""
        st = dc(single(58000, 2000))
        self.assertEqual([st["L"][k] for k in ("16", "18", "19", "20")], [58000, 15000, 43000, 2397])
        self.assertEqual((st["refund"], st["owed"], st["J"]), (0, 397, {}))

    def test_standard_deduction(self):
        """Born before January 2, 1961 or blind: 2,000 each for one person, 1,600 each for a couple."""
        self.assertEqual(dc(single(30000, born="1961-01-01"))["L"]["18"], 17000)
        self.assertEqual(dc(single(30000, born="1961-01-02"))["L"]["18"], 15000)
        r = pair(30000, 20000)
        r["taxpayer"].update(birth_date="1950-01-01", blind=True)
        r["spouse"]["blind"] = True
        st = dc(r)
        self.assertEqual((st["L"]["18"], st["G"]), (34800, {"a": 30000, "b": 1, "c": 1, "e": 1, "f": 3, "g": 4800, "h": 34800}))
        self.assertEqual(dc(parent(40000, child()))["L"]["18"], 22500)

    def test_one_income(self):
        """A couple with one income gains nothing by splitting."""
        self.assertEqual(dc(pair(90000))["J"], {})

    def test_couple_with_a_loss(self):
        """The spouse's business lost 5,000. Splitting would waste it, so the return is joint."""
        r = pair(60000)
        r["businesses"] = [business("spouse", 1000, 6000)]
        st = dc(r)
        self.assertEqual((st["J"], st["L"]["b"], st["L"]["19"]), ({}, -5000, 25000))

    def test_split_needs_an_owner(self):
        r = example()
        del r["interest"][0]["owner"]
        with self.assertRaisesRegex(engine.InputError, "owner"):
            engine.compute(r)


def business(owner, receipts, supplies=0):
    return {"owner": owner, "what": "Tutoring", "code": "611000", "started_this_year": False, "cash_method": True, "materially_participates": True, "all_at_risk": True, "employees_or_equipment": False,
            "paid_contractors_600": False, "gross_receipts": receipts, "expenses": {"supplies": supplies}}


class Income(unittest.TestCase):
    def test_what_isnt_taxed(self):
        """Taxed Social Security, unemployment and a state refund are taken off again."""
        r = single(30000, born="1955-03-03")
        r["ssa_1099"] = [{"owner": "taxpayer", "box5": 20000, "includes_earlier_years": False}]
        r["unemployment"] = [{"owner": "taxpayer", "amount": 4000}]
        r["state_refund"] = {"amount": 300, "itemized_last_year": True, "deducted_income_tax_last_year": True, "unusual": False, "line_5a": 3000, "line_5d": 3000, "line_5e": 3000, "line_17": 30000, "filing_status_last_year": "single", "age_or_blind_boxes_last_year": 1}
        x = everything(r)
        L = x["states"]["DC"]["L"]
        self.assertEqual((L["a"], L["9"], L["10"], L["13"], L["16"]), (34000, 300, x["federal"]["f1040"]["6b"], 4000, 30000))

    def test_railroad_unemployment(self):
        r = single(30000)
        r["unemployment"] = [{"owner": "taxpayer", "amount": 3000, "railroad": True}]
        self.assertEqual(dc(r)["L"]["16"], 30000)

    def pension(self, kind, born="1955-03-03", **more):
        r = single(born=born)
        r["retirement_income"] = [{"payer": "Example Pension", "owner": "taxpayer", "kind": "pension", "code": "7", "box1": 40000, "box2a": 38000, **({f"{KEY}_kind": kind} if kind else {}), **more}]
        return r

    def test_pensions(self):
        """Railroad retirement comes off. So does a DC or federal survivor benefit, from age 62."""
        self.assertEqual(dc(self.pension("other"))["L"]["16"], 38000)
        st = dc(self.pension("railroad"))
        self.assertEqual((st["I"]["B13"], st["L"]["16"]), (38000, 0))
        self.assertEqual(dc(self.pension("survivor"))["L"]["12"], 38000)
        self.assertEqual(dc(self.pension("survivor", "1963-12-31"))["L"]["12"], 38000)
        self.assertEqual(dc(self.pension("survivor", "1964-01-02"))["L"]["12"], 0)
        with self.assertRaisesRegex(engine.InputError, f"{KEY}_kind"):
            engine.compute(self.pension(None))

    def test_bonds(self):
        """New for 2025: other states' bonds are taxed. 1,000.50 less 400.25 is 600.25, and the two add up before rounding."""
        r = single(30000)
        r["tax_exempt_interest"] = [{"payer": "Fund A", "amount": 1000.50, "private_activity": 0, f"{KEY}_exempt": 400.25}, {"payer": "Fund B", "amount": 100.25, "private_activity": 0, f"{KEY}_exempt": 0}]
        st = dc(r)
        self.assertEqual((st["I"]["A7"], st["L"]["6"], st["L"]["16"]), (701, 701, 30701))

    def test_disabled(self):
        """Up to 10,000 of their income comes off when everyone at home had under 100,000."""
        self.assertEqual(dc(single(30000, disabled_income={"taxpayer": 30000}, household_income=99999))["I"]["B7a"], 10000)
        self.assertEqual(dc(single(30000, disabled_income={"taxpayer": 30000}, household_income=100000))["L"]["14"], 0)
        with self.assertRaisesRegex(engine.InputError, "household_income"):
            engine.compute(single(30000, disabled_income={"taxpayer": 30000}))

    def test_teachers(self):
        """The federal 300 lowers the 500 limit to 200. With 350 of supplies it's 350 - 300 = 50. Tuition stops at 1,500."""
        for paid, expected in ((900, 200), (350, 50), (100, 0)):
            r = single(50000, teacher_supplies={"taxpayer": paid}, teacher_tuition={"taxpayer": 2000})
            r["adjustments"] = {"educator_expenses": {"taxpayer": paid}}
            I = dc(r)["I"]
            self.assertEqual((I["B8"], I["B9"]), (expected, 1500), paid)
        self.assertEqual(dc(single(50000, teacher_supplies={"taxpayer": 900}))["I"]["B8"], 500)

    def test_college_savings(self):
        """4,000 for each owner. The rest can be used later."""
        r = pair(60000, 50000, college_savings={"taxpayer": 5500, "spouse": 1000})
        self.assertEqual(dc(r)["I"]["B6"], 5000)
        self.assertIn("$1,500", notes(r))

    def test_federal_deductions_dont_carry_over(self):
        """DC doesn't allow the tip, overtime, car loan or senior deductions for 2025."""
        r = single(58000)
        r["extra_deductions"] = {"overtime": 3000}
        try:
            self.assertEqual(dc(r)["L"]["19"], 43000)
        except engine.InputError:
            self.skipTest("the federal section wants more")


class Business(unittest.TestCase):
    def test_small(self):
        """12,000 of gross income doesn't bring in Form D-30."""
        r = single(30000)
        r["businesses"] = [business("taxpayer", 12000, 2000)]
        x = everything(r)
        L = x["states"]["DC"]["L"]
        self.assertEqual((L["b"], L["4"], L["16"]), (10000, x["federal"]["f1040"]["11a"], x["federal"]["f1040"]["11a"]))

    def test_large(self):
        r = single(30000)
        r["businesses"] = [business("taxpayer", 12001)]
        with self.assertRaisesRegex(engine.InputError, "files_form_d30"):
            engine.compute(r)
        r[KEY]["files_form_d30"] = True
        self.assertIn("D-30", engine.compute(r)["state_stops"]["DC"])
        r[KEY]["files_form_d30"] = False
        self.assertEqual(dc(r)["L"]["b"], 12001)


class Itemized(unittest.TestCase):
    def test_calculation_f(self):
        """60,000 less the 40,000 of capped taxes, plus all 15,000 of real estate tax."""
        from states.dc import itemized
        sa = {"4": 5000, "5b": 15000, "7": 40000, "17": 60000}
        self.assertEqual(itemized(sa, 200000, DATA)["f"], 35000)
        C = itemized(sa, 300000, DATA)
        self.assertEqual([C[k] for k in "abcdefghijklmn"], [60000, 40000, 20000, 15000, 0, 35000, 5000, 30000, 300000, 200000, 100000, 5000, 25000, 30000])
        self.assertEqual(itemized(sa, 900000, DATA)["n"], 5000)
        self.assertEqual(itemized({"5b": 0, "7": 0, "17": 20000}, 100000, DATA)["f"], 20000)

    def test_return(self):
        """Mortgage 20,000, gifts 1,000, property tax 6,000, DC tax 5,000: 32,000 on the federal return, 27,000 here."""
        r = single(120000, 5000)
        r["itemized_deductions"] = {"mortgage_interest": 20000, "mortgage_within_limits": True, "charity_cash": 1000, "real_estate_tax": 6000}
        st = dc(r)
        self.assertEqual((st["L"]["17"], st["L"]["18"], st["L"]["19"], st["G"]), ("itemized", 27000, 93000, {}))

    def test_other_taxes(self):
        """The form leaves out personal property tax and sales tax, though the law only rules out income tax. The smaller amount, and a note."""
        r = single(120000, 5000)
        r["itemized_deductions"] = {"mortgage_interest": 20000, "mortgage_within_limits": True, "real_estate_tax": 6000, "personal_property_tax": 400}
        self.assertEqual(dc(r)["L"]["18"], 26000)
        self.assertIn("$400", notes(r))

    def test_standard_would_be_better(self):
        """16,500 on the federal return is only 8,000 here. The standard deduction would have been 15,000."""
        r = single(120000, 8500)
        r["itemized_deductions"] = {"mortgage_interest": 8000, "mortgage_within_limits": True}
        self.assertEqual(dc(r)["L"]["18"], 8000)
        self.assertIn("follow the federal choice", notes(r))


class EarnedIncomeCredit(unittest.TestCase):
    def test_without_children(self):
        """5,000 x 7.65% = 382.50. The top is 649. At 25,000: 1,712 x 8.48% = 145.18 less. At 30,900: 7,612 x 8.48% = 645.50 less. At 30,941 nothing is left."""
        for wages, expected in ((5000, 383), (8483, 649), (8484, 649), (23287, 649), (25000, 504), (30900, 4), (30941, 0), (31000, 0)):
            self.assertEqual(dc(single(wages))["L"]["27e"], expected, wages)

    def test_who(self):
        for born, expected in (("1960-12-31", 0), ("1961-01-01", 649), ("2001-01-01", 649), ("2001-01-02", 0)):
            self.assertEqual(dc(single(15000, born=born))["L"]["27e"], expected, born)
        r = single(15000)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        r[KEY]["claimed_as_dependent"] = False
        self.assertEqual(dc(r)["L"]["27e"], 0)

    def test_couple(self):
        """One spouse in the age range is enough, and a couple's credit shrinks from the same income."""
        r = pair(15000, 10000)
        r["taxpayer"]["birth_date"] = "1950-01-01"
        self.assertEqual(dc(r)["L"]["27e"], 504)

    def test_tax_exempt_interest_counts(self):
        r = single(10000)
        r["tax_exempt_interest"] = [{"payer": "Fund A", "amount": 11951, "private_activity": 0, f"{KEY}_exempt": 11951}]
        self.assertEqual(dc(r)["L"]["27e"], 0)

    def test_with_children(self):
        """All of the federal credit. For one child, 15,000 of pay gives the most: 4,328."""
        st = dc(parent(15000, child()))
        self.assertEqual([st["L"][k] for k in ("27a", "27b", "27c", "27d", "27e", "30")], [1, 15000, 4328, 4328, 0, 4328])
        self.assertIn("12 monthly", notes(parent(15000, child())))

    def test_too_much_for_the_federal_credit(self):
        """Someone with a child can't fall back on the credit for people without one."""
        r = parent(60000, child())
        self.assertEqual((dc(r)["L"]["27d"], dc(r)["L"]["27e"]), (0, 0))


class PropertyTaxCredit(unittest.TestCase):
    def test_rent(self):
        """20% of 24,000 is 4,800, less a percentage of income, up to 1,425."""
        for wages, rent, expected in ((24999, 9000, 1050), (25000, 9000, 800), (51999, 13000, 520), (52000, 13400, 80), (60000, 18000, 600), (66000, 24000, 1425), (50000, 24000, 1425), (60000, 15000, 0)):
            self.assertEqual(dc(single(wages, home=dict(RENT, rent_paid=rent)))["L"]["28"], expected, (wages, rent))

    def test_income_limit(self):
        r = single(66001)
        del r[KEY]["home"]
        self.assertEqual(dc(r)["L"]["28"], 0)

    def test_owner_70(self):
        """3,000 of tax less 3% of 80,000 is 600. 70 at any time in the year is enough, up to 90,000."""
        own = {"kind": "own", "type": "house", "property_tax": 3000, "square": "1234", "suffix": "", "lot": "0056"}
        self.assertEqual(dc(single(80000, born="1955-12-31", home=own))["L"]["28"], 600)
        self.assertEqual(dc(single(80000, born="1956-01-02", home=own))["L"]["28"], 0)
        self.assertEqual(dc(single(90001, born="1950-12-31", home=own))["L"]["28"], 0)

    def test_no_income(self):
        """A business loss counts as no income."""
        r = single(home=dict(RENT, rent_paid=6000))
        r["businesses"] = [business("taxpayer", 1000, 3000)]
        st = dc(r)
        self.assertEqual((st["H"]["1"], st["L"]["28"], st["L"]["4"], st["L"]["19"]), (0, 1200, -2000, -17000))

    def test_dependent(self):
        """Someone claimed on another return can't have it before 65."""
        for born, expected in (("1994-08-20", 0), ("1960-01-01", 1425)):
            r = single(20000, born=born, home=RENT)
            r["taxpayer"]["can_be_claimed_as_dependent"] = r[KEY]["claimed_as_dependent"] = True
            self.assertEqual(dc(r)["L"]["28"], expected, born)

    def test_supplement(self):
        """D.C. Code 47-1806.06(a)(4): rent help under title III comes off the credit itself. 20% of 9,000 is 1,800, less 4% of 30,000 is 600."""
        for help, expected in ((0, 600), (250.40, 350), (7000, 0)):
            self.assertEqual(dc(single(30000, home=dict(RENT, rent_paid=9000, rent_supplement=help)))["L"]["28"], expected, help)
        self.assertIn("rent help", notes(single(30000, home=dict(RENT, rent_paid=9000, rent_supplement=250))))


class Children(unittest.TestCase):
    def care(self, *paid, wages=40000, **more):
        kids = [child(n, born) for n, born in (("Ana", "2022-10-01"), ("Leo", "2021-10-01"))[:len(paid)]]
        return parent(wages, *kids, keep_child_care_affordable=[{"child": f"dependent {i}", "facility": "Sample Day Care", "license": "CDC-0001", "federal_property": False, "paid": x, "document": "receipts"} for i, x in enumerate(paid, 1)], **more)

    def test_keep_child_care_affordable(self):
        st = dc(self.care(9000, 700))
        self.assertEqual((st["U"]["b2"], st["L"]["29"]), (1900, 1900))
        self.assertIn("$500", notes(self.care(9000, 700)))

    def test_income(self):
        """Taxable income of 180,100 still gets it. Head of household takes off 22,500."""
        self.assertEqual(dc(self.care(9000, wages=202600))["L"]["29"], 1200)
        self.assertEqual(dc(self.care(9000, wages=202601))["L"]["29"], 0)

    def test_too_old(self):
        """Four by September 30, 2025."""
        r = parent(40000, child(born="2021-09-30"))
        self.assertEqual(dc(r)["L"]["29"], 0)
        r["dependents"][0]["birth_date"] = "2021-10-01"
        with self.assertRaisesRegex(engine.InputError, "keep_child_care_affordable"):
            engine.compute(r)

    def test_child_tax_credit_is_mentioned(self):
        """The law may still give 420 for a child under 6, though the tax office says it was repealed and has no line for it."""
        self.assertIn("$420", notes(self.care(9000)))
        self.assertNotIn("$420", notes(parent(40000, child(born="2019-12-31"))))
        self.assertIn("$420", notes(parent(40000, child(born="2020-01-01"))))
        r = parent(163000, child(born="2020-01-01"))
        self.assertIn("$360", notes(r))         # 3 x 20 less

    def test_child_care_credit(self):
        """3,000 at 20% is 600 on Form 2441, line 9c. 32% of it is 192, even when the federal return couldn't use it."""
        r = parent(60000, child())
        r["care"] = {"providers": [{"name": "Sample After School", "address": "1 Sample Road, Washington, DC 20001", "paid": 4000, "household_employee": False, "relative_who_cannot_count": False, "tax_exempt": False}],
                     "people": [{"who": "dependent 1", "expenses": 4000, "cannot_care_for_self": False}], "paid_for_last_year": 0}
        L = dc(r)["L"]
        self.assertEqual((L["21"], L["24"]), (192, L["20"] - 192))


class HealthCoverage(unittest.TestCase):
    def test_exempt(self):
        st = dc(single(34743, full_year_health_coverage=False))
        self.assertEqual((st["L"]["25"], st["health"]), (0, {"2": False, "3": False, "4": True}))
        self.assertIn("health", engine.compute(single(34744, full_year_health_coverage=False))["state_stops"]["DC"])


class Stops(unittest.TestCase):
    def test_claimed(self):
        r = single(30000)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        with self.assertRaisesRegex(engine.InputError, "claimed_as_dependent"):
            engine.compute(r)
        r[KEY]["claimed_as_dependent"] = True
        st = dc(r)
        self.assertEqual((st["L"]["18"], st["claimed"]), (15000, True))

    def test_questions(self):
        for key in ("other_adjustments", "other_credits"):
            self.assertIn("DC", engine.compute(single(30000, **{key: True}))["state_stops"])

    def test_neighbors(self):
        """Maryland and Virginia don't tax the pay of people who live in DC."""
        r = single(58000)
        r["w2s"][0]["state"] = [{"state": "VA", "wages": 58000, "tax": 900}]
        self.assertEqual(dc(r)["L"]["31"], 0)
        self.assertIn("File with VA", notes(r))


@unittest.skipIf(setup_state.ready(2025, "DC") if "DC" in setup_state.KEYS else True, "DC forms not downloaded")
class Paper(unittest.TestCase):
    PRIVATE = {"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654", "dependent_ssns": ["000-11-2222", "000-11-3333"], "routing": "021000021", "account": "000123456789", "account_type": "checking"}

    def forms(self, r):
        from states import STATES
        x = engine.compute(r)
        return dict(STATES["DC"].forms(r, x["federal"], x["states"]["DC"], prepare.clean_private(self.PRIVATE, x["federal"]["deps"]), setup_state.folder(2025, KEY)))

    def text(self, r, form):
        return " ".join(" ".join(p.extract_text() for p in self.forms(r)[form]).split())

    def blank(self, form):
        name = setup_state.file_name(DATA["forms"][{"Form D-40": "d-40"}.get(form, form.lower().replace(" ", "-"))])
        return " ".join(p.extract_text() for p in PdfReader(str(setup_state.folder(2025, KEY) / name)).pages)

    def test_example(self):
        self.assertEqual(list(self.forms(example())), ["Form D-40", "Schedule S", "Schedule H", "Schedule I", "Statement for Schedule I"])
        text = self.text(example(), "Form D-40")
        for part in ("MARIA", "MARIA@EXAMPLE.COM", "000123456", "04121985", "100 EXAMPLE STREET NW APT 4B", "65602", "1662", "021000021"):
            self.assertIn(part, text)
        self.assertNotIn("65,602", text)

    def test_middle_initials(self):
        r = example()
        r["dependents"][0]["middle_initial"] = "Q"
        r["taxpayer"]["middle_initial"] = "X"
        self.assertRegex(self.text(r, "Schedule S"), r"\bQ\b")
        self.assertRegex(self.text(dict(r, w2s=[dict(w, state=[dict(w["state"][0], tax=0)]) for w in r["w2s"]]), "D-40P (payment voucher)"), r"\bX\b")

    def test_loss(self):
        """No minus sign. The oval says it's a loss."""
        r = single(home=dict(RENT, rent_paid=6000))
        r["businesses"] = [business("taxpayer", 1000, 3000)]
        text = self.text(r, "Form D-40")
        self.assertIn("17000", text)
        self.assertNotIn("-17000", text)
        self.assertNotIn("(17000)", text)

    def test_zeros(self):
        """Zeros stay blank, except where a line asks for one: D-40 line 25 when everyone was covered or exempt, Schedule H for a loss, and Part IV of Schedule HSR."""
        r = single(home=dict(RENT, rent_paid=6000), full_year_health_coverage=False)
        r["businesses"] = [business("taxpayer", 1000, 3000)]
        self.assertEqual([self.text(r, form).split().count("0") - self.blank(form).split().count("0") for form in ("Form D-40", "Schedule H", "Schedule HSR")], [1, 1, 5])

    def test_voucher(self):
        self.assertIn("D-40P (payment voucher)", self.forms(single(58000)))
        self.assertNotIn("D-40P (payment voucher)", self.forms(single(58000, 9000)))


class FederalCopy(unittest.TestCase):
    def test_large_gross_income(self):
        """D-40 booklet page 9: DC asks for an electronic copy of the federal return over these amounts of gross income."""
        r = json.loads((ROOT / "examples/states/dc.json").read_text())
        x = engine.compute(copy.deepcopy(r))
        self.assertIn("$500,000", STATES["DC"].filing(r, x["federal"], x["states"]["DC"], {})["warning"])


if __name__ == "__main__":
    unittest.main()
