"""Checks every list in data/2025/trace against the tax code: nothing missing, formulas give the printed numbers, and no input left out.

python3 -m unittest discover tests -k test_ut      one return
python3 tests/test_trace_lists.py UT               the same, with counts and the lines no made-up return reaches
"""
import copy
import json
import random
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "skills/do-my-taxes/scripts"), str(ROOT / "tools")]
from reportlab.pdfgen import canvas  # noqa: E402

import check_trace  # noqa: E402
import engine  # noqa: E402
import export  # noqa: E402
import tracing  # noqa: E402
from export import Row  # noqa: E402
from states import STATES  # noqa: E402

MORE = ROOT / "tests/trace_cases"       # {section}.json: [{"like": "family", "change": {...}}], for lines the examples don't reach


def merge(x, change):
    """change laid over x. Lists and simple answers replace what was there. {"[1]": {...}} changes one entry of a list."""
    if isinstance(change, dict) and isinstance(x, list):
        x = list(x)
        for k, v in change.items():
            x[int(k.strip("[]")) - 1] = merge(x[int(k.strip("[]")) - 1], v)
        return x
    if not isinstance(change, dict) or not isinstance(x, dict):
        return copy.deepcopy(change)
    return {**x, **{k: merge(x.get(k), v) for k, v in change.items()}}


def load(name):
    return json.loads((ROOT / f"examples/{name}.json").read_text(encoding="utf-8"))


def cases(section):
    """[(name, return)] that have this section."""
    if section == "federal":
        names = [f"{p.parent.name}/{p.stem}" if p.parent.name == "states" else p.stem for p in sorted((ROOT / "examples").glob("*.json")) + sorted((ROOT / "examples/states").glob("*.json"))]
    else:
        names = ["family" if section == "CA" else f"states/{section.lower()}"]
    out = [(n, load(n)) for n in names]
    more = MORE / f"{'federal' if section == 'federal' else STATES[section].KEY}.json"
    if more.exists():
        out += [(f"case {i}", merge(load(x["like"]), x["change"])) for i, x in enumerate(json.loads(more.read_text(encoding="utf-8")), 1)]
    if section == "federal":
        for _, r in out:
            r["states"] = []
    return out


def put(ret, place, value):
    """A copy of the return with one answer changed. place is like w2s[1].box1."""
    ret = copy.deepcopy(ret)
    at, steps = ret, [s for s in place.replace("[", ".[").split(".") if s]
    for s in steps[:-1]:
        at = at[int(s[1:-1]) - 1 if s[0] == "[" else s]
    s = steps[-1]
    at[int(s[1:-1]) - 1 if s[0] == "[" else s] = value
    return ret


def broken(lst, sources):
    """What's wrong with the entries themselves."""
    out = []
    for form, lines in lst.items():
        for line, x in lines.items():
            def bad(why):
                out.append(f"{form} line {line}: {why}")
            if ("how" in x) == ("say" in x):
                bad("needs how or say, and not both")
            elif "how" in x and ("from" in x or "lines" in x):
                bad("a formula names its own lines")
            elif "say" in x and not ("from" in x or "lines" in x):
                bad("say what it comes from, in from or lines")
            if set(x) - {"how", "say", "from", "lines", "rule", "label", "count"}:
                bad(f"doesn't use {sorted(set(x) - {'how', 'say', 'from', 'lines', 'rule', 'label', 'count'})}")
            try:
                tracing.used(x)
            except ValueError as e:
                bad(str(e))
            rule = x.get("rule") or {}
            if rule.get("source") not in sources:
                bad(f"rule source {rule.get('source')} isn't in the data file's sources")
            if not 3 <= len(str(rule.get("quote") or "").split()) <= 15:
                bad("the rule needs a quote of 3 to 15 words")
            if bool(rule.get("page")) == bool(rule.get("section")):
                bad("the rule needs a page or a section, and not both")
    return out


