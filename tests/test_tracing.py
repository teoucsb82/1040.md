"""tracing.py: where every number came from. Every person and document here is made up."""
import csv
import io
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/do-my-taxes/scripts"))
import engine  # noqa: E402
import export  # noqa: E402


def example(name="family"):
    return json.loads((ROOT / f"examples/{name}.json").read_text(encoding="utf-8"))


class PrintedLines(unittest.TestCase):
    def test_same_lines_as_the_csv(self):
        for name in ("family", "reseller", "states/ut"):
            with self.subTest(name):
                result = engine.compute(example(name))
                sheet = list(csv.reader(io.StringIO(export.line_sheet(result))))[1:]
                rows = export.rows(result)
                self.assertEqual([(r.form + (f" #{r.copy}" if r.copy else ""), str(r.line), r.label, str(r.value)) for r in rows], [tuple(x) for x in sheet])

    def test_section_says_whose_line_it_is(self):
        rows = export.rows(engine.compute(example("states/ut")))
        self.assertEqual({r.section for r in rows}, {"federal", "UT"})
        self.assertEqual({r.section for r in rows if r.form == "Form TC-40"}, {"UT"})

    def test_two_businesses_are_told_apart(self):
        ret = example("reseller")
        ret["businesses"].append(dict(ret["businesses"][0], what="Repairs", code="811490"))
        rows = export.rows(engine.compute(ret))
        self.assertEqual({r.copy for r in rows if r.form == "Schedule C"}, {1, 2})
        self.assertEqual({r.copy for r in rows if r.form == "Form 1040"}, {0})


if __name__ == "__main__":
    unittest.main()
