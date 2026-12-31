# Arizona

Read [README.md](README.md) first. The section is `arizona`:

```json
"arizona": {
  "last_names_before": "",
  "qualifying_parents": [],
  "military_pay": {},
  "tribal_wages": {},
  "college_savings": [{"beneficiary": "Ana", "amount": 1200}],
  "able_savings": [],
  "long_term_care_premiums": 0,
  "fireplace_conversion": 0,
  "credit_gifts": {
    "charities": [{"date": "2025-11-20", "code": "12345", "name": "Example Food Bank", "amount": 300}],
    "foster_care": [],
    "public_schools": [{"date": "2026-02-10", "code": "01-23-45-678", "name": "Sample Elementary", "district": "Example Unified", "amount": 100}],
    "private_schools": [{"date": "2025-12-01", "name": "Example Tuition Fund", "street": "1 Example Road", "city_state": "Mesa, AZ", "amount": 500}]
  },
  "credit_carryovers": {"321": {"2023": {"original": 400, "used": 100}}},
  "gifts_on_2024_return": 0,
  "credited_gifts_deducted": {"charity": 300, "state_tax": 0},
  "other_exemptions": false,
  "other_adjustments": false,
  "other_credits": false,
  "credit_from_last_year": 0
}
```

Amounts by person use `taxpayer` and `spouse`, like `{"spouse": 9000}`, and `{}` means none.

## Ask

- **`last_names_before`:** any other last name they filed under in the last four years, or `""`.
- **`qualifying_parents`:** first names of dependents who are a parent, grandparent or great-grandparent of either spouse. Each one takes $10,000 off income. All of these have to be true:
  - 65 or older by the end of 2025
  - lived with them all year
  - got more than half of their support from them
  - needed help with at least two daily activities, such as dressing, eating, medicine, shopping, cooking or money
- **`military_pay`:** pay in W-2 box 1 for active service in the armed forces, the reserves or the National Guard, including drills. Civilian pay as a military technician doesn't count, and neither does pay from the Public Health Service or NOAA.
- **`tribal_wages`:** wages an enrolled member of a federally recognized tribe earned while living and working on that tribe's reservation.
- **`college_savings` and `able_savings`:** what they put into any state's 529 plans or ABLE accounts, for each person it's for. Up to $2,000 each comes off ($4,000 on a joint return). Leave out money moved from another plan.
- **`long_term_care_premiums`:** the cost of long-term care insurance, even if it's in `medical_expenses` too. It only counts with the standard deduction. The script works that out.
- **`fireplace_conversion`:** the cost of turning a fireplace at their Arizona property into a qualified wood stove, wood fireplace or gas fireplace, without tax and finance charges. Up to $500 comes off.
- **`credit_gifts`:** Arizona gives these back dollar for dollar, up to a limit, so ask about each one. Gifts from January 1 to April 15, 2026 can count for 2025. They need a receipt.

  | List | For | Most (joint) | Code |
  |---|---|---|---|
  | `charities` | cash to a qualifying charitable organization | $495 ($987) | 5 digits |
  | `foster_care` | cash to a qualifying foster care organization | $618 ($1,234) | 5 digits |
  | `public_schools` | gifts to, or activity fees at, an Arizona public or charter school | $200 ($400) | CTDS, with dashes: 01-23-45-678 |
  | `private_schools` | cash to a certified school tuition organization | $1,535 ($3,062) | none |

  The codes are on the receipt or at azdor.gov/tax-credits. A gift doesn't count if it was meant for their own dependent or a named student.
- **`credit_carryovers`:** credit from 2020 to 2024 that they couldn't use. By form number: 321 charities, 322 public schools, 323 and 348 private schools, 352 foster care. It's in Part 2 (Part 3 on Form 348) of last year's form.
- **`gifts_on_2024_return`:** gifts made from January 1 to April 15, 2025 that already earned a credit on the 2024 return. Don't list those in `credit_gifts`.
- **`credited_gifts_deducted`:** a gift can't earn a credit and a deduction. How much of the gifts that earned a credit is also in `itemized_deductions`? `charity` is the part in `charity_cash`, and `state_tax` is the part in `other_state_income_tax`. Count only 2025 gifts, and only up to the credit.
- **`other_exemptions`:** true for any of these, and this skill stops.
  - They paid over $800 for home health care or medical costs of someone 65 or older, or more than a quarter of the cost of a care home
  - A stillborn child in 2025
  - A parent or grandparent who meets the rules above but isn't a dependent
  - A student they didn't claim so that the student could take a federal education credit
