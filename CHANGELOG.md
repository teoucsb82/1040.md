# Changelog

Versions follow [semantic versioning](https://semver.org). A new tax year or state raises the minor version. A fix to a wrong number always gets its own release, and says who was affected.

## 0.19.0 (2026-12-31)

Adds a savings planner: tell it what you could still do, and it finds the mix that saves the most. No tax number changed.

- **New script, `plan.py`:** it tries nine moves on a copy of the return, alone and together: an IRA payment, an HSA payment, next year's gifts or property tax paid early, a sale at a loss, deductions found in your records, a home office, business miles, and the business share of a phone
- **Ranked by risk:** the best plan with low-risk moves only, then the best with medium-risk ones too. Each move shows what it saves, its cash, its deadline, the rule, and the records to keep. Moves the rules don't allow are listed with the reason
- It asks before it counts on a fact, and it never changes the return
- **What it can't do:** it knows only those nine moves, and it doesn't read bank exports yet. 2026 plans leave out state tax until the states' amounts are in

## 0.18.0 (2026-12-31)

Checks the return against your documents, to catch a number the AI misread or a form nobody entered. No tax number changed.

- **New script, `intake.py`:** it looks for amounts copied straight from a form, such as W-2 boxes, in the file they came from. It also lists files in the folder that aren't on the return. It changes nothing, and never prints what's inside a file
- **New W-2 warnings:** box 1 and box 5 don't fit together, a lot of tax was withheld, Social Security wages are over the yearly limit, or the same W-2 was entered twice. They're only warnings, and some unusual W-2s are right
- **What it can't catch:** a real number in the wrong box, a 0 for a box that isn't blank, or a document that isn't in the folder. Scans, photos, totals of several papers and business expenses still have to be compared by hand

## 0.17.0 (2026-12-31)

Adds the last 22 states. There's now a full-year 2025 return for every state that taxes wages, and for the District of Columbia.

- **Printed on the state's own forms:** Arkansas, Delaware, District of Columbia, Idaho, Iowa, Kentucky, Louisiana, Maine, Mississippi, Missouri, Nebraska, North Dakota, Oklahoma, Rhode Island and Vermont
- **Numbers to copy, because the forms are locked or have no boxes:** Alabama, Hawaii, Kansas, Montana, New Mexico, South Carolina and West Virginia
- Maine and Delaware block automatic downloads. Their guides say how to save the blank forms from a browser
- Each one comes with its list of where every line comes from
- Blank forms for Colorado and Massachusetts download by themselves now
- In the record of where numbers came from, percentages, car years and counts of people no longer print as dollars
- **Not checked against another program.** For all 22, the second calculation came from the same AI that wrote the code. A separate AI reviewer then compared each state with its official rules
- Still not covered: living in one state and working in another that taxes the pay, and moving between states

## 0.16.1 (2026-12-31)

Fixes a Colorado credit, and a stop that came too early. **If this is you, make the packet again.** No other number changed.

- **Colorado couples under 25 with no children, filing jointly:** if someone could claim one of you as a dependent, you lost the state's earned income credit. It's worth up to $325
- **IRA contributions with a plan at work, and income where the deduction shrinks:** the limit was rounded down to the last $10, not up to the next one. Some returns stopped for being a few dollars over when they weren't

## 0.16.0 (2026-12-31)

Adds `2025-where-numbers-came-from.pdf`, for your own records. It isn't part of what you mail.

- For every line of the federal return and all 20 states, it shows how the number was worked out, the W-2 or 1099 behind it, and the official rule with its page
- A number you only said out loud is marked "no document". If nobody wrote down where a number came from, it says that instead
- `document` is a new optional answer on W-2s, 1099s and other entries: the file's name. Old `return.json` files still work
- Each rule quotes a few words from its official page, and a script found every quote there. The tests change one number at a time and check that every line that moves leads back to it
- No tax changed. The errors this turned up were fixed in 0.15.1

## 0.15.1 (2026-12-31)

Fixes state tax errors that turned up while writing down the official rule behind every line. Federal numbers didn't change, but one federal stop did. **If you're listed here, make the packet again.** If you already mailed the return, the state's own amended form fixes it.

**These people may have paid too much, or missed a warning**

- **New York City, lower income, with a dependent:** a new 2025 credit (Form IT-270) pays back the city income tax, and the skill never worked it out. In one example it's $609
- **New York, tuition credit:** people someone *could* claim, but didn't, got nothing
- **California, itemizing with a health savings account:** medical bills the account paid weren't counted
- **California, low income, filing jointly:** if someone could claim one spouse, there was no warning about the state's earned income credit
- **California and North Carolina, railroad pensions:** they were taxed, and shouldn't be
- **Illinois, New Jersey and Minnesota, filing jointly:** if someone could claim one spouse, the couple lost a state earned income credit
- **New Jersey, funds with gains from US bonds:** those gains were taxed
- **Michigan widows and widowers:** some got the smaller of two deductions
- **Arizona, filing jointly:** if someone else claimed one spouse, both lost the exemption for being 65 and the excise tax credit
- **Wisconsin, homestead credit:** people someone *could* claim, but didn't, got nothing. In one example the credit is $876
- **Wisconsin, homestead credit with a pension:** taking less of the $5,000 retirement subtraction can make the credit bigger, and the skill never tried it
- **Wisconsin, veterans property tax credit:** it was used even when the homestead and school property tax credits were worth more
- **24 or older, and someone could claim them:** the whole return stopped for the kiddie tax when they had over $2,700 of income that isn't from work. That tax is only for people under 24, and never for a joint return
- **Massachusetts, 65 or older:** the circuit breaker credit was refused if someone *could* claim them. It's up to $2,820
- **Massachusetts pensions:** nobody asked about contributions the state already taxed, or said railroad pensions are exempt
- **Railroad unemployment or sickness pay:** states can't tax it, but 12 of them did here. The state return now stops

**These people may have paid too little**

- **Oregon, child care credit with interest from other states' bonds:** the credit could be too big
- **New Jersey, Colorado and Minnesota, earned income credits with tax-exempt interest:** the interest wasn't counted toward the investment limit
- **Maryland, dependents with Social Security:** some were told they owed nothing when they did
- **New York, child credit:** it was given for children who lived somewhere else most of the year
- **Arizona, tips or overtime in tribal or military pay:** they could come off twice
- **Wisconsin, veterans property tax credit:** it counted the tax on all their land, not just the home and one acre
- **Wisconsin, tuition:** it counted for dependents who aren't their own children, such as a brother
- **Pennsylvania, job expenses above the pay it taxes:** they lowered the other spouse's pay. The return now stops

**Also fixed**

- Connecticut no longer stops a surviving spouse with a pension and income under $75,000
- Illinois's total subtractions are labeled line 42, as on the form
- Ohio no longer crashes when a job's care plan paid for all the child care
- Cents no longer stop some returns in Arizona, Massachusetts, Minnesota, New Jersey and New York
- A railroad pension stops a New York return, because the booklet doesn't say where it goes. So does city tax held from a pension
- Massachusetts paid family leave goes on Schedule X, not with unemployment. The tax is the same
- Colorado puts negative taxable income on line 1, as the booklet says
- New questions: `railroad_pension` (California, New York, North Carolina), `exempt_capital_gains` and `listed_as_dependent` (New Jersey), `listed_as_dependent` (New York), `tips_and_overtime_already_out` (Arizona). Arizona's `claimed_by_someone` now says who. Wisconsin asks `veterans_credit_land`, and `claimed_as_dependent` and `veterans_credit_on_2025_bill` for the homestead credit. Massachusetts asks `massachusetts_already_taxed`, `paid_family_leave`, and `claimed_as_dependent` for the circuit breaker

## 0.15.0 (2026-12-30)

Adds Arizona, Colorado, Connecticut, Georgia, Indiana, Maryland, Massachusetts, Minnesota, Utah and Wisconsin, for people who lived there all of 2025.

- Arizona Form 140, Colorado Form DR 0104, Indiana Form IT-40 with county tax, Maryland Form 502 with local tax, Massachusetts Form 1 with Schedule HC, Minnesota Form M1, Utah Form TC-40 and Wisconsin Form 1, each with the schedules and credits most people need
- Connecticut Form CT-1040 and Georgia Form 500 are lists of what goes on each line. Georgia locks its form, and Connecticut's have no boxes to type in, so those get written by hand
- Colorado and Massachusetts block automatic downloads. `setup_state.py` says which files to save from a browser and where, checks them, and makes the instructions searchable
- Several of these states changed their 2025 rules after printing the booklet. Georgia, Minnesota, Arizona and Massachusetts follow the 2026 laws
- A state that wants a copy of federal Schedule A no longer crashes the packet when the federal return itemizes too
- "Check my tax setup" runs a new script that says READY, or what to fix
- The README lists more of what makes the skill stop

Each was compared with a second calculation on random returns, and Arizona and part of Massachusetts with OpenTaxSolver too. The [testing page](https://teoucsb82.github.io/1040.md/testing.html) says what that does and doesn't prove. Nobody has mailed one yet, so check every number.

## 0.14.1 (2026-12-30)

- **Michigan, North Carolina, Ohio, Oregon and Virginia returns with tax-exempt interest:** the interest taxed by the state could be $1 off when the 1099s had cents, because each one was rounded before adding. Now only the total is. Most of the time the tax comes out the same. If you haven't mailed yours, make the packet again
- The ten states now share the code they used to repeat, which makes the next ones quicker to add. In a comparison of 15,000 made-up returns, including ones the skill stops on, no other number changed
- ROADMAP.md says what has to be done before version 1.0, and what waits for 2.0

## 0.14.0 (2026-12-30)

Adds Michigan and North Carolina, for people who lived there all of 2025.

- Both states lock their blank forms, so the packet has no state form. It lists what to type on each line of the state's own forms, with the links
- Michigan Form MI-1040, with Schedule 1, the pension rules on Form 4884, the earned income credit, and the property tax credit for owners and renters
- North Carolina Form D-400, with Schedules S and A. It follows the state law of July 2026, which changed 2025 returns after the booklet was printed: real estate tax no longer stops at $10,000, though it still shares a $20,000 limit with mortgage interest
- The next states go in order of population and college degrees. ROADMAP.md has the list

Both were compared with OpenTaxSolver and with a second calculation on random returns. Nobody has mailed one yet, so check every number.

## 0.13.0 (2026-12-30)

Adds New Jersey, Ohio, Oregon, Pennsylvania and Virginia, for people who lived there all of 2025.

- New Jersey Form NJ-1040, with the property tax deduction or credit, the retirement exclusion and refunds of extra payroll tax
- Ohio Form IT 1040 with its credits. City and school district income taxes are separate returns that it doesn't do, but it says when a school district has one
- Oregon Form OR-40, with the kicker, the federal tax subtraction and Oregon's own itemized deductions
- Pennsylvania Form PA-40, with Tax Forgiveness
- Virginia Form 760, with the age deduction, the Spouse Tax Adjustment and the low-income credits
- **New York packets made with 0.12.0:** the numbers were right, but they were printed with commas, and New York asks for none. If you haven't mailed yours, make the packet again
- California can now estimate use tax from the state's own table

All five match every row of their state's printed tax tables or rates, and were compared with OpenTaxSolver on random returns. Nobody has mailed one yet, so check every number. North Carolina and Michigan lock their forms, so they come next as numbers to copy by hand.

## 0.12.0 (2026-12-29)

Adds New York and Illinois, for people who lived there all of 2025.

- New York Form IT-201, with New York City and Yonkers tax, itemized deductions (IT-196), and credits for children, earned income, child care and college. It picks the better deduction, even when that's different from the federal return
- Illinois Form IL-1040, with credits for property tax, school costs, earned income and children
- Blank state forms now come from `setup_state.py`. If you do a California return, run `setup_state.py CA`. It replaces `setup_california.py`
- W-2 local tax now counts as state and local tax when itemizing on the federal return
- Every state is now its own file that builds on a shared base, so adding the next ones is faster

New York's tax matches every row of the state's printed tables, and was compared with OpenTaxSolver on random returns. Illinois has no outside program to compare with, so its numbers were only checked by hand.

## 0.11.0 (2026-12-29)

Adds a second skill, `do-corporate-taxes`, for small C corporations. Tax year 2025.

- Federal Form 1120, with Schedules G and PH and Forms 1125-A and 4562 when they're needed, ready to mail
- California Form 100 and form FTB 3805Q. California wants these e-filed, so the packet explains how, and how to ask for a waiver
- Delaware franchise tax, worked out both ways, with the answers for the annual report
- Start-up costs, including for a company that hasn't opened yet, and losses carried forward
- For companies with receipts and assets both under $250,000. It stops for equipment, foreign owners, income from several states, tax credits and more

Nothing changed for personal returns.

## 0.10.0 (2026-12-29)

Covers college, child care and Marketplace insurance, for 2025 returns and 2026 drafts.

- American opportunity and lifetime learning credits (Form 8863). The script picks one for each student
- Child and dependent care credit, and money from a dependent care plan at work (Form 2441). California's version is form FTB 3506
- Marketplace insurance from Form 1095-A, with the credit or the amount to pay back (Form 8962)
- Saver's credit (Form 8880). The skill asks about it when it looks possible
- Extra Social Security tax withheld by two or more employers now comes back, on Schedule 3
- Amended returns can add or change these credits
- **Saved answers from 0.9.0 need new entries:** `education`, `care` and `marketplace`. `prepare.py` names each one that's missing, and `return-format.md` describes them
- California needs one more form, so run `setup_california.py` again

It still stops for a household employee, a policy shared with another family, and months when someone could have had other coverage.

## 0.9.0 (2026-12-29)

Covers retirement income, Social Security, unemployment and health savings accounts, for 2025 returns and 2026 drafts.

- Pensions, and IRA and 401(k) withdrawals from Form 1099-R, with rollovers, direct charity gifts and the 10% early withdrawal tax
- Social Security, unemployment, tax-exempt interest, and state tax refunds after itemizing
- Health savings accounts (Form 8889), including employer contributions
- Student loan interest, teacher expenses and IRA contributions
- California: removes Social Security, unemployment and state refunds, taxes health savings accounts the way the state does, and adds form FTB 3805P for early withdrawals
- A return no longer needs a W-2 or a business
- Federal forms are now stacked in the order the IRS prints on them. Form 8995 was behind Forms 8959 and 8960 before. No numbers were affected
- **Saved answers from 0.8.0 need new entries:** `prepare.py` names each one that's missing. `return-format.md` describes them
- California needs one more form, so run `setup_california.py` again

It still stops for Roth conversions, nondeductible IRA contributions, exceptions to the early withdrawal tax, and partly taxed pensions with no taxable amount on the form.

## 0.8.0 (2026-12-29)

Checks a 2025 return that was filed or prepared elsewhere, and prepares amended returns.

- `filed.py` compares a return with one rebuilt from the documents, line by line, and finds totals that don't add up
- `prepare.py --amend` writes Form 1040-X (December 2025 revision), the corrected Form 1040 and mailing steps. Federal only
- Stops when part of the refund went to the next year, when the filed return had other refundable credits, and before the due date
- New guide, `check-or-amend.md`, with what a check can't prove and when to see a tax attorney
- The IRS instructions for Form 1040-X are now searchable
- [ROADMAP.md](ROADMAP.md) lists what's coming and in what order

## 0.7.0 (2026-12-29)

Makes draft returns for tax year 2026, adds up receipts, and looks for deductions you may have missed.

- Tax year 2026 on the final forms the IRS has posted. Every page says "DRAFT, DO NOT FILE". Schedule A and Forms 8949 and 8995 aren't out, so they're placeholder pages
- New 2026 rules: charity without itemizing, the 0.5% charity floor, mortgage insurance, two mileage rates, the smallest business deduction, and W-2 codes for tips and overtime
- Not in the draft: Schedule 3-A, which may lower some refundable credits, and California. Neither is out yet
- `receipts.py` totals confirmed receipts by where they go on the return. It holds back likely duplicates, other years, and gifts that need a letter from the charity
- `savings.py` shows how close a return is to itemizing, what $1,000 more in deductions would save, and what to ask about
- For 2026, `return.json` also needs `citizen_or_authorized_to_work` for each person, and `first_owner` and `assembled_in_us` for each car loan

## 0.6.0 (2026-12-29)

Adds side income (gig work, freelancing, reselling) and crypto.

- Schedule C with expenses, cost of goods sold, business miles, meals and the simplified home office. Schedule SE and the deduction for half of it
- Qualified business income deduction (Form 8995)
- Crypto sales on Form 8949 with the 2025 digital asset boxes, and rewards on Schedule 1
- Self-employment income now counts toward the earned income credit, child tax credit and Additional Medicare Tax
- Checked against OpenTaxSolver on 400 random returns, most with side income. One California return differed by $2 from rounding. Some with negative income differed on Schedule A or Form 8995, line 11, with no effect on the tax. Returns mixing stock and crypto sales weren't compared, because OpenTaxSolver drops one of the two
- Stops for employees, depreciation, actual car expenses, and income over the Form 8995 limit
- A W-2 is no longer required
- The IRS instructions for Schedules C and SE and Form 8995, and Publication 334, are now searchable
- `return.json` changes: `businesses` and `digital_income` are required, and `qbi_loss_carryforward` with a business. The screening key `self_employment_or_1099_work` is gone, and `sold_home_crypto_or_special_property` is now `sold_home_or_special_property`

## 0.5.0 (2026-12-29)

Sorts a folder of tax documents, works with a finance app you connect, exports a TurboTax Desktop import file, and asks which states you need.

- `sort_documents.py` says what each file in a folder seems to be, whether it's covered, and whether it's a copy or the wrong year. With last year's import, it also lists forms that may be missing. It never prints what's in a file
- New guide for connected finance apps. The AI asks first, only looks, and uses what it finds as questions. Tax forms still supply the numbers
- `2025-turbotax.txf` for TurboTax Desktop, written to the public TXF 042 specification. `prepare.py` lists what the file can't carry. The import hasn't been tested in TurboTax itself yet
- State returns are asked for, never assumed from the address. A split year or a second state is recorded and listed as not prepared, and the federal return still gets done
- `return.json` changes: `states` is required, and `california.include` and `california.full_year_resident` are gone
- `redact.py` hides numbers in spreadsheet columns headed like "Account" or "SSN"

## 0.4.0 (2026-12-29)

Adds itemized deductions, stock and fund sales, and the two extra taxes on higher incomes (Forms 8959 and 8960).

- Schedule A. The script works out both the standard and itemized deduction and uses the larger, separately for the IRS and California
- Schedule D and Form 8949 for stocks, ETFs and mutual funds, with wash sales, corrected cost basis, and losses carried over from last year
- Schedule 2 with Additional Medicare Tax (Form 8959) and net investment income tax (Form 8960)
- California itemized deductions on Schedule CA, Part II
- Stops if the return may owe the alternative minimum tax, federal or California
- Checked against OpenTaxSolver on 2,000 random returns. The few differences were a few dollars. The one traced came from rounding to whole dollars, which the IRS allows
- The IRS instructions for Schedules A and D and Forms 8949, 8959 and 8960 are now searchable
- `return.json` changes: `itemized_deductions`, `sales` and `capital_loss_carryover` are required, and `possible_itemized_deductions` and `accept_standard_deduction` are gone. The screening key `sold_investments_or_property` is now `sold_home_crypto_or_special_property`

## 0.3.0 (2026-12-29)

Imports last year's return from an IRS transcript, and keeps private numbers away from the AI.

- `import_transcript.py` reads a Form 1040 Tax Return Transcript, free at irs.gov/account. It lists last year's totals, what may carry over, and what to ask. It never fills in this year's return, and never shows or saves the name, address or masked Social Security number
- `prepare.py --compare prior-year.json` shows a return beside last year's transcript, or beside the same year's to check a rebuilt return
- `redact.py` masks Social Security, employer ID and account numbers in a PDF or text file. It refuses scans, and it can miss things
- `prepare.py` stops if `return.json` seems to hold a Social Security or bank number
- New tests check that only the California forms downloader has networking code
- New SECURITY.md, with how to report a problem privately

## 0.2.0 (2026-12-29)

Adds the federal earned income credit. Returns that used to stop with "may qualify for the earned income credit" now work.

- Form 1040 line 27a and Schedule EIC, for people with and without children
- Children who live with you but are someone else's dependent (Form 8332) count for the credit
- Checked against every row of the printed 2025 EIC Table
- `return.json` has a new `eitc` section, required when income is under the credit's limit, and `months_lived_with_you` for each child
- California returns with income of $32,900 or less still stop, because CalEITC isn't covered yet

## 0.1.0 (2026-12-29)

First release, for tax year 2025.

- Federal Form 1040 with Schedules 1-A, B and 8812
- California Form 540 and Schedule CA for full-year residents
- PDF packet with a cover sheet, completed forms, and print, sign and mail steps
- Line-by-line CSV and OpenTaxSolver exports
- Offline search over the federal tax code, California income tax law and IRS instructions
