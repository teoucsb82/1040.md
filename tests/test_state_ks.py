"""Kansas. The expected numbers were worked out by hand from the 2025 Individual Income Tax booklet (Rev. 9-26-25), its printed tax tables, and K.S.A. chapter 79, article 32."""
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
from states import FEDERAL_COPY, STATES, ks  # noqa: E402

EXAMPLE = json.loads((ROOT / "examples/states/ks.json").read_text())
DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/kansas.json").read_text())
KID = EXAMPLE["dependents"][0]


def one(wages=60000, held=2500, status="single", kansas=None, **changes):
    """One person with a job and nothing else. kansas changes answers in that section."""
    r = copy.deepcopy(EXAMPLE)
    if status != "mfj":
        del r["spouse"]
    r.update(filing_status=status, dependents=[], interest=[], retirement_income=[], itemized_deductions={})
    r["w2s"] = r["w2s"][:1]
    r["w2s"][0].update(box1=wages, box2=0, box3=min(wages, 176100), box4=round(min(wages, 176100) * .062, 2), box5=wages, box6=round(wages * .0145, 2), state=[{"state": "KS", "wages": wages, "tax": held}])
    if status == "hoh":
        r.update(dependents=[copy.deepcopy(KID)], qualifying_person="Ana Sample", paid_over_half_cost_of_home=True, unmarried_or_lived_apart=True)
    if status == "qss":
        r.update(dependents=[copy.deepcopy(KID)], spouse_death_year=2024, paid_over_half_cost_of_home=True)
    r["kansas"].update({"public_pension_contributions": {}, "college_savings": [], "teacher_supplies": {}, "owned_home": False, **copy.deepcopy(kansas or {})})
    r.update(copy.deepcopy(changes))
    return r


def pension(amount, kind="other", **more):
    return dict({"payer": "Example Plan", "owner": "taxpayer", "kind": "pension", "code": "7", "box1": amount, "box2a": amount, "rolled_over": 0, "kansas_kind": kind}, **more)


def ira(amount, kind="other", **more):
    return dict({"payer": "Example IRA", "owner": "taxpayer", "kind": "ira", "code": "7", "box1": amount, "rolled_over": 0, "nondeductible_contributions": False, "converted_to_roth": False, "kansas_kind": kind}, **more)


def run(r):
    x = engine.compute(copy.deepcopy(r))
    return x, x["states"].get("KS")


def state(r):
    x, st = run(r)
    assert st, x["state_stops"]
    return st


def lines(r):
    return state(r)["L"]


def notes(r):
    x, st = run(r)
    assert st, x["state_stops"]
    return " ".join(x["notes"])


class Tax(unittest.TestCase):
    def test_against_the_printed_table(self):
        """Pages 27 to 34, both ends of each row. Columns: single or head of household, joint."""
        for low, high, single, joint in ((0, 25, 0, 0), (26, 50, 2, 2), (51, 100, 4, 4), (10001, 10050, 521, 521), (22951, 23000, 1195, 1195), (23001, 23050, 1197, 1197), (33501, 33550, 1783, 1743), (39301, 39350, 2107, 2045),
                                         (45951, 46000, 2478, 2391), (46001, 46050, 2481, 2393), (47201, 47250, 2548, 2460), (54951, 55000, 2980, 2893), (99951, 100000, 5491, 5404)):
            for x in (low, high):
                self.assertEqual([ks.income_tax(x, s, DATA) for s in ("single", "hoh", "qss", "mfj")], [single, single, single, joint], x)

    def test_worksheet(self):
        """Page 34. 100,001 x 5.58% = 5,580.06, less 87 or 175."""
        self.assertEqual([ks.income_tax(100001, s, DATA) for s in ("single", "hoh", "qss", "mfj")], [5493, 5493, 5493, 5405])

    def test_no_income(self):
        self.assertEqual([ks.income_tax(x, "single", DATA) for x in (0, 25)], [0, 0])