- **`other_adjustments`:** true for any of these, and this skill stops.
  - Adoption costs, if the adoption became final in 2025. The booklet says up to $40,000, but the law says $3,000. Ask the state which one applies.
  - Interest from Arizona bonds that the federal return taxes, or a taxable 529 withdrawal
  - A 529 withdrawal spent on something else
  - The Arizona Families Tax Rebate, if it arrived in 2025 and the federal return taxes it
  - A gain or loss from trading gold or silver coins that are legal tender, or gas fees on crypto that aren't in its cost
  - Stock in a business that Arizona certified for its small business investment program
  - Losses left over from before they moved to Arizona
  - Property bought before 2017 that they still depreciate, or sold in 2025
  - A federal mortgage interest credit (Form 8396), or money borrowed to buy US bonds
  - Repaying income taxed in an earlier year
  - Railroad unemployment or sickness pay
  - Income from another state's installment sale that the other state already taxed
  - A partnership, S corporation, estate or trust, a farm that gave away crops, or a marijuana business
- **`other_credits`:** true for tax paid to another state, a solar energy device on their home, a gift to the Military Family Relief Fund, or any other credit on Form 301. This skill stops.

## On other entries

- **Each 1099-R:** `arizona_kind` is one of these.
  - `government`: a pension from the US government, Arizona, or an Arizona city, county, town or college. A Thrift Savings Plan counts, because federal law set it up. Up to $2,500 comes off for each person.
  - `uniformed`: military retirement or survivor pay. Arizona doesn't tax it.
  - `railroad`: Arizona doesn't tax it.
  - `other`: everything else, including another state's pension.
- **Each long-term sale:** `arizona_after_2011` is true if it was bought after December 31, 2011. A quarter of that gain isn't taxed. It isn't needed when the entry has the date bought. For a gift or inheritance, use the day the giver or the person who died got it. If nobody knows, it's false. If one entry has both kinds, split it.
- **Each fund with capital gain distributions:** `arizona_after_2011` is the part the fund says came from things it bought after 2011, or 0 if it doesn't say.
- **Each tax-exempt interest entry:** `arizona_exempt` is the part from Arizona and its cities, counties and districts, or a US territory. Arizona taxes the rest.
- **Each crypto reward:** `arizona_airdrop` is true for an airdrop. Arizona doesn't tax those.
- **Each dependent:** `months_lived_with_you`, from 0 to 12.

## Sometimes needed

The script asks for these when they matter.

- `excise_credit`: with low income, Arizona pays $25 a person, up to $100 for the home, even with no tax: `{"in_prison_60_days": [], "claimed_by_others_at_home": 0}`.
  - `in_prison_60_days`: `taxpayer` or `spouse`, if sentenced to at least 60 days of 2025 in jail or prison
  - `claimed_by_others_at_home`: how much of this credit other people in the home claim
- `dependents_outside_arizona`: with low income and dependents, the first names of dependents who aren't Arizona residents, or `[]`. The credits for low income leave them out.
- `property_tax_credit`: true if all of these are true, and this skill stops. It's up to $502, on Form 140PTC.
  - Someone on the return was 65 or older, or got Supplemental Security Income (SSI)
  - They paid property tax on their Arizona home, or rent for the whole year on a home that's taxed
  - Everyone in the home together had under $3,751 of income if they lived alone, or under $5,501 with others. Leave out Social Security, railroad retirement, Arizona unemployment, workers' compensation, veterans' disability pensions, welfare and gifts.
- `claimed_by_someone`: if someone else can claim one of them as a dependent, who really is claimed: `["spouse"]`, or `[]` for nobody.
- `tips_and_overtime_already_out`: with `tribal_wages` or `military_pay`, and a federal deduction for tips or overtime. How much of that deduction came from the same pay? It can't come off twice.
- `long_loss_after_2011`: how much of last year's leftover long-term loss came from things bought after 2011.
- `extension_payment`, and `extension_filed: true` if they got more time to file.

## Good to know

- The tax is 2.5% of taxable income.
- Arizona changed its law in June 2026 to follow the new federal rules for 2025 (Laws 2026, chapter 140). The bigger standard deduction counts, and so do the deductions for tips, overtime, car loan interest and people 65 or older. The state's own worksheet for them says to keep it and not mail it.
- That law's bigger credit for children, $125, starts with 2026. For 2025 it's $100 for each dependent under 17 and $25 for the others.
- Arizona lets people itemize even if the federal return doesn't, and the other way around. All medical costs count, not only the part over 7.5% of income. Give the itemized deductions even when the federal standard deduction wins.
- With the standard deduction, 34% of gifts to charity comes off too.
- Gift credits can't be more than the tax. What's left lasts five years, and the script says how much there is.
- Arizona doesn't tax Social Security. It does tax unemployment.
- Don't staple anything. The return is due April 15, 2026. More time to file isn't more time to pay.
