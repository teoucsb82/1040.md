"""North Dakota. The expected numbers are rows of the printed tax table, or worked out by hand from the 2025 booklet, forms and schedules."""
import copy
import html
import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/do-my-taxes/scripts"))
import engine  # noqa: E402
import prepare  # noqa: E402
import setup_state  # noqa: E402
from states import STATES  # noqa: E402
from states import nd as dakota  # noqa: E402

DATA = engine.load(2025, "north_dakota")
FOLDER = setup_state.folder(2025, "north_dakota")
ND1, SA, TC, QEC, PSC, MCP, FC = "Form ND-1", "Schedule ND-1SA", "Schedule ND-1TC", "Schedule ND-1QEC", "Schedule ND-1PSC", "Schedule MCP", "Schedule ND-1FC"


def example():
    return json.loads((ROOT / "examples/states/nd.json").read_text())


def w2(owner, employer, wages, tax=0, state="ND", **more):
    base = min(wages, 176100)
    return {"owner": owner, "employer": employer, "box1": wages, "box2": 0, "box3": base, "box4": round(base * .062, 2), "box5": wages,
            "box6": round(wages * .0145 + max(0, wages - 200000) * .009, 2), "state": [{"state": state, "wages": wages, "tax": tax}], **more}


def single(wages=0, tax=0, born="1994-08-20", **nd):
    r, e = json.loads((ROOT / "examples/single.json").read_text()), example()
    r.update(address=e["address"], states=e["states"], w2s=[w2("taxpayer", "Example Books", wages, tax)] * bool(wages), estimated_payments={"federal": 0, "north_dakota": 0}, qbi_loss_carryforward=0)
    r["taxpayer"]["birth_date"] = born
    r["north_dakota"] = {**e["north_dakota"], "college_save": 0, **nd}
    return r


def child(first="Ana", born="2015-02-01"):
    return dict(example()["dependents"][0], first=first, birth_date=born)


def pair(a=0, b=0, *kids, born=("1985-04-12", "1983-09-30"), **nd):
    r = example()
    r["north_dakota"].update({"college_save": 0, **nd})
    r["taxpayer"]["birth_date"], r["spouse"]["birth_date"] = born
    r.update(dependents=list(kids), interest=[], qbi_loss_carryforward=0, w2s=[w2("taxpayer", "A", a)] * bool(a) + [w2("spouse", "B", b)] * bool(b))
    return r


def everything(r):
    x = engine.compute(copy.deepcopy(r))
    if x["state_stops"]:
        raise AssertionError(x["state_stops"])
    return x


def nd(r):
    return everything(r)["states"]["ND"]


def line(r, n, form=ND1):
    return nd(r)["L"].get(form, {}).get(n, 0)


def stop(r):
    return engine.compute(copy.deepcopy(r))["state_stops"].get("ND", "")


def notes(r):
    return " ".join(everything(r)["notes"])


def pension(who, amount, kind="other", **more):
    return {"payer": "Example Pension", "owner": who, "kind": "pension", "code": "7", "box1": amount, "box2a": amount, "north_dakota_kind": kind, **more}


def business(owner, receipts, supplies=0):
    return {"owner": owner, "what": "Tutoring", "code": "611000", "started_this_year": False, "cash_method": True, "materially_participates": True, "all_at_risk": True, "employees_or_equipment": False,
            "paid_contractors_600": False, "gross_receipts": receipts, "expenses": {"supplies": supplies}}


def fund(amount=10000, name="Example Fund", **more):
    return {"name": name, "address": "1 Example Road, Fargo, ND 58102", "border_state": False, "amount": amount, "from_ira": 0, **more}


def school(amount, level="primary", name="Example School", **more):
    return {"name": name, "city": "Fargo", "level": level, "amount": amount, **more}


def home(amount, name="Example Home"):
    return {"name": name, "address": "2 Example Road, Fargo, ND 58102", "amount": amount}


def care(paid, **more):
    return {"name": "Rosa Sample", "relationship": "Mother", "birth_date": "1945-03-03", "disabled": False, "married": False, "taxable_income": 4000, "paid": paid, **more}


