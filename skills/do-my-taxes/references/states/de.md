# Delaware

Read [README.md](README.md) first. The section is `delaware`:

```json
"delaware": {
  "other_adjustments": false,
  "other_credits": false,
  "college_savings": {"taxpayer": 1200},
  "able_savings": {},
  "volunteer_firefighter": {},
  "credit_from_last_year": 0
}
```

## Get the blank forms

Delaware's site turns away download programs, so `setup_state.py DE` may not work. If it doesn't:

1. Run `python3 scripts/setup_state.py DE`. It prints each link, and the exact path to save the file at.
2. Open each link in a normal browser and save the PDF at that path. Keep the file's name.
3. Don't open and save the PDF again in another program, because that changes the file.
4. Run step 1 again. It says when the files are ready.

## Ask

- **`college_savings`:** by person, what they put in Delaware's own 529 plan. Leave out rollovers, and money for school before college. Up to $1,000 each comes off, with income under $100,000 ($200,000 on a joint return).
- **`able_savings`:** by person, what they put in a Delaware ABLE account, without rollovers. Up to $5,000 each comes off.
- **`volunteer_firefighter`:** by person, the number of their company, like `{"spouse": "12"}`. It's a $1,000 credit for active members of a Delaware volunteer fire company, its auxiliary, or a volunteer ambulance or rescue company. Without the number there's no credit.
- **`credit_from_last_year`:** the part of last year's refund they left with the state.
- **`delaware_kind`** on every taxed 1099-R that isn't an IRA:
  - `pension`: from an employer or a government
  - `military`: a military pension
  - `railroad`: from the Railroad Retirement Board. Delaware can't tax it.
  - `plan`: a 401(k), 403(b), 457(b) or the Thrift Savings Plan
  - `other`: an annuity they bought themselves, or anything else
- **`delaware_exempt`** on each `tax_exempt_interest` entry: the part from Delaware and its cities, counties and authorities, or from a US territory such as Puerto Rico. Delaware taxes the rest.
- **`owner`** on a couple's interest, dividends, sales and digital income: `taxpayer`, `spouse` or `joint`. See "Couples".
- `extension_payment` if they paid with Form PIT-EXT.

The return stops when one of these is true:

- **`other_adjustments`:**
  - a lump sum taxed on federal Form 4972
  - wages a business couldn't deduct because of the federal work opportunity credit
  - an estate or trust, or a business loss carried over from another year
  - oil or gas depletion
  - Delaware TraveLink commuter benefits
  - a taxpayer who died
- **`other_credits`:**
  - income tax paid to another state on the same income
  - any credit on Form PIT-CRS, such as historic buildings, land conservation or an employer's credits
  - the credit for giving an organ
  - Delaware tax paid by an S corporation, or when they sold real estate

Pay from another state stops too. Delaware has no agreement with Pennsylvania, New Jersey or Maryland.

## Sometimes needed

The script asks for these when they matter.

- `three_years_in_delaware`: by person, for anyone 60 or older. Had they lived in Delaware for three years by the end of 2025? A new law needs that for the retirement exclusion. It was signed on August 17, 2026, and doesn't say which tax year it starts with. So with `false`, the return stops.
- `retirement_money_for_college`: by person, money from an IRA or another retirement plan that paid for college tuition, fees or books in the same year. It isn't taxed. The student has to be them, or a dependent under 26.
- `disabled`: by person, `true` if they were totally and permanently disabled on December 31. It's for people with little income.
- `listed_as_dependent`: by person, when someone else could claim them. Did anyone really do it?
- `state_refund_from`: `delaware`, `another state` or `both`, when a state tax refund is in their income.
- `us_government_dividends`: the part of fund dividends from US government bonds. If each spouse owns different funds, `us_government_dividends_spouse` is the spouse's part.
- With anything in `itemized_deductions`:
  - `charity_miles`: miles they drove as a volunteer. Delaware adds 26 cents a mile.
  - `union_dues`: by person, up to $500 each counts. Leave out insurance, retirement, politics and legal costs.
  - `other_income_tax_not_delaware`: the part of `other_state_income_tax` that didn't go to Delaware.
  - `itemized_split`: for couples, the percent the spouse paid, like `"40%"`. Use `"by_income"` only if they can't tell who paid what. Real estate tax is different: they can divide it any way they like, so the script finds the split that costs the least.
- `loss_carryover_owner` and `student_loan_owner`: `taxpayer`, `spouse` or `joint`.

## Couples

A couple with a joint federal return can choose in Delaware:

- **Filing status 2:** a joint return.
- **Filing status 4:** both on one form, each with their own column and their own tax. The spouse is column A.

Status 4 is usually cheaper when both have income, because each one gets the low rates. The script works out both ways and uses the cheaper one. It needs to know whose income is whose, so ask who owns each account.

- Something they own together is half each.
- They both itemize, or both take the standard deduction.
- Status 3 is two separate forms with the same tax as status 4, so the script doesn't offer it.

## Good to know

- Delaware starts from federal adjusted gross income. The new federal deductions for tips, overtime, car loans and seniors come after that, so they don't lower Delaware tax.
- Delaware doesn't tax Social Security.
- They can itemize in Delaware even with the federal standard deduction. The standard deduction here is only $3,250 each, so ask everyone about mortgage interest, property tax, gifts and medical bills, and fill in `itemized_deductions`.
- At 60, up to $12,500 each of pensions, IRA money, interest, dividends and gains comes off. Under 60 it's $2,000 of a pension, or $12,500 of a military one. IRA and 401(k) money doesn't count under 60.
- The earned income credit is 4.5% of the federal one in cash, or 20% that can only lower tax. The script picks the better one.
- **Wilmington's wage tax isn't on this return.** The city has its own tax on pay, for people who live or work there. Most employers take it out. If an employer didn't, or they had a business there, they have to deal with the city. What they paid counts as an itemized deduction: put it in `local_tax` on the W-2.
- The return is due April 30, 2026, not April 15.
- Delaware has no sales tax and no use tax to report.
- Paper refunds take about 12 weeks. Filing at tax.delaware.gov is faster.
