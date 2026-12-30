"""Retirement income, Social Security, unemployment, state refunds, HSAs and adjustments."""
import json
import re
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/do-my-taxes/scripts"))
import engine as e  # noqa: E402
import income  # noqa: E402

FED = e.load(2025, "federal")


def example(name="single", **changes):
    r = json.loads((ROOT / "examples" / f"{name}.json").read_text())
    r.update(changes)
    return r


def fed(r):
    return e.compute(r)["federal"]


def lines(r):
    return fed(r)["f1040"]


def born(r, when, who="taxpayer"):
    r[who]["birth_date"] = when
    return r


def r1099(**x):
    return {"payer": "Example Fund", "owner": "taxpayer", "kind": "ira", "code": "7", "box1": 10000, "nondeductible_contributions": False,
            "converted_to_roth": False, **x}


def account(**x):
    return {"owner": "taxpayer", "coverage_by_month": ["self"] * 12, "contributions": 0, "distributions": 0, "failed_testing_period": False,
            "funded_from_ira": False, "disabled": False, **x}


class Case(unittest.TestCase):
    def stops(self, r, text, kind=e.Unsupported):
        with self.assertRaises(kind) as c:
            e.compute(r)
        self.assertIn(text, str(c.exception))


class SocialSecurity(Case):
    def test_publication_915_examples(self):
        """Examples 1 to 3, with the filled-in worksheets."""
        for net, other, less, status, taxable in ((5980, 28990, 0, "single", 2990), (5600, 29750, 1000, "mfj", 0), (10000, 40500, 0, "mfj", 6275)):
            self.assertEqual(income.taxable_benefits(net, other, 0, less, status, FED), taxable)

    def test_never_more_than_85_percent(self):
        self.assertEqual(income.taxable_benefits(20000, 200000, 0, 0, "single", FED), 17000)

    def test_exempt_interest_counts(self):
        self.assertGreater(income.taxable_benefits(20000, 20000, 5000, 0, "single", FED), income.taxable_benefits(20000, 20000, 0, 0, "single", FED))

    def test_on_the_return(self):
        r = born(example(ssa_1099=[{"owner": "taxpayer", "box5": 20000, "includes_earlier_years": False}]), "1955-01-10")
        F = lines(r)
        self.assertEqual((F["6a"], F["6b"], F["9"]), (20000, 17000, 75000))

    def test_paid_back_more(self):
        self.stops(example(ssa_1099=[{"owner": "taxpayer", "box5": -50}]), "Publication 915")


class Retirement(Case):
    def test_fully_taxable_leaves_line_a_blank(self):
        F = lines(example(retirement_income=[r1099()]))
        self.assertNotIn("4a", F)
        self.assertEqual(F["4b"], 10000)

    def test_rollover(self):
        F = lines(example(retirement_income=[r1099(rolled_over=10000), r1099(kind="pension", code="G", box1=5000, box2a=0)]))
        self.assertEqual((F["4a"], F["4b"], F["4c_rollover"], F["5a"], F["5b"], F["5c_rollover"]), (10000, 0, True, 5000, 0, True))

    def test_early_withdrawal(self):
        x = fed(example(retirement_income=[r1099(kind="pension", code="1", box2a=10000, early_exception=False)]))
        self.assertEqual((x["s2"]["8"], x["f1040"]["23"]), (1000, 1000))
        self.stops(example(retirement_income=[r1099(code="1", early_exception=True)]), "Form 5329")

    def test_direct_charity_gift(self):
        r = born(example(retirement_income=[r1099(charity_direct=4000)]), "1950-01-10")
        self.assertEqual((lines(r)["4a"], lines(r)["4b"]), (10000, 6000))
        self.stops(born(r, "1955-07-02"), "70 and a half", e.InputError)
        self.assertEqual(lines(born(r, "1955-06-30"))["4b"], 6000)

    def test_stops(self):
        for x, text in ((dict(nondeductible_contributions=True), "Form 8606"), (dict(converted_to_roth=True), "Form 8606"), (dict(code="T"), "code T"),
                        (dict(kind="pension", box2a=""), "Simplified Method")):
            self.stops(example(retirement_income=[r1099(**x)]), text)
        r = r1099()
        del r["nondeductible_contributions"]
        self.stops(example(retirement_income=[r]), "nondeductible_contributions", e.InputError)

    def test_no_wages_needed(self):
        r = born(example(w2s=[], retirement_income=[r1099(box1=40000, federal_withheld=3000)]), "1955-01-10")
        self.assertEqual((lines(r)["9"], lines(r)["25b"]), (40000, 3000))


