# Indiana

Read [README.md](README.md) first. The section is `indiana`:

```json
"indiana": {
  "county_lived": {"taxpayer": "49", "spouse": "49"},
  "county_worked": {"taxpayer": "49", "spouse": "29"},
  "address_on_january_1": {},
  "rent": [],
  "home_property_tax": [{"county": "49", "months": 12, "paid": 1900}],
  "private_school_children": [],
  "military_pay": {},
  "guard_or_reserve_pay": {},
  "college_gifts": [],
  "college_savings": [{"yours": true, "college": 1200, "school": 0}],
  "educator_supplies": {},
  "other_state_work": {},
  "local_tax_elsewhere": [],
  "use_tax": 0,
  "extension": "none",
  "credit_from_last_year": 0,
  "other_addbacks": false,
  "other_deductions": false,
  "other_credits": false,
  "other_taxes": false
}
```

Amounts by person use `taxpayer` and `spouse`, like `{"spouse": 9000}`, and `{}` means none.

## Ask

- **`county_lived`:** where each person lived on **January 1, 2025**, as a two-digit code in quotes. `data/2025/indiana.json` lists all 92. It decides the county tax for the whole year, even if they moved later. The return covers couples who lived in the same county that day.
- **`county_worked`:** the county of each person's main job on January 1, 2025. Use the county they lived in for anyone retired, at home or out of work. Outside Indiana: `"94"` Illinois, `"95"` Kentucky, `"96"` Michigan, `"97"` Ohio, `"98"` Pennsylvania, `"99"` Wisconsin, `"00"` anywhere else.
- **`address_on_january_1`:** `{}` if they lived at the address on the return. Otherwise, or if that's a post office box, the street address by person: `{"taxpayer": {"street": "7 Example Lane", "city": "Muncie", "state": "IN", "zip": "47302"}}`. For a couple, give both.
- **`rent`:** each place they rented as their main home: `{"paid": 9600, "months": 12, "landlord": "Example Homes, 5 Example Road, Muncie, IN 47302", "address": ""}`. Fill in `address` if it isn't the one on the return. Up to $3,000 comes off. Leave out places whose owner pays no Indiana property tax: government housing, student housing, a nonprofit or a cooperative.
- **`home_property_tax`:** Indiana property tax paid in 2025 on their main home, with the county that was paid. Not on a vacation home. Up to $2,500 comes off. Add `address` if it isn't the one on the return. In Lake County the script picks between this and a credit.
- **`private_school_children`:** first names of dependent children, from kindergarten to grade 12, who went to an Indiana private school or homeschool for at least 180 days and cost them something for it. Each one takes off $1,000. It has to be their own or adopted child, or one a court placed with them. Asked only if there are dependents.
- **`military_pay`:** active duty pay in W-2 box 1. **`guard_or_reserve_pay`:** the same for the National Guard and reserves. Indiana taxes neither.
- **`college_gifts`:** gifts to Indiana colleges: `{"college": "Butler University", "code": "4900", "date": "2025-05-01", "amount": 100}`. The codes are on page 2 of Schedule CC-40. Half comes back, up to $100 ($200 on a joint return). Tuition doesn't count.
- **`college_savings`:** each Indiana529 account they put money in: `college` for college costs, `school` for K-12 tuition, and `yours` false if someone else owns the account. The credit is 20%, up to $1,500. Money put in by April 15, 2026 counts if they told the plan it was for 2025.
- **`educator_supplies`:** what each teacher, librarian, counselor, principal or superintendent in an Indiana **public** school (K-12) spent on classroom supplies and wasn't paid back for. Up to $100 each.
- **`other_state_work`:** pay earned in Kentucky, Michigan, Ohio, Pennsylvania or Wisconsin, like `{"taxpayer": {"state": "KY", "wages": 50000}}`. Only Indiana taxes it. Pay from Illinois stops, because Illinois taxes it too.
- **`local_tax_elsewhere`:** income tax a city or county outside Indiana kept, such as Louisville: `[{"place": "Louisville, KY", "income": 50000, "tax": 1100}]`. Use the final tax, after any refund. It lowers the county tax.
- **`use_tax`:** 7% of what they bought without paying sales tax. Indiana has no table for guessing it.
- **`extension`:** `none`, `federal`, `indiana` or `both`, if they asked for more time to file.
- **`other_addbacks`:** true for any of these, and this skill stops.
  - Student loans an employer paid for them, or a student loan that was forgiven without federal tax
  - State income tax, bonus depreciation or research costs deducted on a Schedule C, now or in an earlier year
