# Iowa

Read [README.md](README.md) first. The section is `iowa`:

```json
"iowa": {
  "county": "57",
  "school_district": "4086",
  "tuition_and_textbooks": {"dependent 1": 700},
  "early_childhood_expenses": {"dependent 2": 800},
  "volunteer_months": {"spouse": 6},
  "college_savings": [{"participant": "taxpayer", "beneficiary": "Ana Sample", "amount": 600}],
  "able_savings": [],
  "active_duty_pay": {},
  "employer_student_loan_payments": 0,
  "taxed_by_another_state": false,
  "other_additions": false,
  "other_subtractions": false,
  "other_credits": false,
  "credit_from_last_year": 0
}
```

The return is due April 30, 2026. Iowa gives until October 31, 2026 with no form, if 90% of the tax is paid by April 30.

## Get the blank forms

Run `python3 scripts/setup_state.py IA`. If the state's site turns it away:

1. It prints each link, and the exact path to save the file at.
2. Open each link in a normal browser and save the PDF at that path, with that name.
3. Don't open and save the PDF again in another program, because that changes the file.
4. Run it again. It says when the files are ready.

## Ask

- **`county` and `school_district`:** where they lived on December 31, both in quotes. The district isn't always the town's name, or where the children go to school. Their voter registration card says it, and so does tax-mapper.iowa.gov ("school surtax"). With a wrong district, the script lists the ones in that county. Many districts add a surtax, up to 20% of the Iowa tax.
- **If they file as single, `claimed_as_dependent`:** did someone else claim them on a 2025 return? `no`, `iowa_return`, or `other_state_return` if that person only filed in another state.
- **With dependents, `tuition_and_textbooks`:** what they paid for each one's school, from kindergarten through 12th grade, at an accredited Iowa school or for private instruction at home. Iowa gives back 25% of up to $2,000 each. Public school counts too.
  - Counts: tuition, required supplies, textbook and activity fees, driver's education at school, instrument rental, sports fees, uniforms, tickets to school events.
  - Doesn't count: meals, clothes for the street, yearbooks, buying an instrument, overnight trips, college credit, religious teaching, or anything paid from an Iowa education savings account (ESA).
- **With a child who was 3, 4 or 5 at some time in 2025, `early_childhood_expenses`:** preschool, learning books and toys, lessons, museum and activity fees, while the child was that age. Not food, memberships or religious teaching. Iowa pays 25% of up to $1,000 each, or part of the federal child care credit, whichever is more. The script picks.
- **`volunteer_months`**, by person: months as a volunteer firefighter, emergency medical worker or reserve peace officer in Iowa. Part of a month is a month. Someone with two of these jobs counts one. They need a letter from the chief, and keep it.
- **`college_savings`:** money put in Iowa's own 529 plans (Iowa 529 or Iowa Advisor 529), by the person whose name is on the account. Other states' plans don't count. Money put in from January 1 to April 30, 2026 can count for 2025, if they choose that. Then it can't count for 2026.
- **`able_savings`:** money put in an ABLE account, with the name of the person it's for.
- **With a W-2:**
  - `active_duty_pay`, by person: federal active duty military pay in box 1. Guard and Reserve drills and state duty don't count.
  - `employer_student_loan_payments`: what an employer paid on their own student loans, if it's in box 1. Leave out interest that's also in `adjustments.student_loan_interest`.
- **If someone was 65 or older on December 31, `health_premiums`:** what each of them paid with after-tax money for health, dental, Medicare Part B and D, supplement and long-term care insurance, for the family. Leave out premiums that a younger spouse paid, and ones paid back to them. Add any 2024 marketplace credit they had to pay back in 2025.
  - If they itemize, also `premiums_in_medical`: the part that's in `itemized_deductions.medical_expenses` too.
- **`iowa_kind`** on every taxed 1099-R:
  - `military`: US military retirement or survivor pay
  - `railroad`: from the Railroad Retirement Board
  - `not_excluded`: a nonqualified annuity, or nonqualified deferred pay from an employer
  - `qualified`: any other pension, IRA, 401(k), 403(b), 457(b), SEP or SIMPLE
- **`iowa_under_55`**, if the script asks. Whoever got the money was under 55 on December 31. Iowa still doesn't tax it for these:
  - `disabled`: they retired because of a disability, or a government agency found them disabled
  - `survivor`: they inherited it from a spouse, parent, child, or someone who supported them, and that person was 55 or older or disabled. Also a surviving spouse with the Iowa pension of a police officer, firefighter, sheriff or other protection worker of any age.
  - `guard_duty`: a Guard or Reserve member who took it out because they were called to duty
  - `no`: none of these
- **On each `tax_exempt_interest` entry:** `iowa_fund` is true if it came from a fund. `iowa_exempt` is the part from Puerto Rico or another US territory, or from one of the Iowa bonds that Iowa exempts. Most Iowa city, county and school bonds aren't exempt, so look the bond up in the IA 1040 instructions for Schedule 1, line 1.
- **With dividends, `us_government_dividends`:** the part from US government bonds. They have to mail the fund's statement.
- `donations`, if they want to give: `fish_wildlife` and `child_abuse_prevention`, in dollars.
- `extension_payment`, if they paid with an extension.

The return stops when one of these is true:

- **`taxed_by_another_state`:** another state or country taxed some of their income. Illinois doesn't tax an Iowan's pay.
- **`other_additions`:**
  - a 529, ABLE or Iowa first-time homebuyer account they took money out of for something else
  - a federal credit for marketplace premiums (Form 8962) on the 2024 return, if Iowa let them deduct those premiums before
  - a gift that also got an Iowa tax credit
  - babysitting income that isn't on the federal return
  - a loss carried over from before 2023, or equipment they wrote off differently for Iowa
  - a partnership, S corporation, estate or trust
- **`other_subtractions`:**
  - an Iowa first-time homebuyer savings account
  - disability pay from an employer, under 65 (Form IA 2440)
  - organ donor costs, or income they had to pay back
  - crime victim or injured veteran payments, AmeriCorps education awards, or pay from the state for caring for a family member
  - income of a member of a tribe who lives on its land
  - selling or renting out farm land after ten years of farming, or selling a business
- **`other_credits`:** adoption, a School Tuition Organization, Endow Iowa, fuel used off the road, or any credit on Form IA 148.

## Good to know

- Iowa starts from federal taxable income. So the federal deductions for tips, overtime, car loans, seniors and business income count in Iowa too.
- The tax is a flat 3.8%. Social Security isn't taxed.
- Retirement money isn't taxed for anyone 55 or older. Each person's own age counts, so a younger spouse's plan is still taxed.
- There's no tax with income up to $9,000 for a single person or $13,500 for everyone else, before the federal deduction. With someone 65 or older it's $24,000 or $32,000. Just over that, a second calculation can lower the tax. The script does both.
- The Iowa earned income credit is 15% of the federal one, and it's paid even with no tax.
- Someone born on January 1, 1961 gets the $20 credit for being 65, but not the higher limits. The script says so in a note.
- Iowa's use tax isn't on this return. If they bought things without sales tax, they file the Iowa Non-Permit Use Tax Return (32-007).
- Someone who pays by check has to print the IA 1040V voucher from govconnect.iowa.gov.
