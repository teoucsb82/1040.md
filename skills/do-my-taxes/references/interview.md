# Interview guide

Ask a few questions at a time, in plain words. Don't read out key names. Anything unclear: look it up with `scripts/search.py`, explain it, then ask again.

## Last year's return

Offer this before the screening questions. It's optional.

- The taxpayer gets last year's **Tax Return Transcript** (Form 1040) free from their IRS online account, irs.gov/account. The menus there change, so don't give click-by-click steps. An Account Transcript, Record of Account or Wage & Income Transcript won't work.
- Run `scripts/import_transcript.py`, then go through `carry_over` and `ask` in `prior-year.json` a few at a time.
- Confirm every item. "You had interest last year. Do you have any for 2025?" is right. Assuming they do is not.
- **Still ask every screening question.** A blank on last year's return says nothing about this year.
- **State refund:** if they itemized last year, ask whether they deducted state income tax or sales tax, because the transcript can't tell. That decides `taxable_state_refund`.
- **Capital loss left over from last year:** a carryover belongs on this year's return even if nothing was sold. Get the short-term and long-term amounts from last year's Capital Loss Carryover Worksheet, and put them in `capital_loss_carryover`. Don't work them out yourself.
- **Last year's refund applied to this year:** once confirmed, it goes in `estimated_payments`.
- If it says the IRS changed a figure, ask whether they got a letter about it.
- The transcript has no birth dates, employers, dependents' names, state return or individual trades.

## States

Ask this early, and never assume it from the address: **"Which states did you live or work in during 2025, and which state returns do you want?"** It can be none, one or several. Put each one in `states`:

- `full_year`: lived there all of 2025.
- `part_year`: moved in or out during 2025. Someone who split the year has two of these, one for each state.
- `nonresident`: didn't live there, but earned money there.

Then:

- **Only full-year California, New York and Illinois returns are prepared so far.** For anything else, say so now. The federal return still gets done.
- California's questions are in section 6. For the others, read [states/README.md](states/README.md) and that state's file now, because some answers are on papers they'll have out anyway.
- For a state this skill can't do, point them to that state's own tax site. The IRS lists them at irs.gov/businesses/small-businesses-self-employed/state-government-websites. Don't guess whether a return is due, or say a state has no income tax, without checking there.
- Someone who worked in one state and lived in another may need a return for both.
- Look at W-2 box 15. If it shows a state they didn't mention, ask.
- Only download a state's forms, or ask its questions, if they want that state's return.

## 1. Screening

Every key in `screening` needs a real answer. "Yes" to any of them means this version can't do the return.

| Ask | Key |
|---|---|
| Sold a home, gold or personal collectibles, business property, futures, or shares from incentive stock options? | `sold_home_or_special_property` |
| Rental, royalty, partnership, trust or S corporation income? | `rental_or_k1_income` |
| Any other income: gambling, prizes, jury pay, canceled debt, alimony? | `other_income` |
| Foreign bank accounts, trusts or income? | `foreign_accounts_or_income` |
| Paid for their own health insurance or a retirement plan while self-employed, paid alimony, paid a bank penalty for closing a CD early, or moved for the military? | `other_adjustments` |
| Missed a required retirement withdrawal, put too much in a retirement account, or took taxable money from a 529, Coverdell or ABLE account? | `retirement_account_penalty` |
| Bought solar, heat pumps, efficient windows or a clean vehicle? | `energy_or_vehicle_credits` |
| Paid a nanny, housekeeper or caregiver as an employee? | `household_employee` |
| Got tips that weren't reported to the employer? | `unreported_tips` |
| Does anyone on the return lack a Social Security number that's valid for work? | `itin_or_no_work_ssn` |
| Was anyone a nonresident for US tax for any part of 2025? | `nonresident_or_dual_status` |
| In a registered domestic partnership? | `registered_domestic_partner` |
| Got an IRS notice about this return, use an identity protection PIN, or had a credit denied before? | `identity_protection_pin_or_notice` |

## 2. People

