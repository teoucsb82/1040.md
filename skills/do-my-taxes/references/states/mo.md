# Missouri

Read [README.md](README.md) first. The section is `missouri`:

```json
"missouri": {
  "county": "Boone",
  "disabled": {},
  "military_pay": {},
  "college_savings": {},
  "able_contributions": {},
  "health_insurance": {},
  "long_term_care_premiums": 0,
  "health_care_sharing": 0,
  "credit_from_last_year": 0,
  "taxed_by_another_state": false,
  "other_adjustments": false,
  "other_credits": false
}
```

## Ask

- **`county`:** the county they live in. For the city of St. Louis, use St. Louis City.
- **`disabled`**, by person: someone who can't do any real work for at least 12 months. Use `{"taxpayer": "other"}`, or `"military_service"` if Veterans Affairs rates them 100% disabled from their service.
- **`military_pay`**, by person: military pay in box 1 of a W-2, by kind: `{"taxpayer": {"active": 30000}}`. Missouri doesn't tax any of it.
  - `active`: active duty pay, with signing bonuses
  - `reserve`: National Guard and Reserve pay and bonuses
  - `combat`: pay from a combat zone, when box 1 has it
- **`college_savings`**, by person: money put into any state's 529 plan, up to $8,000 each.
- **`able_contributions`**, by person: money put into an ABLE account, up to $8,000 each.
- **`health_insurance`**, by person: premiums they paid with money that was taxed: `{"taxpayer": {"from_social_security": 2220, "other": 1200}}`. Ask everyone. Many people miss this one.
  - `from_social_security`: Medicare premiums taken out of their benefits. Form SSA-1099 shows them.
  - Leave out premiums taken from pay before tax, premiums the marketplace credit paid, and long-term care insurance.
- **`long_term_care_premiums`:** a long-term care policy that covers at least 12 months.
- **`health_care_sharing`:** what they paid to a health care sharing ministry.
- **`credit_from_last_year`:** line 50 of last year's Form MO-1040.

## The property tax credit

Missouri pays back up to $1,100 of property tax, or up to $750 for rent, even with no tax to lower. It's for people who are:

- 65 or older, or
- 100% disabled, or
- 60 or older with Social Security from a husband or wife who died (on a joint return the script skips this one).

The script asks for `property_tax_credit` when one of these fits and their income could be low enough: $30,000 for someone who owned and lived in the home all year, or $27,200. A couple can have $4,000 or $2,000 more. Untaxed income counts too.

```json
"property_tax_credit": {
  "home": {"tax": 900, "all_year": true, "needs_form_948": false},
  "rentals": [],
  "veterans_benefits": 0,
  "public_assistance": 0,
  "other_untaxed_income": 0,
  "lived_apart_all_year": false
}
```

- Use `{}` if they paid neither property tax nor rent.
- **`home`:** property tax paid for 2025 on the home they live in. Leave out special assessments, late fees, and any part used for business. Use `{}` if they only rented. `all_year` is true if they owned it and lived there the whole year. `needs_form_948` is true for more than five acres, or a mobile home taxed as personal property. Then `tax` is the amount from that form.
- **`rentals`**, one for each place: `{"street": "100 Example Street", "city": "Columbia", "state": "MO", "zip": "65201", "landlord": {"name": "Sample Homes", "street": "5 Example Plaza", "city": "Columbia", "state": "MO", "zip": "65203", "phone": "555-555-0111"}, "from": "2025-01-01", "to": "2025-12-31", "paid": 6000, "kind": "apartment", "landlord_pays_property_tax": true, "landlord_is_family": false, "others_sharing": 0}`
  - `paid`: only what they paid themselves, without deposits or late fees.
  - `kind`: `apartment` (also a house, duplex or mobile home), `mobile_home_lot`, `boarding_home`, `nursing_home`, `hotel` (add `meals_included`) or `low_income`.
  - `landlord_pays_property_tax`: false for a building that pays no property tax, such as some public housing. That rent doesn't count.
  - `others_sharing`: how many other adults helped pay the rent, 0 to 3. A husband or wife doesn't count. If `paid` is only their own part, use 0.
  - With `landlord_is_family`, add `relationship`.
- **`veterans_benefits`:** all payments from Veterans Affairs.
- **`public_assistance`:** SSI, Temporary Assistance and child support, for them and their minor children. Food stamps and heating help don't count.
- **`other_untaxed_income`:** other pensions, interest or Social Security that isn't in this file, such as a minor child's Social Security.
- **`lived_apart_all_year`**, for a couple: true if they lived at different addresses all year.

## Asked when they matter

