# Kentucky

Read [README.md](README.md) first. The section is `kentucky`:

```json
"kentucky": {
  "all_deductions_listed": true,
  "national_guard": {},
  "military_pay": {},
  "election_work_pay": {},
  "education_credit_left_over": {},
  "use_tax": 0,
  "credit_from_last_year": 0,
  "taxed_by_another_state": false,
  "other_adjustments": false,
  "other_credits": false
}
```

## Ask

- **`all_deductions_listed`:** is all their mortgage interest, points and giving in `itemized_deductions`? Kentucky's standard deduction is only $3,270, so many people itemize there and not on the federal return. Property tax, other taxes and medical bills don't count.
- **`national_guard`:** `{"taxpayer": true}` for anyone in the Kentucky National Guard on December 31, 2025. Reserves and other states' Guard don't count.
- **`military_pay`**, by person: active duty pay in box 1 of a W-2, with National Guard and Reserve training. Kentucky doesn't tax it.
- **`election_work_pay`**, by person: pay for working at a polling place, or for the training, if it's in box 1 of a W-2.
- **`education_credit_left_over`:** Kentucky tuition credit they couldn't use before, by the year it came from: `{"2024": 120}`. It's on the last page of last year's Form 8863-K. It lasts five years.
- **`use_tax`:** tax on things bought without sales tax. Enter the amount (6% of the price, less any state sales tax paid), 0, or `"table"` for the booklet's estimate. With the table, `use_tax_large_items` is what they paid for things that cost $1,000 or more each.
- **`credit_from_last_year`:** line 40 of last year's Form 740.

The script asks for these when they matter:

- **On a joint return, `owner`** (`taxpayer`, `spouse` or `joint`) on each interest, dividends, sales, digital income and tax-exempt interest entry. A couple can work out their tax apart on one return, and each spouse then gets a standard deduction. It saves up to about $131. Use who really owns it. `joint` is half each.
  - `loss_carryover_owner` and `student_loan_owner`: whose it was.
  - `us_government_dividends_spouse`: when they own different funds.
- **`kentucky_exempt`** on each `tax_exempt_interest` entry: the part from Kentucky and its cities, counties and schools, or from Puerto Rico, Guam or the US Virgin Islands.
- **`us_government_dividends`**, with any dividends: the part from US government bonds.
- **`kentucky_kind`** on each pension, when one person has more than $31,110 of retirement income:
  - `government`: a pension from the federal government (military too), Kentucky, or a Kentucky city, county or school
  - `railroad`: from the Railroad Retirement Board. Federal law doesn't let a state tax it.
  - `other`: anything else. A 401(k), 457, TSP or other savings plan is `other`, even from a government job.
- **`retired_on`** for `government` and `railroad`, like `"2005-06-30"`. A government pension from work before 1998 isn't taxed. For someone who retired after 1997, add one of these:
  - `exempt_percent`, in quotes, like `"33.33"`. It's on last year's Schedule P, or the retirement system has it.
  - `all_service_months` and `after_1997_service_months`. Leave out bought time that wasn't for real work ("air time") from the second one.
- **`other_children`**, with income of $42,760 or less: their own children who lived with them more than half the year, but whom the other parent claims under a divorce or custody agreement. `[{"first": "Ana", "last": "Sample", "relationship": "Daughter"}]`, or `[]`.
- **`spouses_lived_together`**, for a couple with income that low.
- **`kentucky_college`**, with any `education` entry: by student, the part of the costs for undergraduate classes at a school in Kentucky, after tax-free help: `{"dependent 1": 3000}`, or `{}`. The school needs its Kentucky address.
- **`public_charities_only`**, when gifts are over 20% of Kentucky income. It's true if every gift went to a church, school, hospital or another group that gets money from the public. It's false for a private foundation, a veterans' group, a fraternal society or a cemetery.
- **`west_end_credit`**, with a Louisville address. It's for someone who has owned and lived in a home in the West End development area since January 1, 2021. It's the property tax they paid on time in 2025, less the tax for 2021. Use 0 if that isn't them.

These can be left out:

- `political_party`: `{"taxpayer": "none", "spouse": "democratic"}`. It can be `democratic`, `republican` or `none`. It sends $2 to a party and doesn't change the tax. Without it, they mark the box by hand.
- `extension_payment`: what they paid with an extension.

## It stops for

- `taxed_by_another_state`: another state taxed some of their income. Kentucky gives a credit, but this skill doesn't do it yet. Pay from Illinois, Indiana, Michigan, Ohio, Virginia, West Virginia or Wisconsin is taxed only by Kentucky. If that state took out tax, they file there to get it back. Two of those have a catch:
  - Virginia's rule is for people who go there and back each day.
  - Ohio's leaves out someone who owns 20% or more of the S corporation that pays them.
- `other_adjustments`:
  - a Kentucky Schedule K-1, a net operating loss, or equipment that was depreciated
  - a pension or IRA with a different cost in Kentucky, or a lump sum taxed with Form 4972
  - property taken by eminent domain, or art they made and gave away
  - mortgage interest that isn't on Form 1098, or interest on money borrowed to invest
  - gifts left over from an earlier year
  - taxable interest on Kentucky bonds, or income someone had to pay back
  - someone who died
- `other_credits`: Schedule ITC, Section A, and lines 31c, 31d, 31f and 31g of Form 740. These are business, farm, investment, historic building and pass-through entity credits.
- More than two pensions from before 1998 or three from after, more than two students in one part of Form 8863-K, or more than ten W-2s or five 1099s with Kentucky tax.
- Couples who want separate returns.

## Good to know

- One rate, 4%. Kentucky follows the federal law of December 31, 2024. So the new federal deductions for tips, overtime, car loans and people 65 or older don't lower Kentucky tax.
- Kentucky doesn't tax Social Security, US government interest, state tax refunds, or the first $31,110 of each person's retirement income.
- **A couple:** the script works it out jointly and as a combined return (filing status 2), and keeps the lower tax. Once they file a combined return, they can't change to separate returns for that year.
- **Family size credit:** it takes off 10% to 100% of the tax for lower incomes. The script does it.
- **Louisville, Lexington and many other cities, counties and school districts** have their own tax on pay and business profit. It isn't on this return. Someone with a business usually files with the city or county.
- **A business that's an LLC** also files Form 725 and pays at least $175. This skill doesn't do that.
- **Paper returns:** Kentucky wants Schedule KW-2 and not the W-2s. They copy each employer's state ID number onto it by hand. It sends the refund by check.
- **Filing online** is free with KY File, at filetaxes.ky.gov.

## Sources

The links are in `data/2025/kentucky.json`. Page numbers are PDF pages of the 2025 Form 740 booklet.

- Rate, standard deduction, federal law date: page 3, and 2025 Acts chapter 98, section 30
- Filing status and Columns A and B: page 13, and 103 KAR 17:020
- Use tax: page 15. Payments and the West End credit: page 16
- Family size credit: Schedule ITC, pages 2 and 8, and KRS 141.066
- Retirement income: Schedule M, page 3, Schedule P, and KRS 141.019
- Tuition credit: Form 8863-K, and KRS 141.069
