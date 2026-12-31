# Alabama

Read [README.md](README.md) first. The section is `alabama`:

```json
"alabama": {
  "all_deductions_listed": true,
  "self_employment_tax_paid": 0,
  "railroad_tier_1_tax": 0,
  "long_term_care_premiums": 0,
  "job_expenses": [{"what": "Union dues", "amount": 260}],
  "tax_and_investment_costs": [{"what": "Tax preparation fee", "amount": 85}],
  "college_savings": 600,
  "able_savings": {},
  "health_premiums_at_small_employer": {},
  "storm_retrofit_cost": 0,
  "untaxed_purchases": {"general": 212.40},
  "exempt_pay_in_box_16": false,
  "irs_changed_another_year": false,
  "taxed_by_another_state": false,
  "spouse_lives_elsewhere": false,
  "other_dependents": false,
  "other_itemized_deductions": false,
  "other_adjustments": false,
  "other_credits": false,
  "credit_from_last_year": 0
}
```

**The state's fillable form is locked, so the packet has no Alabama form.** It has pages that say what to type on each line. They download the state's own Form 40, open it with Adobe Reader and print it with the green Print button. They shouldn't write numbers by hand, because the form prints a barcode with what they typed. Filing online at myalabamataxes.alabama.gov is free too.

## Ask

- **`all_deductions_listed`:** is every medical bill, property tax, mortgage interest payment and gift in `itemized_deductions`? Alabama counts the Social Security and Medicare tax taken from their pay as an itemized deduction. So many workers itemize there, even when they take the federal standard deduction.
- **`alabama_dependent`** on each entry in `dependents`: true when both of these fit.
  - They paid for more than half of the person's support in 2025. On a joint return, either spouse counts.
  - The person is a child, stepchild, adopted child, grandchild, parent, stepparent, grandparent, brother, sister, stepbrother, stepsister or in-law. A blood uncle, aunt, nephew or niece counts too. A foster child, friend or cousin doesn't.
- **`head_of_family`**, when the federal status is head of household. Alabama has its own test.

  ```json
  "head_of_family": {"person": "Ana Sample", "relationship": "Daughter", "kind": "child", "home": "rent", "lived_with_them": true, "paid_over_half_support": true, "ever_married": false}
  ```
  - `kind`: `child` is an unmarried child, stepchild, adopted child or grandchild. The others are `married_child`, `parent`, `relative` (from the list above) and `other` (foster child, cousin, friend).
  - `lived_with_them`: in their home for more than 6 months of the year.
  - `home`: `rent` or `own`. `ever_married`: were they ever married, divorced or legally separated? The form wants the dates.
- **`alabama_exempt_pay`** on a W-2, when the script asks: box 16 can be smaller than box 1. How much of the difference does Alabama not tax?
  - It's usually overtime from January 1 to June 30, 2025. Box 14 shows it as `EX OT WAGES`. Overtime after June 30 is taxed.
  - It can also be severance of up to $50,000 after a downsizing.
  - Enter 0 if the difference is pay earned in a state with no income tax. Alabama taxes that.
- **`alabama_kind`** on every taxed 1099-R, IRAs too:
  - `defined_benefit`: a traditional pension that pays a set amount. Not taxed. If they aren't sure, the plan can tell them if it's a defined benefit plan under IRC 414(j).
  - `alabama_public` (teachers, state employees, judges), `alabama_police_or_fire`, `federal_government` (civil service, foreign service), `military`, `tva`, `railroad`: not taxed
  - `thrift_savings_plan`: this return taxes it, and explains why in a note
  - `already_taxed`: money Alabama already taxed, or that was rolled over from a pension it doesn't tax. The return stops, because it needs a worksheet.
  - `taxable`: a 401(k), 403(b), IRA, annuity or anything else
