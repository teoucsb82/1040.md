"""plan.py. Every person and number here is made up."""
import contextlib
import copy
import io
import json
import re
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills/do-my-taxes"
sys.path.insert(0, str(SKILL / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import engine  # noqa: E402
import plan  # noqa: E402
from common import InputError, Unsupported  # noqa: E402
from savings import balance  # noqa: E402
from states import STATES  # noqa: E402
from test_2026 import return_2026  # noqa: E402

MOVES = {"ira", "hsa", "gifts", "property_tax", "sell_at_loss", "found", "home_office", "phone", "vehicle"}
MEDIUM = {"home_office", "phone", "vehicle"}


def moves(year):
    return json.loads((SKILL / f"data/{year}/moves.json").read_text(encoding="utf-8"))


class Moves(unittest.TestCase):
    def test_every_move_is_complete(self):
        for year in (2025, 2026):
            listed = moves(year)
            self.assertEqual(set(listed), MOVES)
            for key, m in listed.items():
                self.assertEqual(set(m) - {"later"}, {"name", "risk", "deadline", "rule", "records"}, key)
                self.assertEqual(m["risk"], "medium" if key in MEDIUM else "low", key)
                self.assertIn(m["deadline"], ("due_date", "year_end", "none"), key)
                self.assertEqual(set(m["rule"]), {"section", "cite", "quote"}, key)
                self.assertTrue(m["name"] and m["records"], key)

    def test_quotes_are_in_the_law(self):
        plain = lambda t: re.sub(r"[^a-z0-9]", "", t.lower())
        for year in (2025, 2026):
            for key, m in moves(year).items():
                law = (SKILL / f"knowledge/us-code/s{m['rule']['section']}.md").read_text(encoding="utf-8")
                self.assertIn(plain(m["rule"]["quote"]), plain(law), key)
                self.assertIn(m["rule"]["section"], m["rule"]["cite"], key)


def earner(wages=58000, **changes):
    """One single person in 2026 with one job."""
    r = return_2026("single", **changes)
    r["w2s"][0].update(box1=wages, box3=wages, box4=round(wages * .062, 2), box5=wages, box6=round(wages * .0145, 2))
    return r


def ira(amount):
    return {"ira": {"taxpayer": {"traditional": amount, "roth": 0, "covered_by_work_plan": False}}}


def money_back(r):
    return balance(engine.compute(copy.deepcopy(r)))


IRA = {"ira": {"taxpayer": {"covered_by_work_plan": False}}}
HSA = {"hsa": {"taxpayer": {"coverage_by_month": ["self"] * 12, "failed_testing_period": False, "funded_from_ira": False}}}
SAVER = {"answers": {"retirement_savings": {"taxpayer": {"full_time_student": False, "distributions": 0}}}}
HOUSE = {"mortgage_interest": 12000, "mortgage_within_limits": True}


class Pricing(unittest.TestCase):
    def test_ira(self):
        """58,000 - 16,100 = 41,900, all in the 12% bracket. 12% of 7,500 is 900."""
        self.assertEqual(plan.Pricer(earner(), IRA).value({"ira:taxpayer": 7500}), 900)

    def test_matches_two_runs(self):
        r = earner()
        after = dict(copy.deepcopy(r), adjustments=ira(3000), hsa=[{"owner": "taxpayer", "contributions": 2000, **HSA["hsa"]["taxpayer"]}])
        self.assertEqual(plan.Pricer(r, {**IRA, **HSA}).value({"ira:taxpayer": 3000, "hsa:taxpayer": 2000}), money_back(after) - money_back(r))

    def test_adds_to_what_is_there(self):
        r = earner(adjustments=ira(1000))
        self.assertEqual(plan.Pricer(r, IRA).value({"ira:taxpayer": 500}), money_back(dict(r, adjustments=ira(1500))) - money_back(r))

    def test_moved_gift_costs_next_year(self):
        """Both years have 12,000 of interest and 3,000 of gifts. After: 6,000 of gifts, then none."""
        year = lambda gifts: money_back(earner(itemized_deductions={**HOUSE, "charity_cash": gifts}))
        got = plan.Pricer(earner(itemized_deductions={**HOUSE, "charity_cash": 3000}), {"gifts": {"next_year": 3000}}).value({"gifts": 3000})
        self.assertEqual(got, year(6000) + year(0) - 2 * year(3000))

    def test_moved_property_tax_costs_next_year(self):
        year = lambda tax: money_back(earner(itemized_deductions={**HOUSE, "real_estate_tax": tax}))
        got = plan.Pricer(earner(itemized_deductions={**HOUSE, "real_estate_tax": 4000}), {"property_tax": {"next_year": 2000, "already_billed": True}}).value({"property_tax": 2000})
        self.assertEqual(got, year(6000) + year(2000) - 2 * year(4000))

    def test_business_moves(self):
        r = return_2026("reseller")
        home, car = r["businesses"][0].pop("home_office"), r["businesses"][0].pop("vehicle")
        facts = {"home_office": {"business": 1, **home}, "vehicle": {"business": 1, "details": car}, "phone": {"business": 1, "yearly_cost": 900, "business_percent": 40}}
        after = copy.deepcopy(r)
        after["businesses"][0].update(home_office=home, vehicle=car)
        after["businesses"][0]["other_expenses"].append({"description": "Phone, business share", "amount": 360})
        self.assertEqual(plan.Pricer(r, facts).value({"home_office": 1, "vehicle": 1, "phone": 360}), money_back(after) - money_back(r))

    def test_loss_and_found(self):
        r = earner(itemized_deductions=dict(HOUSE))
        after = copy.deepcopy(r)
        after["itemized_deductions"]["charity_cash"] = 5000
        after["sales"].append({"broker": "Planned sale", "term": "long", "proceeds": 0, "cost": 3000, "on_1099b": True, "basis_reported_to_irs": True})
        facts = {"sell_at_loss": {"loss": 3000, "long_term": True, "buying_back_within_30_days": False}, "found": [{"place": "itemized_deductions.charity_cash", "amount": 5000, "what": "Church"}]}
        self.assertEqual(plan.Pricer(r, facts).value({"sell_at_loss": 3000, "found:1": 5000}), money_back(after) - money_back(r))

    def test_state_that_stops_is_not_a_gain(self):
        r = json.loads((ROOT / "examples/states/az.json").read_text())
        r["adjustments"] = {}
        real = STATES["AZ"].prepare

        def stops(ret, *more):
            if ret["adjustments"].get("ira"):
                raise Unsupported("Made up.")
            return real(ret, *more)
        facts = {"ira": {who: {"covered_by_work_plan": False} for who in ("taxpayer", "spouse") if r.get(who)}}
        with mock.patch.object(STATES["AZ"], "prepare", stops):
            self.assertIsNone(plan.Pricer(r, facts).value({"ira:taxpayer": 1000}))

    def test_missing_answer_becomes_a_question(self):
        """3,500 into an IRA on 20,000 of pay opens up the saver's credit, which has its own questions."""
        p = plan.Pricer(earner(20000), IRA)
        self.assertIsNone(p.value({"ira:taxpayer": 3500}))
        p.value({"ira:taxpayer": 3400})
        self.assertEqual(len(p.questions), 1)
        self.assertIn("retirement_savings", p.questions[0])
        self.assertGreater(plan.Pricer(earner(20000), {**IRA, **SAVER}).value({"ira:taxpayer": 3500}), 350)

    def test_over_the_limit(self):
        p = plan.Pricer(earner(), IRA)
        self.assertIsNone(p.value({"ira:taxpayer": 7501}))
        self.assertEqual(p.questions, [])

    def test_notes_are_the_new_ones(self):
        """Covered only in December: the whole year's limit counts, if they keep the plan through next year."""
        facts = copy.deepcopy(HSA)
        facts["hsa"]["taxpayer"]["coverage_by_month"] = ["none"] * 11 + ["self"]
        p = plan.Pricer(earner(), facts)
        self.assertEqual(p.notes({}), [])
        self.assertIn("2027", " ".join(p.notes({"hsa:taxpayer": 4400})))

    def test_return_is_untouched(self):
        r = earner(itemized_deductions=dict(HOUSE))
        before = copy.deepcopy(r)
        plan.Pricer(r, {**IRA, **HSA, "gifts": {"next_year": 500}}).value({"ira:taxpayer": 100, "hsa:taxpayer": 100, "gifts": 500})
        self.assertEqual(r, before)


MARCH = date(2027, 3, 1)


def offered(r, facts, today=date(2026, 12, 1)):
    return plan.offered(r, facts, moves(r["tax_year"]), plan.Pricer(r, facts), today)


class Offered(unittest.TestCase):
    def test_deadlines(self):
        facts = {**IRA, "gifts": {"next_year": 500}}
        for today, want in ((date(2026, 12, 31), {"ira:taxpayer", "gifts"}), (date(2027, 1, 1), {"ira:taxpayer"}), (date(2027, 4, 15), {"ira:taxpayer"}), (date(2027, 4, 16), set())):
            amounts, left_out = offered(earner(), facts, today)
            self.assertEqual(set(amounts), want)
            self.assertEqual(len(left_out), 2 - len(want))
            self.assertTrue(all("Too late" in why for _, why in left_out))

    def test_most_allowed(self):
        r = earner()
        for born, most in (("1986-03-01", 7500), ("1976-03-01", 8600)):
            r["taxpayer"]["birth_date"] = born
            self.assertEqual(offered(r, IRA, MARCH)[0]["ira:taxpayer"][-1], most)
        self.assertEqual(offered(earner(), HSA, MARCH)[0]["hsa:taxpayer"][-1], 4400)
        self.assertEqual(offered(earner(adjustments=ira(7000)), IRA, MARCH)[0]["ira:taxpayer"][-1], 500)

    def test_only_what_is_deductible(self):
        """Covered at work with 86,000 of income: 91,000 - 86,000 is half of the 10,000 range, so 3,750."""
        self.assertEqual(offered(earner(86000), {"ira": {"taxpayer": {"covered_by_work_plan": True}}}, MARCH)[0]["ira:taxpayer"][-1], 3750)
        amounts, left_out = offered(earner(95000), {"ira": {"taxpayer": {"covered_by_work_plan": True}}}, MARCH)
        self.assertEqual(amounts, {})
        self.assertIn("deductible", left_out[0][1])

    def test_drop_off(self):
        """70,000 - 16,100 = 53,900, and the 22% bracket starts at 50,400. So the first 3,500 saves the most for each dollar."""
        amounts = offered(earner(70000), IRA, MARCH)[0]["ira:taxpayer"]
        self.assertEqual((amounts[0], amounts[-1]), (0, 7500))
        self.assertTrue(any(abs(n - 3500) <= 375 for n in amounts), amounts)
        self.assertEqual(offered(earner(), IRA, MARCH)[0]["ira:taxpayer"], [0, 7500])

    def test_a_question_is_not_a_limit(self):
        p = plan.Pricer(earner(20000), IRA)
        self.assertEqual(plan.offered(earner(20000), IRA, moves(2026), p, MARCH)[0]["ira:taxpayer"][-1], 7500)

    def test_reasons(self):
        shop = return_2026("reseller")
        home, car = shop["businesses"][0].pop("home_office"), shop["businesses"][0].pop("vehicle")
        busy = return_2026("reseller")
        for r, facts, word in (
                (earner(), {"property_tax": {"next_year": 900, "already_billed": False}}, "billed"),
                (earner(), {"sell_at_loss": {"loss": 900, "long_term": True, "buying_back_within_30_days": True}}, "30 days"),
                (shop, {"home_office": {"business": 1, **home, "regular_exclusive_all_year": False}}, "only for the business"),
                (shop, {"vehicle": {"business": 1, "details": {**car, "has_mileage_log": False}}}, "log"),
                (busy, {"home_office": {"business": 1, **home}}, "already"),
                (busy, {"vehicle": {"business": 1, "details": car}}, "already")):
            amounts, left_out = offered(r, facts)
            self.assertEqual(amounts, {})
            self.assertIn(word, left_out[0][1])

    def test_unclear_facts(self):
        for facts in ({"property_tax": {"next_year": 900}}, {"home_office": {"business": 3, "home_square_feet": 900, "office_square_feet": 90, "regular_exclusive_all_year": True}},
                      {"ira": {"spouse": {"covered_by_work_plan": False}}}, {"gifts": {}}, {"found": [{"place": "w2s", "amount": 5, "what": "x"}]}):
            with self.assertRaises(InputError):
                plan.check_facts(earner(), {"cash": 0, **facts})


def best(r, facts, risks=("low",), cash=100000, today=date(2026, 12, 1), **more):
    p = plan.Pricer(r, facts)
    amounts, _ = plan.offered(r, facts, moves(r["tax_year"]), p, today)
    return plan.best(amounts, p, cash, set(risks), moves(r["tax_year"]), **more), p


class Best(unittest.TestCase):
    def test_moves_that_cancel_out(self):
        """3,900 of taxable income. Either account can wipe out the tax, so paying into both in full is a waste."""
        b, p = best(earner(20000), {**IRA, **HSA, **SAVER})
        alone = max(p.value({"ira:taxpayer": 7500}), p.value({"hsa:taxpayer": 4400}))
        self.assertTrue(alone - 50 <= b["value"] <= alone + 5, (b, alone))
        self.assertLess(b["cash"], 7500)

    def test_moves_that_only_work_together(self):
        """12,000 of interest. 2,500 more is under the 16,100 standard deduction, and 5,000 more is over it."""
        r = earner(itemized_deductions=dict(HOUSE))
        facts = {"property_tax": {"next_year": 2500, "already_billed": True}, "found": [{"place": "itemized_deductions.medical_expenses", "amount": 6850, "what": "Dentist"}]}
        b, p = best(r, facts)
        self.assertEqual(b["mix"], {"property_tax": 2500, "found:1": 6850})
        self.assertGreater(b["value"], p.value({"property_tax": 2500}) + p.value({"found:1": 6850}))

    def test_cash_limit(self):
        b, _ = best(earner(), {**IRA, **HSA}, cash=5000)
        self.assertEqual((b["mix"], b["value"]), ({"hsa:taxpayer": 4400, "ira:taxpayer": 600}, 600))      # 12% either way, and only the IRA is taxed later
        self.assertEqual(best(earner(), IRA, cash=3000)[0]["mix"], {"ira:taxpayer": 3000})
        bill = {"property_tax": {"next_year": 2500, "already_billed": True}}
        self.assertEqual(best(earner(itemized_deductions={**HOUSE, "mortgage_interest": 20000}), bill, cash=1000)[0]["mix"], {})       # a bill is all or nothing
        self.assertEqual(best(earner(), {**IRA, **HSA}, cash=0)[0]["mix"], {})

    def test_medium_is_separate(self):
        r = return_2026("reseller")
        home = r["businesses"][0].pop("home_office")
        facts = {**IRA, "home_office": {"business": 1, **home}}
        low, both = (best(r, facts, risks)[0] for risks in (("low",), ("low", "medium")))
        self.assertNotIn("home_office", low["mix"])
        self.assertIn("home_office", both["mix"])
        self.assertGreater(both["value"], low["value"])

    def test_each_is_what_it_adds(self):
        b, p = best(earner(), {**IRA, **HSA})
        for key, n in b["each"].items():
            self.assertEqual(n, b["value"] - p.value({k: x for k, x in b["mix"].items() if k != key}))

    def test_search_matches_trying_all(self):
        for wages in (20000, 58000, 75000):
            for cash in (3000, 12000, 50000):
                facts = {**IRA, **HSA, **SAVER, "gifts": {"next_year": 2000}, "property_tax": {"next_year": 2500, "already_billed": True},
                         "sell_at_loss": {"loss": 3000, "long_term": True, "buying_back_within_30_days": False}, "found": [{"place": "itemized_deductions.charity_cash", "amount": 1500, "what": "Church"}]}
                r = earner(wages, itemized_deductions=dict(HOUSE))
                score = lambda b: b["value"] - b["cash"] / 100
                every, quick = best(r, facts, cash=cash, limit=5000)[0], best(r, facts, cash=cash, limit=1)[0]
                self.assertLessEqual(score(every) - score(quick), 5, (wages, cash, every, quick))


class Report(unittest.TestCase):
    def report(self, r, facts, today=date(2026, 12, 1)):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            plan.report(r, {"cash": 100000, **facts}, today)
        return out.getvalue()

    def command(self, r, facts):
        out, err = io.StringIO(), io.StringIO()
        with tempfile.TemporaryDirectory() as folder:
            files = [Path(folder) / n for n in ("return.json", "plan.json")]
            for f, x in zip(files, (r, facts)):
                f.write_text(json.dumps(x))
            with mock.patch.object(sys, "argv", ["plan.py", *map(str, files)]), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = plan.main()
            self.assertEqual(json.loads(files[0].read_text()), json.loads(json.dumps(r)))
            self.assertEqual(len(list(Path(folder).iterdir())), 2)
        return code, out.getvalue() + err.getvalue()

    def test_totals_and_order(self):
        r = return_2026("reseller")
        home = r["businesses"][0].pop("home_office")
        facts = {**IRA, **HSA, "home_office": {"business": 1, **home}}
        text = self.report(r, facts)
        low, both = (best(r, facts, risks)[0] for risks in (("low",), ("low", "medium")))
        self.assertIn(f"Low risk: ${low['value']:,}", text)
        self.assertIn(f"Low and medium risk: ${both['value']:,}", text)
        self.assertLess(text.index("Low risk:"), text.index("Low and medium risk:"))
        self.assertIn("ESTIMATE", text)
        self.assertIn("April 15, 2027", text)
        self.assertIn("26 USC 280A(c)(1)", text)
        self.assertIn("The IRS may ask for proof", text)
        part = text[text.index("Low risk:"):text.index("Low and medium risk:")]
        saves = [int(n.replace(",", "")) for n in re.findall(r"saves \$([\d,]+)", part)]
        self.assertEqual(saves, sorted(low["each"].values(), reverse=True))

    def test_no_medium(self):
        self.assertIn("No medium-risk move adds anything", self.report(earner(), IRA))

    def test_moved_deductions_say_how_they_were_priced(self):
        r = earner(itemized_deductions={**HOUSE, "mortgage_interest": 15000, "charity_cash": 3000})
        self.assertIn("Counted over two years", self.report(r, {"gifts": {"next_year": 3000}}))

    def test_state_not_counted(self):
        r = json.loads((ROOT / "examples/states/az.json").read_text())
        facts = {"found": [{"place": "itemized_deductions.charity_cash", "amount": 500, "what": "Church"}]}
        self.assertNotIn("leave it out", self.report(r, facts))
        self.assertIn("Arizona's 2026 forms and amounts aren't in this skill yet", self.report(earner(states=[{"state": "AZ", "residency": "full_year"}], arizona={}), facts))

    def test_question_is_printed(self):
        text = self.report(earner(20000), IRA)
        self.assertIn("Answer these first", text)
        self.assertIn("retirement_savings", text)
        r = json.loads((ROOT / "examples/states/de.json").read_text())       # itemizing in Delaware asks for volunteer miles
        text = self.report(r, {"found": [{"place": "itemized_deductions.charity_cash", "amount": 3000, "what": "Church"}]})
        self.assertIn("Nothing yet", text)
        self.assertNotIn("Nothing found", text)
        self.assertNotIn("Answer these first", self.report(earner(), IRA))

    def test_not_offered(self):
        text = self.report(earner(), {"gifts": {"next_year": 500}, **IRA}, date(2027, 2, 1))
        self.assertIn("Too late for 2026", text[text.index("Not offered"):])

    def test_next_years_gifts_too_big(self):
        """A problem with next year's gifts only takes out that move."""
        text = self.report(earner(), {"gifts": {"next_year": 30000}, **IRA})
        self.assertIn("Low risk: $900", text)
        self.assertIn("Publication 526", text[text.index("Not offered"):])

    def test_private_number_is_refused(self):
        code, text = self.command(earner(), {"cash": 0, "found": [{"place": "itemized_deductions.charity_cash", "amount": 5, "what": "000-12-3456"}]})
        self.assertEqual(code, 2)
        self.assertNotIn("000-12-3456", text)

    def test_unknown_fact(self):
        code, text = self.command(earner(), {"cash": 0, "irra": {}})
        self.assertEqual(code, 2)
        self.assertIn("irra", text)

    def test_no_moves(self):
        code, text = self.command(earner(), {"cash": 0})
        self.assertEqual(code, 0)
        self.assertIn("Nothing found", text)
        self.assertIn("Nothing was added to the return", text)

    def test_return_that_stops(self):
        self.assertEqual(self.command(earner(900000), {"cash": 0})[0], 4)


if __name__ == "__main__":
    unittest.main()
