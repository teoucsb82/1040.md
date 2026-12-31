# Massachusetts

Read [README.md](README.md) first. The section is `massachusetts`:

```json
"massachusetts": {
  "health_insurance": {
    "taxpayer": {"months": 12, "plans": ["private"], "names": ["Example Health Plan"]},
    "spouse": {"months": ["jan", "feb", "mar"], "plans": ["masshealth"], "names": []}
  },
  "rent_paid": 21600,
  "commuting": {"taxpayer": 1020},
  "retirement_contributions": {},
  "college_savings": 1200,
  "college_tuition": 0,
  "undergraduate_loan_interest": 0,
  "adoption_fees": 0,
  "cannot_care_for_self": [],
  "loss_carryover": {"short": 0, "long": 0},
  "use_tax": "table",
  "big_purchases": 0,
  "credit_from_last_year": 0,
  "other_adjustments": false,
  "other_credits": false
}
```

Amounts by person use `taxpayer` and `spouse`, and `{}` means none.

## Get the forms

mass.gov blocks automatic downloads, so `setup_state.py MA` may fail. Then:

1. Open https://www.mass.gov/lists/2025-personal-income-tax-forms-and-instructions in a browser.
2. Download these forms: Form 1, and Schedules HC, DI, X, Y, B, C, D, CB and 62-WH.
3. Download the Form 1 instructions and the Schedule HC instructions.
4. Move the files to the folder that `python3 scripts/setup_state.py --folder MA` prints. Keep the names they came with. `data/2025/massachusetts.json` lists each address and name.
5. Run `setup_state.py MA` again. It says if a file is missing, or if the state has changed it.

## Ask