class Tax(unittest.TestCase):
    @unittest.skipUnless(shutil.which("pdftotext") and (FOLDER / "tax-tables-2025.pdf").exists(), "needs the tax table")
    def test_every_row_of_the_table(self):
        """The columns are single, joint or surviving spouse, separate, head of household. They're read by where they are on the page."""
        text = subprocess.run(["pdftotext", "-bbox", str(FOLDER / "tax-tables-2025.pdf"), "-"], capture_output=True, text=True, check=True).stdout
        rows = {}
        for page in text.split("<page ")[1:]:
            words, lines = [(float(y), float(x), html.unescape(t)) for x, y, t in re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)"[^>]*>(.*?)</word>', page)], {}
            for y, x, t in words:
                if re.fullmatch(r"[\d,]+", t):
                    lines.setdefault(next((k for k in lines if abs(k - y) <= 2), y), []).append((x, int(t.replace(",", ""))))
            for found in lines.values():
                n = [t for _, t in sorted(found)]
                for i in range(0, len(n) - 5, 6):
                    if n[i + 1] - n[i] == 50:
                        rows[n[i]] = n[i + 2:i + 6]
        self.assertEqual(sorted(rows), list(range(40250, 100000, 50)))
        for low, (alone, joint, _, head) in rows.items():
            for income in (low, low + 49):
                self.assertEqual([dakota.tax(income, s, DATA) for s in ("single", "mfj", "qss", "hoh")], [alone, joint, joint, head], income)

    def test_the_booklets_example(self):
        """Page 20: a couple with $91,900 owes $214 in the row that starts there. (91,925 - 80,975) x 1.95% = 213.53."""
        self.assertEqual(dakota.tax(91900, "mfj", DATA), 214)

    def test_high_incomes(self):
        """400,000: 3,828.83 + 155,175 x 2.5% = 7,708.21. Joint 4,233.45 + 101,925 x 2.5% = 6,781.58. Head of household 4,026.75 + 128,550 x 2.5% = 7,240.50."""
        for status, exact in (("single", "7708.205"), ("mfj", "6781.575"), ("qss", "6781.575"), ("hoh", "7240.50")):
            self.assertEqual(dakota.schedule(400000, status, DATA), engine.D(exact), status)

    def test_edges(self):
        """The schedule on page 27, from $100,000 up."""
        for income, status, tax in ((0, "single", 0), (48475, "single", 0), (48500, "single", 1), (99999, "single", 1004), (100000, "single", 1005),      # 51,500 x 1.95% = 1,004.25 (table), 51,525 x 1.95% = 1,004.74
                                    (244825, "single", 3829), (244900, "single", 3831), (298075, "mfj", 4233), (298200, "mfj", 4237), (271450, "hoh", 4027), (271550, "hoh", 4029),
                                    (100000, "mfj", 371), (100000, "qss", 371), (100000, "hoh", 683)):
            self.assertEqual(dakota.tax(income, status, DATA), tax, (income, status))


