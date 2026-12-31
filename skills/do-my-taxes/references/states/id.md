# Idaho

Read [README.md](README.md) first. The section is `idaho`:

```json
"idaho": {
  "food_credit_lost": [],
  "food_tax_receipts": 0,
  "health_insurance_premiums": 1250.60,
  "long_term_care_premiums": 0,
  "college_savings": 1200,
  "medical_savings": {},
  "homebuyer_savings": {},
  "active_duty_pay_outside_idaho": {},
  "energy_upgrades": [],
  "energy_devices": [],
  "adoption_expenses": [],
  "home_for_family": [],
  "gifts_to_schools": 100,
  "gifts_to_youth_facilities": 0,
  "organ_donation": {},
  "parental_choice": {},
  "public_assistance": false,
  "taxed_by_another_state": false,
  "other_adjustments": false,
  "other_credits": false,
  "untaxed_purchases": 200,
  "credit_from_last_year": 0
}
```

## Ask everyone

- **`food_credit_lost`:** Idaho pays $155 for each person on the return, even with no tax. Did anyone get food stamps (SNAP), spend time in jail, live in the US illegally, or live outside Idaho for any part of a month? List them: `{"who": "taxpayer", "months": 3}`. `who` is `taxpayer`, `spouse` or `dependent 1`.
- **`food_tax_receipts`:** new for 2025. If they kept grocery receipts, they can claim the sales tax on them instead, up to $250 a person. They have to mail copies. Candy, soda and restaurant food don't count. Use 0 if they'd rather take the usual amount.
- **`health_insurance_premiums`:** health, dental, vision and Medicare premiums they paid with taxed money. This counts even with the standard deduction. Leave out what came from a paycheck before tax, what a premium tax credit covered, and what they paid from a health or medical savings account. Medicare premiums are on the SSA-1099.
- **`long_term_care_premiums`:** the same, for long-term care insurance.
- **`premiums_in_medical_expenses`**, if the script asks: `{"health": 0, "long_term_care": 0}`. It's the part of `itemized_deductions.medical_expenses` that was these premiums.
- **`gifts_to_schools`:** money given to Idaho schools, colleges, libraries, museums, public broadcasting, or their foundations. Half comes back, up to $500, or $1,000 on a joint return. It counts even if they don't itemize. Goods don't count.
- **`gifts_to_youth_facilities`:** money or goods given to a group on page 38 of the instructions, such as Idaho Youth Ranch, The Arc in Boise or Hope House in Nampa. Half comes back, up to $100, or $200 on a joint return.
- **`home_for_family`:** does a relative who is 65 or older, or anyone in the family with a developmental disability, live with them and get more than half of their support from them? It's worth $100 each, for up to three. Give `months` and `developmentally_disabled`. For someone on the return, add `who`. The taxpayer and spouse only count for a disability. For anyone else, give `first`, `last`, `relationship` and `birth_date`.
- **`public_assistance`:** was anyone on the return getting cash assistance from Idaho at the end of 2025? Food stamps and WIC don't count. They don't pay the $10 building fund tax.
- **`untaxed_purchases`:** what they paid for things bought without sales tax. The script works out the 6%.

## Ask if it fits

- **`college_savings`:** what they put in Idaho's 529 plan (IDeal). Other states' plans don't count.
- **`medical_savings`:** an Idaho medical savings account, which isn't a federal HSA. By person: `{"taxpayer": {"bank": "Example Bank", "contributions": 1000, "interest": 5, "other_withdrawals": false}}`. `interest` is what's on the federal return. `other_withdrawals` means money spent on something that isn't medical.
- **`homebuyer_savings`:** an Idaho first-time home buyer savings account. The same four answers, without a person, and `first_time_buyer`. True means they live in Idaho, filed an Idaho return for last year, don't own a home, and never owned one anywhere.
- **`active_duty_pay_outside_idaho`:** by person. It's active-duty pay in box 1 of a W-2, for service outside Idaho, if they were on active duty 120 days or more in a row.
- **`energy_upgrades`:** `{"what": "Attic insulation", "cost": 900}`. It's insulation, better windows, storm windows, weather stripping, or duct sealing, in their main home in Idaho. The home has to have been there, or had a building permit, by January 1, 2002.
- **`energy_devices`:** `{"what": "Solar panels", "year": "2024", "cost": 8000}`, with the year in quotes. It's solar, wind or geothermal power or heat, or a certified wood, pellet, gas or propane stove that replaced an old uncertified wood stove. Ask about 2022 to 2025, because Idaho spreads the cost over four years. Always give the whole cost.
- **`adoption_expenses`:** `{"paid": 6000, "deducted_before": 0}` for each child. Only legal and medical costs count, and not for an adoption that fell through.
- **`organ_donation`:** `{"expenses": 800, "carried_over": 0}`, for travel, lodging and lost pay after giving bone marrow or part of an organ.
- **`parental_choice`:** `{"approved": 5000, "expenses": 4200}`. Idaho pays for private or home school costs, but only for families who applied to the state early in 2026 and were approved.
- **`extension_payment`**, and **`donations`** to a fund on the form, are optional. The funds are `nongame_wildlife`, `childrens_trust`, `special_olympics`, `guard_and_reserve`, `red_cross`, `veterans_support`, `food_bank` and `opportunity_scholarship`.

