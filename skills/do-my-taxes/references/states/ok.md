# Oklahoma

Read [README.md](README.md) first. The section is `oklahoma`:

```json
"oklahoma": {
  "county": "Oklahoma",
  "use_tax": 25,
  "college_savings": 1200,
  "able_savings": 0,
  "military_pay": {},
  "foster_care": false,
  "homeschool": [],
  "adoption_expenses": 0,
  "volunteer_firefighters": {},
  "biomedical_donations": 0,
  "cancer_donations": 0,
  "out_of_state_property": false,
  "tribal_income": false,
  "other_lines": false,
  "other_credits": false,
  "credit_from_last_year": 0
}
```

## Ask everyone

- **`county`** they live in.
- **`college_savings`:** what they put in an Oklahoma 529 plan or OklahomaDream 529.
  - Money put in from January 1 to April 15, 2026 can count for 2025, if they don't use it again next year.
  - Add amounts from the last five years that were over the limit. Take off rollovers to another state's plan and withdrawals that weren't for school.
  - Another state's plan doesn't count.
- **`able_savings`:** the same for an Oklahoma ABLE account, called STABLE.
- **`military_pay`**, by person: active duty, Reserve and National Guard pay in box 1 of the W-2. Oklahoma doesn't tax it.
- **`foster_care`:** `{"spent": 1800, "months": 6}` if they had a contract with a child-placing agency and gave care for at least six months in a row. `months` is how many of them were in 2025. Otherwise `false`.
- **`homeschool`:** a list with one entry for each child taught at home. The credit is up to $1,000 a child, and it's paid even without tax.

```json
{"student": "dependent 1", "you_are": "biological_parent", "public_school_age": true,
 "expenses": [{"type": 3, "vendor": "Sample Books", "what": "Algebra textbook", "date": "2025-09-02", "amount": 48.50}]}
```

  - `student` is `"dependent 1"`, or `{"first": "Eli", "last": "Sample", "birth_date": "2016-03-04"}` for a child who isn't a dependent.
  - `you_are`: `biological_parent`, `adoptive_parent`, `grandparent`, `aunt_or_uncle`, `legal_guardian` or `custodian`.
  - `type`: 1 online or in-person learning programs, 2 tutoring, 3 textbooks and curriculum, 4 tests such as the ACT and preparing for them.
  - Computers, tablets, internet, sports, music lessons, memberships and field trips don't count. Neither does anything from a semester when the child was in public or private school. Each cost counts once, even when two children use it.
  - They need every receipt.
- **`adoption_expenses`:** fees, court costs, lawyers, medical costs and travel for adopting a child, if nobody paid them back.
- **`volunteer_firefighters`**, by person, `basic` or `advanced`. They need this year's training and a signed form from the Firefighter Training Advisory Committee (405-522-5015). The form says which level.
- **`biomedical_donations`** and **`cancer_donations`:** gifts to an Oklahoma medical or cancer research institute that qualifies. Ask the institute if they aren't sure.
- `federal_extension`: true if they asked the IRS for more time to file. The return then needs a copy of it.
- `extension_payment` if they paid with Form 504-I.

## Ask when it applies

- **`oklahoma_kind`** on every taxed 1099-R, IRAs too:
  - `military`: retired pay from the armed forces
  - `civil_service`: a federal pension that was paid in place of Social Security. `oklahoma_part` is how much of it was: all of a CSRS pension, or the CSRS part or annuity supplement of a FERS pension. The rest counts as `public`.
  - `public`: other federal civil service pensions, and Oklahoma's plans for public employees, teachers, police, firefighters, law enforcement, judges, wildlife, employment security, counties and cities
  - `other`: any other 401(k), 403(b), 457 or pension plan from a job, and any IRA. That includes other states' public plans and the Thrift Savings Plan.
  - `railroad`: from the Railroad Retirement Board
  - `none`: an annuity they bought themselves, outside any retirement plan
- **`oklahoma_railroad`** on each `ssa_1099`, if the script asks: true for an RRB-1099.
- **`oklahoma_exempt`** on each `tax_exempt_interest` entry: the part from the State of Oklahoma, its Capitol Improvement, Municipal Power, Student Loan and Transportation (Turnpike) Authorities, or a city, county or school in Oklahoma. A local bond issued before July 2, 2001 only counts if its own law says so. One that paid for a nonprofit's project doesn't.
- **With any dividends, `us_government_dividends`:** the part from US government bonds. Fannie Mae and Ginnie Mae don't count.
- **`oklahoma_company`** on each long-term sale: `{"kind": "stock", "bought": "2020-02-03", "sold": "2025-06-10"}` or `false`.
  - It's for a company with its headquarters in Oklahoma for the three years before the sale, that they owned for two years or more. The gain isn't taxed.
  - Look at what they sold. Oklahoma has big public companies, so check where each one is based. `kind` is `interest` for a partnership or LLC.
  - List losses on these companies too.
  - `company_loss_carryover`, if the script asks: the part of last year's leftover losses from companies like these.
