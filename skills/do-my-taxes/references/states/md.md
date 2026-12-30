# Maryland

Read [README.md](README.md) first. The section is `maryland`:

```json
"maryland": {
  "subdivision": "1609",
  "physical_address": "same",
  "uninsured": [],
  "other_adjustments": false,
  "other_credits": false,
  "us_government_dividends": 0,
  "state_pickup": {},
  "totally_disabled": [],
  "subtractions": [
    {"code": "xb", "owner": "taxpayer", "for": "Ana", "amount": 1200, "state_matched": false},
    {"code": "yc", "owner": "taxpayer", "amount": 300}
  ],
  "teacher_courses": {},
  "long_term_care": [],
  "student_loan_credit": 0,
  "credit_from_last_year": 0
}
```

Amounts by person use `taxpayer` and `spouse`, like `{"spouse": 900}`, and `{}` means none. Lists of people use `taxpayer`, `spouse` or `dependent 1`.

## Ask

- **Where they lived on December 31:** `subdivision` is a four-digit code, in quotes. `data/2025/maryland.json` lists them. Use the town's code if they lived inside its limits, or the county's (ending in `00`) if not. A mailing address can name a town the home isn't in, so ask. The code sets the county tax.
- **`physical_address`:** `"same"` if the mailing address is the home, or `{"street": "...", "apt": "", "city": "...", "zip": "..."}`. Not a PO box.
- **`uninsured`:** who has no health coverage now. It doesn't change the tax. If anyone is listed, ask if Maryland may share the return with Maryland Health Connection to look for low-cost coverage: `share_with_health_connection`, true or false.
- **`state_pickup`:** contributions to a Maryland state retirement system, in W-2 box 14 (often STPICKUP). Maryland taxes them.
- **`totally_disabled`:** the taxpayer or spouse, if a doctor certifies a lasting disability that keeps them from working. It opens the pension exclusion before 65, for both spouses.
- **`teacher_courses`:** a Maryland public school teacher's tuition for graduate courses needed to keep their certificate, with a grade of B or better: `{"taxpayer": {"employer": "...", "school": "...", "paid": 2000, "reimbursed": 0}}`. Worth up to $1,500 each.
- **`long_term_care`:** insurance they paid for, for themselves, a spouse, parent, stepparent, child or stepchild. It's a one-time credit of up to $500 a person. Each entry needs `who` (`taxpayer`, `spouse` or a name), `premium`, and `had_before_july_2000`, `claimed_by_someone_else`, `claimed_before` and `lives_outside_maryland`. A yes to any of those four means no credit, so leave that person out. A name also needs `relationship` and `birth_date`.
- **`student_loan_credit`:** the amount on a certificate from the Maryland Higher Education Commission. No certificate means 0.
- **`subtractions`:** go through this list with them. Each entry has `code`, `owner` and `amount`. The script applies the limits.

| Code | What it is | Most |
|---|---|---|
| `xb` | Maryland College Investment Plan. Needs `for` (the child) and `state_matched` (true if the account got a state contribution this year, which rules it out) | $2,500 per person per child |
| `xa` | Maryland Prepaid College Trust. Needs `for` (the contract) | $2,500 per contract |
| `xd` | Maryland ABLE account. Needs `for` | $2,500 per person per account |
| `yc` | Union dues, without the part for politics or benefits, and not if a business took them off | |
| `tt` | Classroom supplies a full-time K-12 teacher bought, beyond what the federal return took off | $250 each |
| `va` | Certified volunteer police, fire, rescue or medical service | $7,000 each |
| `p` | Active-duty pay for service outside the US. Needs `total_military_pay` for the year | $15,000 each |
| `k` | Adoption costs. Needs `for` and `special_needs` | $10,000, or $12,000 |
| `w` | A foster or kinship parent's approved costs that nobody paid back. Needs `for` | $1,500 per child |
| `ss` | A living organ donor's own costs and lost wages | $10,000 each |
| `xx` | Diapers, hygiene products or money for them, given to a charity registered with the Comptroller | $1,000 |
| `oo` | Police officers who live where crime is above the state's rate. The booklet, page 11, says who counts | $5,000 each |
| `h` | A blind person's reader | $5,000 each |
| `a` | A firefighter's or police officer's pension for a job injury | |
| `j` | Use of an official police or fire vehicle, from the W-2 | |
| `n` | Length of service award from a Maryland county or town, for fire, rescue or ambulance work | |
| `r` | State pickup contributions on a 1099-R. Anything over the taxed pension waits for next year | |
| `yf` | Legislative Energy Relief Refunds on the electric bill, only if the federal return counted them | |
| `ff`, `kk`, `i`, `l`, `o` | A septic system with nitrogen removal, a forest conservation plan ($500), reforestation, certified farm equipment, certified farm products given to a gleaning group | |

