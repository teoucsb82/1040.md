# return.json

Complete examples are in the repository's `examples/` folder: [family.json](https://github.com/teoucsb82/1040.md/blob/main/examples/family.json), [single.json](https://github.com/teoucsb82/1040.md/blob/main/examples/single.json), [reseller.json](https://github.com/teoucsb82/1040.md/blob/main/examples/reseller.json) with a side business and crypto, [retiree.json](https://github.com/teoucsb82/1040.md/blob/main/examples/retiree.json) with a pension, Social Security and a health savings account, and [parents.json](https://github.com/teoucsb82/1040.md/blob/main/examples/parents.json) with college, child care and Marketplace insurance.

Amounts are numbers, with cents if you have them. Dates are `YYYY-MM-DD`. Yes-or-no answers are `true` or `false`, and a missing one is an error. **Never put Social Security or bank numbers in this file.** `prepare.py` stops if it finds one, or an entry named like `ssn`, `routing` or `account`.

```json
{
  "tax_year": 2025,
  "filing_status": "single",
  "taxpayer": {
    "first": "Sam", "middle_initial": "", "last": "Example", "suffix": "",
    "birth_date": "1994-08-20", "occupation": "Bookseller",
    "blind": false, "can_be_claimed_as_dependent": false,
    "phone": "", "email": ""
  },
  "address": {"street": "", "apt": "", "city": "", "state": "CA", "zip": "", "county": ""},
  "states": [{"state": "CA", "residency": "full_year"}],
  "main_home_in_us_over_half_year": true,
  "digital_assets": false,
  "eitc": {"qualifying_child_of_another": false, "other_children": []},
  "dependents": [],
  "w2s": [{
    "owner": "taxpayer", "employer": "Example Books",
    "box1": 58000, "box2": 5200, "box3": 58000, "box4": 3596, "box5": 58000, "box6": 841, "box7": 0,
    "box12": {"D": 2000},
    "state": [{"state": "CA", "wages": 58000, "tax": 1900, "disability_insurance": 696}]
  }],
  "interest": [{"payer": "", "amount": 0, "us_treasury": 0, "federal_withheld": 0, "california_withheld": 0}],
  "dividends": [{"payer": "", "ordinary": 0, "qualified": 0, "capital_gain_distributions": 0,
                 "box2b": 0, "box2c": 0, "box2d": 0,
                 "section_199a": 0, "foreign_tax_paid": 0, "federal_withheld": 0, "california_withheld": 0}],
  "sales": [
    {"broker": "Example Brokerage", "term": "long", "proceeds": 12000, "cost": 9000,
     "on_1099b": true, "basis_reported_to_irs": true},
    {"broker": "Example Brokerage", "term": "short", "proceeds": 5000, "cost": 0, "correct_cost": 4900,
     "on_1099b": true, "basis_reported_to_irs": false,
     "description": "50 sh Example Co (RSU)", "acquired": "2025-02-10", "sold": "2025-06-03"}
  ],
  "capital_loss_carryover": {"short": 0, "long": 0},
  "retirement_income": [{"payer": "", "owner": "taxpayer", "kind": "ira", "code": "7", "box1": 0,
                         "nondeductible_contributions": false, "converted_to_roth": false, "rolled_over": 0, "charity_direct": 0,
                         "federal_withheld": 0, "california_withheld": 0}],
  "ssa_1099": [{"owner": "taxpayer", "box5": 0, "includes_earlier_years": false, "federal_withheld": 0}],
  "unemployment": [{"owner": "taxpayer", "amount": 0, "repaid": 0, "federal_withheld": 0, "california_withheld": 0}],
  "state_refund": {"amount": 0, "itemized_last_year": false},
  "tax_exempt_interest": [{"payer": "Example Fund", "amount": 0, "private_activity": 0, "california_exempt": 0}],
  "hsa": [],
  "education": [],
  "care": {},
  "marketplace": {},
  "adjustments": {"student_loan_interest": 0, "educator_expenses": {"taxpayer": 0},
                  "ira": {"taxpayer": {"traditional": 0, "roth": 0, "covered_by_work_plan": false}}},
  "businesses": [],
  "digital_income": [],
  "estimated_payments": {"federal": 0, "california": 0},
  "extra_deductions": {
    "qualified_tips": [{"employer": "must match a W-2", "amount": 0}],
    "qualified_overtime": 0,
    "car_loans": [{"vin": "17 characters", "interest": 0}]
  },
  "itemized_deductions": {
    "medical_expenses": 0, "other_state_income_tax": 0, "sales_tax": 0,
    "real_estate_tax": 0, "personal_property_tax": 0,
    "mortgage_interest": 0, "points_not_on_1098": 0, "mortgage_within_limits": true,
    "charity_cash": 0, "charity_noncash": 0
  },
  "screening": {}
}
```

Notes:

- `filing_status`: `single`, `mfj`, `hoh` or `qss`. For `mfj`, add a `spouse` object shaped like `taxpayer`.
- `tax_year`: 2025, or 2026 for a draft. The extra answers 2026 needs are in [year-2026.md](year-2026.md).
- `states`: required. One entry for each state return they want, or `[]` for none. `residency` is `full_year`, `part_year` or `nonresident`. A split year is two `part_year` entries. Alabama, Arizona, Arkansas, California, Colorado, Connecticut, Delaware, District of Columbia, Georgia, Hawaii, Idaho, Illinois, Indiana, Iowa, Kansas, Kentucky, Louisiana, Maine, Maryland, Massachusetts, Michigan, Minnesota, Mississippi, Missouri, Montana, Nebraska, New Jersey, New Mexico, New York, North Carolina, North Dakota, Ohio, Oklahoma, Oregon, Pennsylvania, Rhode Island, South Carolina, Utah, Vermont, Virginia, West Virginia and Wisconsin are prepared for the full year, and the rest are listed as not prepared. Each has its own section, such as `california`, described in [states/](states/README.md).
- `w2s`: boxes 1 to 6 are required. Enter 0 for an empty box. Also enter boxes 8, 10 and 11 if they have amounts. Leave out empty `interest`, `dividends` and `car_loans` entries.
- `document`: the file a number came from. If two files share a name, write the folder too, such as `bank/1099.pdf`. For a total of several papers, name them all: `"1098-a.pdf, 1098-b.pdf"`. Add it to any entry in a list, such as `"document": "w2-hospital.pdf"` in a W-2, and it covers everything in that entry.
  - For answers that aren't in a list, use `documents` at the top level: `"documents": {"utah.use_tax": "receipts.pdf", "adjustments": "1098-e.pdf"}`. Name the place the way this file does, and count lists from 1, like `w2s[1]`. The closest name wins.
  - Write `"none"` when they only said it, with no paper behind it. Leave it out only if you don't know, because then `intake.py` can't check the amount.
  - It never changes the tax. It shows up in the file that says where every number came from. Never put a private number in it.
- `screening`: every key from [interview.md](interview.md), each answered.
- Each dependent: `first`, `last`, `relationship`, `birth_date`, `qualifying_child`, `lived_with_you_over_half_year`, `in_us`, `full_time_student`, `disabled`.
- `months_lived_with_you`: on each child who counts for the earned income credit. A whole number from 7 to 12. More than half the year but under 7 months is 7. A child born or who died in 2025 is 12 if they lived with the taxpayer more than half the time they were alive.
- `eitc`: required when income is under the credit's limit, which the script checks. `qualifying_child_of_another` isn't used on joint returns. `other_children` lists children who aren't dependents on this return, with the same keys as a dependent except `qualifying_child`.
- `qualifying_person_name`: for `hoh` or `qss` when the qualifying child isn't a dependent.
- `spouse_death_year`: for `qss`.
- `married_but_lived_apart`: true for a married person filing as head of household.
- `itemized_deductions`: required. `{}` means they have none. `medical_expenses` is the total before the 7.5% floor. `mortgage_within_limits` is required when there's mortgage interest.
- `sales`: required. `[]` means they sold nothing.
  - `term`: `short` for one year or less, `long` for more.
  - A sale that needs Form 8949 also needs `description`, `acquired` and `sold`. That's any sale without basis reported to the IRS, with a wash sale, or with a wrong cost. `acquired` can be `VARIOUS` or `INHERITED`.
  - `see_statement`: true enters one total for many trades, with the broker's list attached. It replaces those three.
  - `cost` is what the 1099-B shows. `correct_cost` is only for a cost that's wrong there. `wash_sale_loss` is box 1g.
  - `digital`: true for crypto. Then `on_1099b` means it's on a 1099-DA, and `collectible` is required.
- `retirement_income`: required. `[]` means none. One entry for each 1099-R. `kind` is `ira` or `pension` (which includes a 401(k)), and `code` is box 7.
  - A pension also needs `box2a`. An IRA needs the two yes-or-no answers, except with code Q.
  - Code 1 needs `early_exception`. `rolled_over` is for money they put back themselves, not a code G direct rollover.
- `ssa_1099`: required. `[]` means none. `box5` is the net benefits on an SSA-1099 or RRB-1099.
- `unemployment`: required. `[]` means none. `amount` is 1099-G box 1, and `repaid` is what they paid back this year. Add `"railroad": true` for unemployment or sickness pay from the Railroad Retirement Board.
- `state_refund`: required. `{}` means none. If they itemized last year, also `deducted_income_tax_last_year`, `unusual`, last year's Schedule A as `line_5a`, `line_5d`, `line_5e` and `line_17`, `filing_status_last_year`, and `age_or_blind_boxes_last_year` (0 to 4).
- `tax_exempt_interest`: required. `[]` means none. `california_exempt` is only needed for a California return.
- `hsa`: required. `[]` means none. One entry for each person, with all their accounts added together:
  - Required: `owner`, `coverage_by_month` (12 of `self`, `family` or `none`), `failed_testing_period` and `funded_from_ira`.
  - Amounts: `contributions`, `distributions`, `rolled_over`, `medical_expenses`. `disabled` is needed if some money went to anything else. `family_limit_share` splits the family limit unevenly.
  - `failed_testing_period`: true if they put in a full year's money last year because they were covered in December, then lost that coverage.