- **`absent_spouse`**, for a head of household who is still married: `{"name": "..."}` if the spouse had no income, isn't filing and can't be anyone's dependent. Otherwise `false`.
- **`last_year_income`**, when they could get the earned income credit: `{"wages": 20000, "self_employment": 0, "half_se_tax": 0, "agi": 20000}` from the 2024 federal return (Form 1040 line 1z, Schedule SE lines 3 and 13, Form 1040 line 11). `false` if they don't have it. If they earned less in 2025, it can make the credit larger.

## Money back for lower incomes

The script asks these when income is low enough. Both count the income of everyone who lives in the home.

- **`sales_tax_relief`:** $40 a person. The household can have up to $20,000, or $50,000 with a dependent, someone 65 or older, or a physical disability that makes it hard to work.
  - Answer `{"left_out": [], "disability": false, "filed_in_time": true}`, or `false` if they can't claim it.
  - `left_out` is for people who don't count: `taxpayer`, `spouse` or `dependent 1`. Someone doesn't count if they lived outside Oklahoma for part of the year, are there on a visa, or were in a state prison at any time in the year for a felony.
  - Use `false` if they got TANF in any month of 2025. Also use `false` if the state's Human Services department pays it: people who got aid to the aged, blind or disabled, or Medicaid for a nursing home, all year.
  - `filed_in_time` is true only if they mail the return by April 15, 2026, or by the date of an extension they already have. After that the relief is gone, and amending can't bring it back. Someone who doesn't have to file a return had until June 30.
- **`property_tax_relief`:** up to $200 of the property tax on a home they own, for a household with $12,000 or less. One of them has to be 65 or older or totally disabled. Answer `{"paid": 450, "disabled": false, "filed_in_time": true}` or `false`. `filed_in_time` is true only if they mail it by June 30, 2026. An extension doesn't help here.
- **`household`**, for either one:

```json
"household": {"nontaxable_pay": 0, "alimony": 0, "eic_received": 310, "nontaxable_income": 1200, "nontaxable_from": "Child support",
              "others_income": 0, "dependents_income": [0, 0]}
```

  - `nontaxable_pay`: pay that isn't in box 1 of the W-2, like child care benefits or military housing. Money put in a 401(k) doesn't count.
  - `eic_received`: the federal and Oklahoma earned income credits that arrived during 2025, usually from the 2024 returns.
  - `nontaxable_income`: child support, veterans disability, workers' compensation, public assistance, scholarships and similar money. Say what in `nontaxable_from`. Gifts don't count.
  - `others_income`: everyone else in the home, like a roommate or grown child. Say what in `others_from`.
  - `dependents_income`: one number for each dependent, in order.
  - The script adds what's already in the file: pay, interest, benefits, pensions, gains and business income.

## What stops

- **`out_of_state_property`:** land, a rental or a business in another state, with income or a loss.
- **`tribal_income`:** a tribe member who lives and works on their own tribe's land, and wants that income left out.
- **`other_lines`:**
  - a joint return when one spouse lives outside Oklahoma. They have other choices there (Form 574).
  - a gain or loss on US government bonds or tax-exempt bonds
  - oil and gas depletion, or a net operating loss from another year
  - a partnership that pays Oklahoma tax itself
  - faster Oklahoma depreciation
  - money back out of an Oklahoma 529 that wasn't for school, or moved to another state's plan, after they deducted it
  - changes to a car, home or workplace for a disability
  - the costs of donating an organ
  - a homebuyer savings account
  - an Oklahoma medical savings account
  - a livestock show prize, or farm debt that was forgiven
  - pay or a benefit for someone killed in a combat zone
  - an emergency worker's death benefit
- **`other_credits`:**
  - caring for a family member who is 62 or older (Form 592). Ask about this one: it's half of what they spent, up to $2,000 or $3,000.
  - aerospace, vehicle or software workers
  - gifts to scholarship or education groups, or public school foundations
  - an electric car charger or clean fuel
  - a home destroyed in a natural disaster
  - investment, rehabilitation, housing, railroad or rural jobs credits
  - any credit left from an earlier year
  - farm income averaging
- A W-2 with another state's wages, and money out of a health savings account that wasn't for medical costs.

## Good to know

- Oklahoma doesn't tax Social Security, military retirement or railroad retirement. Other retirement income is free up to $10,000 a person, at any age.
- They have to itemize in Oklahoma if they do on the federal return, and can't if they don't. The script says when itemizing on both could be worth a look.
- The federal deductions for tips, overtime, car loans and seniors don't lower Oklahoma tax.
- The earned income credit uses the 2020 federal amounts. It's paid out even without tax.
- Form 511-H gifts from a refund, and leaving a refund for next year's tax, aren't offered here.
- No staples. The state wants a paper clip.