class Returns(unittest.TestCase):
    def test_example(self):
        """65,500 + 102 + 24,000 = 89,602. Add 2,280 KPERS. Off: 40 Treasury + 24,000 Army + 1,200 for Ana = 25,240. Net -22,960, so 66,642.
        Itemized: 2,900 + 310 + 6,100 + 850 = 10,160, over 8,240. Exemptions 18,320 + 2 x 2,320 = 22,960. Taxable 66,642 - 33,120 = 33,522, table 1,743.
        Teacher: 250 of the 310. 1,743 - 250 = 1,493. Withheld 1,150 + 820 = 1,970. Refund 477."""
        st = state(EXAMPLE)
        want = {"1": 89602, "2": -22960, "3": 66642, "4": 10160, "5": 22960, "6": 33120, "7": 33522, "8": 1743, "12": 1743, "15": 250, "16": 1493, "18": 1493, "19": 1970, "27": 1970, "33": 477, "43": 477}
        self.assertEqual({k: v for k, v in st["L"].items() if v and k[0].isdigit()}, want)
        self.assertEqual({k: v for k, v in st["S"].items() if v}, {"A2": 2280, "A9": 2280, "A12": 40, "A14": 24000, "A16": 1200, "A26": 25240, "A27": -22960})
        self.assertEqual({k: v for k, v in st["A"].items() if v}, {"5": 2900, "6": 310, "7": 3210, "8a": 6100, "9": 6100, "10": 850, "13": 850, "14": 10160})
        self.assertEqual({k: v for k, v in st["K91"].items() if v}, {"1": 310, "2": 250, "5": 250, "6": 1743, "7": 250})
        self.assertEqual((st["refund"], st["owed"]), (477, 0))

    def test_owes(self):
        """60,000 - 3,605 - 9,160 = 47,235, table 2,548. Less 2,500."""
        st = state(one())
        self.assertEqual({k: v for k, v in st["L"].items() if v and k[0].isdigit()}, {"1": 60000, "3": 60000, "4": 3605, "5": 9160, "6": 12765, "7": 47235, "8": 2548, "12": 2548, "16": 2548, "18": 2548, "19": 2500, "27": 2500, "28": 48, "32": 48})
        self.assertEqual((st["refund"], st["owed"]), (0, 48))
        self.assertNotIn("Kansas Schedule S", st["sheets"])
        self.assertNotIn("Kansas Schedule A", st["sheets"])

    def test_over_100000(self):
        """Single: 150,000 - 12,765 = 137,235 x 5.58% = 7,657.71 - 87 = 7,570.71. Joint: 160,000 - 26,560 = 133,440 x 5.58% = 7,445.95 - 175 = 7,270.95."""
        self.assertEqual(lines(one(150000))["8"], 7571)
        self.assertEqual(lines(one(160000, status="mfj"))["8"], 7271)

    def test_head_of_household(self):
        """Exemptions 9,160 + 2,320 + 2,320 = 13,800. 30,000 - 6,180 - 13,800 = 10,020, table 521.
        Federal earned income credit for one child at 30,000 is 3,261. 17% = 554.37. 521 of it on line 17, and 33 on line 22."""
        L = lines(one(30000, 800, "hoh"))
        self.assertEqual({k: L[k] for k in ("4", "5", "7", "8", "17", "18", "22", "27", "43")}, {"4": 6180, "5": 13800, "7": 10020, "8": 521, "17": 521, "18": 0, "22": 33, "27": 833, "43": 833})
        self.assertEqual({k: v for k, v in L.items() if not k[0].isdigit() and v}, {"One": 1, "One amount": 9160, "Head amount": 2320, "Family": 1, "Family amount": 2320, "Total": 2, "Total amount": 13800})

    def test_surviving_spouse(self):
        """The booklet, page 6, checks Head of Household, but 79-32,121(b)(1) gives the extra 2,320 only to a federal head of household.
        60,000 - 6,180 - 9,160 - 2,320 = 42,340, table 2,274."""
        r = one(status="qss")
        L = lines(r)
        self.assertEqual({k: L[k] for k in ("4", "5", "7", "8")}, {"4": 6180, "5": 11480, "7": 42340, "8": 2274})
        self.assertNotIn("Head amount", state(r)["sheets"]["Form K-40"])
        self.assertIn("79-32,121", notes(r))

    def test_newborn_veteran_and_stillborn(self):
        """18,320 + 2 children 4,640 + 1 born this year 2,320 + 2 veterans 4,640 + 1 stillborn 2,320 = 32,240. The count is 2 + 2 + 1 + 2 + 1 = 8."""
        baby = dict(copy.deepcopy(KID), first="Eva", birth_date="2025-05-05", months_lived_with_you=12)
        L = lines(one(90000, status="mfj", dependents=[copy.deepcopy(KID), baby], kansas={"disabled_veterans": ["taxpayer", "spouse"], "stillborn_certificates": 1}))
        self.assertEqual({k: v for k, v in L.items() if not k[0].isdigit() and v}, {"Couple": 2, "Couple amount": 18320, "Family": 2, "Family amount": 4640, "Newborns": 1, "Newborns amount": 2320, "Stillborn": 1, "Stillborn amount": 2320,
                                                                                      "Veterans": 2, "Veterans amount": 4640, "Total": 8, "Total amount": 32240})
        self.assertEqual(L["5"], 32240)

    def test_older_or_blind(self):
        """The worksheet on page 6: single 4,455 and 5,305, joint 8,940 to 11,040, head of household 7,030."""
        def amount(status, you=False, blind=False, both=False):
            r = one(status=status)
            r["taxpayer"].update(birth_date="1961-01-01" if you else "1961-01-02", blind=blind)
            if both:
                r["spouse"].update(birth_date="1950-05-05", blind=True)
            return lines(r)["4"]
        self.assertEqual([amount("single"), amount("single", True), amount("single", True, True)], [3605, 4455, 5305])
        self.assertEqual([amount("mfj", True), amount("mfj", True, True), amount("mfj", False, True, True), amount("mfj", True, True, True)], [8940, 9640, 10340, 11040])
        self.assertEqual([amount("hoh", True), amount("qss", False, True)], [7030, 7030])

    def test_claimed_by_someone_else(self):
        """Kansas has no smaller standard deduction for them, and gives the 9,160. 20,000 - 12,765 = 7,235, table 376."""
        r = one(20000)
        r["taxpayer"].update(can_be_claimed_as_dependent=True, birth_date="2005-04-12", full_time_student=True)
        L = lines(r)
        self.assertEqual((L["4"], L["5"], L["8"]), (3605, 9160, 376))

    def test_itemizing_when_the_federal_return_does_not(self):
        """Medical 6,000 - 7.5% of 60,000 (4,500) = 1,500. 1,500 + 4,000 + 5,000 + 1,000 = 11,500. 60,000 - 11,500 - 9,160 = 39,340, table 2,107."""
        r = one(itemized_deductions={"medical_expenses": 6000, "real_estate_tax": 4000, "mortgage_interest": 5000, "mortgage_within_limits": True, "charity_cash": 1000})
        x, st = run(r)
        self.assertFalse(x["federal"]["itemized"])
        self.assertEqual({k: v for k, v in st["A"].items() if v}, {"1": 6000, "2": 60000, "3": 4500, "4": 1500, "5": 4000, "7": 4000, "8a": 5000, "9": 5000, "10": 1000, "13": 1000, "14": 11500})
        self.assertEqual((st["L"]["4"], st["L"]["8"]), (11500, 2107))
        self.assertFalse(any("You itemized" in t for t in st["fill_in"]))

    def test_no_limit_on_property_tax_and_no_income_tax(self):
        """45,000 of property tax counts whole, and the Kansas tax withheld doesn't count. Goods given away go on line 11."""
        r = one(300000, 14000, itemized_deductions={"real_estate_tax": 45000, "points_not_on_1098": 700, "mortgage_within_limits": True, "charity_noncash": 300})
        x, st = run(r)
        self.assertTrue(x["federal"]["itemized"])
        self.assertEqual({k: st["A"][k] for k in ("7", "8c", "9", "11", "13", "14")}, {"7": 45000, "8c": 700, "9": 700, "11": 300, "13": 300, "14": 46000})
        self.assertTrue(any("You itemized" in t or "itemized on your federal" in t for t in st["fill_in"]))

    def test_list_of_deductions_has_to_be_complete(self):
        with self.assertRaisesRegex(engine.InputError, "all_deductions_listed"):
            run(one(kansas={"all_deductions_listed": False}))


