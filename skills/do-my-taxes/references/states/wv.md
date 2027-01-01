# West Virginia

Read [README.md](README.md) first. The section is `west_virginia`:

```json
"west_virginia": {
  "credit_from_last_year": 0,
  "called_up_pay": {},
  "separation_pay": {},
  "college_savings": {"taxpayer": 1200},
  "able_savings": {},
  "jumpstart_savings": {},
  "long_term_care_premiums": {},
  "certified_disabled": {},
  "volunteer_firefighters": {},
  "permit_training": {},
  "adoption_credit": [],
  "vehicle_tax_credit": 312,
  "home": false,
  "use_tax": 0,
  "other_adjustments": false,
  "other_credits": false
}
```

**The state locks its blank forms, so the packet has no West Virginia form.** It has pages that say what to write on each line. Tell them early: they print the state's own forms, and write the numbers by hand in black ink. The state says it won't make a 2025 IT-140 that people can type in.

## Ask everyone

- **`vehicle_tax_credit`:** West Virginia pays back the property tax on cars and trucks. The state mails a letter called MV-1. Use its "Eligible Amount Paid on Time". No letter? They can get one at mytaxes.wvtax.gov. Most people with a car have one, so don't skip this.
- **`home`:** `false` if they don't own the home they live in. Otherwise see below.
- **`college_savings`**, by person: what they put in West Virginia's SMART529 or prepaid tuition plan. Other states' plans don't count. There's no limit.
- **`able_savings`**, by person: the same for a West Virginia ABLE plan.
- **`jumpstart_savings`**, by person: the same for the Jumpstart Savings Program, for people learning a trade. The most is $25,000.
- **`long_term_care_premiums`**, by person: long-term care insurance they paid for themselves, a spouse, a parent or a dependent. Leave out anything paid from an HSA.
- **`certified_disabled`**, by person: the year it began, in quotes, for anyone a doctor certified as permanently and totally disabled. `{"spouse": "2019"}`
- **`volunteer_firefighters`:** `{"taxpayer": true}` for an active member of a West Virginia volunteer fire department for all of 2025, who was at 30% or more of its activities. The chief has to sign Form VFTC-1. It's $1,000 each.
- **`permit_training`**, by person: the class for their first West Virginia concealed carry permit, if they got the permit. Up to $50, once.
- **`called_up_pay`**, by person: box 1 pay for being called to active duty from the National Guard or Reserve, for an overseas contingency operation. Regular active duty pay doesn't count.
- **`separation_pay`**, by person: active duty pay in the year they left the military, after at least 30 days in a row on active duty.
- **`use_tax`:** `0`, or what they bought without sales tax. There's no estimate table.

  ```json
  "use_tax": {"purchases": 300, "cities": [{"city": "Beckley", "purchases": 300}]}
  ```

  `cities` is for a home in a city with its own 1% sales tax. The state's list is at tax.wv.gov/Documents/SUT/MunicipalitiesImposingSalesAndUseTaxes.pdf, with the date each city started. Use `[]` if theirs isn't on it. If they paid some sales tax to another state, page 43 of the booklet says what to count.
- `federal_extension`: true if they asked the IRS for more time to file. The return then needs the date and a copy of Form 4868.
- `extension_payment` if they made a payment to file later.

## Ask when it applies

- **Not a joint return: `late_spouse`.** `{}` if it doesn't apply. If their husband or wife died in 2023 or 2024 and they haven't remarried, they get another exemption:

  ```json
  "late_spouse": {"died": "2024-03-05", "was_65_or_disabled": true}
  ```

  `was_65_or_disabled` is about the person who died. If they died in 2024, it's worth up to $8,000 more.
- **`west_virginia_kind`** on every taxed 1099-R that isn't from an IRA:
  - `military`: retired pay or survivor benefits, from any uniformed service, the Guard or the Reserve
  - `police_or_fire`: West Virginia state police, city police, deputy sheriffs or firefighters
  - `federal_law_enforcement`: a retired federal officer or firefighter
  - `teachers_or_public`: West Virginia Teachers' or Public Employees' Retirement
  - `federal`: any other federal pension, such as CSRS or FERS
  - `railroad`: from the Railroad Retirement Board
  - `other`: anything else, with the Thrift Savings Plan, a 401(k), and other states' pensions. The state doesn't say if the Thrift Savings Plan counts as `federal`, which could take up to $2,000 off. Tell them to ask at 1-800-982-8297.