class Income(unittest.TestCase):
    def test_example(self):
        """124,000 of pay and 102 of interest, less 31,500, is 92,602. Less 40 of Treasury interest and 1,200 of College SAVE: 91,362, tax 203 (91,375 - 80,975 = 10,400 x 1.95% = 202.80).
        Marriage credit: 56,000 - 15,750 = 40,250, no single tax. 91,362 - 40,250 = 51,112, tax 51.42. Joint tax by the schedule 202.55. 151.13 less tax."""
        st = nd(example())
        L = st["L"][ND1]
        self.assertEqual([L[k] for k in ("1a", "1b", "5", "12", "17", "18", "20", "22", "25", "26")], [124102, 92602, 40, 1200, 1240, 91362, 203, 151, 52, 216])
        self.assertEqual((st["refund"], st["owed"]), (164, 0))

    def test_statuses(self):
        """90,000 of pay. Single: 74,250, row middle 74,275 - 48,475 = 25,800 x 1.95% = 503.10. Head of household: 66,375, 66,375 - 64,950 = 1,425 x 1.95% = 27.79 (row 66,350). Surviving spouse: 58,500, no tax."""
        r = single(90000)
        self.assertEqual((line(r, "18"), line(r, "20")), (74250, 503))
        r.update(dependents=[child()], filing_status="hoh")
        self.assertEqual((line(r, "18"), line(r, "20")), (66375, 28))
        r.update(filing_status="qss", spouse_death_year=2024)
        self.assertEqual((line(r, "18"), nd(r)["L"][ND1]["20"]), (58500, 0))

    def test_below_zero(self):
        """Page 11: line 1b can be negative. 10,000 - 15,750 = -5,750. Adding back 5,000 of an endowment gift from an IRA doesn't make tax."""
        L = nd(single(10000))["L"][ND1]
        self.assertEqual((L["1b"], L["4b"], L["18"]), (-5750, -5750, 0))
        L = nd(single(10000, credits={"endowment_gifts": [fund(5000, from_ira=5000)]}))["L"][ND1]
        self.assertEqual((L["1b"], L["2"], L["4b"], L["18"]), (-5750, 5000, -750, 0))

    def test_federal_deductions_flow_through(self):
        """Overtime, tips and the senior deduction are in federal taxable income, so they count here."""
        r = single(80000)
        r["extra_deductions"] = {"qualified_overtime": 5000}
        self.assertEqual(line(r, "18"), 59250)      # 80,000 - 15,750 - 5,000
        self.assertEqual(line(single(70000, born="1950-01-01"), "18"), 46250)       # 70,000 - 15,750 - 2,000 - 6,000

    def test_other_states_bonds_arent_added(self):
        r = single(80000)
        r["tax_exempt_interest"] = [{"payer": "A", "amount": 1000, "private_activity": 0}]
        self.assertEqual(line(r, "18"), 64250)

    def test_us_interest(self):
        r = single(80000, us_government_dividends=30)
        r["interest"] = [{"payer": "US Treasury bills", "amount": 100.6, "us_treasury": 100.6}]
        r["dividends"] = [{"payer": "Example Fund", "ordinary": 200, "qualified": 160}]
        self.assertEqual(line(r, "5"), 131)
        r["north_dakota"]["us_government_dividends"] = 60       # only 40 of the dividends aren't qualified
        with self.assertRaisesRegex(engine.InputError, "us_government_dividends"):
            engine.compute(r)

    def test_gains(self):
        """40% of the smaller of Schedule D lines 15 and 16, and nothing if either is a loss."""
        def sale(gain, term):
            return {"broker": "Example Brokerage", "term": term, "proceeds": 20000 + gain, "cost": 20000, "on_1099b": True, "basis_reported_to_irs": True}
        for gains, out in (((5000, 0), 2000), ((5000, 1000), 2000), ((5000, -1000), 1600), ((5000, -6000), 0), ((-5000, 9000), 0), ((-100, 0), 0)):
            r = single(80000)
            r["sales"] = [s for s in (sale(gains[0], "long"), sale(gains[1], "short")) if s["proceeds"] != 20000]
            self.assertEqual(line(r, "6"), out, gains)
        r = single(80000, us_government_dividends=0)
        r["dividends"] = [{"payer": "Example Fund", "ordinary": 0, "qualified": 0, "capital_gain_distributions": 1001}]
        self.assertEqual(line(r, "6"), 400)

    def test_qualified_dividends(self):
        r = single(80000, us_government_dividends=0)
        r["dividends"] = [{"payer": "Example Fund", "ordinary": 1500, "qualified": 1234}]
        self.assertEqual(line(r, "13"), 494)        # 493.60

    def test_college_save(self):
        self.assertEqual(line(single(80000, college_save=6000), "12"), 5000)
        self.assertEqual(line(pair(80000, college_save=6000), "12"), 6000)
        self.assertEqual(line(pair(80000, college_save=12000), "12"), 10000)

    def test_military_pay(self):
        r = single(80000, military_pay={"taxpayer": 7000.4})
        self.assertEqual((line(r, "11"), line(r, "18")), (7000, 57250))
        r["north_dakota"]["military_pay"] = {"taxpayer": 80002}
        with self.assertRaisesRegex(engine.InputError, "military_pay"):
            engine.compute(r)

    def test_pensions(self):
        """Military on line 14, peace officer on 9, railroad on 8. Nothing for others."""
        for kind, n in (("military", "14"), ("peace_officer", "9"), ("railroad", "8"), ("other", None)):
            r = single(80000)
            r["retirement_income"] = [pension("taxpayer", 9000, kind)]
            L = nd(r)["L"][ND1]
            self.assertEqual({k: L.get(k, 0) for k in ("8", "9", "14")}, {k: 9000 if k == n else 0 for k in ("8", "9", "14")}, kind)
        r["retirement_income"] = [pension("taxpayer", 9000, None)]
        with self.assertRaisesRegex(engine.InputError, "north_dakota_kind"):
            engine.compute(r)
        r["retirement_income"] = [{"payer": "Example Brokerage", "owner": "taxpayer", "kind": "ira", "code": "7", "box1": 9000, "nondeductible_contributions": False, "converted_to_roth": False}]
        self.assertEqual(line(r, "17"), 0)

    def test_social_security_and_tier_1(self):
        """Page 13: split what's taxed by the gross amounts. 85% of 20,000 is 17,000, and a quarter of the benefits are railroad."""
        r = single(80000, born="1955-01-05")
        benefits = {"owner": "taxpayer", "includes_earlier_years": False}
        r["ssa_1099"] = [{**benefits, "box5": 15000, "north_dakota_railroad": False}, {**benefits, "box5": 5000, "north_dakota_railroad": True}]
        L = nd(r)["L"][ND1]
        self.assertEqual((L["8"], L["15"]), (4250, 12750))
        del r["ssa_1099"][0]["north_dakota_railroad"]
        with self.assertRaisesRegex(engine.InputError, "north_dakota_railroad"):
            engine.compute(r)

    def test_railroad_sick_pay(self):
        """Page 12: sick pay on a W-2 from the Railroad Retirement Board goes on line 8."""
        r = single(80000)
        r["w2s"].append(w2("taxpayer", "U.S. Railroad Retirement Board", 1500))
        self.assertEqual((line(r, "8"), line(r, "18")), (1500, 64250))
        r["north_dakota"]["military_pay"] = {"taxpayer": 80002}     # it isn't military pay
        with self.assertRaisesRegex(engine.InputError, "military_pay"):
            engine.compute(r)

    def test_tribal_income(self):
        """Their gain and dividends come off once, in full, and not again at 40%."""
        r = single(60000, us_government_dividends=0, tribal_income={"taxpayer": {"wages": 50000, "qualified_dividends": 1000, "long_term_gain": 2000, "other": 100}})
        r["interest"] = [{"payer": "Example Bank", "amount": 100}]
        r["dividends"] = [{"payer": "Example Fund", "ordinary": 3000, "qualified": 3000, "capital_gain_distributions": 5000}]
        L = nd(r)["L"]
        self.assertEqual([L[ND1][k] for k in ("6", "7", "13")], [1200, 53100, 800])         # (5,000 - 2,000) x 40%, and (3,000 - 1,000) x 40%
        self.assertEqual(L["Capital gain worksheet"]["6"], 2000)
        for part in ({"wages": 60002}, {"qualified_dividends": 3001}, {"long_term_gain": 5001}, {"other": 101}, {"retirement": 1}, {"business": 1}):
            r["north_dakota"]["tribal_income"] = {"taxpayer": part}
            with self.assertRaisesRegex(engine.InputError, next(iter(part))):
                engine.compute(r)
        r["north_dakota"]["tribal_income"] = {"taxpayer": {"rent": 5}}
        with self.assertRaisesRegex(engine.InputError, "rent"):
            engine.compute(r)

    def test_the_same_pay_twice(self):
        r = single(60000, military_pay={"taxpayer": 40000}, tribal_income={"taxpayer": {"wages": 30000}})
        with self.assertRaisesRegex(engine.InputError, "more than"):
            engine.compute(r)

    def test_nd_1sa(self):
        L = nd(single(90000, subtractions={"organ_donation": 12000, "stillborn_child": True, "employer_paid_education": {"taxpayer": 3000}, "hiring_bonus": {"taxpayer": 2000}}))["L"]
        self.assertEqual([L[SA][k] for k in ("6", "7", "8a", "9", "11")], [10000, 2000, 5241, 3000, 20241])
        self.assertEqual((L[ND1]["16"], L[ND1]["18"]), (20241, 54009))      # 90,000 - 15,750 - 20,241

    def test_unknown_answers(self):
        for key in ("subtractions", "credits"):
            with self.assertRaisesRegex(engine.InputError, "surprise"):
                engine.compute(single(60000, **{key: {"surprise": 5}}))
            nd(single(60000, **{key: {"document": "a.pdf"}}))


