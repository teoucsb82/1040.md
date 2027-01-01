"""New Mexico. The expected numbers were worked out by hand from the 2025 PIT-1, PIT-ADJ and PIT-RC instructions and the printed tax rate table (pages T-1 to T-7)."""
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
from states import FEDERAL_COPY, STATES, nm  # noqa: E402

EXAMPLE = json.loads((ROOT / "examples/states/nm.json").read_text())
DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/new_mexico.json").read_text())
KID = EXAMPLE["dependents"][0]


def kid(name, born, **more):
    return dict(copy.deepcopy(KID), first=name, birth_date=born, **more)


def one(wages=60000, held=2500, status="single", nm=None, **changes):
    """One person with a job and nothing else. nm changes answers in that section."""
    r = copy.deepcopy(EXAMPLE)
    if status != "mfj":
        del r["spouse"]
    r.update(filing_status=status, dependents=[], interest=[], retirement_income=[], itemized_deductions={})
    r["w2s"] = r["w2s"][:1] if wages else []
    if wages:
        r["w2s"][0].update(box1=wages, box2=0, box3=min(wages, 176100), box4=round(min(wages, 176100) * .062, 2), box5=wages, box6=round(wages * .0145, 2), state=[{"state": "NM", "wages": wages, "tax": held}])
    if status == "hoh":
        r.update(dependents=[copy.deepcopy(KID)], qualifying_person="Ana Sample", paid_over_half_cost_of_home=True, unmarried_or_lived_apart=True)
    if status == "qss":
        r.update(dependents=[copy.deepcopy(KID)], spouse_death_year=2024, paid_over_half_cost_of_home=True)
    r["new_mexico"].update({"college_savings": 0, "teacher_supplies": {}, "home": {}, "day_care": [], "medical_costs": 0, **copy.deepcopy(nm or {})})
    r.update(copy.deepcopy(changes))
    return r


def born(r, taxpayer=None, spouse=None):
    for who, x in (("taxpayer", taxpayer), ("spouse", spouse)):
        if x:
            r[who]["birth_date"] = x
    return r


def pension(amount, kind="other", **more):
    return dict({"payer": "Example Plan", "owner": "taxpayer", "kind": "pension", "code": "7", "box1": amount, "box2a": amount, "rolled_over": 0, "new_mexico_kind": kind}, **more)


def benefits(amount, railroad=False, **more):
    return dict({"owner": "taxpayer", "box5": amount, "includes_earlier_years": False, "new_mexico_railroad": railroad}, **more)


def run(r):
    x = engine.compute(copy.deepcopy(r))
    return x, x["states"].get("NM")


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


def stops(r):
    return engine.compute(copy.deepcopy(r))["state_stops"].get("NM", "")


def used(sheet):
    return {k: v for k, v in sheet.items() if v}


class Tax(unittest.TestCase):
    def test_against_the_printed_table(self):
        """Both ends of rows on pages T-1 to T-6. Columns: single, joint and surviving spouse, head of household."""
        for low, high, single, joint in ((1, 60, 0, 0), (61, 100, 1, 1), (101, 200, 2, 2), (5401, 5500, 82, 82), (5501, 5600, 84, 83), (8001, 8100, 164, 122), (25301, 25400, 815, 679),
                                         (87901, 88000, 3768, 3523), (88301, 88400, 3787, 3541), (95401, 95500, 4135, 3875), (99901, 100000, 4356, 4087)):
            for x in (low, high):
                self.assertEqual([nm.income_tax(x, s, DATA) for s in ("single", "mfj", "qss", "hoh")], [single, joint, joint, joint], x)
        self.assertEqual(nm.income_tax(0, "single", DATA), 0)

    def test_over_the_table(self):
        """Page T-7. Single 250,000: 9,746 + 5.9% x 40,000 = 12,106. At 210,000: 4,356 + 4.9% x 110,000 = 9,746. Joint 320,000: 14,622 + 5.9% x 5,000 = 14,917."""
        self.assertEqual([nm.income_tax(x, "single", DATA) for x in (100001, 210000, 250000)], [4356, 9746, 12106])
        self.assertEqual([[nm.income_tax(x, s, DATA) for s in ("mfj", "qss", "hoh")] for x in (110000, 315000, 320000)], [[4577] * 3, [14622] * 3, [14917] * 3])