class Refund(Case):
    base = dict(amount=1200, itemized_last_year=True, deducted_income_tax_last_year=True, unusual=False, line_5a=8000, line_5d=9000, line_5e=9000,
                line_17=20000, filing_status_last_year="single", age_or_blind_boxes_last_year=0)

    def taxed(self, **x):
        return income.refund({**self.base, **x}, FED)

    def test_worksheet(self):
        self.assertEqual(self.taxed(), 1200)
        self.assertEqual(self.taxed(line_17=15000), 400)            # only $400 over last year's $14,600
        self.assertEqual(self.taxed(line_17=14000), 0)
        self.assertEqual(self.taxed(line_5d=10700, line_5e=10000), 500)     # $700 of the tax did nothing because of the cap
        self.assertEqual(self.taxed(itemized_last_year=False), 0)
        self.assertEqual(self.taxed(deducted_income_tax_last_year=False), 0)

    def test_on_the_return(self):
        x = fed(example(state_refund=self.base))
        self.assertEqual((x["s1"]["1"], x["f1040"]["8"]), (1200, 1200))
        self.stops(example(state_refund={**self.base, "unusual": True}), "Publication 525")


class Unemployment(Case):
    def test_repaid(self):
        x = fed(example(unemployment=[{"owner": "taxpayer", "amount": 6000, "repaid": 500, "federal_withheld": 600}]))
        self.assertEqual((x["s1"]["7"], x["s1"]["7_repaid"], x["f1040"]["25b"]), (5500, 500, 600))


class HealthSavings(Case):
    def form(self, r=None, **x):
        return fed((r or example)(hsa=[account(**x)]) if r is None else r)["hsa"]["taxpayer"]

    def test_deduction(self):
        r = example(hsa=[account(contributions=3000)])
        r["w2s"][0]["box12"] = {"W": 1000}
        x = fed(r)
        self.assertEqual([x["hsa"]["taxpayer"][k] for k in ("3", "8", "9", "12", "13")], [4300, 4300, 1000, 3300, 3000])
        self.assertEqual(x["f1040"]["10"], 3000)

    def test_too_much(self):
        self.stops(example(hsa=[account(contributions=4301)]), "limit is $4,300")

    def test_part_of_the_year(self):
        half = ["self"] * 6 + ["none"] * 6
        self.assertEqual(self.form(coverage_by_month=half)["3"], 2150)
        r = example(hsa=[account(coverage_by_month=half[::-1], contributions=4300)])
        self.assertEqual(fed(r)["hsa"]["taxpayer"]["13"], 4300)     # covered in December
        self.assertTrue(any("December 2026" in n for n in e.compute(r)["notes"]))

    def test_catch_up_at_55(self):
        r = born(example(hsa=[account(contributions=5300)]), "1970-12-31")
        self.assertEqual(fed(r)["hsa"]["taxpayer"]["13"], 5300)

    def test_spent_on_something_else(self):
        x = fed(example(hsa=[account(distributions=1000, medical_expenses=400)]))
        self.assertEqual((x["s1"]["8f"], x["s2"]["17c"], x["f1040"]["23"]), (600, 120, 120))
        r = born(example(hsa=[account(distributions=1000, medical_expenses=400)]), "1955-01-10")
        self.assertIsNone(fed(r)["s2"])

    def test_code_w_needs_an_entry(self):
        r = example()
        r["w2s"][0]["box12"] = {"W": 1000}
        self.stops(r, "code W", e.InputError)

    def test_couple_shares_the_family_limit(self):
        r = example("family", states=[], hsa=[account(coverage_by_month=["family"] * 12, contributions=4000),
                                               account(owner="spouse", coverage_by_month=["family"] * 12, contributions=4275)])
        self.assertEqual([x["8"] for x in fed(r)["hsa"].values()], [4275, 4275])


