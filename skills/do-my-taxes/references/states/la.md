# Louisiana

Read [README.md](README.md) first. The section is `louisiana`:

```json
"louisiana": {
  "must_file_federal": true,
  "filed_before": true,
  "untaxed_purchases": 0,
  "vehicles": [{"kind": "hybrid", "make": "Example", "model": "One", "model_year": "2022"}],
  "start_savings": [{"beneficiary": "Ana Sample", "contributed": 600, "unused_from_earlier_years": 0}],
  "start_k12_savings": [],
  "school_costs": [{"who": "dependent 1", "kind": "public", "school": "Example Elementary School", "tuition_and_fees": 60, "uniforms": 180, "books": 0, "supplies": 90}],
  "other_exemptions": {},
  "additions": {},
  "credits": {},
  "credit_carryforwards": {},
  "other_adjustments": false,
  "other_credits": false,
  "credit_from_last_year": 0
}
```

## Ask everyone

- **`must_file_federal`:** does the IRS require them to file a federal return? Use the filing chart in the Form 1040 instructions. If it doesn't, and they're only filing for a refund, Louisiana charges no income tax and gives back what was withheld. Say false only after checking the chart. People someone else can claim have lower limits.
- **`filed_before`:** false if this is their first Louisiana return. The state mails a check for that one.
- **`untaxed_purchases`:** what they bought for themselves without sales tax, such as online or in another state. The tax is 9%. The state has no estimate table, so ask for a real number. Alcohol and tobacco go on Form R-5629 instead.
- **`vehicles`:** every electric or hybrid vehicle they owned or leased that was registered in Louisiana. The fee is $110 for electric and $60 for hybrid, less for part of a year. Ask, because many people don't know about it.
  - `obtained` or `sold`, like `"2025-03-31"`, if it happened in 2025. Add `"sold_to_dealer": true` for a trade-in.
  - `"school_bus": true` has no fee.
  - Leave out any vehicle whose fee they paid on Form R-19000. Use `[]` if none.
- **`start_savings` and `start_k12_savings`:** what they put into Louisiana START or START K12 accounts that they own. Other states' plans don't count.
  - `unused_from_earlier_years`: the part of each earlier year's limit they never used since they opened the account. Their old returns show it. Use 0 if they don't know, and tell them it could be more.
- **`school_costs`:** kindergarten to grade 12, one entry for each dependent and kind of school. Only what the school requires: tuition, fees, uniforms, books and supplies.
  - `kind` is `private`, `home` or `public`. Private school counts in full. The others count for half. For `home`, only textbooks and curricula count, so put them in `books` and leave the rest at 0. The limit is $6,000 a child.
  - `private` is also a lab school run by a public college. `home` needs the state board's approval.
  - Leave out sports, clubs, trips, meals, and anything paid from a START K12 account they deducted. Pre-K only counts at a private school.
- **`other_exemptions`:** only what fits. `{}` if none.
  - `military_pay`: `{"taxpayer": 30000}`, for active duty of 120 days or more in a row. It's the pay in box 1 for service outside Louisiana.
  - `recreation_volunteers`: `["taxpayer"]`, for 30 hours or more, with the department's letter. `volunteer_firefighters`: with 24 hours of training in the year, and on the fire marshal's roster or in the state association.
  - `total_disability_income`: `{"spouse": 6000}`, taxed pay for a permanent, total disability under R.S. 23:1221(2). Don't enter a pension here that's also on a 1099-R.
  - `home_adaptations`: changes to their home for a permanent disability, with family income of $50,000 or less. It takes a doctor's certificate and a notarized statement.
  - `storm_retrofit_cost`: making an existing home stronger against storms, less any grants. Not repairs, and nothing that earned the fortified roof credit.
  - `foster_care_adoptions`: `["dependent 1"]`, for an adoption from foster care that became final in 2025.
  - `tribal_income`: what a tribal member who lives on their reservation earned there.
  - `road_home`, `fortify_homes_grant` and `covid_relief`: grants from those programs that the federal return taxed.
