# 1040.md: have Claude do your taxes

A free, open source tax skill for Claude and other AI agents. Say "do my taxes", answer some questions, and get a completed Form 1040 that's ready to print, sign and mail.

**Tested math. The tax code built in. A ready-to-mail PDF.**

[![tests](https://github.com/teoucsb82/1040.md/actions/workflows/test.yml/badge.svg)](https://github.com/teoucsb82/1040.md/actions/workflows/test.yml)

> **Tax year 2025 only, for now.** Those returns were due April 15, 2026, so today this helps late filers. Tax year 2026 is next, once the IRS posts the final 1040 instructions. Watch the repo to hear when it's ready.

| Cover sheet | Completed Form 1040 |
|---|---|
| ![Sample cover sheet showing federal and California refunds at a glance](docs/images/cover.png) | ![Sample completed Form 1040 with made-up data](docs/images/form-1040.png) |

## Install

**Claude Code**

```
/plugin marketplace add teoucsb82/1040.md
/plugin install do-my-taxes@1040md
```

**Other agents** (through [skills.sh](https://skills.sh))

```bash
npx skills add teoucsb82/1040.md
```

**By hand:** clone this repo and tell your agent to follow `skills/do-my-taxes/SKILL.md`.

You also need Python 3.9 or later, with two packages:

```bash
python3 -m pip install pypdf 'reportlab<5'
```

Then say:

> Do my taxes

## What you get

- **A PDF packet.** One cover sheet for your records, your completed forms, and steps for printing, signing and mailing, with the right address for your state.
- **A line-by-line sheet (CSV).** Every number, ready to type into e-file software.
- **An OpenTaxSolver file.** Opens in [OpenTaxSolver](https://opentaxsolver.sourceforge.net), a free tax program.

## Who can use it

| Works today | Not yet (it stops and tells you) |
|---|---|
| W-2 jobs, one or several | Gig, freelance and 1099 work |
| Interest, dividends, capital gain distributions | Stock, crypto and home sales |
| Single, married filing jointly, head of household, surviving spouse | Married filing separately |
| Standard deduction | Itemized deductions |
| Child tax credit and earned income credit | Education and child care credits |
| New for 2025: tips, overtime, car loan interest, age 65+ | HSAs, Marketplace insurance, retirement income |
| California Form 540, full-year residents, income over $32,900 | California's own earned income credit (CalEITC), other state returns |

If you live in Alaska, Florida, Nevada, New Hampshire, South Dakota, Tennessee, Texas, Washington or Wyoming and only have wages, your state has no income tax return to file.

**Next:** tax year 2026, stock sales, gig work, then more states.

## Why trust the numbers?

AI models make arithmetic mistakes. So the AI never does the math here. It asks the questions, and plain Python code fills in every line.

- The code matches the printed 2025 tax tables from the IRS (2,060 rows) and California (1,000 rows), and every row of the IRS earned income credit table.
- 400 random federal returns and 388 California returns gave the same results as OpenTaxSolver, an independent program.
- When your situation isn't covered, it stops. It also stops if you may be owed a credit it can't calculate.

Tax questions get answered from the text of the law, not from the model's memory. The skill carries 1,901 sections of the federal tax code, 1,027 sections of California tax law, and seven IRS instruction books and publications. They're all searchable offline.

It can still be wrong. Compare every number with your own documents before you sign.

## Privacy

- Your files stay on your computer. This project has no server and collects nothing.
- **Your AI provider does see what you share with it,** including any W-2 it reads. Cover your Social Security number first, or type in the box amounts yourself.
- Social Security and bank numbers are left blank for you to write in. You can also type them at a hidden prompt, outside the chat.

## Common questions

**Can Claude file my taxes with the IRS?**
No. The IRS only accepts e-filed returns through approved providers. You mail the packet, or copy the line-by-line sheet into e-file software.

**Is it free?**
Yes. You only pay for the AI you already use.

**Does it work with ChatGPT, Codex, Gemini or Cursor?**
It uses the open [Agent Skills](https://agentskills.io) format, so any agent that can read files and run Python should be able to use it. It has only been tested in Claude Code so far. Please open an issue if yours has trouble.

**What if I'm late?**
File anyway. If you're owed a refund, there's usually no penalty, but you generally have three years to claim it. If you owe, the IRS and the state will bill you for penalties and interest. This skill doesn't calculate them.

**My return isn't covered. Where can I get free help?**
Try [IRS VITA](https://www.irs.gov/vita) for in-person help, or [IRS Free File](https://www.irs.gov/freefile).

## Contributing

Wrong number? [Open an issue](https://github.com/teoucsb82/1040.md/issues) with the form, the line and a link to the official rule. Please use made-up data. [CONTRIBUTING.md](CONTRIBUTING.md) explains how to add a state or a tax year.

## The fine print

This is software, not tax advice, and no tax professional reviews your return. You're responsible for what you sign. It comes with no warranty. This project isn't affiliated with the IRS, the State of California or Anthropic.

MIT licensed. Government sources are listed in [NOTICE.md](NOTICE.md).
