# return.json

Complete examples are in the repository's `examples/` folder: [family.json](https://github.com/teoucsb82/1040.md/blob/main/examples/family.json) and [single.json](https://github.com/teoucsb82/1040.md/blob/main/examples/single.json).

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
  "main_home_in_us_over_half_year": true,
  "digital_assets": false,
  "eitc": {"qualifying_child_of_another": false, "other_children": []},
  "dependents": [],
  "w2s": [{
    "owner": "taxpayer", "employer": "Example Books",
    "box1": 58000, "box2": 5200, "box3": 58000, "box4": 3596, "box5": 58000, "box6": 841, "box7": 0,
    "box12": {"D": 2000},
    "state": [{"state": "CA", "wages": 58000, "tax": 1900}]
  }],
  "interest": [{"payer": "", "amount": 0, "us_treasury": 0, "federal_withheld": 0, "california_withheld": 0}],
  "dividends": [{"payer": "", "ordinary": 0, "qualified": 0, "capital_gain_distributions": 0,
                 "section_199a": 0, "foreign_tax_paid": 0, "federal_withheld": 0, "california_withheld": 0}],
  "estimated_payments": {"federal": 0, "california": 0},
  "extra_deductions": {
    "qualified_tips": [{"employer": "must match a W-2", "amount": 0}],
    "qualified_overtime": 0,
    "car_loans": [{"vin": "17 characters", "interest": 0}]
  },
  "possible_itemized_deductions": {
    "mortgage_interest": 0, "property_and_vehicle_tax": 0, "charity": 0,
    "medical_over_floor": 0, "other_state_income_tax": 0
  },
  "california": {
    "include": true, "full_year_resident": true, "full_year_health_coverage": true,
    "other_state_credits": false, "qualifies_for_renters_credit": false,
    "use_tax": 0, "mailing_address_is_home": true
  },
  "screening": {}
}
```

Notes:

- `filing_status`: `single`, `mfj`, `hoh` or `qss`. For `mfj`, add a `spouse` object shaped like `taxpayer`.
- `w2s`: boxes 1 to 6 are required. Enter 0 for an empty box. Also enter boxes 8, 10 and 11 if they have amounts. Leave out empty `interest`, `dividends` and `car_loans` entries.
- `screening`: every key from [interview.md](interview.md), each answered.
- Each dependent: `first`, `last`, `relationship`, `birth_date`, `qualifying_child`, `lived_with_you_over_half_year`, `in_us`, `full_time_student`, `disabled`.
- `months_lived_with_you`: on each child who counts for the earned income credit. A whole number from 7 to 12. More than half the year but under 7 months is 7. A child born or who died in 2025 is 12 if they lived with the taxpayer more than half the time they were alive.
- `eitc`: required when income is under the credit's limit, which the script checks. `qualifying_child_of_another` isn't used on joint returns. `other_children` lists children who aren't dependents on this return, with the same keys as a dependent except `qualifying_child`.
- `qualifying_person_name`: for `hoh` or `qss` when the qualifying child isn't a dependent.
- `spouse_death_year`: for `qss`.
- `married_but_lived_apart`: true for a married person filing as head of household.
- `accept_standard_deduction`: true at the top level (federal) or inside `california`, only after the taxpayer chooses it.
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