class Marriage(unittest.TestCase):
    """The worksheet on page 14."""

    def test_most(self):
        """120,000 and 110,000: taxable 198,500. 110,000 - 15,750 = 94,250: 45,775 x 1.95% = 892.61. 198,500 - 94,250 = 104,250: 55,775 x 1.95% = 1,087.61. Joint 117,525 x 1.95% = 2,291.74. 311.52 apart, and 312 is the most."""
        self.assertEqual(line(pair(120000, 110000), "22"), 312)

    def test_the_cap(self):
        """245,000 each: taxable 458,500, joint 4,233.45 + 160,425 x 2.5% = 8,244.08. 229,250 each apart: 180,775 x 1.95% = 3,525.11, twice. That's 1,193.86 apart."""
        self.assertEqual(line(pair(245000, 245000), "22"), 312)

    def test_limits(self):
        """Line 18 has to be over 81,036. The lower income has to be over 47,550, but it saves nothing until 48,250: 32,500 of it is then taxed apart, which is the gap between 48,475 and 80,975."""
        self.assertEqual(line(pair(120000, 48250), "22"), 0)
        self.assertEqual(line(pair(120000, 48350), "22"), 2)        # 100 x 1.95% = 1.95
        self.assertEqual(line(pair(56268, 56268), "22"), 0)         # taxable 81,036
        # 81,037: joint 62 x 1.95% = 1.21. 56,269 - 15,750 = 40,519 and 40,518, no single tax. 1.21 less
        r = pair(56269, 56268)
        self.assertEqual((line(r, "18"), line(r, "22")), (81037, 1))
        W = nd(pair(120000, 60000))["L"]["Marriage penalty worksheet"]
        self.assertEqual([W[k] for k in ("1", "4", "5", "6", "8")], [148500, 60000, 15750, 44250, 104250])

    def test_no_saving(self):
        """200,000 and 50,000: 34,250 and 184,250. Joint 137,525 x 1.95% = 2,681.74. Single 135,775 x 1.95% = 2,647.61. 34.13 less."""
        self.assertEqual(line(pair(200000, 50000), "22"), 34)
        self.assertEqual(line(pair(400000, 48000), "22"), 0)       # joint 7,195 or so; single on 384,250 is 7,314

    def test_only_couples(self):
        self.assertEqual(line(single(200000), "22"), 0)

    def test_self_employment_and_pensions_count(self):
        """60,000 of profit less half of 8,478 of tax is 55,761. A pension of 10,000 more is 65,761."""
        r = pair(90000)
        r["businesses"] = [business("spouse", 60000)]
        r["retirement_income"] = [pension("spouse", 10000)]
        st = nd(r)
        self.assertEqual(st["L"]["Marriage penalty worksheet"]["4"], 65761)
        self.assertGreater(st["L"][ND1]["22"], 0)

    def test_income_that_isnt_taxed_here(self):
        """57-38-01.28 counts income only when it's in North Dakota taxable income. The booklet's list doesn't take military pay off. The return uses the smaller credit."""
        r = pair(120000, 60000, military_pay={"spouse": 60000})
        self.assertEqual(line(r, "22"), 0)
        self.assertIn("57-38-01.28", notes(r))
        r = pair(120000)
        r["retirement_income"] = [pension("spouse", 60000, "military")]
        self.assertEqual(line(r, "22"), 0)
        self.assertNotIn("57-38-01.28", notes(pair(120000, 60000)))

    def test_social_security_and_railroad_dont_count(self):
        """Page 15 takes lines 8 and 15 back off."""
        r = pair(120000, 40000, born=("1985-04-12", "1955-01-05"))
        r["ssa_1099"] = [{"owner": "spouse", "box5": 20000, "includes_earlier_years": False, "north_dakota_railroad": False}]
        r["retirement_income"] = [pension("spouse", 20000, "railroad")]
        self.assertEqual(line(r, "22"), 0)