def check(section, lists, returns, compute=engine.compute, labels=None, sources=None):
    """(what's wrong, counts). A problem is named once, with the first return that shows it."""
    lst, wrong, n = lists[section], {}, {"returns": 0, "stopped": 0, "moved": 0}
    reached = set()
    for x in broken(lst, sources or {}):
        wrong.setdefault(x, "")
    for form, lines in (labels or {}).items():
        for line in lines:
            if str(line) not in lst.get(form, {}):
                wrong.setdefault(f"{form} line {line}: missing", "")
    behind, done = {}, {}

    def back(form, line):
        if (form, line) not in behind:
            try:
                behind[form, line] = tracing.back_to(lists, section, form, line, done=done)
            except ValueError as e:
                wrong.setdefault(f"{form} line {line}: {e}", "")
                behind[form, line] = None
        return behind[form, line]

    def run(ret, name):
        try:
            result = compute(ret)
        except (engine.InputError, engine.Unsupported):
            result = None
        if result is None or section != "federal" and section not in result["states"]:
            n["stopped"] += 1
            return None
        n["returns"] += 1
        rows = result["rows"] if "rows" in result else export.rows(result)
        tab = tracing.table(rows)
        done = set()
        for r in rows:
            if r.section != section:
                continue
            form, copy_of = tracing.form_and_copy(r)
            line = tracing.key(r)
            reached.add((form, line))
            if (form, line, copy_of) in done:
                continue
            done.add((form, line, copy_of))
            item = tracing.entry(lst, r)
            if item is None:
                wrong.setdefault(f"{form} line {line}: missing", name)
                continue
            if section == "federal" and not r.label and not item.get("label"):
                wrong.setdefault(f"{form} line {line}: needs a label", name)
            try:
                got = tracing.redo(tab, r, item, lists)
            except ValueError:
                continue                                    # broken() has it already
            real = tab[section, form][copy_of][line]
            if got is not None and got != real:
                wrong.setdefault(f"{form} line {line}: {item['how']} gives {got}, not {real}", name)
        return {(form, line, c): v for (s, form), copies in tab.items() if s == section for c, x in copies.items() for line, v in x.items()}

    for name, ret in returns:
        before = run(ret, name)
        if before is None:
            wrong.setdefault(f"{name}: the return stops", "")
            continue
        numbers = [p for p, x in tracing.inputs(ret).items() if tracing.is_number(x) and p != "tax_year"]
        for place in numbers:
            x, small = tracing.inputs(ret)[place], tracing.NOT_DOLLARS.search(tracing.pattern(place))
            seen = {k: {v} for k, v in before.items()}
            for new in ((x + 1, x - 1) if small else (x + 100, x + 5000, max(0, x - 100), 0)):
                if new == x or new < 0:
                    continue
                for k, v in (run(put(ret, place, new), f"{name}, {place} = {new}") or {}).items():
                    seen.setdefault(k, set()).add(v)
            for (form, line, c), values in seen.items():        # a line that only goes blank isn't a new amount. Its amounts have to differ
                if len(values) > 1:
                    n["moved"] += 1
                    known = back(form, line) if line in lst.get(form, {}) else None
                    if known is not None and not any(tracing.fits(tracing.pattern(place), p) for p in known):
                        wrong.setdefault(f"{form} line {line}: {tracing.pattern(place)} changes it, and isn't behind it", f"{name}, {place}")
        rnd = random.Random("1" + name)
        for i in range(40):
            changed = ret
            for place in rnd.sample(numbers, min(len(numbers), rnd.randint(1, 5))):
                if not tracing.NOT_DOLLARS.search(tracing.pattern(place)):
                    changed = put(changed, place, round(tracing.inputs(ret)[place] * rnd.uniform(.5, 1.6) + rnd.choice((0, 0, 150, 2500)), 2))
            run(changed, f"{name}, variation {i}")
    if not n["moved"]:
        wrong.setdefault("no line ever moved", "")
    n["never reached"] = sorted((f, k) for f, lines in lst.items() for k in lines if (f, k) not in reached)
    return [f"{k}" + (f"   ({v})" if v else "") for k, v in wrong.items()], n


