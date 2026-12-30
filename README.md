# 1040.md: have Claude do your taxes

A free, open source tax skill for Claude and other AI agents. Say "do my taxes", answer some questions, and get a completed federal Form 1040 (and California Form 540) as a PDF that's ready to print, sign and mail. The AI only asks the questions. Tested Python code does the math, and the tax code comes built in.

[![tests](https://github.com/teoucsb82/1040.md/actions/workflows/test.yml/badge.svg)](https://github.com/teoucsb82/1040.md/actions/workflows/test.yml)

> [!WARNING]
> **Use this at your own risk.** This is free software, not tax advice, and I'm not a tax professional. It can make mistakes. You are responsible for everything on the return you sign. If you use this skill and get audited, or end up owing tax, penalties or interest, **I am not liable**. Check every number before you file, and see a tax professional if you're unsure.

> **Tax year 2025 only, for now.** Those returns were due April 15, 2026, so today this helps late filers. Tax year 2026 is next.

## Install

In Claude Code:

```
/plugin marketplace add teoucsb82/1040.md
/plugin install do-my-taxes@1040md
```

In other agents: `npx skills add teoucsb82/1040.md`

You also need Python 3.9 or later: `python3 -m pip install pypdf 'reportlab<5'`

Then say **"do my taxes"**.

## Try it with a made-up person

```bash
git clone https://github.com/teoucsb82/1040.md && cd 1040.md
python3 skills/do-my-taxes/scripts/prepare.py examples/single.json --out sample
```

You should see this:

<!-- auto:quickstart -->
```
Federal: AGI $58,000, taxable income $42,250, total tax $4,835, payments $5,200
  Refund: $365

Wrote sample/2025-tax-packet.pdf
Wrote sample/2025-line-by-line.csv
Wrote sample/2025-opentaxsolver-1040.txt
```
<!-- /auto:quickstart -->

Open `sample/2025-tax-packet.pdf`. It should look like this:

| Page 1: your summary | Page 3: the form you mail |
|---|---|
| ![Sample cover sheet](docs/images/quickstart-cover.png) | ![Sample Form 1040 with made-up data](docs/images/quickstart-1040.png) |

## What it covers

W-2 jobs, interest and dividends, stock and fund sales, standard or itemized deductions, the child tax credit, the earned income credit, and the new 2025 deductions for tips, overtime, car loan interest and age 65+. California returns work for full-year residents with income over $32,900.

If your return needs something else, it stops and says so.

<details>
<summary>What makes it stop</summary>

<!-- auto:stops -->
- Self-employment or 1099 work (Schedules C and SE)
- Sales of a home, crypto, collectibles, business property, futures, or shares from incentive stock options
- IRA, pension, 401(k) or Social Security income
- Unemployment, paid family leave or other 1099-G income
- Rental, royalty, partnership, trust or S corporation income
- Other income: gambling, prizes, jury pay, canceled debt, alimony and so on
- State tax refund received in the year after itemizing the year before
- Tax-exempt interest or exempt-interest dividends
- Foreign bank accounts, foreign trusts or foreign income
- Health savings account activity, including employer contributions (Form 8889)
- Marketplace health insurance (Form 1095-A, Form 8962)
- Child or dependent care expenses or benefits (Form 2441)
- College tuition or student loan interest (Form 8863, Schedule 1)
- Deductible IRA contributions, educator expenses or other Schedule 1 adjustments
- Eligible for the saver's credit (Form 8880)
- Home energy or clean vehicle credits
- Paid a nanny or other household employee (Schedule H)
- Tips not reported to an employer (Form 4137)
- Someone on the return lacks a Social Security number valid for work
- Nonresident or dual-status for any part of the year
- In a registered domestic partnership
- An IRS notice about this return, or a prior credit was disallowed (Form 8862)
<!-- /auto:stops -->

</details>

**Last year's return:** download your free Tax Return Transcript from [irs.gov/account](https://www.irs.gov/account), and the skill lists what may carry over and what to ask you. You confirm everything.

**Coming next:** reading a folder of tax documents, connected finance apps, tax year 2026, gig work, LLCs, more states.

## Before you use it

- **Your AI provider sees what you share with it.** The skill masks Social Security, employer ID and account numbers in PDFs before the AI reads them, but it can miss some and can't read scans. To be sure, cover the numbers first. [SECURITY.md](SECURITY.md) has the details.
- **Your Social Security number stays blank** for you to write in. If one turns up in your answers file, the skill stops.
- **It can't e-file.** Mail the PDF, or type the numbers into e-file software.

## Fork it or contribute

1. [Fork the repo](https://github.com/teoucsb82/1040.md/fork) and clone your copy.
2. Make your change. [CONTRIBUTING.md](CONTRIBUTING.md) explains how to add a state or a tax year.
3. Run `python3 -m unittest discover tests`.
4. Open a pull request. Never include real tax data.

Found a wrong number? [Open an issue](https://github.com/teoucsb82/1040.md/issues) with the form, the line and a link to the official rule.

## Changelog

<!-- auto:changelog -->
- **0.4.0 (2026-12-29):** Adds itemized deductions, stock and fund sales, and the two extra taxes on higher incomes (Forms 8959 and 8960).
- **0.3.0 (2026-12-29):** Imports last year's return from an IRS transcript, and keeps private numbers away from the AI.
- **0.2.0 (2026-12-29):** Adds the federal earned income credit. Returns that used to stop with "may qualify for the earned income credit" now work.

The full list is in [CHANGELOG.md](CHANGELOG.md).
<!-- /auto:changelog -->

[MIT license](LICENSE): provided as is, with no warranty and no liability. Not affiliated with the IRS, the State of California or Anthropic. Sources are in [NOTICE.md](NOTICE.md).