- **`other_deductions`:** true for any of these, and this skill stops.
  - Premiums for an Indiana Partnership long-term care policy, or dues for a health care sharing ministry
  - Disability retirement pay, for someone permanently and totally disabled
  - A job in an enterprise zone (the employer gives them Form IT-40QEC)
  - Unemployment or sickness pay from the Railroad Retirement Board
  - Medicaid while living in a nursing home or other care home
  - An Indiana education scholarship, career scholarship or Indiana-only net operating loss
  - Interest from the few Indiana bonds that the federal return taxes and Indiana doesn't
  - Repaid income from an earlier year, a settlement for Holocaust victims or the September 11 attacks, or income earned on a reservation by a member of the tribe
- **`other_credits`:** true for tax paid to another state, an adoption, money put in an Indiana ABLE account, an approved gift to a scholarship granting organization, foster care, Habitat for Humanity or a neighborhood program, a business credit, or a credit carried over from an earlier year. This skill stops.
- **`other_taxes`:** true if they had a household employee, or took money out of an Indiana529 or ABLE account for something it isn't meant for. This skill stops.

## On other entries

- **Each W-2's `state` entry:** add boxes 18 to 20: `{"state": "IN", "wages": 38000, "tax": 1140, "local_wages": 38000, "local_tax": 767.60, "locality": "49"}`. Indiana wants the county tax separately. `locality` is the county code. If two counties took tax, add a second entry with `wages` and `tax` 0.
- **Each 1099:** `indiana_withheld`, and for county tax `indiana_county_withheld` with `indiana_county`.
- **Each dependent under 19, or under 24 and a full-time student:**
  - `indiana_child`: true for their own child, a stepchild, an adopted child, a foster child who lived with them all year, or a child they're the legal guardian of. A grandchild or a niece only counts with guardianship.
  - `indiana_first_year`: true if nobody could have claimed the child before 2025. Not asked for a baby born in 2025.
  - `indiana_adopted_by`: `[]`, `["taxpayer"]`, `["spouse"]` or both, if the adoption was final by December 31.
- **Each tax-exempt interest entry:** `indiana_exempt` is the part from Indiana, a US territory, or another state's bonds they've had since before 2012. Indiana taxes the rest.

## Sometimes needed

The script asks for these when they matter.

- `military_retirement`, `railroad_retirement`, `federal_annuity`: asked if the federal return taxes a pension. The first two are taxable amounts by person, and survivor's benefits count as military retirement. For a civil service pension: `{"taxpayer": {"taxable": 21900, "surviving_spouse": false}}`. Up to $16,000 comes off, less that person's Social Security, from age 62 or for a surviving spouse.
- `long_prison_stay`: true if someone was in prison for 180 days or more. Asked for the credit for people 65 or older with income under $10,000.
- `us_government_dividends`: see the README.
- `extension_payment`

## Good to know

- Indiana starts from federal adjusted gross income. The federal deductions for tips, overtime, car loans and people 65 or older don't lower Indiana tax for 2025. Indiana has its own for tips, overtime and car loans on 2026 returns only.
- The tax is 3%, plus 0.5% to 3% for the county.
- Indiana doesn't tax Social Security, and taxes only part of unemployment, or none.
- Indiana has free e-filing for many people. See the mailing page.
- No staples or paper clips.
- The return is due April 15, 2026. More time to file isn't more time to pay.
