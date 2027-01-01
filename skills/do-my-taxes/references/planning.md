# Planning: which moves would save money

`scripts/plan.py` tries mixes of savings moves on a copy of the return and ranks them. It works best for a year that's still open. Once a deadline has passed, a deduction they already paid for may still count, but a new payment doesn't.

## Steps

1. Finish `return.json` first, and run `savings.py`. Its questions are how you find the facts below.
2. Ask about the moves, in small groups. Only put confirmed answers in `plan.json`. Leave out a move they don't want or can't make.
3. Run it:

```bash
python3 scripts/plan.py WORKING_FOLDER/return.json WORKING_FOLDER/plan.json
```

4. If it says "Answer these first", ask the taxpayer, put the answers in `answers`, and run it again.
5. Show the low-risk part first: the total, each move, its deadline and its cost. Then ask if they want to see medium risk.
6. For a medium-risk move, read them the facts it depends on, and ask if each one is true. Don't talk anyone into it.

**Never add a move to `return.json` until they've really done it and confirmed it.** A plan isn't a deduction. Afterward, follow the normal steps and record the document.

## What to ask

| Move | Ask |
|---|---|
| `cash` | What's the most they could put into these this year, without needing it soon? Required. Use 0 if nothing |
| `ira` | For everyone on the return: does a plan at work cover them (W-2 box 13)? Add `can_add: false` for someone who won't put money in |
| `hsa` | Which months did each person have a high-deductible health plan, and was it for one person or a family? Use `none` for any month on Medicare, or with other health coverage, such as a spouse's regular plan or a general FSA. From the year they turn 65, also add `no_medicare_those_months: true` |
| `gifts` | How much cash will they give to charity next year anyway? Leave out gifts to a donor-advised fund |
| `property_tax` | Has next year's bill already been sent, and how much is it? Who pays it: them, or the mortgage company from escrow (`paid_by_lender`)? |
| `sell_at_loss` | Do they own an investment that's worth less than they paid, outside a retirement account? How big is the loss, and have they had it for more than a year? Did or will they buy the same shares in the 30 days before or after? Count a spouse, an IRA and reinvested dividends. That goes in `same_shares_within_30_days` |
| `found` | Anything from their records that isn't on the return yet. Each one needs a receipt or bank record, and a gift of $250 or more needs the charity's letter |
| `home_office` | Is part of the home used only for the business, regularly, all year? Is it their `main_place_of_business`, a place where they `meets_customers`, a `separate_structure`, or `none` of these? |
| `phone` | What did the phone cost for the year, and how did they work out the business share? Is it already in utilities or another cost on the return (`already_counted`)? |
| `vehicle` | Do they have a mileage log? |

## plan.json

```json
{
  "cash": 9000,
  "answers": {"retirement_savings": {"taxpayer": {"full_time_student": false, "distributions": 0}}},
  "ira": {"taxpayer": {"covered_by_work_plan": false}},
  "hsa": {"taxpayer": {"coverage_by_month": ["self", "self", "self", "self", "self", "self", "self", "self", "self", "self", "self", "self"],
                       "failed_testing_period": false, "funded_from_ira": false}},
  "gifts": {"next_year": 3000},
  "property_tax": {"next_year": 2400, "already_billed": true, "paid_by_lender": false},
  "sell_at_loss": {"loss": 3000, "long_term": true, "same_shares_within_30_days": false},
  "found": [{"place": "itemized_deductions.medical_expenses", "amount": 800, "what": "Dentist"},
            {"place": "businesses #1.expenses.supplies", "amount": 120, "what": "Boxes and tape"}],
  "home_office": {"business": 1, "home_square_feet": 1200, "office_square_feet": 120, "regular_exclusive_all_year": true, "qualifies_as": "main_place_of_business"},
  "phone": {"business": 1, "yearly_cost": 900, "business_percent": 40, "already_counted": false},
  "vehicle": {"business": 1, "details": {"business_miles": [300, 340], "commuting_miles": 0, "other_miles": 7200, "in_service": "2022-03-15",
              "personal_use_off_duty": true, "another_vehicle": false, "has_mileage_log": true, "log_is_written": true, "standard_mileage_not_allowed": false}}
}
```

- Only `cash` is required. Never put a Social Security or account number here.
- `answers` has the same shape as `return.json`, and holds what a move made the return ask for.
- `place` in `found` is the name of an itemized deduction, or a business number with `expenses`, `meals` or `other_expenses`.
- `vehicle.details` takes what `businesses.vehicle` takes in the [format guide](return-format.md).
- `sell_at_loss.details` is optional. Some states ask for more about a sale, such as its `owner`. Put those answers there.
- `business` is the number of the business on the return, starting at 1.

## What to tell them

- The dollar amounts come from the same math as the return. For a year with draft forms, they're estimates.
- A state that isn't counted could make a move worth more or less.
- Moving a gift or a property tax bill into this year is counted over two years. It assumes next year looks like this one.
- HSA money has to stay within the months they were covered. The plan leaves out the bigger limit for people covered only in December, because losing that plan next year means tax and a 10% penalty.
- Money in an IRA gets taxed when it comes out. Taking it out early can cost more.
- The list isn't complete. It leaves out Roth accounts, plans for the self-employed, and anything else this skill can't put on a return.