- **`health_insurance`,** for each person:
  - `months`: 12 for the whole year, 0 for none, or a list like `["jan", "feb"]` of the months with coverage for 15 days or more. Only count insurance that meets the state's minimum standard. Form MA 1099-HC shows it.
  - `plans`: any of `private` (also an employer's plan and ConnectorCare), `masshealth`, `medicare`, `military`, `other_government`. The Health Safety Net isn't insurance.
  - `names`: the insurance company, or the program for `other_government`. Two at most.
  - Leave out anyone born October 1, 2007 or later.
- **`rent_paid`:** for their main home in Massachusetts. No utilities, parking or deposits. Half comes off, up to $4,000.
- **`commuting`:** what each person paid for E-ZPass tolls, MBTA and regional transit fares, commuter boats, bikeshare and bikes. Leave out what an employer paid back. A pass for a dependent counts. The amount over $150 comes off, up to $750 each.
- **`retirement_contributions`:** money taken from pay for a US or Massachusetts government retirement plan, often in W-2 box 14. Not a 401(k).
- **`college_savings`:** what went into a Massachusetts 529 plan (U.Fund or U.Plan).
- **`college_tuition`:** undergraduate tuition and required fees they paid, less scholarships, grants and refunds. It only helps above a quarter of their income.
- **`undergraduate_loan_interest`:** interest on loans for a two-year or four-year college. Massachusetts has no limit on it.
- **`adoption_fees`:** paid to a licensed adoption agency, even if the adoption didn't happen.
- **`cannot_care_for_self`:** first names of dependents who live with them and can't care for themselves because of a physical or mental condition. Write `"spouse"` if it's the spouse. Each one is worth $440. Children under 13, and dependents who are disabled or 65 or older, count on their own.
- **`loss_carryover`:** from last year's Massachusetts return: Schedule B line 40 (`short`) and Schedule D line 23 (`long`). It isn't the federal number.
- **Things bought without sales tax:** `use_tax` is the amount, 0, or `"table"` for the state's estimate. With `"table"`, `big_purchases` is the total price of single items of $1,000 or more.
- **`other_adjustments`:** true for any of these, and this skill stops.
  - Injury pay for a firefighter or police officer, or pay that's exempt under a tax treaty
  - Work costs of a Guard or Reserve member, a performing artist, or a person with a disability
  - Income from an earlier year that they had to pay back
  - Costs of donating an organ
  - Student loans their employer helped pay, if that's in W-2 box 1
  - Money from a Massachusetts 529 plan spent on something else
  - Farm, rental, partnership or trust income
- **`other_credits`:** true for tax paid to another state, or a credit for lead paint, a septic system, solar or wind energy, a dairy farm, or anything on Schedule CMS. This skill stops.

## On other entries

- **Each interest entry:** `massachusetts_bank` is true for a bank or credit union in Massachusetts. Treasury interest doesn't need it.
- **Each 1099-R that isn't an IRA:** `massachusetts_kind` is one of these.
  - `exempt`: a pension the employee paid into, from the US government, Massachusetts or its cities and towns. Also military retired pay, survivor benefits, and railroad retirement from a green Form RRB-1099-R. A 401(k), a 403(b), a 457 plan and the Thrift Savings Plan are not exempt.
  - `other_state`: a government pension from another state that the employee paid into. `massachusetts_deduction` is the part that state wouldn't tax if it were a Massachusetts pension. From a state with no income tax, that's all that's left after `massachusetts_already_taxed`.
  - `other`: everything else.
  - `massachusetts_already_taxed`, for `other_state` and `other`: what they paid in that Massachusetts already taxed, less what came back in earlier years. Include after-tax contributions the federal return leaves out. It's 0 for most people. Ask about it when pay went into the plan after tax.
- **Each unemployment entry:** `paid_family_leave` is true if the 1099-G is from the Department of Family and Medical Leave, and false for unemployment. They go on different lines.
- **Each tax-exempt interest entry:** `massachusetts_exempt` is the part from Massachusetts and its cities and towns, or a US territory. Massachusetts taxes the rest.

## Sometimes needed

The script asks for these when they matter.

- `circuit_breaker`: when someone is 65 or older and income isn't too high. It pays back up to $2,820 even with no tax. Use `{}` if they don't want it.
  - `claimed_as_dependent`: only if someone else can claim one of them. True if anyone really does on a 2025 return, which means no credit.
  - Everyone: `home` (`own` or `rent`), `moved` (true stops), and `other_income`: gifts, cash aid, food stamps, workers' compensation, untaxed profit from selling a home, and disability or sick pay that isn't on the return. Leave out inheritances and life insurance. The script adds what sold investments had cost, because the state counts it.
  - Renters: `subsidized_or_tax_exempt_landlord` (true means no credit) and `landlord`, the name and address.
  - Owners: `assessed_value` on January 1, 2025, `property_tax` paid in 2025, `abatements_interest_betterments`, `water_and_sewer`, `multi_unit` and `over_one_acre`. With more than one unit or more than one acre, give only their own part, and up to one acre.
- `ira_already_taxed`: when IRA money came out. Massachusetts gives no deduction for IRA contributions, so they come back tax-free first. Give all contributions Massachusetts already taxed, less all IRA payments from earlier years. A 401(k) rolled into an IRA doesn't count.
- `charity_household_goods`: the used clothing and household goods in their noncash gifts. Massachusetts doesn't count those.
- `family_leave_withheld`: Paid Family and Medical Leave (MA PFML, W-2 box 14), when someone had two or more jobs and earned over $176,100.
- `us_government_dividends`: the part of fund dividends that came from US government bonds.
- `extension_payment`: paid with Form M-4868.

## Good to know

- There's no standard deduction. Gifts to charity count even without itemizing, so enter them in `itemized_deductions` anyway. Medical costs only count when they itemize on the federal return.
- Couples who file together federally must file together here. Someone with the federal surviving spouse status is single here.
- Massachusetts doesn't tax Social Security or state tax refunds. The federal deductions for tips, overtime, car loans and seniors don't lower Massachusetts tax. Neither does an IRA contribution.
- Short-term gains are taxed 8.5%. Other income is taxed 5%.
- If someone went four or more months in a row without health insurance, there could be a penalty, and this skill stops. Low income or any month of Medicare or military coverage rules it out.
- There's no Chapter 62F refund for 2025.
