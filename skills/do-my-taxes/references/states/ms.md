# Mississippi

Read [README.md](README.md) first. The section is `mississippi`:

```json
"mississippi": {
  "county": "Hinds",
  "all_deductions_listed": true,
  "national_guard_pay": {},
  "mpact": {},
  "macs": {},
  "able_savings": {},
  "first_time_home_savings": {},
  "long_term_care_premiums": [],
  "adoptions": [],
  "adoption_credit_left_over": {},
  "use_tax": 0,
  "credit_from_last_year": 0,
  "taxed_by_another_state": false,
  "other_adjustments": false,
  "other_credits": false
}
```

## Ask

- **`county`:** the county they live in. Use `"Living out of state"` for a Mississippi resident who lives somewhere else.
- **`all_deductions_listed`:** is everything they could itemize in `itemized_deductions`? Mississippi's standard deduction is only $2,300, or $4,600 for a couple. So many people itemize there and not on the federal return.
- **`national_guard_pay`**, by person: pay for drill, annual training and state active duty, if it's in box 1 of a W-2. National Guard and Reserves both count. The first $15,000 each isn't taxed. A full-time Guard job doesn't count.
- **`mpact`** and **`macs`**, by person: what they paid on a Mississippi prepaid tuition contract, and what they put into Mississippi college savings. Other states' 529 plans don't count.
- **`able_savings`**, by person: what they put into a Mississippi ABLE account, for someone with a disability.
- **`first_time_home_savings`**, by person: what they put into a first-time home buyer savings account. If a couple owns it together, put half under each.
- **`long_term_care_premiums`:** one entry for each policy: `[{"insurer": "Example Life", "paid": 900, "document": "ltc-statement.pdf"}]`.
- **`adoptions`:** children they adopted under Mississippi law, if it became final in 2025 and they claim the child: `[{"who": "dependent 1", "costs": 4000, "lived_in_mississippi": true, "document": "adoption-receipts.pdf"}]`. `lived_in_mississippi` is about the child, before the adoption. Adopting a spouse's child doesn't have costs that count.
- **`adoption_credit_left_over`:** adoption credit they couldn't use before, by the year it came from: `{"2024": 900}`. It's on last year's Form 80-401. It lasts five years.
- **`use_tax`:** 7% of what they paid for things bought without any sales tax. Mississippi has no table for it. Enter 0 if none.
- **`credit_from_last_year`:** line 32 of last year's Form 80-105.

The script asks for these when they matter:

- **`head_of_family`**, for anyone unmarried with a dependent: did they keep up a home where a dependent lived with them all year? It's false when the only dependent is a parent in their own home. The booklet says "the entire year" and doesn't mention babies. If the only dependent was born or moved in during 2025, answer false, or ask the Department at 601-923-7700.
- **`still_married`**, for a federal head of household: were they legally married on December 31? If so, `lived_apart_all_year` too. The IRS only wants the last six months apart. Mississippi wants the whole year.
- **On a joint return, `owner`** (`taxpayer`, `spouse` or `joint`) on each interest, dividends, sales, digital income and tax-exempt interest entry. Use who really owns it. `joint` is half each.
  - `loss_carryover_owner`: whose stock losses were left over.
  - `us_government_dividends_spouse`: when they own different funds.
- **`mississippi_plan_rules_met`** on each pension or 401(k) with code 2 or 7: had they reached the plan's own retirement age or years of service? It's true for railroad retirement, a survivor's pension and a military pension. It's false for money taken from a plan before that, and for severance pay.
- **`mississippi_box16_correct`** on a W-2 when box 16 is less than box 1. Mississippi taxes box 16. Ask why it's less.
- **`mississippi_exempt`** on each `tax_exempt_interest` entry: the part from Mississippi and its cities, counties and schools, or from Puerto Rico, Guam or the US Virgin Islands.
- **`us_government_dividends`**, with any dividends: the part from US government bonds.
- **`sold_mississippi_company`**, after a gain on something held over a year: was it a company organized in Mississippi?

These can be left out:

- `donations`, out of the refund: `military_family_relief`, `burn_care`, `wildlife_heritage`, `educational_trust`, `wildlife_parks_foundation` or `volunteer_service`, like `{"burn_care": 5}`.
- `first_time_home_interest`, by person: interest that account earned, if it's in `interest`.
- `extension_payment`: what they paid with an extension.

## It stops for

- `taxed_by_another_state`: another state taxed some of their income. Mississippi gives a credit, but this skill doesn't do it yet.
- `other_adjustments`:
  - someone who died in 2025
  - a net operating loss, or a stock loss carryover or depreciation that's different in Mississippi
  - a catastrophe savings account, or money from an agricultural disaster program
  - costs of giving an organ
  - money taken from an MPACT, MACS, ABLE, first-time home or medical savings account that wasn't spent on what it's for
  - an annuity or pension with a different cost in Mississippi
- `other_credits`: gifts to charities the state approved for a credit (34, 35, 36, 37, 39, 42, 43 and 45 on Form 80-401), reforestation, historic buildings, wildlife land, and business credits.
- A gain on a Mississippi company held over a year. Some of it may not be taxed.
- An IRA withdrawal with code 2, and health savings money that wasn't spent on medical care.
- A married person who files as head of household but can't be head of family in Mississippi.
- Couples who want separate returns.

## Good to know

- The first $10,000 of taxable income isn't taxed. The rest is taxed at 4.4%.
- **A couple who both have income** use two columns on one return, and each gets that $10,000. They can split the deductions and exemptions any way they like. The script finds the split with the lowest tax.
- Mississippi doesn't tax Social Security, retirement income, US government interest or state tax refunds. It does tax retirement money taken out early, unemployment, and all tips and overtime.
- It has no deduction for student loan interest or teacher costs.
- Someone who can be claimed as a dependent still gets the full exemption, on a single or a joint return.
- **Child care:** a quarter of the federal credit, when federal income is $50,000 or less.
- **Casino winnings in Mississippi** never go on the return. The casino's 3% is final, and it can't be refunded.
- **They have to file** if any Mississippi tax was taken out of their pay, even with a low income.
- **Late returns:** 5% a month, at least $100, and 1% a month in interest and penalty on unpaid tax. Three storms moved the date for some people:
  - everyone who lives in Mississippi: June 8, 2026
  - Franklin, Lamar, Lawrence, Lincoln and Wilkinson counties: November 2, 2026, for returns due from May 6
  - Covington, George, Greene, Hancock, Harrison, Pearl River, Stone and Wayne counties: February 1, 2027, for returns due from June 18
- **Paper returns:** print on one side. The state doesn't take photocopies. A copy of the federal return goes behind the state return.
- **Filing online** may be faster. The Department's site, dor.ms.gov, lists the ways.

## Sources

The links are in `data/2025/mississippi.json`. Page numbers are PDF pages of the 2025 booklet, Form 80-100.

- Filing status, exemptions, standard deduction: pages 5 to 7
- Tax computation: pages 7 and 27, and 2025 House Bill 1
- Income and adjustments: pages 10 to 13
- Itemized deductions, interest, Schedule N: pages 15 and 16
- Credits: pages 17 to 19, 2023 House Bill 1671 and 2023 Senate Bill 2696
- Retirement income and exempt interest: Administrative Code, Title 35, Part III, Subpart 2, Chapters 4 and 7
- Late returns: page 10, and Notices 80-26-001, 80-26-002 and 80-26-003
