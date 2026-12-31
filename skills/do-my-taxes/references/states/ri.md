# Rhode Island

Read [README.md](README.md) first. The section is `rhode_island`:

```json
"rhode_island": {
  "town": "Providence",
  "college_savings": 1200,
  "partner_insurance": 0,
  "organ_donor_costs": {},
  "use_tax": {"table": true, "big_purchases": []},
  "health_coverage": "all_year",
  "taxed_by_another_state": false,
  "lead_paint_costs": false,
  "other_adjustments": false,
  "other_credits": false,
  "credit_from_last_year": 0
}
```

**Rhode Island charges a penalty for months without health insurance.** Ask about every person on the return, even children.

**The property tax relief claim has to reach the state by April 15, 2026.** An extension doesn't help. Tell anyone who is 65 or older, or gets Social Security disability, right away.

## Ask

- **`town`:** the city or town they live in. It can differ from the mailing address: Wakefield is in South Kingstown.
- **`health_coverage`:** did everyone on the return have health insurance in every month of 2025? One day in a month is enough. Medicare, Medicaid, RIte Care, TRICARE and most job plans count. If so, enter `"all_year"`. If not, see below.
- **`college_savings`:** what they put in a Rhode Island 529 plan (CollegeBound) that they own. Other states' plans don't count, and neither does money moved from another 529. Add anything from earlier years that was over the limit and never subtracted, and tell them to attach how they worked that out.
- **`use_tax`:** did they buy things without sales tax, online or in New Hampshire? Clothes and shoes up to $250 aren't taxed.
  - `0` if they bought nothing like that.
  - `{"purchases": 800, "tax_paid": 0}` if they know the total. `tax_paid` is sales tax paid to other states on the same things.
  - `{"table": true, "big_purchases": [{"item": "Sofa", "price": 1500, "tax_paid": 0}]}` to use the state's table. Each thing that cost $1,000 or more has to be listed, up to four.
  - State law wants them to check the box beside the use tax themselves. The packet says so.
- **`partner_insurance`:** the value of health insurance for a domestic partner or a dependent that an employer added to their pay in box 1 of the W-2.
- **`organ_donor_costs`**, by person: travel, lodging and lost wages that nobody paid back, for someone who gave an organ or bone marrow. It counts once in a lifetime, up to $10,000.
- **`rhode_island_kind`** on every pension 1099-R (not IRAs):
  - `military`: a pension for service in the armed forces, or a survivor's
  - `railroad`: from the Railroad Retirement Board
  - `other`: any other pension, 401(k), 403(b) or annuity
- **`rhode_island_railroad`** on each `ssa_1099`, if the script asks: true for an RRB-1099.
- **`rhode_island_exempt`** on each `tax_exempt_interest` entry: the part from Rhode Island and its cities and towns, or from Puerto Rico, Guam or the US Virgin Islands.
- **With any dividends, `us_government_dividends`:** the part from US government bonds.
- **`rhode_island_withheld`** on a 1099 that shows Rhode Island tax. That 1099 also needs `owner`, `taxpayer` or `spouse`. TDI on a W-2 isn't income tax, so leave it out.
- **`contributions`**, only if they want to give: `drug_program`, `olympic`, `organ_transplant`, `arts`, `wildlife`, `childhood_disease`, `military_family` or `behavioral_health`, like `{"arts": 10}`. It comes out of the refund. The Olympic one is $1, or $2 for a couple.
- **`electoral_fund`:** true if they want $5 ($10 for a couple) of state money to go to the election fund. It costs them nothing. Leave it out if not.
- `extension_payment` if they paid with Form RI-4868.

### Months without health insurance

Give each person `"all_year"` or a list of 12 codes, January to December:

```json
"health_coverage": {
  "taxpayer": ["X", "X", "X", "X", "X", "X", "X", "X", "", "", "", ""],
  "dependent 1": "all_year",
  "dependents_income": 0
}
```

`dependents_income` is the income of any dependent who had to file a tax return. Leave it out if there are no dependents. The codes:

