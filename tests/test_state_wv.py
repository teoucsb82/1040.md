"""West Virginia. The expected numbers were worked out by hand from the 2025 booklet (Form IT-140, its schedules, instructions and tax table), the state's forms DV-1 and SB-1 (Rev. 07/2025) and CCGP-1 (Rev. 8-16), and W. Va. Code chapter 11, article 21."""
import copy
import json
import re
import shutil
import subprocess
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
from states import STATES, wv  # noqa: E402

EXAMPLE = json.loads((ROOT / "examples/states/wv.json").read_text())
DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/west_virginia.json").read_text())
KID = EXAMPLE["dependents"][0]
MAIN, M, RECAP, HEPTC, FTC, UT, DV, SB, SB2, CCGP, LOW = ("Form IT-140", "Schedule M", "Tax Credit Recap Schedule", "Schedule HEPTC-1", "Schedule FTC-1", "Schedule UT", "Form DV-1", "Form SB-1", "Form SB-1 for the other tax year", "Form CCGP-1", "Low-income exclusion worksheet")
HOME = {"people": 1, "disabled_veteran": False, "property_tax_paid": 1500, "senior_credit": 0, "other_owner_over_limit": False, "workers_compensation": 0, "ssi": 0, "income_of_others": 0}
QUIET = {"credit_from_last_year": 0, "called_up_pay": {}, "separation_pay": {}, "college_savings": {}, "able_savings": {}, "jumpstart_savings": {}, "long_term_care_premiums": {}, "certified_disabled": {}, "late_spouse": {}, "volunteer_firefighters": {},
         "permit_training": {}, "vehicle_tax_credit": 0, "adoption_credit": [], "small_business": [], "home": False, "use_tax": 0, "other_adjustments": False, "other_credits": False}


def one(wages=60000, held=2500, status="single", wv=None, born=None, spouse_born=None, **changes):
    """One person with a job and nothing else. wv changes answers in that section."""
    r = copy.deepcopy(EXAMPLE)
    if status != "mfj":
        del r["spouse"]
    r.update(filing_status=status, dependents=[], interest=[], retirement_income=[], itemized_deductions={})
    r["w2s"] = r["w2s"][:1]
    r["w2s"][0].update(box1=wages, box2=0, box3=min(wages, 176100), box4=round(min(wages, 176100) * .062, 2), box5=wages, box6=round(wages * .0145, 2), state=[{"state": "WV", "wages": wages, "tax": held}])
    if not wages:
        r["w2s"] = []
    if status in ("hoh", "qss"):
        r.update(dependents=[copy.deepcopy(KID)], qualifying_person="Ana Sample", paid_over_half_cost_of_home=True, unmarried_or_lived_apart=True)
    late = {}
    if status == "qss":
        r.update(spouse_death_year=2024)
        late = {"late_spouse": {"died": "2024-03-05", "was_65_or_disabled": False}}
    if born:
        r["taxpayer"]["birth_date"] = born
    if spouse_born:
        r["spouse"]["birth_date"] = spouse_born
    r["west_virginia"] = {**copy.deepcopy(QUIET), **late, **copy.deepcopy(wv or {})}
    r.update(copy.deepcopy(changes))
    return r


def pension(amount, kind="other", owner="taxpayer", **more):
    return dict({"payer": "Example Plan", "owner": owner, "kind": "pension", "code": "7", "box1": amount, "box2a": amount, "rolled_over": 0, "west_virginia_kind": kind}, **more)


def ira(amount, owner="taxpayer"):
    return {"payer": "Example IRA", "owner": owner, "kind": "ira", "code": "7", "box1": amount, "rolled_over": 0, "nondeductible_contributions": False, "converted_to_roth": False}


def ssa(amount, owner="taxpayer", railroad=False):
    return {"owner": owner, "box5": amount, "includes_earlier_years": False, "west_virginia_railroad": railroad}


def treasury(amount, owner="taxpayer", us=None):
    return {"payer": "US Treasury", "owner": owner, "amount": amount, "us_treasury": amount if us is None else us}


def bonds(amount, here=0):
    return [{"payer": "Example Bonds", "amount": amount, "private_activity": 0, "west_virginia_exempt": here}]


def shop(gross, owner="taxpayer"):
    return {"owner": owner, "what": "Example lawn care", "code": "561730", "name": "", "started_this_year": False, "cash_method": True, "materially_participates": True, "all_at_risk": True, "employees_or_equipment": False, "paid_contractors_600": False,
            "gross_receipts": gross, "returns": 0, "other_income": 0, "expenses": {}, "meals": 0, "other_expenses": []}


def run(r):
    x = engine.compute(copy.deepcopy(r))
    return x, x["states"].get("WV")


def state(r):
    x, st = run(r)
    assert st, x["state_stops"]
    return st


def lines(r, form=MAIN):
    return {k: v for k, (_, v) in state(r)["sheets"].get(form, {}).items()}


def stop(r):
    return run(r)[0]["state_stops"].get("WV", "")


def notes(r):
    return " ".join(run(r)[0]["notes"])


