# Wisconsin

Read [README.md](README.md) first. The section is `wisconsin`:

```json
"wisconsin": {
  "place": {"type": "city", "name": "Madison"},
  "county": "Dane",
  "school_district": "3269",
  "other_income_changes": false,
  "other_credits": false,
  "medical_insurance": 0,
  "long_term_care_insurance": 0,
  "tuition": [],
  "private_school": [],
  "college_savings": [],
  "loss_carryover": {"short": 0, "long": 0},
  "active_duty_pay": {},
  "rent": [{"paid": 14400, "heat_included": false}],
  "property_tax_paid": 0,
  "use_tax": {"purchases": 200},
  "credit_from_last_year": 0
}
```

Amounts by person use `taxpayer` and `spouse`, like `{"spouse": 9000}`, and `{}` means none.

## Ask everyone

- **`place`, `county`, `school_district`:** where they lived on December 31, 2025. The type is `city`, `village` or `town`. The school district is a 4-digit number from the list on page 45 of the [Form 1 instructions](https://www.revenue.wi.gov/TaxForms2025/2025-Form1-Inst.pdf). It's where they lived, even with no children in school.
- **`medical_insurance`:** what they paid themselves in 2025 for health, dental and vision insurance. It comes off Wisconsin income even without itemizing.
  - Count Medicare premiums, also when they're taken out of Social Security (Part B, Part D).
  - Count Marketplace premiums after the advance credit. The script handles the rest of that credit.
  - Leave out payroll deductions taken before tax, premiums paid with HSA money, and what the employer paid (W-2 box 12, code DD).
- **`long_term_care_insurance`:** the same for long-term care policies.
- **`tuition`:** `[{"who": "dependent 1", "paid": 6000}]`. Tuition and required fees paid in 2025 to a college or technical college in Wisconsin, for themselves or a child who is their dependent. A public college in Minnesota counts under the two states' tuition agreement.
  - Take out scholarships, grants and employer money.
  - Take out money from an Edvest or Tomorrow's Scholar account if anyone ever subtracted what was put in.
- **`private_school`:** tuition for a dependent child in kindergarten to grade 12:
  `[{"who": "dependent 1", "grade": "4", "elementary": 5000, "secondary": 0, "school": {"name": "", "address": "", "city": "Madison, WI 53703", "employer_id": ""}}]`. The grade is the one on January 1, 2025. `elementary` is for grades up to 8 and `secondary` for grades 9 to 12. A voucher, meals, uniforms and activities don't count. A 3- or 4-year-old's kindergarten doesn't either.
- **`college_savings`:** Wisconsin's own 529 plans, Edvest and Tomorrow's Scholar. One entry for each beneficiary:
  `[{"first": "Ana", "last": "Sample", "contributed": 1200, "contributed_by_others": 0, "contributed_2014_to_2024": 3000, "carryover_from_2024": 0}]`. The last two are lines 13 and 45 of the 2024 Schedule CS. Money put in by April 15, 2026 can count for 2025 if they keep a record of that. For someone else's account, add `"other_account": {"contributed": 900, "first": "", "last": "", "address": ""}` with the owner's name.
- **`loss_carryover`:** stock losses left from last year's Wisconsin Schedule WD, lines 34 and 39. They can differ from the federal ones.
- **`active_duty_pay`:** pay in W-2 box 1 for active duty in the US armed forces. Pay for weekend drills doesn't count.
- **`rent`:** rent they paid in 2025 for their main home, with a separate entry if heat was included in only part of it. Only their own share, without food or services. Leave out housing that pays no property tax, such as a dorm and most public housing.
- **`property_tax_paid`:** property tax they paid in 2025 on their main home, whatever year the bill was for. Leave out special charges, such as trash or sewer.
- **`use_tax`:** `{"purchases": 200}` with the cost of things bought without sales tax. The script knows the county's rate. An amount of tax or `0` also works. There's no table.
- **`other_income_changes`:** true for any of these, and this skill stops.
  - A withdrawal from an Edvest, Tomorrow's Scholar or ABLE account that wasn't for school or disability costs, that came within 365 days of putting the money in, or that moved to another plan or an IRA
  - Money put in an ABLE account, adoption costs, or costs of giving an organ
  - Disability pay of someone under 65 who retired because of a permanent disability
  - Money lost to a scam, if it was taken from an account and counted as income. A 2026 law allows this for 2025.
  - Income of a tribal member living on their reservation, an AmeriCorps award, or a veterinary loan repayment grant
  - Repaying income from an earlier year, or a net operating loss
  - A forgiven student loan or home loan, or a payment for a wildfire or the East Palestine train derailment, that the federal return leaves out of income
  - Anything that needed Wisconsin Schedule I before, or property with a different cost there. HSA money from before 2011 counts here.
- **`other_credits`:** true for tax paid to another state, a farmland credit, a historic home credit, or a credit carried over from an earlier year. This skill stops.

## Ask some people

The script asks for these when they matter.

- **`married_but_lived_apart`:** for a head of household. True if they're still married. This skill stops, because Wisconsin wants the spouse's details.
- **`homestead`:** see below.
- **`veterans_credit`:** for homeowners. True if the Wisconsin Department of Veterans Affairs certified them for the property tax credit: a veteran with a 100% disability rating, or an unmarried surviving spouse. It pays back all the property tax they paid in 2025 on the home and one acre. The script compares it with the homestead credit, because they can't have both.
- **`veterans_credit_land`:** with `veterans_credit`. `{}` if the home is on an acre or less. If not, from the tax bill: `{"land_value": 100000, "acres": 5, "home_value": 150000, "total_value": 250000}`. If some of the land is farm, forest or undeveloped, use only the residential land for the first two. `total_value` is always all land and buildings.
- **Veterans:** If they might qualify and never applied, tell them before they file.
- **`interest_not_allowed`:** the part of their mortgage or investment interest that's for a second home outside Wisconsin, a home that's a boat, or US government securities.
- **`medical_insurance_itemized`, `long_term_care_itemized`:** how much of `medical_expenses` in `itemized_deductions` is those premiums.
- **`care_provider_kinds`:** a letter for each child care provider, in order. `A` is a day care, `B` one run or sponsored by an employer, `C` a relative or friend, `D` a household employee.
- **`blind_transport`:** what a blind worker paid to get to work by bus, paratransit, taxi or ride service. Half comes back.
- **`donations`:** optional gifts on the return. The names are `endangered_resources`, `cancer_research`, `veterans_trust_fund`, `multiple_sclerosis`, `military_family_relief`, `second_harvest`, `red_cross` and `special_olympics`.

## The homestead credit

Up to $1,168 for renters and homeowners with household income under $24,680. The script asks when their income looks low enough. Use `false` if they don't want it, or don't pay rent or property tax.

```json
"homestead": {
  "disqualified": false,
  "special_case": false,
  "disabled": [],
  "property_tax_bill": 0,
  "rent_certificates": [{"rent": 7200, "heat_included": true}],
  "ssi_and_similar": 0,
  "other_pensions": 0,
  "scholarships_and_military": 0,
  "support_received": 0,
  "cash_assistance": 0,
  "workers_comp_and_sick_pay": 0,
  "other_nontaxable": 0
}
```

- **`disqualified`:** true if one of these fits. They can't get it.
  - They lived all year in housing that pays no property tax. (Public housing that pays something in its place is fine.)
  - They're in a nursing home on Medicaid (Title XIX).
  - Someone else in the household, meaning a spouse, claims it.
  - They got Wisconsin Works (W2) every month, or $400 or more of county relief every month.
  - They aren't a legal resident of Wisconsin. The instructions say who is.
- **`special_case`:** true if one of these fits, and this skill stops.
  - They married, divorced or lost a spouse in 2025, or spouses had separate homes
  - They moved to or from a home they own, sold a home, or own it with someone other than a spouse
  - The home is on more than one acre, is part of a farm, or is partly rented out or used for business
  - They got Wisconsin Works or county relief for part of the year, or live in a nursing home
- **`claimed_as_dependent`:** only if someone else can claim a person under 62. List who really is claimed on someone else's 2025 federal return: `["taxpayer"]`, or `[]`.
- **`veterans_credit_on_2025_bill`:** only with `veterans_credit`. True if they'll claim the veterans credit for any of the property tax bill they got in December 2025, on this return or next year's. Then they can't get the homestead credit. The veterans credit often pays more over the two years, so compare before saying false.
- **`disabled`:** who can't work because of a disability that lasts a year or longer. Someone under 62 needs this or income from work.
- **`property_tax_bill`:** the net tax on the bill that came in December 2025. That isn't the tax they paid in 2025.
- **`rent_certificates`:** the rent on line 8a of each [rent certificate](https://www.revenue.wi.gov/TaxForms2025/2025-RentCertificatef.pdf). The landlord fills it in and signs it. They mail it with the return.
- The amounts are money that isn't taxed but counts as household income. Leave out food stamps, gifts, loans, foster care payments and the children's own Social Security.

## On other entries

- **Each 1099-R that isn't from an IRA:** `wisconsin_kind`.
  - `military`: US military, Coast Guard, NOAA or Public Health Service retirement, and survivor benefits
  - `old_state_or_local`: only the Milwaukee systems and the Wisconsin State Teachers Retirement System, for people who were members before 1964
  - `old_federal`: US civil service retirement, for people who were members before 1964
  - `railroad`: from the Railroad Retirement Board
  - `other`: any other pension, 401(k), 403(b) or similar plan
  - `not_qualified`: an annuity they bought themselves, outside a retirement plan
- **Each `tax_exempt_interest` entry:** `wisconsin_exempt`, the part from bonds that Wisconsin doesn't tax. It taxes interest from most city and state bonds, its own too. The list is in the [Schedule AD instructions](https://www.revenue.wi.gov/TaxForms2025/2025-ScheduleAD-Inst.pdf), line 1.

## Worth telling them

- **At 67 or older,** up to $24,000 of retirement income each can come off. Whoever uses that can't claim any credit, not even the property tax or homestead credit. The script works it out both ways and keeps the better one. The notes say which.
- Wisconsin doesn't tax Social Security, and it leaves out 30% of long-term gains.
- **Illinois, Indiana, Kentucky and Michigan:** pay from a job there is only taxed by Wisconsin. If the employer took out that state's tax, they file there to get it back. Minnesota has no such agreement, so its pay stops this skill.
- Wisconsin follows federal law as it stood at the end of 2022. The 2025 federal deductions for tips, overtime and age 65 don't change this return, because they come after line 11 of Form 1040.

## Not covered

Part-year residents and nonresidents, credits on Schedules CR and OS, farmland credits, and Schedules I, T, U and M. Those stop, apart from underpayment interest (Schedule U): the state bills it.
