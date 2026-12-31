# Hawaii

Read [README.md](README.md) first. The section is `hawaii`:

```json
"hawaii": {
  "untaxed_cola": 0,
  "reserve_pay": {"spouse": 2400},
  "last_years_refund": {},
  "certified_disability": [],
  "itemized_extras": {"job_expenses": 600},
  "not_in_hawaii_nine_months": [],
  "supported_by_public_agencies": [],
  "rentals": [{"address": "100 Example Street, Apt 4B, Honolulu", "from_month": "January", "to_month": "December", "paid": 18000, "exclusions": 1200, "owner": "Sample Rentals", "owner_address": "400 Example Street, Honolulu, HI 96813"}],
  "bought_child_car_seat": true,
  "pays_over_half_of_home": true,
  "earned_income_credit_refused": false,
  "earned_income_credit_left_from_2022": 0,
  "mails_by_december_31_2026": true,
  "credit_from_last_year": 0,
  "other_income_or_tax": false,
  "other_subtractions": false,
  "other_credits": false
}
```

**The state locks its blank form, so the packet has no Hawaii form.** It has pages that say what to type on each line. Tell them early: they open the state's own Form N-11 in Adobe Reader, copy the numbers, print, sign and mail. `setup_state.py HI` only downloads the instructions.

**The return is due April 20, 2026. The credits have their own deadline: December 31, 2026.** A return filed after that gets none of the refundable credits, even with an extension.

## Ask

- **`civil_union`**, unless they file jointly: are they in a civil union? Hawaii treats that as a marriage, so true stops the return.
- **With a W-2:**
  - `untaxed_cola`: a federal worker's cost-of-living or living quarters allowance, if it isn't in box 1 or box 16. Put box 16 of every W-2 in its `state` row. The script adds the part over box 1, such as a state or county worker's own retirement contributions.
  - `reserve_pay`: by person, box 16 of a W-2 for military reserve or Hawaii National Guard duty. Don't count active duty pay. The first $8,636 each isn't taxed.
- **`hawaii_kind`** on every taxed `retirement_income` entry, IRAs too:
  - `employer_funded`: a pension the employer paid for, or any government pension, paid because of retirement, disability, death or reaching age 73. Hawaii doesn't tax it. An IRA counts too if all its money was rolled over from a plan like that.
  - `railroad`: railroad retirement on a green Form RRB-1099-R. Not taxed.
  - `taxable`: their own savings, such as an IRA, a 401(k) or 457 with only their own money, or the federal Thrift Savings Plan. Also any payment with code 1, or one they got because they left the job before retiring.
  - `mixed`: both paid in, such as a 401(k) with an employer match, and it's paid because they retired. Add `hawaii_schedule_j`: `{"yearly_amount": 0, "own_contributions": 60000, "after_tax_contributions": 0, "employer_contributions": 40000}`. These are totals from the plan as of the first payment, or from an earlier Schedule J. `yearly_amount` is for a fixed monthly pension. Add `months` if it started or ended this year.
- **`last_years_refund`:** `{}` if they got no refund of 2024 state tax, or didn't deduct state income tax on the 2024 Form N-11. Otherwise `line_42`, `worksheet_a2_line_5`, `refundable_credits` (lines 28 to 31, plus Schedule CR line 19), `line_22` and `filing_status`. Add other states' refunds to `line_42`. Many people itemize in Hawaii and not federally, so ask even if the federal refund isn't taxed.
- **`certified_disability`:** who has a Form N-172 on file with the state saying they're blind, deaf or totally disabled. Someone who earns over $30,000 usually isn't "totally disabled" there. Blind people without the form should send it before the return.
- **`itemized_extras`:** Hawaii still allows these, and its standard deduction is small, so ask even when the federal return doesn't itemize:
  - `home_equity_interest`: on up to $100,000 of loans secured by the home and spent on something else. Don't repeat it in `mortgage_interest`.
  - `job_expenses`: union dues, uniforms, tools and similar costs nobody paid back. Leave out travel, driving and meals, which need another form.
  - `tax_preparation_fees` and `investment_expenses`
- **`not_in_hawaii_nine_months`:** anyone on the return who was physically in Hawaii for nine months or less, or in jail all year. They're `taxpayer`, `spouse` or `dependent 1`. A baby can count months before birth if the mother was in Hawaii.
- **`supported_by_public_agencies`:** children who get more than half of their support from public agencies.
- **`rentals`**, with Hawaii income under $30,000: only homes that paid full property tax. Public housing, military housing, dorms and a room in the owner's own home don't count. If they shared the rent, enter only their share. `exclusions` is utilities, parking, furniture and any subsidy.
- **With child care costs:** `pays_over_half_of_home` if they're single or file jointly, and `hawaii_camp_costs` on each `care.people` entry. That's the part paid to any camp outside the home, day camps too.
- **`bought_child_car_seat`:** a new one, bought in 2025. They need the receipt.
- **`earned_income_credit_refused`**, with a federal earned income credit: did the state turn down this credit in the last two years, or in the last ten for fraud?
- **`earned_income_credit_left_from_2022`:** the unused part, from the 2024 Schedule CR. 2025 is the last year for it.
- **`other_income_or_tax`:** true for any of these, and the return stops:
  - Peace Corps pay, or pay for work abroad left off the federal return
  - a 529 plan that paid for school before college, or adoption help from an employer
  - an Individual Housing Account that paid out, or a home bought with one and sold
  - a tax paid by their partnership or S corporation, or a foreign corporation they own part of
  - a credit from an earlier year that has to be paid back
- **`other_subtractions`:** true for any of these. The return goes on without them, and says so:
  - moving costs for a job, bicycle commuting money, or an employer's legal services plan
  - money put in an Individual Housing Account or an Individual Development Account, or interest on one
  - upkeep of an exceptional tree
  - itemized casualty losses, investment interest, gambling losses, or gifts carried over
- **`other_credits`:** solar or wind energy, tax paid to another state or country, or anything else on Schedule CR. The return goes on without them.
- **`hawaii_exempt`** on each `tax_exempt_interest` entry: the part from Hawaii, Puerto Rico, Guam, American Samoa or the US Virgin Islands.
- **`credit_from_last_year`:** line 46 of the 2024 Form N-11. `extension_payment` if they paid with Form N-200V.

## Good to know

- Social Security isn't taxed. Unemployment is, in full.
- Hawaii has no limit on the deduction for property tax. State income or sales tax only counts with federal income under $100,000 single, $150,000 head of household or $200,000 joint.
- The federal deductions for tips, overtime, car loans, seniors and business income don't count here. A 2026 law follows some new federal rules, but only from tax year 2026.
- The disability exemption is $7,000 and replaces all the others, dependents too. The script uses whichever is more.
- Someone who can be claimed as a dependent gets no exemption and no food, rent or child care credit.
- A person with a business usually also owes Hawaii's general excise tax, on a separate return.
- Form N-11SF is a two-page form for people with no income at all who only want the food credit. Form N-11 gives the same credit.
- Storm victims from March 2026 could ask the state to waive late charges until August 20, 2026, with Form L-115. The due date didn't change.
