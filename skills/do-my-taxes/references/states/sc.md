# South Carolina

Read [README.md](README.md) first. The section is `south_carolina`:

```json
"south_carolina": {
  "county": "Richland",
  "taxed_by_another_state": false,
  "other_adjustments": false,
  "other_credits": false,
  "guard_reserve_pay": {},
  "volunteer": {},
  "subsistence": {},
  "college_savings": 1200,
  "able_savings": 0,
  "identity_protection": 0,
  "special_needs_adopted_children": 0,
  "home_insurance": 1450,
  "home_insurance_carried_in": 0,
  "nursing_home": 0,
  "premarital_course": false,
  "teacher_supplies": {"taxpayer": 250},
  "teacher_claim_in_time": true,
  "tuition": [],
  "parental_credit": [],
  "use_tax": 14,
  "credit_from_last_year": 0
}
```

**South Carolina's blank forms have no boxes to type in, so the packet has no South Carolina form.** It has pages that say what to write on each line. Tell them early: they print the state's forms, copy the numbers by hand in black ink, sign and mail. The links are on those pages. `setup_state.py SC` only downloads the instructions and tax tables.

## Ask

- **`south_carolina_kind`** on each taxed 1099-R, IRAs too:
  - `own`: their own pension, IRA, 401(k), 403(b), 457(b) or government plan. An IRA they took over from a late spouse as their own counts here.
  - `military`: their own military retired pay. It also needs `total_service_months` (all their military time) and `guard_reserve_months` (the part that was inactive time in the Guard or Reserves, 0 if none). For a South Carolina National Guard stipend, use the same number for both.
  - `disability`: a pension for a total and permanent disability. They can't hold a real job, and a doctor says so in writing.
  - `railroad`: from the Railroad Retirement Board
  - `late_spouse`: a late spouse's plan, paid to them as the survivor
  - `military_late_spouse`: survivor benefits for a late spouse's military service
  - `inherited_other`: inherited from anyone else
  - `not_qualified`: an annuity they bought themselves, or anything else that isn't a retirement plan
- **`late_spouse_birth_date`** with both of the late spouse kinds. The deduction goes by the age the late spouse would be now.
- **`south_carolina_exempt`** on each `tax_exempt_interest` entry: the part from South Carolina, Puerto Rico, Guam or another US territory.
- **With any dividends, `us_government_dividends`:** the part from US government bonds. Fannie Mae, Freddie Mac and Ginnie Mae don't count.
- **`guard_reserve_pay`**, by person: Guard or Reserve pay in box 1 of a W-2, for weekend drills and up to 15 days of yearly training. A Reserve member who isn't on active duty gets 14 days, plus up to 2 travel days. A full-time Guard or Reserve employee can only count 15 days of training and 24 days of drills, at their daily pay.
- **`volunteer`**, by person, like `{"taxpayer": "firefighter"}`. They need the certificate. The kinds: `firefighter`, `rescue_squad`, `hazmat`, `reserve_police`, `dnr_deputy`, `state_guard`, `constable`.
- **`subsistence`**, by person, like `{"taxpayer": {"days": 230}}`: regular workdays as a police officer, a full-time firefighter or a full-time emergency medical worker. The employer has the number.
- **`college_savings`:** what they put in Future Scholar from January 1, 2025 to April 15, 2026, or in the Tuition Prepayment Program during 2025. Leave out what they took off on the 2024 return.
- **`able_savings`:** what they put in a Palmetto ABLE account during 2025.
- **`identity_protection`:** what they paid for identity theft protection. Only for someone who filed a South Carolina return for a year from 1998 to 2012, or whose details were on one.
- **`special_needs_adopted_children`**, with dependents: how many were adopted with a special needs letter from the state's Department of Social Services.
- **`active_business`**, with a business profit. The state can tax part of the profit at 3%. Pay for their own work doesn't count.
  - `"safe_harbor"` calls half of it pay. Most people want this. The profits together can't be over $100,000.
  - A dollar amount, if they worked out the pay part themselves. It has to be what the work is worth.
  - `false` skips it.