- **`west_virginia_railroad`** on each `ssa_1099`, if the script asks: true for an RRB-1099.
- **`west_virginia_exempt`** on each `tax_exempt_interest` entry: the part from West Virginia and its cities, counties and schools, or from Puerto Rico, Guam or the US Virgin Islands.
- **With any dividends, `us_government_dividends`.** If the spouses own different funds, also `us_government_dividends_spouse`.
- **Joint returns:** Treasury interest needs an `owner`. When someone is 65 or older or disabled, so does every interest, dividend, sale and digital income entry. Use `taxpayer`, `spouse` or `joint`. The script may also ask for `loss_carryover_owner` or `student_loan_owner`.
- **With a business, `small_business`:** the state pays back half of the property tax on what the business owns, like tools and equipment. One entry for each property tax year, so often two. `[]` if it paid none.

  ```json
  "small_business": [{"assessed_value": 60000, "paid_on_time": 900, "vehicle_credit": 200}]
  ```

  - `assessed_value`: from all of the business's personal property tax tickets that year, and those of any other business they control
  - `paid_on_time`: paid in 2025, by the due dates
  - `vehicle_credit`: the part of that payment that's already on the MV-1 letter
  - Use `[]` if they own a working interest in oil or gas.
- **`adoption_credit`:** a child under 18 they adopted who isn't their own child or stepchild. `[{"child": "Ana", "amount": 5000}]`. It's $5,000 a child, once. They can spread it over three years, so ask how much was already taken.

## Their home

```json
"home": {
  "people": 4, "disabled_veteran": false,
  "property_tax_paid": 980, "senior_credit": 0, "other_owner_over_limit": false,
  "workers_compensation": 0, "ssi": 0, "income_of_others": 0
}
```

The script only needs the second and third lines when income is low enough.

- `people`: everyone who lives there, counting them.
- `property_tax_paid`: West Virginia property tax paid in 2025 on the home, after any discount and without interest.
- `senior_credit`: people 65 or older or disabled with a homestead exemption may get Form SCTC-A in the mail. Use line 2 of Part III. They mail that original form. `0` if they didn't get one.
- `other_owner_over_limit`: true if someone else owns part of the home and has income over the limit.
- `workers_compensation` and `ssi`: what they got in 2025.
- `income_of_others`: income of anyone in the home who files their own return.
- `disabled_veteran`: for a veteran with an honorable discharge the VA rates at least 90% permanently and totally disabled. A widow(er) counts if the credit was claimed before, they haven't remarried, and the home is the same. All of the property tax comes back, at any income:

  ```json
  "disabled_veteran": {"last_year_second_half": 300, "first_half": 310, "second_half": 310}
  ```

  Those are the second half of 2024 (paid by April 1, 2025), the first half of 2025 (paid by October 1), and the second half of 2025 if they paid it in 2025. Use `0` for a late one.

## It stops

- **`other_adjustments`:**
  - money taken out of SMART529, ABLE or Jumpstart for something else
  - a pension cut because the plan failed (PBGC), or $3,000 or more of income paid back
  - a West Virginia medical savings account, autism trust, or opportunity zone business
  - interest from US bonds that states can tax, or a loan to buy tax-free bonds
  - taxable interest from West Virginia's own bonds
  - a lump sum on Form 4972, or shares in an S corporation bank
  - pay earned in prison, if income is $10,000 or less
  - someone who died in 2025
- **`other_credits`:** income tax paid to another state (Schedule E), a vehicle given to charity, a Neighborhood Investment gift, a historic building, a child care business, apprentices, farm equipment, food given to a food bank, or any business investment credit.
- A W-2 from another state. Kentucky, Maryland, Ohio, Pennsylvania and Virginia are fine: West Virginia taxes that pay, and they don't.
- Use tax in more than four cities.

## Good to know

- Tax starts from federal adjusted gross income. There's no standard deduction, and mortgage interest or gifts don't help. The federal deductions for tips, overtime, car loans and seniors don't lower West Virginia tax.
- Each exemption is $2,000. Someone another person can claim gets $500.
- Rates run from 2.22% to 4.82%. They drop by 5% for 2026, and 2025 stays the same.
- Social Security isn't taxed if federal income is $50,000 or less ($100,000 on a joint return). Over that, 65% of the taxed part comes off. For 2026 all of it does.
- Anyone 65 or older or disabled can take up to $8,000 off, less their pension and Social Security subtractions.
- The Family Tax Credit is automatic. For one person it ends at $18,350 of income. For four, at $34,850.
- The child care credit is half of the federal one.
- Someone who doesn't have to file can claim the vehicle and senior credits at mytaxes.wvtax.gov.
- They can give part of a refund to three state funds (line 26), or leave it for next year (line 27). The script leaves those empty.
