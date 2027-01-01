# North Dakota

Read [README.md](README.md) first. The section is `north_dakota`:

```json
"north_dakota": {
  "school_district": "08-001",
  "income_source": "5",
  "other_adjustments": false,
  "other_credits": false,
  "military_pay": {},
  "college_save": 1200,
  "tribal_income": {},
  "subtractions": {},
  "credits": {},
  "credit_from_last_year": 0
}
```

## Ask

- **`school_district`:** the code of the district they lived in for most of the year. Page 19 of the booklet has the list. Bismarck 1 is `08-001`.
- **`income_source`:** the kind of work most of their income came from, as a number in quotes:
  - `1` farming, `2` stores and restaurants, `3` government, `4` education
  - `5` health, legal, accounting, motels and other services
  - `6` construction, `7` manufacturing, `8` transportation, communication and utilities
  - `9` coal, oil and gas, `10` banking, insurance and real estate, `11` military, `12` retirement
- **`military_pay`:** by person, all military pay in box 1 of their W-2s. Active duty, reserve, National Guard, training and bonuses all count. So does civilian pay as a dual status technician. North Dakota doesn't tax it.
- **`college_save`:** what they put in a North Dakota College SAVE account, without rollovers. Up to $5,000 comes off, or $10,000 on a joint return. It doesn't matter whose account it is.
- **`credit_from_last_year`:** the part of last year's refund they left with the state.
- **`north_dakota_kind`** on every taxed 1099-R that isn't an IRA:
  - `military`: a military pension, or a survivor's part of one
  - `peace_officer`: a retired licensed peace officer's own pension from the employer's plan. They need 20 years as a licensed officer, or a disability from the job. A survivor's pension doesn't count, and neither does an IRA.
  - `railroad`: from the Railroad Retirement Board
  - `other`: anything else. North Dakota taxes it.
- **`tribal_income`:** only for an enrolled member of a tribe who lived on a North Dakota reservation all year. By person, their income from reservation sources, like `{"taxpayer": {"wages": 30000}}`. The parts are `wages`, `business` (profit), `retirement`, `qualified_dividends`, `long_term_gain` and `other` (interest, other dividends and unemployment). Leave out anything that's already in another answer, such as military pay, a military pension or Social Security.

The return stops when one of these is true:

- **`other_adjustments`:**
  - a lump sum taxed on federal Form 4972
  - an S corporation that chose to be taxed as a C corporation
  - a renaissance zone, or the exemption for a new or growing business
  - more than one stillborn child
  - farm income averaging (Schedule ND-1FA)
  - money from selling a research credit
  - a taxpayer who died
- **`other_credits`:**
  - income tax paid to another state on the same income
  - a planned gift, such as a charitable trust or annuity (Schedule ND-1PG)
  - an adoption (Schedule ND-1AC)
  - any business or investment credit: child care for employees (new for 2025), interns, apprentices, hiring, automation, research, seed capital, angel investors, farm processing, biodiesel, housing incentive fund, geothermal, or workers who are mobilized or have a disability
  - any North Dakota Schedule K-1

## `subtractions`

Use `{}` if they have none of these:

- `organ_donation`: up to $10,000 of costs for giving an organ, by them or a dependent. Lost pay counts. Leave out what insurance paid or what they deducted.
- `stillborn_child`: `true` for a stillbirth in 2025. They need the state's Certification of Fetal Death.
- `employer_paid_education`: by person, college or job training costs the employer paid, but only the part in box 1 of the W-2. They need a letter from the employer.
- `hiring_bonus`: by person, a signing bonus, moving pay or unusual benefit for a job that's hard to fill. It only counts with the employer's statement about the state's workforce recruitment credit.

## `credits`

Use `{}` if they have none of these. The first four are for gifts, and one gift can't be used for two credits.

