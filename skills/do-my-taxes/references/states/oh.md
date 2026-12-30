# Ohio

Read [README.md](README.md) first. The section is `ohio`:

```json
"ohio": {
  "school_district": "2503",
  "other_adjustments": false,
  "other_credits": false,
  "military_pay": {},
  "us_government_dividends": 0,
  "college_savings": [{"beneficiary": "Ana Sample", "amount": 1200}],
  "able_savings": [],
  "medical": {"own_premiums": 0, "long_term_care_premiums": 0, "other_premiums": 0, "care": 900},
  "educator_expenses": {"taxpayer": 450},
  "pregnancy_center_gifts": {},
  "campaign_gifts": 0,
  "home_school": {"students": 1, "costs": 250},
  "scholarship_gifts": {"taxpayer": 100},
  "private_school_tuition": 0,
  "use_tax": {"purchases": 200},
  "credit_from_last_year": 0
}
```

`address.county` is needed too. Amounts by person use `taxpayer` and `spouse`, and `{}` means none.

## Ask

- **School district:** the four-digit number of the public district where they lived the longest in 2025, even with no children. The tax.ohio.gov/Finder page looks up an address. Did they live in any other district that year?
- **College savings:** what went into a 529 plan from any state, and into **`able_savings`**, STABLE, Ohio's ABLE plan. Ohio takes off up to $4,000 a year for each beneficiary. Add what was left over from earlier years to `amount`.
- **Medical costs** they paid themselves, even if they don't itemize. Leave out anything paid before tax or from an HSA.
  - `own_premiums`: health, dental and vision insurance for months when they couldn't get Medicare or a plan that an employer pays for. This comes off in full.
  - `long_term_care_premiums`: also comes off in full.
  - `other_premiums`: any other health premiums, such as Medicare Part B. The SSA-1099 shows those.
  - `care`: doctors, hospitals, prescriptions, glasses. This and `other_premiums` count above 7.5% of income.
- **Teachers:** all they spent on a K-12 classroom, before the federal deduction. They need 900 hours in the school year.
- **Schools:** home school books and supplies (`costs`, not computers), or tuition at a nonchartered, nonpublic school on Ohio's list at tax.ohio.gov/credits.
- **Gifts:**
  - `scholarship_gifts`: to a scholarship granting organization on Ohio's list. Gifts up to April 15, 2026 can count for 2025, once.
  - `pregnancy_center_gifts`: to a pregnancy resource center from September 30 to December 31, 2025.
  - `campaign_gifts`: to people running for statewide office, the state school board or the General Assembly. Not city, county or federal races.
- **Military pay** in W-2 box 1, earned on active duty while stationed outside Ohio.
- **Things bought without sales tax:** give `purchases` and the script uses the county's rate, or give the tax itself. Ohio has no table by income, so `"table"` doesn't work. In Delaware, Fairfield, Licking, Union and Wood counties, add `"transit_area": true` if they live in the COTA or TARTA area.
- **`other_adjustments`:** true for any of these, and this skill stops.
  - Money from an Ohio Homebuyer Plus account, a medical savings account (not an HSA), or a 529 plan spent on something else
  - A refund of costs they took off on an earlier Ohio return, or income they paid back
  - Earlier years' Ohio depreciation add-backs
  - Interest or gains from Ohio bonds that the federal return taxes, or a loss from selling them
  - Payments for the East Palestine derailment, adoption or education grants, or costs as an organ donor
- **`other_credits`:** true for tax paid to another state, a lump sum credit, job training after losing a job, a leftover adoption credit, or any credit that comes with a certificate or an IT K-1. This skill stops.

## On other entries

- **Each W-2** with Ohio tax: put box 15's Ohio number in the state row, as `"id": "52-000001"`. Use `""` if it's blank.
- **Each 1099-R:** `ohio_reason` says why it was paid.
  - `retired`: a pension, IRA or 401(k) paid because they retired. It counts for the retirement credit.
  - `military`: retired pay from the uniformed services, or a military survivor benefit plan. Ohio doesn't tax it. If a federal pension only partly comes from military years, `military_part` is that share of the taxable amount.
  - `disability` or `survivor`: paid under a plan's disability or survivor terms. Ohio doesn't tax these. Read the plan. An inherited IRA isn't a survivor benefit.
  - `railroad`: railroad retirement. Ohio doesn't tax it.
  - `other`: everything else, such as money taken out before retiring.
- **A 1099-R or 1099-G with Ohio tax** needs `ohio_withheld`, `payer_id` (as `"31-0000002"`) and `ohio_payer_id`. A 1099-R also needs `total_distribution`, true if box 2b says so.
- **Each tax-exempt interest entry:** `ohio_exempt` is the part from Ohio and its towns and schools, or a US territory. Ohio taxes the rest.

## Sometimes needed

- `lump_sum_credit_before`: when someone is 65 or older, or has retirement pay. True if they ever took an Ohio lump sum credit. This skill stops then.
- `extension_payment`, and `federal_extension` true if they got more time for the federal return.

## Good to know

- **Tax numbers have to be typed in** with `--private` or `--ask-private`. Ohio's scanners skip handwriting on a form filled by computer.
- The refund comes as a paper check, in 8 to 10 weeks. Only e-filers get direct deposit.
- City income tax and school district income tax (Form SD 100) are separate returns, and this skill doesn't do them. The script says when their district has a tax.
- Ohio doesn't tax the first $250,000 of business income, and taxes the rest at 3%.
- Pay from Indiana, Kentucky, Michigan, Pennsylvania or West Virginia is taxed only by Ohio. If that state withheld tax, they file there to get it back.
- The joint filing credit needs $500 of pay or unemployment from each spouse. Ohio's instructions don't say if a pension counts, so the script leaves it out and says what it would be worth.
