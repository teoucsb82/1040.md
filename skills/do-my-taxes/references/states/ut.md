# Utah

Read [README.md](README.md) first. The section is `utah`:

```json
"utah": {
  "my529_credit": 54,
  "able_contributions": 0,
  "health_insurance": {},
  "other_adjustments": false,
  "other_credits": false,
  "use_tax": 0,
  "credit_from_last_year": 0
}
```

Full-year means both spouses lived in Utah all year. If one of them didn't, this skill can't do the return.

## Ask

- **`my529_credit`:** the credit printed on Form TC-675H, which my529 sends to the owner of a Utah college savings plan. It's box 1A, or box 1B on a joint return. It isn't the amount they put in.
- **`able_contributions`:** what they put into a Utah resident's ABLE account. The credit is 4.5% of it. Leave out money that was returned.
- **`health_insurance`:** only if they paid for health insurance themselves and neither spouse could get it from an employer or a former employer, even if they turned it down. Otherwise `{}`. Like `{"paid": 5000, "claimed_last_year": false}`. The credit is 4.5%, up to $300 alone, $600 for a couple and $900 with dependents.
  - `paid`: marketplace plans, COBRA, and Medicare Parts B, C and D, even when they come out of Social Security. Use what was left after any subsidy.
  - Leave out Medigap, dental, vision and long-term care plans, pre-tax pay, money from an HSA, and anything already deducted as a business cost or paid by someone else.
  - `claimed_last_year`: whether their 2024 Utah return had this credit (code 23). If so, add `repaid_last_year` (line 2 of the 2024 federal Schedule 2) and `credit_last_year` (line 9 of the 2024 federal Schedule 3).
  - `in_medical_expenses`: the part of `paid` that's also in the federal `medical_expenses`. The script asks when it matters.
- **`use_tax`:** Utah has no estimate for people without records, so `"table"` doesn't work. Add up what they bought without sales tax. Multiply it by the rate for their town in the instructions: `search.py "use tax rate chart" --in ut`. Food for home is 3%. Take off sales tax paid to another state.
- **`other_adjustments`:** true for any of these, and this skill stops.
  - A my529 withdrawal that wasn't for school, if they once got a Utah credit or deduction for the money
  - A Utah medical care savings account, or a lump-sum pension payout on Form 4972
  - A child's income reported on the parents' return (Form 8814)
  - Money from a trust, or tax a partnership or S corporation paid for them
  - A forgiven PPP loan
  - Income of an enrolled tribal member who lives and works on tribal land
  - Interest from Utah bonds that the federal return does tax, or money borrowed to buy US bonds
  - Railroad unemployment or sickness pay
  - Pay of a service member, or the spouse of one, whose legal home is another state
  - FDIC premiums, or retirement money another state already taxed
- **`other_credits`:** true for any of these, and this skill stops.
  - Tax paid to another state
  - An adoption that became final this year, with income under $110,000 on a joint return or $55,000 on any other. Part of this credit can be paid even without any tax.
  - Solar or other home energy equipment, including a credit carried over from an earlier year
  - Survivor benefits for someone who died on active duty or in training, or combat-related death
  - A gain on US gold or silver coins, or a gain put into a small Utah company
  - Costs of donating an organ
  - Gifts to a sheltered workshop or to the Carson Smith Opportunity Scholarship
  - Restoring a historic home, research, off-highway fuel or hand tools for a farm, or hiring veterans or homeless people
  - Child care that they run as an employer, or a credit from a partnership or S corporation
  - Any Utah credit carried over from an earlier year

## On other entries

- **Each 1099-R:** `utah_kind` is `military` (retired pay from the armed forces, or a survivor's part of it), `railroad` or `other`. A Thrift Savings Plan and a civilian federal pension are `other`. Utah has a credit for all the tax on military pensions, and it doesn't tax railroad retirement.
- **Each `ssa_1099` entry:** `utah_railroad`, true for a blue RRB-1099. The script asks when benefits are taxed.
- **Each tax-exempt interest entry:** `utah_exempt` is the part Utah doesn't tax. It's from Utah and its cities, counties and districts, a US territory, or a state that has no income tax or doesn't tax Utah's bonds. Interest from bonds bought before 2003 counts too.
- **For Form TC-40W,** on each W-2 or 1099 with Utah tax:
  - `utah_withholding_id`: 11 digits and then `WTH`, like `11111111111WTH`. It's in box 15 of a W-2, and goes in that W-2's `state` list. On a 1099 it goes on the entry itself. Utah may not count the tax without it. If it isn't on the form, they ask the payer.
  - `employer_address` on a W-2 or `payer_address` on a 1099. Write it with commas, like `88 Example Road, Provo, UT 84601`.
  - What's missing can be written in by hand. The packet says where.

## Sometimes needed

- `at_home_parent`: with a baby and income of $50,000 or less. True if a parent with no more than $3,000 of pay and business income of their own took care of the child full time at home. It's $100 for each child 12 months or younger.
- `election_fund`: like `{"taxpayer": "N"}`. They can send $2 to a party's campaign fund, and it doesn't change their tax or refund. C is Constitution, D Democratic, F Utah Forward, G Green, L Libertarian, M Independent American and R Republican. Without it the form says N, for none.
- `extension_payment`, if they paid when they asked for more time.

## Tell them

- **Renters:** people 66 or older, and widows and widowers of any age, may get part of their rent back. They have to have rented in Utah all year, with household income of $44,221 or less. It isn't part of this return. They send Form TC-90CB by December 31, 2026. Homeowners ask their county for Form TC-90H by September 1. The number is 801-297-6254.
- **Don't send W-2s, 1099s or the federal return.** Utah asks people to keep them.
- **More time to file isn't more time to pay.** Utah gives everyone until October 15, 2026 to file, without asking. The tax is still due April 15, 2026.

## Good to know

- Utah's rate for 2025 is 4.5%. It's 4.45% from 2026.
- The federal deductions for tips, overtime, car loans and people 65 or older don't lower Utah's income. The one for people 65 or older does count when Utah checks if they owe nothing.
- Utah's credits can lower the tax to zero, but they don't add to a refund. The script doesn't ask about credits when there's no tax.
- People born in 1952 or earlier choose between the retirement credit and the credits for Social Security and military pensions. The script picks what costs less.
- Utah doesn't charge a penalty for skipping quarterly payments.
- For some people who itemize with a lot of state and local tax, Utah's 2025 law and its form disagree. The script stops if it changes the tax.
