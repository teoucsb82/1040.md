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

- **Only California full-year returns are prepared so far.** For anything else, say so now. The federal return still gets done.
- For a state this skill can't do, point them to that state's own tax site. The IRS lists them at irs.gov/businesses/small-businesses-self-employed/state-government-websites. Don't guess whether a return is due, or say a state has no income tax, without checking there.
- Someone who worked in one state and lived in another may need a return for both.
- Look at W-2 box 15. If it shows a state they didn't mention, ask.
- Only download the California forms, or ask the California questions, if they want a California return.

## 1. Screening

Every key in `screening` needs a real answer. "Yes" to any of them means this version can't do the return.

| Ask | Key |
|---|---|
| Sold a home, gold or personal collectibles, business property, futures, or shares from incentive stock options? | `sold_home_or_special_property` |
| Got money from an IRA, 401(k), pension or Social Security? | `retirement_or_social_security_income` |
| Unemployment, paid family leave, or any other 1099-G? | `unemployment_or_state_payments` |
| Rental, royalty, partnership, trust or S corporation income? | `rental_or_k1_income` |
| Any other income: gambling, prizes, jury pay, canceled debt, alimony? | `other_income` |
| Itemized on last year's return, then got a state refund in 2025? | `taxable_state_refund` |
| Tax-exempt interest or exempt-interest dividends (1099-INT box 8, 1099-DIV box 12)? | `tax_exempt_interest` |
| Foreign bank accounts, trusts or income? | `foreign_accounts_or_income` |
| A health savings account, or code W in W-2 box 12? | `hsa` |
| Health insurance from the Marketplace or Covered California (Form 1095-A)? | `marketplace_insurance` |
| Paid for child or dependent care, or have an amount in W-2 box 10? | `child_or_dependent_care` |
| Paid college tuition or student loan interest? | `education_costs` |
| Put money in a traditional IRA, pay for their own health insurance or a SEP while self-employed, or have teacher expenses or other adjustments? | `ira_or_other_adjustments` |
| Saved for retirement on a lower income? See below. | `retirement_savers_credit` |
| Bought solar, heat pumps, efficient windows or a clean vehicle? | `energy_or_vehicle_credits` |
| Paid a nanny, housekeeper or caregiver as an employee? | `household_employee` |
| Got tips that weren't reported to the employer? | `unreported_tips` |
| Does anyone on the return lack a Social Security number that's valid for work? | `itin_or_no_work_ssn` |
| Was anyone a nonresident for US tax for any part of 2025? | `nonresident_or_dual_status` |
| In a registered domestic partnership? | `registered_domestic_partner` |
| Got an IRS notice about this return, use an identity protection PIN, or had a credit denied before? | `identity_protection_pin_or_notice` |

**Saver's credit:** if W-2 box 12 has code D, E, G, S, AA, BB or EE, look up the 2025 income limits (`search.py "retirement savings contributions credit"`). If their income is under the limit, the answer is yes, because they'd lose money by filing without it.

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

Ask everyone, even if they always take the standard deduction. The script works out both and uses the larger one. It decides separately for California, where the standard deduction is only $5,706 for a single person. Enter 2025 totals in `itemized_deductions`:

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
- **SDI:** W-2 box 14 often shows CASDI or SDI. Put it in `disability_insurance`, because it counts as state income tax when itemizing. Leave out voluntary plan (VPDI) amounts.
- **Other credits:** joint custody head of household, dependent parent, senior head of household, foster youth, adoption. Any of these means the state return isn't covered.

## 7. Payments

- Estimated tax payments sent to the IRS or to California for 2025, and any 2024 refund applied to 2025.