class Returns(unittest.TestCase):
    def test_example(self):
        """65,500 + 102 + 24,000 = 89,602. Off: 31,500, one of two children 4,000, and 40 Treasury + 1,200 college + 24,000 Army + 310 supplies = 25,550. Taxable 28,552, table 817.
        Child credit: 106 x 2 = 212. Withheld 1,150 + 820 = 1,970. Refund 212 + 1,970 - 817 = 1,365."""
        st = state(EXAMPLE)
        self.assertEqual(used(st["L"]), {"5": 4, "9": 89602, "12": 31500, "13": 4000, "15": 25550, "17": 28552, "18": 817, "22": 817, "23": 817, "24": 212, "27": 1970, "32": 2182, "39": 1365, "42": 1365})
        self.assertEqual(used(st["J"]), {"9": 40, "15": 1200, "24": 24000, "27": 310, "28": 25550})
        self.assertEqual(used(st["R"]), {"1": 4, "2b": 4, "2d": 4, "2g": 4, "3": 4, "4": 65500, "5": 24000, "11": 102, "12": 89602, "13": 89602, "13a": 4, "25": 212, "26": 212})
        self.assertEqual((st["refund"], st["owed"]), (1365, 0))

    def test_owes(self):
        """60,000 - 15,750 = 44,250. Table: 1,165.50 + 4.7% x (44,250 - 33,500 = 10,750) = 1,670.75. Less 1,500."""
        st = state(one(held=1500))
        self.assertEqual(used(st["L"]), {"5": 1, "9": 60000, "12": 15750, "17": 44250, "18": 1671, "22": 1671, "23": 1671, "27": 1500, "32": 1500, "33": 171, "38": 171})
        self.assertEqual((st["refund"], st["owed"]), (0, 171))
        self.assertEqual(set(st["sheets"]), {"Form PIT-1", "Form PIT-PV"})

    def test_certain_dependents(self):
        """4,000 for every dependent after the first, for joint and head of household only."""
        two = [kid("Ana", "2015-02-01"), kid("Eva", "2016-02-01"), kid("Leo", "2017-02-01")]
        self.assertEqual([lines(one(60000, status=s, dependents=two))["13"] for s in ("mfj", "hoh", "qss")], [8000, 8000, 0])
        self.assertEqual(lines(one(60000, status="hoh"))["13"], 0)

    def test_low_and_middle_income(self):
        """Single 25,000: 2,500 - 15% x 5,000 = 1,750. Joint 40,000 with one child: (2,500 - 10% x 10,000) x 3 = 4,500. Nothing over the limits."""
        self.assertEqual([lines(one(w))["14"] for w in (20000, 25000, 36660, 36667, 36668)], [2500, 1750, 1, 0, 0])
        self.assertEqual([lines(one(40000, status=s, dependents=[KID]))["14"] for s in ("mfj", "hoh", "qss")], [4500, 3000, 3000])
        self.assertEqual([lines(one(w, status="mfj"))["14"] for w in (30000, 54990, 55000, 55001)], [5000, 2, 0, 0])

    def test_rounds_the_exemption_once(self):
        """Joint 30,007 with two people: (2,500 - 0.70) x 2 = 4,998.60, so 4,999. Rounding first would give 4,998."""
        self.assertEqual(lines(one(30007, status="mfj"))["14"], 4999)

    def test_can_be_claimed(self):
        """Nobody counts who can be claimed, even if nobody claims them. On a joint return the other spouse still does."""
        r = one(20000)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.assertEqual((lines(r)["5"], lines(r)["14"], lines(r)["24"]), (0, 0, 0))
        r = one(20000, status="mfj")
        r["spouse"]["can_be_claimed_as_dependent"] = True
        self.assertEqual((lines(r)["5"], lines(r)["14"]), (1, 2500))

    def test_itemized(self):
        """Page PIT-1-24. State income tax 4,000 and property tax 5,000: 5d and 5e are 9,000. 4,000 / 9,000 = .4444 x 9,000 = 3,999.60, so 4,000.
        Itemized 9,000 + 12,000 = 21,000, which is 5,250 over 15,750. The smaller is 4,000."""
        x = {"mortgage_interest": 12000, "mortgage_within_limits": True, "real_estate_tax": 5000}
        L = lines(one(100000, 4000, itemized_deductions=x))
        self.assertEqual((L["10"], L["12"], L["17"]), (4000, 21000, 83000))
        x["mortgage_interest"] = 8000       # 17,000 is only 1,250 over
        L = lines(one(100000, 4000, itemized_deductions=x))
        self.assertEqual((L["10"], L["12"], L["17"]), (1250, 17000, 84250))

    def test_itemized_over_the_federal_limit(self):
        """15,000 and 35,000 are 50,000, and the federal limit is 40,000. 15,000 / 50,000 = .3 x 40,000 = 12,000."""
        L = lines(one(300000, 15000, itemized_deductions={"real_estate_tax": 35000}))
        self.assertEqual((L["10"], L["12"]), (12000, 40000))

    def test_below_zero(self):
        """A stock loss of 3,000 and no pay: income is -3,000. No tax. The first rows of the tables still apply: child credit 637, rebate for two people 298."""
        loss = {"broker": "Example", "term": "long", "proceeds": 1000, "cost": 9000, "on_1099b": True, "basis_reported_to_irs": True}
        st = state(one(0, status="hoh", sales=[loss]))
        self.assertEqual({k: st["L"][k] for k in ("9", "17", "18", "24", "42")}, {"9": -3000, "17": 0, "18": 0, "24": 935, "42": 935})
        self.assertEqual((st["R"]["12"], st["R"]["14"], st["R"]["25"]), (0, 298, 637))


