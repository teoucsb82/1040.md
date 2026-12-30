# Virginia

Read [README.md](README.md) first. The section is `virginia`:

```json
"virginia": {
  "locality": "760",
  "filed_last_year": true,
  "name_or_status_changed": false,
  "address_changed": false,
  "other_adjustments": false,
  "other_credits": false,
  "us_government_dividends": 0,
  "disability_pay": {},
  "national_guard_pay": {},
  "military_basic_pay": {},
  "government_salary": {},
  "college_savings": [{"plan": "Invest529 for Ana", "owner": "taxpayer", "amount": 1200}],
  "able_savings": [],
  "other_deductions": {"teacher_courses": 500},
  "use_tax": {"purchases": 200, "food": 0},
  "credit_from_last_year": 0
}
```

Amounts by person use `taxpayer` and `spouse`, like `{"spouse": 9000}`, and `{}` means none.

## Ask

- **Where they lived on January 1, 2026:** `locality` is the three-digit code of that city or county, in quotes. `data/2025/virginia.json` lists them. A city and a county can share a name, such as Fairfax (`"600"` and `"059"`), so ask which.
- **Since last year:** did they file a Virginia return for 2024? Did their name, filing status or address change?
- **College savings:** what went into each Virginia 529 account (Invest529, Prepaid529, CollegeAmerica, CollegeWealth). Other states' plans don't count. Only the account's owner can take it off, up to $4,000 for each account, with no limit from age 70. Add what was left over from earlier years.
- **`able_savings`:** the same for ABLEnow accounts, up to $2,000 each.
- **`disability_pay`:** pay in W-2 box 1 for a permanent and total disability. Someone 65 or older gets this or the age deduction, and the script picks.
- **Military and government pay** in W-2 box 1. The same pay counts only once.
  - `national_guard_pay`: from the Virginia National Guard only, rank O6 or below, for up to 39 days.
  - `military_basic_pay`: basic pay while on active duty for more than 90 days in a row.
  - `government_salary`: from a federal or state job, if all their jobs together paid $15,000 or less. Not city or county pay.
- **`other_deductions`:** leave out what doesn't apply.
  - `foster_children`: how many of their dependents are in permanent foster care with them
  - `bone_marrow_fee`: a screening to become a donor
  - `teacher_courses`: tuition a licensed K-12 teacher paid for courses the job requires
  - `long_term_care_premiums`: only if no part was deducted on the federal return
  - `school_construction_gifts`: to the Virginia Public School Construction Grants Program
  - `energy_sales_tax`: sales tax paid on energy efficient equipment or appliances
  - `organ_donor_costs`: a living donor's own costs
  - `older_worker_premiums`: medical, dental or prepaid funeral insurance, for someone 66 or older who earned $20,000 or more, with federal income of $30,000 or less
- **Things bought without sales tax:** give `purchases` and `food` (food and personal hygiene products), and the script uses the place's rate. Or give the tax itself. Virginia has no table by income, so `"table"` doesn't work. If it was all from catalogs or online and came to $100 or less in the year, use 0.
- **`other_adjustments`:** true for any of these, and this skill stops.
  - A business that ever took bonus depreciation, or business interest that was limited
  - A first-time home buyer savings account, or a 529 or ABLE withdrawal spent on something else
  - Combat pay that's in box 1, a Medal of Honor pension, or a lump-sum annuity death benefit
  - Retirement pay from contributions that another state already taxed
  - Virginia Lottery prizes, or interest or gains from Virginia bonds that the federal return taxes
  - Land taken by eminent domain, land preservation or historic rehabilitation gains, or a qualified Virginia startup
  - A bank that's an S corporation, a partnership or an estate
- **`other_credits`:** true for tax paid to another state or country, or any credit on Schedule CR, such as for making a home accessible, neighborhood assistance, or education scholarship gifts. This skill stops.

## On other entries

- **Each 1099-R:** `virginia_kind` is `military` (retired pay or a Survivor Benefit Plan), `railroad` (Tier 2 and other railroad retirement) or `other`. Virginia takes off up to $40,000 of military benefits for each person, and all railroad retirement. If a federal pension only partly comes from military years, `military_part` is that share of the taxable amount.
- **Each tax-exempt interest entry:** `virginia_exempt` is the part from Virginia and its cities and counties, or a US territory. Virginia taxes the rest.
- **On a joint return,** add `owner` (`taxpayer`, `spouse` or `joint`) to all interest, dividends, sales and digital income. Virginia works out each spouse's income for the Spouse Tax Adjustment, worth up to $259.

## Sometimes needed

The script asks for these when they matter.

- `dependents_income`: each dependent's own income by first name, like `{"Leo": 700}`. It counts for the low-income credit. Include income that isn't on a return. `dependents_took_other_breaks` is true if a dependent filed and took an age or blind exemption, or a National Guard, basic pay or government salary subtraction.
- `charity_miles`: when they itemize. Miles driven for a charity.
- `loss_carryover_owner`, `student_loan_owner` and `us_government_dividends_spouse`: whose it was, on a joint return.
- `extension_payment`: paid with Form 760IP.

## Good to know

- Virginia follows the federal choice between itemizing and the standard deduction. The script says when the other choice might save more overall.
- Virginia doesn't tax Social Security, unemployment or state tax refunds. The federal deductions for tips, overtime, car loans and seniors don't lower Virginia tax.
- Virginia's property tax deduction has no cap. State income tax comes back out.
- The low-income and earned income credits can't be combined with the age deduction, the extra age and blind exemptions, or the military and government pay subtractions. The script picks the cheaper way.
- The 2025 rebate isn't claimed on this return.
- Pay from DC, Kentucky, Maryland, Pennsylvania or West Virginia is usually taxed only by Virginia. If that place withheld tax, they file there to get it back.
- The return is due May 1, 2026. A payment over $1,500 has to be made online.
- If the state mailed them a 7-character ID Theft PIN, they write it on page 2. The IRS one doesn't work.
