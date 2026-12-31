# California

Read [README.md](README.md) first. The section is `california`:

```json
"california": {
  "full_year_health_coverage": true,
  "other_state_credits": false,
  "qualifies_for_renters_credit": false,
  "use_tax": "table",
  "mailing_address_is_home": true
}
```

## Ask

- **Health coverage:** did everyone on the return have it every month? If not, California may charge a penalty, and this skill stops.
- **Renter's credit:** go through the qualification record in the Form 540 booklet (`search.py "renter's credit" --in ca`). They need to have paid rent on their main home for at least half the year.
- **Use tax:** `"table"` only covers personal things that cost less than $1,000 each. For business purchases or anything that cost more, use the worksheet in the booklet and enter the amount.
- **SDI:** W-2 box 14 often shows CASDI or SDI. Put it in that state entry's `disability_insurance`, because it counts as state income tax when itemizing. Leave out voluntary plan (VPDI) amounts.
- **`other_state_credits`:** joint custody head of household, dependent parent, senior head of household, foster youth, adoption. Any of these means the state return isn't covered.

## Sometimes needed

- `same_capital_loss_carryover`: with stock losses carried over from last year. Is the California amount the same as the federal one? It's on last year's Schedule D (540). If it's different, the state return isn't covered.
- `military_retirement_pay`: with any 1099-R. Is some of it military retirement or survivor pay? California may leave part of it out, and this skill can't.
- `railroad_pension`: with any 1099-R. It's the taxable part of railroad retirement on a green Form RRB-1099-R. California doesn't tax it. Enter 0 if none.
- `hsa_interest`, `hsa_dividends` and `hsa_investments_sold`: with a health savings account, which California taxes like any other account. The amounts are on its statements.
- `california_exempt`, on each `tax_exempt_interest` entry: the part that's exempt in California too. The fund's website has the share.
- `renters_credit_half`: true if they file jointly, lived apart all year, and one of them claimed the homeowner's property tax exemption. The renter's credit is half then.
- With child care costs:
  - `all_care_in_california`: was all of it given in California?
  - `other_household_money`: a list of `source` and `amount`, for other support for the home, such as child support or public assistance. `[]` if none.
  - Each provider also needs `kind` (`person` or `organization`), `phone` and `care_address`. Each person needs `custody_percent` if custody is shared.

## Different here

- Medical bills a health savings account paid count when itemizing in California. The script adds them.
- 1099 entries with California tax withheld don't need an `owner`.
- `us_government_dividends` isn't used. Money market and bond funds may hold Treasuries, and this version doesn't subtract that part, so say the state tax may be slightly high.
- California doesn't allow the federal deductions for tips, overtime, car loans and seniors. The script handles that.
- Low incomes stop, because they may qualify for CalEITC. CalFile does that one free: ftb.ca.gov/calfile.