class Tax(unittest.TestCase):
    def test_the_booklets_example(self):
        """Page 35: taxable income of $117,635 owes $4,831.51. 2,053.50 + 4.82% of 57,635."""
        self.assertEqual(wv.income_tax(117635, DATA), 4832)

    def test_both_sides_of_each_bracket(self):
        """The table's tax is for the middle of the row."""
        for x, tax in ((0, 0), (24, 0), (25, 1), (99, 2), (100, 3), (9999, 221),         # 25 to 50: .83. 75 to 100: 1.94. 100 to 200: 3.33. 9,900 to 10,000: 9,950 x 2.22% = 220.89
                       (10000, 223), (24999, 665),              # 222 + 50 x 2.96% = 223.48. 222 + 14,950 x 2.96% = 664.52
                       (25000, 667), (39999, 1165),             # 666 + 30 x 3.33% = 667.00. 666 + 14,970 x 3.33% = 1,164.50, up
                       (40000, 1167), (59999, 2052),            # 1,165.50 + 25 x 4.44% = 1,166.61. 1,165.50 + 19,975 x 4.44% = 2,052.39
                       (60000, 2055), (99999, 3980),            # 2,053.50 + 25 x 4.82% = 2,054.71. 2,053.50 + 39,975 x 4.82% = 3,980.30
                       (100000, 3982), (100001, 3982)):         # the schedule: 2,053.50 + 40,000 x 4.82% = 3,981.50
            self.assertEqual(wv.income_tax(x, DATA), tax, x)

    def test_every_row_of_the_table(self):
        book = setup_state.folder(2025, "west_virginia") / "it140.PersonalIncomeTaxFormsAndInstructions.2025.pdf"
        if not book.exists() or not shutil.which("pdftotext"):
            self.skipTest("needs the booklet and pdftotext")
        text = subprocess.run(["pdftotext", "-layout", "-f", "38", "-l", "42", str(book), "-"], capture_output=True, check=True, text=True).stdout
        rows = sorted((int(a.replace(",", "")), int(b.replace(",", "")), int(t.replace(",", ""))) for a, b, t in re.findall(r"([\d,]+) +([\d,]+) +\$([\d,]+)", text))
        rows = [r for r in rows if 0 < r[1] - r[0] <= 100]
        self.assertEqual((len(rows), rows[0][0], rows[-1][1]), (1702, 25, 100000))
        self.assertTrue(all(a[1] == b[0] for a, b in zip(rows, rows[1:])))
        for low, high, tax in rows:
            for x in (low, high - 1):
                self.assertEqual(wv.income_tax(x, DATA), tax, x)

    def test_one_job(self):
        """60,000 - 2,000 = 58,000. 1,165.50 + 18,025 x 4.44% = 1,965.81."""
        L = lines(one())
        self.assertEqual([L.get(k) for k in ("1", "4", "e", "6", "7", "8", "10", "14", "15", "23", "24", "25", "28")], [60000, 60000, 1, 2000, 58000, 1966, 1966, 1966, 2500, 2500, None, 534, 534])
        self.assertEqual((state(one())["refund"], state(one())["owed"]), (534, 0))
        self.assertEqual((state(one(held=1000))["refund"], state(one(held=1000))["owed"]), (0, 966))

    def test_payments(self):
        r = one(held=500, wv={"credit_from_last_year": 200, "extension_payment": 100}, estimated_payments={"federal": 0, "west_virginia": 400})
        self.assertEqual((lines(r)["16"], lines(r)["23"], lines(r)["24"]), (700, 1200, 766))

    def test_neighbors(self):
        """Pay from Ohio is taxed only at home. Pay from Tennessee's neighbor list isn't on ours, so it stops."""
        r = one(held=2500)
        r["w2s"][0]["state"] = [{"state": "OH", "wages": 60000, "tax": 1500}]
        self.assertEqual(state(r)["owed"], 1966)
        self.assertIn("Ohio", notes(r))
        for code in ("KY", "MD", "PA", "VA"):
            r["w2s"][0]["state"][0]["state"] = code
            self.assertEqual(state(r)["owed"], 1966, code)
        r["w2s"][0]["state"][0]["state"] = "NC"
        self.assertIn("another state", stop(r))