class Modifications(unittest.TestCase):
    def test_pensions(self):
        """All of it off for each public kind, and none for other plans and IRAs."""
        for kind in ("federal", "railroad", "kansas_public"):
            S = state(one(retirement_income=[pension(20000, kind), pension(5000)]))["S"]
            self.assertEqual((S["A14"], S["A27"]), (20000, -20000), kind)
        self.assertEqual(state(one(retirement_income=[ira(9000)]))["S"]["A27"], 0)

    def test_kpers_lump_sums(self):
        """A rollover of KPERS money comes off on line A11, and contributions taken out in cash on line A25, up to what was taxed."""
        S = state(one(retirement_income=[ira(9000, "kpers_rollover", kansas_part=7000), pension(6000, "kpers_withdrawn", kansas_part=4500)]))["S"]
        self.assertEqual((S["A11"], S["A14"], S["A25"], S["A26"]), (7000, 0, 4500, 11500))
        with self.assertRaisesRegex(engine.InputError, "kansas_part"):
            run(one(retirement_income=[ira(9000, "kpers_rollover")]))
        with self.assertRaisesRegex(engine.InputError, "more than"):
            run(one(retirement_income=[ira(9000, "kpers_rollover", kansas_part=9001)]))

    def test_federal_money_in_an_ira(self):
        """The booklet doesn't say whether it stays exempt, so it's taxed with a note."""
        r = one(retirement_income=[ira(9000, "federal_rollover")])
        self.assertEqual(lines(r)["3"], 69000)
        self.assertIn("785-368-8222", notes(r))

    def test_kind_is_needed(self):
        for x in (pension(5000, None), ira(5000, "pension")):
            with self.assertRaisesRegex(engine.InputError, "kansas_kind"):
                run(one(retirement_income=[x]))

    def test_social_security(self):
        """Single with 60,000 of wages: 85% of 20,000 = 17,000 is taxed federally, and none by Kansas. 77,000 - 17,000 = 60,000."""
        r = one(ssa_1099=[{"owner": "taxpayer", "box5": 20000, "includes_earlier_years": False}])
        r["ssa_1099"][0]["kansas_railroad"] = False
        S, L = state(r)["S"], lines(r)
        self.assertEqual((L["1"], S["A10"], S["A14"], L["3"]), (77000, 17000, 0, 60000))
        r["ssa_1099"][0]["kansas_railroad"] = True
        S = state(r)["S"]
        self.assertEqual((S["A10"], S["A14"]), (0, 17000))
        r["ssa_1099"].append({"owner": "taxpayer", "box5": 10000, "includes_earlier_years": False, "kansas_railroad": False})
        S = state(r)["S"]       # 85% of 30,000 = 25,500. Two thirds of it is railroad money
        self.assertEqual((S["A10"], S["A14"]), (8500, 17000))
        del r["ssa_1099"][0]["kansas_railroad"]
        with self.assertRaisesRegex(engine.InputError, "kansas_railroad"):
            run(r)

    def test_interest(self):
        """Other states' bonds: 300.40 - 100 + 50.20 = 250.60. Treasury interest 40 and 60 of the fund's dividends come off."""
        r = one(tax_exempt_interest=[{"payer": "A", "amount": 300.40, "kansas_exempt": 100}, {"payer": "B", "amount": 50.20, "kansas_exempt": 0}], interest=[{"payer": "T", "owner": "taxpayer", "amount": 40, "us_treasury": 40}],
                dividends=[{"payer": "F", "owner": "taxpayer", "ordinary": 500, "qualified": 0}], kansas={"us_government_dividends": 60})
        S = state(r)["S"]
        self.assertEqual((S["A1"], S["A9"], S["A12"], S["A27"]), (251, 251, 100, 151))
        del r["kansas"]["us_government_dividends"]
        with self.assertRaisesRegex(engine.InputError, "us_government_dividends"):
            run(r)

    def test_college_and_able_savings(self):
        """3,000 for each beneficiary, or 6,000 on a joint return. Two entries for one person count together."""
        def got(status, college, able=()):
            S = state(one(90000, status=status, kansas={"college_savings": [{"beneficiary": n, "amount": x} for n, x in college], "able_savings": [{"beneficiary": n, "amount": x} for n, x in able]}))["S"]
            return S["A16"], S["A21"]
        self.assertEqual(got("single", [("Ana", 2000), ("ana ", 1500), ("Leo", 500)]), (3500, 0))
        self.assertEqual(got("mfj", [("Ana", 7000), ("Leo", 5000)], [("Eva", 6500)]), (11000, 6000))
        self.assertEqual(got("hoh", [("Ana", 2000)], [("Ana", 2000)]), (2000, 1000))

    def test_shared_limit_is_explained(self):
        two = {"college_savings": [{"beneficiary": "Ana", "amount": 2000}], "able_savings": [{"beneficiary": "Ana", "amount": 2000}]}
        self.assertIn("ABLE", notes(one(kansas=two)))
        with self.assertRaisesRegex(engine.InputError, "beneficiary"):
            run(one(kansas={"college_savings": [{"amount": 5}]}))

    def test_military_bonus(self):
        self.assertEqual(state(one(kansas={"military_bonus": 5000}))["S"]["A17"], 5000)
        with self.assertRaisesRegex(engine.InputError, "military_bonus"):
            run(one(kansas={"military_bonus": 60001}))

    def test_state_refund(self):
        """A Kansas refund taxed on the federal return comes off on line A13."""
        r = one()
        x = engine.compute(copy.deepcopy(r))
        fd = dict(x["federal"], s1={"1": 412})
        S = ks.Kansas().schedule_s(r, fd, r["kansas"], fd["status"], DATA, [])
        self.assertEqual((S["A13"], S["A27"]), (412, -412))