class Endowment(unittest.TestCase):
    def test_credit(self):
        """10,000 x 40% = 4,000. 84,250 of tax base: row 84,275 - 48,475 = 35,800 x 1.95% = 698.10. The other 3,302 carries over."""
        r = single(100000, credits={"endowment_gifts": [fund()]})
        L = nd(r)["L"]
        self.assertEqual([L[QEC][k] for k in ("2", "3", "4", "5", "6", "7", "8", "9", "16")], [10000, 25000, 10000, 4000, 0, 4000, 698, 3302, 0])
        self.assertEqual((L[TC]["15a"], L[TC]["26"], L[ND1]["23"], L[ND1]["25"]), (698, 698, 698, 0))
        self.assertIn("$3,302", notes(r))

    def test_most(self):
        self.assertEqual(line(single(100000, credits={"endowment_gifts": [fund(30000)]}), "5", QEC), 10000)
        self.assertEqual(line(pair(100000, credits={"endowment_gifts": [fund(60000)]}), "5", QEC), 20000)

    def test_five_thousand_to_each(self):
        """The schedule's examples 1 to 4. Twelve gifts to one fund count together."""
        for gifts, counts in (([fund(4000)], 0), ([fund(4000), fund(1000, "B")], 0), ([fund(5000), fund(1000, "B")], 5000), ([fund(500)] * 12, 6000)):
            r = single(100000, credits={"endowment_gifts": gifts})
            self.assertEqual(line(r, "2", QEC), counts)

    def test_add_back(self):
        """Itemized: 14,000 of interest and 10,000 to the fund is 24,000, and 8,250 over 15,750. So 8,250 goes back in."""
        r = single(100000, credits={"endowment_gifts": [fund()], "endowment_deducted": 10000})
        r["itemized_deductions"] = {"mortgage_interest": 14000, "mortgage_within_limits": True, "charity_cash": 10000}
        L = nd(r)["L"]
        self.assertEqual([L[QEC][k] for k in ("10", "11a", "11b", "11c", "12", "16")], [10000, 24000, 15750, 8250, 8250, 8250])
        self.assertEqual((L[ND1]["2"], L[ND1]["18"]), (8250, 84250))
        del r["north_dakota"]["credits"]["endowment_deducted"]
        with self.assertRaisesRegex(engine.InputError, "endowment_deducted"):
            engine.compute(r)

    def test_add_back_when_older(self):
        """65 or older: the standard deduction they gave up is 17,750."""
        r = single(100000, born="1950-01-01", credits={"endowment_gifts": [fund()], "endowment_deducted": 10000})
        r["itemized_deductions"] = {"mortgage_interest": 14000, "mortgage_within_limits": True, "charity_cash": 10000}
        self.assertEqual(line(r, "11b", QEC), 17750)

    def test_from_an_ira(self):
        """Line 13: 6,000 straight from an IRA was never in federal income."""
        L = nd(single(100000, credits={"endowment_gifts": [fund(from_ira=6000)]}))["L"]
        self.assertEqual([L[QEC][k] for k in ("13", "14", "15", "16")], [6000, 10000, 6000, 6000])
        self.assertEqual(L[ND1]["2"], 6000)

    def test_left_over(self):
        """698 of tax. The oldest goes first: 500 of 2022, then 198 of 2023. 102 of 2023 is left."""
        r = single(100000, credits={"endowment_left_over": {"2022": 500, "2023": 300}})
        L = nd(r)["L"]
        self.assertEqual([L[QEC][k] for k in ("6", "7", "8", "9")], [800, 800, 698, 102])
        # 900 of 2022: 202 can't go to 2026
        r = single(100000, credits={"endowment_left_over": {"2022": 900}})
        self.assertEqual(line(r, "9", QEC), 0)
        self.assertIn("$202", notes(r))
        self.assertEqual(line(single(100000, credits={"endowment_left_over": {"2024": 900}}), "9", QEC), 202)
        with self.assertRaisesRegex(engine.InputError, "2021"):
            engine.compute(single(100000, credits={"endowment_left_over": {"2021": 900}}))