- **`additions`:** `start_refund` or `start_k12_refund`, if they took money back out and didn't use it for school. `{}` if not.
- **`credits`:** `{}` if none.
  - `child_care_staff`: `{"taxpayer": 2}`, for people who work at a child care center in the state's rating system. The number is their level, on Form R-10615. It pays $2,192 to $4,381, even without tax.
  - `infant_adoptions`: `["dependent 1"]`, for a child who isn't related and was under three when placed, adopted privately. $5,000, even without tax. Not for foster care.
  - `stillborn_certificates`: the number of fetal death certificates from 2025 that name someone on this return as the mother. $2,000 each. Ask gently.
  - `pregnancy_funeral_costs`: what they paid for the funeral of someone who died in 2025 because of a pregnancy.
  - `firearm_safety_cost`: what they paid a Louisiana store for a gun safe, lock box or case with a lock. Up to $500.
  - `fortified_roof`: the amount on the state's approval letter. Without a letter, leave it out: the time to apply for 2025 ended on June 30, 2026. Only costs paid on or after July 1, 2025 count. Nobody can have it along with a Fortify Homes grant. With `storm_retrofit_cost` too, add `roof_costs_are_separate`: true if none of the costs are in both.
  - `scholarship_donation` and `foster_care_donation`: the amount on Form R-10604 or R-68009 that earns the credit.
  - `playground_donation` and `maternal_wellness_donation`: the whole gift. The script takes the right part.
- **`credit_carryforwards`:** credit left from 2020 to 2024: `child_care`, `school_readiness`, `firearm_safety`, `scholarship_donation`, `foster_care_donation`. Last year's worksheets show it. Leave out anything that has run out.
- **`credit_from_last_year`:** line 36 of last year's Form IT-540.
- **`other_adjustments`:** true for any of these, and this skill stops.
  - A business that uses Louisiana's bonus depreciation, now or in an earlier year
  - An S corporation, partnership or trust
  - A digital nomad certificate, or pay to a disabled employee the state approved
  - Gain from selling a Louisiana business before 2025, still being paid
  - A medical savings account under Louisiana's own law, or payments from the Military Family Assistance Fund
  - Build America Bonds
- **`other_credits`:** true for any of these, and this skill stops.
  - Tax paid to another state. Ask if they worked, or had rent or a business, outside Louisiana.
  - Any business credit, or one bought from someone else

## On other entries

- **Each taxed 1099-R:** `louisiana_kind`. All but the last are fully exempt at any age.
  - `lasers`: the State Employees' Retirement System
  - `teachers`: the Teachers' Retirement System
  - `federal`: a federal or military pension, and the military Survivor Benefit Plan
  - `railroad`: from the Railroad Retirement Board
  - `exempt_system`: another system on the state's list, with its name in `louisiana_system`. That's the school employees, state police, assessors, clerks of court, district attorneys, municipal and parochial employees, registrars of voters, sheriffs, municipal police and firefighters. Several city systems are on it too. The list is on the state's FAQ page about retirement benefits.
  - `other`: everything else. The first $12,000 for each person 65 or older is exempt, only for the person who got it. That includes 401(k)s and IRAs.
  - The state hasn't said if the Thrift Savings Plan is `federal`. Use `other`, and tell them to ask: 855-307-3893.
  - Money moved from an exempt system to an IRA is `other` once it comes out of the IRA.
  - `louisiana_retired`: the year and month they retired, like `"2015-06"`, for the exempt ones. Without it, the packet says where to write it.
- **Each `tax_exempt_interest`:** `louisiana_exempt`, the part from Louisiana and its parishes, cities and agencies, or from a US territory. Bonds from other states that they have owned since before 1980 count too.
- **`care`:** add `child_care_stars`, like `{"dependent 1": 4}`, for each child under 6 at a day care with a Quality Start rating. The day care gives them Form R-10614. Use the best rating if there were two. `{}` if none. This credit is often bigger than the child care credit itself, so ask.

## Sometimes needed

- `apply_to_next_year`, and `extension_payment` if they paid with Form R-2868V.
- `donations` out of the refund: `military_family_fund`, `coastal_restoration`, `start`, `wildlife`, `cancer_board`, `food_bank`, `make_a_wish`, `red_cross`, `honor_guard`, `dreams_come_true`, `sexual_trauma_center`, `maddies_footprints`. `start` needs an account they own.

## Good to know

- 2025 is the first year of the flat 3% rate. The standard deduction is $12,500, and $25,000 for couples, heads of household and surviving spouses. The exemptions for people, age, blindness and dependents are gone.
- Being someone's dependent doesn't change the deduction.
- The only itemized deduction left is federal medical costs over the federal standard deduction, and only if the federal return itemizes.
- Social Security isn't taxed.
- The federal deductions for tips, overtime, car loans and people 65 or older don't lower Louisiana tax.
- A child claimed on the 2024 return and not this one can still count for school costs in the booklet. The law says something different, so the script only takes this year's dependents.
- START accounts someone else owns, that they gave to for a child from a family with low income, can have twice the limit. The script takes the regular limit. See Revenue Information Bulletin 06-003.
- With federal income of $25,000 or less, the child care credits are paid out even without tax.
- Returns are due May 15, 2026.
- LaTAP on latap.revenue.louisiana.gov is free. Use it, or the state's form in Adobe Reader, if they want the barcode on page 4.
