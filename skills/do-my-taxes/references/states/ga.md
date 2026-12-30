# Georgia

Read [README.md](README.md) first. The section is `georgia`:

```json
"georgia": {
  "other_adjustments": false,
  "other_credits": false,
  "unborn_dependents": 0,
  "path2college": [1200],
  "high_deductible_premiums": 0,
  "caregiving_expenses": 0,
  "disabled_under_62": {},
  "military_retirement": {"spouse": 24000},
  "railroad_retirement": {},
  "veteran_survivor_income": {},
  "credit_from_last_year": 0
}
```

**The state locks its blank form, so the packet has no Georgia form.** It has pages that say what to type on each line. Tell them early: they open the state's own web form on a computer, copy the numbers, print, sign and mail. The link is on those pages. `setup_state.py GA` only downloads the instructions.

They can also print the blank form and write on it by hand. Georgia takes both, and typed ones are faster. Don't mix the two: a typed form prints with a barcode of what was typed, so a handwritten change isn't in it.

## Ask everyone

- **`path2college`:** what they put in Georgia's own 529 plan this year, one amount for each beneficiary. `[]` if none. Other states' plans don't count.
- **`unborn_dependents`:** a pregnancy during 2025 with a detectable heartbeat (from about six weeks), where the child wasn't born in 2025. It counts after a miscarriage or stillbirth too. Twins are 2. Ask gently.
- **`high_deductible_premiums`:** premiums they paid themselves for a high-deductible health plan. Leave out anything taken from pay before tax, paid back by an employer, or deducted as self-employed health insurance. If they itemize medical costs, also `premiums_in_medical_expenses`: true if these premiums are in `medical_expenses`.
- **`caregiving_expenses`:** what they paid an outside helper to care for themselves or a relative who is 62 or older, or disabled: home health, personal care, adult day care, respite care, or equipment a doctor ordered. The helper can't be a relative. Leave out anything they also deduct.
- **`disabled_under_62`:** anyone under 62 who is permanently disabled and can't do any paid work: `{"taxpayer": {"date": "2019-05-01", "type": "Back injury"}}`. `{}` if nobody.
- **`credit_from_last_year`:** last year's Form 500, line 31.
- `extension_payment` if they paid with Form IT-560.

## Ask when it comes up

- **With any 1099-R,** all three by person, as taxable amounts:
  - `military_retirement`: military retired pay
  - `railroad_retirement`: from the Railroad Retirement Board
  - `veteran_survivor_income`: paid to a surviving family member because of a veteran's service
- **A joint return with someone 62 or older, or disabled:** `owner` on every `interest`, `dividends` and `digital_income` entry: `taxpayer`, `spouse` or `joint`. With investment sales or fund gains, also `capital_gains_owner`, which can be `mixed` too, and then it stops.
- **`georgia_exempt`** on each `tax_exempt_interest` entry: the part from Georgia, Puerto Rico, Guam or the Virgin Islands.
- **`nontaxable_refund`:** when a state refund is taxed on the federal return. It's the part from another state, or from Georgia's one-time surplus refund.
- **`other_states_income_tax`:** when they itemize. It's income tax for another state on Schedule A, line 5a. Anything over 0 stops.
- **`itemizer_credit`:** optional, for a couple who itemizes. The law says $300 "per taxpayer", and nothing official says whether a couple gets it once or twice. The return claims $300, which is right either way. If the Department of Revenue (877-423-6711) says a couple gets both, enter `600`.
- **`low_income_credit`:** when federal income is under $20,000 and there's Georgia tax: `{"children": 1, "inmate": false, "filed_in_time": true}`. `children` counts dependents who are their own or legally adopted. `filed_in_time` is true only if they mail the 2025 return by December 31, 2026.

## True for any of these, and the return stops

- **`other_adjustments`:**
  - a lump sum on Form 4972, or a business loss carried over
  - bonus depreciation, Section 179, or a business taxed at the entity level
  - organ donation costs, or combat zone pay that Georgia still has to take off
  - a teacher who paid into the Georgia retirement system from July 1987 to December 1989
  - payments to a disabled first responder, for a first responder's PTSD, or for a firefighter's cancer
  - Hurricane Helene farm relief or crop insurance
  - a taxable withdrawal from Path2College, or a donation that earned a Georgia credit
  - taxable interest from Georgia bonds or Build America Bonds, or mortgage interest cut by Form 8396
  - a child's income on the parents' return, or pay to workers not allowed to work in the US
- **`other_credits`:** tax paid to another state, a home refitted for a disability, National Guard insurance premiums, disaster assistance, rural doctors, foster child adoption, a new-home credit, teaching medical students, the teacher recruitment credit, or any credit numbered 100 to 199. Those last ones need e-filing.

## Good to know

- **The printed 2025 booklet is out of date.** It says Georgia follows the federal tax code of January 1, 2025. A March 2026 law (HB 1199) moved that to January 1, 2026, for 2025 returns. It left out the new deductions for tips, overtime and car loans. Georgia starts from federal adjusted gross income, so those and the senior deduction never reach it.
- **State and local taxes stop at $10,000,** even though the federal limit is higher. The law says so (O.C.G.A. 48-7-27(b)(3)), and the 2026 booklet too. The 2025 booklet isn't clear.
- They itemize in Georgia only if the federal return does. If itemizing on both would save money overall, a note says so.
- If the federal return itemizes but Georgia's standard deduction would be better, it stops. The booklet says they can't switch, and the law says they can.
- The retirement exclusion covers interest, dividends, gains and up to $5,000 of pay, not only pensions. The limit is $35,000 from 62 to 64 and $65,000 from 65.
- Social Security isn't taxed.
- The $250 credit for each child starts in 2026.
