# Connecticut

Read [README.md](README.md) first. The section is `connecticut`:

```json
"connecticut": {
  "taxed_by_another_state": false,
  "other_adjustments": false,
  "other_credits": false,
  "college_savings": 1200,
  "college_savings_carried_in": 0,
  "able_savings": 0,
  "property_tax": {
    "home": {"town": "Hartford", "address": "100 Example Street", "dates_paid": ["2025-01-15", "2025-07-15"], "paid": 3900},
    "cars": [{"town": "Hartford", "car": "2021 Honda Civic", "dates_paid": ["2025-07-15"], "paid": 410.55}]
  },
  "use_tax": [{"kind": "general", "price": 200, "sales_tax_paid": 0}],
  "credit_from_last_year": 0
}
```

**Connecticut's blank forms have no boxes to type in, so the packet has no Connecticut form.** It has pages that say what to write on each line. Tell them early: they print the state's forms, copy the numbers by hand in blue or black ink, sign and mail. Many people can type the same numbers into the state's free site instead, portal.ct.gov/DRS-myconneCT. The links are on those pages. `setup_state.py CT` only downloads the instructions.

## Ask

- **`property_tax`:** tax paid in 2025 to a Connecticut town, on their main home and on cars they own or lease for more than a year. `{}` if none.
  - Only count bills that were due in 2025, or paid early in 2025 for 2026. Leave out late bills, interest and fees.
  - List every car. The script keeps the one or two with the most tax.
- **`use_tax`:** things they bought without Connecticut sales tax, or `[]`. `sales_tax_paid` is what they paid to another state. The kinds:
  - `computer_services`
  - `boats`: also boat motors and trailers
  - `luxury`: a car over $50,000, a piece of jewelry over $5,000, or clothing, shoes, a bag, a wallet, an umbrella or a watch over $1,000
  - `general`: everything else that's taxed
- **`college_savings`:** what they put in CHET, Connecticut's own 529 plan. `college_savings_carried_in` is CHET money from the last five years that was over the limit and hasn't been taken off yet.
- **`able_savings`:** what they put in a Connecticut ABLE account. The law only covers the state's own program, though the booklet says all of them.
- **`connecticut_kind`** on each taxed 1099-R that isn't from an IRA:
  - `teachers`: from the Connecticut Teachers' Retirement Board
  - `military`: military retired pay or survivor benefits. An ex-spouse's share from a divorce is `pension`.
  - `railroad`: from the Railroad Retirement Board
  - `pension`: any other pension, annuity, 401(k), 403(b) or 457(b)
  - `not_a_pension`: anything else
- **`connecticut_distribution`** on a 1099-R with `connecticut_withheld`: box 16, or box 1 if that's empty.
- **`connecticut_exempt` and `connecticut_fund`** on each `tax_exempt_interest` entry. The first is the part from Connecticut, Puerto Rico, Guam, American Samoa or the US Virgin Islands. The second is true if it came from a mutual fund.
- **With any dividends, `us_government_dividends`:** the part from US government bonds. Only count a fund that had at least half its money in them at the end of every quarter.
- **`connecticut_railroad`** on each `ssa_1099`, if the script asks: true for an RRB-1099.
- **`stillborn_certificates`:** the number of stillbirth certificates from the State Vital Records Office for 2025. Leave it out if none, and ask gently.
- `extension_payment` if they paid with Form CT-1040 EXT.

The return stops when one of these is true:

- **`taxed_by_another_state`:** another state, or a city outside Connecticut, taxed some of their income.
- **`other_adjustments`:**
  - bonus depreciation or Section 179, this year or in the last four
  - income from an estate or trust, or a lump sum taxed on Form 4972
  - a gain or loss on Connecticut bonds, or taxed interest from them
  - costs of earning income that only one of the two governments taxes
  - a CHET withdrawal that's taxed on the federal return
  - costs of donating an organ or bone marrow
  - state help with crumbling foundations or student loans, or money from the Fallen Hero Fund
  - tribal income, a licensed cannabis business, a manufacturing reinvestment account, or stock from an employer's share plan
- **`other_credits`:** pass-through entity tax (Schedule CT-PE), an employer's CHET match (Schedule CT-CHET), alternative minimum tax from an earlier year (Form CT-8801), paying back more than $3,000 of income from an earlier year (Form CT-1040 CRC), a historic home voucher, an angel investor credit, or any other credit on Schedule CT-IT Credit.

## Good to know

- The script uses the state's Tax Calculation Schedule. The printed tax tables can differ by $1 or $2, and the state takes either.
- The property tax credit is at most $300. It gets smaller as income goes up, then disappears.
- The earned income credit is 40% of the federal one. A child who counts for it adds $250, new in 2025.
- Pensions, IRAs and Social Security are partly or fully free of tax up to an income limit. Teachers can use either of two rules, and the script picks the better one.
- There's no $200 rebate on the 2025 return. The governor proposed one in 2026 and it didn't pass.
- The federal deductions for tips, overtime, car loans and seniors don't lower Connecticut tax.
- The state sends its own bill for interest on paying too little during the year. The packet says so when that's likely.
