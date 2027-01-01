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
| `ira` | For each person who might add money: does a plan at work cover them (W-2 box 13)? |
| `hsa` | Which months did each person have a high-deductible health plan, and was it for one person or a family? |
| `gifts` | How much will they give to charity next year anyway? |
| `property_tax` | Has next year's bill already been sent, and how much is it? |
| `sell_at_loss` | Do they own an investment that's worth less than they paid, outside a retirement account? How big is the loss, and have they had it for more than a year? Would they, or a spouse, buy it back within 30 days? |
| `found` | Anything from their records that isn't on the return yet. Each one needs a receipt or bank record |
| `home_office` | Is part of the home used only for the business, regularly, all year? |
| `phone` | What did the phone cost for the year, and how did they work out the business share? |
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
  "property_tax": {"next_year": 2400, "already_billed": true},
  "sell_at_loss": {"loss": 3000, "long_term": true, "buying_back_within_30_days": false},
  "found": [{"place": "itemized_deductions.medical_expenses", "amount": 800, "what": "Dentist"},
            {"place": "businesses #1.expenses.supplies", "amount": 120, "what": "Boxes and tape"}],
  "home_office": {"business": 1, "home_square_feet": 1200, "office_square_feet": 120, "regular_exclusive_all_year": true},
  "phone": {"business": 1, "yearly_cost": 900, "business_percent": 40},
  "vehicle": {"business": 1, "details": {}}
}
```

- Only `cash` is required. Never put a Social Security or account number here.
- `answers` has the same shape as `return.json`, and holds what a move made the return ask for.
- `place` in `found` is the name of an itemized deduction, or a business number with `expenses`, `meals` or `other_expenses`.
- `vehicle.details` takes what `businesses.vehicle` takes in the [format guide](return-format.md).
- `business` is the number of the business on the return, starting at 1.

## What to tell them

- The dollar amounts come from the same math as the return. For a year with draft forms, they're estimates.
- A state that isn't counted could make a move worth more or less.
- Moving a gift or a property tax bill into this year is counted over two years. It assumes next year looks like this one.
- Money in an IRA gets taxed when it comes out. Taking it out early can cost more.
- The list isn't complete. It leaves out Roth accounts, plans for the self-employed, and anything else this skill can't put on a return.