- **`home_insurance`:** the 2025 premium for insurance on the home they live in. Only the part over 5% of income counts. `home_insurance_carried_in` is line 11 of last year's Schedule TC-44.
- **`nursing_home`:** what they paid for nursing care that a doctor certified, for anyone. Leave out what Medicaid or the VA paid.
- **`premarital_course`:** true only if they got a South Carolina marriage license in 2025 that says they finished a course. The couple took at least six hours together, in the 12 months before.
- **`teacher_supplies`**, by person: what a South Carolina classroom teacher spent from July 1, 2025. Leave out a teacher who could be paid back by the state, even if they weren't. Private school teachers can count.
  - `teacher_claim_in_time` is true if the return gets filed by June 30, 2026. The state doesn't take the credit after that.
- **`tuition`:** one entry for each student who finished high school and went to a South Carolina college:

  ```json
  {"student": "Leo Sample", "college": "Clemson University", "eligible": true, "one_semester": false, "independent_college": false,
   "life_or_palmetto": [], "paid": {"spring": 2500, "fall": 3200}, "scholarships": 2500, "paid_by_others": 0}
  ```

  - `eligible`: go through the questions on page 1 of Form I-319 with them. The common reasons for no are fewer than 30 credit hours in 2025, a LIFE or Palmetto Fellows Scholarship in every term, or more than four years since they started. For one semester it's 15 hours, or 12 at Converse and Wofford.
  - `one_semester`: true if they went in the spring or the fall, but not both.
  - `independent_college`: true for a private four-year college.
  - `life_or_palmetto`: the terms with one of those scholarships, like `["spring"]`.
  - `paid`: tuition and required fees by term (`spring`, `summer`, `fall`, `interim`), before scholarships. Leave out rooms, books and meals.
  - `paid_by_others`: the part that someone not on this return paid. That person can claim their own share.
- **`parental_credit`:** only with a Parental Refundable Credit Approval Notice from the state. One entry for each student: `{"student": "Leo Sample", "tuition": 14000, "grants": 4000, "approved": 6500}`. `grants` are from Exceptional SC.
- **`use_tax`:** the state and county sales tax rate where they live, times what they bought without paying sales tax. The state has no table to estimate it.
- **`county`:** the one they live in.
- `extension_payment` if they paid with a request for more time.

The return stops when one of these is true:

- **`taxed_by_another_state`:** another state taxed some of their income, or they have a business, a rental or land in another state.
- **`other_adjustments`:**
  - bonus depreciation or Section 179, this year or in an earlier one, or research costs
  - a business loss carried over from another year
  - a Catastrophe Savings Account
  - an inherited or sold property with a different cost for the state, or an installment sale
  - a 529 or Tuition Prepayment withdrawal for something that isn't school
  - farm aid from the US Department of Agriculture
  - a legislator's travel costs, a preceptor's extra rotations, or costs of Guard or Reserve duty taken off on the federal return
  - a lump sum taxed on Form 4972
- **`other_credits`:** solar or geothermal equipment, making a home stronger against storms (TC-43), tax another state took on money they put in a retirement plan while they lived there (TC-29, for retirees who moved here), a home fire sprinkler system, a preceptor, a pregnancy resource center or another gift with a state credit, milk (I-334) or ammonia additive (I-333), credits left from earlier years, or anything else on SC1040TC that isn't listed above.

## Good to know

- South Carolina follows federal law as it was at the end of 2024. The new federal deductions for tips, overtime, car loans and seniors don't lower its tax. Neither does the bigger standard deduction. The script adds them back on line e, and the packet says what to write on the page that explains it.
- For itemizers, only $10,000 of state and local taxes counts. The booklet's worksheet for line a prints $40,000, but the state's Information Letter 26-4 says to use the old limit. The script does.
- People 65 and older get up to $15,000 off, less their own retirement and military deductions.
- The state's earned income credit is 125% of the federal one. It can only bring the tax down to zero.
- Everyone had until October 15, 2026 to file, but the tax was due April 15, 2026.
- New tax rates and a new deduction start with 2026. They aren't on this return.
- Someone who owes $15,000 or more has to file and pay electronically. The packet says so.