class Adjustments(unittest.TestCase):
    def test_bonds(self):
        """All tax-exempt interest goes on, and New Mexico's comes off, with US interest and the fund's part."""
        r = one(tax_exempt_interest=[{"payer": "Example Bonds", "amount": 900.4, "private_activity": 0, "new_mexico_exempt": 300.2}, {"payer": "Other", "amount": 100.3, "private_activity": 0, "new_mexico_exempt": 0}],
                interest=[{"payer": "US Treasury bills", "owner": "taxpayer", "amount": 50, "us_treasury": 50}],
                dividends=[{"payer": "Fund", "owner": "taxpayer", "ordinary": 200, "qualified": 0, "capital_gain_distributions": 0}], nm={"us_government_dividends": 80, "taxed_new_mexico_bonds": 45})
        J = state(r)["J"]
        self.assertEqual({k: J[k] for k in ("1", "6", "7", "9", "28")}, {"1": 1001, "6": 1001, "7": 345, "9": 130, "28": 475})
        self.assertEqual(lines(r)["11"], 1001)
        del r["new_mexico"]["us_government_dividends"]
        with self.assertRaisesRegex(engine.InputError, "us_government_dividends"):
            run(r)

    def test_older_or_blind(self):
        """The two examples on page ADJ-4: joint, both 65, income 35,000 is 12,000. One is 65 and the other blind, income 28,000, is 16,000."""
        both = {"away_over_six_months": [], "home": {}}
        self.assertEqual(state(born(one(35000, status="mfj", nm=both), "1960-01-01", "1959-01-01"))["J"]["13"], 12000)
        r = born(one(28000, status="mfj", nm=both), "1960-01-01")
        r["spouse"]["blind"] = True
        self.assertEqual(state(r)["J"]["13"], 16000)
        r["taxpayer"]["blind"] = True       # not twice for one person
        self.assertEqual(state(r)["J"]["13"], 16000)

    def test_older_table_edges(self):
        for income, single, joint in ((18000, 8000, 8000), (18001, 7000, 8000), (28500, 1000, 8000), (28501, 0, 8000), (30001, 0, 7000), (51000, 0, 1000), (51001, 0, 0)):
            self.assertEqual([nm.older_exemption(income, s, DATA) for s in ("single", "mfj", "hoh", "qss")], [single, joint, joint, joint], income)

    def test_born_on_january_1(self):
        """Born January 1, 1961: 65 for federal tax, and New Mexico follows it. A day later isn't."""
        self.assertEqual([state(born(one(18000), b))["J"].get("13", 0) for b in ("1961-01-01", "1961-01-02")], [8000, 0])

    def test_social_security(self):
        """Exempt up to 100,000 for one person and 150,000 for the rest. Box 5 is 20,000, and 85% is taxed: 17,000."""
        def got(wages, status="single"):
            return state(born(one(wages, status=status, ssa_1099=[benefits(20000)]), "1955-01-01"))["J"]["25"]
        self.assertEqual([got(83000), got(83001)], [17000, 0])
        self.assertEqual([got(133000, s) for s in ("mfj", "hoh", "qss")], [17000] * 3)
        self.assertEqual([got(133001, s) for s in ("mfj", "hoh", "qss")], [0] * 3)

    def test_railroad(self):
        """No income limit. A quarter of the benefits is railroad: 85% of 20,000 is 17,000, so 4,250. The railroad pension is on the same line."""
        J = state(born(one(200000, ssa_1099=[benefits(15000), benefits(5000, True)], retirement_income=[pension(7000, "railroad")]), "1955-01-01"))["J"]
        self.assertEqual((J["10"], J["25"]), (11250, 0))
        self.assertIn("RRB", " ".join(" ".join(x) for x in STATES["NM"].attachments({"J": J, "R": {}})))

    def test_military_retirement(self):
        """30,000 for each person, not for each payer."""
        r = one(status="mfj", retirement_income=[pension(25000, "military"), pension(10000, "military"), pension(12000, "military", owner="spouse"), pension(9000)])
        self.assertEqual(state(r)["J"]["24"], 42000)

    def test_active_duty(self):
        self.assertEqual(state(one(nm={"active_duty_pay": {"taxpayer": 20000}}))["J"]["17"], 20000)
        with self.assertRaisesRegex(engine.InputError, "active_duty_pay"):
            run(one(nm={"active_duty_pay": {"taxpayer": 60001}}))

    def test_tribal_income(self):
        """Line 11, and it still counts for the rebates. All exemptions together can't be more than the income: 20,000 and 500 of supplies, so 19,500."""
        r = one(20000, 0, nm={"tribal_income": {"taxpayer": {"nation": "Example Pueblo", "amount": 20000}}})
        st = state(r)
        self.assertEqual((st["J"]["11"], st["L"]["17"], st["R"]["12"]), (20000, 0, 20000))
        r["new_mexico"]["teacher_supplies"] = {"taxpayer": 500}
        st = state(r)
        self.assertEqual((st["J"]["11"], st["J"]["27"], st["J"]["28"]), (19500, 500, 20000))
        r["new_mexico"]["tribal_income"]["taxpayer"].pop("nation")
        with self.assertRaisesRegex(engine.InputError, "nation"):
            run(r)

    def test_age_100(self):
        """Everything one person has is exempt. A married person's half of community income isn't worked out here."""
        st = state(born(one(0, retirement_income=[pension(70000)], tax_exempt_interest=[{"payer": "Example Bonds", "amount": 500, "private_activity": 0, "new_mexico_exempt": 0}]), "1925-12-31"))
        self.assertEqual((st["J"]["12"], st["J"]["28"], st["L"]["17"]), (70500, 70500, 0))
        self.assertEqual(st["J"].get("13", 0), 0)
        self.assertGreater(lines(born(one(0, retirement_income=[pension(70000)]), "1926-01-01"))["17"], 0)
        self.assertIn("100", stops(born(one(status="mfj"), "1925-12-31")))

    def test_capital_gains(self):
        """Up to 2,500 of long-term gain. Short-term losses come off first, and short-term gains don't count."""
        def sale(term, gain):
            return {"broker": "Example", "term": term, "proceeds": 20000 + gain, "cost": 20000, "on_1099b": True, "basis_reported_to_irs": True}

        def got(*sales, **answers):
            return state(one(sales=[sale(*s) for s in sales], nm=answers))["J"].get("16", 0)
        self.assertEqual([got(("long", 1800)), got(("long", 6000)), got(("short", 5000)), got(("long", 3000), ("short", -1000)), got(("long", -3000), ("short", 5000)), got(("long", 900), ("short", 5000))], [1800, 2500, 0, 2000, 0, 900])
        self.assertEqual(got(("long", 6250)), 2500)         # 40% of 6,250 is 2,500, so there's nothing to ask
        with self.assertRaisesRegex(engine.InputError, "business_sale_gain"):
            got(("long", 6251))
        self.assertEqual([got(("long", 20000), business_sale_gain=x) for x in (0, 10000, 20000)], [2500, 4000, 8000])
        with self.assertRaisesRegex(engine.InputError, "business_sale_gain"):
            got(("long", 20000), business_sale_gain=20001)

    def test_fund_distributions_are_long_term(self):
        r = one(dividends=[{"payer": "Fund", "owner": "taxpayer", "ordinary": 0, "qualified": 0, "capital_gain_distributions": 700}], nm={"us_government_dividends": 0})
        self.assertEqual(state(r)["J"]["16"], 700)

    def test_teachers(self):
        """1,000 each."""
        self.assertEqual(state(one(status="mfj", nm={"teacher_supplies": {"taxpayer": 1500, "spouse": 200}}))["J"]["27"], 1200)

    def test_organ_donation(self):
        self.assertEqual(state(one(nm={"organ_donation_costs": 12000}))["J"]["19"], 10000)

    def test_medical_costs(self):
        """28,000 or more at 65: 3,000 off on line 18 and 2,800 on PIT-RC line 23. A cent less gives nothing."""
        def got(x, claimed=False):
            r = born(one(nm={"medical_costs": x}), "1955-01-01")
            r["taxpayer"]["can_be_claimed_as_dependent"] = claimed
            st = state(r)
            return st["J"].get("18", 0), st["R"].get("23", 0)
        self.assertEqual([got(28000), got(27999.99), got(28000, True)], [(3000, 2800), (0, 0), (3000, 0)])
        r = born(one(), "1955-01-01")
        del r["new_mexico"]["medical_costs"]
        with self.assertRaisesRegex(engine.InputError, "medical_costs"):
            run(r)

    def test_state_refund(self):
        r = one(state_refund={"amount": 700, "itemized_last_year": True, "deducted_income_tax_last_year": True, "unusual": False, "line_5a": 3000, "line_5d": 5000, "line_5e": 5000, "line_17": 32000, "filing_status_last_year": "single", "age_or_blind_boxes_last_year": 0})
        x, st = run(r)
        self.assertEqual((x["federal"]["s1"]["1"], st["J"]["21"]), (700, 700))


