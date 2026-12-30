#!/usr/bin/env python3
"""Refresh the generated parts of README.md from the code, the sample return and CHANGELOG.md.

  python3 tools/build_readme.py             update the text between the auto markers
  python3 tools/build_readme.py --images    also redraw the screenshots and the website's sample packet (needs pdftoppm)

GitHub Actions runs the first one after every push to main.
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills/do-my-taxes/scripts"
sys.path.insert(0, str(SCRIPTS))
import engine  # noqa: E402


def quickstart(folder):
    r = subprocess.run([sys.executable, str(SCRIPTS / "prepare.py"), "examples/single.json", "--out", str(folder)],
                       cwd=ROOT, capture_output=True, text=True, check=True)
    return "```\n" + r.stdout.strip().replace(str(folder), "sample") + "\n```"


def more_stops():
    """Stops that come from the numbers, not from a screening question. tests/test_docs.py sets off each one."""
    fed = engine.load(2025, "federal")
    return {
        "separately": "Married filing separately",
        "income": f"Income over ${fed['max_agi_supported']:,}",
        "amt": "A return that may owe the alternative minimum tax",
        "dependents": "More than four dependents",
        "form_8606": "Roth conversions and nondeductible IRA contributions (Form 8606)",
        "goods": f"Donated goods worth more than ${fed['schedule_a']['noncash_without_form_8283']} (Form 8283)",
    }


def stops():
    return "\n".join(f"- {text}" for text in [*more_stops().values(), *engine.SCREENING.values()])


def changelog(keep=3):
    """The newest releases: version, date and the first paragraph of each."""
    out = []
    for block in re.split(r"^## ", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), flags=re.M)[1:keep + 1]:
        head, _, body = block.partition("\n")
        out.append(f"- **{head.strip()}:** " + " ".join(body.strip().split("\n\n")[0].split()))
    return "\n".join(out) + "\n\nThe full list is in [CHANGELOG.md](CHANGELOG.md)."


def fill(text, name, content):
    start, end = f"<!-- auto:{name} -->", f"<!-- /auto:{name} -->"
    if text.count(start) != 1 or text.count(end) != 1:
        raise SystemExit(f"README.md needs exactly one {start} and {end}.")
    before, rest = text.split(start)
    return f"{before}{start}\n{content}\n{end}{rest.split(end)[1]}"


def images():
    import json
    from datetime import date

    import packet
    ret = json.loads((ROOT / "examples/single.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as tmp:
        pdf = Path(tmp) / "packet.pdf"
        pdf.write_bytes(packet.build(ret, engine.compute(ret), {}, None, date(2026, 3, 1)))
        (ROOT / "docs/sample-packet.pdf").write_bytes(pdf.read_bytes())
        for page, name in ((1, "quickstart-cover"), (3, "quickstart-1040")):
            subprocess.run(["pdftoppm", "-r", "100", "-f", str(page), "-singlefile", "-png", str(pdf),
                            str(ROOT / "docs/images" / name)], check=True)


def main():
    if "--images" in sys.argv:
        images()
    path = ROOT / "README.md"
    old = text = path.read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory() as tmp:
        for name, content in (("quickstart", quickstart(Path(tmp) / "sample")), ("stops", stops()), ("changelog", changelog())):
            text = fill(text, name, content)
    path.write_text(text, encoding="utf-8")
    print("README.md updated" if text != old else "README.md is already current")


if __name__ == "__main__":
    main()