- Marital status on December 31, 2025. Married people can file jointly here, but not separately.
- **Head of household** is often claimed by mistake. Check the test in Publication 501 with them: unmarried or treated as unmarried, paid more than half the cost of the home, and a qualifying person lived there.
- **Qualifying surviving spouse:** the spouse died in 2023 or 2024 and a dependent child lives with them.
- Name as shown on the Social Security card, birth date, occupation, and whether legally blind.
- Can someone else claim them as a dependent? Ask this of students especially.
- For each dependent: name, relationship, birth date, whether they lived with the taxpayer more than half the year, whether that was in the US, full-time student, permanently disabled.
- `qualifying_child` is true only if the child passes the relationship, age, residency, support and joint return tests in Publication 501. A parent or other relative is false.
- With separated parents, ask who claims the child this year. A noncustodial parent needs Form 8332, which isn't covered.

### Earned income credit

Ask these if income is under $61,555 ($68,675 for a joint return). The credit is worth up to $8,046, so take the time.

- **Could someone else claim the taxpayer as their qualifying child?** This is common for people under 19, or students under 24, who lived with a parent or other relative more than half the year. Answer no if that person doesn't have to file and isn't filing, or files only to get withholding back. Not needed on a joint return.
- **How many months did each child live with them in the US?** Time away at school, in a hospital or on vacation counts as living at home.
- **Did any other child live with them more than half the year?** For example, a child the other parent claims as a dependent under Form 8332. The parent the child lived with can still get this credit. Put that child in `other_children`.
- **Could another relative in the home claim the same child?** Only one person can. Read the tiebreaker rules with them: `search.py "qualifying child of more than one person"`.
- **Was any child married?** Married children rarely count. Check the rule before listing one.
- **Did everyone have a work-valid Social Security number by the return's due date?** That's April 15, 2026, or October 15, 2026 with an extension. A number issued later doesn't count for this credit. If not, answer yes to `itin_or_no_work_ssn`.

Claiming this credit without qualifying can mean a ban of 2 to 10 years. If an answer is shaky, sort it out before filing.

## 3. Income

- Read PDFs with `scripts/redact.py`, never directly. It masks Social Security, employer ID and account numbers. For a scan or photo, the taxpayer covers those or types the amounts in.
- For a folder of documents or a connected finance app, follow [sources.md](sources.md).
- Every W-2. Ask "is that all of them?", including jobs they left.
- 1099-INT and 1099-DIV. For interest, ask how much is from US Treasury bills, bonds or savings bonds, because California doesn't tax it.
- Money market and bond funds may also hold Treasuries. This version doesn't subtract that part for California, so say the state tax may be slightly high.
- On a 1099-DIV, look at boxes 2b, 2c and 2d. An amount there means the return isn't covered.

### Stock and fund sales

Ask everyone: "Did you sell any stock, ETFs or mutual funds, including ones an app or a robo-advisor sold for you?"

- **Get every 1099-B.** They're often inside a "consolidated 1099", and a corrected one may arrive later. Use the latest.
- **Sales the broker reported in full** (basis reported to the IRS, no wash sale, basis is right): one entry per broker for short-term, and one for long-term, using the broker's totals.
- **Everything else** goes on Form 8949. List each trade, or use the broker's totals with `see_statement: true`. They then have to mail the broker's list of trades with the return.
- **Shares from work (RSUs or an employee stock purchase plan):** ask about these by name. The 1099-B often shows a cost of zero, or leaves out the part already taxed as wages, and then they'd pay tax twice. Get the broker's supplemental statement and put the right figure in `correct_cost`. Shares from incentive stock options aren't covered.
- **Wash sales:** 1099-B box 1g goes in `wash_sale_loss`. Ask if they bought the same stock in another account within 30 days before or after selling at a loss, because brokers don't track that.
- **Inherited shares** are always long-term, and the cost is usually the value on the date of death. For shares received as a gift, look up the rule first.
- **Losses left over from last year:** ask even if nothing was sold.

### Retirement, benefits and refunds

Ask about each one. The answer goes in its own list, and `[]` or `{}` means they said no.

