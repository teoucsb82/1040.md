# Contributing

Found a problem, or want something added? [Open an issue](https://github.com/teoucsb82/1040.md/issues/new/choose) and pick a form. Wrong numbers get fixed first.

**Use made-up names and amounts. Never post a real return, W-2 or Social Security number.** Issues and pull requests are public.

## Open a pull request

For anything bigger than a small fix, open an issue first so you don't build something that won't be merged.

1. [Fork the repo](https://github.com/teoucsb82/1040.md/fork), clone your copy and make a branch.
2. Install what it needs: `python3 -m pip install pypdf 'reportlab<5'`
3. Make one change per pull request. [AGENTS.md](AGENTS.md) says where things go, and it's useful for people too.
4. Run `python3 -m unittest discover tests`.
5. Open the pull request and fill in the template.

What gets it merged:

- Every amount and rule links to an official source. Blogs don't count, and neither does an AI's answer.
- New math has a test.
- If a case isn't handled, the return stops with `Unsupported` instead of guessing.

Using AI to write the code is fine. You still have to check it against the official form.

Nothing merges automatically. I make the final call on what goes in.

## Add a tax year

1. Copy `data/2025` to the new year. Update every amount from the official instructions, not from news articles.
2. Add the new blank forms to `forms/YEAR` and update `scripts/formmap.py`. The IRS renumbers fields every year.
3. Extract the new printed tax tables with `tests/extract_tables.py`. Every row has to match.
4. Rebuild the instructions with `tools/build_knowledge.py`.
5. Print both sample packets and look at every page.

## Add a state

Use California as the model: one data file, one function in `engine.py`, a field map, and tests against the state's printed tax table. Start with full-year residents who only have W-2 income.