class Rebates(unittest.TestCase):
    def rebates(self, *a, **k):
        return state(one(*a, **k))["R"]

    def test_low_income(self):
        """Table 1 on page RC-5: single 10,000 is 195, 10,001 is 166, 36,000 is 17. Joint with one child at 20,000: 160."""
        self.assertEqual([self.rebates(w, 0)["14"] for w in (10000, 10001, 36000)], [195, 166, 17])
        self.assertEqual(state(one(36001, 0))["R"], {})
        self.assertEqual(self.rebates(20000, 0, "mfj", dependents=[KID])["14"], 160)

    def test_extra_exemptions(self):
        """Joint, both 65, one blind: 2 + 1 + 2 + 2 = 7, so the last column. 12,000: 551."""
        r = born(one(12000, 0, "mfj"), "1955-01-01", "1955-01-01")
        r["spouse"]["blind"] = True
        R = state(r)["R"]
        self.assertEqual({k: R[k] for k in ("1", "2b", "2c", "2d", "2e", "2f", "2g", "3", "14")}, {"1": 2, "2b": 2, "2c": 1, "2d": 3, "2e": 2, "2f": 2, "2g": 7, "3": 7, "14": 551})

    def test_who_does_not_qualify(self):
        """The first example on page RC-3, with two children: 4 less the spouse who was away is 3. If both were away, nobody counts."""
        two = [kid("Ana", "2015-02-01"), kid("Eva", "2016-02-01")]
        R = self.rebates(20000, 0, "mfj", dependents=two, nm={"away_over_six_months": ["spouse"]})
        self.assertEqual((R["1"], R["2a"], R["2b"], R["14"]), (4, 1, 3, 160))
        R = self.rebates(20000, 0, "mfj", dependents=two, nm={"away_over_six_months": ["spouse"], "inmate_over_six_months": ["taxpayer"]})
        self.assertEqual((R["2a"], R["2b"], R.get("14", 0), R["25"]), (4, 0, 0, 1274))
        R = self.rebates(20000, 0, "mfj", dependents=two, nm={"dependents_outside_new_mexico": ["Eva"]})
        self.assertEqual((R["2a"], R["3"], R["14"]), (1, 3, 160))

    def test_an_inmate_gets_none(self):
        r = one(20000, 0, "hoh", nm={"inmate_over_six_months": ["taxpayer"]})
        self.assertEqual((lines(r)["24"], state(r)["R"]), (0, {}))
        self.assertIn("inmate", notes(r))

    def test_no_extra_exemptions_for_the_spouse_who_was_away(self):
        r = born(one(12000, 0, "mfj", nm={"away_over_six_months": ["spouse"]}), "1955-01-01", "1955-01-01")
        self.assertEqual((state(r)["R"]["3"], state(r)["R"]["14"]), (3, 270))
        self.assertIn("extra exemptions", notes(r))

    def test_modified_gross_income(self):
        """Losses never lower it. Pay 9,000, a pension of 5,000 with 2,000 taxed, gains of 1,000 (the loss of 4,000 doesn't count), 300 of interest, 200 of it tax-exempt, Social Security of 6,000 and gifts of 500."""
        def sale(gain):
            return {"broker": "Example", "term": "long", "proceeds": 20000 + gain, "cost": 20000, "on_1099b": True, "basis_reported_to_irs": True}
        r = one(9000, 0, retirement_income=[pension(5000, box2a=2000)], sales=[sale(1000), sale(-4000)], interest=[{"payer": "Bank", "owner": "taxpayer", "amount": 100}],
                tax_exempt_interest=[{"payer": "Example Bonds", "amount": 200, "private_activity": 0, "new_mexico_exempt": 200}], ssa_1099=[benefits(6000)], nm={"other_income": {"gifts": 500, "public_assistance": 900}})
        R = state(r)["R"]
        self.assertEqual({k: R[k] for k in ("4", "5", "7", "9", "10", "11", "12")}, {"4": 9000, "5": 11000, "7": 900, "9": 1000, "10": 500, "11": 300, "12": 22700})
        r["new_mexico"]["other_income"] = {"lottery": 5}
        with self.assertRaisesRegex(engine.InputError, "other_income"):
            run(r)

    def test_a_rollover_is_not_income(self):
        self.assertEqual(self.rebates(9000, 0, retirement_income=[pension(5000, code="G", box2a=0), pension(4000, rolled_over=4000)])["12"], 9000)

    def test_property_tax_at_65(self):
        """15,500 of income: 180 is expected. Tax 300 and rent 2,000 x 6% = 120: 420 - 180 = 240. The most is 250."""
        home = {"county": "Taos", "property_tax": 300, "rent": 2000, "government_paid_rent": False}
        R = state(born(one(15500, 0, nm={"home": home}), "1955-01-01"))["R"]
        self.assertEqual({k: R[k] for k in ("15", "16a", "16c", "17a", "17b", "17c")}, {"15": 300, "16a": 2000, "16c": 120, "17a": 420, "17b": 180, "17c": 240})
        self.assertNotIn("18c", used(R))
        self.assertEqual(state(born(one(15500, 0, nm={"home": dict(home, rent=9000)}), "1955-01-01"))["R"]["17c"], 250)
        self.assertEqual(state(born(one(16001, 0, nm={"home": home}), "1955-01-01"))["R"].get("17c", 0), 0)
        self.assertEqual(state(one(15500, 0, nm={"home": home}))["R"].get("17c", 0), 0)

    def test_property_tax_in_four_counties(self):
        """The example on page RC-7: 800 x 45% = 360 at 19,000 of income, so 350. Any age, and with the rebate for people 65 or older."""
        home = {"county": "Do\u00f1a Ana County", "property_tax": 800, "rent": 0, "government_paid_rent": False}
        R = self.rebates(19000, 0, nm={"home": home})
        self.assertEqual((R["18a"], R["18b"], R["18c"]), (800, "45", 350))
        self.assertEqual(self.rebates(24000, 0, nm={"home": dict(home, property_tax=500)})["18c"], 175)
        self.assertEqual(self.rebates(24001, 0, nm={"home": home}).get("18c", 0), 0)
        R = state(born(one(15000, 0, nm={"home": dict(home, property_tax=400)}), "1955-01-01"))["R"]
        self.assertEqual((R["17c"], R["18c"]), (250, 220))
        with self.assertRaisesRegex(engine.InputError, "county"):
            run(one(19000, 0, nm={"home": dict(home, county="")}))

    def test_the_home_question(self):
        r = one(24000, 0)
        del r["new_mexico"]["home"]
        with self.assertRaisesRegex(engine.InputError, "home"):
            run(r)
        r = one(24001, 0)
        del r["new_mexico"]["home"]
        self.assertTrue(state(r))

    def test_day_care(self):
        """The examples on page RC-9: 100 days at $7 and 50 at $10 is 280 + 160 = 440. Three children with 200 days at $10 is 1,200."""
        R = self.rebates(25000, 0, "hoh", nm={"day_care": [{"child": "Ana", "days": 100, "paid_per_day": 7}, {"child": "Ana", "days": 50, "paid_per_day": 10}]})
        self.assertEqual((R["19"], R["20"], R["22"]), (440, 1, 440))
        three = [kid("Ana", "2015-02-01"), kid("Eva", "2016-02-01"), kid("Leo", "2017-02-01")]
        st = state(one(25000, 0, "hoh", dependents=three, nm={"day_care": [{"child": n, "days": 200, "paid_per_day": 10} for n in ("Ana", "Eva", "Leo")]}))
        self.assertEqual((st["R"]["19"], st["R"]["20"], st["R"]["22"]), (1200, 3, 1200))
        self.assertEqual(st["W"], {"1C": 200, "1D": "8", "1E": 1600, "1G": 480, "2C": 200, "2D": "8", "2E": 1600, "2G": 480, "3C": 200, "3D": "8", "3E": 1600, "3G": 480, "Total": 1440})

    def test_day_care_for_one_child_has_one_limit(self):
        """200 days at $10 is 640, so 480. Another 100 days at $5 would be 200, and the child is already at the limit."""
        st = state(one(25000, 0, "hoh", nm={"day_care": [{"child": "Ana", "days": 200, "paid_per_day": 10}, {"child": "Ana", "days": 100, "paid_per_day": 5}]}))
        self.assertEqual((st["R"]["19"], st["W"]["1G"], st["W"]["2G"]), (480, 480, 0))

    def test_day_care_less_the_federal_credit(self):
        r = one(25000, 0, "hoh", nm={"day_care": [{"child": "Ana", "days": 100, "paid_per_day": 7.5}]})
        x = engine.compute(copy.deepcopy(r))
        for federal, left in ((120, 180), (900, 0)):
            fd = dict(x["federal"], s3={"2": federal})
            R = nm.NewMexico().compute(r, fd, r["new_mexico"], DATA, [])["R"]
            self.assertEqual((R["19"], R["21"], R["22"]), (300, federal, left))

    def test_day_care_answers(self):
        for bad in ([{"child": "Bo", "days": 5, "paid_per_day": 5}], [{"child": "Ana", "days": 367, "paid_per_day": 5}], [{"child": "Ana", "days": 5}], None):
            with self.assertRaisesRegex(engine.InputError, "day_care"):
                run(one(25000, 0, "hoh", nm={"day_care": bad}))
        old = [kid("Ana", "2010-12-31")]      # 15 at the end of the year, so nobody asks
        self.assertTrue(state(one(25000, 0, "hoh", dependents=old, nm={"day_care": None})))
        self.assertTrue(state(one(30161, 0, "hoh", nm={"day_care": None})))

    def test_child_credit(self):
        """Table 4 on page RC-10, by federal income."""
        for income, each in ((25000, 637), (25001, 424), (50001, 212), (75001, 106), (100001, 79), (200001, 53), (350000, 53), (350001, 26)):
            self.assertEqual([state(one(income, status=s, dependents=[KID]))["R"]["25"] for s in ("mfj", "hoh", "qss")], [each] * 3, income)

    def test_a_parent_is_not_a_qualifying_child(self):
        parent = kid("Rosa", "1950-02-01", relationship="Parent", qualifying_child=False)
        self.assertEqual(state(one(40000, dependents=[parent]))["R"].get("25", 0), 0)

    def test_adopted_child(self):
        self.assertEqual(self.rebates(60000, 0, "hoh", nm={"special_needs_adopted": ["Ana"]})["24"], 1500)
        with self.assertRaisesRegex(engine.InputError, "special_needs_adopted"):
            run(one(60000, 0, "hoh", nm={"special_needs_adopted": ["Bo"]}))