- **College and ABLE amounts left over from earlier years:** add them to this year's. `xb` and `xd` last 10 years, and `xa` lasts until it's used up.
- **`other_adjustments`:** true for any of these, and this skill stops.
  - A business that took bonus depreciation, more than $25,000 of Section 179, research costs, or limited business interest
  - A lump-sum pension payout on federal Form 4972, or anything taxed by Maryland Form 502TP
  - A first-time homebuyer savings account, or a 529 or ABLE withdrawal spent on something else
  - Income from a partnership, S corporation, trust or estate
  - Income of someone 100 or older, a state match put in a college account, forgiven debt, or payments for the Key Bridge collapse
  - Gains on US or Maryland bonds, Build America Bonds, or an artist's income in an arts district
  - A forest, park or wildlife ranger's pension, or one pension for both military and civilian work
  - A cannabis business, or a payment for a conservation easement
  - Spouses who lived in different counties, or military families who aren't Maryland residents
  - Any other line of Form 502SU, or an addition on booklet pages 12 and 13
- **`other_credits`:** true for any of these, and this skill stops. Business credits also have to be filed online.
  - Tax paid to another state or its cities
  - Oyster floats, donated deer meat, land easements, or making a home accessible
  - Gifts to Endow Maryland, community investment, or a historically Black college's endowment
  - Teaching medical students without pay, historic buildings, or income paid back from an earlier year
  - Paying back a 2022 student loan credit that wasn't used on the loan

## On other entries

- **Each 1099-R for a pension:** `maryland_kind` is `employer` (a pension, 401(k), 403(b), 457(b) or Thrift Savings Plan), `military`, `public_safety` (a federal or Maryland corrections, police, fire or rescue job), `ranger`, `railroad` or `other` (a Keogh or an annuity they bought). `ranger` and `railroad` stop.
- **Each 1099-R for an IRA:** `maryland_kind` is `ira`, `rollover_ira` (only money moved from an old-style pension) or `sep`. IRAs don't get the pension exclusion.
- **Each tax-exempt interest entry:** `maryland_exempt` is the part from Maryland and its counties and towns, or a US territory. Maryland taxes the rest.
- **On a joint return,** add `owner` (`taxpayer`, `spouse` or `joint`) to interest and dividends. Maryland takes off up to $1,200 when both spouses have income.

## Sometimes needed

The script asks for the first three when they matter.

- `special_education`: names of children 6 to 16 with a disability who need special education. The child tax credit covers them. They mail a copy of the assessment.
- `spouse_income`: the spouse's share of Maryland income after subtractions, when the script can't tell.
- `capital_gain_exceptions`: with income over $350,000 and a gain, true if any gain came from a home, a retirement plan, farm animals, land under an easement, business property or affordable housing. True stops.
- `contributions`: gifts through the return, like `{"cancer": 10}`. Also `chesapeake_bay`, `developmental_disabilities`, `fair_campaign` and `veterans`.
- `extension_payment`: paid with an extension.

## Good to know

- The county or Baltimore City tax is on this same return. Anne Arundel and Frederick have rates that rise with income.
- Maryland doesn't tax Social Security, state tax refunds or US government interest. It does tax unemployment.
- The federal deductions for tips, overtime, car loans and seniors don't lower Maryland tax.
- People can itemize for Maryland only if they itemize on the federal return. The script picks the better way, and says when itemizing on both might save more overall.
- At 65 or older there's a credit of $1,000, or $1,750 for a couple who are both 65. Income has to be $100,000 or less, or $150,000 for a couple, head of household or surviving spouse.
- Workers under 25 with no children can get Maryland's earned income credit even though the federal one leaves them out.
- With low income there may be no Maryland tax at all. The return still gets back what was withheld, and some credits.
- Homeowners and renters with low income may get property tax money back. It's a separate application, at dat.maryland.gov.
- Tax on things bought without sales tax isn't on this return. It has its own form at marylandcomptroller.gov.
- Pay from DC, Pennsylvania, Virginia or West Virginia is taxed only by Maryland. If that place withheld tax, they file there to get it back. A local tax there stops this skill.
- The forms are the Comptroller's own PDFs, filled in to print and mail. The return is due April 15, 2026.