class Credits(unittest.TestCase):
    def test_child_care(self):
        """Joint, 90,000, one child, 3,000 of care. Federal credit 20% = 600. Kansas half = 300. 90,000 - 8,240 - 20,640 = 61,120, table 3,236."""
        r = one(90000, status="mfj", dependents=[copy.deepcopy(KID)], care={"provider": "x"})
        x = engine.compute(copy.deepcopy(dict(r, care={})))
        fd = dict(x["federal"], s3={"2": 600})
        L = ks.Kansas().compute(r, fd, r["kansas"], DATA, [])["L"]
        self.assertEqual((L["8"], L["14"], L["16"]), (3236, 300, 2936))

    def test_teacher(self):
        """The credit can't be more than the tax. 13,000 - 12,765 = 235, table 12. Born in 2003, so too young for the earned income credit."""
        r = one(13000, kansas={"teacher_supplies": {"taxpayer": 400}})
        r["taxpayer"]["birth_date"] = "2003-04-12"
        st = state(r)
        self.assertEqual((st["K91"]["2"], st["K91"]["6"], st["K91"]["7"], st["L"]["15"], st["L"]["18"]), (250, 12, 12, 12, 0))
        with self.assertRaisesRegex(engine.InputError, "teacher_supplies"):
            run(one(kansas={"teacher_supplies": {"spouse": 100}}))

    def test_teacher_after_the_earned_income_credit(self):
        """K-91 line 6 is the tax after all other credits. Head of household at 30,000: tax 521, and the earned income credit of 554 takes all of it."""
        r = one(30000, 800, "hoh", kansas={"teacher_supplies": {"taxpayer": 400}})
        L = lines(r)
        self.assertEqual((L["15"], L["17"], L["22"], L["43"]), (0, 521, 33, 833))
        self.assertIn("K-91", notes(r))

    def test_two_teachers(self):
        """250 and 120."""
        K = state(one(90000, status="mfj", kansas={"teacher_supplies": {"taxpayer": 900, "spouse": 120}}))["K91"]
        self.assertEqual({k: K[k] for k in ("1", "2", "3", "4", "5", "7")}, {"1": 900, "2": 250, "3": 120, "4": 120, "5": 370, "7": 370})