class WorkingFamilies(unittest.TestCase):
    def test_a_quarter_of_the_federal_credit(self):
        """Head of household, one child, 30,000. Federal 4,328 - 15.98% x (30,025 - 23,350) = 3,261.34. A quarter of 3,261 is 815.25."""
        L = lines(one(30000, 0, "hoh"))
        self.assertEqual((L["25a"], L["25"], L.get("25b")), (3261, 815, None))

    def test_18_to_24(self):
        """12,000 of pay at 22: 649 - 7.65% x (12,025 - 10,620) = 541.52. A quarter of 542 is 135.50."""
        for b, want in (("2003-04-12", (542, 136)), ("2008-01-01", (542, 136)), ("2008-01-02", (0, 0)), ("2001-01-02", (542, 136))):
            x, st = run(born(one(12000, 0), b))
            self.assertEqual((x["federal"]["f1040"]["27a"], st["L"].get("25a", 0), st["L"].get("25", 0)), (0, *want), b)
        self.assertIn("25b", " ".join(map(str, state(born(one(12000, 0), "2003-04-12"))["fill_in"])))

    def test_over_64_gets_nothing(self):
        self.assertEqual(lines(born(one(12000, 0), "1955-01-01"))["25"], 0)

    def test_a_student_who_can_be_claimed(self):
        r = born(one(12000, 0), "2003-04-12")
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(lines(r)["25"], 0)

    def test_young_couple(self):
        """Joint limits: 649 - 7.65% x (20,025 - 17,730) = 473.43. A quarter of 473 is 118.25."""
        L = lines(born(one(20000, 0, "mfj"), "2003-04-12", "2002-04-12"))
        self.assertEqual((L["25a"], L["25"]), (473, 118))


