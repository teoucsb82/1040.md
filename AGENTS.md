# For AI agents

**Doing someone's taxes?** Read `skills/do-my-taxes/SKILL.md` and follow it. It works with any agent that can read files and run Python.

**Working on this repository?**

- Tax math lives in `skills/do-my-taxes/scripts/engine.py`. Yearly amounts live in `skills/do-my-taxes/data/YEAR/`. Never put an amount in code.
- Every amount needs an official source. Never use a blog or your own memory.
- Run `python3 -m unittest discover tests` before every commit.
- When a situation isn't handled, raise `Unsupported`. A return that stops is better than a wrong one.
- Never commit a real person's tax data. Use the made-up people in `examples/`.