class Adjustments(Case):
    def test_student_loan(self):
        self.assertEqual(income.student_loan({"student_loan_interest": 800}, 185000, "mfj", False, FED), 400)      # Publication 970 example
        self.assertEqual(income.student_loan({"student_loan_interest": 3000}, 60000, "single", False, FED), 2500)
        self.assertEqual(income.student_loan({"student_loan_interest": 3000}, 100000, "single", False, FED), 0)

    def test_educator_limit_is_per_person(self):
        x = fed(example("family", states=[], adjustments={"educator_expenses": {"taxpayer": 500, "spouse": 120}}))
        self.assertEqual(x["s1"]["11"], 420)

    def ira(self, wages, **x):
        r = example(adjustments={"ira": {"taxpayer": {"traditional": 7000, "roth": 0, "covered_by_work_plan": True, **x}}})
        r["w2s"][0].update(box1=wages, box3=wages, box4=round(wages * .062, 2), box5=wages, box6=round(wages * .0145, 2))
        return r

    def test_ira(self):
        self.assertEqual(fed(self.ira(79000))["s1"]["20"], 7000)
        self.assertEqual(fed(self.ira(150000, covered_by_work_plan=False))["s1"]["20"], 7000)
        self.stops(self.ira(84000), "Only $3,500")
        self.assertEqual(fed(self.ira(84000, traditional=3500))["s1"]["20"], 3500)
        self.stops(self.ira(88900), "Only $200")
        self.stops(self.ira(90000), "Only $0")
        self.stops(self.ira(60000, traditional=7001), "more than $7,000")

    def test_questions_cannot_be_skipped(self):
        for key in income.REQUIRED:
            r = example()
            del r[key]
            self.stops(r, key, e.InputError)


class California(Case):
    def state(self, **x):
        r = example("reseller", businesses=[], sales=[], digital_income=[], digital_assets=False, **x)
        r["california"].update(military_retirement_pay=False, hsa_investments_sold=False, hsa_interest=0, hsa_dividends=0)
        return r

    def test_not_taxed_there(self):
        r = self.state(ssa_1099=[{"owner": "taxpayer", "box5": 20000, "includes_earlier_years": False}],
                       unemployment=[{"owner": "taxpayer", "amount": 3000}])
        L = e.compute(r)["california"]["f540"]
        self.assertEqual((L["13"], L["14"], L["17"]), (78000, 20000, 58000))

    def test_hsa_is_not_recognized(self):
        r = self.state(hsa=[account(contributions=2000)])
        r["w2s"][0]["box12"] = {"W": 1000}
        r["w2s"][0]["state"][0]["wages"] = 59000
        r["california"]["hsa_interest"] = 25
        x = e.compute(r)["california"]
        self.assertEqual((x["f540"]["13"], x["f540"]["14"], x["f540"]["16"], x["f540"]["17"]), (56000, 0, 3025, 59025))
        self.assertEqual((x["sca"]["27_B"], x["sca"]["27_C"]), (-2000, 1025))

    def test_early_withdrawal(self):
        L = e.compute(self.state(retirement_income=[r1099(code="1", early_exception=False)]))["california"]
        self.assertEqual((L["f540"]["63"], L["early"]["taxpayer"]["4"], L["f540"]["64"] - L["f540"]["48"]), (250, 250, 250))

    def test_out_of_state_bonds(self):
        r = self.state(tax_exempt_interest=[{"payer": "Fund", "amount": 700, "california_exempt": 500}])
        self.assertEqual(e.compute(r)["california"]["f540"]["16"], 200)


class Packet(unittest.TestCase):
    def pages(self, r):
        import packet
        import setup_state
        cache = setup_state.folder(2025, "california")
        if not (cache / "2025-3805p.pdf").exists():
            r["states"] = []
        return packet.build(r, e.compute(r), {}, lambda key: setup_state.folder(2025, key), date(2026, 3, 1))

    def test_every_new_line_has_a_place(self):
        """fill() raises if a value has nowhere to go."""
        import io
        from pypdf import PdfReader
        r = example("retiree")
        r["retirement_income"].append(r1099(owner="spouse", kind="pension", code="G", box1=5000, box2a=0))
        text = " ".join(p.extract_text() for p in PdfReader(io.BytesIO(self.pages(r))).pages)
        self.assertIn("Form 8889", text)
        r = example("reseller", retirement_income=[r1099(code="1", early_exception=False)], state_refund=Refund.base,
                    unemployment=[{"owner": "taxpayer", "amount": 900, "repaid": 100}], hsa=[account(contributions=1000, distributions=900, medical_expenses=100)],
                    adjustments={"student_loan_interest": 600, "educator_expenses": {"taxpayer": 200}})
        r["california"].update(military_retirement_pay=False, hsa_investments_sold=False, hsa_interest=4, hsa_dividends=3)
        text = " ".join(p.extract_text() for p in PdfReader(io.BytesIO(self.pages(r))).pages)
        self.assertTrue(re.search("Student loan interest, deducted", text))


if __name__ == "__main__":
    unittest.main()