class Payments(unittest.TestCase):
    def test_every_payment(self):
        """1,000.50 + 200.25 on a 1099-R = 1,200.75. Estimated 300 plus last year's 100. Extension 50."""
        L = lines(one(60000, 1000.50, retirement_income=[pension(1000, kansas_withheld=200.25)], estimated_payments={"federal": 0, "kansas": 300}, kansas={"credit_from_last_year": 100, "extension_payment": 50}))
        self.assertEqual((L["19"], L["20"], L["21"], L["27"]), (1201, 400, 50, 1651))

    def test_small_amounts(self):
        """2,548 of tax. Less than $5 too much is carried to 2026, and less than $5 too little doesn't have to be paid."""
        st = state(one(held=2552))
        self.assertEqual((st["L"]["33"], st["L"]["34"], st["L"]["43"], st["refund"], st["owed"]), (4, 4, 0, 0, 0))
        self.assertIn("less than $5", notes(one(held=2552)))
        st = state(one(held=2553))
        self.assertEqual((st["L"]["34"], st["L"]["43"], st["refund"]), (0, 5, 5))
        self.assertEqual(state(one(held=2544))["owed"], 4)
        self.assertIn("less than $5", state(one(held=2544))["pay_note"])
        self.assertEqual(state(one(held=2543))["pay_note"], "")

    def test_underpayment(self):
        """Page 9: $500 or more after withholding, and payments under 90% of 2,548 (2,293.20)."""
        self.assertIn("K-210", notes(one(held=2048)))
        self.assertNotIn("K-210", notes(one(held=2049)))
        self.assertNotIn("K-210", notes(one(held=2000, estimated_payments={"federal": 0, "kansas": 294})))
        self.assertIn("K-210", notes(one(held=2000, estimated_payments={"federal": 0, "kansas": 293})))

    def test_loss(self):
        """Income below zero: no tax, everything withheld comes back."""
        r = one(2000, 40, businesses=[], sales=[], kansas={"college_savings": [{"beneficiary": "Ana", "amount": 3000}]})
        L = lines(r)
        self.assertEqual((L["2"], L["3"], L["7"], L["8"], L["43"]), (-3000, -1000, 0, 0, 40 + L["22"]))


