# Arkansas

Read [README.md](README.md) first. The section is `arkansas`:

```json
"arkansas": {
  "all_deductions_listed": true,
  "military_pay": {},
  "deaf": {},
  "developmentally_disabled": {},
  "disabled_people": 0,
  "college_tuition": [],
  "more_itemized_deductions": {},
  "tuition_savings": {},
  "able_contributions": {},
  "teacher_expenses": {},
  "moving_expenses": {},
  "political_contributions": {},
  "credit_from_last_year": 0,
  "taxed_by_another_state": false,
  "other_adjustments": false,
  "other_credits": false
}
```

## If the forms won't download

`python3 scripts/setup_state.py AR` gets the blank forms from dfa.arkansas.gov. The site sometimes refuses programs, mostly after many requests in a row. If that happens:

1. Wait an hour, then run it once more.
2. Still refused? Open each link the script printed in a browser, and save the file where the script says.
3. Run the script again. It checks that each file is the right one.

Don't try to get around the refusal.

## Ask

- **`all_deductions_listed`:** are all their medical bills, property tax, mortgage interest and gifts in `itemized_deductions`? Arkansas's standard deduction is only $2,470 a person, so many people itemize there and not on the federal return. Car tags and sales tax don't count.
- **`military_pay`**, by person: active duty pay in box 1 of a W-2, with National Guard and Reserve pay. Arkansas doesn't tax it.
- **`deaf`:** `{"taxpayer": true}` if the average hearing loss in the better ear is 86 decibels or worse.
- **`developmentally_disabled`:** a dependent with a developmental disability that Form AR1000-DD covers. Its instructions list which ones. It's worth $500. Use `{"dependent 1": true}` if Arkansas already has their Form AR1000-DD, and `false` if it goes with this return.
- **`disabled_people`:** how many people with a permanent disability they supported, each with a Form AR1000DC. Each one takes $500 off income.
- **`college_tuition`:** tuition for themselves or a dependent, after grants, without fees, books or housing. The school can be in any state. Use one entry for each student and kind of school. `kind` is `two_year`, `four_year` or `technical`: `[{"student": "dependent 1", "school": "Example College", "kind": "four_year", "tuition": 4000}]`.
- **`more_itemized_deductions`:** things the federal return doesn't allow. All can be left out.
  - `work_costs`: job costs nobody paid back. They also fill in Form AR2106.
  - `other_costs`: union dues, tax preparation, investment fees and the like: `[{"what": "Union dues", "amount": 400}]`. Only the part of both over 2% of income counts.
  - `volunteer_firefighter`, by person: gear they bought, or their own things that were damaged. It's for someone the fire department paid less than $5,000.
  - `gifts_left_over`: gifts to charity from the last five years that were over Arkansas's limit.
- **`tuition_savings`**, by person: `{"taxpayer": {"arkansas_plan": 1200}}`. The other names are `rolled_into_arkansas` and `other_state_plan`. Leave out an `other_state_plan` amount that another state let them deduct. Count Arkansas plan money left over from the last four years.
- **`able_contributions`**, by person: money put into an ABLE account.
- **`teacher_expenses`**, by person and kind: `{"taxpayer": {"supplies": 240}}`. The kinds are `books`, `supplies`, `computers`, `athletic`, `food` and `clothing`. It's for a teacher, counselor, principal or aide who worked at least 900 hours, preschool to grade 12. The limit went up to $1,000 for 2025.
- **`moving_expenses`**, by person: a move for work that added at least 50 miles to the trip. They also fill in Form AR3903.
- **`political_contributions`**, by person: cash for a candidate for an Arkansas office, an Arkansas party or an approved committee, by April 15, 2026. Gifts for federal offices don't count. The credit is up to $50 each.
- **`credit_from_last_year`:** line 48 of last year's Form AR1000F.

The script asks for these when they matter:

- **On a joint return, `owner`** (`taxpayer`, `spouse` or `joint`) on each interest, dividends, sales, digital income and tax-exempt interest entry. A couple can work out their tax apart on one return, and that often saves hundreds of dollars. Use who really owns it. `joint` is half each.
  - `loss_carryover_owner` and `student_loan_owner`: whose it was.
  - `us_government_dividends_spouse`: when they own different funds.
- **`arkansas_kind`** on each pension:
  - `employer`: a pension, 401(k) or other plan from a job, public or private
  - `military`: retirement or survivor pay from the uniformed services
  - `railroad`: from the Railroad Retirement Board. A private pension from a railroad company is `employer`.
  - `annuity`: one they bought themselves
