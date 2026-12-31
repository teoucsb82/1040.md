# District of Columbia

Read [README.md](README.md) first. The section is `district_of_columbia`:

```json
"district_of_columbia": {
  "full_year_health_coverage": true,
  "other_adjustments": false,
  "other_credits": false,
  "us_government_dividends": 0,
  "college_savings": {"taxpayer": 1200},
  "teacher_supplies": {},
  "teacher_tuition": {},
  "disabled_income": {},
  "home": {"kind": "rent", "type": "apartment", "rent_paid": 21000, "rent_supplement": 0,
           "landlord": {"name": "Example Homes LLC", "street": "200 Sample Avenue NW", "city": "Washington", "state": "DC", "zip": "20001", "phone": "555-555-0101"}},
  "keep_child_care_affordable": [],
  "credit_from_last_year": 0
}
```

Amounts by person use `taxpayer` and `spouse`, like `{"spouse": 250}`, and `{}` means none.

## Ask

- **`full_year_health_coverage`:** did everyone in the family have health coverage in every month? If not, DC may charge for it. The script checks three exemptions on Schedule HSR: someone can claim them as a dependent, their income is too low to file, or their federal adjusted gross income is $34,743 or less. Otherwise it stops.
- **`college_savings`:** what each person put into DC College Savings Plan accounts they own. Up to $4,000 each. Add what was left over from the last five years.
- **`teacher_supplies` and `teacher_tuition`:** only for a teacher in a DC public or charter school who had the job for all of 2025 or all of 2024. Supplies they weren't paid back for, and tuition or fees for a class, license or test the job requires.
- **`disabled_income`:** only for someone Social Security says is permanently and totally disabled, who gets disability benefits, with less than $100,000 of income in the home. Enter up to $10,000 of their own income that DC taxes. Leave out Social Security, because DC doesn't tax it. Then `household_income` is the income of everyone living in the home, even income that isn't taxed, but not tenants with a lease.
- **`credit_from_last_year`:** line 39 of the 2024 D-40.
- **`home`:** the homeowner and renter credit, worth up to $1,425. The script asks when federal adjusted gross income is $66,000 or less, or $90,000 or less if one of them was 70 or older in 2025. Use `{}` if they don't qualify.
  - They must have lived in the DC home for all of 2025. It can't be public housing, or a building that pays no property tax.
  - A home has only one claim. If they share it with someone else who claims, use `{}`.
  - `kind` is `rent` or `own`, whichever it was on December 31. `type` is `house`, `apartment`, `rooming house`, `condominium` or `cooperative`.
  - **Renters:** `rent_paid` is the rent they paid themselves. Leave out rent paid by someone else, deposits, and charges for food or medical care. If they moved from one DC rental to another, use the last lease's monthly rent times 12. `rent_supplement` is rent help they got under title III of DC's Rental Housing Act of 1977, or 0. It comes off the credit. Give the landlord's name, address and phone.
  - **Owners:** `property_tax` is the DC bill for the year, without late charges or special assessments. Add `square`, `suffix` and `lot` from the bill.
  - Add `address` with `street` and `apt` if the home isn't the address on the return.
- **`keep_child_care_affordable`:** up to $1,200 for each child under 4 on September 30, 2025, in care at a licensed DC center or home. The script asks when DC taxable income is $180,100 or less. Add one entry for each child:

  ```json
  {"child": "dependent 1", "facility": "Example Child Center", "license": "CDC-000", "federal_property": false, "paid": 5200}
  ```

  - `paid` is what they paid themselves in 2025. For a child who was 3 by September 30, only count care through August 31.
  - Leave out a child whose care was paid by DC's subsidy program. `federal_property` is true for a center in a federal building.
  - The center gives them its license number and its tax number. The tax number goes on the paper form by hand, or in the private file if the center is also in `care`.
- **`other_adjustments`:** true for any of these, and this skill stops.
  - Bonus depreciation, large equipment write-offs, or research costs deducted at once
  - Gains left out of federal income for small business stock, or a Qualified Opportunity Fund
  - Pay of a military spouse whose legal home is another state
  - Disability pay before retirement age (Form D-2440), or a student loan repayment program award
  - Health premiums for a domestic partner, costs of a discrimination award, or pay as a poll worker
  - Pension contributions that DC already taxed when they went in
  - Part of a lump-sum pension payment taxed under the special federal rule, or income from an estate or trust
- **`other_credits`:** true for any of these, and this skill stops.
  - Income tax paid to another state
  - Child support by a parent aged 18 to 30 who doesn't live with the child (Schedule N)
  - Alternative fuel cars or chargers, historic homes, or a DC first-time home purchase carryover
  - A credit from the Department of Housing and Community Development

## On other entries

- **Each 1099-R:** `district_of_columbia_kind` is `survivor` (a benefit from the DC or federal government for someone whose spouse or parent earned it), `railroad` (Tier 2 and other railroad retirement) or `other`. DC doesn't tax railroad retirement, or a survivor benefit for someone 62 or older. It does tax ordinary government pensions.
- **Each tax-exempt interest entry:** `district_of_columbia_exempt` is the part from bonds of DC, DC Water, Metro (WMATA), the DC Housing Finance Agency or a US territory. DC taxes the rest, starting with 2025.
- **On a joint return,** add `owner` (`taxpayer`, `spouse` or `joint`) to interest, dividends, sales and digital income when the script asks. A couple can work out DC tax apart on one return, which often saves hundreds of dollars. The script does it when it helps.

## Sometimes needed

- `files_form_d30`: when a business took in more than $12,000. It's false if more than 80% of the money is for the owner's personal services, and equipment, stock or other capital isn't a main source of it. Otherwise the business files Form D-30, and this skill stops.
- `claimed_as_dependent`: when someone else can claim them. True only if that person really does.
- `loss_carryover_owner`, `student_loan_owner` and `us_government_dividends_spouse`: whose it was, on a joint return.
- `extension_payment`: paid with Form FR-127.

## Good to know

- DC doesn't tax Social Security, unemployment or state tax refunds. For 2025, it does tax tips, overtime and what the new senior and car loan deductions take off.
- The standard deduction is $15,000, $22,500 or $30,000. Congress voted down DC's first law on this, and a later DC law put the same amounts back for 2025.
- DC follows the federal choice between itemizing and the standard deduction. The script says when the other choice might save more overall.
- DC's child tax credit isn't on the 2025 form. The script says what it would be worth if it counts.
- Pay from Maryland or Virginia is usually taxed only by DC. If that state withheld tax, they file there to get it back.
- Things bought without sales tax go on Form FR-329, not this return, when they add up to more than $400.
- DC wants a paper return without a copy of the federal one. It's due April 15, 2026.
- Couples should keep their names in the same order as last year.
