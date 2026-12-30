# Interview guide

Ask a few questions at a time, in plain words. Don't read out key names. Anything unclear: look it up with `scripts/search.py`, explain it, then ask again.

## Last year's return

Offer this before the screening questions. It's optional.

- The taxpayer gets last year's **Tax Return Transcript** (Form 1040) free from their IRS online account, irs.gov/account. The menus there change, so don't give click-by-click steps. An Account Transcript, Record of Account or Wage & Income Transcript won't work.
- Run `scripts/import_transcript.py`, then go through `carry_over` and `ask` in `prior-year.json` a few at a time.
- Confirm every item. "You had interest last year. Do you have any for 2025?" is right. Assuming they do is not.
- **Still ask every screening question.** A blank on last year's return says nothing about this year.
- **State refund:** if they itemized last year, ask whether they deducted state income tax or sales tax, because the transcript can't tell. That decides `taxable_state_refund`.
- **Capital loss left over from last year:** a carryover belongs on this year's return even if nothing was sold. This version can't enter one, so stop, the same as a yes to `sold_investments_or_property`.
- **Last year's refund applied to this year:** once confirmed, it goes in `estimated_payments`.
- If it says the IRS changed a figure, ask whether they got a letter about it.
- The transcript has no birth dates, employers, dependents' names, state return or individual trades.

## 1. Screening

Every key in `screening` needs a real answer. "Yes" to any of them means this version can't do the return.

| Ask | Key |
|---|---|
| Any gig, freelance or self-employed work, or a 1099-NEC or 1099-K? | `self_employment_or_1099_work` |
| Sold stock, funds, crypto, a home or other property? | `sold_investments_or_property` |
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
| Put money in a traditional IRA, or have teacher expenses or other adjustments? | `ira_or_other_adjustments` |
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
- Every W-2. Ask "is that all of them?", including jobs they left.
- 1099-INT and 1099-DIV. For interest, ask how much is from US Treasury bills, bonds or savings bonds, because California doesn't tax it.
- Money market and bond funds may also hold Treasuries. This version doesn't subtract that part for California, so say the state tax may be slightly high.

## 4. Extra deductions, new for 2025

- **Tips:** voluntary tips, in a job on the IRS list (irs.gov/TippedOccupations), included on the W-2. Mandatory service charges don't count.
- **Overtime:** only the extra pay above the regular rate, and only overtime required by federal law (the Fair Labor Standards Act). For time-and-a-half, that's usually one third of the overtime pay. Read the IRS instructions with them before entering a number.
- **Car loan interest:** a new vehicle, assembled in the US, for personal use, with a loan taken out after 2024. Leases don't count. You need the VIN.
- **Age 65 or older:** automatic from the birth date.

California doesn't allow these four deductions. The scripts handle that.

## 5. Standard deduction or itemizing

Ask for yearly totals of mortgage interest, property tax, charity, and medical bills above 7.5% of income. The script stops if itemizing looks better. California's standard deduction is much smaller ($5,706 for a single person), so homeowners and donors are often better off itemizing there.

If they'd still rather take the standard deduction, tell them roughly what it costs, then set `accept_standard_deduction`.

## 6. California

- Lived in California all of 2025?
- Did everyone on the return have health coverage every month?
- **Renter's credit:** go through the qualification record in the Form 540 booklet (`search.py "renter's credit" --in ca`). They need to have paid rent on their main home for at least half the year.
- **Use tax:** did they buy anything online or out of state without paying sales tax? If yes, use the table in the booklet. Don't enter 0 without asking.
- **Other credits:** joint custody head of household, dependent parent, senior head of household, foster youth, adoption. Any of these means the state return isn't covered.

## 7. Payments

- Estimated tax payments sent to the IRS or to California for 2025, and any 2024 refund applied to 2025.