class Stops(unittest.TestCase):
    def test_answers(self):
        for key in ("taxed_by_another_state", "moved_to_rural_zone", "other_adjustments", "other_credits"):
            self.assertIn("KS", engine.compute(one(kansas={key: True}))["state_stops"], key)

    def test_bad_answers(self):
        for key, x in (("disabled_veterans", True), ("disabled_veterans", ["spouse"]), ("stillborn_certificates", -1), ("college_savings", 500)):
            with self.assertRaisesRegex(engine.InputError, key):
                run(one(kansas={key: x}))


class PropertyTaxRefunds(unittest.TestCase):
    """The three claims are separate from the K-40. The note names each one that could fit."""

    def claims(self, wages, born, kids=False, **kansas):
        r = one(wages, status="hoh" if kids else "single", kansas={"owned_home": True, **kansas})
        r["taxpayer"]["birth_date"] = born
        text = notes(r)
        return [c for c in ("K-40H", "K-40PT", "K-40SVR") if f"Form {c}" in text], text

    def test_which_claims(self):
        self.assertEqual(self.claims(25380, "1950-01-01")[0], ["K-40H", "K-40PT", "K-40SVR"])
        self.assertEqual(self.claims(25381, "1950-01-01")[0], ["K-40H", "K-40SVR"])
        self.assertEqual(self.claims(43390, "1950-01-01")[0], ["K-40SVR"])
        self.assertEqual(self.claims(58042, "1950-01-01")[0], [])
        self.assertEqual(self.claims(20000, "1980-01-01")[0], ["K-40H", "K-40SVR"])

    def test_deadline(self):
        text = self.claims(25380, "1950-01-01")[1]
        for words in ("April 15, 2026", "good cause", "one claim"):
            self.assertIn(words, text)
        self.assertIn("The claim was due April 15, 2026", text)

    def test_the_question(self):
        """Only asked when Kansas income is low enough for one of them."""
        r = one(58041)
        del r["kansas"]["owned_home"]
        with self.assertRaisesRegex(engine.InputError, "owned_home"):
            run(r)
        r = one(58042)
        del r["kansas"]["owned_home"]
        self.assertTrue(state(r))
        self.assertEqual(self.claims(25380, "1950-01-01", owned_home=False)[0], [])