```json
"credits": {
  "endowment_gifts": [{"name": "Example Fund", "address": "1 Example Road, Fargo, ND 58102", "border_state": false, "amount": 6000, "from_ira": 0}],
  "endowment_left_over": {"2023": 300},
  "private_school_gifts": [{"name": "Example School", "city": "Fargo", "level": "primary", "amount": 500}],
  "maternity_home_gifts": [{"name": "Example Home", "address": "2 Example Road, Fargo, ND 58102", "amount": 200}],
  "long_term_care_insurance": {"taxpayer": 900},
  "family_care": {"name": "Rosa Sample", "relationship": "Mother", "birth_date": "1945-03-03", "disabled": false, "married": false, "taxable_income": 4000, "paid": 3000}
}
```

- `endowment_gifts`: 40% of gifts to a qualified North Dakota endowment fund, when they gave $5,000 or more to that fund.
  - `from_ira` is money that went straight from an IRA. It also goes in `charity_direct` on the 1099-R.
  - `border_state` is `true` for a fund outside North Dakota that supports a hospital or nursing home near the border.
  - `endowment_deducted`: how much of these gifts is in the donations on federal Schedule A. The script asks when they itemize.
- `endowment_left_over`: unused endowment credit from 2022, 2023 or 2024, by year. It's on line 9 of last year's Schedule ND-1QEC.
- `private_school_gifts`: half of gifts to a school on the state's list, up to half the tax and $2,500 for each level. `level` is `primary` (through 8th grade), `high` or `college`. Tuition, booster clubs and parent groups don't count. If a school has both primary and high school grades, make two entries with the split from the school's letter, or half each without a letter. Add `"made_in_2026": true` for a gift made in 2026 by the due date that they want to count now.
- `maternity_home_gifts`: gifts to a maternity home, child placing agency or pregnancy help center that the state recognizes, up to half the tax and $2,500.
- `long_term_care_insurance`: by person covered, the premiums for a partnership plan policy. Up to $250 each.
- `family_care`: care at home for a relative who is 65 or older, or disabled, with a taxable income of $20,000 or less ($35,000 with a spouse). The helper can't be a relative. `deducted` is the part already in federal medical costs. The credit is gone once federal taxable income is $2,000 over $50,000 ($70,000 on a joint return). One relative only here: a second one would add little, because most people under those limits owe almost no North Dakota tax.

## Sometimes needed

- `home_every_month`: when a W-2 shows Minnesota. Did they come home to North Dakota at least once a month?
- `north_dakota_railroad` on each `ssa_1099` entry, when some of it is taxed: `true` for a Form RRB-1099 from the Railroad Retirement Board.
- `us_government_dividends`: the part of fund dividends from US government bonds.
- `federal_extension`: true if they asked the IRS for more time to file. It fills in the circle on page 1.
- `extension_payment` if they paid with Form ND-1EXT.

## Good to know

- North Dakota starts from federal taxable income. So the new federal deductions for tips, overtime, car loans and seniors count here too, and there's no state standard deduction.
- Most people with a low or middle income owe nothing. The first $48,475 of taxable income is free of tax for a single person, $64,950 for a head of household, and $80,975 on a joint return.
- Social Security isn't taxed. 40% of long-term gains and qualified dividends isn't either.
- **Working in Minnesota or Montana:** those states don't tax a North Dakota resident's pay, so all of it is taxed here. If an employer took out Minnesota or Montana tax, they file there to get it back. Pay from any other state stops the return.
- **Married and both working:** the script works out the marriage penalty credit, up to $312.
- **The primary residence credit isn't on this return.** It takes up to $1,600 off the property tax on a home. They apply every year at tax.nd.gov/prc, from January 1 to April 1. The homestead and disabled veteran credits are also property tax, and go through the county.
- **Use tax isn't on this return.** For things bought without sales tax, there's a separate form at tax.nd.gov.
- The script doesn't offer gifts from the refund, or leaving a refund for next year.
- The script uses Form ND-1 for everyone. Form ND-EZ is a shorter form with the same tax.
- The return needs a full copy of the federal return. The state sends it back without one.
- A bill or refund under $5 is dropped.
