"""Tax year 2026, which is an estimate until the IRS posts every form. Expected numbers are from IRS documents or worked by hand."""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal as D
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/do-my-taxes/scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import engine as e  # noqa: E402
import formmap  # noqa: E402
import packet  # noqa: E402
from pypdf import PdfReader  # noqa: E402
from test_engine import example  # noqa: E402

FED = e.load(2026, "federal")


def return_2026(name="single", **changes):
    r = example(name, tax_year=2026, **changes)
    for k in ("taxpayer", "spouse"):
        if r.get(k):
            r[k]["citizen_or_authorized_to_work"] = True
    for x in (r.get("extra_deductions") or {}).get("car_loans") or []:
        x.update(first_owner=True, assembled_in_us=True)
    for s in r["sales"]:
        for k in ("sold", "acquired"):
            if s.get(k, "").startswith("2025"):
                s[k] = "2026" + s[k][4:]
    for b in r["businesses"]:
        if b.get("vehicle"):
            b["vehicle"]["business_miles"] = [300, 340]
    return r


def fed(r):
    return e.compute(r)["federal"]


class Amounts(unittest.TestCase):
    def test_publication_505_rate_schedules(self):
        """Tax at the bottom of each bracket, as printed in Publication 505 (2026)."""
        printed = {"single": {12400: "1240", 50400: "5800", 105700: "17966", 201775: "41024", 256225: "58448", 640600: "192979.25"},
                   "hoh": {17700: "1770", 67450: "7740", 105700: "16155", 201750: "39207", 256200: "56631", 640600: "191171"},
                   "mfj": {24800: "2480", 100800: "11600", 211400: "35932", 403550: "82048", 512450: "116896", 768700: "206583.50"}}
        printed["qss"] = printed["mfj"]
        for status, rows in printed.items():
            self.assertEqual([b[0] for b in FED["brackets"][status][1:]], list(rows))
            for income, tax in rows.items():
                self.assertEqual(e.bracket_tax(income, FED["brackets"][status]), D(tax), (status, income))

    def test_earned_income_credit_amounts_agree(self):
        """Rev. Proc. 2025-32 prints the start, the end and the maximum, which have to fit together."""
        x = FED["eitc"]
        for n in range(4):
            self.assertAlmostEqual(float(x["earned_income_amount"][n] * D(x["rate"][n]) / 100), x["maximum"][n], delta=1)
            for status in ("mfj", "other"):
                end = x["phaseout_starts"][status][n] + D(x["maximum"][n]) / D(x["phaseout_rate"][n]) * 100
                self.assertAlmostEqual(float(end), x["limits"][status][n], delta=8)

    def test_amt_amounts_agree(self):
        a = FED["amt"]
        self.assertEqual(a["less"], a["rate_change"] * (a["high"] - a["low"]) / 100)


class NewRules(unittest.TestCase):
    def test_charity_without_itemizing(self):
        for gift, allowed in ((300, 300), (1500, 1000)):
            F = fed(return_2026(itemized_deductions={"charity_cash": gift}))["f1040"]
            self.assertEqual((F["12e"], F["12f"], F["15"]), (16100, allowed, 58000 - 16100 - allowed))
        self.assertNotIn("12f", fed(example("single", itemized_deductions={"charity_cash": 300}))["f1040"])

    def test_goods_only_count_when_itemizing(self):
        self.assertNotIn("12f", fed(return_2026(itemized_deductions={"charity_noncash": 300}))["f1040"])

    def test_charity_floor_when_itemizing(self):
        f = fed(return_2026(itemized_deductions={"mortgage_interest": 18000, "mortgage_within_limits": True, "charity_cash": 1000}))
        self.assertTrue(f["itemized"])
        self.assertEqual(f["sa"]["14"], 1000 - 290)                     # 0.5% of 58,000
        self.assertNotIn("12f", f["f1040"])

    def test_mortgage_insurance(self):
        x = {"mortgage_interest": 18000, "mortgage_insurance": 1000, "mortgage_within_limits": True}
        self.assertEqual(fed(return_2026(itemized_deductions=x))["sa"]["8d"], 1000)
        r = return_2026(itemized_deductions=x)
        r["w2s"][0].update(box1=103500)
        self.assertEqual(fed(r)["sa"]["8d"], 600)                       # $3,500 over is four steps of 10%
        with self.assertRaises(e.InputError):
            fed(example("single", itemized_deductions=x))

    def test_state_tax_cap(self):
        self.assertEqual(fed(return_2026(itemized_deductions={"real_estate_tax": 60000}))["sa"]["5e"], 40400)

    def test_mileage_changes_in_july(self):
        self.assertEqual(fed(return_2026("reseller"))["sc"][0]["9"], 476)           # 300 x 72.5 cents + 340 x 76 cents
        r = return_2026("reseller")
        r["businesses"][0]["vehicle"]["business_miles"] = [640]
        with self.assertRaisesRegex(e.InputError, "2026-06-30"):
            fed(r)

    def test_smallest_business_deduction(self):
        r = return_2026("reseller")
        b = r["businesses"][0]
        for k in ("vehicle", "home_office", "inventory"):
            del b[k]
        b.update(gross_receipts=1300, returns=0, expenses={}, other_expenses=[])
        self.assertEqual(fed(r)["s8995"]["15"], 400)                    # 20% would be about $240
        b["gross_receipts"] = 900
        self.assertLess(fed(r)["s8995"]["15"], 400)

    def test_w2_codes_for_tips_and_overtime(self):
        r = return_2026()
        r["w2s"][0]["box12"] = {"TT": 2000}
        r["extra_deductions"] = {}
        with self.assertRaisesRegex(e.InputError, "qualified_overtime"):
            fed(r)
        r["extra_deductions"] = {"qualified_overtime": 2000}
        self.assertEqual(fed(r)["f1040"]["13b"], 2000)
        r = copy.deepcopy(r)
        r["tax_year"] = 2025
        with self.assertRaises(e.Unsupported):
            fed(r)