def check_section(section):
    lists = {s: tracing.load_list(2025, s) for s in {"federal", section}}
    data = json.loads((ROOT / f"skills/do-my-taxes/data/2025/{'federal' if section == 'federal' else STATES[section].KEY}.json").read_text(encoding="utf-8"))
    if section == "federal":
        labels = {form: names for form, (_, names) in export.LABELS.items() if names}
    else:
        labels = getattr(sys.modules[type(STATES[section]).__module__], "LABELS", {})
        labels = labels if all(isinstance(x, dict) for x in labels.values()) else {}      # some states have one form, and no form names here
    return check(section, lists, cases(section), labels=labels, sources=data["sources"])


class EveryList(unittest.TestCase):
    """One test for each return, added below."""


def one(section):
    def test(self):
        self.assertIsNotNone(tracing.load_list(2025, section), f"{section} needs data/2025/trace/ with a list of every line. CONTRIBUTING.md says how")
        wrong, _ = check_section(section)
        self.assertFalse(wrong, f"{len(wrong)} problems:\n" + "\n".join(wrong[:60]))
    return test


for _section in ("federal", *STATES):
    setattr(EveryList, f"test_{_section.lower()}", one(_section))


class Documents(unittest.TestCase):
    def test_every_kind_of_entry_can_have_one(self):
        """Adding a document changes no number and stops nothing."""
        def add(x):
            if isinstance(x, dict):
                return {k: add(v) for k, v in x.items()}
            return [dict(add(v), document="a.pdf") if isinstance(v, dict) else v for v in x] if isinstance(x, list) else x
        for section in ("federal", *STATES):
            for name, ret in cases(section):
                with self.subTest(section=section, name=name):
                    self.assertEqual(export.line_sheet(engine.compute(add(ret))), export.line_sheet(engine.compute(copy.deepcopy(ret))))


