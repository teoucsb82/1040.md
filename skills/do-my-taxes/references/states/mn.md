# Minnesota

Read [README.md](README.md) first. The section is `minnesota`:

```json
"minnesota": {
  "new_address": false,
  "campaign_fund": {},
  "wildlife_gift": 0,
  "other_adjustments": false,
  "other_credits": false,
  "other_itemized_deductions": false,
  "us_government_dividends": 0,
  "active_duty_pay": {},
  "guard_pay": {},
  "disability_pay": {},
  "donor_costs": 0,
  "job_expenses": {},
  "school": {
    "children": [
      {"who": "dependent 1", "grade": "5", "school": "public", "classes": 0, "tutoring": 300, "materials": 150, "instrument": 0,
       "transportation": 0, "tuition": 0, "tutor": "Example Music, piano lessons"}
    ],
    "computer": 0
  },
  "college_savings": {"plans": [{"institution": "Example 529 Plan", "amount": 1200}], "withdrawn": 0},
  "long_term_care": {},
  "past_military_service": [],
  "student_loans": {},
  "rent": {"certificates": [{"rent": 14400, "medical_assistance": 0}], "disabled": false, "unusual": false},
  "advance_payments": {},
  "credit_from_last_year": 0
}
```

Amounts by person use `taxpayer` and `spouse`, like `{"spouse": 9000}`, and `{}` means none. `county` can go here or in `address`.

## Ask

- **Rent:** did they rent their home in 2025? The landlord gives each renter a Certificate of Rent Paid (CRP). `rent` is its line 3 and `medical_assistance` its line A. Add one entry for each. The credit can be over $2,000, and people who owe no tax still get it. `disabled` means either of them was disabled at the end of the year. Use `{}` if they didn't rent. `unusual` is true for any of these, and this skill stops:
  - They lived in a nursing home, group home or other care facility
  - They rented two places at the same time, or rented out part of their place
  - They were married and lived apart for part of the year
  - They also owned a home, or a mobile home on a rented lot, during the year
  - A dependent got a certificate too
- **School costs:** for every child in kindergarten to grade 12. List each child, with zeros if nothing was spent, because the limits depend on how many there are. `grade` is `"K"` or `"1"` to `"12"`, and `school` is `public`, `private` or `home`.
  - `classes`: after-school enrichment, academic summer camp, driver's ed. Name it in `class`.
  - `tutoring`: tutors and music lessons, from someone qualified who isn't family. Name them in `tutor`.
  - `materials`: supplies and books for the regular school day
  - `instrument`: bought or rented for school. Say what in `instrument_kind`.
  - `transportation`: paid to others for the school bus or field trips. Name them in `bus_company`.
  - `tuition`: private school, or college classes that count for high school
  - `computer`: home computers and educational software, for the whole family
  - Leave out sports, uniforms, lunches, overnight trips, preschool and internet bills.
- **`advance_payments`:** did they get part of the 2025 child tax credit early? The state's Summary Letter has `received`, `minimum_base` (line B) and `children_last_year` (line C). Use `{}` if not.
- **College savings:** what went into 529 plans of any state in 2025, and everything that was withdrawn.
- **`student_loans`:** payments on loans for their own college, like `{"taxpayer": {"paid": 3000, "interest": 700, "borrowed": 25000}}`. `paid` is principal and interest. `borrowed` is the original amount.
- **`long_term_care`:** `{"taxpayer": {"company": "Example Mutual", "premiums": 900, "in_medical_expenses": 900}}`, for a policy with a lifetime benefit of $100,000 or more. If one policy covers both spouses, give each half.
- **`past_military_service`:** `["taxpayer"]` if they left the military, income is under $37,500, and one of these fits: they get military retirement pay, they served 20 years, or the VA rates them 100% disabled for good. The script picks this credit or the pension subtraction.
- **Military pay in W-2 box 1:** `active_duty_pay` is for federal active duty. `guard_pay` is for the Minnesota National Guard and the Reserves. The same pay counts only once.
- **`disability_pay`:** taxed disability pay of someone under 65 who is permanently and totally disabled.
- **`donor_costs`:** a living organ donor's travel, lodging and lost pay, up to $10,000.
- **`job_expenses`:** what each paid for work as an employee and wasn't paid back for: union dues, tools, uniforms. It only helps when they itemize and it's over 2% of income.
- **`campaign_fund`:** $5 for political campaigns, which costs them nothing, like `{"taxpayer": "99"}`. The codes: `11` Republican, `12` Democratic/Farmer-Labor, `14` Grassroots/Legalize Cannabis, `16` Libertarian, `17` Legal Marijuana Now, `18` Independence-Alliance, `99` all of them.
- **`other_adjustments`:** true for any of these, and this skill stops.
  - A business that ever took bonus depreciation or large section 179 deductions
  - 529 money spent on K-12 tuition, job training certificates or anything that isn't college
  - A first-time home buyer savings account
  - Income earned on a reservation by a tribal member who lives there
  - AmeriCorps awards, forgiven student loans, foreign service pensions, or volunteer driving that was paid by the mile
  - Unemployment or sick pay from the Railroad Retirement Board
  - Money for sexual harassment or abuse, coerced debt, or a consumer case the state won
  - A nursing home or long-term care work grant, or the 2025 SEIU stipend for home care workers
  - A cannabis business, or a farm sold while they couldn't pay their debts