class EstimateOnly(unittest.TestCase):
    def test_no_california_yet(self):
        self.assertIn("2026", e.compute(return_2026("family"))["state_stops"]["CA"])

    def draft(self, r):
        """Run prepare.py --out, and return its output, the files it wrote and the text of each page."""
        with tempfile.TemporaryDirectory() as d:
            Path(d, "return.json").write_text(json.dumps(r))
            p = subprocess.run([sys.executable, str(ROOT / "skills/do-my-taxes/scripts/prepare.py"), f"{d}/return.json", "--out", f"{d}/out"],
                               capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            files = sorted(x.name for x in Path(d, "out").iterdir())
            return p.stdout, files, [x.extract_text() for x in PdfReader(Path(d, "out", files[0])).pages]

    def test_only_a_draft_is_written(self):
        out, files, pages = self.draft(return_2026())
        self.assertTrue(out.startswith("DRAFT for 2026"))
        self.assertEqual(files, ["2026-DRAFT-do-not-file.pdf"])
        for page in pages:
            self.assertIn("DO NOT FILE", page)
        self.assertNotIn("Mail", "".join(pages[:1]))

    def test_missing_forms_get_placeholders(self):
        r = return_2026("reseller", itemized_deductions={"mortgage_interest": 30000, "mortgage_within_limits": True})
        text = "\n".join(self.draft(r)[2])
        for form in ("Schedule A", "Form 8949", "Form 8995"):
            self.assertIn(f"{form}: placeholder", text)

    def test_every_sample_makes_a_draft(self):
        for name in ("single", "family", "reseller", "retiree"):
            self.assertGreater(len(self.draft(return_2026(name))[2]), 2, name)

    def test_new_questions(self):
        r = return_2026()
        r["taxpayer"]["citizen_or_authorized_to_work"] = False
        with self.assertRaises(e.Unsupported):
            fed(r)
        r = return_2026("family")
        r["extra_deductions"]["car_loans"][0]["assembled_in_us"] = False
        with self.assertRaises(e.InputError):
            fed(r)


class Lines(unittest.TestCase):
    """The 2026 forms renumbered some lines. Check where amounts land, by the label printed on the form."""

    def test_additional_medicare_tax_is_split(self):
        s = packet.new_schedule_2({"s2": {"4": 1000, "11": 90, "12": 38, "21": 1128}, "s8959": {"7": 50, "13": 40}})
        self.assertEqual((s["income_total"], s["wage_medicare"], s["21"]), (1078, 50, 1128))
        self.assertEqual(s["income_total"] + s["wage_medicare"], s["21"])

    def test_maps_point_at_real_fields(self):
        for year, forms in formmap.LATER.items():
            for form, fields in forms.items():
                have = {n.split(".")[-1].split("[")[0] for n in PdfReader(ROOT / f"skills/do-my-taxes/forms/{year}/{form}.pdf").get_fields()}
                for key, spots in fields.items():
                    for spot in (spots,) if isinstance(spots, str) else spots:
                        self.assertIn(spot.partition("/")[0].split("[")[0], have, (form, key))


if __name__ == "__main__":
    unittest.main()
