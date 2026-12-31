# Kansas

Read [README.md](README.md) first. The section is `kansas`:

```json
"kansas": {
  "all_deductions_listed": true,
  "public_pension_contributions": {"taxpayer": 2280},
  "military_bonus": 0,
  "college_savings": [{"beneficiary": "Ana", "amount": 1200}],
  "able_savings": [],
  "disabled_veterans": [],
  "teacher_supplies": {"taxpayer": 310},
  "owned_home": true,
  "taxed_by_another_state": false,
  "moved_to_rural_zone": false,
  "other_adjustments": false,
  "other_credits": false,
  "credit_from_last_year": 0
}
```

**Kansas only takes its own preprinted forms, or ones from software it has approved. So the packet has no Kansas form.** It has pages that say what to write on each line. Tell them early, because the forms come by mail: call 785-368-8222. WebFile on ksrevenue.gov is easier. It's free for people who filed a Kansas return in the last three years, and they can type in the same numbers.

## Ask

- **`all_deductions_listed`:** is every medical bill, property tax, mortgage interest payment and gift in `itemized_deductions`? People can itemize for Kansas even when they take the federal standard deduction. Kansas's own is only $3,605 for a single person, so ask even if the federal return doesn't need it.
- **`public_pension_contributions`**, by person: what came out of their pay for KPERS, the Kansas police and firemen's plan or the judges' plan. It's usually in box 14 of the W-2. Teachers and other public workers nearly always have it. `{}` if none.
- **`kansas_kind`** on every taxed 1099-R, IRAs too:
  - `federal`: civil service, military or Thrift Savings Plan
  - `railroad`: from the Railroad Retirement Board
  - `kansas_public`: KPERS, Kansas police and firemen, judges, teachers, Highway Patrol, Board of Public Utilities, Overland Park police and fire, Washburn University, Board of Regents annuities, and some pensions from first-class cities that aren't in KPERS
  - `kpers_rollover`: from an account that holds a KPERS lump sum they rolled over. `kansas_part` is the amount that came from it, with its earnings.
  - `kpers_withdrawn`: they left a KPERS job and took their money out. `kansas_part` is their own contributions.
  - `federal_rollover`: from an account that holds rolled-over federal retirement money
  - `other`: any other pension, 401(k), 403(b), annuity or IRA
- **`college_savings`:** what they put in a 529 plan, from any state, for each beneficiary. **`able_savings`** is the same for ABLE accounts.
  - Money put in from January 1 to April 15, 2026 can count for 2025, if they don't use it again next year.
  - Leave out what they already used on last year's return.
- **`teacher_supplies`**, by person: what a public or private school teacher spent on classroom supplies.
- **`disabled_veterans`:** a list of `taxpayer`, `spouse` or both. They need an honorable discharge and 100% permanent disability pay from the VA, for something that happened in active service.
- **`military_bonus`:** a bonus for joining or staying in the armed forces, the reserves or the Guard, or student loans they repaid, if it's in box 1 of the W-2.
- **`owned_home`:** did they own the home they lived in, and live in Kansas all year? The script asks only when Kansas income is $58,041 or less. The packet then names the property tax refunds that could fit. Those are separate claims, due April 15, 2026, and this skill doesn't work them out.
- **`kansas_exempt`** on each `tax_exempt_interest` entry: the part from Kansas and its cities, counties and schools, or from Puerto Rico, Guam or the US Virgin Islands. For a Kansas bond from before 1988, ask the state first.
- **With any dividends, `us_government_dividends`:** the part from US government bonds. Fannie Mae, Ginnie Mae and Freddie Mac don't count.
- **`kansas_railroad`** on each `ssa_1099`, if the script asks: true for an RRB-1099.
- **`stillborn_certificates`:** the number of children stillborn in 2025. Leave it out if none, and ask gently.
- `extension_payment` if they paid with Form K-40V and marked it as an extension.

The return stops when one of these is true:

- **`taxed_by_another_state`:** another state, or a city such as Kansas City, Missouri, taxed some of their income.
- **`moved_to_rural_zone`:** they moved to a Rural Opportunity Zone county from outside Kansas in the last five years. Don't skip this one. The credit can take away the whole Kansas tax, and it has to be filed electronically.
- **`other_adjustments`:**
  - a 529 withdrawal that wasn't for school, or an ABLE one that wasn't for disability costs
  - a first-time home buyer or adoption savings account, money in or out
  - costs of donating an organ
  - tribal income earned on their own reservation
  - a partnership, S corporation, estate or trust
  - a gain on Kansas turnpike or electrical generation bonds, or dividends from Kansas Venture Capital
  - unemployment that a thief collected in their name
  - marketplace insurance credits that cover abortion
  - Kansas expensing, or energy equipment written off over ten years
  - a lump sum taxed on Form 4972
- **`other_credits`:** adoption, aviation or aerospace work, workforce retention, making a home accessible, donations that earn a Kansas credit (scholarships, community service, community colleges, pregnancy centers, the Eisenhower Foundation and Cedar Crest), tax paid by a partnership on Form K-9, or any other credit in the list on page 8 of the booklet.

## Good to know

- Kansas doesn't tax Social Security, whatever the income.
- The exemptions are $9,160 for one person and $18,320 for a couple, plus $2,320 for each dependent. A child born in 2025 counts twice.
- The earned income credit is 17% of the federal one, and is paid out even with no tax. The child care credit is half of the federal one that was used.
- The food sales tax credit ended after 2024, when the state sales tax on groceries went to zero.
- A qualifying surviving spouse checks Head of Household. The script leaves out the extra $2,320, because the law doesn't give it to them, and says so in a note.
- There's no line for use tax. It goes on Form CT-10U.
- The federal deductions for tips, overtime, car loans and seniors don't lower Kansas tax.
- Kansas doesn't refund less than $5. The script carries it to next year.