class Exemptions(unittest.TestCase):
    def boxes(self, r):
        L = lines(r)
        return [L.get(k, 0) for k in ("a", "b", "c", "d", "e", "6")]

    def test_each_status(self):
        self.assertEqual(self.boxes(one()), [1, 0, 0, 0, 1, 2000])
        self.assertEqual(self.boxes(one(status="mfj")), [1, 1, 0, 0, 2, 4000])
        self.assertEqual(self.boxes(one(status="mfj", dependents=copy.deepcopy(EXAMPLE["dependents"]))), [1, 1, 2, 0, 4, 8000])
        self.assertEqual(self.boxes(one(status="hoh")), [1, 0, 1, 0, 2, 4000])
        self.assertEqual(self.boxes(one(status="qss")), [1, 0, 1, 1, 3, 6000])

    def test_surviving_spouse_gets_two_years(self):
        for died, extra in (("2024-12-31", 1), ("2023-01-01", 1), ("2022-12-31", 0)):
            for status in ("single", "hoh"):
                self.assertEqual(self.boxes(one(status=status, wv={"late_spouse": {"died": died, "was_65_or_disabled": False}}))[3], extra)
        self.assertIn("died in 2025", stop(one(wv={"late_spouse": {"died": "2025-02-01", "was_65_or_disabled": False}})))
        with self.assertRaisesRegex(engine.InputError, "late_spouse"):
            run(one(status="qss", wv={"late_spouse": {}}))
        with self.assertRaisesRegex(engine.InputError, "late_spouse"):
            run(one(status="qss", wv={"late_spouse": {"died": "2023-05-01", "was_65_or_disabled": False}}))

    def test_claimed_by_someone_else(self):
        """No exemptions at all is $500. On a joint return each spouse is looked at alone."""
        r = one(wages=20000, held=0)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(self.boxes(r), [0, 0, 0, 0, 0, 500])
        r["west_virginia"]["late_spouse"] = {"died": "2024-06-01", "was_65_or_disabled": False}
        self.assertEqual(self.boxes(r), [0, 0, 0, 1, 1, 2000])
        r = one(wages=40000, status="mfj")
        r["spouse"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(self.boxes(r), [1, 0, 0, 0, 1, 2000])
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(self.boxes(r), [0, 0, 0, 0, 0, 500])


class LowIncome(unittest.TestCase):
    def test_the_worksheet(self):
        """9,000 of pay and 800 of bank interest: the smallest of 9,800, 9,000 and 10,000."""
        r = one(wages=9000, held=100, interest=[{"payer": "Example Bank", "owner": "taxpayer", "amount": 800}])
        self.assertEqual(lines(r, LOW), {"A": 9800, "B": 9000, "C": 10000, "D": 9000})
        self.assertEqual((lines(r)["5"], lines(r)["7"], lines(r)["8"], lines(r)["28"]), (9000, 0, 0, 100))

    def test_the_limit(self):
        self.assertEqual(lines(one(wages=10000, held=0))["5"], 10000)
        self.assertNotIn("5", lines(one(wages=10001, held=0)))
        for status in ("mfj", "hoh", "qss"):
            self.assertEqual(lines(one(wages=10000, held=0, status=status))["5"], 10000)
            self.assertNotIn("5", lines(one(wages=10001, held=0, status=status)))

    def test_someone_who_can_be_claimed(self):
        """9,000 - 9,000 - 500."""
        r = one(wages=9000, held=100)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.assertEqual((lines(r)["5"], lines(r)["7"]), (9000, 0))

    def test_no_job(self):
        self.assertNotIn(LOW, state(one(wages=0, retirement_income=[ira(9000)]))["sheets"])

    def test_business(self):
        """5,000 of profit. Self-employment tax: 5,000 x .9235 = 4,618. 12.4% is 573 and 2.9% is 134, together 707, and half is 354. AGI and earned income are both 4,646."""
        r = one(wages=0, businesses=[shop(5000)], qbi_loss_carryforward=0)
        self.assertEqual(lines(r, LOW), {"A": 4646, "B": 4646, "C": 10000, "D": 4646})


class FamilyCredit(unittest.TestCase):
    def test_every_step(self):
        """Page 12, Table 1. A family of one is at 100% up to 15,650, then 90% up to 15,950, and so on. Nothing over 18,350."""
        for size, base in enumerate((15650, 21150, 26650, 32150, 37650, 43150, 48650, 54150), 1):
            self.assertEqual(wv.family_percent(base, size, DATA), 100)
            for step in range(9):
                self.assertEqual(wv.family_percent(base + 300 * step + 1, size, DATA), 90 - 10 * step)
                self.assertEqual(wv.family_percent(base + 300 * step + 300, size, DATA), 90 - 10 * step)
            self.assertEqual(wv.family_percent(base + 2701, size, DATA), 0)
        self.assertEqual(wv.family_percent(54150, 11, DATA), 100)

    def test_one_person(self):
        """16,000 is 80%. Taxable 14,000: 222 + 4,050 x 2.96% = 341.88. 80% of 342 = 273.6."""
        r = one(wages=16000, held=0)
        self.assertEqual(lines(r, FTC), {"1": 16000, "4": 16000, "5": 1, "6": 80, "7": 342, "8": 274})
        self.assertEqual((lines(r, RECAP), lines(r)["9"], lines(r)["10"]), ({"2": 274, "27": 274}, 274, 68))

    def test_income_that_isnt_taxed_counts_once(self):
        """All 700 of bond interest: 400 from elsewhere is on line 2, and 300 from West Virginia is on line 3. 15,000 + 700 = 15,700, so 90%."""
        F = lines(one(wages=15000, held=0, tax_exempt_interest=bonds(700, 300)), FTC)
        self.assertEqual([F[k] for k in ("1", "2", "3", "4", "6")], [15000, 400, 300, 15700, 90])

    def test_the_extra_exemption_isnt_family(self):
        """A widow(er) with one child is a family of two: 21,150 is the most for 100%."""
        self.assertEqual(lines(one(wages=21000, held=0, status="qss"), FTC)["5"], 2)
        self.assertEqual(lines(one(wages=21400, held=0, status="qss"), FTC)["6"], 90)
        self.assertEqual(lines(one(wages=21400, held=0, status="hoh"), FTC)["6"], 90)
        self.assertEqual(lines(one(wages=21400, held=0, status="mfj"), FTC)["6"], 90)

    def test_no_exemptions(self):
        r = one(wages=12000, held=0)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.assertNotIn(FTC, state(r)["sheets"])
        r["west_virginia"]["late_spouse"] = {"died": "2024-06-01", "was_65_or_disabled": False}
        self.assertNotIn(FTC, state(r)["sheets"])


class Subtractions(unittest.TestCase):
    def test_us_interest_and_refund(self):
        r = one(interest=[treasury(300.4)], wv={"us_government_dividends": 50}, dividends=[{"payer": "Example Fund", "owner": "taxpayer", "ordinary": 200, "qualified": 0, "capital_gain_distributions": 0}],
                state_refund={"amount": 700, "itemized_last_year": True, "deducted_income_tax_last_year": True, "unusual": False, "line_5a": 3000, "line_5d": 5000, "line_5e": 5000, "line_17": 32000, "filing_status_last_year": "single", "age_or_blind_boxes_last_year": 0})
        S = lines(r, M)
        self.assertEqual((S["29 A"], S["38 A"], S["49 A"], S["50"]), (350, 700, 1050, 1050))
        self.assertEqual(lines(r)["4"], 60000 + 300 + 200 + 700 - 1050)

    def test_pensions(self):
        for kind, line, amount in (("federal_law_enforcement", "30 A", 24000), ("police_or_fire", "31 A", 24000), ("military", "32 A", 24000), ("teachers_or_public", "33 A", 2000), ("federal", "33 A", 2000), ("railroad", "40 A", 24000)):
            S = lines(one(retirement_income=[pension(24000, kind)]), M)
            self.assertEqual((S[line], S["50"]), (amount, amount), kind)
        self.assertNotIn(M, state(one(retirement_income=[pension(24000)]))["sheets"])
        self.assertEqual(lines(one(retirement_income=[pension(24000, "federal")]), M)["33b A"], 2000)      # page 26: "Do not enter more than $2,000"

    def test_two_thousand_for_each_person(self):
        """1,500 from the teachers' plan and 900 of federal pension is 2,400, so 2,000. The spouse's 1,200 is under."""
        S = lines(one(status="mfj", retirement_income=[pension(1500, "teachers_or_public"), pension(900, "federal"), pension(1200, "federal", "spouse")]), M)
        self.assertEqual([S.get(k) for k in ("33a A", "33b A", "33 A", "33a B", "33b B", "33 B", "50")], [1500, 900, 2000, None, 1200, 1200, 3200])

    def test_social_security_all_of_it(self):
        """AGI of 50,000 exactly: 41,500 of pay and 85% of 10,000 in benefits."""
        S = lines(one(wages=41500, born="1962-05-01", ssa_1099=[ssa(10000)]), M)
        self.assertEqual([S[k] for k in ("34a A", "34b A", "34c A", "34 A")], [10000, 1500, 8500, 8500])

    def test_social_security_over_the_limit(self):
        """50,001: 65% of 8,500 is 5,525. A couple's limit is 100,000."""
        for status, wages, share in (("single", 41501, 5525), ("hoh", 41501, 5525), ("qss", 41501, 5525), ("mfj", 91500, 8500), ("mfj", 91501, 5525)):
            self.assertEqual(lines(one(wages=wages, status=status, born="1962-05-01", ssa_1099=[ssa(10000)]), M)["34 A"], share, (status, wages))

    def test_railroad_benefits(self):
        """85% of 18,000 is 15,300. Two thirds is Tier I, and all of it comes off. 65% of the other 5,100 is 3,315."""
        S = lines(one(born="1962-05-01", ssa_1099=[ssa(12000, railroad=True), ssa(6000)], retirement_income=[pension(6000, "railroad")]), M)
        self.assertEqual([S[k] for k in ("34a A", "34c A", "34 A", "40 A")], [6000, 5100, 3315, 10200 + 6000])

    def test_military_pay(self):
        S = lines(one(wv={"called_up_pay": {"taxpayer": 20000}, "separation_pay": {"taxpayer": 5000}}), M)
        self.assertEqual((S["36 A"], S["37 A"], S["50"]), (20000, 5000, 25000))
        with self.assertRaisesRegex(engine.InputError, "called_up_pay"):
            run(one(wv={"called_up_pay": {"taxpayer": 50000}, "separation_pay": {"taxpayer": 10002}}))

    def test_cents_dont_stop_it(self):
        """Two halves of 60,001 round up to 60,002."""
        self.assertEqual(lines(one(wages=60001, wv={"called_up_pay": {"taxpayer": 30000.5}, "separation_pay": {"taxpayer": 30000.5}}), M)["50"], 60002)

    def test_savings(self):
        """Only Jumpstart has a limit."""
        S = lines(one(status="mfj", wv={"college_savings": {"taxpayer": 30000}, "able_savings": {"spouse": 1000}, "jumpstart_savings": {"taxpayer": 26000, "spouse": 300}, "long_term_care_premiums": {"spouse": 900}}), M)
        self.assertEqual([S[k] for k in ("39 A", "43 B", "44 A", "44 B", "41 B", "49 A", "49 B", "50")], [30000, 1000, 25000, 300, 900, 55000, 2200, 57200])

    def test_college_savings_over_income(self):
        self.assertIn("years", notes(one(wages=20000, wv={"college_savings": {"taxpayer": 25000}})))

    def test_other_states_bonds(self):
        r = one(tax_exempt_interest=bonds(1000.5, 400))
        self.assertEqual((lines(r, M)["52"], lines(r, M)["59"], lines(r)["2"], lines(r)["4"]), (601, 601, 601, 60601))

    def test_gambling_and_the_rest_stop(self):
        for key in ("other_adjustments", "other_credits"):
            self.assertTrue(stop(one(wv={key: True})), key)


class Seniors(unittest.TestCase):
    def test_the_booklets_example(self):
        """Page 28. John: 7,000 of police pension, 4,000 IRA, 1,500 interest and 500 of savings bonds. Mary: 1,000 IRA, 10,000 pay, 1,500 and 500."""
        r = one(status="mfj", born="1956-03-01", spouse_born="1960-03-01", wages=10000, interest=[{"payer": "Example Bank", "owner": "joint", "amount": 3000}, treasury(1000, "joint")],
                retirement_income=[pension(7000, "police_or_fire"), ira(4000), ira(1000, "spouse")])
        r["w2s"][0]["owner"] = "spouse"
        self.assertEqual(lines(r)["1"], 26000)
        S = lines(r, M)
        self.assertEqual([S[k] for k in ("47c A", "47d A", "47 A", "47c B", "47d B", "47 B")], [8000, 7500, 500, 8000, 500, 7500])
        self.assertEqual((S["49 A"], S["49 B"], S["50"], lines(r)["4"]), (8000, 8000, 16000, 10000))

    def test_only_the_spouse_who_qualifies(self):
        r = one(status="mfj", born="1956-03-01", spouse_born="1965-03-01", retirement_income=[ira(3000)])
        r["w2s"][0]["owner"] = "spouse"
        S = lines(r, M)
        self.assertEqual((S["47c A"], S["47 A"], S.get("47 B")), (3000, 3000, None))

    def test_birthdays(self):
        """65 by December 31."""
        self.assertEqual(lines(one(born="1960-12-31"), M)["47 A"], 8000)
        self.assertNotIn(M, state(one(born="1961-01-02"))["sheets"])
        r = one(born="1961-01-01")
        self.assertNotIn(M, state(r)["sheets"])
        self.assertIn("January 1", notes(r))
        self.assertNotIn("January 1", notes(one(born="1961-01-02")))

    def test_disabled(self):
        self.assertEqual(lines(one(wv={"certified_disabled": {"taxpayer": "2019"}}), M)["47 A"], 8000)
        with self.assertRaisesRegex(engine.InputError, "certified_disabled"):
            run(one(wv={"certified_disabled": {"taxpayer": "2026"}}))

    def test_income_already_taken_off(self):
        """20,000 of pay, 15,000 of it while called up. Only 5,000 is left for line 47. A 529 deposit isn't income, so it doesn't lower it."""
        S = lines(one(wages=20000, born="1958-01-05", wv={"called_up_pay": {"taxpayer": 15000}, "college_savings": {"taxpayer": 4000}}), M)
        self.assertEqual((S["47c A"], S["47 A"], S["50"]), (5000, 5000, 24000))

    def test_social_security_uses_it_up(self):
        """85% of 10,000 is 8,500, more than 8,000."""
        self.assertNotIn("47 A", lines(one(wages=41500, born="1958-01-05", ssa_1099=[ssa(10000)]), M))

    def test_losses_and_deductions_count(self):
        """5,000 of IRA money and a 2,000 stock loss is 3,000."""
        r = one(wages=0, born="1958-01-05", retirement_income=[ira(5000)], sales=[{"broker": "Example Broker", "term": "long", "proceeds": 1000, "cost": 3000, "on_1099b": True, "basis_reported_to_irs": True}])
        self.assertEqual(lines(r, M)["47c A"], 3000)
        self.assertIn("all income", notes(r))

    def test_couples_need_owners(self):
        with self.assertRaisesRegex(engine.InputError, "owner"):
            run(one(status="mfj", born="1956-03-01", interest=[{"payer": "Example Bank", "amount": 3000}]))
        run(one(status="mfj", interest=[{"payer": "Example Bank", "amount": 3000}]))

    def test_the_columns_add_up(self):
        """An odd dollar of joint interest: 101 is 51 and 50."""
        S = lines(one(status="mfj", interest=[treasury(101, "joint")]), M)
        self.assertEqual((S["29 A"] + S["29 B"], S["50"]), (101, 101))


class LateSpouse(unittest.TestCase):
    def test_the_year_after(self):
        for status in ("single", "hoh", "qss"):
            S = lines(one(status=status, wv={"late_spouse": {"died": "2024-03-05", "was_65_or_disabled": True}}), M)
            self.assertEqual((S["48 A"], S["50"]), (8000, 8000))

    def test_what_lowers_it(self):
        """8,000 - 3,000 of military pension. With line 47 there's nothing left: 5,000 + 3,000 is 8,000 already."""
        late = {"late_spouse": {"died": "2024-03-05", "was_65_or_disabled": True}}
        self.assertEqual(lines(one(wv=late, retirement_income=[pension(3000, "military")]), M)["48 A"], 5000)
        S = lines(one(born="1950-01-05", wv=late, retirement_income=[pension(3000, "military")]), M)
        self.assertEqual((S["47 A"], S.get("48 A")), (5000, None))

    def test_when_it_doesnt_count(self):
        for died, old in (("2024-03-05", False), ("2023-03-05", True)):
            self.assertNotIn(M, state(one(wv={"late_spouse": {"died": died, "was_65_or_disabled": old}}))["sheets"])
        with self.assertRaisesRegex(engine.InputError, "was_65_or_disabled"):
            run(one(wv={"late_spouse": {"died": "2024-03-05"}}))


class Credits(unittest.TestCase):
    def test_child_care(self):
        """Federal: 20% of 3,000 is 600. Half is 300."""
        where = "88 Example Road, Beckley, WV 25801"
        care = {"providers": [{"name": "Example Child Care", "address": where, "care_address": where, "household_employee": False, "relative_who_cannot_count": False, "paid": 4000, "kind": "organization", "phone": "555-555-0142"}],
                "people": [{"who": "dependent 1", "expenses": 4000, "cannot_care_for_self": False}], "benefits": {"carried_in": 0, "forfeited": 0, "expenses_incurred": 4000}}
        r = one(status="hoh", care=care)
        self.assertEqual(run(r)[0]["federal"]["s3"]["2"], 600)
        self.assertEqual((lines(r, RECAP)["18"], lines(r)["9"]), (300, 300))

    def test_firefighters(self):
        self.assertEqual(lines(one(wv={"volunteer_firefighters": {"taxpayer": True}}), RECAP), {"24": 1000, "27": 1000})
        self.assertEqual(lines(one(status="mfj", wv={"volunteer_firefighters": {"taxpayer": True, "spouse": True}}), RECAP)["24"], 1877)
        self.assertNotIn(RECAP, state(one(wv={"volunteer_firefighters": {"taxpayer": False}}))["sheets"])

    def test_permit_class(self):
        """$50 each, or the cost."""
        r = one(status="mfj", wv={"permit_training": {"taxpayer": 85, "spouse": 40}})
        self.assertEqual(lines(r, CCGP), {"5 A": 85, "5 B": 40, "6 A": 85, "6 B": 40, "8 A": 50, "8 B": 40, "9": 90, "10": 1877, "11": 90})
        self.assertEqual(lines(r)["9"], 90)

    def test_credits_stop_at_the_tax(self):
        """342 of tax, 274 of Family Tax Credit, and 1,000 for a firefighter."""
        r = one(wages=16000, held=100, wv={"volunteer_firefighters": {"taxpayer": True}})
        self.assertEqual((lines(r, RECAP)["24"], lines(r)["9"], lines(r)["10"], lines(r)["28"]), (342, 616, 0, 100))

    def test_adoption(self):
        r = one(wv={"adoption_credit": [{"child": "Ana", "amount": 5000}, {"child": "Leo", "amount": 1667}]})
        self.assertEqual((lines(r)["17"], lines(r)["28"]), (6667, 6667 + 534))
        with self.assertRaisesRegex(engine.InputError, "adoption_credit"):
            run(one(wv={"adoption_credit": [{"child": "Ana", "amount": 5001}]}))
        with self.assertRaisesRegex(engine.InputError, "adoption_credit"):
            run(one(wv={"adoption_credit": [5000]}))

    def test_vehicles(self):
        L = lines(one(wv={"vehicle_tax_credit": 312.4}))
        self.assertEqual((L["21A"], L["21"], L["28"]), (312, 312, 846))

    def test_small_business(self):
        """(900 - 200) / 2 = 350. For the other year (401 - 0) / 2 = 200.50."""
        year = {"assessed_value": 60000, "paid_on_time": 900, "vehicle_credit": 200}
        r = one(businesses=[shop(20000)], qbi_loss_carryforward=0, wv={"small_business": [year, {"assessed_value": 50000, "paid_on_time": 401, "vehicle_credit": 0}]})
        self.assertEqual(lines(r, SB), {"5": 60000, "5 divided": 100000, "6": 900, "7": 200, "8": 700, "9": 350})
        self.assertEqual((lines(r, SB2)["9"], lines(r)["21C"], lines(r)["21"]), (201, 551, 551))
        r["west_virginia"]["small_business"][0]["paid_on_time"] = 0         # each year stays on its own form
        self.assertEqual((lines(r, SB), lines(r, SB2)["9"]), ({}, 201))
        for value, credit in ((600000, 350), (600001, None)):
            self.assertEqual(lines(one(businesses=[shop(20000)], qbi_loss_carryforward=0, wv={"small_business": [dict(year, assessed_value=value)]})).get("21C"), credit)
        r = one(businesses=[shop(20000)], qbi_loss_carryforward=0)
        del r["west_virginia"]["small_business"]
        with self.assertRaisesRegex(engine.InputError, "small_business"):
            run(r)
        r = one()
        del r["west_virginia"]["small_business"]
        run(r)


class Home(unittest.TestCase):
    def home(self, wages=20000, **more):
        return one(wages=wages, held=0, wv={"home": {**HOME, **more}})

    def test_homestead_credit(self):
        """4% of 20,000 is 800. 1,500 - 800 = 700."""
        self.assertEqual(lines(self.home(), HEPTC), {"1": 1500, "3": 1500, "4": 20000, "6": 20000, "7": 800, "9": 700})
        self.assertEqual(lines(self.home())["19"], 700)
        self.assertEqual(lines(self.home(property_tax_paid=1800))["19"], 1000)
        self.assertEqual(lines(self.home(property_tax_paid=1801))["19"], 1000)
        self.assertNotIn("19", lines(self.home(property_tax_paid=800)))

    def test_other_money_counts(self):
        """20,000 + 300 + 500 + 1,000 + 2,000 + 3,000 = 26,800. 4% is 1,072. The form counts the 300 of other states' interest twice, on 4a and 4b."""
        r = self.home(workers_compensation=1000, ssi=2000, income_of_others=3000, people=2)
        r["tax_exempt_interest"] = bonds(500, 200)
        H = lines(r, HEPTC)
        self.assertEqual([H[k] for k in ("4a", "4b", "4c", "4d", "4e", "5", "6", "7", "9")], [300, 500, 1000, 2000, 3000, 6800, 26800, 1072, 428])
        self.assertIn("twice", notes(r))

    def test_untaxed_social_security(self):
        """12,000 of benefits, none taxed, and 9,000 of IRA money. 4% of 21,000 is 840."""
        r = one(wages=0, born="1950-05-01", retirement_income=[ira(9000)], ssa_1099=[ssa(12000)], wv={"home": HOME})
        self.assertEqual((lines(r, HEPTC)["4d"], lines(r)["19"]), (12000, 660))

    def test_income_limits(self):
        for people, most in ((1, 46950), (2, 63450), (3, 79950), (4, 96450), (5, 112950)):
            self.assertIn("19", lines(self.home(most, people=people, property_tax_paid=6000)), people)
            self.assertNotIn("19", lines(self.home(most + 1, people=people, property_tax_paid=6000)), people)

    def test_senior_credit(self):
        """The senior credit comes off first: 1,500 - 400 - 800 = 300."""
        L = lines(self.home(senior_credit=400))
        self.assertEqual((L["18"], L["19"]), (400, 300))
        self.assertEqual(lines(self.home(23475, senior_credit=400))["18"], 400)
        L = lines(self.home(23476, senior_credit=400))
        self.assertNotIn("18", L)
        self.assertEqual(lines(self.home(31725, people=2, senior_credit=400))["18"], 400)

    def test_under_ten_dollars(self):
        """4% of 20,000 is 800."""
        self.assertNotIn("19", lines(self.home(property_tax_paid=809)))
        self.assertEqual(lines(self.home(property_tax_paid=810))["19"], 10)
        self.assertNotIn("18", lines(self.home(senior_credit=9)))

    def test_another_owner(self):
        self.assertNotIn("19", lines(self.home(other_owner_over_limit=True)))

    def test_veteran(self):
        """All three halves count, at any income, and it takes the place of the other two when it's more."""
        vet = {"disabled_veteran": {"last_year_second_half": 300, "first_half": 310, "second_half": 310.4}}
        L = lines(self.home(wages=90000, **vet))
        self.assertEqual((L["21B"], L["21"], L.get("19")), (920, 920, None))
        self.assertEqual(lines(self.home(wages=90000, **vet), DV), {"second half of last year": 300, "first half": 310, "second half": 310, "total": 920})
        L = lines(self.home(senior_credit=500, **vet))            # 500 + (1,500 - 500 - 800) = 700
        self.assertEqual((L.get("18"), L.get("19"), L["21B"]), (None, None, 920))
        L = lines(self.home(property_tax_paid=2000, **vet))       # 1,000, the most
        self.assertEqual((L["19"], L.get("21B")), (1000, None))
        self.assertIn("veteran", notes(self.home(property_tax_paid=2000, **vet)))

    def test_what_it_asks(self):
        for key in HOME:
            r = self.home()
            del r["west_virginia"]["home"][key]
            with self.assertRaisesRegex(engine.InputError, key):
                run(r)
        run(one(wages=90000, wv={"home": {"people": 1, "disabled_veteran": False}}))
        with self.assertRaisesRegex(engine.InputError, "people"):
            run(one(status="mfj", wv={"home": dict(HOME, people=1)}))


class UseTax(unittest.TestCase):
    def test_state_and_city(self):
        """6% of 1,000 is 60, and 1% of 850 is 8.50, up to 9."""
        r = one(wv={"use_tax": {"purchases": 1000, "cities": [{"city": "Beckley", "purchases": 850}]}})
        self.assertEqual(lines(r, UT), {"1": 1000, "3": 60, "4b": 850, "4d": 9, "8": 9, "9": 60, "10": 9, "11": 69})
        self.assertEqual((lines(r)["13"], lines(r)["14"]), (69, 1966 + 69))

    def test_five_cities(self):
        self.assertIn("four", stop(one(wv={"use_tax": {"purchases": 1000, "cities": [{"city": "Beckley", "purchases": 85}] * 5}})))
        with self.assertRaisesRegex(engine.InputError, "use_tax"):
            run(one(wv={"use_tax": 40}))


class Paper(unittest.TestCase):
    PRIVATE = {"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654", "dependent_ssns": ["000-11-2222", "000-11-3333"], "employer_ids": [], "routing": "021000021", "account": "000123456789", "account_type": "checking"}

    def text(self, r):
        x = engine.compute(copy.deepcopy(r))
        pdf = packet.build(r, x, prepare.clean_private(dict(self.PRIVATE), x["federal"]["deps"]), lambda key: Path("/nowhere"), date(2026, 3, 1))
        pages = [" ".join(p.extract_text().split()) for p in PdfReader(BytesIO(pdf)).pages]
        at = next(i for i, t in enumerate(pages) if "How to file your West Virginia return" in t)
        return " ".join(t for t in pages[at:] if "Do not mail this page" in t)

    def test_by_hand(self):
        t = self.text(EXAMPLE)
        for words in ("black ink", "staple", "comma", "25324-1071", "Schedule M", "original"):
            self.assertIn(words, t)
        self.assertNotIn("000-12-3456", t)
        self.assertNotIn("021000021", t)

    def test_owing(self):
        t = self.text(one(held=0))
        self.assertIn("25336-3694", t)
        self.assertIn("2025 Form IT 140", t)

    def test_the_privacy_screen_lets_the_example_through(self):
        self.assertEqual(prepare.find_private(EXAMPLE), [])

    def test_no_federal_copy(self):
        x, st = run(EXAMPLE)
        self.assertEqual(STATES["WV"].forms(EXAMPLE, x["federal"], st, {}, None), [])

    def test_boxes_and_papers(self):
        r = one(status="qss", born="1950-05-01", wages=15000, retirement_income=[pension(1000, "military")],
                wv={"certified_disabled": {"taxpayer": "2025"}, "late_spouse": {"died": "2024-03-05", "was_65_or_disabled": True}, "volunteer_firefighters": {"taxpayer": True}, "called_up_pay": {"taxpayer": 100}, "vehicle_tax_credit": 100, "college_savings": {"taxpayer": 50}})
        t = self.text(r)
        for words in ("Widow(er) with dependent child", "2024", "1950", "VFTC-1", "military orders", "MV-1", "statement", "1099-R"):
            self.assertIn(words, t)
        self.assertIn("Tax Table", t)
        self.assertIn("Rate Schedule", self.text(one(wages=150000)))
        self.assertIn("Schedule H", self.text(one(wv={"certified_disabled": {"taxpayer": "2025"}})))
        self.assertNotIn("Schedule H,", self.text(one(wv={"certified_disabled": {"taxpayer": "2019"}})))

    def test_a_tiny_refund(self):
        self.assertIn("signed", self.text(one(held=1968)))


class Example(unittest.TestCase):
    def test_the_whole_thing(self):
        """65,500 of pay, 24,000 of retired pay and 102 of interest is 89,602. Off: 40 of US interest, the 24,000, and 1,200 to SMART529. 64,362 - 8,000 = 56,362.
        1,165.50 + (56,375 - 40,000) x 4.44% = 1,892.55. Withheld 1,850, and 312 for the vehicles."""
        L = lines(EXAMPLE)
        self.assertEqual([L.get(k) for k in ("1", "3", "4", "6", "7", "8", "15", "21A", "23", "28")], [89602, 25240, 64362, 8000, 56362, 1893, 1850, 312, 2162, 269])


class Extension(unittest.TestCase):
    def test_federal_extension(self):
        """It has to be on the return, even when nothing was paid with it."""
        for yes in (False, True):
            r = json.loads((ROOT / "examples/states/wv.json").read_text())
            r["west_virginia"]["federal_extension"] = yes
            x = engine.compute(copy.deepcopy(r))
            st = x["states"]["WV"]
            paper = STATES["WV"].filing(r, x["federal"], st, {})
            self.assertEqual(("10/15/2026" in str(paper["fill_in"]), "Form 4868" in str(paper["attach"])), (yes, yes))


if __name__ == "__main__":
    unittest.main()
