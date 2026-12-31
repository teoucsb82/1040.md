# Nebraska

Read [README.md](README.md) first. The section is `nebraska`:

```json
"nebraska": {
  "high_school_district": "5555001",
  "foreign_adversarial_company": false,
  "college_savings": 600,
  "enable_savings": 0,
  "other_subtractions": {},
  "property_tax_parcels": [{"tax_year": 2024, "county": "55", "community_college_tax": 96.40}],
  "volunteer_responders": [],
  "certified_credits": {},
  "other_adjustments": false,
  "other_credits": false,
  "use_tax": 0,
  "credit_from_last_year": 0
}
```

Full-year means both spouses lived in Nebraska all year. If one of them didn't, this skill can't do the return.

## Ask

- **`high_school_district`:** seven digits for the public high school district they lived in on December 31, 2025. Nebraska wants it from everyone, with or without children. Find their county and then the district: `search.py "High School District Codes" --in ne`. The same district has a different code in each county.
- **`property_tax_parcels`:** ask everyone who paid property tax in 2025, even through a mortgage. Nebraska pays back all of the community college part, with or without income tax.
  - Look it up in the Nebraska Property Tax Look-up Tool on revenue.nebraska.gov. It gives the county number and the amount.
  - One entry for each property and tax year. `tax_year` is usually 2024. Leave out anything a seller had already paid.
  - Don't put the parcel ID here. The packet says where to write it by hand.
  - The credit for school taxes ended after 2023. It comes off the property tax statement now.
- **`college_savings`:** what they put into a Nebraska 529 account that they own: NEST Direct, NEST Advisor, Bloomwell or State Farm. The limit is $10,000 for the return. Money moved in from another state's plan counts. Another state's plan doesn't.
- **`enable_savings`:** what they put into Nebraska Enable accounts, for people with disabilities. Other states' ABLE accounts don't count.
- **`other_subtractions`:** only what fits. `{}` if none.
  - `national_guard`: pay from the Nebraska National Guard for state duty (Title 32), drills, training, or work as a dual-status technician. It has to be in box 1. Title 10 pay doesn't count.
  - `first_responder_premiums`: health insurance paid by a retired police officer or firefighter with 20 years of full-time work, who was 60 or older at the end of the year.
  - `employer_college_savings`: what an employer put into their own Nebraska 529 account, if it's in box 1.
  - `tribal_income`: what a tribal member who lives in Indian country earned there.
  - `medical_debt_relief_fund`: gifts to the state's Medical Debt Relief Fund that aren't also in their federal gifts.
  - `nebraska_agricultural_bonds`, `nifa_bonds`, `build_america_bonds` and `highway_bonds`: interest the federal return taxes, from those Nebraska bonds.
- **`volunteer_responders`:** a list of `taxpayer`, `spouse` or both. It's $250 for a volunteer firefighter, rescue squad member or emergency responder whose department certified them to the state for at least two years.
- **`certified_credits`:** credits the state approved after they applied. Like `{"child_care": {"amount": 1000, "certificate": "123"}}`. `{}` if none.
  - `child_care`: Form 7203, for parents. Not with federal income over $150,000.
  - `early_childhood_staff`: Form SR-3605, for people who work in child care.
  - `reverse_osmosis`: Form 1040N-OS, for a home water system.
  - `direct_support`: Form 3157-A, for people who care for someone with a developmental disability as a job.
  - `family_caregiver`: Form 3165. This one can only lower tax.
  - They can't claim one without the approval. If they'd fit and never applied, tell them to ask the state if it's still open.