- **`inherited_from_spouse`**, with code 4 in box 7: true if it was their spouse's plan or IRA.
- **`arkansas_exempt`** on each `tax_exempt_interest` entry: the part from Arkansas and its cities, counties and schools, or from Puerto Rico, Guam or the US Virgin Islands.
- **`us_government_dividends`**, with any dividends: the part from US government bonds.
- **`other_untaxed_income`:** when the low income tax table could save them money. It's money that isn't in this file, such as VA, workers' compensation or disability benefits, and child support.
- **`early_childhood_care`**, with child care: `{"cost": 3000, "certification_number": "..."}` if the program gave them Form AR1000EC. That part of the credit is paid even without tax. Otherwise `{}`.
- **`loss_carryover_same`:** is the stock loss left over on last year's Arkansas return the same as on the federal one?
- **`public_charities_only`**, when gifts are over 20% of Arkansas income. It's true if every gift went to a church, school, hospital or another group that gets money from the public.
- **`unclaimed_student_loan_interest`**, when someone can be claimed as a dependent: what they paid, if nobody did claim them. Use 0 if someone did.
- **`texarkana_city_limits`**, with a Texarkana address: did they live inside the city limits?

These can be left out:

- `stillborn_children`: a $500 credit for each child stillborn in 2025, with the certificate of birth resulting in stillbirth. Ask gently, and only if there's a reason to.
- `filed_in_time`: needed when the additional credit for lower incomes would cut their tax. True if the return was or will be mailed by April 15, 2026, or by November 15 with an extension. The credit is only for returns filed on time.
- `federal_extension`: true if they asked the IRS or Arkansas for more time. It checks the box on page 1, and Arkansas doesn't count the extension without it.
- `extension_payment`: what they paid with an extension.

## It stops for

- `taxed_by_another_state`: another state taxed some of their income. Arkansas gives a credit, but this skill doesn't do it yet.
- **Texarkana:** people who live inside the city limits of Texarkana, Arkansas don't pay Arkansas income tax. They still file, with Form AR-TX.
- `other_adjustments`:
  - a net operating loss, a pass-through entity that paid Arkansas tax, or equipment depreciated differently in Arkansas
  - a lump sum taxed with Form AR1000TD
  - pay to a student athlete for the use of their name, or disaster payments from the USDA
  - costs of giving an organ, reserve duty costs, a reforestation deduction, or a trust for a child's retirement
  - self-employed health insurance or retirement plans, alimony, or a penalty for taking money out of a CD early
  - a loss from theft or a disaster, gambling losses, investment interest, art they made and gave away, or mortgage interest paid to a person
  - a minister's housing allowance
  - someone who died
- `other_credits`: adoption, phenylketonuria (PKU), and business and investment credits.
- A stock loss carryover that isn't the same in Arkansas.
- Couples who want two separate returns.

## Good to know

- Arkansas has its own list of income and deductions. It doesn't start from the federal return. The new federal deductions for tips, overtime, car loans and people 65 or older don't lower Arkansas tax. Neither does half of self-employment tax.
- It doesn't tax Social Security, railroad retirement, military retirement, active duty pay, US government interest or state tax refunds.
- **Retirement:** the first $6,000 for each person isn't taxed. A plan from a job counts at any age. An IRA only counts from age 59½, or when it was a spouse's who died. Military retirement uses up the $6,000 first.
- **65 or older:** someone who doesn't use the $6,000 has an extra $29 credit. The script does it both ways.
- **Stocks:** half of a long-term gain is taxed, and all of a short-term gain. Losses are limited to $3,000, or $1,500 each when a couple files apart on one return.
- **A couple:** the script works it out jointly and separately on the same return (filing status 4), and keeps the lower tax.
- **The low income table** has the standard deduction built in. It counts all income, even what isn't taxed. Someone who uses it gives up the $6,000 and the military exclusions.
- The top rate for 2025 is 3.9%. The cut to 3.7% starts with 2026.
- **Use tax** isn't on this return. It goes on Form CU-1, in the back of the booklet.
- **Paper returns:** they staple the state copy of each W-2, 1099-R and 1099-G to the left edge of page 1.
- **Filing online:** the state's site for paying and checking a refund is atap.arkansas.gov.

## Sources

The links are in `data/2025/arkansas.json`. Page numbers are printed pages of the 2025 AR1000F booklet.

- Who files, dependents and what isn't taxed: pages 9 to 11
- Filing status and personal credits: pages 11 and 12
- Income: pages 12 to 14. Deductions, tax and credits: pages 14 and 15
- Itemized deductions: pages 17 and 18. Student loans and IRAs: page 19
- Additional credit for lower incomes: page 21. Tax tables: pages 24 to 30
- Adjustments: AR1000ADJ instructions. Credits: AR1000TC instructions
- The $6,000 and military retirement: Act 141 of 2017. Rates: Act 1 of 2024 (second extraordinary session). Teachers: Act 878 of 2025
