"""The corporate skill. Expected numbers were worked out by hand from the form instructions and statutes. Every company is made up."""
import copy
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from decimal import Decimal as D
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader

from test_privacy import DOWNLOADER, problems

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills/do-corporate-taxes/scripts"
MINE = [p.stem for p in SCRIPTS.glob("*.py")]


def load_skill():
    """Both skills name their modules the same way, so load these and put the others back."""
    before = {m: sys.modules.pop(m) for m in MINE if m in sys.modules}
    sys.path.insert(0, str(SCRIPTS))
    try:
        import common, engine, formmap, packet, prepare, setup_california  # noqa: E401
        return common, engine, formmap, packet, prepare, setup_california
    finally:
        sys.path.remove(str(SCRIPTS))
        for m in MINE:
            sys.modules.pop(m, None)
        sys.modules.update(before)


common, engine, formmap, packet, prepare, setup = load_skill()
READY = not setup.ready(2025)


def sample(name="startup"):
    return json.loads((ROOT / f"examples/corporate/{name}.json").read_text(encoding="utf-8"))


def federal(ret):
    return engine.compute(ret)["federal"]


class Federal(unittest.TestCase):
    def test_startup(self):
        fed = federal(sample())
        F = fed["f1120"]
        # Start-up 9,000: 5,000 now, then 4,000 / 180 x 6 months (July to December) = 133. Organizing 3,200 all now.
        self.assertEqual(fed["amortization"]["total"], 133)
        self.assertEqual(F["26"], 3181 + 420 + 96 + 5000 + 3200 + 155 + 21000 + 133)
        self.assertEqual((F["28"], F["30"], F["31"]), (-21173, -21173, 0))

    def test_shop(self):
        F = federal(sample("shop"))["f1120"]
        self.assertEqual((F["2"], F["3"], F["11"]), (64000, 146600, 146695))
        self.assertEqual((F["27"], F["28"], F["29a"], F["30"]), (100790, 45905, 9500, 36405))
        self.assertEqual((F["31"], F["33"], F["35"]), (7645, 5000, 2645))

    def test_startup_costs_shrink_over_50000(self):
        r = sample()
        r["expenses"].update(startup_costs=53000, organization_costs=60000)
        am = federal(r)["amortization"]
        self.assertEqual([a for _, a in am["now"]], [2000, 0])
        self.assertEqual([x["amount"] for x in am["rows"]], [1700, 2000])       # 51,000 / 180 x 6 and 60,000 / 180 x 6

    def test_old_startup_costs(self):
        r = sample("shop")
        r["earlier_startup_costs"] = [{"total_cost": 8600}]
        self.assertEqual(federal(r)["amortization"]["old"], 240)                # 3,600 / 180 x 12
        r["business_opened"] = "2010-05-02"                                     # months 177 to 180 are left
        self.assertEqual(federal(r)["amortization"]["old"], 80)

    def test_not_open_yet(self):
        r = sample()
        r["business_opened"] = None
        with self.assertRaisesRegex(common.InputError, "advertising, meals, other|startup_costs"):
            engine.compute(r)
        r["income"] = {}
        r["expenses"] = {"startup_costs": 9000, "research_us": 21000}
        out = engine.compute(r)
        self.assertEqual(out["federal"]["f1120"]["28"], -21000)
        self.assertIn("$9,000", " ".join(out["notes"]))
        self.assertEqual(out["california"]["new_loss_type"], "GEN")

    def test_loss_limit_is_80_percent(self):
        r = sample("shop")
        r["expenses"]["charity"] = 0
        r["loss_carryovers"]["federal"] = [{"year": 2023, "amount": 30000}, {"year": 2024, "amount": 30000}]
        fed = federal(r)
        self.assertEqual(fed["f1120"]["29a"], 37924)                            # 47,405 x 80%
        self.assertEqual([x["left"] for x in fed["losses"]], [0, 22076])
        r["loss_carryovers"]["federal"][0]["year"] = 2017
        with self.assertRaises(common.Unsupported):
            engine.compute(r)

    def test_charity(self):
        r = sample("shop")
        r["loss_carryovers"] = {}
        r["expenses"]["charity"] = 9000
        r["charity_carryovers"] = {"federal": [{"year": 2020, "amount": 500}, {"year": 2019, "amount": 700}]}
        fed = federal(r)
        self.assertEqual(fed["f1120"]["19"], 4741)                              # 10% of 47,405
        self.assertEqual(fed["gifts_left"], [(2025, 4259)])                     # 2020 has had its five years
        r["loss_carryovers"] = {"federal": [{"year": 2024, "amount": 2000}]}
        with self.assertRaises(common.Unsupported):
            engine.compute(r)

    def test_no_charity_deduction_in_a_loss_year(self):
        r = sample()
        r["expenses"]["charity"] = 400
        fed = federal(r)
        self.assertEqual((fed["f1120"]["19"], fed["gifts_left"]), (0, [(2025, 400)]))

    def test_personal_holding_company(self):
        r = sample()
        r["income"] = {"receipts": 100, "interest": 400}
        fed = federal(r)
        self.assertEqual(fed["ph"]["26"], 0)
        r["expenses"] = {}
        with self.assertRaisesRegex(common.Unsupported, "personal holding company"):
            engine.compute(r)
        r["owners"] = [{"name": f"Holder {i}", "kind": "individual", "percent": 9, "us_person": True} for i in range(11)]
        self.assertIsNone(federal(r)["ph"])

    def test_size_and_owner_stops(self):
        r = sample()
        r["total_assets_at_year_end"] = 250000
        with self.assertRaises(common.Unsupported):
            engine.compute(r)
        for change in ({"us_person": False}, {"kind": "entity"}):
            r = sample()
            r["owners"][0].update(change)
            with self.assertRaises(common.Unsupported):
                engine.compute(r)

    def test_every_screening_answer(self):
        for k in engine.SCREENING:
            r = sample()
            r["screening"][k] = True
            with self.assertRaises(common.Unsupported):
                engine.compute(r)
            del r["screening"][k]
            with self.assertRaises(common.InputError):
                engine.compute(r)

    def test_unknown_entries_and_years(self):
        r = sample()
        r["expenses"]["travl"] = 100
        with self.assertRaisesRegex(common.InputError, "travl"):
            engine.compute(r)
        r = sample()
        r["tax_year"] = 2026
        with self.assertRaises(common.Unsupported):
            engine.compute(r)