class Paper(unittest.TestCase):
    PRIVATE = {"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654", "dependent_ssns": ["000-11-2222", "000-11-3333"], "routing": "021000021", "account": "000123456789", "account_type": "checking"}

    def text(self, r):
        x = engine.compute(copy.deepcopy(r))
        private = prepare.clean_private(copy.deepcopy(dict(self.PRIVATE, dependent_ssns=self.PRIVATE["dependent_ssns"][:len(r["dependents"])])), x["federal"]["deps"])
        pages = [" ".join(p.extract_text().split()) for p in PdfReader(BytesIO(packet.build(copy.deepcopy(r), x, private, lambda key: Path("/nowhere"), date(2026, 3, 1)))).pages]
        at = next(i for i, t in enumerate(pages) if "How to file your Kansas return" in t)
        return pages[at], " ".join(pages[at + 1:])

    def test_mailing_page(self):
        how, table = self.text(EXAMPLE)
        for words in ("785-368-8222", "WebFile", "PO Box 750260", "not a copy", "Don't staple"):
            self.assertIn(words.lower(), how.lower())
        for words in ("Married filing joint", "SAMP", "Ana Sample", "shade", "school district"):
            self.assertIn(words.lower(), table.lower())
        self.assertNotIn("000-12-3456", how + table)

    def test_it_says_to_order_the_forms_and_not_print_them(self):
        how, _ = self.text(EXAMPLE)
        self.assertNotIn("Print the forms.", how)
        self.assertRegex(how, r"Order the forms from the state.*Then write in the numbers from packet page")

    def test_paying(self):
        how, table = self.text(one())
        self.assertIn("K-40V", how)
        self.assertIn("Form K-40V", table)

    def test_federal_copy_only_with_an_address_outside_kansas(self):
        """Page 10."""
        s, r = STATES["KS"], one()
        self.assertEqual(s.forms(r, None, None, None, None), [])
        r["address"]["state"] = "MO"
        self.assertEqual(s.forms(r, None, None, None, None), [(FEDERAL_COPY, None)])


if __name__ == "__main__":
    unittest.main()
