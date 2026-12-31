# New Jersey

Read [README.md](README.md) first. New Jersey doesn't start from the federal return. It taxes each kind of income by its own rules, and a loss in one kind never lowers another. The section is `new_jersey`:

```json
"new_jersey": {
  "municipality_code": "0409",
  "taxed_elsewhere": false,
  "special_income": false,
  "other_credits": false,
  "disabled": {"taxpayer": false, "spouse": false},
  "veteran": {"taxpayer": false, "spouse": true},
  "college_students": ["Leo"],
  "alimony_received": 0,
  "alimony_paid": 0,
  "medical": {"expenses": 4100},
  "njbest": 600,
  "njclass": 0,
  "nj_tuition": 5200,
  "home": {"kind": "owner", "qualifies": true, "property_tax": 8900},
  "health_coverage": {"all_year": true, "uninsured_now": []},
  "use_tax": "table",
  "big_purchases": 0,
  "credit_from_last_year": 0
}
```

## Ask

- **W-2 box 16:** copy it exactly. It's often more than box 1. Every W-2 needs a New Jersey row, even for a job in Pennsylvania.
- **`municipality_code`:** where they live now. The four-digit codes are under `municipalities` in `data/2025/new_jersey.json`.
- **`disabled`:** total and permanent disability on December 31. **`veteran`:** an honorable discharge from active duty by then. That one is worth a $6,000 exemption, so ask each spouse.
- **`college_students`:** first names of dependents under 22 who were at college full time in some part of five months, if the family paid half or more of the cost.
- **Alimony** under a court order, even though the federal return leaves out newer agreements. Not child support.
- **`medical.expenses`:** all they paid themselves for care, prescriptions, dental, glasses and health insurance. It counts above 2% of income, even if they don't itemize. Leave out anything paid back or paid from an HSA.
- **College:** `njbest` is what they put into New Jersey's own 529 plan. `njclass` is what they paid on NJCLASS loans, principal and interest. `nj_tuition` is tuition paid to New Jersey colleges for themselves or a dependent.
- **`home`:** `kind` is `owner`, `renter`, `both` or `none`. Give their share of `property_tax`, `rent`, or both.
  - `qualifies` is false if the home paid no property tax (campus or subsidized housing, a P.I.L.O.T. agreement, a disabled veteran's full exemption), or if they rented without their own kitchen and bath.
  - An owner who lives in one unit of a building with two to four units only counts that unit's share. More than four units doesn't qualify.
  - `senior_freeze_base`: for people in the Senior Freeze program, the base year's property tax from Form PAS-1.
- **`health_coverage`:** New Jersey charges people who went without health insurance.
  - `all_year`: true if everyone on the return had it in every month. One day in a month counts.
  - `uninsured_now`: who has none today, as `taxpayer`, `spouse` or a dependent's first name. Then `get_covered_help` says if they want the state to help them get it, which also puts off the charge.
  - If `all_year` is false: `months`, such as `{"taxpayer": [1, 2, 3], "Ana": []}`, `dependents_income`, and `exemptions` with any exemption numbers. Months with an exemption go in `months` too.
- **`use_tax`:** `"table"` covers things under $1,000 each. Then `big_purchases` is what they spent on things that cost more, with no sales tax.
- **`taxed_elsewhere`:** true if New York, Philadelphia or any other state or city taxed income that New Jersey taxes too. They need Schedule NJ-COJ, and this skill stops.
- **`special_income`:** true for any of these, and this skill stops.
  - Box 16 pay that New Jersey doesn't tax: combat pay, sick pay from an insurer, or money an employer paid back for moving, meals or lodging
  - A prize, a taxable scholarship, income from an estate, or 529 money spent on something else
  - A sale of property whose New Jersey cost is different from the federal one, such as a rental or a business
  - Someone they could claim as a dependent but don't
- **`other_credits`:** true for the Wounded Warrior Caregivers, Sheltered Workshop, Gold Star or organ donor credit, or a deduction for conservation land, a Health Enterprise Zone, an Archer MSA or an organ donation. This skill stops.

## On other entries

- **Each 1099-R from a pension or 401(k):**
  - `new_jersey_reason`: `military`, `railroad`, `disability` or `none`. The first two aren't taxed. Disability pensions aren't either, until the year the person turns 65.
  - `new_jersey_taxable`: the part New Jersey taxes. It's all of it when only the employer paid in, or for a 401(k). If they paid into the plan from taxed pay, such as a 403(b) or a public pension, use Worksheet A or B in the instructions. `search.py "three-year rule" --in nj` finds them.
- **Each tax-exempt interest entry:** `new_jersey_exempt` is the part New Jersey doesn't tax: its own bonds and its towns'. `from_fund` is true when a fund paid it. Only a "New Jersey qualified investment fund" counts as exempt, and its yearly notice says so.
- **Each W-2, when one person had two or more employers:** `ui_wf_swf`, `disability_insurance` and `family_leave` in the New Jersey row, from box 14. Too much often comes out, and it comes back. `private_plan` is the plan number if box 14 shows one.

## Sometimes needed

- `iras`: with money from a traditional IRA. New Jersey taxed what went in, so that part comes out free. By person: `{"taxpayer": {"value": 90000, "contributions_already_taxed": 20000}}`. `value` is all their IRAs on December 31. The other is line 15 of last year's Worksheet C, or everything they put in themselves that hasn't come out. Leave out rollovers from a 401(k).
- `no_social_security`: from age 62. True only if neither spouse can ever get Social Security or railroad retirement. Most people are false.
- `sold_exempt_bonds`: with sales. True if any were US or New Jersey government bonds. Then each sale needs `new_jersey_exempt`.
- `businesses`: one entry for each business, in the same order: `{"income_taxes_deducted": 0}`. And `business_loss_carryforward`, line 12 of last year's Schedule NJ-BUS-2.
- `exempt_capital_gains`: with capital gain distributions from a fund. The part from US government bonds, or from the exempt bonds of a New Jersey qualified investment fund. The fund's tax notice says. Enter 0 if none.
- `listed_as_dependent`: only when the script asks. True if someone else's return lists either spouse as a dependent.
- `hsa_earnings`: with an HSA. What the account earned in the year.
- `owner` on each interest, dividends and sales entry, when only one spouse is 62 or older.
- `spouse_death_year`, for a surviving spouse.
- `extension_payment`, `federal_extension` and `address_changed`.

## Good to know

- **ANCHOR, Senior Freeze and Stay NJ** can pay homeowners and renters hundreds or thousands of dollars. They have their own application at nj.gov/treasury/taxation/relief.shtml. Tell every New Jersey household.
- **No tax** is due with income of $10,000 or less alone, or $20,000 for a couple, a head of household or a surviving spouse. They should still file to get back what was withheld, and for the credits.
- **From age 62**, up to $100,000 of retirement income comes off for a couple, or $75,000 alone, when total income is $150,000 or less. With pay under $3,000, it covers other income too.
- **Earned income credit:** 40% of the federal one. People from 18 who only miss the federal age limits get $260.
- **Child tax credit:** up to $1,000 for each child of 5 or younger, with taxable income up to $80,000.
- Social Security, unemployment and last year's state refund aren't taxed. Health insurance premiums taken out of pay are in box 16, so they count as medical costs.
- **Pennsylvania:** only New Jersey taxes the pay. If Pennsylvania tax was withheld, they file Form PA-40 there to get it back. Philadelphia's wage tax is different, and needs Schedule NJ-COJ.
- Capital losses don't carry over to the next year, and there's no $3,000 loss against other income.
- Refunds from a mailed return come as a paper check.