class California(unittest.TestCase):
    def test_shop(self):
        ca = engine.compute(sample("shop"))["california"]
        L = ca["form100"]
        # 45,905 plus the 800 state tax and the 1,500 gift, less the gift again. Then 7,900 of old losses.
        self.assertEqual((L["3"], L["8"], L["14"], L["18"], L["19"], L["22"]), (800, 1500, 1500, 46705, 7900, 38805))
        self.assertEqual((L["30"], L["40"]), (3430, 2630))

    def test_minimum_tax(self):
        r = sample()
        self.assertEqual(engine.compute(r)["california"]["form100"]["30"], 0)
        for k in ("registered_with_secretary_of_state", "first_california_year"):
            x = copy.deepcopy(r)
            x["california"][k] = False
            self.assertEqual(engine.compute(x)["california"]["form100"]["30"], 800)

    def test_new_loss_type(self):
        r = sample()
        self.assertEqual(engine.compute(r)["california"]["new_loss_type"], "NB")
        r["company"]["date_incorporated"], r["business_opened"] = "2020-01-02", "2020-02-01"
        r["california"]["first_california_year"] = False
        r["expenses"].update(startup_costs=0, organization_costs=0)
        self.assertEqual(engine.compute(r)["california"]["new_loss_type"], "ESB")

    def test_stop_keeps_the_federal_return(self):
        r = sample()
        r["california"]["all_income_from_california"] = False
        out = engine.compute(r)
        self.assertIsNone(out["california"])
        self.assertIn("Schedule R", out["state_stops"]["CA"])

    def test_missing_state_is_named(self):
        r = sample()
        r["states"] = []
        self.assertEqual(set(engine.compute(r)["state_stops"]), {"CA", "DE"})


class Delaware(unittest.TestCase):
    def tax(self, stock, issued, assets, **more):
        r = sample("shop")
        r["delaware"].update(stock=[{"name": f"Class {i}", "authorized": n, "par_value": p} for i, (n, p) in enumerate(stock)], issued_shares=issued, gross_assets=assets, **more)
        return engine.compute(r)["delaware"]

    def test_authorized_shares(self):
        for n, tax in ((5000, 175), (5001, 250), (10000, 250), (10001, 335), (20000, 335), (20001, 420), (10000000, 85165)):
            self.assertEqual(self.tax([(n, 1)], 0, 0)["by_shares"], tax)

    def test_assumed_par_value(self):
        # 1,000,000 / 485,000 = 2.061856 a share. Class A uses that, class B its higher $5 par: 3,311,856, which rounds up to 4 million.
        de = self.tax([(1000000, 1), (250000, 5)], 485000, 1000000)
        self.assertEqual((round(de["capital"]), de["by_value"]), (3311856, 1600))
        self.assertEqual(self.tax([(10000000, "0.0001")], 8000000, 50000)["tax"], 400)

    def test_no_par(self):
        self.assertEqual(self.tax([(5000, None)], 100, 1000)["by_value"], 400)          # the $400 minimum
        self.assertEqual(self.tax([(30000, None)], 100, 1000)["by_value"], 250 + 85 * 2)  # $3 million of assumed capital

    def test_part_year_and_no_business(self):
        de = engine.compute(sample())["delaware"]
        self.assertEqual(de["part_of_year"], D(297) / 365)
        self.assertEqual((de["tax"], de["total"]), (325, 375))
        self.assertEqual(self.tax([(5000, 1)], 0, 0, did_any_business=False)["tax"], 88)

    def test_issued_over_authorized(self):
        with self.assertRaises(common.InputError):
            self.tax([(1000, 1)], 1001, 0)


