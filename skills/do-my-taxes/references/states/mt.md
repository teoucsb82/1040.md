# Montana

Read [README.md](README.md) first. The section is `montana`:

```json
"montana": {
  "college_savings": 1200,
  "able_savings": 0,
  "medical_savings": {},
  "homebuyer_savings_earnings": 0,
  "active_duty_pay": {},
  "other_adjustments": false,
  "other_credits": false,
  "credit_from_last_year": 0
}
```

**The state locks its blank forms, so the packet has no Montana form.** It has pages that say what to type on each line. Tell them early: they open the state's own fillable forms, copy the numbers, print, sign and mail. One file has all of Form 2, and they mail only the pages they used.

There's no `use_tax` question. Montana has no general sales tax.

## Ask

- **`college_savings`:** what they put in 529 plans in 2025, from any state. The account has to belong to them, their spouse, or a child or stepchild who lives in Montana. Prepaid tuition plans and Coverdell accounts don't count. The script applies the limit: $4,500, or $9,000 on a joint return.
- **`able_savings`:** the same for ABLE accounts, up to $3,000, or $6,000 on a joint return. Page 20 of the booklet also allows accounts of a parent, grandparent, brother or sister. The law doesn't, so leave those out and tell them to ask the state.
- **`medical_savings`**, by person: a Montana medical savings account. It isn't a federal HSA. `{}` if nobody has one. Each person needs all of these:

  ```json
  {"taxpayer": {"beginning_balance": 500, "contributions": 1000, "earnings": 12, "lost_money": false, "ending_balance": 1212, "withdrawn": 300, "eligible_costs": 300}}
  ```

  `eligible_costs` is the part of `withdrawn` that paid for eligible medical costs or account fees. If it's less, the return stops. `lost_money` is true if the account fell because of its investments.
- **`savings_paid_itemized_medical`,** if the script asks: did that account pay for medical bills they also deducted on the federal return?
- **`homebuyer_savings_earnings`:** interest on a Montana first-time homebuyer account opened before 2024.
- **`active_duty_pay`**, by person: active-duty pay in box 1 of the W-2, from the regular armed forces, or from the National Guard on Title 10 orders, homeland defense or a contingency operation. Weekend drill, annual training and AGR duty don't count. The law only covers people who entered the service from Montana, which the booklet doesn't say. If they entered from somewhere else, leave it out and tell them to ask the state.
- **`montana_kind`** on every taxed 1099-R that isn't from an IRA:
  - `military_retired`: military retired pay, from any branch, the Guard or the reserves
  - `military_survivor`: Survivor Benefit Plan payments
  - `railroad`: from the Railroad Retirement Board
  - `other`: anything else. Montana taxes it, state and federal pensions included.
- **`military_residency`**, by person, with either military kind: true if they moved to Montana after June 30, 2023, or already lived here when the money started and never moved away.
- **`montana_railroad`** on each `ssa_1099`, if the script asks: true for an RRB-1099.
- **`montana_exempt`** on each `tax_exempt_interest` entry: the part from Montana and its cities, counties and schools, or from Puerto Rico, Guam or the US Virgin Islands.
- **With any dividends, `us_government_dividends`:** Ginnie Mae, Fannie Mae and Freddie Mac don't count.
- `extension_payment` if they made a payment to file later.

## Elderly homeowner/renter credit

The script asks for `elderly_credit` when someone is 62 or older and the income on the federal return is under $45,000. It can pay up to $1,150, even with no tax. Use `false` only if they never paid rent or property tax, or don't want it.

```json
"elderly_credit": {
  "lived_there_six_months": true, "only_claim": true, "people": 1,
  "refundable_credits_received": 0, "alimony": 0, "other_untaxed_income": 0, "government_assistance": 0, "income_of_others": 0,
  "property_tax_billed": 2400, "rent_paid": 0
}
```

- `lived_there_six_months`: they owned, rented or leased a Montana home for at least six months.
- `only_claim`: nobody else in the household claims it.
- `people`: how many people lived in the home, counting them.
- `refundable_credits_received`: what everyone in the household got **in 2025**. Count the federal and Montana earned income credits, the refundable child tax credit, this same credit for 2024, and the property tax rebate.
- `government_assistance`: VA benefits, SSI, workers' compensation, cash aid, child support. Leave out help that pays the rent.
- `other_untaxed_income`: any other money that isn't on the federal return.
- `income_of_others`: all income of anyone else who shared the home, taxed or not. Leave out people who rent a room.
- `property_tax_billed`: the 2025 bill for the home and up to one acre, with special assessments and fees. If the acre isn't listed by itself and they own less than 20 acres, use the larger of 80% of the bill, or the bill divided by the acres. A bill in the name of their own living trust counts. If the home is in someone else's name, what they pay of that bill counts as rent instead.
- `rent_paid`: only what they paid themselves. Don't count rent for a building that pays no property tax, unless a city or county housing authority owns it. For a care home, leave out meals and care. Page 41 of the booklet has a worksheet.

If they don't have to file at all, they can claim this alone, for free, at tap.dor.mt.gov.

## It stops

- **`other_adjustments`:**
  - an enrolled member of a tribe who lives on their own reservation (Form ETM)
  - money taken out of a 529 plan, ABLE account, homebuyer account or medical savings account for something else
  - a homebuyer account that's 10 years old
  - a farm and ranch risk management account
  - railroad sickness pay on a W-2
  - a refund or repayment of something they deducted in an earlier year, other than state income tax
  - business costs that a federal credit took away, recycled materials, or a cannabis business
  - pay or loan income from making ammunition parts
  - a payment for public access to land, from the End of Watch Trust, or a National Guard death benefit
  - land sold to a beginning farmer, a mobile home park sold to its residents, or a small business investment company
  - the 2024 transition adjustment for old losses, or a lump sum on Form 4972
  - a member of a religious farming group under section 501(d)
- **`other_credits`:** a child they adopted ($5,000 or $7,500, so don't skip it), an endowment gift, a gift to a school's innovative program or a scholarship group, a contractor's gross receipts tax, apprentices, trades training, new jobs, recycling, historic buildings, infrastructure fees, film production, public land access, or an old credit carried over.
- Another state taxed some of their income. North Dakota wages are fine: Montana taxes them, and North Dakota doesn't.
- Their federal deductions are more than their income, and Montana additions would still be taxed.

## Good to know

- Montana starts from federal taxable income, so the federal deductions for tips, overtime, car loans and seniors lower Montana tax too. The business income deduction doesn't.
- Social Security is taxed the way the federal return taxes it. Unemployment is taxed.
- Each person 65 or older gets another $5,660 off.
- Long-term gains are taxed at 3% and 4.1%. Other income is taxed at 4.7% and 5.9%. Qualified dividends count as other income.
- If they itemize, the state income tax they deducted comes back, but only down to their federal standard deduction.
- The earned income credit is 10% of the federal one. It goes to 20% for 2026.
- The first Montana return someone files can't get direct deposit.
- Form 2 lets them send part of the refund to a 529 or ABLE account (line 25), or toward next year (line 24). They can also give to a state fund on Schedule IV. The script leaves those empty.