- `X`: covered. `""`: not covered.
- `A`: the cheapest plan cost more than 7.28% of household income. The state's worksheet is on page IND-10 of the health coverage instructions.
- `B`: the first gap of the year, if it was shorter than three months in a row. The script fills this in, unless the gap was in January. Then count the months before January too.
- `C`: lived abroad, or not lawfully present. `D`: a health care sharing ministry. `E`: a member of a federally recognized tribe, or someone who can use the Indian Health Service. `F`: in jail or prison.
- `G1`: two job plans that were each affordable alone, but not together. It counts for everyone, all year.
- `H1`: before a child was adopted, with the month of the adoption. The script fills it in for a baby. `H2`: the month a person died, and after.
- `RI`: an exemption from HealthSource RI, for hardship or religion. They have to apply there first, and they write in the number.

The script fills in the code for income below the filing limit, and then there's no penalty.

### Property tax relief

The script asks when income is $40,730 or less and someone is 65 or older, or gets Social Security. It pays up to $700, to renters too. Enter `false` if they don't want it.

```json
"property_tax_relief": {
  "disability_benefits": false,
  "home_is_taxed": true,
  "payments_are_current": true,
  "arrives_by_deadline": true,
  "people": 1,
  "children": 0,
  "others_income": {},
  "cash_assistance": 0,
  "untaxed_income": 0,
  "bank_withdrawals": 0,
  "rent": 9600,
  "landlord": {"name": "Example Homes", "address": "5 Example Road, Providence", "phone": "555-555-0123"}
}
```

- `disability_benefits`: did they or their spouse get Social Security disability in 2025?
- `home_is_taxed`: a home the city doesn't tax, like some public housing, doesn't count.
- `payments_are_current`: no overdue rent or property tax, for any year.
- `arrives_by_deadline`: will the state have it by April 15, 2026?
- `people`: everyone in the home, but not roomers with their own lease. `children`: dependents under 18.
- `others_income`: the year's income of everyone who isn't on this return: `wages`, `interest_and_dividends`, `business`, `property_sales`, `pensions`, `unemployment`, `benefits` (Social Security) or `other`.
- `untaxed_income`: child support, workers' compensation, VA disability pay and money gifts, for everyone in the home.
- `rent`: for the home alone, without heat, power or furniture, or anything paid with cash welfare. For owners, use `property_tax` in its place, and leave out `landlord`. Enter only their share if someone outside the home owns part. If they own a mobile home on rented land, add 20% of the land rent.
- `claimed_by_someone`, if the script asks: does anyone claim them as a dependent?

Only one person in a home can claim it.

The return stops when one of these is true:

- **`taxed_by_another_state`:** another state taxed some of their income. Many people work in Massachusetts or Connecticut.
- **`lead_paint_costs`:** they paid in 2025 to remove or reduce lead paint in a Rhode Island home. The credit is worth up to $5,000 for each home, even with no tax, so don't skip this one. Form RI-6238 also has to be in by April 15, 2026.
- **`other_adjustments`:**
  - a 529 withdrawal that wasn't for school, or money moved to another state's 529 plan
  - a partnership, S corporation, estate or trust, or tax a business paid for them
  - bonus or Section 179 depreciation from an earlier year that Rhode Island is still spreading out
  - research costs written off under Section 174A
  - art, books or music they made and sold while living in an arts district
  - a Scituate medical savings account or a family education account
  - a licensed cannabis business
  - a Rhode Island tax credit that was paid to them as income, like a Wavemaker Fellowship
  - stock options or investments that qualify for a Rhode Island jobs or venture program
- **`other_credits`:** a Wavemaker Fellowship (student loans, for tech and health jobs), giving to a scholarship organization, historic homes or buildings, low-income housing, Rebuild Rhode Island, new qualified jobs, film or theater production, or a credit they have to pay back.

## Good to know

- There are no itemized deductions. The standard deduction is $10,900, $16,350 for a head of household and $21,800 for a couple or a surviving spouse.
- Someone who can be claimed by another person gets no exemption, but the whole standard deduction.
- Above $254,250 of income the deduction and exemptions shrink, and they're gone above $283,250.
- Social Security and up to $50,000 of pension for each person aren't taxed if that person was born by March 1, 1959, and federal income is under $107,000, or $133,750 for a couple. Military and railroad pensions aren't taxed at any age.
- The state's retirement guide says $133,500 for a couple. The forms and the law say $133,750, so the script uses that.
- The earned income credit is 16% of the federal one, paid out even with no tax. The child care credit is 25% of the federal one.
- The federal deductions for tips, overtime, car loans and seniors don't lower Rhode Island tax.
- A state tax refund that's taxed on the federal return is taxed here too.
- The return asks for a driver's license number on page 2. They can write it in.
- Refunds under $5 are only sent if they ask.
