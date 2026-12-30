# Michigan

Read [README.md](README.md) first. The section is `michigan`:

```json
"michigan": {
  "school_district": "33020",
  "other_adjustments": false,
  "other_credits": false,
  "military_w2s": [],
  "special_exemptions": {"taxpayer": "deaf"},
  "disabled_veterans": [],
  "college_savings": [{"plan": "MESP for Ana", "contributed": 1200, "withdrawn": 0}],
  "able_savings": [],
  "education_trust": 0,
  "us_government_dividends": 0,
  "use_tax": "table",
  "use_tax_big_purchases": 0,
  "credit_from_last_year": 0,
  "late_spouse": {},
  "property_tax_credit": {
    "needs_another_form": false,
    "homes": [{"taxable_value": 82400, "property_taxes": 3480, "days": 365, "home_on_december_31": true}],
    "rentals": [{"kind": "regular", "months": 12, "monthly_rent": 950}],
    "other_income": {"child_support": 0, "gifts": 0, "ssi_and_child_benefits": 0, "public_assistance": 0, "disability_compensation": 0, "other": 0},
    "medicare_premiums": 0,
    "health_premiums": 0,
    "rent_before_moving": 0
  }
}
```

(Nobody has both a home and a rental all year. The example shows every key.)

**The state locks its blank forms, so the packet has no Michigan form.** It has pages that say what to type on each line. Tell them early: they open the state's own forms, copy the numbers, print, sign and mail. The links are on those pages. There's nothing to download for Michigan, and `search.py` can't search it. The rules are in the [2025 MI-1040 booklet](https://www.michigan.gov/taxes/-/media/Project/Websites/taxes/Forms/IIT/TY2025/MI-1040-Book.pdf), which anyone can read in a browser.

## Ask everyone

