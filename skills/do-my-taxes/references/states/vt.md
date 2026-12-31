# Vermont

Read [README.md](README.md) first. The section is `vermont`:

```json
"vermont": {
  "school_district": "035",
  "home_on_december_31": "same",
  "full_year_health_coverage": {"taxpayer": true, "spouse": true},
  "housing": "rent",
  "all_gifts_listed": true,
  "military_pay": {},
  "exempt_bond_interest": {},
  "college_savings": [{"beneficiary": "Ana Sample", "amount": 600}],
  "student_loan_interest": 0,
  "taxed_by_another_state": false,
  "other_adjustments": false,
  "other_credits": false,
  "use_tax": 0,
  "credit_from_last_year": 0
}
```

## Get the blank forms

Vermont's site turns away download programs, so `setup_state.py VT` may not work. If it doesn't:

1. Run `python3 scripts/setup_state.py VT`. It prints each link, and the exact path to save the file at.
2. Open each link in a normal browser and save the PDF at that path. Keep the file's name.
3. Don't open and save the PDF again in another program, because that changes the file.
4. Run step 1 again. It says when the files are ready.

Vermont takes its own fillable PDF, printed and mailed. It can't process photocopies, or pages printed smaller or larger.

## Ask

- **`school_district`:** the three-digit code for where they lived on December 31, in quotes. The list is in `data/2025/vermont.json`, and on page 12 of the IN-111 instructions. Some towns have more than one district, such as Barre City and Barre Town. The packet says the name, so they can check it.
- **`home_on_december_31`:** the street address where they lived that day, or `"same"`. It can't be a PO box.
- **`full_year_health_coverage`**, by person: did they have health insurance for all of 2025?
- **`housing`:** `own` (they own and live in their Vermont home), `rent` or `neither`. See "Separate claims".
- **`all_gifts_listed`:** is every gift to charity in `itemized_deductions`? Vermont gives back 5% of up to $20,000 of gifts, even with the federal standard deduction. So ask everyone. Money sent straight from an IRA doesn't count.
- **`student_loan_interest`:** everything they paid in 2025, from Form 1098-E. Vermont also takes off what the federal return doesn't: the part over $2,500, or all of it if their income was too high there.
- **`college_savings`:** what they put in Vermont's own 529 plan (VHEIP), for each beneficiary. Other states' plans don't count.
- **With income under $30,000, `veteran`:** does either of them have a discharge paper from active duty? It's worth up to $250. That's once for a joint return, even if both are veterans.
- **`vermont_kind`** on every taxed 1099-R, IRAs too:
  - `military`: military retirement or survivor pay, from the Defense Finance and Accounting Service
  - `government_no_social_security`: a federal, state or local government pension they paid into, from a job that didn't take out Social Security tax. The old federal Civil Service Retirement System is one. FERS isn't.
  - `railroad`: from the Railroad Retirement Board
  - `other`: anything else
- **`vermont_railroad`** on each `ssa_1099`, if the script asks: true for an RRB-1099.
- **`military_pay`:** `{}` if none. Otherwise, only pay that's in box 1 of a W-2:
  - `active_duty_outside_vermont`, with `months_on_active_duty`
  - `guard_training`, by person: Guard or Reserve training in Vermont. It counts with income under $50,000, if they finished all of their unit's training.
  - `loan_repayment`: student loans the armed forces repaid
- **With any interest or dividends, `exempt_bond_interest`:** taxable interest from bonds of `vsac` (Vermont Student Assistance Corporation), `build_america`, `telecom_authority` or `public_power` (Vermont Public Power Supply Authority).
- **With any dividends, `us_government_dividends`:** the part from US government bonds.
- **`vermont_exempt`** on each `tax_exempt_interest` entry: the part from Vermont and its towns, or from Puerto Rico, Guam or the US Virgin Islands.
- **`eligible_gains`**, if the script asks. Did they sell something they'd held more than three years that isn't a home, or a publicly traded stock, bond, fund or other financial instrument? `{}` if not. Treat crypto as one that doesn't count.
- **`retirement_community_fees`**, if the script asks: the part of their medical bills that was entrance or monthly fees to a retirement community.
- **With a business, `self_employment_outside_vermont`:** by person, the part of Schedule SE line 6 for work outside Vermont. `{}` if none.
- **`use_tax`:** 6% of what they bought without sales tax. With `"table"`, also give `use_tax_large_items`: what they paid for things that cost $1,000 or more each.
- `extension_payment` if they paid with Form IN-151, and `federal_extension: true` if they got more time to file.

The return stops when one of these is true:

- **`taxed_by_another_state`:** another state or a Canadian province taxed some of their income.
- **`other_adjustments`:**
  - a 529 withdrawal after a Vermont credit, if it was for anything but college, an apprenticeship or college loans. School below college counts here too.
  - depreciation from past years that's different for Vermont
  - a partnership, S corporation, estate or trust
  - Vermont tax withheld when they sold real estate
  - a cannabis business, or a civil union
  - a spouse or child without a Social Security number or ITIN
  - a taxpayer who died
  - a lump sum taxed on Form 4972, or a federal credit they have to pay back
  - money from Vermont's program for emergency workers and their survivors (20 V.S.A. chapter 181)
- **`other_credits`:** the federal credit for the elderly or disabled, farm income averaging, solar or investment credits, research, charitable or affordable housing, historic buildings, or selling a mobile home park.

## Separate claims

This skill doesn't make these. The packet names the one that fits. Tell them early, because both have deadlines.

- **Owners:** everyone who owns and lives in a Vermont home files a Homestead Declaration (Form HS-122) every year. The one for this year's return says 2026 on it. If the household made $115,400 or less, Schedule HI-144 asks for a property tax credit of up to $8,000. It's due April 15, 2026. The state takes credit claims until March 15, 2027, with $150 off after October 15, 2026.
- **Renters:** Form RCC-146, if they rented for six months or more and nobody claimed them. The last day is October 15, 2026.

Both are free at myVTax.vermont.gov, with no account.

## Good to know

- Vermont starts from federal adjusted gross income. The new federal deductions for tips, overtime, car loans and seniors come after that, so they don't lower Vermont tax.
- Social Security isn't taxed with income up to $55,000, or $70,000 on a joint return. Part of it is taxed up to $65,000 or $80,000. The limits went up for 2025.
- Military retirement pay is new for 2025: nothing is taxed with income up to $125,000, and part of it up to $175,000.
- Children born from 2019 to 2025 are worth up to $1,000 each. The earned income credit is 38% of the federal one, or all of it with no children. Both are paid out even with no tax.
- Someone who can be claimed by another person gets no exemption, but still gets the whole standard deduction.
- With income over $150,000, the tax is at least 3% of income.
- Self-employed people pay a child care contribution of 0.11%, even with no income tax.
- A qualifying surviving spouse may get one more exemption by the law than the form gives. The script goes by the form and says so in a note.
- Vermont mails refunds of paper returns as checks. There's no box for a bank account.
