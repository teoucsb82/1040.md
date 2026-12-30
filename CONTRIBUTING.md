# Contributing

Found a problem, or want something added? [Open an issue](https://github.com/teoucsb82/1040.md/issues/new/choose) and pick a form. Wrong numbers get fixed first.

**Use made-up names and amounts. Never post a real return, W-2 or Social Security number.** Issues are public.

## No pull requests

This repo only takes issues. Pull requests are turned off for everyone except the maintainer. Want a state, a form or a fix? Open an issue and link the official rule.

The rest of this page is the maintainer's own checklist.

## Add a tax year

1. Copy `data/2025` to the new year. Update every amount from the official instructions, not from news articles.
2. Add the new blank forms to `forms/YEAR` and update `scripts/formmap.py`. The IRS renumbers fields every year.
3. Extract the new printed tax tables with `tests/extract_tables.py`. Every row has to match.
4. Rebuild the instructions with `tools/build_knowledge.py`.
5. Print both sample packets and look at every page.

## Add a state

Use California as the model: one data file, one function in `engine.py`, a field map, and tests against the state's printed tax table. Start with full-year residents who only have W-2 income.
