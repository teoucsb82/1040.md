# Colorado

Read [README.md](README.md) first. The section is `colorado`:

```json
"colorado": {
  "postmarked_by_extension_date": true,
  "prison_180_days": [],
  "other_additions": false,
  "other_subtractions": false,
  "other_credits": false,
  "us_government_dividends": 0,
  "college_savings": [{"owner": "taxpayer", "beneficiary": "Ana Sample", "amount": 1200}],
  "able_savings": [],
  "care_workers": {"spouse": "123456"},
  "educator_credentials": {"spouse": 3},
  "long_term_care_policies": [{"premium": 900, "covers_both": false}],
  "promise_tuition_credit": 0,
  "credit_from_last_year": 0
}
```

Amounts by person use `taxpayer` and `spouse`, and `{}` means none. There's no `use_tax`: see "Good to know".

## Get the blank forms

Colorado's site turns away download programs, so `setup_state.py CO` may not work. If it doesn't:

1. Run `python3 scripts/setup_state.py CO`. It prints each link, and the exact path to save the file at.
2. Open each link in a normal browser and save the PDF at that path. Keep the file's name. The list is also at tax.colorado.gov/2025-individual-income-tax-forms.
3. Don't open and save the PDF again in another program, because that changes the file.
4. Run step 1 again. It says when the files are ready.

## Ask

- **Will it be mailed by October 15, 2026?** `postmarked_by_extension_date`. Colorado pays its TABOR sales tax refund ($19 to $59 a person) only on returns sent by then. Everything else can still be claimed later.
- **`prison_180_days`:** anyone in prison for a felony for 180 days or more from July 1, 2024 to June 30, 2025 (section 39-22-2003). The booklet only says "during the year". They don't get the sales tax refund.
- **`college_savings`:** money put into a CollegeInvest account in 2025. Other states' plans, K-12 tuition and employer money don't count. `owner` is `taxpayer`, `spouse` or someone's full name. Up to $25,400 a beneficiary, or $38,100 on a joint return. With more than one account they have to file electronically.
- **`able_savings`:** the same for a Colorado ABLE account. One beneficiary has one limit for both.
- **`care_workers`:** worth $1,200 each. They worked 720 hours or more in 2025 as a child care worker registered in Colorado's PDIS system, or as a direct care worker in long-term care who isn't a certified nurse aide. Use `"direct_care"`, or for child care the six digits of the CCW number the state gave them at CDEC.Colorado.gov/care-worker-tax-credit.
- **`educator_credentials`:** worth $872 to $1,743 each. The highest Early Childhood Professional level (1 to 6) they held in 2025, if they worked six months or more for a licensed, rated program.
- **`long_term_care_policies`:** what they paid for each long-term care insurance policy, for themselves or a spouse.
- **`promise_tuition_credit`:** the amount on the certificate from a Colorado public college. Only the student can claim it.
- **`credit_from_last_year`:** line 38 of the 2024 Form DR 0104.
- **`other_additions`:** true for any of these, and this skill stops.
  - A CollegeInvest or Colorado ABLE withdrawal spent on something that doesn't qualify, including K-12 tuition or student loans
  - A conservation easement, costs at a club that discriminates, or pay to unauthorized workers
  - A home savings account their employer paid into and they lost
- **`other_subtractions`:** true for any of these, and this skill stops.
  - PERA contributions from July 1984 to 1986, or Denver Public Schools retirement contributions from 1986, when they now get that pension
  - Permanent disability pay in W-2 box 1, from age 55
  - A gain on Colorado farm land, or a licensed marijuana or natural medicine business
  - Reservation income of a tribal member who lives there
  - Active duty pay after moving their legal home back to Colorado
  - An employer's payment into a home savings account, or a 2021 subtraction carried forward
  - An Olympic medal prize, pay for a wrongful conviction, or an employer's match into an adult learner's college account
- **`other_credits`:** true for tax paid to another state, an electric vehicle, wildfire mitigation (up to $1,000), a home battery, child care or homeless contributions, historic buildings, enterprise zones, or anything else on Schedule DR 0104CR that isn't asked about here. This skill stops.

## On other entries

- **Each SSA-1099:** `colorado_kind` is `own`, `survivor` (paid because someone died) or `railroad` (an RRB-1099).
- **Each 1099-R that isn't from an IRA:** `colorado_kind` is one of these.
  - `periodic`: regular payments over more than a year from a pension, an annuity or a workplace plan, or permanent disability. Also money from the plan of their own business, if the IRS charges nothing extra for it.
  - `military`: military retirement
  - `railroad`: an RRB-1099-R
  - `lump_sum`: anything else, such as cashing out part of an old 401(k). It doesn't count.
- **Each tax-exempt interest entry:** `colorado_exempt` is the part from Colorado, its cities and counties (bonds issued since May 1980), or a US territory. Colorado taxes the rest.
- **Each child care provider:** `tax_exempt` is true or false, and `address` is written like `"5 Sample Road, Denver, CO 80203"`. With a nonprofit provider, or more than two, they have to file electronically.
- **Fill in `care`** even when it's worth nothing on the federal return. With income of $25,000 or less, Colorado still pays up to $500, or $1,000 for two children.

## Sometimes needed

The script asks for these when they matter.

- `under_25`: workers under 25 with no children get no federal earned income credit, but Colorado has one. For each person: `not_student`, `student`, `homeless`, `foster_youth` or `none`. A student was enrolled at least half time in 5 months of the year. With `foster_youth` they agree that Colorado may check with foster care agencies.
- `disability_benefits`: worth $400 to $1,200. If anyone was totally disabled all of 2025 and got full benefits all year because of it, list where from: `social_security` (or SSI), `human_services` or `other_plan`. Use `[]` if not.
- `applied_for_ptc_rebate`: did they apply for the 2025 property tax, rent and heat rebate?
- `business_property_tax`: `{"tax": 200, "actual_value": 9000}` from the assessor's statement, or `{}`.
- `famli_benefits`: the part of the `unemployment` entries that was Colorado paid family leave.
- `local_income_tax`: when they itemize. The part of `other_state_income_tax` that went to a city or county.
- `extension_payment`: paid with Form DR 0158.

## Good to know

- **The property tax, rent and heat rebate is separate.** Form DR 0104PTC, at Colorado.gov/PTC, pays up to $1,178 to people 65 or older, or surviving spouses 58 or older, with income under $19,094, or $25,788 for a couple. This skill doesn't prepare it. For 2025 they can apply until December 31, 2027.
- Colorado starts from federal taxable income. The federal deductions for tips, overtime, car loans and seniors lower the 2025 tax too. Overtime changes in 2026.
- The rate is 4.4%. The 4.25% rate was only for 2024.
- With income over $300,000, part of the standard or itemized deduction is added back.
- The child tax credit and family affordability credit pay up to $4,473 a child under 6, and $2,455 from 6 to 16, even with no tax.
- **Use tax isn't on this return.** Someone who bought things without sales tax files Form DR 0252 by itself.
- Donations (Form DR 0104CH) and sharing data to check for free health coverage (Form DR 0104EE) are optional, and this skill leaves both out.
- Joint returns with one spouse who lived elsewhere for part of the year are part-year returns, which this skill doesn't do.
- The return is due April 15, 2026. Filing by October 15 needs no form, but the tax was still due in April.
