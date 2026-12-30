# Oregon

Read [README.md](README.md) first. The section is `oregon`:

```json
"oregon": {
  "kicker": [{"tax_before_credits": 4200, "other_state_credit": 0}],
  "severe_disability": [],
  "disabled_children": [],
  "military_pay": {},
  "local_income_tax": 0,
  "political_contributions": 0,
  "cultural_trust": 0,
  "college_savings": 1200,
  "able_savings": 0,
  "noncitizen_without_green_card": false,
  "wages_without_transit_tax": {},
  "other_adjustments": false,
  "other_credits": false,
  "credit_from_last_year": 0
}
```

Amounts by person use `taxpayer` and `spouse`, like `{"spouse": 9000}`, and `{}` means none.

## Ask

- **`kicker`:** Oregon pays back 9.863% of the 2024 Oregon tax on this return. List each 2024 Oregon return that anyone here filed, or `[]`. Ask for a copy.
  - `tax_before_credits`: line 24 of Form OR-40, line 50 of OR-40-N or line 49 of OR-40-P
  - `other_state_credit`: any credit on it for tax paid to another state (code 802 or 815)
  - If it was a joint return with someone who isn't on this one, add `"share": {"own": 40000, "joint": 90000}`: this person's 2024 federal adjusted gross income and the couple's.
  - Anyone who should have filed for 2024 has to do that first.
- **`severe_disability`:** `taxpayer` or `spouse`, if a doctor would confirm a lasting disability, such as blindness, or one that keeps them from earning a living. Hearing loss alone doesn't count. They keep the doctor's letter.
- **`disabled_children`:** first names of dependent children, 21 or younger, who qualify for special education or early intervention. They keep the eligibility statement and the cover sheet of the child's plan (IEP or IFSP).
- **`military_pay`:** pay in W-2 box 1 from the armed forces, like `{"taxpayer": {"away": 8000, "other": 2500}}`. `away` is pay Oregon doesn't tax at all: earned while stationed outside Oregon, by Guard members and reservists assigned away from home for 21 days or longer, or by the Oregon National Guard in active service of the state. `other` is the rest, and up to $6,000 of it comes off for each person.
- **`local_income_tax`:** income tax paid in 2025 to a city, a county, Metro or another state. It counts when Oregon itemizes. Include Metro and Multnomah County tax taken out of pay (METRO or MULT on the W-2).
- **`political_contributions`:** cash to parties, candidates in Oregon, or Oregon political action committees. The credit is up to $50 ($100 on a joint return).
- **`cultural_trust`:** gifts to the Oregon Cultural Trust, if they gave at least as much to an Oregon cultural nonprofit. The credit is up to $500 ($1,000 on a joint return).
- **`college_savings`:** what they put into Oregon's own 529 plans (Embark, once called the Oregon College Savings Plan, or MFS 529). **`able_savings`:** the same for Oregon ABLE accounts. Each has its own credit, up to $180 ($360 on a joint return).
- **`noncitizen_without_green_card`:** true if either spouse isn't a US citizen or permanent resident. Oregon's booklet and its law disagree about their standard deduction, so this skill stops. They should ask the state.
- **`wages_without_transit_tax`:** pay from an employer outside Oregon that didn't take out the 0.1% statewide transit tax. If it was taken out, W-2 box 14 shows it. The script says what they owe on Form OR-STI.
- **`other_adjustments`:** true for any of these, and this skill stops.
  - Oregon Lottery prizes, a wildfire settlement, or income of a tribal member living and working on tribal land
  - Interest from Oregon bonds that the federal return taxes, or US interest inside an IRA
  - A 529 or ABLE withdrawal spent on something else, or 529 money spent on K-12 school
  - A first-time home buyer savings account or an individual development account
  - A federal refund or federal tax from changing an older return, or a prior-year federal tax bill paid in 2025
  - Income tax paid to a foreign country
  - A capital loss carryover, depreciation or a sold asset that differs between Oregon and federal
  - A refund this year of a deduction that only Oregon gave, or a state refund that's partly Oregon's and partly another state's
  - Care costs for an adult or disabled child that they also itemize as medical costs
  - Gambling losses that were itemized, a gift to a charity that the Oregon Department of Justice has disqualified, or a federal credit used in place of a deduction, such as the mortgage interest credit
  - A scholarship used for housing, an AmeriCorps award, or a trade (construction, logging) with travel over 50 miles to work
  - Retirement pay from contributions that another state already taxed
  - A partnership, S corporation, estate or trust, or a marijuana or psilocybin business
- **`other_credits`:** true for tax paid to another state, a credit carried over from an earlier year, or any other credit in Publication OR-CODES, such as for rural health care workers. This skill stops.

## On other entries

- **Each 1099-R:** `oregon_kind` is `federal` (a US government or military pension, or a Thrift Savings Plan paid to a retiree), `railroad` or `other`. Oregon doesn't tax railroad retirement. For `federal`, add `months_before_october_1991` and `months`, the total months of service. Oregon doesn't tax the part earned before October 1991.
- **Each tax-exempt interest entry:** `oregon_exempt` is the part from Oregon and its cities, counties and districts, or a US territory. Oregon taxes the rest.
- **Each care provider:** `kind` (`person` or `organization`), `phone`, and `oregon_relationship`, how they're related to the child, like `grandmother` or `none`. Write the address with commas, like `88 Example Road, Salem, OR 97301`.
- **Each dependent:** use a plain word for `relationship`, such as daughter, foster son, mother, niece or none. Oregon has a code for each.

## Sometimes needed

The script asks for these when they matter.

- `refund_from_oregon`: whether a state refund taxed on the federal return was Oregon's.
- `older_medical`: for each person who was 66 or older by the end of 2025, what they paid for their own medical and dental care and insurance, like `{"taxpayer": 1600}`. Leave out what was already deducted as self-employed health insurance.
- `household_income`: for the retirement income credit, for people 62 or older. It's all money the household got, taxed or not: pay, pensions, tax-exempt interest, disability and veterans' benefits, unemployment, child support, inheritances, insurance, winnings, and gifts and scholarships over $500. Leave out Social Security, Tier 1 railroad benefits, state and federal refunds, food benefits and money rolled over. Count at most $1,000 of loss from any source. Publication OR-17 has the whole list, on pages 127 and 128.
- `care`: `{"student": false, "released_children": 0, "paid_by_others": {}}`.
  - `student`: true if either of them was a full-time student or disabled while the other worked. This skill stops.
  - `released_children`: children who lived with them but whose exemption went to the other parent
  - `paid_by_others`: what a program or another person paid for each child's care, by first name
- `transit_district`: for a business, `{"taxpayer": "TriMet"}` (Portland area) or `"Lane"` (Eugene and Springfield). That tax has its own form, and the script says about how much it is.
- `metro_or_multnomah`: with high income, whether they live or work in the Portland area. Those taxes have returns of their own.
- `extension_payment`, and `extension_filed: true` if they got more time to file.
- `new_ssn`: `["taxpayer"]` if this is the first Oregon return with a Social Security number, after using another number.

## Good to know

- Oregon takes off up to $8,500 of federal income tax, less at higher incomes.
- Oregon lets people itemize even if the federal return doesn't, and the other way around. The script picks what costs less. Give the itemized deductions even when the federal standard deduction wins.
- Oregon follows the federal deductions for tips, overtime and car loans, but not the one for people 65 or older.
- Oregon doesn't tax Social Security, but it does tax unemployment.
- The packet has a copy of the federal return, because Oregon asks for one.
- Oregon wants the pages printed at actual size, on one side, with no staples.
- The return is due April 15, 2026. More time to file isn't more time to pay.