class Payments(unittest.TestCase):
    def test_every_payment(self):
        """1,000.50 + 200.25 on a 1099-R = 1,200.75. Estimated 300 plus last year's 100. Extension 50."""
        L = lines(one(60000, 1000.50, retirement_income=[pension(1000, new_mexico_withheld=200.25)], estimated_payments={"federal": 0, "new_mexico": 300}, nm={"credit_from_last_year": 100, "extension_payment": 50}))
        self.assertEqual((L["27"], L["30"], L["31"], L["32"]), (1201, 400, 50, 1651))

    def test_underpayment(self):
        """Tax of 1,671: 90% is 1,503.90."""
        self.assertIn("RPD-41272", notes(one(held=1503)))
        self.assertNotIn("RPD-41272", notes(one(held=1504)))
        self.assertNotIn("RPD-41272", notes(one(40000, 0)))          # 762 of tax

    def test_a_dollar_back(self):
        self.assertIn("$1 or less", notes(one(held=1672)))
        self.assertNotIn("$1 or less", notes(one(held=1673)))


class Stops(unittest.TestCase):
    def test_answers(self):
        for key in ("taxed_by_another_state", "other_adjustments", "business_credits"):
            self.assertTrue(stops(one(nm={key: True})), key)

    def test_business_outside_the_state(self):
        business = {"owner": "taxpayer", "business": "Example Crafts"}
        with self.assertRaisesRegex(engine.InputError, "business_outside_new_mexico"):
            nm.NewMexico().outside({}, {"sc": [business]})
        with self.assertRaisesRegex(engine.Unsupported, "PIT-B"):
            nm.NewMexico().outside({"business_outside_new_mexico": True}, {"sc": [business]})
        self.assertIsNone(nm.NewMexico().outside({}, {"sc": []}))

    def test_bad_answers(self):
        for key, x in (("away_over_six_months", True), ("inmate_over_six_months", ["spouse"]), ("dependents_outside_new_mexico", ["Bo"]), ("other_income", 5), ("college_savings", None)):
            with self.assertRaisesRegex(engine.InputError, key):
                run(one(20000, 0, "hoh", nm={key: x}))

    def test_a_pension_needs_a_kind(self):
        with self.assertRaisesRegex(engine.InputError, "new_mexico_kind"):
            run(one(retirement_income=[pension(5000, "army")]))