- **On a joint return, `owner`** (`taxpayer`, `spouse` or `joint`) on each interest, dividends, sales, digital income and tax-exempt interest entry. Missouri splits a couple's income and works out each one's tax apart.
  - `loss_carryover_owner` and `student_loan_owner`: whose it was.
  - `us_government_dividends_spouse`: when they own different funds.
- **`missouri_kind`** on each pension:
  - `public`: from a federal, state or local government
  - `private`: from any other employer, or an annuity they bought
  - `military`: military retirement
  - `railroad`: from the Railroad Retirement Board
- **`missouri_kind`** on each SSA-1099: `social_security`, `survivor` (paid because a husband or wife died), `disability`, or `railroad` for a blue Form RRB-1099.
- **`missouri_exempt`** on each `tax_exempt_interest` entry: the part from Missouri and its cities, counties and schools, or from Puerto Rico, Guam or the US Virgin Islands.
- **`business_all_in_missouri`**, with a business: did they do all the work in Missouri?
- **`health_insurance_in_medical_expenses`** and **`long_term_care_in_medical_expenses`**, when medical costs are deducted on the federal return: is the insurance part of them (true or false), and how much of them is long-term care insurance?

These can be left out:

- `federal_extension`: true if they asked the IRS for more time. `extension_payment`: what they paid Missouri with Form MO-60.
- `railroad_tax`, by person, for a railroad worker who itemizes: `{"taxpayer": {"tier_1": 3000, "tier_2": 2000, "medicare": 700}}`, from box 14 of the W-2.

## It stops for

- `taxed_by_another_state`: another state, or a city outside Missouri, taxed some of their income (Form MO-CR).
- A business with work done outside Missouri.
- `other_adjustments`:
  - money taken out of a 529 or ABLE account for something else
  - a partnership, S corporation, trust or farm, disaster payments to farmers, a net operating loss, or limited business interest
  - renting or selling farmland to a beginning farmer, foster care costs, or an enterprise zone
  - a first-time home buyer savings account, a family development account, or a medical account (IMA)
  - bonds of the Missouri Higher Education Loan Authority, or Build America Bonds
  - a marijuana business, broadband grants, or property taken by a government
  - depreciation from 2002 and 2003, a lump sum on Form 4972, or an old low income housing credit
  - costs of more than $500 for owning tax-exempt bonds
  - someone who died
- `other_credits`: anything on Form MO-TC. That includes adoption, self-employed health insurance (MO-SHC), a home changed for a disability, caring for an older person (shared care), food pantry gifts, Champion for Children, and business credits.
- Head of household or surviving spouse when someone else can claim them.
- Couples who want two separate returns.

## Good to know

- **Capital gains:** new for 2025, all of the gain on federal line 7a comes off. Losses still lower income, as on the federal return.
- **Federal tax comes off**, from 35% of it down to nothing, by income. The most is $5,000, or $10,000 for a couple.
- **Social Security** isn't taxed from age 62, or at any age for disability. Public pensions are exempt up to $47,633 a person, less the Social Security that's exempt. Private pensions and IRAs are exempt up to $6,000 a person, with an income limit.
- **Itemizing:** Missouri only allows it if the federal return itemizes. It adds Social Security and Medicare tax, and takes off state income tax. The script uses the standard deduction when that's bigger.
- The new federal deductions for tips, overtime, car loans and people 65 or older don't lower Missouri tax.
- **Business:** 20% of the profit comes off.
- **Working families:** the credit is 20% of the federal earned income credit. It only lowers tax. Investment income can't be over $4,400.
- **Kansas City and St. Louis** have their own 1% earnings tax, with their own returns. This skill doesn't make them.
- **Use tax** isn't on this return. People who bought more than $2,000 of things without sales tax file Form 4340.
- **Direct deposit:** the paper form has no place for a bank account, so a refund comes as a check.
- **Paper returns:** black ink, and no staples. They add a copy of the federal return.
- Missouri has no agreement with other states about where pay is taxed.
- **Bigger property tax credits** start with 2026, not 2025.

## Sources

The links are in `data/2025/missouri.json`. Page numbers are printed pages of the 2025 MO-1040 booklet.

- Filing status, splitting income, and income below zero: pages 6 and 7
- Federal tax, standard deduction and other deductions: pages 7 to 9
- Additions and subtractions: pages 12 to 16. Itemizing: page 16. Pensions: page 17
- Property tax credit: pages 17 to 20. Its chart: pages 50 to 52
- Tax chart: page 21. Mailing addresses: pages 4 and 17
- Capital gains of a couple: the Department of Revenue's questions and answers on the capital gains subtraction
- The laws: sections 135.010, 135.030, 143.011, 143.022, 143.121 to 143.125, 143.131, 143.141, 143.161, 143.171 to 143.177 and 166.435