class Credits(unittest.TestCase):
    def test_private_schools(self):
        """Tax 698. Each kind of school: half the gifts, half the tax (349), and 2,500 at most."""
        L = nd(single(100000, credits={"private_school_gifts": [school(500), school(100, name="B"), school(900, "high"), school(20, "college")]}))["L"]
        self.assertEqual([L[PSC][k] for k in ("2", "3", "5", "6", "7", "8", "9", "11", "18", "20", "27")], [600, 300, 300, 698, 349, 2500, 300, 900, 349, 20, 10])
        self.assertEqual([L[TC][k] for k in ("18", "19", "20", "26")], [300, 349, 10, 659])
        L = nd(single(400000, credits={"private_school_gifts": [school(9000)]}))["L"]
        self.assertEqual(L[PSC]["9"], 2500)

    def test_maternity_home(self):
        self.assertEqual(line(single(100000, credits={"maternity_home_gifts": [home(200)]}), "8", MCP), 200)
        self.assertEqual(line(single(100000, credits={"maternity_home_gifts": [home(900)]}), "24", TC), 349)
        self.assertEqual(line(single(400000, credits={"maternity_home_gifts": [home(9000)]}), "8", MCP), 2500)

    def test_the_ones_that_cant_wait_go_first(self):
        """698 of tax: 349 for the home, then 349 of the endowment credit."""
        L = nd(single(100000, credits={"maternity_home_gifts": [home(900)], "endowment_gifts": [fund()]}))["L"]
        self.assertEqual((L[TC]["24"], L[TC]["15a"], L[QEC]["9"]), (349, 349, 3651))

    def test_more_than_the_tax(self):
        L = nd(single(100000, credits={"private_school_gifts": [school(9000), school(9000, "high"), school(9000, "college")]}))["L"][ND1]
        self.assertEqual((L["23"], L["24"], L["25"]), (1047, 1047, 0))

    def test_long_term_care(self):
        self.assertEqual(line(pair(120000, 40000, credits={"long_term_care_insurance": {"taxpayer": 900, "spouse": 100}}), "14", TC), 350)

    def test_family_care(self):
        """80,000 - 15,750 = 64,250 is too much: 14,250 over 50,000. At 65,900 it's 50,150: 20% of 3,000 is 600, less 150."""
        self.assertEqual(line(single(65900, credits={"family_care": care(3000)}), "11", FC), 450)
        L = nd(single(65900, credits={"family_care": care(3000)}))["L"]
        self.assertEqual([L[FC][k] for k in ("1", "2", "3", "4", "5", "6", "7", "8", "9", "10")], [3000, 0, 3000, 50150, "0.20", 600, 2000, 600, 50000, 150])
        self.assertEqual(line(single(80000, credits={"family_care": care(3000)}), "1", TC), 0)
        self.assertEqual(line(single(65750, credits={"family_care": care(30000)}), "8", FC), 2000)

    def test_family_care_table(self):
        """"Not over": 43,000 is 21%, 43,001 is 20%. On a joint return, 53,000."""
        for wages, share in ((40750, "0.30"), (40751, "0.29"), (58750, "0.21"), (58751, "0.20")):
            self.assertEqual(line(single(wages, credits={"family_care": care(3000)}), "5", FC), share)
        self.assertEqual(line(pair(84500, credits={"family_care": care(3000)}), "5", FC), "0.21")

    def test_every_row_of_the_family_care_table(self):
        """The two tables on Schedule ND-1FC. Each row starts where the one before ends, and drops by .01."""
        tops = {"single": [25000, 27000, 29000, 31000, 33000, 35000, 37000, 39000, 41000, 43000], "mfj": [35000, 37000, 39000, 41000, 43000, 45000, 47000, 49000, 51000, 53000]}
        shares = ["0.30", "0.29", "0.28", "0.27", "0.26", "0.25", "0.24", "0.23", "0.22", "0.21", "0.20"]
        for status, rows in tops.items():
            for i, top in enumerate(rows):
                for income, share in ((top, shares[i]), (top + 1, shares[i + 1])):
                    r = single(income + 15750) if status == "single" else pair(income + 31500)
                    r["north_dakota"]["credits"] = {"family_care": care(3000)}
                    self.assertEqual(line(r, "5", FC), share, (status, income))

    def test_family_care_limit_on_a_joint_return(self):
        """101,650 - 31,500 = 70,150, so 150 over 70,000: 600 less 150."""
        self.assertEqual(line(pair(101650, credits={"family_care": care(3000)}), "11", FC), 450)

    def test_who_counts_for_family_care(self):
        for change, counts in (({}, True), ({"birth_date": "1960-12-31"}, True), ({"birth_date": "1961-01-02"}, False), ({"birth_date": "1970-01-01", "disabled": True}, True),
                               ({"taxable_income": 20001}, False), ({"taxable_income": 35000, "married": True}, True), ({"taxable_income": 35001, "married": True}, False)):
            self.assertEqual(line(single(65900, credits={"family_care": care(3000, **change)}), "1", TC) == 450, counts, change)

    def test_family_care_already_deducted(self):
        """2,000 of it is in federal medical expenses."""
        r = single(65900, credits={"family_care": care(3000)})
        r["itemized_deductions"] = {"mortgage_interest": 15000, "mortgage_within_limits": True, "medical_expenses": 7000}
        with self.assertRaisesRegex(engine.InputError, "deducted"):
            engine.compute(r)
        r["north_dakota"]["credits"]["family_care"]["deducted"] = 2000
        self.assertEqual(line(r, "3", FC), 1000)


