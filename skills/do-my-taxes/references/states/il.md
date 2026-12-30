# Illinois

Read [README.md](README.md) first. The section is `illinois`:

```json
"illinois": {
  "other_additions": false,
  "other_credits": false,
  "military_pay": 0,
  "us_government_dividends": 0,
  "college_savings": [{"amount": 1500, "gift": false}],
  "property_tax": {"paid": 4200, "business_part": 0, "places": [{"county": "Sangamon", "number": "14-00.0-000-001"}]},
  "school_costs": [{"name": "Ana Sample", "grade": 5, "school": "Example Elementary", "city": "Springfield", "kind": "public", "amount": 420}],
  "use_tax": "table",
  "filed_illinois_before": true
}
```

## Ask

- **Home:** did they own and live in an Illinois home in 2024, and pay its property tax in 2025? Illinois gives back 5%. `property_tax` is `{}` if not. The property number is on the tax bill, and can be left for them to write in. Leave out late fees and any part a seller paid.
- **School:** did they pay tuition, book fees or lab fees at an Illinois school, kindergarten to 12th grade, for their own children under 21? It's 25% of what's over $250, up to $750. `kind` is `public`, `nonpublic` or `home`. They need the school's receipt.
- **College savings:** what went into Bright Start, Bright Directions or College Illinois? Not other states' plans, and not rollovers.
- **Military pay** in W-2 box 1, from the armed forces or National Guard.
- **`other_additions`:** a withdrawal from another state's college savings plan, money taken from an Illinois plan for something else, or a child's interest on Form 8814. Illinois adds these back, and this skill stops.
- **`other_credits`:** tax paid to another state, a volunteer emergency worker certificate, or credits on Schedule 1299-C. This skill stops.
- **Every dependent** needs `months_lived_with_you`, 0 to 12.
- **`filed_illinois_before`:** the first year, the refund comes as a paper check.

## Sometimes needed

- `retirement_plans_qualify`: with an IRA withdrawal or pension. True when it's from an IRA, a 401(k) or other qualified plan, or a government plan. Illinois doesn't tax those, or Social Security.
- `illinois_refund_in_income`: when last year's state refund is taxed on the federal return. How much of that came from Illinois.

## Good to know

- Illinois pays its earned income credit to people 18 to 24 or over 64 without children, even though the federal credit doesn't. The script checks.
- Pay from Iowa, Kentucky, Michigan or Wisconsin is taxed only by Illinois. If that state withheld tax, they file there to get it back.
