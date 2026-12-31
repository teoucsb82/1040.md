# New York

Read [README.md](README.md) first. This covers New York City and Yonkers tax too. The section is `new_york`:

```json
"new_york": {
  "city": "new_york_city",
  "moved_in_or_out_of_city": false,
  "worked_in_yonkers": false,
  "school_district": {"name": "Brooklyn", "code": "071"},
  "public_retirement_contributions": 0,
  "college_savings": 1200,
  "college_savings_taken_back": 0,
  "college_tuition": [{"who": "dependent 2", "college": "Example College", "tuition": 9000}],
  "union_dues": 900,
  "us_government_dividends": 0,
  "use_tax": "table",
  "other_additions": false,
  "other_subtractions": false,
  "other_credits": false
}
```

## On each W-2

- `employer_address`: from box c, written like `"1 Example Plaza, Albany, NY 12207"`. New York wants its own Form IT-2 in place of the W-2.
- **Boxes 18 to 20** go in the same `state` entry: `{"state": "NY", "wages": 60000, "tax": 2900, "locality": "NYC", "local_wages": 60000, "local_tax": 1900}`.
- `disability_insurance`: NYSDI from box 14.
- `retirement_plan`: true if that box 13 box is checked. `box14` is optional: `[{"what": "UNION", "amount": 900}]`, up to four.

## Ask

- **`city`:** did they live all year in `new_york_city`, in `yonkers`, or in `neither`? Someone who moved in or out during the year, or whose spouse lived elsewhere, has `moved_in_or_out_of_city` true, and this skill stops.
- **`nyc_living_quarters`:** only when they don't live in the city. Did either of them have a home there to use, even without sleeping there? If so, also `nyc_days`.
- **School district:** the one they live in, even with no children. Find the code by county at www.tax.ny.gov/pit/file/school_district.
- **County:** in `address`, or `county` here. Manhattan is New York, Brooklyn is Kings, Staten Island is Richmond.
- **Deductions:** ask for mortgage interest, property tax, charity and medical bills even if the federal return uses the standard deduction. New York's is much smaller, and it has no cap on property tax. The script picks the better one.
- **`union_dues`:** New York still allows them. So does `home_equity_interest`, on up to $100,000 of a loan the federal return can't use.
- **College:** undergraduate tuition they paid for themselves, a spouse or a dependent, after scholarships. Not room, board or books. The script picks between the credit and the deduction.
- **`college_savings`:** what they put in New York's 529 plan. `college_savings_taken_back` is money taken out for anything else, and this skill stops.
- **`public_retirement_contributions`:** 414(h) in W-2 box 14, for teachers and other public employees.

## Sometimes needed

- `railroad_pension`: with an IRA withdrawal or pension. It's the taxable part of railroad retirement on a green Form RRB-1099-R. States can't tax it, but New York's booklet doesn't say where it goes, so the return stops if there is any. Enter 0 if none.
- `pensions`: with an IRA withdrawal or pension. For each person, `{"taxpayer": {"government": 0, "other": 12000}}`. `government` is a New York or US government pension, and isn't taxed at all. `other` is the taxable part of other pensions, 401(k)s and IRAs that came after age 59 and a half. New York leaves out up to $20,000 of it a person. Don't count an annuity they bought themselves.
- `other_states_bond_interest`: with tax-exempt interest. The part from states other than New York.
- `months_lived_with_you` on each child, for the earned income credit.
- **Child care:** the same `care` section as the federal return. Write each provider's address like an employer's.
- `listed_as_dependent`: only when the script asks. True if someone else's New York return lists them as a dependent, not just if someone could.
- **City tax held from a pension:** if a 1099-R shows New York City or Yonkers tax in box 17, add `nyc_withheld` or `yonkers_withheld` to it. The return stops, because this skill can't fill that part in yet.

## This skill stops for

- `other_additions` and `other_subtractions`: anything on Form IT-225, such as New York City's pre-tax health plan (IRC 125) for city employees.
- `other_credits`: long-term care insurance, solar, historic homes, volunteer firefighters, a noncustodial parent's credit, tax paid to another state, or gifts to the state's Charitable Gifts Trust Fund.
- Working in Yonkers without living there, or self-employment income over $50,000 around New York City.

## Good to know

- Lower-income families in New York City with a dependent get their city income tax back (Form IT-270, new for 2025). The script works it out.
- With income of $18,000 or less, Form IT-214 may pay a little for property tax or rent. This skill doesn't fill it in.
- New York says people whose software can e-file must. This skill can't, so mailing is allowed.