class Payments(unittest.TestCase):
    def test_all_of_them(self):
        r = single(100000, 300.4, credit_from_last_year=50, extension_payment=70)
        r["estimated_payments"]["north_dakota"] = 100
        L = nd(r)["L"][ND1]
        self.assertEqual([L[k] for k in ("26", "27", "28", "33", "36")], [300, 220, 520, 178, 178])

    def test_under_five_dollars(self):
        """698 of tax. Nothing under $5 is paid or refunded."""
        for held, refund, owed in ((694, 0, 0), (693, 0, 5), (702, 0, 0), (703, 5, 0)):
            st = nd(single(100000, held))
            self.assertEqual((st["refund"], st["owed"]), (refund, owed), held)

    def test_underpaid(self):
        self.assertIn("ND-1UT", notes(single(200000)))
        self.assertIn("ND-1UT", notes(single(200000, 1648)))        # tax 2,648, so 1,000 wasn't taken out
        self.assertNotIn("ND-1UT", notes(single(200000, 1649)))
        self.assertNotIn("ND-1UT", notes(single(200000, 2600)))


class Stops(unittest.TestCase):
    def test_questions(self):
        for key in ("other_adjustments", "other_credits"):
            self.assertTrue(stop(single(30000, **{key: True})))

    def test_neighbors(self):
        """Page 6. Montana and Minnesota don't tax their pay. For Minnesota they have to come home every month."""
        r = single(90000)
        r["w2s"] = [w2("taxpayer", "Example Books", 90000, state="SD")]
        self.assertIn("SD", stop(r))
        r["w2s"] = [w2("taxpayer", "Example Books", 90000, 40, state="MT")]
        self.assertEqual((line(r, "18"), line(r, "26")), (74250, 0))
        self.assertIn("Montana", notes(r))
        r["w2s"][0]["state"][0]["state"] = "MN"
        with self.assertRaisesRegex(engine.InputError, "home_every_month"):
            engine.compute(r)
        r["north_dakota"]["home_every_month"] = False
        self.assertIn("Minnesota", stop(r))
        r["north_dakota"]["home_every_month"] = True
        self.assertEqual(line(r, "18"), 74250)

    def test_school_district(self):
        for code in ("54-000", "99-999", "8-1", ""):
            with self.assertRaisesRegex(engine.InputError, "school_district"):
                engine.compute(single(60000, school_district=code))

    def test_income_source(self):
        for code in ("0", "13", "x", None):
            with self.assertRaisesRegex(engine.InputError, "income_source"):
                engine.compute(single(60000, income_source=code))

    def test_more_than_the_form_holds(self):
        for key, gifts in (("endowment_gifts", [fund(name=n) for n in "ABCD"]), ("private_school_gifts", [school(50, name=n) for n in "ABCD"]), ("maternity_home_gifts", [home(50, n) for n in "ABCD"])):
            self.assertIn("three", stop(single(100000, credits={key: gifts})))

    def test_claimed_as_a_dependent(self):
        """The form doesn't ask. It only matters for the federal deduction, and for what they'd have had."""
        r = single(20000)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(line(r, "18"), 4250)
        r = pair(60000, 60000)
        r["spouse"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(line(r, "18"), 88500)


@unittest.skipIf(setup_state.ready(2025, "ND"), "forms not downloaded")
class Paper(unittest.TestCase):
    def pages(self, r, private=None):
        x = everything(r)
        private = prepare.clean_private({"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654", "routing": "021000021", "account": "000123456789", "account_type": "checking"} if private is None else private, x["federal"]["deps"])
        s = STATES["ND"]
        return [(n, None if p is None else " ".join(q.extract_text() for q in p)) for n, p in s.forms(r, x["federal"], x["states"]["ND"], private, FOLDER)], s.filing(r, x["federal"], x["states"]["ND"], private)

    def test_example(self):
        forms, how = self.pages(example())
        self.assertEqual([n for n, _ in forms], ["Form ND-1", "a copy of your federal return"])
        for text in ("91,362", "08", "001", "000-12-3456", "Maria T", "021000021"):
            self.assertIn(text, forms[0][1])
        self.assertIn("58506-5621", " ".join(how["address"]))
        self.assertIn("staple", how["stack"])

    def test_minus_sign(self):
        """Page 11: a minus sign to the left of the number, not parentheses."""
        self.assertIn("-5,750", self.pages(single(10000))[0][0][1])

    def test_order(self):
        credits = {"endowment_gifts": [fund()], "private_school_gifts": [school(50, made_in_2026=True)], "maternity_home_gifts": [home(50)], "family_care": care(3000)}
        forms, how = self.pages(single(65900, credits=credits, subtractions={"organ_donation": 100}))
        self.assertEqual([n for n, _ in forms], ["Form ND-1", SA, TC, FC, QEC, PSC, MCP, "a copy of your federal return"])
        self.assertNotIn("0.20", forms[3][1])          # line 5 has the decimal point printed on it
        self.assertRegex(forms[3][1], r"\b20\b")
        self.assertIn("relative's Social Security number", " ".join(how["write"]))
        self.assertIn("2026", " ".join(how["attach"]))

    def test_voucher(self):
        forms, how = self.pages(single(300000, subtractions={"stillborn_child": True}))
        self.assertEqual([n for n, _ in forms], ["Form ND-1", SA, "a copy of your federal return", "Form ND-1PRV"])
        self.assertIn("certificate", " ".join(how["write"]))
        self.assertIn("ND State Tax Commissioner", how["pay"])


class Extension(unittest.TestCase):
    def test_federal_extension(self):
        """It has to be on the return, even when nothing was paid with it."""
        for yes in (False, True):
            r = json.loads((ROOT / "examples/states/nd.json").read_text())
            r["north_dakota"]["federal_extension"] = yes
            x = engine.compute(copy.deepcopy(r))
            st = x["states"]["ND"]
            self.assertEqual(st["extension"], yes)


if __name__ == "__main__":
    unittest.main()
