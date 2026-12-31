# Maine

Read [README.md](README.md) first. The section is `maine`:

```json
"maine": {
  "other_adjustments": false,
  "other_credits": false,
  "mainepers_contributions": 0,
  "military_pay_outside_maine": 0,
  "college_savings": [{"beneficiary": "Ana Sample", "amount": 1200}],
  "student_loans": {
    "taxpayer": {"degree": "bachelor", "graduated": "2010-05-15", "school_state": "ME", "paid": 1100, "carried_in": 0, "credit_before": 4000, "first_claim": false}
  },
  "adult_care": [],
  "home": {"property_tax": 3400, "rent": 0, "veteran_100_percent": false},
  "ssi": 0,
  "use_tax": "table",
  "big_purchases": 0,
  "credit_from_last_year": 0
}
```

## Get the forms

maine.gov blocks automatic downloads, so `setup_state.py ME` may fail. Then:

1. Open https://www.maine.gov/revenue/tax-return-forms/individual-income-tax-2025 in a browser.
2. Save the fillable copies of Form 1040ME, Schedules 1A, 1S, 2 and A, and Schedule PTFC/STFC. Save the general instructions too.
3. Open https://www.maine.gov/revenue/taxes/tax-relief-credits-programs/income-tax-credits/worksheets-2025.
4. Save these 2025 worksheets: Dependent Exemption, Child Care, Adult Dependent Care, Earned Income, and Student Loan Repayment.
5. Move the files to the folder that `python3 scripts/setup_state.py --folder ME` prints. Keep the names they came with. `data/2025/maine.json` lists each address and name.
6. Run `setup_state.py ME` again. It says if a file is missing, or if the state has changed it.

If a file opens in the browser and doesn't save, use the browser's download button. Don't print it to a new PDF.

## Ask

- **`other_adjustments`:** true for any of these, and this skill stops.
  - Bonus depreciation, or research costs written off all at once
  - Small business stock bought after July 3, 2025 and sold with a federal tax break
  - An employer, a hospital or a program of the Finance Authority of Maine paid their student loans, and it's in their income
  - A town cut their property tax because they volunteered, and it's in their income
  - MainePERS money they moved to another plan in the last three years
  - Losses carried from other years, a trust or estate, a bank they partly own, a cannabis business, timberland, or a family development account
  - Income as an enrolled member of a Maine tribe
- **`other_credits`:** true for tax paid to another state, or a credit for a business, a historic building, a seed capital investment, or a dentist, doctor or lawyer in an underserved area. This skill stops.
- **`mainepers_contributions`:** what came out of their pay for the Maine Public Employees Retirement System. It's on a state, school or town W-2. Maine taxes it now and not later.
- **`military_pay_outside_maine`:** active duty pay in W-2 box 1 for service outside Maine under written orders. Weekend drills and training don't count.
- **`college_savings`:** what they put into 529 plans in any state, by beneficiary. Up to $1,000 for each one comes off.
- **`student_loans`,** by person, `{}` if none. Only for a degree after 2007. It pays up to $2,500 each, even with no tax.
  - `degree`: `bachelor`, `associate` or `graduate`.
  - `graduated`: the date. `school_state`: two letters for the state or country of the school.
  - `paid`: what they paid the lender themselves in 2025, while living in Maine. Leave out what an employer or anyone else paid, and loans from family.
  - `carried_in`: unused educational opportunity tax credit from 2015 to 2021. It's on last year's worksheet.
  - `credit_before`: all the student loan repayment credit they've had so far, because $25,000 is the most in a lifetime. Leave out the extra they got for 2022 or 2023, up to $1,000.
  - `first_claim`: true if they've never claimed it. Then a transcript and loan papers go with the return.
- **`adult_care`:** adult day care, hospice or respite care for a disabled spouse or adult who lived with them more than half the year. Two people at most. The person has to be 21 or older and unable to care for themselves. Leave out costs on federal Form 2441.
- **Things bought without sales tax:** `use_tax` is the amount, 0, or `"table"` for the state's estimate. With `"table"`, `big_purchases` is the total price of single items of $1,000 to $5,000. An item over $5,000 needs its own use tax return, so leave it out.
- **`credit_from_last_year`:** the part of last year's refund they left with the state, from line 34a of the 2024 form.

## On other entries

- **Each 1099-R that isn't an IRA, and each IRA with code 4:** `maine_kind` is one of these.
  - `pension`: from their own job, or their late husband's or wife's. A 401(k), 403(b), 457(b) and the Thrift Savings Plan count. So do federal and state pensions.
  - `military`: military retirement. All of it comes off.
  - `military_survivor`: a survivor benefit annuity from the military.
  - `railroad`: railroad retirement, on a green Form RRB-1099-R.
  - `mainepers`: from MainePERS. Add `maine_already_taxed`, box 2a less box 16.
  - `not_qualified`: a 457(f) plan, an annuity they bought themselves, or money from the job of someone other than a husband or wife.
- **`maine_early`,** on a 1099-R for someone born after January 1, 1970: the part paid before they turned 55 that wasn't one of a series of equal payments for life. Maine doesn't take that part off.
- **Each tax-exempt interest entry:** `maine_exempt` is the part from Maine and its cities and towns, or a US territory. Maine taxes the rest.
- **`spouse_death_year`:** for a surviving spouse.

## Sometimes needed

The script asks for these when they matter.

- `home`: when income is low enough for the property tax fairness credit. It's for owners and renters, and it pays even with no tax. Use `{}` if they paid neither.
  - `property_tax`: what they paid in 2025 on the home they lived in and up to 10 acres. No interest or special assessments, and nothing for a part they rent out or use only for business.
  - `rent`: what they paid themselves. No room and board, and nothing a government program paid.
  - `rent_includes_utilities`: true if it covers heat, utilities or furniture. Then `utilities` is that part, or null if nobody knows.
  - `landlord`: name and phone number.
  - `veteran_100_percent`: true if the VA rates either of them 100% permanently and totally disabled. It doubles the credit.
  - `address`: only if it isn't their mailing address.
- `ssi`: Supplemental Security Income they got. It isn't taxed, but both fairness credits count it.
- `star_5_child_care`: when they get the federal child care credit. If a program has Maine's Star 5 certificate, give `program`, `certificate` and `expenses`. Maine then pays twice as much for that part.
- `us_government_dividends`: the part of fund dividends that came from US government bonds.
- `extension_payment`: paid by April 15 without filing.

## Optional

- `clean_election_fund`: `["taxpayer"]`, `["spouse"]` or both send $3 each from the state to the Maine Clean Election Fund. It doesn't change their tax.
- `commercial_farming_or_fishing`: true if they did either for a living.

## Good to know

- Maine starts from federal adjusted gross income. The federal deductions for tips, overtime, car loans and seniors don't lower Maine tax.
- Someone who can be claimed as a dependent has no personal exemption. The standard deduction stays the same.
- Social Security isn't taxed, but it lowers how much of a pension comes off.
- Maine only lets them itemize if they itemize on the federal return.
- High incomes lose the deduction, the exemption and part of the pension deduction bit by bit. The script works it out.
- Workers from 18 to 24 without children get Maine's earned income credit, though the federal one starts at 25.
- Gifts to charities and state park passes on Schedule CP are left out. They can buy a pass or give on their own.
- Maine doesn't take photocopies. Send the pages you printed.
- Filing for more time isn't needed. Maine gives six months on its own, but the payment is still due April 15.
- Maine is also sending $300 checks to many people who filed a 2025 return by October 15, 2026. It isn't part of this return. See https://www.maine.gov/revenue/affordability.
