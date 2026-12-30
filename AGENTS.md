# For AI agents

**Doing someone's taxes?** Read `skills/do-my-taxes/SKILL.md` and follow it. It works with any agent that can read files and run Python.

**Doing a C corporation's taxes?** Read `skills/do-corporate-taxes/SKILL.md` instead.

**Working on this repository?**

- Tax math lives in `skills/do-my-taxes/scripts/engine.py`. Yearly amounts live in `skills/do-my-taxes/data/YEAR/`. Never put an amount in code.
- The corporate skill has the same layout under `skills/do-corporate-taxes/`. `common.py` and `pdfkit.py` are exact copies in both, so change them together.
- Every amount needs an official source. Never use a blog or your own memory.
- Run `python3 -m unittest discover tests` before every commit.
- Changed what the skill covers, its output or CHANGELOG.md? Update "What it can do today" and "Coming next" in README.md by hand, then run `python3 tools/build_readme.py`. If the packet looks different, add `--images`. Never edit between the `auto:` markers. Keep the README short. Then check that the website in `docs/` still matches. `tests/test_docs.py` catches a missing state, stop, page or link, but not everything.
- When a situation isn't handled, raise `Unsupported`. A return that stops is better than a wrong one.
- Never commit a real person's tax data. Use the made-up people in `examples/`.
