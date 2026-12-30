# 1040.md: have Claude do your taxes

A free, open source tax skill for Claude and other AI agents. Say "do my taxes", answer some questions, and get a completed federal Form 1040 (plus California Form 540 if you want it) as a PDF that's ready to print, sign and mail. The AI only asks the questions. Tested Python code does the math, and the tax code comes built in.

**Website:** [install](https://teoucsb82.github.io/1040.md/install.html), [guide](https://teoucsb82.github.io/1040.md/guide.html) and [FAQ](https://teoucsb82.github.io/1040.md/faq.html). It's free, and you can [donate](https://teoucsb82.github.io/1040.md/donate.html) if it helped

[![tests](https://github.com/teoucsb82/1040.md/actions/workflows/test.yml/badge.svg)](https://github.com/teoucsb82/1040.md/actions/workflows/test.yml)

> [!WARNING]
> **Use this at your own risk.** This is free software, not tax advice, and I'm not a tax professional. It can make mistakes. You are responsible for everything on the return you sign. If you use this skill and get audited, or end up owing tax, penalties or interest, **I am not liable**. Check every number before you file, and see a tax professional if you're unsure.

> **Tax year 2026: drafts only, for now.** The IRS is still posting its 2026 forms. Start your draft today, and the same answers become the return you mail once they're out. Tax year 2025 is ready to file, for anyone late.

## Install

In Claude Code:

```
/plugin marketplace add teoucsb82/1040.md
/plugin install do-my-taxes@1040md
```

In other agents: `npx skills add teoucsb82/1040.md`

You also need Python 3.9 or later: `python3 -m pip install pypdf 'reportlab<5'`

Then try:

- **"do my taxes"**
- **"here's a folder of W-2s, 1099s and receipts, find every deduction"**
- **"what would my 2026 refund be?"**
- **"review this 2025 return and tell me what looks wrong"**
- **"help me amend my 2025 taxes"**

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
Wrote sample/2025-turbotax.txf

The TurboTax file can't carry everything. Enter these there by hand:
- names, addresses, birth dates, filing status and dependents
- the rest of each W-2: employer ID and address, and boxes 3, 5, 7, 12 and 14 to 20
```
<!-- /auto:quickstart -->

Open `sample/2025-tax-packet.pdf`. It should look like this:

| Page 1: your summary | Page 3: the form you mail |
|---|---|
| ![Sample cover sheet](docs/images/quickstart-cover.png) | ![Sample Form 1040 with made-up data](docs/images/quickstart-1040.png) |

## What it covers

W-2 jobs, gig work, freelancing and reselling, crypto sales and rewards, interest and dividends, stock and fund sales, retirement income, Social Security, unemployment, health savings accounts, standard or itemized deductions, student loan interest, IRA contributions, the child tax credit, the earned income credit, and the new 2025 deductions for tips, overtime, car loan interest and age 65+. It asks which states you lived or worked in. So far it can prepare California, for full-year residents with income over $32,900. If you need another state, or split the year between two, you still get the federal return.

If your return needs something else, it stops and says so.

<details>
<summary>What makes it stop</summary>

<!-- auto:stops -->
- Sales of a home, collectibles, business property, futures, or shares from incentive stock options
- Rental, royalty, partnership, trust or S corporation income
- Other income: gambling, prizes, jury pay, canceled debt, alimony and so on
- Foreign bank accounts, foreign trusts or foreign income
- Marketplace health insurance (Form 1095-A, Form 8962)
- Child or dependent care expenses or benefits (Form 2441)
- College tuition, scholarships or a 1098-T (Form 8863)
- Self-employed health insurance or retirement plans, alimony paid, an early withdrawal penalty from a bank, or military moving costs
- A missed required withdrawal, too much put into a retirement account, or a taxable 529, Coverdell or ABLE withdrawal (Form 5329)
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

**A pile of PDFs:** say "help process this folder into taxes". It sorts them, says what's covered and what may be missing, and you confirm the amounts.

**Receipts, photos and emails:** the AI lists them, you confirm what each was for, and a script adds them up. It holds back likely duplicates and anything without proof. Another script then looks for savings you may have missed.

**A return you already filed:** it rebuilds the return from your documents and shows each line that differs. If something needs fixing, it prepares Form 1040-X for 2025 (federal only). It can't certify that a return is legal.

**Your finance app:** say "check my finances app" if your AI is connected to one. It only looks, and it uses what it finds as questions to ask you.

**TurboTax Desktop:** you also get a `.txf` file to import. It doesn't carry everything, so the skill lists what to type in yourself. TurboTax Online can't read it. Not tested in TurboTax itself yet, so [tell us](https://github.com/teoucsb82/1040.md/issues) how it goes.

**Coming next:** filing for tax year 2026, then education, child care and Marketplace insurance credits, then corporations and LLCs. The [roadmap](ROADMAP.md) has the full list.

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
- **0.9.0 (2026-12-29):** Covers retirement income, Social Security, unemployment and health savings accounts, for 2025 returns and 2026 drafts.
- **0.8.0 (2026-12-29):** Checks a 2025 return that was filed or prepared elsewhere, and prepares amended returns.
- **0.7.0 (2026-12-29):** Makes draft returns for tax year 2026, adds up receipts, and looks for deductions you may have missed.

The full list is in [CHANGELOG.md](CHANGELOG.md).
<!-- /auto:changelog -->

[MIT license](LICENSE): provided as is, with no warranty and no liability. Not affiliated with the IRS, the State of California or Anthropic. Sources are in [NOTICE.md](NOTICE.md).