- **`use_tax`:** `0`, or `{"purchases": 1500, "local_purchases": 1500, "local_code": "285"}` for what they bought without sales tax. Codes: `search.py "Local Sales and Use Tax Codes" --in ne`. Set `local_purchases` to 0 if their town has none. In ten towns the rate changed in 2025, and the script asks for `local_rate`. Purchases in two towns, or in a good life district, go on Form 3 instead.
- **`foreign_adversarial_company`:** true if they get a Nebraska credit or benefit through a business tied to a foreign adversary. Federal rules list the countries (15 CFR 791.4). This skill stops.
- **`other_adjustments`:** true for any of these, and this skill stops.
  - Money out of a Nebraska 529 account for anything but college or training. Nebraska counts K-12 tuition as that too. Also a move to another state's plan, or an Enable withdrawal that wasn't for disability costs.
  - A gain or loss on gold or silver bullion
  - Stock in the company they work for, sold with Nebraska's special capital gains election (Form 4797N)
  - Money borrowed to buy US government bonds
  - A business loss carried forward, or an S corporation, partnership, estate or trust
  - Moving to Nebraska for a job under the Relocation Incentive Act
  - An AmeriCorps education award, Firefighter Cancer Benefits, Teach in Nebraska Today, or medical debt the state paid off
  - Active duty pay when their legal home is another state
  - A lump-sum pension payout on Form 4972
- **`other_credits`:** true for any of these, and this skill stops.
  - Tax paid to another state
  - The federal credit for the elderly or the disabled
  - Gifts that earn a Nebraska credit: community betterment, child care, pregnancy help, or scholarships from an earlier year
  - A home bought in an extremely blighted area
  - Business credits: Form 3800N, NFC, K-1N, beginning farmer, food donations, or hiring people on aid or with a conviction

## On other entries

- **Each taxed 1099-R:** `nebraska_kind`. Nebraska doesn't tax the first three.
  - `military`: retired pay from the uniformed services
  - `civil_service`: a CSRS annuity. The account number on the CSA-1099-R starts with 0 to 4. FERS starts with 7 or 9, and is `other`. With an 8, add `nebraska_part`, the taxable part that's CSRS.
  - `railroad`: from the Railroad Retirement Board
  - `other`: everything else, with the Thrift Savings Plan and state and local pensions. For a survivor's military pension, ask the state first. The booklet only talks about retirees.
- **Each `ssa_1099`:** `nebraska_railroad`, true for a blue RRB-1099. The script asks when benefits are taxed.
- **Each `tax_exempt_interest`:** `nebraska_exempt`, the part from Nebraska and its cities, counties and districts, or from a US territory.
- **Each `dividends` entry:** `nebraska_us_government`, the part from US government bonds. The fund's tax notice says how much.

## Sometimes needed

- `stillborn_certificates`: the number of children stillborn in Nebraska in 2025, after 20 weeks. It's $2,000 for each. Leave it out if none, and ask gently.
- `apply_to_next_year` and `wildlife_donation`: dollars out of the refund.
- `extension_payment`, if they paid when they asked for more time.
- `active_military` and `farmer_rancher`: true checks a box. They don't change the tax.

## Good to know

- Nebraska doesn't tax Social Security, whatever the income.
- Someone a parent **can** claim gets no $171 exemption credit, even if the parent doesn't claim them. The booklet's page 12 says "are claimed", but the form and the law say "can".
- The standard deduction is $8,600, $17,200 for couples and surviving spouses, and $12,600 for heads of household. Only people who itemize on the federal return can itemize here, and all of their state income tax comes out, even past the federal limit.
- The federal deductions for tips, overtime, car loans and people 65 or older don't lower Nebraska tax.
- With federal income of $29,000 or less, the care credit is paid out even without tax. Above that it's a quarter of the federal credit.
- Nebraska tax can't be more than the federal tax before credits, when adjustments are small. The script does this.
- On joint returns, the spouse whose number was on the estimated payments goes first.
- The script stops for a few people when the booklet and the law disagree and it changes the tax.
- The federal return goes in the envelope. NebFile on revenue.nebraska.gov is free and faster. It uses a formula instead of the paper table, so its tax can be off from this one by a dollar or two.