- **`school_district`:** the five-digit code for where they lived on December 31, 2025, in quotes. It's on [the state's list](https://www.michigan.gov/taxes/-/media/Project/Websites/taxes/Forms/All-Years/School-District-Code.pdf).
- **`special_exemptions`:** each person on the return who is `deaf`, `blind`, `hemiplegic`, `paraplegic`, `quadriplegic` or `disabled` (totally and permanently, by Social Security's rules). Use `"dependent 1"` for the first dependent.
- **`disabled_veterans`:** a list, for veterans with a service-connected disability and an honorable or general discharge.
- **`college_savings`:** each account in the Michigan Education Savings Program or the MI 529 Advisor Plan. Other states' plans don't count. `able_savings` is the same for MiABLE. `education_trust` is money paid or given to MET.
- **`military_w2s`:** which W-2s are active duty pay, such as `[1]`. Michigan doesn't tax it.
- **`use_tax`:** things bought without sales tax. `0`, the tax itself, or `"table"` if they have no records. With the table, `use_tax_big_purchases` is what they paid for things of $1,000 or more.
- **`late_spouse`,** unless it's a joint return: `{}`, or for someone whose spouse died before 2025 and who hasn't remarried, `birth_date`, `death_date`, and `claimed_on_last_joint_return` (did they take off retirement or Social Security income on the joint Michigan return for the year of the death?). It can save a lot of tax.
- **`other_adjustments`:** true for any of these, and the return stops:
  - property or a business in another state, or a sale of US bonds or of something bought before October 1967
  - a renaissance zone, tribal income under a tax agreement, oil, gas or mineral income
  - a First-Time Home Buyer account, a refund from MET, or 529 or MiABLE money spent on something else
  - a business loss carried over, or a partnership that pays Michigan's flow-through tax
  - bonus depreciation or Section 179 (Michigan uses the rules from the end of 2024)
  - payments to Holocaust victims, or a licensed marihuana business
- **`other_credits`:** true for tax paid to another state, a city outside Michigan or Canada, historic buildings, farmland, a flow-through entity, or income they had to pay back.

## Property tax credit

Up to $1,900 for renters and homeowners, even with no tax to pay. It ends when total household resources go above $71,500, or when the home's taxable value is above $165,400. **Ask everyone near or below that income.** `{}` means it isn't claimed.

- **`needs_another_form`:** true for any of these, and the return stops:
  - a homeowner who is blind, someone on active duty, an eligible veteran or a veteran's surviving spouse (Form MI-1040CR-2 may give them more)
  - they married, separated or divorced in 2025, or a couple kept two homes
  - part of the home is rented out or used for business, or it has farmland
  - a nursing home, care home, co-op, or room and board
- **`homes`:** `property_taxes` is what was billed for 2025, without penalties, most special assessments or school operating tax. Sold one and bought another? List both, with the days in each. People who share a home give only their share.
- **`rentals`:** only rent they paid themselves. `kind` is `regular`, `mobile_home_lot`, `subsidized`, or `service_fee` (the landlord pays a fee instead of property tax). University housing, and any place with no tax and no fee, doesn't count. Add an entry each time the rent changed.
- **`other_income`:** money that isn't on the tax return, for both spouses.
  - `child_support`, with foster care payments
  - `gifts`: all cash, and bills that family or friends paid. The script takes off $300.
  - `ssi_and_child_benefits`: SSI, and benefits for children, not on an SSA-1099 here
  - `public_assistance`: cash help from MDHHS, but not food assistance
  - `disability_compensation`: workers' compensation and VA disability
  - `other`: private scholarships, an inheritance or life insurance (not from a spouse), injury settlements, debt that was forgiven, medical FSA payments, a tax-free gain on selling their home, gambling winnings over $300
- `medicare_premiums`: on the SSA-1099. `health_premiums`: other health, dental, vision and drug insurance, paid with taxed money, after any premium tax credit.
- `rent_before_moving`: for renters 65 or older. If they moved from one rental to another in the last two years, the last month's rent at the old place. Otherwise 0.
- For a Roth 1099-R with code Q, add `michigan_roth_earnings`: the part above everything they ever put in.

## On other entries

- **Each 1099-R:** `michigan_kind` says what the money is.
  - `private`: an employer's pension, an IRA after age 59 and a half, or a 401(k) or 403(b) with employer or matched money. Public pensions from other states go here too, if that state gives the same break to Michigan pensions.
  - `public`: the State of Michigan, a Michigan city, county or school district, or the federal civil service.
  - `fire_police`: Michigan fire, police, state police or county jail officers, or a similar federal job.
  - `military`, with the National Guard, or `railroad`: Michigan doesn't tax these.
  - `not_qualifying`: a 457 plan, the Thrift Savings Plan, a 401(k) with only their own unmatched money, or anything taken out early.
- **`public` and `fire_police` also need `michigan_ssa_exempt`:** true if the job didn't pay into Social Security. If so, add `michigan_retired_by_2013`: had they retired by January 1, 2013?
- `michigan_from_late_spouse`: true if the pension was the late spouse's. Code 4 already says so.
- **Each `ssa_1099` entry:** `michigan_railroad`, true for a blue RRB-1099.
- **`tax_exempt_interest`:** `michigan_exempt` is the part from Michigan or a US territory.
- `state_refund_from_michigan`: asked only when the federal return taxes a state refund.
- Optional: `extension_payment`, `stillbirth_certificates` (how many, for 2025), `organ_donation_costs`.

## Good to know

- **City income tax isn't included.** Detroit, Grand Rapids and other cities have their own return. Tell anyone who lived or worked in one.
- The rate is 4.25%. Tips and overtime are still taxed on 2025 returns: Michigan's deduction starts in 2026.
- For pensions and age, the script works out the standard deduction and each part of Form 4884 that fits, and uses the largest.
- Illinois, Indiana, Kentucky, Minnesota, Ohio and Wisconsin don't tax a Michigan resident's pay. If one withheld tax, they file there to get it back.
- The deadline for the 2025 home heating credit (MI-1040CR-7) has passed.
- Gifts to the state's funds (Form 4642) and moving a refund to next year aren't covered.
- Laws passed in 2026 (Public Acts 30, 39 and 82) don't change 2025 returns.
