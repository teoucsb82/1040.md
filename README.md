# Do your own taxes, free

I got tired of paying TurboTax, then paying fees on top of the fees. So I made this.

It's a free, open source TurboTax alternative that runs inside the AI you already use: Codex, Claude Code, Grok Build, Gemini CLI, Cursor, GitHub Copilot and others. Say "do my taxes", hand over your PDFs, and answer some questions. You get your finished return as a PDF to print, sign and mail. Already filed for 2025? Say "review my 2025 return" and it shows each line that doesn't match your documents.

**2025 returns:** ready, but the April 15, 2026 deadline has passed, so that means [late returns and amendments](https://teoucsb82.github.io/1040.md/late-2025-tax-return.html). **2026:** drafts only, until the IRS posts its final forms.

> [!WARNING]
> **Use this at your own risk.** I'm not a tax professional and this isn't tax advice. It can make mistakes, and you're responsible for the return you sign. If you get audited or owe tax, penalties or interest, I'm not liable. No tax professional has reviewed it, so check every number. [What's tested and what isn't](https://teoucsb82.github.io/1040.md/testing.html).

| Your summary | The form you mail |
|---|---|
| ![Sample cover sheet](docs/images/quickstart-cover.png) | ![Sample Form 1040 with made-up data](docs/images/quickstart-1040.png) |

## Get started

1. Install Python 3.9 or later, then run `python3 -m pip install pypdf 'reportlab<5'`.
2. Add the skill. In **Claude Code**, run these two lines in a terminal:

```
claude plugin marketplace add teoucsb82/1040.md
claude plugin install do-my-taxes@1040md
```

<details>
<summary>Codex, Grok, Gemini, Cursor, Copilot and others</summary>

These need [Node.js](https://nodejs.org) 22.20 or later.

| Your AI | Run this in a terminal |
|---|---|
| ChatGPT Codex (OpenAI) | `npx skills add teoucsb82/1040.md --skill do-my-taxes -g -a codex` |
| Grok Build (xAI) | `npx skills add teoucsb82/1040.md --skill do-my-taxes -g -a grok` |
| Gemini CLI (Google) | `npx skills add teoucsb82/1040.md --skill do-my-taxes -g -a gemini-cli` |
| Antigravity CLI (Google) | `npx skills add teoucsb82/1040.md --skill do-my-taxes -g -a antigravity-cli` |
| Cursor | `npx skills add teoucsb82/1040.md --skill do-my-taxes -g -a cursor` |
| GitHub Copilot | `npx skills add teoucsb82/1040.md --skill do-my-taxes -g -a github-copilot` |
| Something else | `npx skills add teoucsb82/1040.md` |

`npx skills` is Vercel's tool, and it [sends anonymous usage data](https://github.com/vercel-labs/skills#telemetry). Run `export DISABLE_TELEMETRY=1` first to turn that off.

</details>

3. Restart your AI and say **"check my tax setup"**. It says READY or tells you what to fix.

It needs an AI that can open files on your computer and run Python. I've done full returns in Claude Code only. For the others I've checked that it installs, so [tell me](https://github.com/teoucsb82/1040.md/issues/new/choose) if something breaks.

Then say **"do my taxes"**. New to this? Start with the [install steps](https://teoucsb82.github.io/1040.md/install.html), the [guide](https://teoucsb82.github.io/1040.md/guide.html) or the [FAQ](https://teoucsb82.github.io/1040.md/faq.html).

## What it can do today

- Federal Form 1040 for 2025, ready to file. For 2026 it makes drafts until the IRS posts the final forms.
- State returns for 2025 in every state that taxes wages, if you lived there all year: **Alabama**, **Arizona**, **Arkansas**, **California** (income over $32,900), **Colorado**, **Connecticut**, **Delaware**, **District of Columbia**, **Georgia**, **Hawaii**, **Idaho**, **Illinois**, **Indiana**, **Iowa**, **Kansas**, **Kentucky**, **Louisiana**, **Maine**, **Maryland**, **Massachusetts**, **Michigan**, **Minnesota**, **Mississippi**, **Missouri**, **Montana**, **Nebraska**, **New Jersey**, **New Mexico**, **New York** (with New York City and Yonkers tax), **North Carolina**, **North Dakota**, **Ohio**, **Oklahoma**, **Oregon**, **Pennsylvania**, **Rhode Island**, **South Carolina**, **Utah**, **Vermont**, **Virginia**, **West Virginia** and **Wisconsin**. Alabama, Connecticut, Georgia, Hawaii, Kansas, Michigan, Montana, New Mexico, North Carolina, South Carolina and West Virginia have forms a program can't fill, so for those you get a list of what goes on each line. Delaware and Maine block automatic downloads, so you save their blank forms from your browser. Other city and school district taxes aren't included. More states are on the way.
- Income from W-2 jobs, gig work, freelancing, stocks, crypto, retirement, Social Security and unemployment
- Standard or itemized deductions, and the new ones for tips and overtime
- Credits for kids, child care, college, Marketplace insurance and lower incomes
- Sort a folder of tax PDFs, add up receipts, and look for savings you missed
- Plan what to do before the deadline: it tries mixes of moves, such as an IRA payment or a home office, and ranks them by savings and risk
- Compare the return with your documents, to catch a misread number or a form nobody entered
- Show where every number came from: the document, the math and the official rule, in a separate PDF for your records
- Check a 2025 return you already filed, and prepare a federal amendment (Form 1040-X)

**Have a small C corporation?** Say "do my corporate taxes". A second skill prepares Form 1120, California Form 100 and the Delaware franchise tax for 2025, if yearly receipts and assets are each under $250,000. California wants business returns e-filed, so that one is a copy to type in.

It doesn't do LLC returns with more than one owner yet. If your return needs something it can't handle, it stops and tells you.

<details>
<summary>What makes it stop</summary>

<!-- auto:stops -->
- Married filing separately
- Income over $500,000
- A return that may owe the alternative minimum tax
- More than four dependents
- Roth conversions and nondeductible IRA contributions (Form 8606)
- Donated goods worth more than $500 (Form 8283)
- Sales of a home, collectibles, business property, futures, or shares from incentive stock options
- Rental, royalty, partnership, trust or S corporation income
- Other income: gambling, prizes, jury pay, canceled debt, alimony and so on
- Foreign bank accounts, foreign trusts or foreign income
- Self-employed health insurance or retirement plans, alimony paid, an early withdrawal penalty from a bank, or military moving costs
- A missed required withdrawal, too much put into a retirement account, or a taxable 529, Coverdell or ABLE withdrawal (Form 5329)
- Home energy or clean vehicle credits
- Paid a nanny or other household employee (Schedule H)
- Tips not reported to an employer (Form 4137)
- Someone on the return lacks a Social Security number valid for work
- Nonresident or dual-status for any part of the year
- In a registered domestic partnership
- An IRS notice about this return, or a prior credit was disallowed (Form 8862)
<!-- /auto:stops -->

</details>

**Coming next:** filing for 2026, then reading a whole folder of bank exports into the savings planner, and LLCs. The [roadmap](ROADMAP.md) lists everything left before version 1.0.

## Where the numbers come from

The rules come from the federal tax code, IRS instructions, and state instructions and law. It's all public, and [every source is listed](NOTICE.md). Ask a tax question and it names the section or page, so you can check it yourself. The math is plain Python code, not the AI guessing.

## Before you file

- Your AI provider sees whatever you share. The skill tries to mask private numbers in PDFs, but it can miss some and can't read scans, so cover them first. [More on privacy](SECURITY.md).
- You write your Social Security number on the form by hand.
- It can't e-file. Mail the PDF, or type the numbers into e-file software. There's also an import file for TurboTax Desktop, not yet tested in TurboTax itself.

<details>
<summary>Try it on a made-up person first</summary>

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
Wrote sample/2025-where-numbers-came-from.pdf

The TurboTax file can't carry everything. Enter these there by hand:
- names, addresses, birth dates, filing status and dependents
- the rest of each W-2: employer ID and address, and boxes 3, 5, 7, 12 and 14 to 20
```
<!-- /auto:quickstart -->

</details>

## Help out

Found a wrong number? [Open an issue](https://github.com/teoucsb82/1040.md/issues/new/choose) with the form, the line and a link to the official rule. Issues only, please: this repo doesn't take pull requests. Never post real tax data.

<details>
<summary>Recent changes</summary>

<!-- auto:changelog -->
- **0.19.0 (2026-12-31):** Adds a savings planner: tell it what you could still do, and it finds the mix that saves the most. No tax number changed.
- **0.18.0 (2026-12-31):** Checks the return against your documents, to catch a number the AI misread or a form nobody entered. No tax number changed.
- **0.17.0 (2026-12-31):** Adds the last 22 states. There's now a full-year 2025 return for every state that taxes wages, and for the District of Columbia.

The full list is in [CHANGELOG.md](CHANGELOG.md).
<!-- /auto:changelog -->

</details>

[MIT license](LICENSE). Not affiliated with the IRS, any state, any AI company or Intuit, which makes TurboTax.