- **Money from an IRA, 401(k), pension or annuity:** each 1099-R is one entry in `retirement_income`.
  - `kind` is `ira` when the IRA/SEP/SIMPLE box is checked, and `pension` for everything else. `code` is box 7. If box 7 has two codes, stop and look them up.
  - IRA money: ask if they ever put in money they didn't deduct (`nondeductible_contributions`), and if they moved any of it to a Roth (`converted_to_roth`). Either one needs Form 8606, which isn't covered.
  - Ask if they put any of it back in a retirement account within 60 days (`rolled_over`), or had it sent straight to a charity (`charity_direct`).
  - **Code 1 means it was taken out early,** which costs an extra 10%. Go through the exceptions in the Form 5329 instructions: `search.py "early distributions exception"`. Leaving a job at 55 or later, disability, medical bills, college costs and a first home are common ones, and some only work for IRAs or only for plans at work. If one fits, set `early_exception` to true. That needs Form 5329, so the script stops.
- **Social Security or railroad retirement (the blue RRB-1099):** box 5 of each form, in `ssa_1099`. Ask if any of it was for an earlier year.
- **Unemployment or paid family leave:** 1099-G box 1, in `unemployment`. Some 1099-Gs are only online. Put money they paid back this year in `repaid`.
- **State income tax refund:** ask everyone. If they took the standard deduction last year, it isn't taxed. If they itemized, the script needs lines 5a, 5d, 5e and 17 of **last year's Schedule A**. Set `unusual` to true if any exception fits. Read the full list with them: `search.py "itemized deduction recoveries"`. The common ones:
  - They paid the last state estimated payment for last year in January.
  - The refund is more than their state income tax minus the sales tax they could have deducted instead.
  - It was for an earlier year, or it was a property or sales tax refund.
  - Last year they had no tax on line 16, owed alternative minimum tax, had more credits than tax, or could be claimed as a dependent.
  - The refund came from a joint state return with someone who isn't their spouse on this one.
- **Tax-exempt interest:** 1099-INT box 8 and 1099-DIV box 12, in `tax_exempt_interest`. `private_activity` is 1099-INT box 9 or 1099-DIV box 13. For California, ask the fund's website what share is exempt there and put that amount in `california_exempt`.

### Health savings accounts

Ask everyone: "Did you have a health savings account, or does a W-2 show code W in box 12?" One entry in `hsa` for each person.

- `coverage_by_month`: twelve answers, each `self`, `family` or `none`, for a **high-deductible** plan on the 1st of that month. It's `none` once they're on Medicare, or covered by a spouse's ordinary plan.
- `contributions` is only what they put in themselves, outside of payroll. Payroll money, including their own, is in box 12 code W, and counting it twice is the usual mistake. Include money put in after December that was for this year.
- `distributions` is box 1 of Form 1099-SA. `medical_expenses` is how much of that paid for care, from receipts.
- Couples where either has family coverage share one family limit. They split it evenly unless they give their own numbers in `family_limit_share`.
- **California doesn't recognize these accounts.** Ask for the interest and dividends the account earned, from its statements, and whether investments inside it were sold.

### Deductions that don't need itemizing

These go in `adjustments`. `{}` means no to all of them.

- **Student loan interest:** Form 1098-E box 1, for a loan they're legally responsible for. Enter all of it, and the script applies the $2,500 limit.
- **Teacher expenses:** for a kindergarten to grade 12 teacher, counselor, principal or aide who worked at least 900 hours in the school year. Enter what each person spent out of pocket.
- **IRA contributions for 2025,** including ones made up to the April due date. The script needs traditional and Roth amounts, and `covered_by_work_plan`, which is the "Retirement plan" box on a W-2 (box 13). If only part is deductible, it says how much and stops.

### College and job courses

Ask everyone: "Did you, your spouse or a dependent pay for college, a trade school or a job course, or get a Form 1098-T?" One entry in `education` for each student, or `[]`.

- `paid` is tuition and required fees paid this year, by anyone: them, the student, a relative or a loan. Room, board, insurance and travel don't count. Get the real figure from the school's account page, because 1098-T box 1 can be off.
- `other_books` is books, supplies and equipment the course needs that weren't bought from the school as a condition of enrolling. It only helps the American opportunity credit.
- `tax_free_help` is scholarships (1098-T box 5), Pell grants, and tax-free money from an employer or a 529 plan.
- `earlier_american_opportunity_years`: how many earlier returns claimed that credit for this student, by anyone. Four is the most.
- If a parent can claim the student, only the parent gets the credit. Set `education` to `[]` on the student's return.
- The script picks the better credit for each student. If the taxpayer is under 24 it may also ask for `under_24`.
- A scholarship larger than the costs can be taxable to the student: `search.py "taxable scholarship"`.