- `education`: required. `[]` means none. One entry for each student:
  - `student` is `taxpayer`, `spouse` or `dependent 1` (the first one in `dependents`).
  - Amounts: `paid`, `other_books`, `tax_free_help`. Also `earlier_american_opportunity_years`, a number.
  - Yes or no: `half_time_in_degree_program`, `finished_four_years_before` (before this year began), `drug_felony`.
  - `schools`: one or two, each with `name`, `address`, `ein` (from Form 1098-T, like `12-3456789`), `form_1098t_this_year`, and `form_1098t_last_year_box_7` (last year's 1098-T from that school had box 7 checked).
- `under_24`: only when the script asks. `full_time_student`, `earned_half_of_support` and `parent_alive`.
- `care`: required. `{}` means none.
  - `providers`: `name`, `address` (street, city, state and ZIP), `household_employee`, `relative_who_cannot_count`, `paid`. California also needs `kind` (`person` or `organization`), `phone` and `care_address`.
  - `people`: `who`, `expenses`, `cannot_care_for_self`. For California, `custody_percent` if custody is shared.
  - `benefits`: with W-2 box 10 money, `carried_in`, `forfeited` and `expenses_incurred`.
  - `student_or_disabled`: joint returns only. The spouse who was a full-time student or disabled, with what they earned in each of those months, such as `{"spouse": [0, 0, 0, 0, 0]}`.
- `marketplace`: required. `{}` means none.
  - `policies`: one for each Form 1095-A, with `months`: 12 rows of `[column A, column B, column C]`, January first.
  - Yes or no: `shared_with_another_family`, `other_coverage_offered`, `changes_not_reported`, `someone_not_lawfully_present`, `married_this_year`.
  - `dependents_income`: with dependents, the income of any who have to file a return. `marketplace_expected_100_percent` only if the script asks.
- `retirement_savings`: only when the script asks. For each person, `full_time_student`, `distributions`, and `other_contributions` that aren't on a W-2 or in `adjustments`.
- `adjustments`: required. `{}` means none. `educator_expenses` is by person. With `ira`, list every person on the return, with 0 for anyone who put nothing in.
- `digital_income`: required. `[]` means no crypto rewards. Each entry has a `source` and an `amount`, the value in dollars when received.
- `businesses`: required. `[]` means no self-employed work. Each entry:
  - Required: `owner`, `what`, `code` (6 digits), `started_this_year`, `cash_method`, `materially_participates`, `employees_or_equipment`, `paid_contractors_600`, `gross_receipts`. If contractors were paid $600 or more ($2,000 for 2026), add `filed_1099s`. If it lost money, add `all_at_risk`.
  - Optional: `name`, `returns`, `other_income`, `meals` (the full cost), `other_expenses` (a list of `description` and `amount`).
  - `expenses`: `advertising`, `commissions_and_fees`, `contract_labor`, `insurance_not_health`, `business_loan_interest`, `legal_and_professional`, `office`, `rent_equipment`, `rent_property`, `repairs`, `supplies`, `taxes_and_licenses`, `travel`, `utilities`.
  - `inventory`: `start`, `purchases` and `end`, plus `materials` and `other` if there are any. All at cost.
  - `vehicle`: `business_miles` (a list with one number for each mileage rate that year, so one number for 2025 and two for 2026), `commuting_miles`, `other_miles`, `in_service`, `personal_use_off_duty`, `another_vehicle`, `has_mileage_log`, `log_is_written`, `standard_mileage_not_allowed`.
  - `home_office`: `home_square_feet`, `office_square_feet`, `regular_exclusive_all_year`.
- `qbi_loss_carryforward`: required with a business. Line 16 of last year's Form 8995, or 0.
- `capital_loss_carryover`: required, as positive numbers.
- `disability_insurance`: CASDI or SDI from W-2 box 14.
- `mailing_address_is_home`: if false, the home address on Form 540 Side 1 must be written in by hand.

## prior-year.json

`import_transcript.py` writes this file. It's separate from `return.json`, and nothing in it is copied there. Every item is last year's fact, to confirm with the taxpayer.

- `tax_year`, `filing_status`: last year's. `mfs` can appear here, though this skill can't prepare one.
- `totals`: last year's amounts by name, as filed. A negative `refund_amount` is a refund.
- `irs_changed`: lines where the IRS computer's figure differs from the return.
- `not_found`, `repeated`: lines to check against the taxpayer's own copy.
- `carry_over`: a `topic`, a `hint` and its `source`.
- `ask`: a `topic`, a `question`, its `source`, and sometimes the form to `expect`.

`prepare.py return.json --check --compare prior-year.json` shows the two years side by side. With a transcript for the same year, it checks a return against what the IRS has. Differences are shown, and never stop the return.