- **`other_credits`:** true for tax paid to another state, a teacher's master's degree, a stillbirth, more than $3,000 of an earlier year's income they had to pay back, a licensed day care that cared for the owner's own child, alternative minimum tax from earlier years, or any credit a state agency gave them a certificate for, such as film, historic buildings, housing gifts or beginning farmers. This skill stops.
- **`other_itemized_deductions`:** true if they itemize and have foreign taxes, investment interest, casualty losses, gambling losses, charity gifts carried from earlier years, or a car, travel or meals for a job. This skill stops.

## On other entries

- **`itemized_deductions`:** fill it in even when the federal return takes the standard deduction. Minnesota lets people choose again, its standard deduction is smaller, and the script picks. Charity gifts over $500 help even without itemizing.
- **Each dependent:** `months_lived_with_you`, from 0 to 12. A baby born in 2025 is 12.
- **`eitc`:** answer it whenever the script asks, even with no federal credit. Minnesota's child tax credit is $1,750 for each child under 18, and people who owe nothing still get it. If the IRS banned them from the earned income credit for 2 or 10 years, they can't claim it: tell them to get help with this return.
- **Each 1099-R:** `minnesota_kind` is `military`, `railroad`, `public` or `other`. Use `public` for PERA, TRA, St. Paul teachers, state police, a federal civil service pension, or another state's government pension. Then `minnesota_member` is:
  - `basic`: they didn't pay Social Security tax on that job (a CSRS pension is basic)
  - `coordinated`: they did (a FERS pension is coordinated), so nothing comes off
  - `converted`: they switched. Add `minnesota_member_months`, like `[48, 384]`: months as a basic member, and months in all.
- **Each tax-exempt interest entry:** `minnesota_exempt` is the part from Minnesota and its cities, counties and schools, or a US territory. `minnesota_fund` is true if it came through a mutual fund. A fund that isn't at least 95% Minnesota is taxed in full.

## Sometimes needed

The script asks for these when they matter.

- `minnesota_railroad` on each SSA-1099 entry: true if it's an RRB-1099, for railroad benefits.
- `own_newborn`: true if a child born in 2025 is their own and they want the care credit for the baby. They can get it without paying anyone.
- `rent.other_income`: when the rent was more than their income, what else paid for it, like `[{"kind": "Untaxed Social Security", "amount": 9000}]`.
- `extension_payment`: paid by April 15 for a late return.

## Good to know

- **The homestead refund is a separate return.** Homeowners, and people who own a mobile home on a rented lot, may get money back with Form M1PR if household income was under $142,490. This skill doesn't fill it in. Tell them about it.
- Things bought without sales tax don't go on this return. If they came to more than $770, they file Form UT1.
- The state wants the employer's 7-digit Minnesota tax ID on Schedule M1W. It's in box 15 of the W-2.
- Minnesota adopted the 2025 federal law changes for this year. The federal deductions for tips, overtime, car loans and seniors still don't lower Minnesota tax, because it starts from adjusted gross income.
- Social Security isn't taxed up to $84,490 of income, or $108,320 for a couple. Above that, part of it may be.
- A child credit payment for 2026 in advance can't be asked for here, because that had to be filed by April 15, 2026.
- Pay from Michigan or North Dakota is taxed only by Minnesota. If that state withheld tax, they file there to get it back.
- This skill stops if they owe Minnesota's alternative minimum tax.
