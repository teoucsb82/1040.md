# Pennsylvania

Read [README.md](README.md) first. Pennsylvania doesn't start from the federal return. It taxes pay, interest, dividends, business profit and sales by its own rules, at 3.07%, with no standard deduction. The section is `pennsylvania`:

```json
"pennsylvania": {
  "school_district": {"name": "Carlisle Area", "code": "21110"},
  "special_income": false,
  "other_credits": false,
  "military_pay": {},
  "job_expenses": [{"owner": "taxpayer", "employer": "Example Hospital", "duties": "Nurse", "union": "Example Nurses Local 1", "union_dues": 180,
                    "work_clothes": 220, "work_clothes_what": "Scrubs", "miles": 200, "reimbursed": 0}],
  "college_savings": [{"beneficiary": "Ana Sample", "taxpayer": 600, "spouse": 0}],
  "able_savings": [],
  "student_loan_interest": {"taxpayer": 0, "spouse": 0},
  "forgiveness": {"alimony": 0, "insurance_and_inheritances": 0, "gifts_and_prizes": 300, "other_military_pay": 0, "home_sale_gain": 0,
                  "education_grants": 0, "pretax_health_plan": 0, "other_support": 0},
  "use_tax": "table",
  "credit_from_last_year": 0
}
```

## Ask

- **W-2 box 16:** copy it exactly. It's often more than box 1, because Pennsylvania taxes 401(k) contributions.
- **Whose is it?** On a joint return, every `interest`, `dividends`, `sales` and `tax_exempt_interest` entry needs `owner`: `taxpayer`, `spouse` or `joint`. One spouse's loss can't lower the other's gain.
- **`school_district`:** where they lived on December 31. The 5-digit codes are listed by county in the PA-40 instructions.
- **`job_expenses`:** what each job cost them that the employer didn't pay back. It's all deductible. The names are `union_dues`, `work_clothes`, `tools`, `licenses`, `miles`, `parking_and_tolls`, `overnight_travel`, `meals` (on overnight trips) and `other` (`[{"what": "", "amount": 0}]`). The first four also need a few words: `union`, `work_clothes_what`, `tools_what`, `licenses_what`. Driving to work doesn't count, and neither do clothes they could wear elsewhere. One entry for each job.
- **`college_savings`:** what each spouse put into 529 plans, any state's. **`able_savings`:** PA ABLE accounts only.
- **`student_loan_interest`:** what each spouse paid, before any limit.
- **`military_pay`:** pay in box 16 for active duty outside Pennsylvania, by person. `{}` if none.
- **`special_income`:** true for property bought before June 1, 1971, life insurance or annuity payouts, or 529 money spent on something else. This skill stops.
- **`other_credits`:** tax paid to another state, or a credit on Schedule OC. This skill stops.

## Sometimes needed

- `forgiveness`: Tax Forgiveness, when income is low. The script asks for it only when it could help. A couple with two children can get some up to $34,250. It wants money Pennsylvania doesn't tax, for the whole year:
  - `insurance_and_inheritances`, `gifts_and_prizes`, `alimony`, `education_grants`, and `home_sale_gain` left off the federal return.
  - `pretax_health_plan`: health premiums taken out of pay before tax. `other_support`: foster care payments and money from people outside the home.
  - Leave out Social Security, pensions, child support, unemployment and workers' comp.
  - `parents_get_forgiveness`, true or false, when someone can claim them as a dependent.
- `businesses`: one entry for each business, in the same order: `{"income_taxes_deducted": 0, "home_office_costs": 0}`. Income taxes don't count here. A home office is its share of real costs, not the federal flat rate.
- `pennsylvania_exempt`, on each `dividends` entry: the part from US or Pennsylvania government bonds. It takes the place of `us_government_dividends`.
- `pennsylvania_exempt` and `from_fund`, on each `tax_exempt_interest` entry. Pennsylvania taxes other states' bonds. `from_fund` is true when a fund paid it.
- `pennsylvania_taxable`, on each `retirement_income` entry with code 1 or 2: what's over their own contributions. It's 0 if it was rolled over, or if it's a workplace plan and they retired under its rules.
- `retirement_plans_qualify`: with codes 4 or 7. True when it's all from IRAs, or workplace or government plans after retiring. Pennsylvania doesn't tax those.
- `address.county`: for the use tax table.
- `extension_payment`: money sent with an extension request.

## Good to know

- **Working Pennsylvanians Tax Credit:** 10% of the federal earned income credit. The PA-40 has no line for it. The state works it out from the federal return in the envelope, so the packet's refund doesn't include it. Tell them about it.
- **Child care:** a credit of up to $2,100, paid even if they owe no Pennsylvania tax, when they get the federal one.
- **Local tax:** many towns and school districts tax pay and business profit, and want their own return. This skill doesn't prepare it. The state lists the collectors at dced.pa.gov.
- **Property Tax/Rent Rebate:** up to $1,000 for older people and people with disabilities. It's a separate form, at mypath.pa.gov.
- Social Security, unemployment and last year's state refund aren't taxed.
- Refunds from a mailed return come as a paper check.