class Packet(unittest.TestCase):
    @unittest.skipUnless(READY, "California forms aren't downloaded")
    def test_samples_print(self):
        for name in ("startup", "shop"):
            r = sample(name)
            private = {"ein": "00-1234567", "owner_ssns": {r["owners"][0]["name"]: "000001111"}}
            pdf = PdfReader(BytesIO(packet.build(r, engine.compute(r), private, setup.folder(2025), date(2026, 3, 1))))
            pages = [p.extract_text() for p in pdf.pages]
            self.assertTrue(all(p.get("/Annots") is None for p in pdf.pages))
            text = "\n".join(pages)
            self.assertIn("00-1234567", text)
            self.assertIn("000-00-1111", text)
            self.assertIn("Ogden, UT 84201-0012", text)
            self.assertIn("e-file", text)
            self.assertNotIn("deadline has passed", text)
            start, end = map(int, re.search(r"Pages (\d+) to (\d+): federal forms", pages[0].replace("\n", " ")).groups())
            self.assertIn("Form 1120, tax year 2025", pages[start - 2])
            self.assertIn("Statement for Form 1120", pages[end - 1])

    def test_every_situation_prints(self):
        def change(name, **more):
            r = sample(name)
            for k, v in more.items():
                r[k].update(v)
            return r
        cases = [change("startup", income={"receipts": 0, "refunds_to_customers": 0, "interest": 9}, expenses={"startup_costs": 90000, "organization_costs": 80000}),
                 change("startup", income={"money_market_dividends": 40, "tax_exempt_interest": 7, "other": [{"what": "Rebate", "amount": 5}]}),
                 change("shop", payments={"estimated": 20000, "keep_overpayment_for_next_year": 100})]
        for r in cases:
            r["states"] = []
            private = {"routing": "011000015", "account": "123456", "account_type": "checking"}
            out = engine.compute(r)
            for today in (date(2026, 3, 1), date(2026, 12, 1)):
                self.assertGreater(len(PdfReader(BytesIO(packet.build(r, out, private, None, today))).pages), 8)

    def test_maps_match_the_forms(self):
        pdfkit = packet.pdfkit
        for name, path in {f: SCRIPTS.parent / f"forms/2025/{f}.pdf" for f in formmap.MAPS if f.startswith("f")}.items():
            have = {}
            for page in PdfReader(str(path)).pages:
                for n, _, states, _, _ in pdfkit.widgets(page):
                    have.setdefault(n, set()).update(states)
            for key, spot in formmap.MAPS[name].items():
                field, _, state = spot.partition("/")
                self.assertIn(field, have, f"{name} {key}")
                if state:
                    self.assertIn(state, have[field], f"{name} {key}")


@unittest.skipUnless(READY, "California forms aren't downloaded")
class CaliforniaBoxes(unittest.TestCase):
    def test_lines_match_the_labels_in_the_form(self):
        tips = {}
        for page in PdfReader(setup.folder(2025) / "2025-100.pdf").pages:
            for a in page.get("/Annots") or []:
                a = a.get_object()
                parent = a["/Parent"].get_object() if "/Parent" in a else {}
                tips[a.get("/T") or parent.get("/T")] = str(a.get("/TU") or parent.get("/TU") or "")
        numbered = [k for k in formmap.F100 if k.isdigit()]
        self.assertGreater(len(numbered), 35)
        for key in numbered:
            self.assertRegex(tips[formmap.F100[key]], rf"Line {key}\.")
        self.assertIn("percentage", tips[formmap.F100["rate"]])


class Private(unittest.TestCase):
    def test_no_network_or_programs(self):
        for path in SCRIPTS.glob("*.py"):
            if path.name != DOWNLOADER:
                self.assertEqual(problems(path.read_text(encoding="utf-8")), [], path.name)

    def test_numbers_are_caught(self):
        for where, value in (("name", "Fake 000-12-3456"), ("name", "00-1234567"), ("ein", "x"), ("name", "000123456")):
            r = sample()
            r["company"][where] = value
            self.assertTrue(prepare.find_private(r))
        self.assertEqual(prepare.find_private(sample()), [])

    def test_command_line(self):
        def run(ret, *args):
            path = Path(tmp) / "company.json"
            path.write_text(json.dumps(ret), encoding="utf-8")
            return subprocess.run([sys.executable, str(SCRIPTS / "prepare.py"), str(path), *args], capture_output=True, text=True)
        with tempfile.TemporaryDirectory() as tmp:
            r = sample()
            r["states"] = ["DE"]
            done = run(r, "--out", tmp)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn("CA NOT prepared", done.stdout)
            pdf = Path(tmp) / "2025-corporate-tax-packet.pdf"
            if os.name == "posix":
                self.assertEqual(pdf.stat().st_mode & 0o77, 0)
            r["company"]["ein"] = "00-7654321"
            bad = run(r, "--check")
            self.assertEqual(bad.returncode, 2)
            self.assertNotIn("7654321", bad.stdout + bad.stderr)
            r = sample()
            r["screening"]["fiscal_year"] = True
            self.assertEqual(run(r, "--check").returncode, 4)