## Pensions, benefits and investments

- **`idaho_kind`** on every pension 1099-R:
  - `military`: military retirement or survivor pay
  - `civil_service`: the old federal system (CSRS or the Foreign Service one). The number on the CSA-1099 starts with 0 to 4. If it starts with 7 or 9, it's FERS: use `other`. If it starts with 8, only the part from CSRS counts, and the yearly notice shows it. Enter that as two entries.
  - `firefighter`: Idaho's Firefighters Retirement Fund. The number has FRF in it.
  - `city_police`: an old Idaho city police fund, or police work that Social Security didn't cover. The number may have IFP in it.
  - `railroad`: from the Railroad Retirement Board
  - `other`: anything else, such as the regular PERSI plan or a company pension. A widow or widower who remarried uses this too.
- **`disabled_retirees`**, by person, if the script asks. True for someone the Social Security Administration, the Railroad Retirement Board or the federal personnel office (OPM) counts as disabled, a war veteran with a disability rating of 10% or more or a disability pension, or someone whose doctor says a permanent disability won't get better.
- **`idaho_railroad`** on each `ssa_1099`: true for an RRB-1099.
- **`idaho_exempt`** on each `tax_exempt_interest` entry: the part from Idaho and its cities, counties and schools, or from Puerto Rico, Guam or the US Virgin Islands.
- **`idaho_property`** on each sale that isn't on a 1099-B: true for land or buildings in Idaho held at least 12 months, cattle or horses held 24 months, or timber held 24 months. Idaho doesn't tax 60% of the gain. Put where it is in the description, like `Lot, Ada County, Idaho`. Stocks, funds and crypto never count.
- **With losses left from last year, `losses_from_outside_idaho`:** are any from before they lived in Idaho? If they sold Idaho property too, `property_loss_carryover` is the part that came from that kind of property.

## The return stops when one of these is true

- **`taxed_by_another_state`:** another state taxed some of their income.
- **`other_adjustments`:**
  - money taken out of an IDeal account for something other than school, or moved to another state's plan or an ABLE account
  - pay from working on a reservation by a tribal member who lives there
  - gold, silver or other bullion they sold
  - computers or lab gear given to an Idaho school or library
  - workers' compensation insurance a self-employed person paid for
  - Idaho lottery prizes under $600 on the federal return
  - a partnership, S corporation, estate or trust
  - an operating loss from another year, or bonus depreciation from past years
  - a lump sum taxed on Form 4972, or interest from Build America bonds
  - a railroad disability pension that's on line 1 of the federal return
- **`other_credits`:** business credits on Form 44, fuel tax refunds on Form 75, tax paid on income they had to pay back, or an old credit Idaho wants back.

## Good to know

- Idaho follows the new federal deductions for tips, overtime, car loans and seniors. A law signed in February 2026 did that, and Idaho reissued its forms on March 2, 2026. Someone who filed before that with the old forms may be due more.
- Social Security isn't taxed. State tax refunds aren't either.
- The tax is 5.3% of taxable income over $4,811, or $9,622 for everyone but single people.
- People who itemize have to take state income tax back out. The script tries both deductions and keeps the better one.
- Military retirees under 62 can use the retirement deduction, new for 2025, if their pay from a job is high enough to have to file a federal return.
- Idaho's $205 child tax credit ends after 2025.
- People whose income is too low to have to file can still get the food credit. The packet writes NRF on the form for them, which means "not required to file".
- Idaho doesn't make people pay estimated tax, so there's no underpayment penalty.
- With an extension, they have until October 15, 2026 to file. They still owe 6% interest on tax paid after April 15, 2026.