class TheChecksWork(unittest.TestCase):
    """The checks have to catch a bad list, so give them some."""
    RULE = {"source": "book", "page": 1, "quote": "three little words"}
    RETURNS = [("made up", {"pay": 1000, "tips": 50, "months": 3})]

    def compute(self, ret):
        a, b = ret["pay"], ret["tips"]
        return {"states": {"XX": {}}, "rows": [Row("XX", "F", 0, "1", "Pay", a), Row("XX", "F", 0, "2", "Tips", b), Row("XX", "F", 0, "3", "Both", a + b), Row("XX", "F", 0, "4", "Tax", (a + b) // 10)]}

    def lst(self, **changes):
        good = {"1": {"say": "Pay", "from": ["pay"], "rule": self.RULE}, "2": {"say": "Tips", "from": ["tips"], "rule": self.RULE},
                "3": {"how": "1 + 2", "rule": self.RULE}, "4": {"say": "A tenth", "lines": ["3"], "rule": self.RULE}}
        return {"F": {k: x for k, x in {**good, **changes}.items() if x}}

    def wrong(self, **changes):
        return check("XX", {"XX": self.lst(**changes)}, self.RETURNS, self.compute, sources={"book": "https://example.gov"})[0]

    def test_a_good_list(self):
        self.assertEqual(self.wrong(), [])

    def test_a_missing_line(self):
        self.assertTrue(any("F line 2: missing" in x for x in self.wrong(**{"2": None, "3": {"say": "Both", "from": ["pay", "tips"], "rule": self.RULE}})))

    def test_a_label_nobody_wrote_up(self):
        wrong, _ = check("XX", {"XX": self.lst()}, self.RETURNS, self.compute, labels={"F": {"9": "Gifts"}}, sources={"book": ""})
        self.assertEqual(wrong, ["F line 9: missing"])

    def test_a_wrong_formula(self):
        self.assertTrue(any("F line 3: 1 - 2 gives 950, not 1050" in x for x in self.wrong(**{"3": {"how": "1 - 2", "rule": self.RULE}})))

    def test_a_forgotten_input(self):
        wrong = self.wrong(**{"4": {"say": "A tenth of pay", "lines": ["1"], "rule": self.RULE}})
        self.assertEqual(len(wrong), 1)
        self.assertIn("F line 4: tips changes it, and isn't behind it", wrong[0])

    def test_a_line_that_comes_and_goes(self):
        def compute(ret, moves):
            result = self.compute(ret)
            result["rows"] = [r for r in result["rows"] if r.line != "2"] + [Row("XX", "F", 0, "2", "Tips", 7 + moves * ret["pay"])] * (ret["pay"] > 1000)
            result["rows"] = [r for r in result["rows"] if r.line in "12"]
            return result
        lst = {"F": {k: x for k, x in self.lst()["F"].items() if k in "12"}}
        for moves, count in ((0, 0), (1, 1)):
            wrong, _ = check("XX", {"XX": lst}, self.RETURNS, lambda ret: compute(ret, moves), sources={"book": ""})
            self.assertEqual(len(wrong), count, wrong)

    def test_a_bad_entry(self):
        for x, why in (({"how": "1", "rule": {"source": "blog", "page": 1, "quote": "three little words"}}, "blog"), ({"how": "1", "rule": dict(self.RULE, quote="short")}, "quote"),
                       ({"how": "1", "rule": dict(self.RULE, page=None)}, "page"), ({"rule": self.RULE}, "how or say"), ({"say": "x", "rule": self.RULE}, "comes from"),
                       ({"how": "1 *", "rule": self.RULE}, "not a formula"), ({"how": "1", "rule": self.RULE, "form": "x"}, "form")):
            with self.subTest(why):
                self.assertTrue(any(why in w for w in self.wrong(**{"3": x})))

    def test_when_nothing_moves(self):
        rows = {"states": {"XX": {}}, "rows": self.compute({"pay": 1000, "tips": 50})["rows"]}
        self.assertIn("no line ever moved", check("XX", {"XX": self.lst()}, self.RETURNS, lambda ret: rows, sources={"book": ""})[0])

    def test_changing_one_answer(self):
        ret = {"w2s": [{"state": [{"tax": 1}]}, {"box1": 2}]}
        self.assertEqual(put(put(ret, "w2s[1].state[1].tax", 5), "w2s[2].box1", 6), {"w2s": [{"state": [{"tax": 5}]}, {"box1": 6}]})
        self.assertEqual(ret["w2s"][1]["box1"], 2)
        self.assertEqual(merge(ret, {"w2s": {"[2]": {"box2": 9}}})["w2s"][1], {"box1": 2, "box2": 9})


class Quotes(unittest.TestCase):
    @unittest.skipUnless(shutil.which("pdftotext"), "needs pdftotext")
    def test_quotes_are_looked_up_on_their_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "book.pdf"
            c = canvas.Canvas(str(path))
            for words in (("Nothing here.",), ("Subtract line 8 from", "line 6. Don\u2019t enter less than zero.")):
                for i, w in enumerate(words):
                    c.drawString(72, 700 - 14 * i, w)
                c.showPage()
            c.save()
            web = Path(tmp) / "law.html"
            web.write_text("<style>secret words here</style><p>A credit of <b>$450</b> is allowed</p>")

            def run(quote, source="book", **at):
                rule = {"source": source, "quote": quote, **at}
                n, wrong = check_trace.check("UT", {"F": {"9": {"rule": rule}}}, {"sources": {"book": "b", "law": "l"}}, lambda section, url, data: {"b": path, "l": web}[url])
                return n["found"], len(wrong), n["read by eye"]
            self.assertEqual(run("Subtract line 8 from line 6", page=2), (1, 0, 0))
            self.assertEqual(run("Don't enter less than zero", page=2), (1, 0, 0))
            self.assertEqual(run("Subtract line 8 from line 6", page=1), (0, 1, 0))
            self.assertEqual(run("Add line 8 to line 6", page=2), (0, 1, 0))
            self.assertEqual(run("credit of $450 is allowed", "law", section="59-10-1019"), (1, 0, 0))
            self.assertEqual(run("secret words here", "law", section="1"), (0, 1, 0))
            self.assertEqual(run("anything at all here", page=1, read_by_eye=True), (0, 0, 1))


if __name__ == "__main__":
    for _s in sys.argv[1:]:
        _wrong, _n = check_section(_s)
        print(f"{_s}: {len(_wrong)} problems, {_n['returns']} returns, {_n['stopped']} stopped, {_n['moved']} line changes followed")
        print("\n".join(_wrong))
        print("Never reached:", "; ".join(f"{f} {k}" for f, k in _n["never reached"]) or "none")
    sys.exit(0 if sys.argv[1:] else unittest.main())