### Child care and care for a disabled adult

Ask anyone with a child under 13, or a spouse or dependent who can't care for themselves: "Did you pay for care so you could work or look for work?" Also fill in `care` whenever W-2 box 10 has an amount, or all of that money gets taxed.

- Day care, preschool, after-school programs and day camp count. Kindergarten and up, overnight camp, summer school and tutoring don't.
- For each provider: name, address, and whether they're a relative who can't count (a spouse, the child's parent, a dependent, or their own child under 19). A sitter who works in the taxpayer's home may be a household employee, which isn't covered.
- Only care before the child's 13th birthday counts.
- Both spouses need earnings. A spouse who was a full-time student or disabled counts as earning a set amount for those months, in `student_or_disabled`.
- Provider tax numbers never go in chat or `return.json`. The form leaves them blank to write in, or `--ask-private` asks for them. Form W-10 is how to request one.
- With W-2 box 10 money, `benefits` also needs what was carried in, what was forfeited, and the cost of care given this year.

### Marketplace health insurance

Ask: "Did anyone have insurance from HealthCare.gov, Covered California or another state exchange?" If so, they need **Form 1095-A** from their exchange account. They can't finish without it. Forms 1095-B and 1095-C are different, and nothing from them is entered.

- Copy lines 21 to 32, columns A, B and C, into `months`, one row for each month. Use 0 for blank months.
- Column B is often wrong or blank when they didn't report a move, a birth or a change in the family. Then look up the right plan at HealthCare.gov/tax-tool or the state exchange.
- `other_coverage_offered` is about each month: could anyone on the policy have had a job's plan, Medicare or Medicaid?
- `shared_with_another_family`: someone on the policy files a different return, such as a grown child or a former spouse.
- This can mean paying money back. Tell them before they see it on the form.

### Retirement saving on a lower income

The script notices when the saver's credit is possible, from W-2 box 12 and IRA contributions, and asks for `retirement_savings`. For each person: full-time student during any five months, and money taken out of retirement accounts during the last few years. The error message gives the exact dates.

### Side income

Ask everyone: "Did you earn anything outside a regular job? Driving, deliveries, freelancing, reselling, tutoring, content?" It counts even with no 1099. Each business is one entry in `businesses`.

- **Business, hobby or old belongings?** Work it out before entering anything.
  1. **Business:** done regularly, to make a profit. It goes in `businesses`.
  2. **Hobby:** the income still counts, but it isn't covered here. Answer yes to `other_income`.
  3. **Selling their own used things:** a loss can't be deducted, and a gain isn't covered. If a 1099-K includes these sales, the return needs an entry this skill doesn't make yet, so answer yes to `other_income`.
- **Start from gross sales, not deposits.** eBay, Uber and Stripe pay out after taking fees. Use the 1099-K or the platform's yearly report for `gross_receipts`, then enter the fees as an expense. Don't count a sale twice when it's on a 1099-K and in the bank.
- **Go through every kind of expense.** This is where people lose money: platform fees, supplies, shipping, software, phone (business part), ads, insurance, licenses, repairs, travel, and half of business meals. Enter meals in full, because the script takes half.
- **Reselling:** what they paid for items they sold is `inventory`, not an expense. They need the stock at the start of the year, what they bought, and the stock left at the end, all at cost.
- **Car:** business miles from a written log. Driving from home to a regular workplace doesn't count. No log means no deduction.
- **Home office:** only space used regularly and only for the business, all year. The script uses the simplified method.
- **Business code:** six digits, from the list at the end of the Schedule C instructions (`search.py "principal business code" --in irs`).
- **Losses:** ask whether they really run it to make a profit. `search.py "not-for-profit"`.
- **Records:** every expense needs a receipt or statement. A guess isn't a record.
- `qbi_loss_carryforward`: line 16 of last year's Form 8995. A new business has 0.
- Not covered: employees, equipment that has to be depreciated, actual car expenses, and any LLC with more than one owner or taxed as a corporation. A one-owner LLC goes on Schedule C, but California also wants Form 568 and a yearly tax, which this skill doesn't prepare. Say so.

### Crypto

`digital_assets` is true if they received crypto as a reward or payment, or sold, swapped or spent any. Only buying with dollars or holding is false.

- **Every sale, swap or purchase made with crypto is a sale.** Enter each one in `sales` with `digital: true`. `on_1099b` means it's on a 1099-DA.
- **Cost:** what they paid, including fees. Exchanges often don't report it to the IRS. For coins earned as rewards, the cost is the value that was taxed when they arrived.
- **Cost is tracked wallet by wallet.** They can't use the cost of coins held somewhere else. Moving coins between their own wallets isn't a sale.
- **Rewards** (mining, staking, referral bonuses): the dollar value on the day each one arrived, added up by source, in `digital_income`. If mining is run as a business, use `businesses`.
- **A loss still has to be entered,** and it lowers their tax.
- NFTs treated as collectibles aren't covered. Set `collectible` to true and the script stops.

## 4. Extra deductions, new for 2025

- **Tips:** voluntary tips, in a job on the IRS list (irs.gov/TippedOccupations), included on the W-2. Mandatory service charges don't count.
- **Overtime:** only the extra pay above the regular rate, and only overtime required by federal law (the Fair Labor Standards Act). For time-and-a-half, that's usually one third of the overtime pay. Read the IRS instructions with them before entering a number.
- **Car loan interest:** a new vehicle, assembled in the US, for personal use, with a loan taken out after 2024. Leases don't count. You need the VIN.
- **Age 65 or older:** automatic from the birth date.

California doesn't allow these four deductions. The scripts handle that.

## 5. Itemized deductions

Ask everyone, even if they always take the standard deduction. The script works out both and uses the larger one. It decides separately for California and New York. California's standard deduction is only $5,706 for a single person. Enter 2025 totals in `itemized_deductions`:

- **Mortgage interest:** Form 1098 box 1, plus box 6 for points. Points that aren't on a 1098 go in `points_not_on_1098`.
- **Is all of that interest deductible?** `mortgage_within_limits` is true only if both are true. Read the rules with them: `search.py "home mortgage interest limit"`.
  1. The loans were used to buy, build or substantially improve the main or second home that secures them. Cash taken out for anything else fails this.
  2. The loans total $750,000 or less, or $1,000,000 or less if all were taken out on or before December 15, 2017.
- **Property tax:** real estate tax actually paid in 2025, without special assessments. For vehicles, only the part based on value (in California, the vehicle license fee) goes in `personal_property_tax`.
- **State income tax not on a W-2:** estimated payments they sent the state during 2025, and any balance for an earlier year paid in 2025. A payment made in January 2026 doesn't count. Don't add W-2 or 1099 withholding, because the script already does.
- **Sales tax:** only worth entering if they paid little or no state income tax.
- **Charity:** cash and goods separately. Each gift of $250 or more needs a written receipt from the charity. Goods over $500 in total aren't covered.
- **Medical:** the full amount they paid themselves, less any reimbursement. The script takes off the 7.5% floor. Leave out premiums paid from pre-tax pay.

Use `{}` only after they've said no to all of it.

## 6. California

Only if `states` has California for the full year.

- Did everyone on the return have health coverage every month?
- **Renter's credit:** go through the qualification record in the Form 540 booklet (`search.py "renter's credit" --in ca`). They need to have paid rent on their main home for at least half the year.
- **Use tax:** did they buy anything online or out of state without paying sales tax? If yes, use the table in the booklet. Don't enter 0 without asking.
- **Stock losses carried over from last year:** is the California amount the same as the federal one? It's on last year's Schedule D (540). If it's different, the state return isn't covered.
- **Military retirement pay:** with any 1099-R, ask if some of it is military retirement or survivor pay. California may leave part of it out, and this skill can't.
- **SDI:** W-2 box 14 often shows CASDI or SDI. Put it in `disability_insurance`, because it counts as state income tax when itemizing. Leave out voluntary plan (VPDI) amounts.
- **Child care:** was all of it given in California (`all_care_in_california`)? California also wants each provider's phone number and the address where the care was given. `other_household_money` lists other support for the home, such as child support or public assistance.
- **Other credits:** joint custody head of household, dependent parent, senior head of household, foster youth, adoption. Any of these means the state return isn't covered.

## 7. Payments

- Estimated tax payments sent to the IRS or to California for 2025, and any 2024 refund applied to 2025.