- **`self_employment_tax_paid`:** federal self-employment tax they paid during 2025 for 2024 or earlier. The 2025 tax counts next year.
- **`railroad_tier_1_tax`:** from box 14 of a railroad W-2.
- **`local_tax`** on the W-2: city, county or occupational tax. Birmingham and other cities take it. It's an itemized deduction.
- **`long_term_care_premiums`:** everything they paid for long-term care insurance. If any of it is in `medical_expenses`, add `long_term_care_in_medical_expenses` with that amount.
- **`job_expenses`:** what they spent for a job and nobody paid back, like union dues, tools, uniforms and school supplies. **`tax_and_investment_costs`:** tax preparation, a safe deposit box, investment fees. `[]` if none.
- **`alabama_bought`** on each car loan: the day they bought the vehicle.
- **`college_savings`:** what they put into Alabama College Counts 529 or PACT. Other states' plans don't count.
- **`able_savings`**, by person: what they put into an Alabama ABLE account.
- **`health_premiums_at_small_employer`**, by person: health insurance from a job with fewer than 25 employees, paid from pay after tax. Leave out anything already in `medical_expenses`.
- **`storm_retrofit_cost`:** what they spent so the home can resist wind or flood damage. They need the certificate.
- **`untaxed_purchases`:** what they spent on things bought without sales tax, by kind: `general`, `vehicles_not_titled` (ATVs, riding mowers), `groceries_before_september`, `groceries_from_september`, `farm_equipment`. `{}` if none.
- **`alabama_exempt`** on each `tax_exempt_interest` entry: the part from Alabama and its cities, counties and schools, or from Puerto Rico, Guam or the US Virgin Islands.
- **With any dividends, `us_government_dividends`:** the part from US government bonds. Fannie Mae, Ginnie Mae and Freddie Mac don't count.
- `extension_payment` if they paid with Form 40V and marked it as an extension.

The return stops when one of these is true:

- **`exempt_pay_in_box_16`:** box 16 has pay that Alabama doesn't tax. They need a corrected W-2.
  - overtime from January to June 2025
  - severance after a downsizing
  - Guard or Reserve pay for an emergency, or a deployment outside the US
- **`irs_changed_another_year`:** in 2025 the IRS changed an earlier year's tax, they filed an amended federal return, or they got back federal tax they had deducted for Alabama.
- **`taxed_by_another_state`:** another state or a foreign country taxed some of their income.
- **`spouse_lives_elsewhere`** (joint returns): one spouse is a resident of another state.
- **`other_dependents`:** someone who fits the rule under `alabama_dependent` and isn't on the federal return, like a child the other parent claims.
- **`other_itemized_deductions`:**
  - job travel or meals, or job costs an employer partly paid back
  - interest on money borrowed to invest
  - a loss from a fire, storm or theft
  - gifts left over from an earlier year
  - gambling losses, or work costs of a disabled person
  - more than two car loans
- **`other_adjustments`:**
  - legal and medical costs of an adoption
  - a catastrophe savings account or a First-Time and Second Chance Home Buyer account, money in or out
  - cancer insurance for a certified firefighter
  - a 529 withdrawal that wasn't for school, or an ABLE one that wasn't for disability costs
  - a gain on gold or silver bullion, which Alabama stopped taxing in 2025
  - a partnership, S corporation, estate or trust
  - a loss carried from another year
- **`other_credits`:**
  - moving a student out of a failing public school
  - adoption
  - donations to a scholarship granting organization, or for dual enrollment
  - a storm shelter
  - volunteer firefighters, rescue squads and other emergency responders, and their mileage
  - rural doctors, and teaching medical students as a preceptor
  - child care providers, and employers who help with child care
  - credits left over from an earlier year, or any other credit on Schedule OC

## Good to know

- Alabama lets people deduct their federal income tax. Self-employment tax isn't part of that, and refundable credits like the earned income credit come off.
- It doesn't tax Social Security, unemployment or state tax refunds.
- People who were 65 or older on December 31, 2025 leave out up to $6,000 each of taxable retirement income.
- A loss on stock counts in full in the year of the sale. Nothing carries over, so losses from earlier years don't count.
- Someone who can be claimed by another person still gets the full personal exemption and standard deduction.
- A qualifying surviving spouse is Single there.
- The federal deductions for tips, overtime and seniors don't lower Alabama tax. Car loan interest does, and only for people who itemize there. The same goes for student loan interest and teacher supplies on the federal form: Alabama doesn't have those adjustments.
- City and county use tax isn't on this return. People pay it to the local tax office.
