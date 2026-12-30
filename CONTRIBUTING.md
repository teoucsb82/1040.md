# Contributing

Bug reports about wrong numbers come first. Open an issue with the form, the line, what you got, what you expected, and a link to the official instruction. **Use made-up names and amounts. Never post a real return, W-2 or Social Security number.**

## Add a tax year

1. Copy `data/2025` to the new year. Update every amount from the official instructions, not from news articles.
2. Add the new blank forms to `forms/YEAR` and update `scripts/formmap.py`. The IRS renumbers fields every year.
3. Extract the new printed tax tables with `tests/extract_tables.py`. Every row has to match.
4. Rebuild the instructions with `tools/build_knowledge.py`.
5. Print both sample packets and look at every page.

## Add a state

Use California as the model: one data file, one function in `engine.py`, a field map, and tests against the state's printed tax table. Start with full-year residents who only have W-2 income.

## Pull requests

Tests must pass. Say where each amount comes from.