class Paper(unittest.TestCase):
    PRIVATE = {"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654", "dependent_ssns": ["000-11-2222", "000-11-3333"], "routing": "021000021", "account": "000123456789", "account_type": "checking"}

    def text(self, r):
        x = engine.compute(copy.deepcopy(r))
        private = prepare.clean_private(copy.deepcopy(dict(self.PRIVATE, dependent_ssns=self.PRIVATE["dependent_ssns"][:len(r["dependents"])])), x["federal"]["deps"])
        pages = [" ".join(p.extract_text().split()) for p in PdfReader(BytesIO(packet.build(copy.deepcopy(r), x, private, lambda key: Path("/nowhere"), date(2026, 3, 1)))).pages]
        at = next(i for i, t in enumerate(pages) if "How to file your New Mexico return" in t)
        return pages[at], " ".join(pages[at + 1:])

    def test_mailing_page(self):
        how, table = self.text(EXAMPLE)
        for words in ("tap.state.nm.us", "P.O. Box 25122", "staple", "photocop", "DECLINED", "blue or black ink", "W-2"):
            self.assertIn(words.lower(), how.lower())
        for words in ("Married filing jointly", "Ana Sample, 02/01/2015", "line 18a: R", "04/12/1985", "Statement B", "RE.4"):
            self.assertIn(words.lower(), table.lower())
        self.assertNotIn("000-12-3456", how + table)

    def test_paying(self):
        """Page PIT-1-36: the check, then the voucher, then the return."""
        how, table = self.text(one(held=1500))
        self.assertIn("Form PIT-PV, Form PIT-1", how)
        for words in ("PIT-PV", "P.O. Box 8390", "New Mexico Taxation and Revenue Department"):
            self.assertIn(words, how)
        self.assertIn("Form PIT-PV", table)
        self.assertNotIn("PIT-PV", self.text(EXAMPLE)[1])

    def test_statements_that_are_not_true(self):
        """Someone who was away over six months leaves statement B blank."""
        steps = " ".join(map(str, state(one(20000, 0, "mfj", nm={"away_over_six_months": ["spouse"]}))["fill_in"]))
        self.assertIn("Statement B: mark TRUE for taxpayer only", steps)
        self.assertIn("Statement A: mark TRUE for taxpayer and spouse", steps)

    def test_same_child_on_two_rows(self):
        """Page RC-9."""
        steps = " ".join(map(str, state(one(25000, 0, "hoh", nm={"day_care": [{"child": "Ana", "days": 100, "paid_per_day": 7}, {"child": "Ana", "days": 50, "paid_per_day": 10}]}))["fill_in"]))
        self.assertIn("columns A and B: Ana, age 10", steps)
        self.assertIn('write "same child" for Ana, age 10', steps)

    def test_a_child_who_is_not_a_dependent(self):
        r = one(90000, status="hoh", dependents=[], qualifying_person_name="Ana Sample")
        self.assertIn("Write Ana Sample on line 4a", " ".join(map(str, state(r)["fill_in"])))
        self.assertIn("may still qualify", notes(r))

    def test_federal_copy_only_with_big_losses(self):
        """Page PIT-1-24: over 40,000 of losses."""
        s, r = STATES["NM"], one()
        for loss, want in ((-40000, []), (-40001, [(FEDERAL_COPY, None)])):
            self.assertEqual(s.forms(r, {"sc": [{"31": loss}], "sd": None}, {"data": DATA}, None, None), want)
        self.assertEqual(s.forms(r, {"sc": [{"31": -38000}], "sd": {"21": 3000}}, {"data": DATA}, None, None), [(FEDERAL_COPY, None)])


class Extension(unittest.TestCase):
    def test_federal_extension(self):
        """It has to be on the return, even when nothing was paid with it."""
        for yes in (False, True):
            r = json.loads((ROOT / "examples/states/nm.json").read_text())
            r["new_mexico"]["federal_extension"] = yes
            x = engine.compute(copy.deepcopy(r))
            st = x["states"]["NM"]
            self.assertEqual("line 6a" in str(st["fill_in"]), yes)


if __name__ == "__main__":
    unittest.main()
