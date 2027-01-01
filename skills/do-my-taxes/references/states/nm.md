# New Mexico

Read [README.md](README.md) first. The section is `new_mexico`:

```json
"new_mexico": {
  "taxed_by_another_state": false,
  "other_adjustments": false,
  "business_credits": false,
  "credit_from_last_year": 0,
  "active_duty_pay": {},
  "tribal_income": {},
  "teacher_supplies": {"taxpayer": 310},
  "college_savings": 1200,
  "special_needs_adopted": [],
  "away_over_six_months": [],
  "inmate_over_six_months": [],
  "dependents_outside_new_mexico": [],
  "other_income": {}
}
```

**New Mexico's blank forms have no boxes to type in. So the packet has no New Mexico form.** It has pages that say what to write on each line. They print the state's own forms and write on them in blue or black ink. Filing online is easier and free: https://tap.state.nm.us.

Both spouses must have lived in New Mexico all year. If only one did, the couple needs Schedule PIT-B, and the return stops: use `part_year` for the residency.

## Ask everyone

- **`new_mexico_kind`** on every taxed 1099-R, IRAs too:
  - `military`: armed forces retirement pay, or a survivor's pay from it. Up to $30,000 a person isn't taxed. A Thrift Savings Plan is `other`, because the booklet only names retirement pay.
  - `railroad`: from the Railroad Retirement Board
  - `other`: any other pension, 401(k), annuity or IRA
- **`active_duty_pay`**, by person: full-time armed forces pay that's in box 1 of a W-2. It includes annual training and full-time National Guard duty.
- **`tribal_income`**, by person: `{"taxpayer": {"nation": "...", "amount": 30000}}`. It's for an enrolled member of a New Mexico nation, tribe or pueblo who lived on its land, and earned the money there. A pension from that work counts too. Leave out pay that's already exempt here, like Social Security or active duty pay.
- **`college_savings`:** what they put in a New Mexico 529 plan. Other states' plans don't count.
- **`teacher_supplies`**, by person: what a licensed public school teacher spent on supplies for students. Up to $1,000 each counts. Computers, furniture and sports gear don't.
- **`new_mexico_exempt`** on each `tax_exempt_interest` entry: the part from New Mexico and its cities, counties and schools, or from Puerto Rico, Guam, the US Virgin Islands, American Samoa or the Northern Mariana Islands.
- **With any dividends, `us_government_dividends`:** the part from US government bonds. Fannie Mae, Ginnie Mae and Freddie Mac don't count.
- **`new_mexico_railroad`** on each `ssa_1099`, if the script asks: true for an RRB-1099.
- Leave these out if there are none:
  - `taxed_new_mexico_bonds`: interest from New Mexico bonds that the federal return taxes
  - `organ_donation_costs`: travel, lodging and lost pay for donating an organ, theirs or a dependent's
  - `federal_extension`: true if they asked the IRS for more time to file.
  - `extension_payment`

## Ask when it fits

- **`business_outside_new_mexico`**, with a business: did they do any of its work in another state? Yes stops the return.
- **`medical_costs`**, when someone is 65 or older: what they paid for medical care for themselves, a spouse and dependents, that nobody paid back. From $28,000 it's worth a $3,000 deduction and $2,800 in cash. Below that, an estimate is fine.
- **`business_sale_gain`**, when the script asks: the part of their long-term gain that came from selling a business in New Mexico.
- **`special_needs_adopted`**, with dependents: the first names of dependents they adopted who are certified as special needs, by the Children, Youth and Families Department or a child placement agency.

## Rebates and credits on Schedule PIT-RC

These are paid even when there's no tax, so don't skip them. The script asks when they have a child, or when income is $36,000 or less.

- **`away_over_six_months`:** `["taxpayer"]`, `["spouse"]` or both, for anyone who was in New Mexico less than six months.
- **`inmate_over_six_months`:** the same, for an inmate of a public institution.
- **`dependents_outside_new_mexico`:** first names of dependents who aren't New Mexico residents. A student who is away at school still is a resident.
- **`other_income`:** money they, their spouse or their dependents got that isn't on the federal return. The form counts nearly everything, and a wrong total can mean paying a rebate back. By kind, or `{}`:
  - `wages`: a dependent's job
  - `retirement`: a dependent's Social Security or survivor benefits
  - `unemployment`: workers' compensation, or a dependent's unemployment
  - `public_assistance`: TANF, general assistance, SSI
  - `business`, `gains`: a dependent's profit, or an untaxed gain on their home
  - `gifts`: cash, or things they could sell
  - `other`: child support, alimony, VA benefits, scholarships, an inheritance, an insurance or court settlement
  - Leave out loans, SNAP, WIC, medical payments, rent and energy help, and rebates from New Mexico.
- **`home`**, when that total is $24,000 or less: `{"county": "Taos", "property_tax": 600, "rent": 0, "government_paid_rent": false}`, or `{}` if they paid neither.
  - `property_tax`: this year's bill for the home they own and live in, with up to five acres.
  - `rent`: the whole year, with any part the government paid. Only asked at 65 or older.
  - Los Alamos, Santa Fe, Doña Ana and Bernalillo counties give more back, at any age.
- **`day_care`**, when that total is $30,160 or less and a dependent is under 15: `[{"child": "Ana", "days": 200, "paid_per_day": 10}]`, or `[]`. Use one entry for each price. Only count days when all of this is true:
  - The care was in New Mexico, for less than 24 hours a day.
  - They worked. On a joint return both did, unless one is disabled. School and looking for work don't count.
  - They paid, nobody paid them back, and it wasn't pre-tax money.
  - They weren't getting TANF then.
  - They paid over half the cost of the home.
  - The caregiver was 18 or older, and not someone they could claim.
  - Each caregiver has to fill in Form PIT-CG: https://realfile.tax.newmexico.gov/pit-cg.pdf

## The return stops when

- **`taxed_by_another_state`:** another state taxed some of their income.
- **`other_adjustments`:**
  - a net operating loss
  - money taken out of, or moved from, a New Mexico 529 plan that they had deducted before
  - a gift of land for conservation
  - a partnership, S corporation, estate or trust
  - a New Mexico medical care savings account
  - renting out a liquor license, or a cannabis business
  - a National Guard life insurance payment
  - New Mexico tax withheld from oil and gas money
  - a lump sum taxed on Form 4972
- **`business_credits`:** a credit on Schedule PIT-CR. The common ones are solar panels, an electric car or charger, a geothermal heat pump, a rural health care worker, and saving energy in a building.
- A married person is 100 or older. New Mexico doesn't tax their share, and the script can't split it yet.

## Good to know

- New Mexico starts with federal income and takes off the federal standard or itemized deduction. The new federal deductions for tips, overtime, car loans and seniors don't lower New Mexico tax.
- Social Security isn't taxed up to $100,000 of income for one person, or $150,000 for a couple, a head of household or a surviving spouse. One dollar more and all of it is.
- The working families credit is a quarter of the federal earned income credit. New Mexico also gives it to people 18 to 24 without children.
- The child credit is $26 to $637 a child, and it's paid out even with no tax.
- A joint or head of household return takes off $4,000 for every dependent after the first. A surviving spouse doesn't get that.
- For the first $2,500 of long-term gain there's no tax.
- If someone else can claim them, they don't count as an exemption, even if nobody does.
- They can give part of the refund to a fund on Schedule PIT-D. The script leaves that out.
